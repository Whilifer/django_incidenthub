# IncidentHub

REST API для управления техническими инцидентами.

Проект написан на Django REST Framework. Пользователи могут создавать инциденты, менять их статус, назначать ответственных и отслеживать сроки реакции (SLA). Для фоновой обработки уведомлений используются Celery и RabbitMQ.

## Технологии

| Технология | Версия / назначение |
|---|---|
| Python | 3.11 |
| Django | 5.2 |
| Django REST Framework | REST API |
| PostgreSQL | 16 |
| Celery | Фоновые задачи |
| RabbitMQ | Брокер сообщений |
| Simple JWT | JWT-аутентификация |
| Docker Compose | Контейнеризация |
| Pytest | Тестирование |
| Ruff | Проверка кода |
| GitHub Actions | CI |

## Функциональность

### Пользователи

Регистрация, получение JWT-токенов и просмотр профиля. В приложении есть две роли: `ADMIN` и `OPERATOR`. При регистрации пользователь автоматически получает роль `OPERATOR`.

### Инциденты

Инцидент содержит название, описание, статус, приоритет, автора, ответственного и срок реакции.

Доступные статусы: `OPEN`, `IN_PROGRESS`, `RESOLVED`.

Приоритеты: `LOW`, `MEDIUM`, `HIGH`, `CRITICAL`.

Есть создание, просмотр и редактирование инцидентов, назначение и снятие ответственных, фильтрация по статусу и приоритету, пагинация.

### SLA

Срок реакции рассчитывается автоматически при создании инцидента.

| Приоритет | Срок реакции |
|---|---:|
| LOW | 72 часа |
| MEDIUM | 24 часа |
| HIGH | 8 часов |
| CRITICAL | 2 часа |

При изменении приоритета администратором срок пересчитывается.

### История изменений

Для каждого инцидента ведётся журнал `IncidentHistory`. В нём сохраняются пользователь, выполнивший действие, тип события, старые и новые значения, время события.

Удаление выполняется через Soft Delete: запись остаётся в PostgreSQL, но исключается из обычных запросов API. История при этом сохраняется.

### Права доступа

| Операция | ADMIN | OPERATOR |
|---|:---:|:---:|
| Создание инцидентов | Да | Да |
| Просмотр всех инцидентов | Да | Нет |
| Просмотр своих и назначенных | Да | Да |
| Изменение любого инцидента | Да | Нет |
| Изменение доступного инцидента | Да | Да |
| Изменение приоритета | Да | Нет |
| Назначение ответственных | Да | Нет |
| Soft Delete | Да | Нет |
| Просмотр доступной истории | Да | Да |

Оператор может изменять созданный им инцидент, пока он никому не назначен. После назначения изменять его может назначенный оператор или администратор.

## Асинхронные уведомления

Celery обрабатывает фоновые задачи через RabbitMQ. Уведомления отправляются при создании инцидента, назначении ответственного и переходе в статус `RESOLVED`.

Задачи ставятся в очередь через `transaction.on_commit()`, чтобы не отправлять уведомления о незавершённых транзакциях.

При временных ошибках отправки настроены до трёх повторных попыток с экспоненциальной задержкой.

Письма сейчас просто печатаются в лог воркера — для локальной разработки этого хватает, для production понадобится SMTP-провайдер.

## Архитектура

Проект построен как модульный Django-монолит. API и Celery Worker запускаются отдельно, но используют общий код приложения и одну базу данных.

PostgreSQL - данные приложения. RabbitMQ - очередь, а Celery Worker - исполнитель.

В Docker Compose используются четыре сервиса:

| Сервис | Назначение |
|---|---|
| `web` | Django API под Gunicorn |
| `worker` | Выполнение Celery-задач |
| `db` | PostgreSQL |
| `rabbitmq` | Брокер сообщений |

Для API и Worker используется один Docker image.

## Структура проекта

```text
incidenthub/
    config/
        settings.py
        urls.py
        celery.py
        wsgi.py

    users/
        models.py
        serializers.py
        views.py
        urls.py
        admin.py
        tests/

    incidents/
        models.py
        serializers.py
        views.py
        permissions.py
        pagination.py
        urls.py
        admin.py
        tests/

    notifications/
        tasks.py
        apps.py
        tests/

    .github/
        workflows/
            ci.yml

    Dockerfile
    docker-compose.yml
    .dockerignore
    .env.example
    requirements.txt
    pyproject.toml
    manage.py
    README.md
```

