"""序列化器：只做参数校验与数据序列化，业务规则在 AccountService。"""

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework.fields import empty

from apps.accounts.models import Permission, Role, User
from apps.accounts.validators import (
    PHONE_MESSAGE,
    PHONE_PATTERN,
    STUDENT_NO_MESSAGE,
    STUDENT_NO_PATTERN,
    USERNAME_MESSAGE,
    USERNAME_PATTERN,
)


class UsernameField(serializers.RegexField):
    def __init__(self, **kwargs):
        kwargs.setdefault("error_messages", {"invalid": USERNAME_MESSAGE})
        super().__init__(regex=USERNAME_PATTERN, label="用户名", **kwargs)


class StudentNoField(serializers.RegexField):
    def __init__(self, **kwargs):
        kwargs.setdefault("error_messages", {"invalid": STUDENT_NO_MESSAGE})
        kwargs.setdefault("required", False)
        kwargs.setdefault("allow_blank", True)
        super().__init__(regex=STUDENT_NO_PATTERN, label="学号", **kwargs)


class PhoneField(serializers.RegexField):
    def __init__(self, **kwargs):
        kwargs.setdefault("error_messages", {"invalid": PHONE_MESSAGE})
        kwargs.setdefault("required", False)
        kwargs.setdefault("allow_blank", True)
        super().__init__(regex=PHONE_PATTERN, label="联系电话", **kwargs)


class NotBlankField(serializers.CharField):
    """去掉首尾空白后不能为空的文本字段"""

    def run_validation(self, data=empty):
        value = super().run_validation(data)
        if not value:
            self.fail("blank")
        return value


class PasswordField(serializers.CharField):
    """密码：长度不超过 64 位，不含空白字符；密码策略由 AUTH_PASSWORD_VALIDATORS 统一执行"""

    default_error_messages = {"whitespace": "密码不能包含空白字符"}

    def __init__(self, **kwargs):
        kwargs.setdefault("max_length", 64)
        kwargs.setdefault("write_only", True)
        kwargs.setdefault("trim_whitespace", False)
        kwargs.setdefault("label", "密码")
        super().__init__(**kwargs)

    def run_validation(self, data=empty):
        value = super().run_validation(data)
        # 选填场景下留空表示「不修改密码」，不再执行密码策略
        if value == "":
            return value
        if any(char.isspace() for char in value):
            self.fail("whitespace")
        try:
            validate_password(value)
        except DjangoValidationError as errors:
            raise serializers.ValidationError(errors.messages) from errors
        return value


class RegisterSerializer(serializers.Serializer):
    """运动员注册（F-01）。字段与必填项按注册页原型"""

    username = UsernameField()
    password = PasswordField()
    confirm_password = PasswordField(label="确认密码")
    real_name = NotBlankField(max_length=50, min_length=2, label="姓名")
    student_no = StudentNoField(required=True, allow_blank=False)
    unit = NotBlankField(max_length=100, label="学院 / 单位")
    phone = PhoneField(required=True, allow_blank=False)

    def validate(self, attrs):
        if attrs["password"] != attrs["confirm_password"]:
            raise serializers.ValidationError({"confirm_password": "两次输入的密码不一致"})
        return attrs


class LoginSerializer(serializers.Serializer):
    """登录（F-02）：用用户名或学号登录"""

    username = serializers.CharField(max_length=50, label="用户名 / 学号")
    # 登录只核对密码，不再执行密码策略
    password = serializers.CharField(
        max_length=64, write_only=True, label="密码", trim_whitespace=False
    )


class UserSerializer(serializers.ModelSerializer):
    """用户信息"""

    role = serializers.SlugRelatedField(slug_field="code", read_only=True)
    role_name = serializers.CharField(source="role.name", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "real_name",
            "role",
            "role_name",
            "student_no",
            "unit",
            "phone",
            "status",
            "status_label",
            "created_at",
        ]


