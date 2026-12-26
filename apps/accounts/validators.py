"""输入格式与密码策略。

用户名、学号、联系电话的格式规则取自注册页原型（产品方案 7.3 节）的提示文字。
"""

import re

from django.core.exceptions import ValidationError

USERNAME_PATTERN = r"^[A-Za-z0-9_]{4,20}\Z"
USERNAME_MESSAGE = "用户名须为 4–20 位字母、数字或下划线"

STUDENT_NO_PATTERN = r"^[A-Za-z0-9]{4,20}\Z"
STUDENT_NO_MESSAGE = "学号须为 4–20 位字母或数字"

# 手机号，或带区号的固定电话
PHONE_PATTERN = r"^(?:1[3-9]\d{9}|0\d{2,3}-?\d{7,8})\Z"
PHONE_MESSAGE = "请输入正确的手机号或固定电话"


class MinimumLengthValidator:
    """密码最短长度。登记在 AUTH_PASSWORD_VALIDATORS 中。

    不用 Django 自带的同名校验器：它的提示文案与自己的翻译目录对不上，
    中文环境下仍输出英文，所以在这里给出同样规则的中文提示。
    """

    def __init__(self, min_length=8):
        self.min_length = min_length

    def validate(self, password, user=None):
        if len(password) < self.min_length:
            raise ValidationError(f"密码至少 {self.min_length} 位", code="password_too_short")

    def get_help_text(self):
        return f"密码至少 {self.min_length} 位"


class LetterAndDigitValidator:
    """密码必须同时包含字母和数字。登记在 AUTH_PASSWORD_VALIDATORS 中。"""

    def validate(self, password, user=None):
        has_letter = re.search(r"[A-Za-z]", password) is not None
        has_digit = re.search(r"\d", password) is not None
        if not (has_letter and has_digit):
            raise ValidationError("密码必须同时包含字母和数字", code="password_letters_and_digits")

    def get_help_text(self):
        return "密码必须同时包含字母和数字"
