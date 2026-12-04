# IDrop API — Docker Compose и PostgreSQL

Учебное API для каталога игровых скинов. Данные хранятся в PostgreSQL, а не в памяти приложения.

## Состав проекта

- FastAPI — HTTP API.
- PostgreSQL 16 — постоянное хранилище.
- Docker Compose — запуск API и базы данных.
- Docker volume `db_data` — сохранение данных при пересоздании контейнера БД.

## Настройки PostgreSQL

- База данных: `app`
- Пользователь: `postgres`
- Пароль: `1234`
- Сервис Compose: `db`
- Volume: `db_data`

## Запуск в PowerShell

Из папки `docker` выполните:

```powershell
docker compose up --build -d
docker compose ps
docker compose logs
```

Swagger UI: http://localhost:8080/docs

## CRUD-проверка

Создать скин:

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8080/api/skins -ContentType "application/json" -Body '{"name":"AK-47 | Redline","price":25.5}'
```

Получить все скины:

```powershell
Invoke-RestMethod http://localhost:8080/api/skins
```

Получить скин с ID 1:

```powershell
Invoke-RestMethod http://localhost:8080/api/skins/1
```

Изменить скин с ID 1:

```powershell
Invoke-RestMethod -Method Put -Uri http://localhost:8080/api/skins/1 -ContentType "application/json" -Body '{"name":"AK-47 | Redline (updated)","price":30}'
```

Удалить скин с ID 1:

```powershell
Invoke-RestMethod -Method Delete -Uri http://localhost:8080/api/skins/1
```

## Проверка сохранения данных

1. Создайте запись через POST и запомните её ID.
2. Выполните `docker compose down`.
3. Снова запустите `docker compose up -d`.
4. Выполните GET-запрос к `/api/skins/{id}`. Запись должна сохраниться благодаря volume `db_data`.

Не используйте `docker compose down -v`: эта команда удалит volume с данными.

## Остановка и логи

```powershell
docker compose logs
docker compose down
```

## Endpoints

- `GET /health` — проверка API.
- `GET /api/status` — проверка подключения к PostgreSQL.
- `GET /api/skins` — список записей.
- `POST /api/skins` — создание записи.
- `GET /api/skins/{skin_id}` — получение записи.
- `PUT /api/skins/{skin_id}` — изменение записи.
- `DELETE /api/skins/{skin_id}` — удаление записи.
