import logging
import os
import secrets
from contextlib import asynccontextmanager

import httpx
import psycopg
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from psycopg.rows import dict_row


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s cases-service: %(message)s")
logger = logging.getLogger(__name__)

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:1234@db:5432/app")
SKINS_SERVICE_URL = os.getenv("SKINS_SERVICE_URL", "http://skins-service:8002")
INVENTORY_SERVICE_URL = os.getenv("INVENTORY_SERVICE_URL", "http://inventory-service:8003")

CASE_ID = 1
CASE_NAME = "IDrop Starter Case"
CASE_PRICE_RUB = 1000
COMMON_LIMIT = 7000
MID_LIMIT = 9600


@asynccontextmanager
async def lifespan(app: FastAPI):
    with psycopg.connect(DATABASE_URL) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS case_openings (
                id SERIAL PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                case_id INTEGER NOT NULL,
                inventory_item_id INTEGER NOT NULL REFERENCES inventory(id) ON DELETE CASCADE,
                skin_id INTEGER NOT NULL REFERENCES skins(id),
                tier VARCHAR(30) NOT NULL,
                roll INTEGER NOT NULL,
                case_price_rub INTEGER NOT NULL,
                reward_price_rub NUMERIC(10, 2) NOT NULL,
                opened_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """)
    logger.info("Cases Service is ready; case price=%s RUB", CASE_PRICE_RUB)
    yield


app = FastAPI(title="IDrop Cases Service", version="1.0.0")


class CaseOpenRequest(BaseModel):
    user_id: int = Field(gt=0)


@app.get("/health")
def health():
    return {"service": "cases", "status": "OK"}


@app.get("/api/cases")
def list_cases():
    return [{
        "id": CASE_ID,
        "name": CASE_NAME,
        "price_rub": CASE_PRICE_RUB,
        "odds": [
            {"tier": "common", "chance_percent": 70, "reward_price": "less than 1000 RUB"},
            {"tier": "premium", "chance_percent": 26, "reward_price": "1200-1300 RUB"},
            {"tier": "jackpot", "chance_percent": 4, "reward_price": "more than 2000 RUB"},
        ],
        "real_payment": False,
    }]


@app.post("/api/cases/{case_id}/open", status_code=201)
async def open_case(case_id: int, request: CaseOpenRequest):
    if case_id != CASE_ID:
        raise HTTPException(status_code=404, detail="Case not found")

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            catalog_response = await client.get(f"{SKINS_SERVICE_URL}/api/skins")
            catalog_response.raise_for_status()
            catalog = catalog_response.json()
    except httpx.RequestError:
        logger.exception("Could not contact Skins Service")
        raise HTTPException(status_code=503, detail="Skins Service is unavailable")
    except httpx.HTTPStatusError:
        logger.exception("Skins Service returned an error")
        raise HTTPException(status_code=502, detail="Skins Service returned an error")

    common_pool = [skin for skin in catalog if float(skin["price"]) < 1000]
    premium_pool = [
        skin for skin in catalog
        if 1200 <= float(skin["price"]) <= 1300
    ]
    jackpot_pool = [skin for skin in catalog if float(skin["price"]) > 2000]

    pools = {
        "common": (common_pool, 70),
        "premium": (premium_pool, 26),
        "jackpot": (jackpot_pool, 4),
    }

    roll = secrets.randbelow(10000)
    if roll < COMMON_LIMIT:
        tier = "common"
    elif roll < MID_LIMIT:
        tier = "premium"
    else:
        tier = "jackpot"

    selected_pool, chance = pools[tier]
    if not selected_pool:
        logger.error("Reward pool '%s' is empty. Check demo skin prices.", tier)
        raise HTTPException(status_code=500, detail=f"Reward pool '{tier}' is empty")

    reward = secrets.choice(selected_pool)
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            inventory_response = await client.post(
                f"{INVENTORY_SERVICE_URL}/api/inventory",
                json={"user_id": request.user_id, "skin_id": reward["id"]},
            )
            if inventory_response.status_code == 404:
                raise HTTPException(status_code=404, detail="User or reward skin not found")
            inventory_response.raise_for_status()
            inventory_item = inventory_response.json()
    except HTTPException:
        raise
    except httpx.RequestError:
        logger.exception("Could not contact Inventory Service")
        raise HTTPException(status_code=503, detail="Inventory Service is unavailable")
    except httpx.HTTPStatusError:
        logger.exception("Inventory Service returned an error")
        raise HTTPException(status_code=502, detail="Inventory Service returned an error")

    reward_price = float(reward["price"])
    net_result = round(reward_price - CASE_PRICE_RUB, 2)

    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as connection:
        opening = connection.execute(
            """
            INSERT INTO case_openings
                (user_id, case_id, inventory_item_id, skin_id, tier, roll,
                 case_price_rub, reward_price_rub)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id, opened_at
            """,
            (
                request.user_id,
                CASE_ID,
                inventory_item["id"],
                reward["id"],
                tier,
                roll,
                CASE_PRICE_RUB,
                reward_price,
            ),
        ).fetchone()

    logger.info(
        "User %s opened case %s: tier=%s chance=%s%% reward=%s value=%s RUB net=%s RUB",
        request.user_id,
        CASE_ID,
        tier,
        chance,
        reward["name"],
        reward_price,
        net_result,
    )

    return {
        "opening_id": opening["id"],
        "case": {"id": CASE_ID, "name": CASE_NAME, "price_rub": CASE_PRICE_RUB},
        "roll": roll,
        "tier": tier,
        "chance_percent": chance,
        "reward": {
            "id": reward["id"],
            "name": reward["name"],
            "price_rub": reward_price,
        },
        "net_result_rub": net_result,
        "inventory_item_id": inventory_item["id"],
        "opened_at": opening["opened_at"],
        "notice": "Учебная симуляция. Реальные деньги не списываются.",
    }


@app.get("/api/cases/{case_id}/history/{user_id}")
def case_history(case_id: int, user_id: int):
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as connection:
        rows = connection.execute(
            """
            SELECT case_openings.id, case_openings.user_id, case_openings.case_id,
                   case_openings.tier, case_openings.roll,
                   case_openings.case_price_rub, case_openings.reward_price_rub,
                   skins.name AS skin_name, case_openings.opened_at
            FROM case_openings
            JOIN skins ON skins.id = case_openings.skin_id
            WHERE case_openings.case_id = %s AND case_openings.user_id = %s
            ORDER BY case_openings.id DESC
            """,
            (case_id, user_id),
        ).fetchall()
    return rows
