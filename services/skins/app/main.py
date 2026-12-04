import logging
import os
from contextlib import asynccontextmanager

import psycopg
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from psycopg.rows import dict_row


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s skins-service: %(message)s")
logger = logging.getLogger(__name__)

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:1234@db:5432/app")

DEMO_SKINS = [
    ("P250 | Sand Dune", 250.00),
    ("MP9 | Capillary", 500.00),
    ("AK-47 | Redline", 850.00),
    ("AWP | Asiimov", 1250.00),
    ("M4A1-S | Hyper Beast", 1280.00),
    ("Karambit | Doppler", 2300.00),
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    with psycopg.connect(DATABASE_URL) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS skins (
                id SERIAL PRIMARY KEY,
                name VARCHAR(200) NOT NULL UNIQUE,
                price NUMERIC(10, 2) NOT NULL CHECK (price >= 0)
            )
        """)
        with connection.cursor() as cursor:
            cursor.executemany(
            "INSERT INTO skins (name, price) VALUES (%s, %s) "
            "ON CONFLICT (name) DO UPDATE SET price = EXCLUDED.price",
            DEMO_SKINS,
        )
    logger.info("Skins Service is ready; demo catalog has %s items", len(DEMO_SKINS))
    yield


app = FastAPI(title="IDrop Skins Service", version="1.0.0", lifespan=lifespan)


class SkinCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    price: float = Field(ge=0)


@app.get("/health")
def health():
    return {"service": "skins", "status": "OK"}


@app.get("/api/skins")
def list_skins():
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as connection:
        rows = connection.execute(
            "SELECT id, name, price FROM skins ORDER BY id"
        ).fetchall()
    return rows


@app.post("/api/skins", status_code=201)
def create_skin(skin: SkinCreate):
    try:
        with psycopg.connect(DATABASE_URL, row_factory=dict_row) as connection:
            row = connection.execute(
                "INSERT INTO skins (name, price) VALUES (%s, %s) "
                "RETURNING id, name, price",
                (skin.name, skin.price),
            ).fetchone()
    except psycopg.errors.UniqueViolation:
        raise HTTPException(status_code=409, detail="Skin already exists")
    logger.info("Created skin id=%s name=%s", row["id"], row["name"])
    return row


@app.get("/api/skins/{skin_id}")
@app.get("/internal/skins/{skin_id}")
def get_skin(skin_id: int):
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as connection:
        row = connection.execute(
            "SELECT id, name, price FROM skins WHERE id = %s",
            (skin_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Skin not found")
    return row

