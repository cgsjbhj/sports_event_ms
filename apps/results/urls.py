"""成绩的路由。挂在 /api/v1/ 下，路径不带末尾斜杠（与产品方案 6.2 节一致）。

/schedules/{id}/results 及其下的 publish、revoke 属于成绩模块，所以在这里挂载。
"""

from django.urls import include, path

from apps.common.routers import build_router
from apps.results.views import (
    ResultPublishView,
    ResultRevokeView,
    ResultViewSet,
    ScheduleResultsView,
)

# 方案 6.2 只给 /results 定义了 GET，没有详情路由
router = build_router({})
router.register("results", ResultViewSet, basename="results")

urlpatterns = [
    path("", include(router.urls)),
    path("schedules/<int:pk>/results", ScheduleResultsView.as_view()),
    path("schedules/<int:pk>/results/publish", ResultPublishView.as_view()),
    path("schedules/<int:pk>/results/revoke", ResultRevokeView.as_view()),
]
