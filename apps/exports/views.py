"""接口层：数据导出（产品方案 6.2 节「数据导出」）。

三个导出接口成功时直接返回 Excel 文件，不走统一响应体；出错时仍由异常处理器
返回 {code, message, data}。
"""

from urllib.parse import quote

from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.models import Permission
from apps.accounts.permissions import RolePermission, require_permission
from apps.common.views import BaseAPIView
from apps.events.models import Event, EventItem
from apps.exports.serializers import (
    RegistrationExportFilterSerializer,
    ResultExportFilterSerializer,
    ScheduleExportFilterSerializer,
)
from apps.exports.services import ExportService
from apps.registrations.models import Registration
from apps.schedules.models import Schedule

XLSX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
# 导出成绩表时缺省包含的成绩状态：已提交给管理员的
SUBMITTED = (Schedule.ResultStatus.PENDING, Schedule.ResultStatus.PUBLISHED)


def _xlsx_response(content, ascii_name, name):
    """文件响应。filename 是给不支持中文文件名的老客户端的备选，filename* 是 UTF-8 编码的中文名"""
    stamped = timezone.localtime()
    return HttpResponse(
        content,
        content_type=XLSX_CONTENT_TYPE,
        headers={
            "Content-Disposition": (
                f"attachment; filename={ascii_name}_{stamped:%Y%m%d_%H%M}.xlsx; "
                f"filename*=UTF-8''{quote(f'{name}_{stamped:%Y%m%d_%H%M}.xlsx')}"
            )
        },
    )


def _check_item(conditions):
    """项目筛选给定时，项目须属于所选赛事"""
    event = get_object_or_404(Event, pk=conditions["event_id"])
    if conditions.get("item_id"):
        item = get_object_or_404(EventItem, pk=conditions["item_id"])
        if item.event_id != event.pk:
            raise ValidationError({"item_id": ["该项目不属于该赛事"]})
    return event


@require_permission(Permission.Codes.EXPORT_DATA)
class RegistrationExportView(BaseAPIView):
    """GET /exports/registrations 导出报名表（F-22）"""

    permission_classes = [RolePermission]
    serializer_class = RegistrationExportFilterSerializer

    def get(self, request):
        filters = self.get_serializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        conditions = filters.validated_data
        _check_item(conditions)
        content = ExportService.registrations(Registration.objects.filtered(**conditions))
        return _xlsx_response(content, "registrations", "报名表")


@require_permission(Permission.Codes.EXPORT_DATA)
class ScheduleExportView(BaseAPIView):
    """GET /exports/schedules 导出赛程表（F-23）：按赛事导出，可再按项目、比赛日缩小范围"""

    permission_classes = [RolePermission]
    serializer_class = ScheduleExportFilterSerializer

    def get(self, request):
        filters = self.get_serializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        conditions = filters.validated_data
        _check_item(conditions)
        queryset = Schedule.objects.filter(item__event_id=conditions["event_id"])
        if conditions.get("item_id"):
            queryset = queryset.filter(item_id=conditions["item_id"])
        if conditions.get("date"):
            queryset = queryset.on_date(conditions["date"])
        return _xlsx_response(ExportService.schedules(queryset), "schedules", "赛程表")


@require_permission(Permission.Codes.EXPORT_DATA)
class ResultExportView(BaseAPIView):
    """GET /exports/results 导出成绩表（F-19）：按赛事导出，可再按项目、成绩状态缩小范围。

    缺省导出已提交的成绩（待发布与已发布）；指定 status 时只导出该状态的。
    """

    permission_classes = [RolePermission]
    serializer_class = ResultExportFilterSerializer

    def get(self, request):
        filters = self.get_serializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        conditions = filters.validated_data
        _check_item(conditions)
        queryset = Schedule.objects.filter(
            item__event_id=conditions["event_id"],
            result_status__in=[conditions["status"]] if conditions.get("status") else SUBMITTED,
        )
        if conditions.get("item_id"):
            queryset = queryset.filter(item_id=conditions["item_id"])
        return _xlsx_response(ExportService.results(queryset), "results", "成绩表")
