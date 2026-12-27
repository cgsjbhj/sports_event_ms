"""序列化器：导出接口的筛选条件。"""

from rest_framework import serializers

from apps.registrations.models import Registration


class RegistrationExportFilterSerializer(serializers.Serializer):
    """导出报名表的筛选条件（F-22）：按赛事导出，可再按项目、审核状态缩小范围"""

    event_id = serializers.IntegerField(min_value=1, label="赛事")
    item_id = serializers.IntegerField(min_value=1, label="项目", required=False, allow_null=True)
    status = serializers.ChoiceField(
        choices=Registration.Status.choices, label="状态", required=False, allow_blank=True
    )

    def validate(self, attrs):
        # 筛选框清空时前端会传空串，按「不筛选」处理
        return {key: (None if value == "" else value) for key, value in attrs.items()}
