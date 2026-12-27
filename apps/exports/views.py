"""接口层：数据导出（产品方案 6.2 节「数据导出」）。"""

from urllib.parse import quote

from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.models import Permission
from apps.accounts.permissions import RolePermission, require_permission
from apps.common.views import BaseAPIView
from apps.events.models import Event, EventItem
from apps.exports.serializers import RegistrationExportFilterSerializer
from apps.exports.services import ExportService
from apps.registrations.models import Registration

XLSX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@require_permission(Permission.Codes.EXPORT_DATA)
class RegistrationExportView(BaseAPIView):
    """GET /exports/registrations 导出报名表（F-22）。

    成功时直接返回 Excel 文件，是唯一不走统一 JSON 响应体的成功响应；
    出错时仍由异常处理器返回 {code, message, data}。
    """

    permission_classes = [RolePermission]
    serializer_class = RegistrationExportFilterSerializer

    def get(self, request):
        filters = self.get_serializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        conditions = filters.validated_data
        event = get_object_or_404(Event, pk=conditions["event_id"])
        if conditions.get("item_id"):
            item = get_object_or_404(EventItem, pk=conditions["item_id"])
            if item.event_id != event.pk:
                raise ValidationError({"item_id": ["该项目不属于该赛事"]})
        content = ExportService.registrations(Registration.objects.filtered(**conditions))
        stamped = timezone.localtime()
        return HttpResponse(
            content,
            content_type=XLSX_CONTENT_TYPE,
            headers={
                # filename 是给不支持中文文件名的老客户端的备选，filename* 是 UTF-8 编码的中文名
                "Content-Disposition": (
                    f"attachment; filename=registrations_{stamped:%Y%m%d_%H%M}.xlsx; "
                    f"filename*=UTF-8''{quote(f'报名表_{stamped:%Y%m%d_%H%M}.xlsx')}"
                )
            },
        )
