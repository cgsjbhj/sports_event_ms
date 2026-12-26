"""JWT 认证：从请求头的 Token 取回当前用户（产品方案 3.4 节）。"""

from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import AuthenticationFailed, InvalidToken
from rest_framework_simplejwt.settings import api_settings

from apps.accounts.models import User


class UserJWTAuthentication(JWTAuthentication):
    """在 SimpleJWT 的基础上按本项目的规则取回用户。

    Token 有效且账号处于启用状态才算认证通过；角色每次都从数据库读取，
    所以管理员调整角色或禁用账号会立即生效。
    """

    def get_user(self, validated_token):
        try:
            user_id = validated_token[api_settings.USER_ID_CLAIM]
        except KeyError:
            raise InvalidToken("Token 中没有可识别的用户标识") from None

        try:
            user = User.objects.select_related("role").get(pk=user_id)
        except User.DoesNotExist:
            raise AuthenticationFailed("账号不存在，请重新登录", code="user_not_found") from None

        if not user.is_active:
            raise AuthenticationFailed("账号已被禁用，请联系管理员", code="user_disabled")
        return user
