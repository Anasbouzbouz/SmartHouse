
from flask import Flask, render_template
from flask_sock import Sock

# Creer le serveur Flask
app = Flask(__name__)

# Activer WebSocket
sock = Sock(app)


# Page principale
@app.route("/")
def home():
    return render_template("mobile.html")


# Route de verification
@app.route("/status")
def status():
    return {
        "assistant": "AmiNas",
        "status": "connected"
    }


# Demarrer le serveur
if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False
    )
