from django.contrib.auth import get_user_model
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction


class AccountError(Exception):
    pass


def register_user(
    *,
    username: str,
    password: str,
    password_confirm: str,
    email: str = "",
    first_name: str = "",
    last_name: str = "",
):
    if password != password_confirm:
        raise AccountError("Пароли не совпадают")
    username = _clean_username(username)
    email = _clean_email(email)
    first_name, last_name = _clean_names(first_name, last_name)
    user_model = get_user_model()
    if user_model.objects.filter(username__iexact=username).exists():
        raise AccountError("Пользователь с таким логином уже есть")
    if email and user_model.objects.filter(email__iexact=email).exists():
        raise AccountError("Пользователь с такой почтой уже есть")
    user = user_model(username=username, email=email, first_name=first_name, last_name=last_name)
    _clean_password(password, user)
    user.set_password(password)
    try:
        with transaction.atomic():
            user.save()
    except IntegrityError as exc:
        raise AccountError("Пользователь с таким логином уже есть") from exc
    return user


def update_profile(
    user,
    *,
    username: str,
    email: str = "",
    first_name: str = "",
    last_name: str = "",
    current_password: str = "",
    new_password: str = "",
    new_password_confirm: str = "",
):
    username = _clean_username(username)
    email = _clean_email(email)
    first_name, last_name = _clean_names(first_name, last_name)
    user_model = get_user_model()
    if user_model.objects.exclude(pk=user.pk).filter(username__iexact=username).exists():
        raise AccountError("Пользователь с таким логином уже есть")
    if email and user_model.objects.exclude(pk=user.pk).filter(email__iexact=email).exists():
        raise AccountError("Пользователь с такой почтой уже есть")
    changing_password = bool(new_password or new_password_confirm or current_password)
    if changing_password:
        if not new_password:
            raise AccountError("Введите новый пароль")
        if new_password != new_password_confirm:
            raise AccountError("Пароли не совпадают")
        if user.has_usable_password() and not user.check_password(current_password):
            raise AccountError("Текущий пароль указан неверно")
    user.username = username
    user.email = email
    user.first_name = first_name
    user.last_name = last_name
    if changing_password:
        _clean_password(new_password, user)
        user.set_password(new_password)
    try:
        with transaction.atomic():
            user.save()
    except IntegrityError as exc:
        raise AccountError("Пользователь с таким логином уже есть") from exc
    return user


def _clean_username(value: str) -> str:
    username = value.strip()
    if not username:
        raise AccountError("Введите логин")
    if len(username) > 150:
        raise AccountError("Логин не длиннее 150 символов")
    try:
        UnicodeUsernameValidator()(username)
    except ValidationError as exc:
        raise AccountError("Логин может содержать только буквы, цифры и символы @ . + - _") from exc
    return username


def _clean_email(value: str) -> str:
    email = value.strip()
    if not email:
        return ""
    if len(email) > 254:
        raise AccountError("Слишком длинный адрес почты")
    try:
        validate_email(email)
    except ValidationError as exc:
        raise AccountError("Некорректный адрес почты") from exc
    return email


def _clean_names(first_name: str, last_name: str) -> tuple[str, str]:
    first = first_name.strip()
    last = last_name.strip()
    if len(first) > 150 or len(last) > 150:
        raise AccountError("Имя и фамилия не длиннее 150 символов")
    return first, last


def _clean_password(password: str, user) -> None:
    if not password:
        raise AccountError("Введите пароль")
    if len(password) > 256:
        raise AccountError("Пароль не длиннее 256 символов")
