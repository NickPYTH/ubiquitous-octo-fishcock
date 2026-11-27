from ninja import Schema


class LoginIn(Schema):
    username: str
    password: str


class RegisterIn(Schema):
    username: str
    password: str
    password_confirm: str
    email: str = ""
    first_name: str = ""
    last_name: str = ""


class ProfileIn(Schema):
    username: str
    email: str = ""
    first_name: str = ""
    last_name: str = ""
    current_password: str = ""
    new_password: str = ""
    new_password_confirm: str = ""


class UserOut(Schema):
    id: int
    username: str
    email: str
    first_name: str
    last_name: str
    telegram_id: int | None = None
    telegram_username: str = ""
    has_password: bool = True
    avatar: str | None = None

    @staticmethod
    def from_user(user) -> "UserOut":
        return UserOut(
            id=user.pk,
            username=user.username,
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
            telegram_id=user.telegram_id,
            telegram_username=user.telegram_username or "",
            has_password=user.has_usable_password(),
            avatar=user.avatar.url if user.avatar else None,
        )
