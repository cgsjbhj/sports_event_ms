"""序列化器：只做参数校验与数据序列化，业务规则在 ResultService。"""

from rest_framework import serializers

from apps.results.models import Result
from apps.schedules.models import Schedule
from apps.schedules.serializers import ScheduleSerializer


def format_score(value):
    """成绩去掉末尾多余的 0：11.280 显示为 11.28，100.000 显示为 100；没有成绩时为空"""
    if value is None:
        return None
    text = f"{value:f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


class ResultRowSerializer(serializers.ModelSerializer):
    """录入表里的一名运动员：本人的报名信息与已录的成绩"""

    reg_no = serializers.CharField(source="registration.reg_no", read_only=True)
    name = serializers.CharField(source="registration.user.real_name", read_only=True)
    student_no = serializers.CharField(
        source="registration.user.student_no", read_only=True, allow_null=True
    )
    unit = serializers.SerializerMethodField()
    score = serializers.SerializerMethodField()

    class Meta:
        model = Result
        fields = [
            "registration_id",
            "reg_no",
            "name",
            "student_no",
            "unit",
            "score",
            "remark",
            "rank",
            "points",
            "entered_at",
        ]

    def get_unit(self, obj):
        # 报名时填写的单位；没有填写时取账号上的单位
        return obj.registration.unit or obj.registration.user.unit or ""

    def get_score(self, obj):
        return format_score(obj.score)


class ScheduleSheetSerializer(ScheduleSerializer):
    """一场赛程及其录入表（参赛名单与已录成绩）：裁判录成绩、管理员预览时用"""

    rank_rule = serializers.CharField(source="item.rank_rule", read_only=True)
    rank_rule_label = serializers.CharField(source="item.get_rank_rule_display", read_only=True)
    score_unit = serializers.CharField(source="item.unit", read_only=True)
    results = serializers.SerializerMethodField()

    class Meta(ScheduleSerializer.Meta):
        fields = ScheduleSerializer.Meta.fields + [
            "rank_rule",
            "rank_rule_label",
            "score_unit",
            "results",
        ]

    def get_results(self, obj):
        rows = obj.results.select_related("registration__user")
        return ResultRowSerializer(rows, many=True).data


class ResultInputSerializer(serializers.Serializer):
    """录入表里的一行：registration_id 是报名编号的数据库编号，弃权、犯规时成绩留空"""

    registration_id = serializers.IntegerField(min_value=1, label="运动员")
    score = serializers.DecimalField(
        max_digits=10,
        decimal_places=3,
        min_value=0,
        required=False,
        allow_null=True,
        label="成绩",
    )
    remark = serializers.ChoiceField(choices=Result.Remark.choices, default=Result.Remark.NORMAL)


class ResultEnterSerializer(serializers.Serializer):
    """录入成绩的入参。submit 为真时提交并自动排名，否则只是保存"""

    submit = serializers.BooleanField(default=False, label="提交")
    results = serializers.ListField(child=ResultInputSerializer(), allow_empty=False, label="成绩")


class PublicResultSerializer(serializers.ModelSerializer):
    """已发布成绩里的一名运动员。

    对外不给出学号、报名编号等可识别到个人的信息，只有姓名与单位。
    """

    name = serializers.CharField(source="registration.user.real_name", read_only=True)
    unit = serializers.SerializerMethodField()
    score = serializers.SerializerMethodField()
    schedule_id = serializers.IntegerField(read_only=True)
    schedule_no = serializers.CharField(source="schedule.schedule_no", read_only=True)
    round = serializers.CharField(source="schedule.round", read_only=True)
    heat_no = serializers.IntegerField(source="schedule.heat_no", read_only=True)
    round_label = serializers.CharField(source="schedule.round_label", read_only=True)
    start_time = serializers.DateTimeField(source="schedule.start_time", read_only=True)
    venue = serializers.CharField(source="schedule.venue", read_only=True)
    judge_name = serializers.CharField(
        source="schedule.judge.real_name", read_only=True, allow_null=True
    )
    event_id = serializers.IntegerField(source="schedule.item.event_id", read_only=True)
    event_name = serializers.CharField(source="schedule.item.event.name", read_only=True)
    item_id = serializers.IntegerField(source="schedule.item_id", read_only=True)
    item_name = serializers.CharField(source="schedule.item.name", read_only=True)
    group_name = serializers.CharField(source="schedule.item.group_name", read_only=True)
    score_unit = serializers.CharField(source="schedule.item.unit", read_only=True)
    rank_rule_label = serializers.CharField(
        source="schedule.item.get_rank_rule_display", read_only=True
    )

    class Meta:
        model = Result
        fields = [
            "rank",
            "points",
            "score",
            "remark",
            "name",
            "unit",
            "schedule_id",
            "schedule_no",
            "round",
            "heat_no",
            "round_label",
            "start_time",
            "venue",
            "judge_name",
            "event_id",
            "event_name",
            "item_id",
            "item_name",
            "group_name",
            "score_unit",
            "rank_rule_label",
        ]

    def get_unit(self, obj):
        return obj.registration.unit or obj.registration.user.unit or ""

    def get_score(self, obj):
        return format_score(obj.score)


class MyResultSerializer(PublicResultSerializer):
    """运动员本人的成绩：另带自己报名的编号"""

    class Meta(PublicResultSerializer.Meta):
        fields = PublicResultSerializer.Meta.fields + ["registration_id"]


class ResultFilterSerializer(serializers.Serializer):
    """已发布成绩的筛选条件（方案 6.2 节：可按赛事、项目、组别筛选；组别随项目确定）"""

    event_id = serializers.IntegerField(min_value=1, label="赛事", required=False, allow_null=True)
    item_id = serializers.IntegerField(min_value=1, label="项目", required=False, allow_null=True)
    round = serializers.ChoiceField(
        choices=Schedule.Round.choices, label="轮次", required=False, allow_blank=True
    )

    def validate(self, attrs):
        # 筛选框清空时前端会传空串，按「不筛选」处理
        return {key: (None if value == "" else value) for key, value in attrs.items()}
