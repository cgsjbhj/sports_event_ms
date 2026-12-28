"""序列化器：只做参数校验与数据序列化，业务规则在 ScheduleService。"""

from rest_framework import serializers

from apps.common.serializers import NotBlankField
from apps.schedules.models import Schedule


class ScheduleCreateSerializer(serializers.Serializer):
    """编排赛程的入参（F-12）。capacity 是本场人数，不传时由业务规则决定"""

    item_id = serializers.IntegerField(min_value=1, label="比赛项目")
    round = serializers.ChoiceField(choices=Schedule.Round.choices, label="轮次")
    start_time = serializers.DateTimeField(label="开始时间")
    duration_minutes = serializers.IntegerField(
        min_value=1,
        max_value=Schedule.MAX_DURATION,
        default=Schedule.DEFAULT_DURATION,
        label="预计时长",
    )
    venue = NotBlankField(max_length=100, label="场地")
    # 录入裁判的用户编号
    judge = serializers.IntegerField(min_value=1, label="录入裁判")
    capacity = serializers.IntegerField(
        min_value=1, max_value=1000, required=False, allow_null=True, label="本场人数"
    )


class ScheduleUpdateSerializer(serializers.Serializer):
    """修改赛程的入参：只能改时间、时长、场地与录入裁判，项目和参赛名单不能改"""

    start_time = serializers.DateTimeField(label="开始时间")
    duration_minutes = serializers.IntegerField(
        min_value=1,
        max_value=Schedule.MAX_DURATION,
        label="预计时长",
    )
    venue = NotBlankField(max_length=100, label="场地")
    judge = serializers.IntegerField(min_value=1, label="录入裁判")


class ScheduleFilterSerializer(serializers.Serializer):
    """赛程列表的筛选条件（方案 6.2 节：可按赛事、日期、项目筛选）。

    scope=all 表示连同未发布的赛程一起取，只有赛程编排权限可用。
    result_status 按成绩状态筛选，后台成绩管理页用。
    """

    event_id = serializers.IntegerField(min_value=1, label="赛事", required=False, allow_null=True)
    item_id = serializers.IntegerField(min_value=1, label="项目", required=False, allow_null=True)
    # 比赛日，按北京时间
    date = serializers.DateField(label="比赛日", required=False)
    scope = serializers.ChoiceField(choices=["all"], label="范围", required=False)
    result_status = serializers.ChoiceField(
        choices=Schedule.ResultStatus.choices, label="成绩状态", required=False
    )

    def to_internal_value(self, data):
        # 筛选框清空时前端会传空串，按「不筛选」处理
        return super().to_internal_value({key: value for key, value in data.items() if value != ""})


class ScheduleSerializer(serializers.ModelSerializer):
    """一场赛程。status 是此刻的比赛状态（按时间推算，手动置为已结束的保持不变）"""

    event_id = serializers.IntegerField(source="item.event_id", read_only=True)
    event_name = serializers.CharField(source="item.event.name", read_only=True)
    item_name = serializers.CharField(source="item.name", read_only=True)
    group_name = serializers.CharField(source="item.group_name", read_only=True)
    round_label = serializers.CharField(read_only=True)
    end_time = serializers.DateTimeField(read_only=True)
    judge_name = serializers.CharField(source="judge.real_name", read_only=True, allow_null=True)
    status = serializers.SerializerMethodField()
    participant_count = serializers.IntegerField(read_only=True, default=0)
    entered_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Schedule
        fields = [
            "id",
            "schedule_no",
            "event_id",
            "event_name",
            "item_id",
            "item_name",
            "group_name",
            "round",
            "heat_no",
            "round_label",
            "start_time",
            "end_time",
            "duration_minutes",
            "venue",
            "judge",
            "judge_name",
            "status",
            "published",
            "result_status",
            "participant_count",
            "entered_count",
            "created_at",
        ]

    def get_status(self, obj):
        return obj.status_at()
