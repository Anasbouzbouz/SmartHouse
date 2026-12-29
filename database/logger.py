"""Journal ALUMO. Les producteurs ne font aucune écriture sur la carte SD."""
from contextlib import closing
from datetime import datetime, timezone, timedelta
import csv
import io
import logging
from logging.handlers import RotatingFileHandler
import math
from pathlib import Path
from queue import Queue, Full, Empty
import sqlite3
from threading import Thread, Event
import time

ROOT = Path(__file__).resolve().parents[1]
TYPES = {"measurements": "Mesures", "commands": "Commandes", "events": "Système",
         "security_events": "Sécurité", "ai_metrics": "IA", "errors": "Erreurs"}
FIELDS = ("utc", "category", "source", "action", "result", "temperature_c",
          "humidity_pct", "distance_cm", "confidence", "latency_ms")
SCHEMA = """
CREATE TABLE IF NOT EXISTS journal(
 id INTEGER PRIMARY KEY, utc TEXT NOT NULL, category TEXT NOT NULL,
 source TEXT NOT NULL, action TEXT NOT NULL, result TEXT NOT NULL,
 temperature_c REAL, humidity_pct REAL, distance_cm REAL,
 confidence REAL, latency_ms REAL);
CREATE INDEX IF NOT EXISTS journal_time ON journal(utc);
CREATE INDEX IF NOT EXISTS journal_type_time ON journal(category,utc);
"""
INSERT = "INSERT INTO journal (" + ",".join(FIELDS) + ") VALUES (?,?,?,?,?,?,?,?,?,?)"

def finite(value):
    if value is None:
        return None
    x = float(value)
    return x if math.isfinite(x) else None

