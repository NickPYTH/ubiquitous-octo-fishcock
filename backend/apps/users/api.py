import logging

from django.conf import settings
from django.contrib.auth import authenticate
from django.http import JsonResponse
from ninja import File, Router
from ninja.errors import HttpError
from ninja.files import UploadedFile

from apps.users.auth import RevocableJWTAuth
from apps.users.schemas import LoginIn, ProfileIn, RegisterIn, UserOut
from apps.users.services.accounts import AccountError, register_user, update_profile, upsert_telegram_user
from apps.users.services.avatars import AvatarError, clear_avatar, save_avatar
from apps.users.services.telegram import verify_telegram_login
from apps.users.services.tokens import (
    TokenRejected,
    clear_refresh_cookie,
    enqueue_login_event,
    issue_pair,
    revoke_raw_access,
    revoke_raw_refresh,
    rotate_refresh,
    set_refresh_cookie,
)

logger = logging.getLogger(__name__)
router = Router(tags=["auth"])
jwt_auth = RevocableJWTAuth()


def assert_xhr(request) -> None:
    if request.headers.get("X-Requested-With") != "XMLHttpRequest":
        raise HttpError(403, "Запрос отклонён")


def json_error(detail: str, status: int, *, clear_cookie: bool = False) -> JsonResponse:
    response = JsonResponse({"detail": detail}, status=status, json_dumps_params={"ensure_ascii": False})
    if clear_cookie:
        clear_refresh_cookie(response)
    return response


def token_response(user) -> JsonResponse:
    access, refresh = issue_pair(user)
    response = JsonResponse(
        {"access": access, "user": UserOut.from_user(user).model_dump()},
        json_dumps_params={"ensure_ascii": False},
    )
    set_refresh_cookie(response, refresh)
    enqueue_login_event(user.pk)
    return response


@router.get("/telegram/config")
def telegram_config(request):
    return {"bot_username": settings.TELEGRAM_BOT_USERNAME}


@router.post("/register")
def register(request, payload: RegisterIn):
    assert_xhr(request)
    try:
        user = register_user(
            username=payload.username,
            password=payload.password,
            password_confirm=payload.password_confirm,
            email=payload.email,
            first_name=payload.first_name,
            last_name=payload.last_name,
        )
    except AccountError as exc:
        return json_error(str(exc), 422)
    logger.info("Регистрация username=%s", user.username)
    return token_response(user)


@router.post("/login")
def login(request, payload: LoginIn):
    assert_xhr(request)
    username = payload.username.strip()
    password = payload.password
    if not username or not password:
        return json_error("Введите логин и пароль", 422)
    if len(username) > 150 or len(password) > 256:
        return json_error("Неверный логин или пароль", 401)
    user = authenticate(request, username=username, password=password)
    if user is None or not user.is_active:
        logger.info("Неудачный вход username=%s", username)
        return json_error("Неверный логин или пароль", 401)
    return token_response(user)


@router.post("/telegram")
def telegram_login(request):
    assert_xhr(request)
    import json

    try:
        data = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise HttpError(400, "Некорректный запрос")
    if not isinstance(data, dict):
        raise HttpError(400, "Некорректный запрос")
    if not settings.TELEGRAM_BOT_TOKEN:
        raise HttpError(503, "Вход через Telegram не настроен")
    if not verify_telegram_login(data, settings.TELEGRAM_BOT_TOKEN):
        raise HttpError(401, "Не удалось подтвердить вход через Telegram")
    try:
        int(data["id"])
    except (KeyError, TypeError, ValueError):
        raise HttpError(400, "Некорректный запрос")
    user = upsert_telegram_user(data)
    if not user.is_active:
        raise HttpError(403, "Учётная запись отключена")
    return token_response(user)


@router.post("/refresh")
def refresh(request):
    assert_xhr(request)
    raw = request.COOKIES.get(settings.REFRESH_COOKIE_NAME)
    if not raw:
        return json_error("Сессия не найдена", 401, clear_cookie=True)
    try:
        user, access, refresh_token = rotate_refresh(raw)
    except TokenRejected:
        return json_error("Сессия недействительна", 401, clear_cookie=True)
    response = JsonResponse(
        {"access": access, "user": UserOut.from_user(user).model_dump()},
        json_dumps_params={"ensure_ascii": False},
    )
    set_refresh_cookie(response, refresh_token)
    return response


@router.post("/logout")
def logout(request):
    assert_xhr(request)
    header = request.headers.get("Authorization", "")
    if header.startswith("Bearer "):
        revoke_raw_access(header.removeprefix("Bearer ").strip())
    raw = request.COOKIES.get(settings.REFRESH_COOKIE_NAME)
    if raw:
        revoke_raw_refresh(raw)
    response = JsonResponse({"detail": "ok"}, json_dumps_params={"ensure_ascii": False})
    clear_refresh_cookie(response)
    return response


@router.get("/me", auth=jwt_auth)
def me(request):
    return UserOut.from_user(request.auth)


@router.patch("/me", auth=jwt_auth)
def update_me(request, payload: ProfileIn):
    assert_xhr(request)
    try:
        user = update_profile(
            request.auth,
            username=payload.username,
            email=payload.email,
            first_name=payload.first_name,
            last_name=payload.last_name,
            current_password=payload.current_password,
            new_password=payload.new_password,
            new_password_confirm=payload.new_password_confirm,
        )
    except AccountError as exc:
        return json_error(str(exc), 422)
    return UserOut.from_user(user)


@router.post("/avatar", auth=jwt_auth)
def upload_avatar(request, file: UploadedFile = File(...)):
    assert_xhr(request)
    try:
        save_avatar(request.auth, file)
    except AvatarError as exc:
        return json_error(str(exc), 422)
    request.auth.refresh_from_db()
    return UserOut.from_user(request.auth)


@router.delete("/avatar", auth=jwt_auth)
def delete_avatar(request):
    assert_xhr(request)
    clear_avatar(request.auth)
    request.auth.refresh_from_db()
    return UserOut.from_user(request.auth)
