# IDrop — Docker demo

Демонстрационная инфраструктура API для практики Docker Compose.
Это учебный каркас, а не готовая production-реализация IDrop.

## Состав

- FastAPI — HTTP API.
- PostgreSQL 16 — база данных.
- Redis 7 — кеш.
- Docker Compose — запуск сервисов.

## Запуск

Установите и запустите Docker Desktop, затем в PowerShell перейдите в папку `docker` репозитория и выполните:

```powershell
docker compose up --build -d
```

Проверить контейнеры:

```powershell
docker compose ps
```

Проверить логи API:

```powershell
docker compose logs --tail=100 api
```

Открыть в браузере:

- http://localhost:8080/ — главная страница API
- http://localhost:8080/health — проверка API
- http://localhost:8080/api/skins — демонстрационный список скинов
- http://localhost:8080/api/status — состояние API, PostgreSQL и Redis
- http://localhost:8080/docs — Swagger UI

## Остановка

```powershell
docker compose down
```

Чтобы также удалить данные PostgreSQL из Docker volume:

```powershell
docker compose down -v
```

## Важно

Список скинов хранится в памяти приложения и содержит тестовые значения.
Steam OpenID, реальные торговые операции, инвентарь и боевые сценарии пока не реализованы.
