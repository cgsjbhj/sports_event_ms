"""数据导出的路由。挂在 /api/v1/ 下，路径不带末尾斜杠（与产品方案 6.2 节一致）。"""

from django.urls import path

from apps.exports.views import RegistrationExportView

urlpatterns = [path("exports/registrations", RegistrationExportView.as_view())]
