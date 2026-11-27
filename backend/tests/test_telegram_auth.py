import hashlib
import hmac
import unittest

from apps.users.services.telegram import verify_telegram_login

BOT = "123456:TEST_TOKEN"
NOW = 1_700_000_000


def sign(fields: dict[str, object], bot: str = BOT) -> dict[str, object]:
    pairs = [f"{key}={value}" for key, value in sorted(fields.items())]
    secret = hashlib.sha256(bot.encode()).digest()
    digest = hmac.new(secret, "\n".join(pairs).encode(), hashlib.sha256).hexdigest()
    return {**fields, "hash": digest}


class TelegramLoginTests(unittest.TestCase):
    def test_accepts_official_hmac(self) -> None:
        data = sign({"auth_date": NOW, "first_name": "Ann", "id": 10, "username": "ann"})
        self.assertTrue(verify_telegram_login(data, BOT, now=NOW))

    def test_rejects_bad_hash(self) -> None:
        data = sign({"auth_date": NOW, "id": 10})
        data["hash"] = "0" * 64
        self.assertFalse(verify_telegram_login(data, BOT, now=NOW))

    def test_rejects_expired_auth_date(self) -> None:
        data = sign({"auth_date": NOW - 90_000, "id": 10})
        self.assertFalse(verify_telegram_login(data, BOT, now=NOW))

    def test_rejects_missing_bot_token(self) -> None:
        data = sign({"auth_date": NOW, "id": 10})
        self.assertFalse(verify_telegram_login(data, "", now=NOW))


if __name__ == "__main__":
    unittest.main()
