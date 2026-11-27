from ninja.security import HttpBearer

from apps.users.services.tokens import user_from_access


class RevocableJWTAuth(HttpBearer):
    def authenticate(self, request, token):
        return user_from_access(token)
