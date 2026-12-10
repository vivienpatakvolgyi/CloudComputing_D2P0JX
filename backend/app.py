import json
import os
import time

from flask import Flask, jsonify, request
from redis import Redis, RedisError


REDIS_HOST = os.environ.get("REDIS_HOST", "redis-server")
REDIS_PORT = int(os.environ.get("REDIS_PORT", "6379"))
HISTORY_LIMIT = int(os.environ.get("HISTORY_LIMIT", "20"))


def _read_secret(path, default=None):
    try:
        with open(path, "r") as f:
            return f.read().strip()
    except FileNotFoundError:
        return default

REDIS_PASSWORD = _read_secret("/run/secrets/redis_password", default=None)

ALLOWED_SENSOR_TYPES = {"door", "temperature", "camera_online"}
ALLOWED_ACTUATOR_ACTIONS = {"lock", "unlock"}

redis = Redis(
    host=REDIS_HOST,
    port=REDIS_PORT,
    password=REDIS_PASSWORD,
    db=0,
    socket_connect_timeout=2,
    socket_timeout=2,
    decode_responses=True,
)

app = Flask(__name__)


@app.route("/healthz")
def healthz():
    """Swarm healthcheck végpont: csak akkor 200, ha a Redis is elérhető."""
    try:
        redis.ping()
        return jsonify(status="ok"), 200
    except RedisError:
        return jsonify(status="redis unreachable"), 503


@app.route("/api/sensor", methods=["POST"])
def post_sensor():
    data = request.get_json(silent=True) or {}
    sensor_type = data.get("type")
    value = data.get("value")

    if sensor_type not in ALLOWED_SENSOR_TYPES:
        return jsonify(error=f"unknown sensor type: {sensor_type}"), 400
    if value is None:
        return jsonify(error="missing 'value'"), 400

    event = {
        "kind": "sensor",
        "type": sensor_type,
        "value": value,
        "timestamp": time.time(),
    }

    try:
        redis.hset("latest_status", sensor_type, json.dumps(event))
        redis.lpush("history", json.dumps(event))
        redis.ltrim("history", 0, HISTORY_LIMIT - 1)
    except RedisError as e:
        return jsonify(error=f"storage error: {e}"), 503

    return jsonify(event), 201


@app.route("/api/actuator", methods=["POST"])
def post_actuator():
    data = request.get_json(silent=True) or {}
    action = data.get("action")

    if action not in ALLOWED_ACTUATOR_ACTIONS:
        return jsonify(error=f"unknown actuator action: {action}"), 400

    event = {
        "kind": "actuator",
        "type": "door_lock",
        "value": action,
        "timestamp": time.time(),
    }

    try:
        redis.hset("latest_status", "door_lock", json.dumps(event))
        redis.lpush("history", json.dumps(event))
        redis.ltrim("history", 0, HISTORY_LIMIT - 1)
    except RedisError as e:
        return jsonify(error=f"storage error: {e}"), 503

    return jsonify(event), 201


@app.route("/api/status")
def get_status():
    try:
        raw = redis.hgetall("latest_status")
    except RedisError as e:
        return jsonify(error=f"storage error: {e}"), 503

    return jsonify({k: json.loads(v) for k, v in raw.items()})


@app.route("/api/history")
def get_history():
    limit = min(int(request.args.get("limit", HISTORY_LIMIT)), HISTORY_LIMIT)
    try:
        raw = redis.lrange("history", 0, limit - 1)
    except RedisError as e:
        return jsonify(error=f"storage error: {e}"), 503

    return jsonify([json.loads(item) for item in raw])


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
