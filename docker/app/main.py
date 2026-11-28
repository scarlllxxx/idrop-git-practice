from fastapi import FastAPI, HTTPException
import os

import psycopg
import redis

app = FastAPI(title="IDrop API", version="0.1.0")

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://idrop:idrop_pass@db:5432/idrop",
)
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379")

# Демонстрационные данные. Это не реальные цены торговой площадки.
skins = [
    {"id": 1, "name": "AK-47 | Redline", "price": 25.50},
    {"id": 2, "name": "AWP | Asiimov", "price": 120.00},
    {"id": 3, "name": "M4A4 | Howl", "price": 950.00},
]


@app.get("/")
def home():
    return {"message": "IDrop API is running"}


@app.get("/health")
def health():
    return {"status": "OK"}


@app.get("/api/skins")
def get_skins():
    return skins


@app.get("/api/skins/{skin_id}")
def get_skin(skin_id: int):
    for skin in skins:
        if skin["id"] == skin_id:
            return skin
    raise HTTPException(status_code=404, detail="Skin not found")


@app.get("/api/status")
def status():
    result = {"api": "OK"}

    try:
        with psycopg.connect(DATABASE_URL, connect_timeout=3):
            result["postgresql"] = "OK"
    except Exception as error:
        result["postgresql"] = f"ERROR: {error}"

    try:
        client = redis.Redis.from_url(
            REDIS_URL,
            socket_connect_timeout=3,
            decode_responses=True,
        )
        client.ping()
        result["redis"] = "OK"
    except Exception as error:
        result["redis"] = f"ERROR: {error}"

    return result


@app.get("/api/cache/{key}")
def get_cache(key: str):
    client = redis.Redis.from_url(REDIS_URL, decode_responses=True)
    return {"key": key, "value": client.get(key)}


@app.put("/api/cache/{key}")
def set_cache(key: str, value: str):
    client = redis.Redis.from_url(REDIS_URL, decode_responses=True)
    client.set(key, value)
    return {"message": "Saved", "key": key, "value": value}
