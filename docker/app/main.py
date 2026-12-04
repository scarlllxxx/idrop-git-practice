from contextlib import asynccontextmanager
import os

import psycopg
from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, Field
from psycopg.rows import dict_row


DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://postgres:1234@db:5432/app",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    with psycopg.connect(DATABASE_URL) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS skins (
                id SERIAL PRIMARY KEY,
                name VARCHAR(200) NOT NULL,
                price NUMERIC(10, 2) NOT NULL CHECK (price >= 0)
            )
        """)
    yield


app = FastAPI(title="IDrop API", version="0.2.0", lifespan=lifespan)


class SkinCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    price: float = Field(ge=0)


class SkinUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    price: float = Field(ge=0)


@app.get("/")
def home():
    return {"message": "IDrop API is running"}


@app.get("/health")
def health():
    return {"status": "OK"}


@app.get("/api/skins")
def get_skins():
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as connection:
        rows = connection.execute(
            "SELECT id, name, price FROM skins ORDER BY id"
        ).fetchall()
    return rows


@app.post("/api/skins", status_code=201)
def create_skin(skin: SkinCreate):
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as connection:
        row = connection.execute(
            "INSERT INTO skins (name, price) VALUES (%s, %s) "
            "RETURNING id, name, price",
            (skin.name, skin.price),
        ).fetchone()
    return row


@app.get("/api/skins/{skin_id}")
def get_skin(skin_id: int):
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as connection:
        row = connection.execute(
            "SELECT id, name, price FROM skins WHERE id = %s",
            (skin_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Skin not found")
    return row


@app.put("/api/skins/{skin_id}")
def update_skin(skin_id: int, skin: SkinUpdate):
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as connection:
        row = connection.execute(
            "UPDATE skins SET name = %s, price = %s WHERE id = %s "
            "RETURNING id, name, price",
            (skin.name, skin.price, skin_id),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Skin not found")
    return row


@app.delete("/api/skins/{skin_id}", status_code=204)
def delete_skin(skin_id: int):
    with psycopg.connect(DATABASE_URL) as connection:
        cursor = connection.execute(
            "DELETE FROM skins WHERE id = %s",
            (skin_id,),
        )
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="Skin not found")
    return Response(status_code=204)


@app.get("/api/status")
def status():
    try:
        with psycopg.connect(DATABASE_URL, connect_timeout=3):
            return {"api": "OK", "postgresql": "OK"}
    except Exception as error:
        return {"api": "OK", "postgresql": f"ERROR: {error}"}
