"""Comparaison hors ligne de trois réglages de la voix française SIWIS."""
import argparse
import json
import math
from pathlib import Path
import shutil
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / 'audio/voices/fr_FR-siwis-medium.onnx'
PRESETS = {
    1: ("Naturelle", []),
    2: ("Claire et dynamique", ["pitch","55","tempo","1.04","equalizer","2900","1q","2"]),
    3: ("Futuriste, léger écho", ["pitch","-45","tempo","0.97","equalizer","2200","1q","2",
                                "echo","0.85","0.9","28","0.18"]),
}

def phrase(t,h):
    def say(x):
        whole,dec = f"{abs(x):.1f}".split(".")
        return ("moins " if x<0 else "") + whole + (" virgule "+dec if dec!="0" else "")
    if not all(type(x) in (float,int) and math.isfinite(x) for x in (t,h)) or not 0<=h<=100:
        raise ValueError("Mesures indisponibles. Vérifiez le DHT22 et réessayez dans 3 secondes.")
    unit = "degré" if abs(t)==1 else "degrés"
    return f"La température est de {say(t)} {unit} Celsius. Le taux d'humidité est de {say(h)} pour cent."

def measure(host):
    ctx=ssl.create_default_context(cafile=str(ROOT/"web/certs/ca.crt"))
    client=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPSHandler(context=ctx))
    with client.open(f"https://{host}:8443/api/sensors",timeout=6) as resp:
        d=json.load(resp)
    return d.get("temperature"),d.get("humidity")

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--host",default="192.168.137.79")
    ap.add_argument("--demo",action="store_true",help="Utiliser des chiffres fictifs sans Flask")
    ap.add_argument("--voix",type=int,choices=PRESETS,help="Écouter un seul réglage")
    args=ap.parse_args()
    for p in (MODEL,Path(str(MODEL)+".json")):
        if not p.is_file(): raise FileNotFoundError(str(p))
    for cmd in ("sox","pw-play"):
        if not shutil.which(cmd): raise FileNotFoundError(cmd+" absent")
    t,h=(23.4,65.2) if args.demo else measure(args.host)
    text=phrase(t,h)
    print("Exemple fictif" if args.demo else "Dernières mesures du serveur",text,flush=True)
    with tempfile.TemporaryDirectory() as folder:
        raw=str(Path(folder)/"siwis.wav")
        subprocess.run([sys.executable,"-m","piper","--model",str(MODEL),"--output_file",raw],
                       input=text+"\n",text=True,encoding="utf8",check=True,timeout=60)
        for i,(label,effects) in PRESETS.items():
            if args.voix and i!=args.voix: continue
            print(f"Voix {i} — {label}",flush=True)
            out=str(Path(folder)/f"alumo{i}.wav")
            subprocess.run(["sox",raw,out,"gain","-6",*effects,"norm","-3"],check=True,timeout=20)
            subprocess.run(["pw-play",out],check=True,timeout=30)
            time.sleep(1)

if __name__=="__main__":
    try: main()
    except (OSError,ValueError,subprocess.SubprocessError) as exc:
        sys.exit(f"Test interrompu : {exc}")
