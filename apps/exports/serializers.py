"""序列化器：导出接口的筛选条件。"""

from rest_framework import serializers

from apps.registrations.models import Registration
from apps.schedules.models import Schedule


class _ExportFilterMixin(serializers.Serializer):
    """导出接口共有的筛选条件：按赛事导出，可再按项目缩小范围"""

    event_id = serializers.IntegerField(min_value=1, label="赛事")
    item_id = serializers.IntegerField(min_value=1, label="项目", required=False, allow_null=True)

    def to_internal_value(self, data):
        # 筛选框清空时前端会传空串，按「不筛选」处理
        return super().to_internal_value({key: value for key, value in data.items() if value != ""})


class RegistrationExportFilterSerializer(_ExportFilterMixin):
    """导出报名表的筛选条件（F-22）：按赛事导出，可再按项目、审核状态缩小范围"""

    status = serializers.ChoiceField(
        choices=Registration.Status.choices, label="状态", required=False
    )


class ScheduleExportFilterSerializer(_ExportFilterMixin):
    """导出赛程表的筛选条件（F-23）：按赛事导出，可再按项目、比赛日缩小范围"""

    date = serializers.DateField(label="比赛日", required=False)


class ResultExportFilterSerializer(_ExportFilterMixin):
    """导出成绩表的筛选条件（F-19）：按赛事导出，可再按项目、成绩状态缩小范围"""

    status = serializers.ChoiceField(
        choices=[choice for choice in Schedule.ResultStatus.choices if choice[0] != "未录入"],
        label="成绩状态",
        required=False,
    )