class CurrentUserSerializer(UserSerializer):
    """当前登录的用户：带上有权限码，前端据此决定菜单与页面是否可见"""

    permissions = serializers.SerializerMethodField()

    class Meta(UserSerializer.Meta):
        fields = UserSerializer.Meta.fields + ["permissions"]

    def get_permissions(self, obj):
        return ordered_codes(obj.permission_codes())


class PermissionSerializer(serializers.ModelSerializer):
    """权限清单"""

    class Meta:
        model = Permission
        fields = ["id", "code", "name", "module", "sort_order"]


class RoleSerializer(serializers.ModelSerializer):
    """角色及其权限"""

    permissions = serializers.SerializerMethodField()
    fixed = serializers.SerializerMethodField()

    class Meta:
        model = Role
        fields = ["id", "code", "name", "permissions", "fixed"]

    def get_fixed(self, obj):
        """是否为固定拥有全部权限、不可修改的角色"""
        return obj.code == Role.FIXED_CODE

    def get_permissions(self, obj):
        if obj.code == Role.FIXED_CODE:
            return list(Permission.Codes.values)
        return ordered_codes(obj.permissions.values_list("code", flat=True))


class RolePermissionUpdateSerializer(serializers.Serializer):
    """设置角色的权限：传全量权限码，没有列出的权限即收回"""

    permissions = serializers.ListField(child=serializers.CharField(max_length=50), label="权限")

    def validate_permissions(self, codes):
        unique = list(dict.fromkeys(codes))
        unknown = [code for code in unique if code not in Permission.Codes.values]
        if unknown:
            raise serializers.ValidationError(
                {"permissions": [f"未知的权限：{'、'.join(unknown)}"]}
            )
        return unique


def ordered_codes(codes):
    """按权限清单的排序输出权限码"""
    order = list(Permission.Codes.values)
    return sorted(codes, key=order.index)


class UserAccountSerializer(serializers.Serializer):
    """管理员维护账号时填写的各项"""

    real_name = NotBlankField(max_length=50, min_length=2, label="姓名")
    role = serializers.SlugRelatedField(
        slug_field="code",
        queryset=Role.objects.all(),
        label="角色",
        error_messages={"does_not_exist": "角色不存在"},
    )
    student_no = StudentNoField()
    unit = serializers.CharField(
        max_length=100, label="学院 / 单位", required=False, allow_blank=True
    )
    phone = PhoneField()

    def validate(self, attrs):
        if attrs["role"].code == Role.Codes.ATHLETE and not attrs.get("student_no"):
            raise serializers.ValidationError({"student_no": "运动员必须填写学号"})
        # 留空的选填项保存为 NULL
        for name in ("student_no", "unit", "phone"):
            attrs[name] = attrs.get(name) or None
        return attrs


class UserCreateSerializer(UserAccountSerializer):
    """新增用户"""

    username = UsernameField()
    password = PasswordField()


class UserUpdateSerializer(UserAccountSerializer):
    """修改用户。password 留空表示不修改密码"""

    password = PasswordField(required=False, allow_blank=True)

    def validate(self, attrs):
        attrs["password"] = attrs.get("password") or None
        return super().validate(attrs)


class UserStatusSerializer(serializers.Serializer):
    """启用或禁用用户"""

    status = serializers.ChoiceField(choices=User.Status.choices, label="状态")


class UserFilterSerializer(serializers.Serializer):
    """用户列表的筛选条件"""

    role = serializers.ChoiceField(
        choices=Role.Codes.choices, label="角色", required=False, allow_blank=True
    )
    status = serializers.ChoiceField(
        choices=User.Status.choices, label="状态", required=False, allow_blank=True
    )
    keyword = serializers.CharField(max_length=50, label="关键词", required=False, allow_blank=True)

    def validate(self, attrs):
        # 筛选框清空时前端会传空串，按「不筛选」处理；status 的 0（禁用）是有效取值，不能动
        return {key: (None if value == "" else value) for key, value in attrs.items()}


class AdminInitSerializer(serializers.Serializer):
    """初始管理员命令的入参，规则与控制台新增用户一致"""

    username = UsernameField()
    password = PasswordField()
    real_name = NotBlankField(max_length=50, min_length=2, label="姓名")
