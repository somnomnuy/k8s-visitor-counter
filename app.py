import os, socket, time
import redis
from flask import Flask, Response, request, g
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST

app = Flask(__name__)
db = redis.Redis(host=os.getenv("REDIS_HOST", "localhost"), port=6379)

REQS = Counter("http_requests_total", "Total HTTP requests", ["method", "endpoint", "status"])
LAT = Histogram("http_request_duration_seconds", "Request latency", ["endpoint"])
SKIP = ("/metrics", "/livez", "/readyz")

@app.before_request
def start_timer():
    g.t = time.time()

@app.after_request
def record(resp):
    if request.path not in SKIP:
        ep = request.url_rule.rule if request.url_rule else "unknown"
        REQS.labels(request.method, ep, resp.status_code).inc()
        LAT.labels(ep).observe(time.time() - g.t)
    return resp

@app.route("/")
def index():
    count = db.incr("visits")
    title = os.getenv("APP_TITLE", "Hello")
    return f"<h1>{title}</h1><p>Visits: {count}</p><p>Pod: {socket.gethostname()}</p>"

@app.route("/error")
def error():          # ไว้จำลอง error ตอนทดสอบ alert
    return "boom", 500

@app.route("/livez")
def livez():
    return "ok"

@app.route("/readyz")
def readyz():
    db.ping()
    return "ready"

@app.route("/metrics")
def metrics():
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)