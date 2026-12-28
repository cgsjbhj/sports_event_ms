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


class OptionalJWTAuthentication(UserJWTAuthentication):
    """可选认证：带着有效的 Token 就识别出用户，否则按未登录处理。

    用于公开接口对登录用户多给一些数据的场合（如管理员在同一个赛程列表里看未发布的赛程）。
    Token 缺失、过期或不合法都不报错：公开接口不该因为访客留着一份过期的 Token 就打不开。
    需要登录的动作由权限类把未登录的请求拦成 401。
    """

    def authenticate(self, request):
        if not request.headers.get("Authorization"):
            return None
        try:
            return super().authenticate(request)
        except AuthenticationFailed:
            return None
