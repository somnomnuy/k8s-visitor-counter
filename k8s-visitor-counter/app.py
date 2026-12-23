import os, socket
import redis
from flask import Flask

app = Flask(__name__)
db = redis.Redis(host=os.getenv("REDIS_HOST", "localhost"), port=6379)

@app.route("/")
def index():
    count = db.incr("visits")
    title = os.getenv("APP_TITLE", "Hello")
    return f"<h1>{title}</h1><p>Visits: {count}</p><p>Pod: {socket.gethostname()}</p>"

@app.route("/livez")
def livez():
    return "ok"

@app.route("/readyz")
def readyz():
    db.ping()
    return "ready"