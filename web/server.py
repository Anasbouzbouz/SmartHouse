
from flask import Flask, render_template
from flask_sock import Sock
from pathlib import Path

app = Flask(__name__)
sock = Sock(app)

# Chemin vers les certificats
BASE_DIR = Path(__file__).resolve().parent
CERT_DIR = BASE_DIR / "certs"


@app.route("/")
def home():
    return render_template("mobile.html")


@app.route("/status")
def status():
    return {
        "assistant": "AmiNas",
        "status": "connected"
    }


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=8443,
        ssl_context=(
            str(CERT_DIR / "server.crt"),
            str(CERT_DIR / "server.key")
        ),
        debug=False
    )
