"""用户权限模块的业务规则（产品方案 3.2 节：业务规则集中在业务逻辑类中）。

注册、登录校验、账号维护、角色权限配置的规则都在这里；接口层只做参数校验，然后调用本类。
"""

from django.db import IntegrityError, transaction
from rest_framework.exceptions import AuthenticationFailed, ValidationError

from apps.accounts.models import Permission, Role, RolePermission, User
from apps.common.exceptions import BusinessError


class AccountService:
    @staticmethod
    def register(*, username, password, real_name, student_no, unit, phone):
        """运动员注册（F-01）：注册后角色固定为运动员"""
        return AccountService.create(
            username=username,
            password=password,
            role=AccountService._role(Role.Codes.ATHLETE),
            real_name=real_name,
            student_no=student_no,
            unit=unit,
            phone=phone,
        )

    @staticmethod
    def create(
        *, username, password, role, real_name, student_no=None, unit=None, phone=None, actor=None
    ):
        """新增账号（F-04）。运动员注册、管理员新增账号、部署命令建初始管理员都经由这里。

        actor 是发起人；None 表示不是由登录用户发起（运动员注册、部署命令）。
        """
        # 只有管理员能建管理员账号。没有发起人的（部署命令建初始管理员）不受这条限制：
        # 接口层总会带上发起人，放行的只有部署命令这一条路
        if (
            role.code == Role.FIXED_CODE
            and actor is not None
            and not AccountService._is_admin(actor)
        ):
            raise AccountService._admin_only("管理员账号只能由管理员创建", username=username)
        AccountService._ensure_unused(username, student_no)
        user = User(
            username=username,
            role=role,
            real_name=real_name,
            student_no=student_no or None,
            unit=unit or None,
            phone=phone or None,
        )
        user.set_password(password)
        try:
            user.save()
        except IntegrityError as error:
            # 并发提交时由数据库的唯一约束兜底，转成与上面相同的提示
            AccountService._ensure_unused(username, student_no)
            raise error
        return user

    @staticmethod
    def update(
        actor, target, *, role, real_name, student_no=None, unit=None, phone=None, password=None
    ):
        """修改账号并分配角色（F-04）。管理员不能修改自己的角色，以免把自己降成其他角色"""
        if not AccountService._is_admin(actor) and (
            target.role.code == Role.FIXED_CODE or role.code == Role.FIXED_CODE
        ):
            raise AccountService._admin_only(
                "管理员账号只能由管理员修改，也只有管理员能把账号设为管理员",
                user_id=target.pk,
            )
        if target.pk == actor.pk and role != actor.role:
            raise BusinessError(
                "不能修改自己的角色", {"user_id": target.pk, "reason": "不能修改自己的角色"}
            )

        AccountService._ensure_unused(target.username, student_no, exclude=target.pk)
        target.role = role
        target.real_name = real_name
        target.student_no = student_no or None
        target.unit = unit or None
        target.phone = phone or None
        if password:
            target.set_password(password)
        try:
            target.save()
        except IntegrityError as error:
            AccountService._ensure_unused(target.username, student_no, exclude=target.pk)
            raise error
        return target

    @staticmethod
    def set_status(actor, target, status):
        """启用或禁用账号（F-04）。管理员不能禁用自己，保证系统始终有可用的管理员"""
        if target.role.code == Role.FIXED_CODE and not AccountService._is_admin(actor):
            raise AccountService._admin_only("管理员账号只能由管理员启用或禁用", user_id=target.pk)
        if target.pk == actor.pk and status == User.Status.DISABLED:
            raise BusinessError(
                "不能禁用自己的账号", {"user_id": target.pk, "reason": "不能禁用自己的账号"}
            )
        target.status = status
        target.save(update_fields=["status"])
        return target

    @staticmethod
    def delete(actor, target):
        """删除账号（F-04）。管理员不能删除自己；名下已有业务数据（报名、创建的赛事等）的账号不能删除，
        以免连带删掉业务记录，这时应改为禁用"""
        if target.role.code == Role.FIXED_CODE and not AccountService._is_admin(actor):
            raise AccountService._admin_only("管理员账号只能由管理员删除", user_id=target.pk)
        if target.pk == actor.pk:
            raise BusinessError(
                "不能删除自己的账号", {"user_id": target.pk, "reason": "不能删除自己的账号"}
            )
        linked = AccountService._linked_data(target)
        if linked:
            raise BusinessError(linked, {"user_id": target.pk, "reason": linked})
        target.delete()

    @staticmethod
    def set_role_permissions(actor, role, codes):
        """设置角色拥有的权限（RBAC）：以 codes 为该角色的全量权限，没有列出的权限收回。

        管理员角色固定拥有全部权限，不能修改；否则可能把管理后台的权限一起收走，无法再恢复。
        """
        if role.code == Role.FIXED_CODE:
            raise BusinessError(
                "管理员角色固定拥有全部权限，不能修改",
                {"role": role.code, "reason": "管理员角色固定拥有全部权限，不能修改"},
            )

        wanted = list(Permission.objects.filter(code__in=codes))
        with transaction.atomic():
            RolePermission.objects.filter(role=role).exclude(permission__in=wanted).delete()
            held = set(
                RolePermission.objects.filter(role=role).values_list("permission_id", flat=True)
            )
            RolePermission.objects.bulk_create(
                RolePermission(role=role, permission=permission)
                for permission in wanted
                if permission.pk not in held
            )
        return role

    @staticmethod
    def authenticate(identifier, password):
        """登录校验（F-02）：identifier 可以是用户名，也可以是学号。

        用户名是唯一的登录名，优先按它匹配；账号不存在、密码错误、账号被禁用都不予登录。
        """
        user = User.objects.select_related("role").filter(username=identifier).first()
        if user is None:
            user = (
                User.objects.select_related("role")
                .filter(student_no=identifier)
                .order_by("pk")
                .first()
            )
        if user is None:
            # 账号不存在时也算一次密码哈希，避免从响应时间判断账号是否存在
            User().set_password(password)
            raise AuthenticationFailed("用户名或密码错误", code="invalid_credentials")
        if not user.check_password(password):
            raise AuthenticationFailed("用户名或密码错误", code="invalid_credentials")
        if not user.is_active:
            raise AuthenticationFailed("账号已被禁用，请联系管理员", code="user_disabled")
        return user

    @staticmethod
    def _is_admin(user):
        """是否管理员角色。权限可以配置，所以「能不能管管理员账号」只看角色，不看权限"""
        return user is not None and user.role.code == Role.FIXED_CODE

    @staticmethod
    def _admin_only(message, **data):
        """别的角色即使被授予「用户账号管理」，也不能借此染指管理员账号，否则等于把自己升成管理员"""
        return BusinessError(message, {**data, "reason": message})

    @staticmethod
    def _linked_data(target):
        """该账号名下的业务数据；没有时返回空串。

        遍历本项目各业务模块（apps/ 下 accounts 以外的应用）里所有指向用户表的外键与多对多关系，
        所以后续模块新增的关联（如赛程的裁判、公告的发布人）不必再改这里。
        第三方应用的关联不算业务数据：例如登录令牌记录，每个登录过的账号都有，删除账号时会随之清理，
        不应因此拦住删除。
        """
        counts = {}
        for relation in User._meta.related_objects:
            model = relation.related_model
            if model.__module__.partition(".")[0] != "apps" or model._meta.app_label == "accounts":
                continue
            count = model.objects.filter(**{relation.field.name: target}).count()
            if count:
                name = model._meta.verbose_name
                counts[name] = counts.get(name, 0) + count
        if not counts:
            return ""
        # 按名称排序，提示的先后不随模型加载顺序变化
        detail = "、".join(f"{count} 条{name}" for name, count in sorted(counts.items()))
        return f"该账号名下有 {detail}，不能删除；如需限制其使用，请改为禁用"

    @staticmethod
    def _role(code):
        return Role.objects.get(code=code)

    @staticmethod
    def _ensure_unused(username, student_no, exclude=None):
        """用户名与学号都不能与已有账号重复。学号可用于登录，所以同样必须唯一"""
        errors = {}
        usernames = User.objects.filter(username=username)
        student_nos = (
            User.objects.filter(student_no=student_no) if student_no else User.objects.none()
        )
        if exclude is not None:
            usernames = usernames.exclude(pk=exclude)
            student_nos = student_nos.exclude(pk=exclude)
        if usernames.exists():
            errors["username"] = ["该用户名已被使用"]
        if student_nos.exists():
            errors["student_no"] = ["该学号已被使用"]
        if errors:
            raise ValidationError(errors)
