# План: каркас сервиса с входом по JWT и заделом под Telegram

Сейчас в репозитории только вход. Рабочие экраны предметной области сюда ещё не переносились: в примере клиента на них ссылались файлы, которых в папке не было, поэтому маршруты сведены к странице входа и главной странице после входа.

## Сервисы

`docker compose up --build` поднимает шесть сервисов:

| Сервис | Образ | Роль |
| --- | --- | --- |
| `app` | `backend/Dockerfile`, процесс Daphne | Django, HTTP API и WebSocket |
| `app_celery` | тот же образ | воркер Celery, брокер RabbitMQ |
| `nginx` | сборка клиента и nginx | React, прокси `/api`, `/admin`, `/ws`, файлы стилей админки |
| `db` | Postgres 16 | основная база |
| `redis` | Redis 7 | слои Channels, кэш со списком отозванных JWT, результаты Celery |
| `rabbitmq` | RabbitMQ 3 management | очередь задач |

Порты базы, Redis и RabbitMQ наружу не публикуются, кроме Postgres `127.0.0.1:5432`, управления RabbitMQ `127.0.0.1:15672` и Daphne `127.0.0.1:8000` для локального webpack. Снаружи открыт только nginx, порт 80.

`app` при старте ждёт Postgres, накатывает миграции, собирает статику Django (включая CSS админки) и создаёт суперпользователя из переменных окружения. `app_celery` миграции не запускает.

## Вход

Пароль в браузере не сохраняется. Хранится только сессия:

- `POST /api/auth/login` принимает логин и пароль. Access-токен живёт 15 минут и остаётся в памяти вкладки. Refresh-токен на 7 дней пишется в cookie `HttpOnly`, `SameSite=Lax`, путь `/api/auth/`.
- `POST /api/auth/refresh` поворачивает refresh: старый `jti` попадает в Redis до конца своего срока, в cookie записывается новый.
- `POST /api/auth/logout` отзывает access и refresh и стирает cookie.
- `GET /api/auth/me` требует заголовок `Authorization: Bearer`.
- Запросы к cookie-методам без заголовка `X-Requested-With: XMLHttpRequest` отклоняются. Это отсекает чужую HTML-форму, которая иначе могла бы воспользоваться cookie.

После входа Celery ставит в RabbitMQ событие `auth.login`. Воркер публикует его в группу Channels `user_<id>`. Клиент подключается к `ws/updates/` и передаёт access-токен в query. Nginx для этого location не пишет access-лог, чтобы токен не оседал в журнале прокси. Следующий шаг — передавать токен первым сообщением сокета, а не в URL.

Админка Django: `/admin/`. Логин и пароль суперпользователя лежат в `.env` (`DJANGO_SUPERUSER_USERNAME`, `DJANGO_SUPERUSER_PASSWORD`). Пароль при каждом старте `app` приводится к значению из окружения и в лог не печатается.

Локальный nginx работает по HTTP, поэтому в `.env` сейчас `COOKIE_SECURE=0` и `DJANGO_DEBUG=0`. На боевом HTTPS нужно выставить `COOKIE_SECURE=1`. `SECURE_SSL_REDIRECT=1` включать только если перед Django есть TLS и заголовок `X-Forwarded-Proto`.

Swagger Django Ninja (`/api/docs`) открыт только при `DJANGO_DEBUG=1`.

## Telegram

Задел, не отдельный бот:

