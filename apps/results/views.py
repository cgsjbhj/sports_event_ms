"""接口层：成绩录入、发布与查询（产品方案 6.2 节「成绩」）。

视图只做参数校验与序列化，业务规则在 ResultService。
"""

from django.db.models import Case, IntegerField, When
from django.shortcuts import get_object_or_404
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied

from apps.accounts.models import Permission
from apps.accounts.permissions import RolePermission, require_permission
from apps.common.responses import OkResponse
from apps.common.views import BaseAPIView, PublicActionsMixin
from apps.results.models import Result
from apps.results.serializers import (
    MyResultSerializer,
    PublicResultSerializer,
    ResultEnterSerializer,
    ResultFilterSerializer,
    ScheduleSheetSerializer,
)
from apps.results.services import ResultService
from apps.schedules.models import Schedule
from apps.schedules.serializers import ScheduleSerializer

ARRANGE = Permission.Codes.SCHEDULE_ARRANGE
ENTER = Permission.Codes.RESULT_ENTER
PUBLISH = Permission.Codes.RESULT_PUBLISH


def _sheet_queryset():
    return Schedule.objects.with_counts().select_related("item__event", "judge")


def published_results():
    """对外发布的成绩：赛程已发布，且成绩已发布（规则 R-10）。

    既没有成绩、备注也是正常的空行不算成绩，不对外显示。结果按比赛时间、组别、名次排列，
    没有名次的（弃权、犯规）排在同一场的最后。
    """
    return (
        Result.objects.filter(
            schedule__published=1, schedule__result_status=Schedule.ResultStatus.PUBLISHED
        )
        .exclude(score=None, remark=Result.Remark.NORMAL)
        .select_related("schedule__item__event", "schedule__judge", "registration__user")
        .annotate(unranked=Case(When(rank=None, then=1), default=0, output_field=IntegerField()))
        .order_by("schedule__start_time", "schedule__heat_no", "unranked", "rank", "pk")
    )


@require_permission(ARRANGE, ENTER, PUBLISH)
class ScheduleResultsView(BaseAPIView):
    """/schedules/{id}/results：GET 是一场赛程的录入表，POST 保存或提交本场成绩"""

    permission_classes = [RolePermission]
    # 录入成绩的入参；异常处理器靠它把校验信息写成中文提示
    serializer_class = ResultEnterSerializer

    def get(self, request, pk):
        """GET /schedules/{id}/results：该场裁判与管理员可以查看"""
        schedule = get_object_or_404(_sheet_queryset(), pk=pk)
        user = request.user
        if not (
            user.has_permission(ARRANGE)
            or user.has_permission(PUBLISH)
            or (user.has_permission(ENTER) and schedule.judge_id == user.pk)
        ):
            raise PermissionDenied("只有本场赛程的录入裁判或管理员可以查看")
        return OkResponse(ScheduleSheetSerializer(schedule).data)

    def post(self, request, pk):
        """POST /schedules/{id}/results：只有本场赛程的录入裁判可以录入"""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        rows = [
            {
                "registration_id": row["registration_id"],
                "score": row.get("score"),
                "remark": row.get("remark", Result.Remark.NORMAL),
            }
            for row in data["results"]
        ]
        schedule, _ = ResultService.enter(request.user, pk, rows, submit=data["submit"])
        sheet = get_object_or_404(_sheet_queryset(), pk=schedule.pk)
        return OkResponse(ScheduleSheetSerializer(sheet).data)


@require_permission(PUBLISH)
class ResultPublishView(BaseAPIView):
    """PATCH /schedules/{id}/results/publish 发布成绩（F-17）"""

    permission_classes = [RolePermission]

    def patch(self, request, pk):
        schedule = ResultService.publish(pk)
        return OkResponse(
            ScheduleSerializer(get_object_or_404(_sheet_queryset(), pk=schedule.pk)).data
        )


@require_permission(PUBLISH)
class ResultRevokeView(BaseAPIView):
    """PATCH /schedules/{id}/results/revoke 撤回成绩（F-17）"""

    permission_classes = [RolePermission]

    def patch(self, request, pk):
        schedule = ResultService.revoke(pk)
        return OkResponse(
            ScheduleSerializer(get_object_or_404(_sheet_queryset(), pk=schedule.pk)).data
        )


@require_permission(mine=Permission.Codes.RESULT_QUERY_MINE)
class ResultViewSet(PublicActionsMixin, viewsets.GenericViewSet):
    """成绩查询（F-18）：GET /results 是公开的已发布成绩，GET /results/my 是本人的成绩"""

    permission_classes = [RolePermission]
    serializer_class = ResultFilterSerializer
    PUBLIC_ACTIONS = ("list",)

    def filtered(self, request):
        filters = ResultFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        conditions = filters.validated_data
        queryset = published_results()
        if conditions.get("event_id"):
            queryset = queryset.filter(schedule__item__event_id=conditions["event_id"])
        if conditions.get("item_id"):
            queryset = queryset.filter(schedule__item_id=conditions["item_id"])
        if conditions.get("round"):
            queryset = queryset.filter(schedule__round=conditions["round"])
        return queryset

    def list(self, request, *args, **kwargs):
        """GET /results 已发布的成绩"""
        page = self.paginate_queryset(self.filtered(request))
        return self.get_paginated_response(PublicResultSerializer(page, many=True).data)

    @action(detail=False, methods=["get"], url_path="my")
    def mine(self, request):
        """GET /results/my 我的成绩：只含本人、且已发布的"""
        page = self.paginate_queryset(
            self.filtered(request).filter(registration__user=request.user)
        )
        return self.get_paginated_response(MyResultSerializer(page, many=True).data)
