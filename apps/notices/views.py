"""接口层：公告（产品方案 6.2 节「公告」）。

视图只做参数校验与序列化，业务规则在 NoticeService。
"""

from django.shortcuts import get_object_or_404
from rest_framework import viewsets
from rest_framework.exceptions import NotAuthenticated, NotFound, PermissionDenied

from apps.accounts.authentication import OptionalJWTAuthentication
from apps.accounts.models import Permission
from apps.accounts.permissions import RolePermission, require_permission
from apps.common.responses import OkResponse
from apps.common.views import PublicActionsMixin
from apps.notices.models import Notice
from apps.notices.serializers import (
    NoticeDetailSerializer,
    NoticeFilterSerializer,
    NoticeListSerializer,
    NoticeWriteSerializer,
)
from apps.notices.services import NoticeService

MANAGE = Permission.Codes.NOTICE_MANAGE
PUBLISHED = Notice.Status.PUBLISHED


def _can_manage(user):
    """用户是否有公告管理权限；未登录的访客没有"""
    return user.is_authenticated and user.has_permission(MANAGE)


@require_permission(MANAGE)
class NoticeViewSet(PublicActionsMixin, viewsets.GenericViewSet):
    """公告（F-20、F-21）。列表与详情是公开接口，只给出已发布的公告（规则 R-10）；
    新增、修改、删除需要公告管理权限。
    """

    permission_classes = [RolePermission]
    # 列表与详情是公开接口，但对带着 Token 的请求要识别用户（管理员借此查看草稿）
    authentication_classes = [OptionalJWTAuthentication]
    PUBLIC_ACTIONS = ("list", "retrieve")
    optional_authentication = True
    # 主键是整数：/notices/abc 这类地址不匹配详情路由，由兜底路由按 404 处理
    lookup_value_regex = r"\d+"

    def get_serializer_class(self):
        """入参用的序列化器；异常处理器靠它把校验信息写成「公告标题：…」"""
        if self.action in ("create", "update"):
            return NoticeWriteSerializer
        return NoticeFilterSerializer

    def list(self, request, *args, **kwargs):
        """GET /notices 公告列表（F-21）。

        默认只返回已发布的公告，置顶的在前（规则 R-10）；带公告管理权限的用户加 scope=all 时
        连同草稿一起返回，草稿排在最后。
        """
        filters = NoticeFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        if filters.validated_data.get("scope") == "all":
            user = request.user
            if not user.is_authenticated:
                raise NotAuthenticated()
            if not user.has_permission(MANAGE):
                raise PermissionDenied("只有公告管理权限才能查看草稿")
            queryset = Notice.objects.display_order()
        else:
            queryset = Notice.objects.filter(status=PUBLISHED)
        # 带上关联赛事，序列化时不必逐条再查数据库
        page = self.paginate_queryset(queryset.select_related("event"))
        return self.get_paginated_response(NoticeListSerializer(page, many=True).data)

    def retrieve(self, request, pk=None):
        """GET /notices/{id} 公告详情（F-21）。草稿只有公告管理权限能看，其余请求按「不存在」返回"""
        notice = get_object_or_404(Notice.objects.select_related("event", "created_by"), pk=pk)
        if notice.status != PUBLISHED and not _can_manage(request.user):
            raise NotFound("公告不存在")
        return OkResponse(NoticeDetailSerializer(notice).data)

    def create(self, request):
        """POST /notices 新增公告；status 传已发布即为发布（F-20）"""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        notice = NoticeService.create(request.user, **serializer.validated_data)
        return OkResponse(NoticeDetailSerializer(notice).data, status=201)

    def update(self, request, pk=None):
        """PUT /notices/{id} 修改公告（F-20）"""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        notice = NoticeService.update(pk, **serializer.validated_data)
        return OkResponse(NoticeDetailSerializer(notice).data)

    def destroy(self, request, pk=None):
        """DELETE /notices/{id} 删除公告（F-20）"""
        NoticeService.delete(pk)
        return OkResponse(message="删除成功")