1. В `.env` задаются `TELEGRAM_BOT_TOKEN` (секрет, только сервер) и `TELEGRAM_BOT_USERNAME` (публичное имя бота).
2. `GET /api/auth/telegram/config` отдаёт имя бота. Пока оно пустое, на странице входа виден текст, что виджет ещё не включён.
3. Когда имя задано, клиент подключает [Login Widget](https://core.telegram.org/widgets/login). Данные виджета уходят на `POST /api/auth/telegram`.
4. Сервер проверяет HMAC-SHA256 и свежесть `auth_date` (сутки). При успехе находит или создаёт пользователя с `telegram_id` и выдаёт ту же пару JWT. Пароль такой учётной записи непригоден для входа по паролю, пока его явно не зададут в админке.
5. Если токен бота пустой, метод отвечает 503 и никого не пускает.

Проверка подписи покрыта `backend/tests/test_telegram_auth.py` и не требует базы.

## Клиент и FSD

Сборка по-прежнему webpack. Слои:

- `app` — провайдеры, маршрутизатор, восстановление сессии при загрузке;
- `pages` — вход и главная;
- `widgets` — меню;
- `features/authByJwt`, `features/authByTelegram` — действия входа;
- `entities/user`, `entities/session` — пользователь, токен, RTK Query;
- `shared` — адрес API и разбор текста ошибки.

Импорт идёт сверху вниз: страница может брать фичу, фича — сущность, сущность — `shared`. Старые `service/UserService.ts`, `store/slice/GeneralSlice.ts` и `component/` оставлены как совместимые реэкспорты. Публичный путь статики в production — `/`, его отдаёт nginx.

Ключ MUI X больше не лежит в `index.tsx`. Webpack подставляет `MUI_X_LICENSE_KEY` на сборке. Для Docker это build-arg образа nginx. В бандле ключ всё равно виден браузеру: так устроен MUI.

## Секреты

Пароли не записаны в compose, Dockerfile и workflow.

- Рабочие значения: файл `.env` в корне. Он в `.gitignore`. Рядом лежит `.env.example` без значений.
- Обязательные переменные: `DJANGO_SECRET_KEY`, `POSTGRES_PASSWORD`, `REDIS_PASSWORD`, `RABBITMQ_PASSWORD`, `ALLOWED_HOSTS`, имена базы и пользователя RabbitMQ.
- Django отказывается стартовать, если обязательная переменная пустая. Пароли пользователей в базе хранит штатный PBKDF2.
- В CI для `manage.py check` стоят заведомо фиктивные строки `ci-only-not-a-secret`. Это не пароли стенда.
- `TELEGRAM_BOT_TOKEN` в образ не запекается. На сервере он остаётся в окружении.
- В gitignore также закрыты `secrets/`, ключи, дампы, `node_modules`, `.venv`, `__pycache__`, `staticfiles`, `media`, `data`, локальный `docker-compose.override.yml`.

## GitHub Actions

Файл `.github/workflows/deploy.yml`:

1. На pull request и push: тесты подписи Telegram, `manage.py check`, production-сборка клиента.
2. На push в `main` или `master`: образы `app` и `nginx` публикуются в GitHub Container Registry (`ghcr.io/<owner>/<repo>/app` и `.../nginx`). Для входа в реестр используется встроенный `GITHUB_TOKEN`. Репозиторию нужно разрешение `packages: write` — оно задано в workflow.
3. Необязательный секрет репозитория `MUI_X_LICENSE_KEY` попадает только в сборку nginx. Если его нет, клиент собирается без ключа MUI.

Выкладка на свой сервер в этот workflow не входит: для неё на машине нужны свой `.env` и `docker compose pull`. Образы при этом уже лежат в GitHub.

Локальный git инициализируется в корне. Коммит не создаётся, пока его отдельно не попросят.

## Как запустить

Из корня, рядом с готовым `.env`:

```bash
docker compose up --build
```

Сайт: `http://localhost/`. Админка: `http://localhost/admin/`. Логин администратора — значение `DJANGO_SUPERUSER_USERNAME` в `.env`, пароль — `DJANGO_SUPERUSER_PASSWORD` в том же файле.

Фронтенд без пересборки nginx:

```bash
cd client
npm install
npm start
```

Webpack на порту 3000 ходит в API `localhost:8000`. Для этого контейнер `app` слушает `127.0.0.1:8000`.

Проверка подписи Telegram без Docker:

```bash
cd backend
python -m unittest tests.test_telegram_auth
```

## Что делать дальше

- Вернуть предметные страницы в `pages` и маршруты в `app/router/routeConfig.tsx`.
- Завести бота в BotFather и вписать токен с именем в `.env`, затем перезапустить `app`. Имя бота подхватывается без пересборки клиента.
- Включить HTTPS и `COOKIE_SECURE=1`.
- Передавать токен сокета в первом сообщении.
- Убрать проброс порта 8000, когда локальный webpack больше не нужен.
