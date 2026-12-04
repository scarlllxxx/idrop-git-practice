# IDrop — микросервисная платформа скинов и кейсов

IDrop — учебная платформа для каталога игровых скинов CS2, инвентаря пользователей и открытия кейсов. Финальная версия состоит из четырёх микросервисов, API Gateway и PostgreSQL.

## Архитектура

- **API Gateway** — единая внешняя точка входа клиента.
- **Users Service** — создание и получение пользователей.
- **Skins Service** — каталог скинов.
- **Inventory Service** — управление инвентарём. При добавлении предмета обращается по HTTP к Users Service и Skins Service для проверки данных.
- **Cases Service** — открытие кейса за условные 1000 ₽. Выбирает награду по вероятностям, обращается к Skins Service за каталогом и к Inventory Service для сохранения выпавшего скина.
- **PostgreSQL 16** — единая база данных. Данные хранятся в Docker Volume db_data.

Внутренние сервисы доступны друг другу по именам в общей Docker-сети. Снаружи опубликован только API Gateway и порт PostgreSQL для локальной диагностики.

**Важно:** открытие кейса — учебная симуляция. Реальное списание денег, кошелёк, платежи и торговля не реализованы. Цены предметов демонстрационные и не являются котировками Steam или CS2.

## Вероятности кейса

Стоимость открытия: **1000 ₽**.

| Шанс | Выпавший предмет | Стоимость награды |
|---:|---|---:|
| 70% | Обычный скин | Меньше 1000 ₽ |
| 26% | Улучшенный скин | 1200–1300 ₽ |
| 4% | Редкий скин | Больше 2000 ₽ |

Категории не пересекаются. Например, награда стоимостью 2300 ₽ при цене кейса 1000 ₽ даёт положительную разницу 1300 ₽. Вероятности применяются отдельно при каждом открытии, поэтому результат одной попытки не гарантирует результат следующей.

## C4-архитектура

Редактируемая схема и экспорт находятся в папке docs:

- [architecture.drawio](docs/architecture.drawio) — три страницы: Context, Container и Component.
- [architecture.svg](docs/architecture.svg) — векторный экспорт схемы.

## Структура проекта

~~~text
idrop-git-practice/
├── docker-compose.yml
├── .env.example
├── services/
│   ├── gateway/
│   ├── users/
│   ├── skins/
│   ├── inventory/
│   └── cases/
├── docs/
│   ├── architecture.drawio
│   ├── architecture.svg
│   └── evidence/
├── scripts/
│   └── demo.ps1
└── docker/                 # материалы предыдущей КТ
~~~

У каждого сервиса есть собственный Dockerfile, API и файл зависимостей.

## Запуск

Нужны Docker Desktop и Docker Compose.

Если ранее запускалась версия предыдущей КТ из папки docker, сначала остановите её, чтобы освободить порты 8080 и 5432:

~~~powershell
cd docker
docker compose down
cd ..
~~~

Затем из корня репозитория:

~~~powershell
docker compose up --build -d
docker compose ps
~~~

Проверить состояние всей системы:

~~~powershell
Invoke-RestMethod http://localhost:8080/api/system
~~~

Swagger API Gateway: http://localhost:8080/docs

Посмотреть логи:

~~~powershell
docker compose logs --tail=100
~~~

## Сервисы и порты

| Сервис | Внутренний порт | Назначение |
|---|---:|---|
| API Gateway | 8080 | Внешний API для клиента |
| Users Service | 8001 | Пользователи |
| Skins Service | 8002 | Каталог скинов |
| Inventory Service | 8003 | Инвентарь |
| Cases Service | 8004 | Открытие кейсов и история |
| PostgreSQL | 5432 | Общее хранилище |

## Минимальный сценарий проверки

Все команды выполняются в PowerShell из корня проекта.

### 1. Создать пользователя

~~~powershell
$user = Invoke-RestMethod -Method Post -Uri http://localhost:8080/api/users -ContentType "application/json" -Body '{"username":"demo_user","email":"demo@example.com"}'
$user
~~~

Запомните значение id из ответа.

### 2. Получить каталог скинов

~~~powershell
$skins = Invoke-RestMethod http://localhost:8080/api/skins
$skins | Format-Table
~~~

Каталог при первом запуске автоматически наполняется демонстрационными предметами с ценами в рублях. Запомните ID скинов.

### 3. Посмотреть доступный кейс

~~~powershell
Invoke-RestMethod http://localhost:8080/api/cases
~~~

### 4. Открыть кейс

Замените 1 на ID пользователя, созданного на шаге 1:

~~~powershell
$body = '{"user_id":1}'
Invoke-RestMethod -Method Post -Uri http://localhost:8080/api/cases/1/open -ContentType "application/json" -Body $body
~~~

Cases Service самостоятельно выберет награду согласно шансам, проверит каталог через Skins Service и передаст предмет в Inventory Service. В ответе будут категория награды, стоимость, шанс и разница относительно цены кейса.

### 5. Посмотреть инвентарь и историю открытий

~~~powershell
Invoke-RestMethod http://localhost:8080/api/inventory/1
Invoke-RestMethod http://localhost:8080/api/cases/1/history/1
~~~

### 6. Проверить взаимодействие сервисов

~~~powershell
Invoke-RestMethod http://localhost:8080/api/system
~~~

В ответе должны быть статусы Gateway, Users, Skins, Inventory и Cases со значением OK.

Для полного сценария с автоматически созданным уникальным пользователем запустите:

~~~powershell
.\scripts\demo.ps1
~~~

## Проверка сохранения данных

1. Создайте пользователя и откройте кейс.
2. Выполните docker compose down.
3. Снова выполните docker compose up -d.
4. Запросите инвентарь и историю открытий этого пользователя.

Данные сохраняются в именованном volume db_data. **Не используйте docker compose down -v**, если нужно сохранить базу.

## Переменные окружения

Настройки задаются через environment в docker-compose.yml. Файл .env.example содержит пример значений. Для локального изменения скопируйте его в .env.

- POSTGRES_DB — имя базы.
- POSTGRES_USER — пользователь PostgreSQL.
- POSTGRES_PASSWORD — пароль PostgreSQL.
- GATEWAY_PORT — внешний порт API Gateway.
- DATABASE_URL — строка подключения к общей базе.
- USERS_SERVICE_URL, SKINS_SERVICE_URL, INVENTORY_SERVICE_URL — внутренние адреса сервисов.

## Технологии

Python 3.12, FastAPI, HTTPX, psycopg 3, PostgreSQL 16, Docker, Docker Compose.

## Доказательства запуска

В docs/evidence/README.md есть список команд и результатов, которые нужно сохранить для демонстрации на защите. Добавьте туда реальные скриншоты или фактический вывод терминала после локального запуска.
