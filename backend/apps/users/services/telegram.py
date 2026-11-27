# Проверка подписи Login Widget: https://core.telegram.org/widgets/login#checking-authorization

from __future__ import annotations

import hashlib
import hmac
import time


def verify_telegram_login(data: dict, bot_token: str, *, now: int | None = None, max_age: int = 86400) -> bool:
    if not bot_token:
        return False
    received_hash = data.get("hash")
    if not isinstance(received_hash, str) or not received_hash:
        return False
    try:
        auth_date = int(data["auth_date"])
    except (KeyError, TypeError, ValueError):
        return False
    current = int(time.time()) if now is None else int(now)
    if auth_date > current + 30 or current - auth_date > max_age:
        return False

    pairs: list[tuple[str, str]] = []
    for key, value in data.items():
        if key == "hash" or value is None:
            continue
        if isinstance(value, (dict, list)):
            return False
        pairs.append((str(key), str(value)))
    pairs.sort(key=lambda item: item[0])
    check_string = "\n".join(f"{key}={value}" for key, value in pairs)
    secret = hashlib.sha256(bot_token.encode()).digest()
    calculated = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(calculated, received_hash.lower())
