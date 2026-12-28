"""序列化器：只做参数校验与数据序列化，业务规则在 NoticeService。"""

from rest_framework import serializers

from apps.common.serializers import NotBlankField
from apps.events.models import Event
from apps.notices.models import Notice

# 公告内容的最多字数
CONTENT_MAX_LENGTH = 5000


class NoticeListSerializer(serializers.ModelSerializer):
    """公告列表项（F-21）：不带正文"""

    event_id = serializers.IntegerField(read_only=True)
    event_name = serializers.CharField(source="event.name", read_only=True, allow_null=True)

    class Meta:
        model = Notice
        fields = [
            "id",
            "title",
            "event_id",
            "event_name",
            "is_top",
            "status",
            "published_at",
            "created_at",
        ]


class NoticeDetailSerializer(NoticeListSerializer):
    """公告详情（F-21）：另带正文、最后修改时间与发布人"""

    publisher_name = serializers.CharField(source="created_by.real_name", read_only=True)

    class Meta(NoticeListSerializer.Meta):
        fields = NoticeListSerializer.Meta.fields + ["content", "updated_at", "publisher_name"]


class NoticeFilterSerializer(serializers.Serializer):
    """公告列表的筛选条件。scope=all 表示连同草稿一起取，只有公告管理权限可用（公告管理页用）"""

    scope = serializers.ChoiceField(choices=["all"], label="范围", required=False)

    def to_internal_value(self, data):
        # 筛选框清空时前端会传空串，按「不筛选」处理
        return super().to_internal_value({key: value for key, value in data.items() if value != ""})


class NoticeWriteSerializer(serializers.Serializer):
    """新增 / 修改公告的入参（F-20）。字段与必填项按方案 4.2.8；status 不传时为草稿。

    status 为已发布表示发布。已发布的公告保存后仍是已发布，由业务逻辑层判断。
    """

    title = NotBlankField(max_length=100, label="公告标题")
    event_id = serializers.PrimaryKeyRelatedField(
        queryset=Event.objects.all(),
        source="event",
        allow_null=True,
        required=False,
        label="关联赛事",
    )
    content = NotBlankField(
        max_length=CONTENT_MAX_LENGTH,
        label="公告内容",
        style={"base_template": "textarea.html"},
    )
    is_top = serializers.BooleanField(default=False, label="置顶显示")
    status = serializers.ChoiceField(
        choices=Notice.Status.choices, default=Notice.Status.DRAFT, label="状态"
    )
