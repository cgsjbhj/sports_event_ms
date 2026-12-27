"""接口层：运动员报名与审核（产品方案 6.2 节「运动员报名」）。

视图只做参数校验与序列化，业务规则在 RegistrationService。
"""

from rest_framework import viewsets
from rest_framework.decorators import action

from apps.accounts.models import Permission
from apps.accounts.permissions import RolePermission, require_permission
from apps.common.responses import OkResponse
from apps.registrations.models import Registration
from apps.registrations.serializers import (
    AdminRegistrationSerializer,
    RegistrationFilterSerializer,
    RegistrationReviewSerializer,
    RegistrationSerializer,
    RegistrationSubmitSerializer,
)
from apps.registrations.services import RegistrationService


@require_permission(
    create=Permission.Codes.REGISTRATION_SUBMIT,
    mine=Permission.Codes.REGISTRATION_SUBMIT,
    list=Permission.Codes.REGISTRATION_REVIEW,
    review=Permission.Codes.REGISTRATION_REVIEW,
)
class RegistrationViewSet(viewsets.GenericViewSet):
    """报名（F-09 至 F-11）。提交与「我的报名」需要在线报名权限；报名列表与审核需要报名审核权限"""

    permission_classes = [RolePermission]
    # 主键是整数：/registrations/my 不会被详情路由截走
    lookup_value_regex = r"\d+"

    def get_serializer_class(self):
        """入参用的序列化器；异常处理器靠它把校验信息写成「比赛项目：…」"""
        if self.action == "create":
            return RegistrationSubmitSerializer
        if self.action == "review":
            return RegistrationReviewSerializer
        return RegistrationFilterSerializer

    def get_queryset(self):
        """报名列表：可按赛事、项目、状态筛选，关键字匹配姓名、学号、报名编号"""
        filters = RegistrationFilterSerializer(data=self.request.query_params)
        filters.is_valid(raise_exception=True)
        return Registration.objects.filtered(**filters.validated_data)

    def list(self, request, *args, **kwargs):
        """GET /registrations 报名列表，供审核（F-10）"""
        page = self.paginate_queryset(self.get_queryset())
        return self.get_paginated_response(AdminRegistrationSerializer(page, many=True).data)

    def create(self, request):
        """POST /registrations 提交报名（F-09）"""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        registrations = RegistrationService.submit(
            request.user, data["item_ids"], unit=data["unit"]
        )
        return OkResponse({"reg_nos": [reg.reg_no for reg in registrations]}, status=201)

    # 路径按方案 6.2 是 /registrations/my，与方法名不同，所以要显式给出
    @action(detail=False, methods=["get"], url_path="my")
    def mine(self, request):
        """GET /registrations/my 我的报名（F-11）"""
        page = self.paginate_queryset(Registration.objects.filter(user=request.user))
        return self.get_paginated_response(RegistrationSerializer(page, many=True).data)

    @action(detail=True, methods=["patch"])
    def review(self, request, pk=None):
        """PATCH /registrations/{id}/review 审核报名（F-10）"""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        registration = RegistrationService.review(
            request.user, pk, approved=data["approved"], remark=data.get("remark")
        )
        return OkResponse(AdminRegistrationSerializer(registration).data)
