import logging
import time

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.http import HttpResponse
from ninja_jwt.tokens import AccessToken, RefreshToken

logger = logging.getLogger(__name__)


class TokenRejected(Exception):
    pass


def claim_exp(token) -> int:
    exp = token["exp"]
    timestamp = getattr(exp, "timestamp", None)
    if callable(timestamp):
        return int(timestamp())
    return int(exp)


def revoke(jti: str, exp: int) -> None:
    ttl = max(exp - int(time.time()), 1)
    cache.set(f"jwt-deny-{jti}", 1, timeout=ttl)


def is_revoked(jti: str) -> bool:
    return cache.get(f"jwt-deny-{jti}") is not None


def user_from_access(raw: str):
    if not raw:
        return None
    try:
        token = AccessToken(raw)
        jti = str(token["jti"])
        user_id = token["user_id"]
    except Exception:
        return None
    if is_revoked(jti):
        return None
    user_model = get_user_model()
    return user_model.objects.filter(pk=user_id, is_active=True).first()


def issue_pair(user) -> tuple[str, str]:
    refresh = RefreshToken.for_user(user)
    return str(refresh.access_token), str(refresh)


def rotate_refresh(raw: str):
    try:
        token = RefreshToken(raw)
        jti = str(token["jti"])
        if is_revoked(jti):
            raise TokenRejected()
        user_model = get_user_model()
        user = user_model.objects.filter(pk=token["user_id"], is_active=True).first()
        if user is None:
            raise TokenRejected()
        revoke(jti, claim_exp(token))
    except TokenRejected:
        raise
    except Exception as exc:
        raise TokenRejected from exc
    access, refresh = issue_pair(user)
    return user, access, refresh


def revoke_raw_access(raw: str) -> None:
    try:
        token = AccessToken(raw)
        revoke(str(token["jti"]), claim_exp(token))
    except Exception:
        return


def revoke_raw_refresh(raw: str) -> None:
    try:
        token = RefreshToken(raw)
        revoke(str(token["jti"]), claim_exp(token))
    except Exception:
        return


def set_refresh_cookie(response: HttpResponse, refresh: str) -> None:
    response.set_cookie(
        settings.REFRESH_COOKIE_NAME,
        refresh,
        max_age=settings.REFRESH_COOKIE_MAX_AGE,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="Lax",
        path=settings.REFRESH_COOKIE_PATH,
    )


def clear_refresh_cookie(response: HttpResponse) -> None:
    # Django 5.1 delete_cookie не принимает secure, а без этого флага браузер
    # не снимет cookie, выставленную с Secure.
    response.set_cookie(
        settings.REFRESH_COOKIE_NAME,
        "",
        max_age=0,
        expires="Thu, 01 Jan 1970 00:00:00 GMT",
        path=settings.REFRESH_COOKIE_PATH,
        secure=settings.COOKIE_SECURE,
        httponly=True,
        samesite="Lax",
    )


def enqueue_login_event(user_id: int) -> None:
    try:
        import config.celery  # noqa: F401
        from apps.users.tasks import publish_user_event

        publish_user_event.delay(user_id, {"type": "auth.login", "userId": user_id})
    except Exception as exc:
        logger.warning("Событие входа не поставлено в очередь: %s", type(exc).__name__)
