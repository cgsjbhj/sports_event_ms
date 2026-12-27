"""运动员报名的路由。挂在 /api/v1/ 下，路径不带末尾斜杠（与产品方案 6.2 节一致）。

方案 6.2 没有定义 /registrations/{id}，所以不保留详情路由；/registrations/my 与
/registrations/{id}/review 是视图集上的两个动作（mine、review）。
"""

from django.urls import include, path

from apps.common.routers import build_router
from apps.registrations.views import RegistrationViewSet

router = build_router({})
router.register("registrations", RegistrationViewSet, basename="registrations")

urlpatterns = [path("", include(router.urls))]
