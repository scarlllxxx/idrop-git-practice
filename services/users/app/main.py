import logging
import os
from contextlib import asynccontextmanager

import psycopg
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from psycopg.rows import dict_row


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s users-service: %(message)s")
logger = logging.getLogger(__name__)

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:1234@db:5432/app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    with psycopg.connect(DATABASE_URL) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                username VARCHAR(80) NOT NULL UNIQUE,
                email VARCHAR(200) NOT NULL UNIQUE,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """)
    logger.info("Users Service is ready")
    yield


app = FastAPI(title="IDrop Users Service", version="1.0.0", lifespan=lifespan)


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=80)
    email: str = Field(min_length=5, max_length=200)


@app.get("/health")
def health():
    return {"service": "users", "status": "OK"}


@app.get("/api/users")
def list_users():
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as connection:
        rows = connection.execute(
            "SELECT id, username, email, created_at FROM users ORDER BY id"
        ).fetchall()
    return rows


@app.post("/api/users", status_code=201)
def create_user(user: UserCreate):
    try:
        with psycopg.connect(DATABASE_URL, row_factory=dict_row) as connection:
            row = connection.execute(
                "INSERT INTO users (username, email) VALUES (%s, %s) "
                "RETURNING id, username, email, created_at",
                (user.username, user.email),
            ).fetchone()
    except psycopg.errors.UniqueViolation:
        raise HTTPException(status_code=409, detail="Username or email already exists")
    logger.info("Created user id=%s username=%s", row["id"], row["username"])
    return row


@app.get("/api/users/{user_id}")
@app.get("/internal/users/{user_id}")
def get_user(user_id: int):
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as connection:
        row = connection.execute(
            "SELECT id, username, email, created_at FROM users WHERE id = %s",
            (user_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="User not found")
    return row
