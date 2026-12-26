"""认证、用户、角色与权限的路由。挂载在 /api/v1/ 下，路径不带末尾斜杠（与产品方案 6.2 节一致）。"""

from django.urls import include, path
from rest_framework.routers import SimpleRouter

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

router = SimpleRouter(trailing_slash=False)
# 路由器默认给 /users/{id} 配了 GET、PUT、PATCH、DELETE 四个方法，而方案 6.2 只定义了
# PUT 与 DELETE。把多余的两个从本路由器的详情路由上去掉，访问它们时返回 404。
_detail_route = router.routes[2]
router.routes = [
    *router.routes[:2],
    _detail_route._replace(mapping={"put": "update", "delete": "destroy"}),
    *router.routes[3:],
]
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
