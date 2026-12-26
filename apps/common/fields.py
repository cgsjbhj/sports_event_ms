"""公共字段类型。"""

from django.db import models


class TinyIntegerField(models.SmallIntegerField):
    """TINYINT 字段：在 MySQL 上只占 1 字节，用于状态位与开关（产品方案第 4 章）。

    Django 没有内置的 TINYINT，SmallIntegerField 会建成 smallint（2 字节），
    所以这里按数据源改写列类型。
    """

    def db_type(self, connection):
        if connection.vendor == "mysql":
            return "tinyint"
        return super().db_type(connection)
