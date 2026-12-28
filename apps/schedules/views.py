"""接口层：赛程编排、发布与查询（产品方案 6.2 节「赛程」）。

视图只做参数校验与序列化，业务规则在 ScheduleService。
"""

from django.shortcuts import get_object_or_404
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotAuthenticated, PermissionDenied
from rest_framework.permissions import IsAuthenticated

from apps.accounts.authentication import OptionalJWTAuthentication
from apps.accounts.models import Permission
from apps.accounts.permissions import RolePermission, require_permission
from apps.common.responses import OkResponse
from apps.common.views import PublicActionsMixin
from apps.results.serializers import ScheduleSheetSerializer
from apps.schedules.models import Schedule
from apps.schedules.serializers import (
    ScheduleCreateSerializer,
    ScheduleFilterSerializer,
    ScheduleSerializer,
    ScheduleUpdateSerializer,
)
from apps.schedules.services import ScheduleService

ARRANGE = Permission.Codes.SCHEDULE_ARRANGE
ENTER = Permission.Codes.RESULT_ENTER


def _schedule_rows():
    return Schedule.objects.with_counts().select_related("item__event", "judge")


@require_permission(
    create=ARRANGE,
    update=ARRANGE,
    destroy=ARRANGE,
    publish=ARRANGE,
    mine=Permission.Codes.SCHEDULE_QUERY_MINE,
    judge=ENTER,
)
class ScheduleViewSet(PublicActionsMixin, viewsets.GenericViewSet):
    """赛程（F-12 至 F-14）"""

    permission_classes = [RolePermission]
    # 列表是公开接口，但对带着 Token 的请求要识别用户（管理员借此查看未发布的赛程）
    authentication_classes = [OptionalJWTAuthentication]
    PUBLIC_ACTIONS = ("list",)
    optional_authentication = True
    # 主键是整数：/schedules/my、/schedules/judge 不会被详情路由截走
    lookup_value_regex = r"\d+"

    def get_permissions(self):
        # 「结束比赛」由视图按「管理员或本场裁判」判断
        if self.request_action() == "finish":
            return [IsAuthenticated()]
        return super().get_permissions()

    def get_serializer_class(self):
        """入参用的序列化器；异常处理器靠它把校验信息写成中文提示"""
        if self.action == "create":
            return ScheduleCreateSerializer
        if self.action == "update":
            return ScheduleUpdateSerializer
        return ScheduleFilterSerializer

    def filtered(self, request):
        """按赛事、项目、比赛日、成绩状态筛选"""
        filters = ScheduleFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        conditions = filters.validated_data
        queryset = _schedule_rows()
        if conditions.get("event_id"):
            queryset = queryset.filter(item__event_id=conditions["event_id"])
        if conditions.get("item_id"):
            queryset = queryset.filter(item_id=conditions["item_id"])
        if conditions.get("date"):
            queryset = queryset.on_date(conditions["date"])
        if conditions.get("result_status"):
            queryset = queryset.filter(result_status=conditions["result_status"])
        return conditions, queryset

    def list(self, request, *args, **kwargs):
        """GET /schedules 赛程列表。

        默认只返回已发布的赛程（规则 R-10）；带赛程编排权限的用户加 scope=all 时返回全部。
        """
        conditions, queryset = self.filtered(request)
        if conditions.get("scope") == "all":
            user = request.user
            if not user.is_authenticated:
                raise NotAuthenticated()
            if not user.has_permission(ARRANGE):
                raise PermissionDenied("只有赛程编排权限才能查看未发布的赛程")
        else:
            queryset = queryset.filter(published=1)
        page = self.paginate_queryset(queryset)
        return self.get_paginated_response(ScheduleSerializer(page, many=True).data)

    def write_data(self):
        """校验后的入参。录入裁判在请求体里叫 judge（用户编号），业务类的参数名是 judge_id"""
        serializer = self.get_serializer(data=self.request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        data["judge_id"] = data.pop("judge")
        return data

    def create(self, request):
        """POST /schedules 编排赛程（F-12）"""
        schedule = ScheduleService.arrange(**self.write_data())
        return OkResponse(ScheduleSheetSerializer(schedule).data, status=201)

    def update(self, request, pk=None):
        """PUT /schedules/{id} 修改赛程的时间、时长、场地与录入裁判"""
        ScheduleService.update(pk, **self.write_data())
        schedule = get_object_or_404(_schedule_rows(), pk=pk)
        return OkResponse(ScheduleSerializer(schedule).data)

    def destroy(self, request, pk=None):
        """DELETE /schedules/{id} 删除赛程"""
        ScheduleService.delete(pk)
        return OkResponse(message="删除成功")

    @action(detail=True, methods=["patch"], url_path="publish")
    def publish(self, request, pk=None):
        """PATCH /schedules/{id}/publish 发布赛程（F-13）"""
        ScheduleService.publish(pk)
        schedule = get_object_or_404(_schedule_rows(), pk=pk)
        return OkResponse(ScheduleSerializer(schedule).data)

    @action(detail=True, methods=["patch"], url_path="finish")
    def finish(self, request, pk=None):
        """PATCH /schedules/{id}/finish 把赛程置为已结束：管理员，或这场赛程的录入裁判"""
        schedule = get_object_or_404(Schedule, pk=pk)
        user = request.user
        if not (
            user.has_permission(ARRANGE)
            or (user.has_permission(ENTER) and schedule.judge_id == user.pk)
        ):
            raise PermissionDenied("只有管理员或本场赛程的录入裁判可以结束比赛")
        ScheduleService.finish(pk)
        schedule = get_object_or_404(_schedule_rows(), pk=pk)
        return OkResponse(ScheduleSerializer(schedule).data)

    @action(detail=False, methods=["get"], url_path="my")
    def mine(self, request):
        """GET /schedules/my 我的赛程（F-14）：本人参加的、已发布的赛程"""
        _, queryset = self.filtered(request)
        mine = Schedule.objects.filter(
            published=1, results__registration__user=request.user
        ).values_list("pk")
        page = self.paginate_queryset(queryset.filter(pk__in=mine))
        return self.get_paginated_response(ScheduleSerializer(page, many=True).data)

    @action(detail=False, methods=["get"], url_path="judge")
    def judge(self, request):
        """GET /schedules/judge 我的执裁赛程（F-14）：指派给本人的、已发布的赛程"""
        _, queryset = self.filtered(request)
        page = self.paginate_queryset(queryset.filter(published=1, judge=request.user))
        return self.get_paginated_response(ScheduleSerializer(page, many=True).data)
