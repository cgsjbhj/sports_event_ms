"""访问令牌。

Token 的签发与校验由 djangorestframework-simplejwt 完成（产品方案 3.1 节）。
这里给访问令牌加上吊销能力：退出登录时把令牌写入黑名单，之后即使还在有效期内也不再被接受。
"""

from rest_framework_simplejwt.tokens import AccessToken as _AccessToken
from rest_framework_simplejwt.tokens import BlacklistMixin


class AccessToken(BlacklistMixin, _AccessToken):
    """带黑名单校验的访问令牌"""
