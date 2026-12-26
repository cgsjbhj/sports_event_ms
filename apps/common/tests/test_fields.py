"""TinyIntegerField（apps.common.fields）：MySQL 上建成 tinyint。不访问数据库。"""

from types import SimpleNamespace

from django.db.backends.sqlite3.base import DatabaseWrapper
from django.test import SimpleTestCase

from apps.common.fields import TinyIntegerField


class TinyIntegerFieldTest(SimpleTestCase):
    def test_MySQL上的列类型为tinyint(self):
        field = TinyIntegerField()
        self.assertEqual(
            field.db_type(SimpleNamespace(vendor="mysql")), "tinyint", "MySQL 上状态位应只占 1 字节"
        )

    def test_其他数据库沿用SmallIntegerField的列类型(self):
        # 只借用 sqlite 后端的类型映射（data_types），不建立连接
        connection = DatabaseWrapper({"NAME": ":memory:"}, alias="sqlite")
        self.assertEqual(
            TinyIntegerField().db_type(connection),
            "smallint",
            "非 MySQL 应退回 SmallIntegerField 的类型",
        )
