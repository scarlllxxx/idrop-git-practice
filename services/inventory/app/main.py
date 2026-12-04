import logging
import os
from contextlib import asynccontextmanager

import httpx
import psycopg
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from psycopg.rows import dict_row


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s inventory-service: %(message)s")
logger = logging.getLogger(__name__)

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:1234@db:5432/app")
USERS_SERVICE_URL = os.getenv("USERS_SERVICE_URL", "http://users-service:8001")
SKINS_SERVICE_URL = os.getenv("SKINS_SERVICE_URL", "http://skins-service:8002")


@asynccontextmanager
async def lifespan(app: FastAPI):
    with psycopg.connect(DATABASE_URL) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS inventory (
                id SERIAL PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                skin_id INTEGER NOT NULL REFERENCES skins(id) ON DELETE CASCADE,
                added_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """)
    logger.info("Inventory Service is ready")
    yield


app = FastAPI(title="IDrop Inventory Service", version="1.0.0", lifespan=lifespan)


class InventoryCreate(BaseModel):
    user_id: int = Field(gt=0)
    skin_id: int = Field(gt=0)


@app.get("/health")
def health():
    return {"service": "inventory", "status": "OK"}


@app.post("/api/inventory", status_code=201)
async def add_to_inventory(item: InventoryCreate):
    timeout = httpx.Timeout(5.0)
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            user_response = await client.get(
                f"{USERS_SERVICE_URL}/internal/users/{item.user_id}"
            )
            if user_response.status_code == 404:
                raise HTTPException(status_code=404, detail="User not found")
            user_response.raise_for_status()

            skin_response = await client.get(
                f"{SKINS_SERVICE_URL}/internal/skins/{item.skin_id}"
            )
            if skin_response.status_code == 404:
                raise HTTPException(status_code=404, detail="Skin not found")
            skin_response.raise_for_status()
    except HTTPException:
        raise
    except httpx.RequestError:
        logger.exception("Could not contact Users Service or Skins Service")
        raise HTTPException(status_code=503, detail="A dependent service is unavailable")
    except httpx.HTTPStatusError:
        logger.exception("A dependent service returned an error")
        raise HTTPException(status_code=502, detail="A dependent service returned an error")

    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as connection:
        row = connection.execute(
            "INSERT INTO inventory (user_id, skin_id) VALUES (%s, %s) "
            "RETURNING id, user_id, skin_id, added_at",
            (item.user_id, item.skin_id),
        ).fetchone()

    logger.info(
        "Added skin_id=%s to user_id=%s after HTTP validation by users and skins services",
        item.skin_id,
        item.user_id,
    )
    return row


@app.get("/api/inventory/{user_id}")
def get_inventory(user_id: int):
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as connection:
        rows = connection.execute(
            """
            SELECT inventory.id, inventory.user_id, inventory.skin_id,
                   skins.name AS skin_name, skins.price, inventory.added_at
            FROM inventory
            JOIN skins ON skins.id = inventory.skin_id
            WHERE inventory.user_id = %s
            ORDER BY inventory.id
            """,
            (user_id,),
        ).fetchall()
    return rows
