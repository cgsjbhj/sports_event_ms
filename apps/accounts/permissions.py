"""接口权限：按「用户 → 角色 → 权限」判断能否访问（RBAC，产品方案 3.4 节、5.2 节）。

用法：在视图上声明所需的权限，并挂上 RolePermission。声明多个权限码时，具备其中任一即可。

    @require_permission(Permission.Codes.USER_MANAGE)
    class UserViewSet(...):
        permission_classes = [RolePermission]
"""

from django.core.exceptions import ImproperlyConfigured
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission


def require_permission(*codes):
    """声明访问视图所需的权限码"""

    def decorate(view):
        view.required_permissions = codes
        return view

    return decorate


class RolePermission(BasePermission):
    """后台接口统一挂载的权限类"""

    message = "无权限访问"

    def has_permission(self, request, view):
        required = getattr(view, "required_permissions", None)
        if required is None:
            # 没有声明权限的视图按配置错误处理，不默认放行
            raise ImproperlyConfigured(
                f"{view.__class__.__name__} 挂载了 RolePermission，"
                "但没有用 require_permission 声明所需权限"
            )

        user = request.user
        if not user.is_authenticated:
            return False
        if not any(user.has_permission(code) for code in required):
            raise PermissionDenied(self.message)
        return True
