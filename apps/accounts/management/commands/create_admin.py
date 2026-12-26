"""管理命令：创建管理员账号。

系统首次部署时用它建立第一个管理员；之后的管理员与裁判账号在控制台的「用户管理」里新增。
密码只接受交互输入、命令行参数或环境变量，不在代码或脚本里写默认密码。

    python manage.py create_admin                      # 交互输入用户名与密码
    python manage.py create_admin --username admin     # 只交互输入密码
"""

import getpass
import os

from django.core.management.base import BaseCommand, CommandError
from rest_framework.exceptions import ValidationError

from apps.accounts.models import Role
from apps.accounts.serializers import AdminInitSerializer
from apps.accounts.services import AccountService


class Command(BaseCommand):
    help = "创建管理员账号"

    def add_arguments(self, parser):
        parser.add_argument(
            "--username",
            default=os.environ.get("ADMIN_USERNAME") or None,
            help="登录名；缺省时读取环境变量 ADMIN_USERNAME，仍没有则交互输入",
        )
        parser.add_argument(
            "--password",
            default=os.environ.get("ADMIN_PASSWORD") or None,
            help="密码；缺省时读取环境变量 ADMIN_PASSWORD，仍没有则交互输入",
        )
        parser.add_argument(
            "--real-name",
            default=os.environ.get("ADMIN_REAL_NAME") or "系统管理员",
            help="姓名，缺省为「系统管理员」",
        )

    def handle(self, *args, **options):
        username, password = options["username"], options["password"]
        if not username:
            username = input("管理员用户名：")
        if not password:
            password = getpass.getpass("管理员密码：")

        serializer = AdminInitSerializer(
            data={"username": username, "password": password, "real_name": options["real_name"]}
        )
        if not serializer.is_valid():
            raise CommandError(_join(serializer.errors))
        try:
            user = AccountService.create(
                role=Role.objects.get(code=Role.Codes.ADMIN), **serializer.validated_data
            )
        except ValidationError as errors:
            raise CommandError(_join(errors.detail)) from errors
        self.stdout.write(self.style.SUCCESS(f"已创建管理员账号 {user.username}"))


def _join(detail):
    """把校验错误摊平成一句话"""
    if isinstance(detail, dict):
        return "；".join(
            f"{field}：{message}" for field, messages in detail.items() for message in messages
        )
    return "；".join(str(message) for message in detail)
