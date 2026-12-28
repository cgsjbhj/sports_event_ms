"""URL 路由。接口的基础路径是 /api/v1（产品方案 6.1 节）。"""

from django.urls import include, path, re_path

from sports_event_ms import views

urlpatterns = [
    path("api/v1/", include("apps.accounts.urls")),
    path("api/v1/", include("apps.events.urls")),
    path("api/v1/", include("apps.registrations.urls")),
    path("api/v1/", include("apps.schedules.urls")),
    path("api/v1/", include("apps.results.urls")),
    path("api/v1/", include("apps.notices.urls")),
    path("api/v1/", include("apps.exports.urls")),
    # 健康检查：容器编排的存活探针与就绪探针用，不需要登录
    path("api/v1/health", views.health),
    path("api/v1/health/ready", views.readiness),
    # /api 下没有匹配的地址直接返回统一响应体。开发时 Django 默认给的是它自己的 404 网页，
    # 加上这一条，开发与部署返回的都是 JSON
    re_path(r"^api/.*$", views.page_not_found),
]

# 未匹配到任何路由、以及视图之外的未处理异常，也返回统一响应体
handler404 = "sports_event_ms.views.page_not_found"
handler500 = "sports_event_ms.views.server_error"
