"""输入格式与密码策略（apps.accounts.validators），不访问数据库。

格式规则取自注册页原型的提示文字：用户名 4–20 位字母数字下划线，学号 4–20 位字母或数字，
手机号或带区号的固定电话，密码至少 8 位且同时含字母和数字。
"""

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from apps.accounts import validators
from apps.accounts.tests.helpers import DEFAULT_PASSWORD


def _error_codes(password):
    """执行密码策略，返回全部错误的 code"""
    try:
        validate_password(password)
    except ValidationError as error:
        return [item.code for item in error.error_list]
    return []


class UsernamePatternTest(SimpleTestCase):
    def test_4到20位字母数字下划线合法(self):
        for value in ("abcd", "user_01", "A1_b2", "a" * 20):
            with self.subTest(value=value):
                self.assertRegex(value, validators.USERNAME_PATTERN, f"{value!r} 应是合法用户名")

    def test_过短过长或含其他字符不合法(self):
        for value in ("abc", "a" * 21, "ab-cd", "ab.cd", "ab cd", "用户名", "ab@cd", ""):
            with self.subTest(value=value):
                self.assertNotRegex(
                    value, validators.USERNAME_PATTERN, f"{value!r} 不应是合法用户名"
                )


class StudentNoPatternTest(SimpleTestCase):
    def test_4到20位字母或数字合法(self):
        for value in ("2023", "20230001", "A2023001", "a" * 20):
            with self.subTest(value=value):
                self.assertRegex(value, validators.STUDENT_NO_PATTERN, f"{value!r} 应是合法学号")

    def test_过短过长或含其他字符不合法(self):
        for value in ("123", "a" * 21, "2023/001", "2023 0001", "2023-0001", "学号2023"):
            with self.subTest(value=value):
                self.assertNotRegex(
                    value, validators.STUDENT_NO_PATTERN, f"{value!r} 不应是合法学号"
                )


class PhonePatternTest(SimpleTestCase):
    def test_手机号合法(self):
        for value in ("13812345678", "15012345678", "19912345678"):
            with self.subTest(value=value):
                self.assertRegex(value, validators.PHONE_PATTERN, f"{value!r} 应是合法手机号")

    def test_带区号的固话合法_连字符可有可无(self):
        for value in (
            "010-12345678",
            "010-1234567",
            "0371-1234567",
            "0571-12345678",
            "01012345678",
        ):
            with self.subTest(value=value):
                self.assertRegex(value, validators.PHONE_PATTERN, f"{value!r} 应是合法固话")

    def test_不合法的电话(self):
        for value in (
            "12345678901",  # 以 1 开头但第二位不在 3–9
            "1381234567",  # 手机号少一位
            "138123456789",  # 手机号多一位
            "12345678",  # 没有区号
            "010-123456",  # 固话号码少一位
            "010-123456789",  # 固话号码多一位
            "+8613812345678",
            "138 1234 5678",
        ):
            with self.subTest(value=value):
                self.assertNotRegex(value, validators.PHONE_PATTERN, f"{value!r} 不应是合法电话")


class LetterAndDigitValidatorTest(SimpleTestCase):
    def test_同时含字母和数字通过(self):
        validators.LetterAndDigitValidator().validate("Passw0rd!", None)  # 不抛异常即通过

    def test_只有字母时报错(self):
        with self.assertRaises(ValidationError) as caught:
            validators.LetterAndDigitValidator().validate("abcdefgh", None)
        self.assertEqual(
            caught.exception.code, "password_letters_and_digits", "错误码应可被前端识别"
        )

    def test_只有数字时报错(self):
        with self.assertRaises(ValidationError) as caught:
            validators.LetterAndDigitValidator().validate("12345678", None)
        self.assertEqual(caught.exception.code, "password_letters_and_digits")


class PasswordPolicyTest(SimpleTestCase):
    """settings.AUTH_PASSWORD_VALIDATORS 把 Django 的最短长度与字母数字规则串在一起"""

    def test_符合策略的密码通过(self):
        self.assertEqual(_error_codes(DEFAULT_PASSWORD), [], "至少 8 位且含字母和数字的密码应通过")

    def test_少于8位被拒(self):
        self.assertIn(
            "password_too_short", _error_codes("a1b2c3d"), "不足 8 位应被 Django 内置校验拒绝"
        )

    def test_缺字母或缺数字被拒(self):
        for password in ("abcdefgh", "12345678"):
            with self.subTest(password=password):
                self.assertIn(
                    "password_letters_and_digits",
                    _error_codes(password),
                    "只含字母或只含数字应被拒绝",
                )
