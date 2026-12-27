"""序列化器：只做参数校验与数据序列化，业务规则在 RegistrationService。"""

from rest_framework import serializers

from apps.accounts.models import User
from apps.registrations.models import Registration

# 一次提交的项目数上限，只用来拦住异常的请求；实际能报几个由规则 R-03 决定
MAX_ITEMS_PER_SUBMISSION = 50


class RegistrationSerializer(serializers.ModelSerializer):
    """一条报名：带所属赛事与项目的名称"""

    event_id = serializers.IntegerField(source="item.event_id", read_only=True)
    event_name = serializers.CharField(source="item.event.name", read_only=True)
    item_name = serializers.CharField(source="item.name", read_only=True)
    group_name = serializers.CharField(source="item.group_name", read_only=True)

    class Meta:
        model = Registration
        fields = [
            "id",
            "reg_no",
            "status",
            "unit",
            "review_remark",
            "submitted_at",
            "reviewed_at",
            "event_id",
            "event_name",
            "item_id",
            "item_name",
            "group_name",
        ]


class RegistrationUserSerializer(serializers.ModelSerializer):
    """报名人的账号信息，供管理员审核时查看"""

    class Meta:
        model = User
        fields = ["id", "username", "real_name", "student_no", "phone", "unit"]


class AdminRegistrationSerializer(RegistrationSerializer):
    """管理员看到的报名：另带报名人的账号信息与审核人"""

    user = RegistrationUserSerializer(read_only=True)
    reviewer_id = serializers.IntegerField(read_only=True)
    # 待审核的报名还没有审核人：声明 allow_null，输出 None，而不是把这个键省掉
    reviewer_name = serializers.CharField(
        source="reviewer.real_name", read_only=True, allow_null=True
    )

    class Meta(RegistrationSerializer.Meta):
        fields = RegistrationSerializer.Meta.fields + ["user", "reviewer_id", "reviewer_name"]


class RegistrationSubmitSerializer(serializers.Serializer):
    """提交报名的入参（方案 6.3 节）：一次可提交一个或多个项目；unit 是报名时填写的单位"""

    item_ids = serializers.ListField(
        child=serializers.IntegerField(
            min_value=1,
            error_messages={
                "invalid": "比赛项目的编号须是整数",
                "min_value": "比赛项目的编号须大于 0",
            },
        ),
        min_length=1,
        max_length=MAX_ITEMS_PER_SUBMISSION,
        label="比赛项目",
        error_messages={
            "not_a_list": "请选择要报名的比赛项目",
            "min_length": "请至少选择一个比赛项目",
            "max_length": f"一次最多提交 {MAX_ITEMS_PER_SUBMISSION} 个项目",
        },
    )
    unit = serializers.CharField(
        max_length=100, label="学院 / 单位", required=False, allow_blank=True
    )

    def validate_item_ids(self, value):
        if len(set(value)) != len(value):
            raise serializers.ValidationError("不能重复选择同一个比赛项目")
        return value

    def validate(self, attrs):
        # 留空时保存为 NULL
        attrs["unit"] = (attrs.get("unit") or "").strip() or None
        return attrs


class RegistrationReviewSerializer(serializers.Serializer):
    """审核报名的入参：approved 为真是通过、为假是驳回；驳回时 remark 必填（由业务规则校验）"""

    approved = serializers.BooleanField(label="审核结果")
    remark = serializers.CharField(
        max_length=200, label="审核意见", required=False, allow_blank=True
    )


class RegistrationFilterSerializer(serializers.Serializer):
    """报名列表的筛选条件"""

    event_id = serializers.IntegerField(min_value=1, label="赛事", required=False, allow_null=True)
    item_id = serializers.IntegerField(min_value=1, label="项目", required=False, allow_null=True)
    status = serializers.ChoiceField(
        choices=Registration.Status.choices, label="状态", required=False, allow_blank=True
    )
    keyword = serializers.CharField(max_length=50, label="关键词", required=False, allow_blank=True)

    def validate(self, attrs):
        # 筛选框清空时前端会传空串，按「不筛选」处理
        return {key: (None if value == "" else value) for key, value in attrs.items()}
