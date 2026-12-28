"""赛程的路由。挂在 /api/v1/ 下，路径不带末尾斜杠（与产品方案 6.2 节一致）。

方案 6.2 给 /schedules/{id} 定义了 PUT 与 DELETE；/schedules/my、/schedules/judge、
/schedules/{id}/publish、/schedules/{id}/finish 是视图集上的动作。
"""

from django.urls import include, path

from apps.common.routers import build_router
from apps.schedules.views import ScheduleViewSet

router = build_router({"put": "update", "delete": "destroy"})
router.register("schedules", ScheduleViewSet, basename="schedules")

urlpatterns = [path("", include(router.urls))]
