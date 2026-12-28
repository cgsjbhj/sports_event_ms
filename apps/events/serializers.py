"""序列化器：只做参数校验与数据序列化，业务规则在 EventService / EventItemService。"""

from rest_framework import serializers

from apps.common.serializers import NotBlankField
from apps.events.models import Event, EventItem
from apps.registrations.models import Registration
from apps.schedules.services import ScheduleService

# 赛事简介与竞赛规则的最多字数
TEXT_MAX_LENGTH = 2000


class EventSerializer(serializers.ModelSerializer):
    """赛事，用于列表：带项目数、报名人次，以及当前能否报名、不能报名的原因"""

    item_count = serializers.IntegerField(read_only=True, default=0)
    registration_count = serializers.IntegerField(read_only=True, default=0)
    registration_open = serializers.SerializerMethodField()
    registration_state = serializers.SerializerMethodField()
    registration_closed_reason = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = [
            "id",
            "name",
            "start_date",
            "end_date",
            "venue",
            "organizer",
            "reg_start",
            "reg_deadline",
            "status",
            "description",
            "item_count",
            "registration_count",
            "registration_open",
            "registration_state",
            "registration_closed_reason",
        ]

    def get_registration_open(self, obj):
        """现在是否可以报名（规则 R-01）"""
        return obj.registration_closed_reason() is None

    def get_registration_state(self, obj):
        """能否报名的编码：open / not_started / closed / not_open，前端按它决定文案"""
        return obj.registration_state()

    def get_registration_closed_reason(self, obj):
        """现在不能报名的原因，可以报名时为空串。前端直接显示它，不用浏览器的时间再推算一遍"""
        return obj.registration_closed_reason() or ""


class EventDetailSerializer(EventSerializer):
    """赛事详情（F-07）：另带比赛项目，以及同一赛事每人最多可报的项目数"""

    items = serializers.SerializerMethodField()
    entry_limit = serializers.SerializerMethodField()

    class Meta(EventSerializer.Meta):
        fields = EventSerializer.Meta.fields + ["created_at", "items", "entry_limit"]

    def get_items(self, obj):
        items = list(EventItem.objects.with_registered().filter(event=obj))
        if not self.context.get("with_progress"):
            return EventItemSerializer(items, many=True).data
        # 后台「待编排项目」队列用的：编排进度一场赛事只算一次，各项目从 context 里取自己那一份
        return EventItemProgressSerializer(
            items,
            many=True,
            context={**self.context, "progress": ScheduleService.progress_of(items)},
        ).data

    def get_entry_limit(self, obj):
        """规则 R-03 的上限，前端按它限制可勾选的项目数"""
        return Registration.MAX_ITEMS_PER_EVENT


class EventItemSerializer(serializers.ModelSerializer):
    """比赛项目：带排名规则的说法、已报人数与是否满员"""

    rank_rule_label = serializers.CharField(source="get_rank_rule_display", read_only=True)
    registered = serializers.SerializerMethodField()
    is_full = serializers.SerializerMethodField()

    class Meta:
        model = EventItem
        fields = [
            "id",
            "event",
            "name",
            "group_name",
            "format",
            "rank_rule",
            "rank_rule_label",
            "unit",
            "max_entries",
            "registered",
            "is_full",
            "rule",
        ]

    def get_registered(self, obj):
        # 查询没有带 registered 列时现查一次，并记在对象上供 is_full 复用
        if not hasattr(obj, "registered"):
            obj.registered = obj.registered_count()
        return obj.registered

    def get_is_full(self, obj):
        return obj.is_full()


class EventItemProgressSerializer(EventItemSerializer):
    """带编排进度的比赛项目，后台「待编排项目」队列用（F-12）。

    只在 GET /events/{id}?with_progress=1 时出现；进度由调用方一次算好，经 context 传进来。
    """

    progress = serializers.SerializerMethodField()

    class Meta(EventItemSerializer.Meta):
        fields = EventItemSerializer.Meta.fields + ["progress"]

    def get_progress(self, obj):
        return self.context["progress"][obj.pk]


