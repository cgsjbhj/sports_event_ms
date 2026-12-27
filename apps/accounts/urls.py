"""认证、用户、角色与权限的路由。挂载在 /api/v1/ 下，路径不带末尾斜杠（与产品方案 6.2 节一致）。"""

from django.urls import include, path

from apps.accounts.views import (
    LoginView,
    LogoutView,
    MeView,
    PermissionListView,
    RegisterView,
    RoleListView,
    RolePermissionView,
    UserViewSet,
)
from apps.common.routers import build_router

# 方案 6.2 只给 /users/{id} 定义了 PUT 与 DELETE，详情路由只保留这两个方法
router = build_router({"put": "update", "delete": "destroy"})
router.register("users", UserViewSet, basename="users")

urlpatterns = [
    path("auth/register", RegisterView.as_view()),
    path("auth/login", LoginView.as_view()),
    path("auth/logout", LogoutView.as_view()),
    path("auth/me", MeView.as_view()),
    path("roles", RoleListView.as_view()),
    path("permissions", PermissionListView.as_view()),
    path("roles/<str:code>/permissions", RolePermissionView.as_view()),
    path("", include(router.urls)),
]
