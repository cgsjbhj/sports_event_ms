"""序列化器的公共字段类型。"""

from rest_framework import fields, serializers


class NotBlankField(serializers.CharField):
    """去掉首尾空白后不能为空的文本字段"""

    def run_validation(self, data=fields.empty):
        value = super().run_validation(data)
        if not value:
            self.fail("blank")
        return value
