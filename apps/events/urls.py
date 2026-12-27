"""赛事与比赛项目的路由。挂在 /api/v1/ 下，路径不带末尾斜杠（与产品方案 6.2 节一致）。"""

from django.urls import include, path

from apps.common.routers import build_router
from apps.events.views import EventItemCreateView, EventItemView, EventViewSet

# 方案 6.2 给 /events/{id} 定义了 GET、PUT、DELETE 三个方法
router = build_router({"get": "retrieve", "put": "update", "delete": "destroy"})
router.register("events", EventViewSet, basename="events")

urlpatterns = [
    path("", include(router.urls)),
    path("events/<int:event_pk>/items", EventItemCreateView.as_view()),
    path("items/<int:pk>", EventItemView.as_view()),
]
