"""接口层：赛事与比赛项目（产品方案 6.2 节「赛事与项目」）。

视图只做参数校验与序列化，业务规则在 EventService / EventItemService。
"""

from django.shortcuts import get_object_or_404
from rest_framework import viewsets
from rest_framework.permissions import AllowAny

from apps.accounts.models import Permission
from apps.accounts.permissions import RolePermission, require_permission
from apps.common.responses import OkResponse
from apps.common.views import BaseAPIView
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
class EventViewSet(viewsets.GenericViewSet):
    """赛事（F-05、F-07）。列表与详情是公开接口；发布、修改、删除需要赛事维护权限"""

    permission_classes = [RolePermission]
    # 主键是整数：/events/abc 这类地址不匹配详情路由，由兜底路由按 404 处理
    lookup_value_regex = r"\d+"
    PUBLIC_ACTIONS = ("list", "retrieve")

    def _is_public(self):
        """当前请求是不是公开接口。

        取认证类发生在 initialize_request 里，早于 self.action 的赋值，所以从路由表里
        请求方法对应的动作判断，不用 self.action。
        """
        action = self.action_map.get(self.request.method.lower())
        return action in self.PUBLIC_ACTIONS

    def get_authenticators(self):
        """公开的两个接口不解析 Token"""
        return [] if self._is_public() else super().get_authenticators()

    def get_permissions(self):
        return [AllowAny()] if self._is_public() else super().get_permissions()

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
        """GET /events/{id} 赛事详情，含比赛项目"""
        event = get_object_or_404(Event.objects.with_stats(), pk=kwargs["pk"])
        return OkResponse(EventDetailSerializer(event).data)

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
