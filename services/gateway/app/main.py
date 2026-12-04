import asyncio
import logging
import os

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s api-gateway: %(message)s")
logger = logging.getLogger(__name__)

USERS_SERVICE_URL = os.getenv("USERS_SERVICE_URL", "http://users-service:8001")
SKINS_SERVICE_URL = os.getenv("SKINS_SERVICE_URL", "http://skins-service:8002")
INVENTORY_SERVICE_URL = os.getenv("INVENTORY_SERVICE_URL", "http://inventory-service:8003")
CASES_SERVICE_URL = os.getenv("CASES_SERVICE_URL", "http://cases-service:8004")

app = FastAPI(title="IDrop API Gateway", version="1.0.0")


@app.get("/")
def home():
    return {"message": "IDrop API Gateway is running"}


@app.get("/health")
def health():
    return {"service": "gateway", "status": "OK"}


async def forward_request(request: Request, target_url: str):
    headers = {}
    if request.headers.get("content-type"):
        headers["content-type"] = request.headers["content-type"]

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            backend_response = await client.request(
                request.method,
                target_url,
                content=await request.body(),
                headers=headers,
            )
    except httpx.RequestError:
        logger.exception("Downstream service is unavailable: %s", target_url)
        return JSONResponse(
            status_code=502,
            content={"detail": "A downstream service is unavailable"},
        )

    logger.info("%s %s -> %s", request.method, request.url.path, backend_response.status_code)
    return Response(
        content=backend_response.content,
        status_code=backend_response.status_code,
        media_type=backend_response.headers.get("content-type", "application/json"),
    )


@app.api_route("/api/users", methods=["GET", "POST"])
async def users(request: Request):
    return await forward_request(request, f"{USERS_SERVICE_URL}/api/users")


@app.get("/api/users/{user_id}")
async def user_details(user_id: int, request: Request):
    return await forward_request(request, f"{USERS_SERVICE_URL}/api/users/{user_id}")


@app.get("/api/skins")
async def skins(request: Request):
    return await forward_request(request, f"{SKINS_SERVICE_URL}/api/skins")


@app.api_route("/api/skins/{skin_id}", methods=["GET"])
async def skin_details(skin_id: int, request: Request):
    return await forward_request(request, f"{SKINS_SERVICE_URL}/api/skins/{skin_id}")


@app.post("/api/inventory")
async def add_inventory(request: Request):
    return await forward_request(request, f"{INVENTORY_SERVICE_URL}/api/inventory")


@app.get("/api/inventory/{user_id}")
async def user_inventory(user_id: int, request: Request):
    return await forward_request(request, f"{INVENTORY_SERVICE_URL}/api/inventory/{user_id}")


@app.get("/api/cases")
async def list_cases(request: Request):
    return await forward_request(request, f"{CASES_SERVICE_URL}/api/cases")


@app.post("/api/cases/{case_id}/open")
async def open_case(case_id: int, request: Request):
    return await forward_request(request, f"{CASES_SERVICE_URL}/api/cases/{case_id}/open")


@app.get("/api/cases/{case_id}/history/{user_id}")
async def case_history(case_id: int, user_id: int, request: Request):
    return await forward_request(
        request, f"{CASES_SERVICE_URL}/api/cases/{case_id}/history/{user_id}"
    )


@app.get("/api/system")
async def system_status():
    services = {
        "users": USERS_SERVICE_URL,
        "skins": SKINS_SERVICE_URL,
        "inventory": INVENTORY_SERVICE_URL,
        "cases": CASES_SERVICE_URL,
    }

    async def check_service(name, url):
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                response = await client.get(f"{url}/health")
                response.raise_for_status()
            return name, "OK"
        except httpx.HTTPError:
            return name, "ERROR"

    checks = await asyncio.gather(
        *(check_service(name, url) for name, url in services.items())
    )
    result = {"gateway": "OK"}
    result.update(dict(checks))
    result["status"] = "OK" if all(value == "OK" for value in result.values()) else "ERROR"
    return result