## Запуск

Для запуска нужны Git и Docker Desktop с Docker Compose.

```powershell
git clone https://github.com/Whilifer/django_incidenthub.git
cd django_incidenthub

Copy-Item .env.example .env
```

Перед запуском указать в `.env` собственные пароли и Django Secret Key. Сам файл `.env` в Git не добавляется.

Сборка и запуск:

```powershell
docker compose up --build -d
docker compose ps
```

При старте контейнера `web` выполняются миграции и сбор статических файлов.

Создать пользователя-администратора:

```powershell
docker compose exec web python manage.py createsuperuser
```

После создания нужно назначить ему прикладную роль `ADMIN`. Django-флаг суперпользователя и роль IncidentHub — разные настройки.

Это можно сделать через Django Admin или Shell:

```powershell
docker compose exec web python manage.py shell
```

```python
from users.models import UserTransactional

user = User.objects.get(username="ЗАМЕНИТЬ!")
user.role = User.Role.ADMIN
user.save(update_fields=["role"])
```

Адреса сервисов:

| Сервис | Адрес |
|---|---|
| REST API | http://127.0.0.1:8000/api/ |
| Django Admin | http://127.0.0.1:8000/admin/ |
| RabbitMQ Management | http://127.0.0.1:15672/ |

Учётные данные RabbitMQ задаются в `.env`.

## API

### Аутентификация

| Метод | Endpoint | Назначение |
|---|---|---|
| POST | `/api/auth/register/` | Регистрация |
| POST | `/api/auth/token/` | Получение JWT |
| POST | `/api/auth/token/refresh/` | Обновление access-токена |
| GET | `/api/auth/me/` | Профиль пользователя |

Для защищённых запросов используется заголовок:

```text
Authorization: Bearer <access_token>
```

### Инциденты

| Метод | Endpoint | Назначение |
|---|---|---|
| GET | `/api/incidents/` | Список доступных инцидентов |
| POST | `/api/incidents/` | Создание инцидента |
| GET | `/api/incidents/{id}/` | Получение инцидента |
| PATCH | `/api/incidents/{id}/` | Изменение инцидента |
| DELETE | `/api/incidents/{id}/` | Soft Delete |
| GET | `/api/incidents/{id}/history/` | История изменений |
| PATCH | `/api/incidents/{id}/assign/` | Назначение ответственного |

### Примеры запросов

Создание инцидента:

`POST /api/incidents/`

```json
{
    "title": "Payment service unavailable",
    "description": "Users cannot complete payments",
    "priority": "CRITICAL"
}
```

Автор определяется по JWT, статус устанавливается в `OPEN`, срок реакции рассчитывается автоматически.

Изменение статуса:

`PATCH /api/incidents/{id}/`

```json
{
    "status": "IN_PROGRESS"
}
```

Назначение ответственного:

`PATCH /api/incidents/{id}/assign/`

```json
{
    "assignee": "UUID оператора"
}
```

Чтобы снять назначение, передать `"assignee": null`.

### Фильтрация и пагинация

```text
/api/incidents/?status=OPEN
/api/incidents/?priority=CRITICAL
/api/incidents/?status=OPEN&priority=HIGH
/api/incidents/?page=2&page_size=5
```

Размер страницы по умолчанию — 10 записей, максимальный — 100.

## Тестирование

Для тестов используются Pytest и pytest-django.

Проверяются модели, регистрация, JWT, CRUD API, права доступа, SLA, фильтрация, пагинация, история и Soft Delete. Отдельно проверяются уведомления, повторные попытки Celery и вызов задач после commit транзакции.

Для изоляции внешних зависимостей используются моки `unittest.mock`. Для проверки моделей, API и транзакций используется отдельная PostgreSQL.

RabbitMQ, Celery Worker и Django `runserver` для запуска тестов не нужны.

Запустить PostgreSQL и тесты локально:

```powershell
docker compose up -d db
pip install -r requirements.txt
pytest -v
```

Проверки кода:

```powershell
ruff check .
ruff format --check .
python manage.py check
python manage.py makemigrations --check --dry-run
```

## GitHub Actions

При push и pull request автоматически запускаются проверки Ruff, Django system check, миграций и Pytest с PostgreSQL.

Отдельный job проверяет конфигурацию Docker Compose и собирает Docker image.

## Известные ограничения

SMTP не подключён. Письма выводятся в консоль Celery Worker. Для отправки реальных писем потребуется настроить почтового провайдера.