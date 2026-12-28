"""接口层：赛事与比赛项目（产品方案 6.2 节「赛事与项目」）。

视图只做参数校验与序列化，业务规则在 EventService / EventItemService。
"""

from django.shortcuts import get_object_or_404
from rest_framework import viewsets
from rest_framework.exceptions import NotAuthenticated, PermissionDenied

from apps.accounts.authentication import OptionalJWTAuthentication
from apps.accounts.models import Permission
from apps.accounts.permissions import RolePermission, require_permission
from apps.common.responses import OkResponse
from apps.common.views import BaseAPIView, PublicActionsMixin
from apps.events.models import Event
from apps.events.serializers import (
    EventCreateSerializer,
    EventDetailSerializer,
    EventFilterSerializer,
    EventItemSerializer,
    EventItemWriteSerializer,
    EventSerializer,
    EventUpdateSerializer,
)
from apps.events.services import EventItemService, EventService


def _event_detail(event):
    """单场赛事的响应数据：带统计列与比赛项目"""
    return EventDetailSerializer(Event.objects.with_stats().get(pk=event.pk)).data


@require_permission(Permission.Codes.EVENT_MANAGE)
class EventViewSet(PublicActionsMixin, viewsets.GenericViewSet):
    """赛事（F-05、F-07）。列表与详情是公开接口；发布、修改、删除需要赛事维护权限"""

    permission_classes = [RolePermission]
    # 主键是整数：/events/abc 这类地址不匹配详情路由，由兜底路由按 404 处理
    lookup_value_regex = r"\d+"
    PUBLIC_ACTIONS = ("list", "retrieve")
    # 公开接口对带着 Token 的请求识别用户：详情按权限决定是否给出编排进度
    authentication_classes = [OptionalJWTAuthentication]
    optional_authentication = True

    def get_serializer_class(self):
        """入参用的序列化器；异常处理器靠它把校验信息写成「赛事名称：…」"""
        if self.action == "create":
            return EventCreateSerializer
        if self.action == "update":
            return EventUpdateSerializer
        return EventFilterSerializer

    def get_queryset(self):
        """赛事列表：可按状态筛选，带项目数与报名人次"""
        filters = EventFilterSerializer(data=self.request.query_params)
        filters.is_valid(raise_exception=True)
        status = filters.validated_data.get("status")
        queryset = Event.objects.with_stats().display_order()
        if status:
            queryset = queryset.filter(status=status)
        return queryset

    def list(self, request, *args, **kwargs):
        """GET /events 赛事列表"""
        page = self.paginate_queryset(self.get_queryset())
        return self.get_paginated_response(EventSerializer(page, many=True).data)

    def retrieve(self, request, *args, **kwargs):
        """GET /events/{id} 赛事详情，含比赛项目。

        带 with_progress=1 时给每个比赛项目附上编排进度（后台「待编排项目」队列用）：
        只有带赛事维护或赛程编排权限的请求才算，其余请求的项目里没有这一项。
        """
        event = get_object_or_404(Event.objects.with_stats(), pk=kwargs["pk"])
        context = {"with_progress": False}
        if request.query_params.get("with_progress") == "1":
            user = request.user
            if not user.is_authenticated:
                raise NotAuthenticated()
            if not (
                user.has_permission(Permission.Codes.EVENT_MANAGE)
                or user.has_permission(Permission.Codes.SCHEDULE_ARRANGE)
            ):
                raise PermissionDenied("只有赛事维护或赛程编排权限才能查看编排进度")
            context["with_progress"] = True
        return OkResponse(EventDetailSerializer(event, context=context).data)

    def create(self, request):
        """POST /events 发布赛事"""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        event = EventService.create(request.user, **serializer.validated_data)
        return OkResponse(_event_detail(event), status=201)

    def update(self, request, pk=None):
        """PUT /events/{id} 修改赛事"""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        event = EventService.update(self.get_object(), **serializer.validated_data)
        return OkResponse(_event_detail(event))

    def destroy(self, request, pk=None):
        """DELETE /events/{id} 删除赛事"""
        EventService.delete(self.get_object())
        return OkResponse(message="删除成功")


@require_permission(Permission.Codes.EVENT_MANAGE)
class EventItemCreateView(BaseAPIView):
    """POST /events/{id}/items 新增比赛项目（F-06）"""

    permission_classes = [RolePermission]
    serializer_class = EventItemWriteSerializer

    def post(self, request, event_pk):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = EventItemService.create(event_pk, **serializer.validated_data)
        return OkResponse(EventItemSerializer(item).data, status=201)


@require_permission(Permission.Codes.EVENT_MANAGE)
class EventItemView(BaseAPIView):
    """PUT /items/{id} 修改比赛项目；DELETE /items/{id} 删除比赛项目（F-06）"""

    permission_classes = [RolePermission]
    serializer_class = EventItemWriteSerializer

    def put(self, request, pk):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = EventItemService.update(pk, **serializer.validated_data)
        return OkResponse(EventItemSerializer(item).data)

    def delete(self, request, pk):
        EventItemService.delete(pk)
        return OkResponse(message="删除成功")