class Journal:
    def __init__(self, root=ROOT, interval=30):
        self.db = Path(root) / "database/alumo.db"
        self.log = logging.Logger("alumo")
        self.interval = interval
        self.q = Queue(2048)
        self.stop = Event()
        self.dropped = 0
        self.ready = False
        self.sampler = None
        try:
            self.db.parent.mkdir(parents=True, exist_ok=True)
            logs = Path(root) / "logs"
            logs.mkdir(exist_ok=True)
            handler = RotatingFileHandler(logs/"alumo.log", maxBytes=512000,
                                          backupCount=2, encoding="utf8")
            handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
            self.log.addHandler(handler)
            with closing(sqlite3.connect(self.db)) as db:
                db.execute("PRAGMA journal_mode=WAL")
                db.executescript(SCHEMA)
                # Une table chronologique et six vues SQL pour les analyses.
                for kind in TYPES:
                    db.execute(f"CREATE VIEW IF NOT EXISTS {kind} AS SELECT * FROM journal WHERE category='{kind}'")
                db.commit()
            self.writer = Thread(target=self._write, daemon=True, name="journal-sqlite")
            self.writer.start()
            self.ready = True
        except (OSError, sqlite3.Error) as exc:
            print("Journal indisponible :", exc, flush=True)

    def add(self, category, action, source="système", result="", *,
            t=None, h=None, d=None, confidence=None, ms=None):
        if not self.ready:
            return
        try:
            self.q.put_nowait((datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                category, source, action, str(result)[:180], finite(t), finite(h),
                finite(d), finite(confidence), finite(ms)))
        except (Full, ValueError, TypeError, OverflowError):
            self.dropped += 1

    def socket_closed(self, exc):
        code = getattr(exc, "reason", None)
        if code in (1000, 1001, 1005):
            result = "Sans code (1005)" if code == 1005 else str(int(code))
            self.add("events", "Fermeture WebSocket", result=result)
        else:
            action = f"Flux audio ({int(code)})" if isinstance(code, int) else "Flux audio"
            self.error(action, exc)

    def error(self, action, exc):
        self.add("errors", action, result=type(exc).__name__)

    def _write(self):
        prune_at = 0
        while True:
            row = self.q.get()
            if row is None:
                return
            batch = [row]
            closing_now = False
            for _ in range(99):
                try:
                    other = self.q.get_nowait()
                except Empty:
                    break
                if other is None:
                    closing_now = True
                    break
                batch.append(other)
            try:
                with closing(sqlite3.connect(self.db, timeout=1)) as db, db:
                    db.executemany(INSERT, batch)
                    if time.monotonic() >= prune_at:
                        cutoff = datetime.now(timezone.utc)-timedelta(days=30)
                        db.execute("DELETE FROM journal WHERE utc < ?", (cutoff.isoformat(),))
                        db.execute("DELETE FROM journal WHERE id <= (SELECT id FROM journal ORDER BY id DESC LIMIT 1 OFFSET 100000)")
                        prune_at = time.monotonic()+3600
                for r in batch:
                    if r[1] != "measurements":
                        self.log.info("%s %s %s %s", *r[1:5])
            except sqlite3.Error as exc:
                self.dropped += len(batch)
                self.log.error("SQLite %s", exc)
            if closing_now:
                return

    def start(self, sensors):
        if not self.ready:
            return
        self.add("events","Démarrage du serveur")
        def sample():
            while not self.stop.is_set():
                try:
                    data = sensors.journal_snapshot()
                    self.add("measurements", "Relevé", "capteurs", data["status"],
                             t=data["temperature"],h=data["humidity"],d=data["distance"])
                except Exception as exc:
                    self.error("Relevé des capteurs",exc)
                self.stop.wait(self.interval)
        self.sampler = Thread(target=sample, daemon=True, name="journal-mesures")
        self.sampler.start()

    def close(self):
        if not self.ready:
            return
        self.stop.set()
        if self.sampler:
            self.sampler.join(timeout=4)
        self.add("events","Arrêt du serveur")
        self.ready = False
        try:
            self.q.put(None,timeout=2)
        except Full:
            return
        self.writer.join(timeout=5)
        for handler in self.log.handlers:
            handler.close()

    def rows(self, kind="", day="", page=None):
        clauses, args = [], []
        if kind:
            if kind not in TYPES:
                raise ValueError
            clauses.append("category=?")
            args.append(kind)
        if day:
            date = datetime.strptime(day,"%Y-%m-%d").date()
            clauses.append("utc>=? AND utc<?")
            args.extend([date.isoformat(),(date+timedelta(days=1)).isoformat()])
        sql = "SELECT "+",".join(FIELDS)+" FROM journal"
        if clauses:
            sql += " WHERE "+" AND ".join(clauses)
        sql += " ORDER BY id DESC"
        if page is not None:
            sql += " LIMIT 51 OFFSET ?"
            args.append(page*50)
        with closing(sqlite3.connect(self.db.as_uri()+"?mode=ro",uri=True,timeout=1)) as db:
            db.row_factory = sqlite3.Row
            yield from db.execute(sql,args)

def register(app, journal):
    from flask import render_template, request, Response, abort
    @app.get("/history")
    @app.get("/history.csv")
    def history():
        kind = request.args.get("type","")
        day = request.args.get("date","")
        if not journal.ready:
            abort(503)
        try:
            page = int(request.args.get("page","0"))
            if not 0 <= page <= 10000:
                raise ValueError
            rows = list(journal.rows(kind,day,page))
        except (ValueError,OverflowError):
            abort(400)
        except sqlite3.Error:
            abort(503)
        if request.path.endswith(".csv"):
            excel = request.args.get("excel") == "1"
            def export():
                buf = io.StringIO()
                writer = csv.writer(buf,delimiter=";")
                yield "\ufeffsep=;\r\n" if excel else "\ufeff"
                writer.writerow(FIELDS)
                yield buf.getvalue()
                for row in journal.rows(kind,day):
                    buf.seek(0)
                    buf.truncate()
                    writer.writerow(["'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")) else v for v in row])
                    yield buf.getvalue()
            resp = Response(export(),mimetype="text/csv")
            resp.headers["Content-Disposition"] = "attachment; filename=alumo.csv"
        else:
            resp = Response(render_template("history.html", rows=rows[:50], kinds=TYPES,
                kind=kind,day=day,page=page,more=len(rows)>50,dropped=journal.dropped))
        resp.headers["Cache-Control"]="no-store"
        return resp