class EventFilterSerializer(serializers.Serializer):
    """赛事列表的筛选条件（方案 6.2：可按状态筛选）"""

    status = serializers.ChoiceField(
        choices=Event.Status.choices, label="赛事状态", required=False, allow_blank=True
    )

    def validate(self, attrs):
        # 筛选框清空时前端会传空串，按「不筛选」处理
        return {key: (None if value == "" else value) for key, value in attrs.items()}


class EventCreateSerializer(serializers.Serializer):
    """发布赛事（F-05）。字段与必填项按原型 admin_events.html 的表单；status 缺省为未开始"""

    name = NotBlankField(max_length=100, label="赛事名称")
    start_date = serializers.DateField(label="开始日期")
    end_date = serializers.DateField(label="结束日期")
    venue = serializers.CharField(
        max_length=100, label="比赛地点", required=False, allow_blank=True
    )
    organizer = serializers.CharField(
        max_length=100, label="主办单位", required=False, allow_blank=True
    )
    reg_start = serializers.DateTimeField(label="报名开始时间", required=False, allow_null=True)
    reg_deadline = serializers.DateTimeField(label="报名截止时间", required=False, allow_null=True)
    status = serializers.ChoiceField(
        choices=Event.Status.choices,
        label="赛事状态",
        required=False,
        default=Event.Status.NOT_STARTED,
    )
    description = serializers.CharField(
        max_length=TEXT_MAX_LENGTH,
        label="赛事简介",
        required=False,
        allow_blank=True,
        style={"base_template": "textarea.html"},
    )

    def validate(self, attrs):
        if attrs["end_date"] < attrs["start_date"]:
            raise serializers.ValidationError({"end_date": ["结束日期不能早于开始日期"]})
        start, deadline = attrs.get("reg_start"), attrs.get("reg_deadline")
        if start is not None and deadline is None:
            raise serializers.ValidationError(
                {"reg_deadline": ["填写了报名开始时间时，须同时填写报名截止时间"]}
            )
        if deadline is not None and deadline.date() >= attrs["start_date"]:
            raise serializers.ValidationError({"reg_deadline": ["报名截止时间须早于开始日期"]})
        if start is not None and deadline is not None and start >= deadline:
            raise serializers.ValidationError({"reg_start": ["报名开始时间须早于报名截止时间"]})
        # 留空的选填项保存为 NULL
        for name in ("venue", "organizer", "description"):
            attrs[name] = attrs.get(name) or None
        return attrs


class EventUpdateSerializer(EventCreateSerializer):
    """修改赛事。status 不传表示保持原状态"""

    status = serializers.ChoiceField(
        choices=Event.Status.choices,
        label="赛事状态",
        required=False,
        allow_null=True,
        default=None,
    )


class EventItemWriteSerializer(serializers.Serializer):
    """新增 / 修改比赛项目的入参（F-06）。字段与必填项按方案 4.2.4"""

    name = NotBlankField(max_length=50, label="项目名称")
    group_name = NotBlankField(max_length=20, label="组别")
    format = serializers.CharField(max_length=50, label="赛制", required=False, allow_blank=True)
    rank_rule = serializers.ChoiceField(choices=EventItem.RankRule.choices, label="排名规则")
    unit = serializers.ChoiceField(choices=EventItem.Unit.choices, label="成绩单位")
    max_entries = serializers.IntegerField(min_value=1, max_value=9999, label="限报人数")
    rule = serializers.CharField(
        max_length=TEXT_MAX_LENGTH,
        label="竞赛规则",
        required=False,
        allow_blank=True,
        style={"base_template": "textarea.html"},
    )

    def validate(self, attrs):
        # 留空的选填项保存为 NULL
        for name in ("format", "rule"):
            attrs[name] = attrs.get(name) or None
        return attrs
