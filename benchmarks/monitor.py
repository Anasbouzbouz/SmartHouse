"""Séries bornées en mémoire. Les compteurs CPU et RAM concernent toute la carte."""
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from threading import Event, Thread, Lock
from time import perf_counter, process_time
from math import ceil, isfinite
import csv
import io
import shutil
import subprocess
from flask import Response, render_template, jsonify, request

ROOT = Path(__file__).resolve().parents[1]
KEYS = ("utc","state","security","mic_ready","mode","cpu_pct","process_cpu_pct","ram_used_mib",
        "ram_total_mib","rss_mib","cpu_c","throttled_hex","step","source","ms","result","confidence")
NAMES = {"wake":"Réveil · DS-CNN et filtre éventuel","command":"Commande · Wav2Vec2 et MLP",
         "execute":"Exécution de la commande","speech":"Réponse audio complète",
         "total":"Fin de capture → fin de réponse"}

def safe(fn):
    try:
        return fn()
    except (OSError, ValueError, KeyError, IndexError, subprocess.SubprocessError):
        return None

def counters():
    fields = Path("/proc/stat").read_text().splitlines()[0].split()
    ticks = list(map(int,fields[1:9]))
    return sum(ticks),ticks[3]+ticks[4]

def usage(a,b):
    if not a or not b or b[0]<=a[0]:
        return None
    return round(max(0,min(100,100*(1-(b[1]-a[1])/(b[0]-a[0])))),1)

def memory(path):
    return {line.split(':')[0]:float(line.split()[1])/1024
            for line in Path(path).read_text().splitlines() if line.endswith(" kB")}

def flags():
    tool=shutil.which("vcgencmd")
    if tool:
        result=subprocess.check_output([tool,"get_throttled"],text=True,timeout=0.6,stderr=subprocess.DEVNULL)
        return hex(int(result.strip().split("=")[1],16))

def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")

def sizes():
    folders = ROOT/"ai/models"
    return {name:round(sum(f.stat().st_size for f in (folders/name).rglob("*") if f.is_file())/1048576,3)
            if (folders/name).is_dir() else None for name in ("wakeword","final_model")}

def summary(rows):
    out={}
    for key,label in NAMES.items():
        values=sorted(x["ms"] for x in rows if x["step"]==key)
        out[key]=dict(label=label,n=len(values),avg=round(sum(values)/len(values),2) if values else None,
                      p95=values[ceil(.95*len(values))-1] if values else None)
    return out

def mode_for(state, ready):
    if not ready:
        return None
    if state == "sleep":
        return "sleep"
    if state in ("awake", "waiting", "listening", "thinking", "talking", "success", "error"):
        return "awake"
    return None


def compare_modes(samples):
    armed = samples[-1]["security"] if samples else None
    out = {}
    for mode in ("sleep", "awake"):
        rows = [r for r in samples if r.get("mode") == mode and r["security"] == armed]
        stats = {"n": len(rows)}
        for key in ("cpu_pct", "process_cpu_pct", "ram_used_mib", "rss_mib", "cpu_c"):
            values = [r[key] for r in rows if r.get(key) is not None]
            stats[key] = sum(values) / len(values) if values else None
        out[mode] = stats
    return out


class Monitor:
    def __init__(self,state,armed,ready=lambda: False):
        self.ready = ready
        self.state,self.armed=state,armed
        self.lock=Lock()
        self.stop=Event()
        self.samples=deque(maxlen=300)
        self.timings=deque(maxlen=500)
        self.models=safe(sizes) or {}
        self.startup=None
        self.worker=Thread(target=self.collect,daemon=True,name="alumo-metrics")

    def start(self,begin):
        self.startup=round(perf_counter()-begin,3)
        self.worker.start()

    def close(self):
        self.stop.set()
        if self.worker.is_alive():
            self.worker.join(timeout=2)

    def add(self,step,ms,source,result="",confidence=None):
        if not isfinite(ms) or ms<0:
            return
        score=float(confidence) if confidence is not None and isfinite(confidence) else None
        row=dict(utc=now(),state=self.state(),step=step,source=source,ms=round(ms,3),
                 result=result,confidence=score)
        with self.lock:
            self.timings.append(row)

    def call(self,step,source,fn,*args):
        start=perf_counter()
        outcome="exception"
        try:
            response=fn(*args)
            if isinstance(response,dict):
                outcome=response.get("type","measurement") if response.get("value") is not None else "unavailable"
            elif step=="speech":
                outcome="ok" if response else "unavailable"
            else:
                outcome=str(response)
            return response
        finally:
            self.add(step,(perf_counter()-start)*1000,source,outcome)

    def collect(self):
        prev=safe(counters)
        wall,cpu=perf_counter(),process_time()
        status=None
        next_check=0
        previous = None
        while not self.stop.wait(2):
            try:
                state, armed, ready = self.state(), self.armed(), self.ready()
                pair = (mode_for(state, ready), armed)
                mode = pair[0] if previous == pair else None
                previous = pair
                current=safe(counters)
                t,p=perf_counter(),process_time()
                process_pct=round(100*(p-cpu)/max(t-wall,1e-6),1)
                mem=safe(lambda:memory("/proc/meminfo")) or {}
                rss=safe(lambda:memory("/proc/self/status")["VmRSS"])
                temp=safe(lambda:int(Path("/sys/class/thermal/thermal_zone0/temp").read_text())/1000)
                if t>=next_check:
                    status=safe(flags)
                    next_check=t+10
                row=dict(utc=now(),state=state,security=armed,mic_ready=ready,mode=mode,
                         cpu_pct=usage(prev,current),process_cpu_pct=process_pct,
                         ram_used_mib=safe(lambda:round(mem["MemTotal"]-mem["MemAvailable"],1)),
                         ram_total_mib=mem.get("MemTotal"),rss_mib=round(rss,1) if rss is not None else None,
                         cpu_c=temp,throttled_hex=status)
                prev,wall,cpu=current,t,p
                with self.lock:
                    self.samples.append(row)
            except Exception as exc:
                print("Mesure système indisponible",type(exc).__name__,flush=True)

    def snapshot(self):
        with self.lock:
            return list(self.samples), list(self.timings)

def register(app,monitor):
    @app.get("/benchmark")
    def benchmark():
        return render_template("benchmark.html")

    @app.get("/api/benchmark")
    def benchmark_api():
        samples,rows=monitor.snapshot()
        return jsonify(modes=compare_modes(samples),samples=samples[-60:],summary=summary(rows),startup=monitor.startup,
                       models=monitor.models,last=rows[-1] if rows else None),200,{"Cache-Control":"no-store"}

    @app.get("/benchmark.csv")
    def benchmark_csv():
        samples,rows=monitor.snapshot()
        buf=io.StringIO()
        writer=csv.DictWriter(buf, fieldnames=KEYS+("startup_s","wakeword_mib","final_model_mib"),delimiter=";")
        writer.writeheader()
        for r in sorted(samples+rows,key=lambda x:x["utc"]):
            writer.writerow(dict(r,startup_s=monitor.startup,wakeword_mib=monitor.models.get("wakeword"),
                                 final_model_mib=monitor.models.get("final_model")))
        prefix = "\ufeffsep=;\r\n" if request.args.get("excel") == "1" else "\ufeff"
        return Response(prefix+buf.getvalue(),mimetype="text/csv",headers={
            "Content-Disposition":"attachment; filename=alumo-benchmark.csv","Cache-Control":"no-store"})
