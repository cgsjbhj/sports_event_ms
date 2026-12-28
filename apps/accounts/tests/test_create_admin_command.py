"""部署命令 create_admin：建初始管理员。命令行里没有「发起人」。"""

import os
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from apps.accounts.models import Role, User
from apps.accounts.tests.helpers import DEFAULT_PASSWORD, make_admin


def run_command(*args, **options):
    output = StringIO()
    call_command("create_admin", *args, stdout=output, **options)
    return output.getvalue()


class CreateAdminCommandTest(TestCase):
    def test_建出管理员账号(self):
        output = run_command(username="admin", password=DEFAULT_PASSWORD)
        user = User.objects.get(username="admin")
        self.assertEqual(user.role.code, Role.Codes.ADMIN)
        self.assertEqual(user.real_name, "系统管理员")
        self.assertTrue(user.check_password(DEFAULT_PASSWORD))
        self.assertIn("已创建管理员账号 admin", output)

    def test_用户名与密码可以从环境变量读取(self):
        with patch.dict(os.environ, {"ADMIN_USERNAME": "root", "ADMIN_PASSWORD": DEFAULT_PASSWORD}):
            run_command()
        self.assertTrue(User.objects.get(username="root").check_password(DEFAULT_PASSWORD))

    def test_用户名已存在时报错且不新建(self):
        make_admin("admin")
        with self.assertRaises(CommandError):
            run_command(username="admin", password=DEFAULT_PASSWORD)
        self.assertEqual(User.objects.filter(username="admin").count(), 1)

    def test_密码不符合策略时报错(self):
        for password in ("12345678", "abcdefgh"):
            with self.subTest(password=password):
                with self.assertRaises(CommandError) as caught:
                    run_command(username="admin", password=password)
                self.assertIn("密码", str(caught.exception))
        self.assertFalse(User.objects.filter(username="admin").exists())

    def test_用户名不合法时报错(self):
        with self.assertRaises(CommandError) as caught:
            run_command(username="a", password=DEFAULT_PASSWORD)
        self.assertIn("用户名", str(caught.exception))
