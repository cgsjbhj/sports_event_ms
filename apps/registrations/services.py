"""运动员报名与审核的业务规则（F-08 至 F-11，规则 R-01 至 R-05）。

一次提交可以报同一赛事的一个或多个项目：任何一项校验不通过，整次都不保存（方案 6.3 节）。
提交全程在事务里进行，先锁项目行、再锁所属赛事行，满员、限报、重复三项校验都基于加锁之后
读到的数据，所以同一赛事的提交是串行执行的，并发下不会超员，也不会重复报名。

报名编号是「当日流水」，同一天所有赛事共用。不同赛事的提交不共用行锁，取号会撞车（实测：
并发到达的请求会一起取到同一个号，靠重试救不回来），所以提交前先拿一把当天的命名锁，
持有到事务结束。加锁顺序统一为「命名锁 → 项目行 → 赛事行」；维护赛事与项目的操作只锁行、
不取命名锁，彼此之间不会互相等待。
"""

from django.db import connection, transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.common.exceptions import BusinessError
from apps.events.models import Event, EventItem
from apps.registrations.models import Registration


class RegistrationService:
    # 报名编号 = 前缀 + 提交日期（8 位）+ 当日流水号（不足补零），如 BM20261103021
    REG_NO_PREFIX = "BM"
    REG_NO_SEQUENCE_DIGITS = 3
    # 等待取号锁的最长秒数；超时说明前面的提交卡住了，不是正常的排队
    REG_NO_LOCK_TIMEOUT = 10

    @classmethod
    def submit(cls, user, item_ids, unit=None, now=None):
        """提交报名（F-09）。返回这次提交生成的报名记录，顺序与 item_ids 一致。

        先取当天的取号锁，再进事务做校验与保存；锁在事务结束（提交或回滚）之后才释放，
        所以下一个取号的请求一定能看到这次写入的报名编号。
        """
        now = now or timezone.now()
        lock = f"{cls.REG_NO_PREFIX}:reg_no:{timezone.localdate(now):%Y%m%d}"
        cls._acquire_lock(lock)
        try:
            with transaction.atomic():
                return cls._submit_locked(user, item_ids, unit, now)
        finally:
            cls._release_lock(lock)

    @staticmethod
    def _acquire_lock(name):
        """取一把 MySQL 的命名锁。它不属于事务，须在同一个连接上用 RELEASE_LOCK 释放"""
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT GET_LOCK(%s, %s)", [name, RegistrationService.REG_NO_LOCK_TIMEOUT]
            )
            if cursor.fetchone()[0] != 1:
                # 等锁超时不是业务冲突，用 503（服务暂时不可用）与 409 区分开
                raise BusinessError("当前提交报名的人数较多，请稍后重试", code=503, status_code=503)

    @staticmethod
    def _release_lock(name):
        with connection.cursor() as cursor:
            cursor.execute("DO RELEASE_LOCK(%s)", [name])

    @staticmethod
    def review(actor, registration_id, approved, remark):
        """审核报名（F-10，规则 R-05）：通过或驳回，驳回必须填写审核意见。

        只有待审核的报名可以审核：已通过的报名可能已经编入赛程，改判会让赛程与报名对不上。
        """
        remark = (remark or "").strip() or None
        if not approved and not remark:
            raise ValidationError({"remark": ["驳回时必须填写审核意见"]})
        with transaction.atomic():
            registration = get_object_or_404(
                Registration.objects.select_for_update(), pk=registration_id
            )
            if registration.status != Registration.Status.PENDING:
                raise RegistrationService._conflict(
                    "该报名已审核，不能重复审核", registration_id=registration.pk
                )
            registration.status = (
                Registration.Status.APPROVED if approved else Registration.Status.REJECTED
            )
            registration.review_remark = remark
            registration.reviewer = actor
            registration.reviewed_at = timezone.now()
            registration.save(update_fields=["status", "review_remark", "reviewer", "reviewed_at"])
            return Registration.objects.select_related("item__event", "user", "reviewer").get(
                pk=registration.pk
            )

    @staticmethod
    def _submit_locked(user, item_ids, unit, now):
        """在事务里执行一次提交。前两条语句都是加锁读：加锁读的是已提交的最新数据，
        之后读到的报名数不会落在等锁之前的历史快照上。"""
        items = {
            item.pk: item
            for item in EventItem.objects.select_for_update().filter(pk__in=item_ids).order_by("pk")
        }
        missing = [pk for pk in item_ids if pk not in items]
        if missing:
            raise ValidationError(
                {"item_ids": [f"比赛项目不存在：{'、'.join(str(pk) for pk in missing)}"]}
            )
        event_ids = {item.event_id for item in items.values()}
        if len(event_ids) > 1:
            raise ValidationError({"item_ids": ["一次只能报名同一赛事的比赛项目"]})
        # 赛事行上的锁到事务结束才释放，同一赛事的其他提交在此排队
        event = get_object_or_404(Event.objects.select_for_update(), pk=event_ids.pop())

        now = now or timezone.now()
        closed = event.registration_closed_reason(now)
        if closed:
            raise RegistrationService._reject(items[item_ids[0]], closed)

        # 已报人数（规则 R-02）
        registered = {
            row["item_id"]: row["count"]
            for row in Registration.objects.active()
            .filter(item_id__in=item_ids)
            .values("item_id")
            .annotate(count=Count("pk"))
        }
        # 本人在这个赛事下已占名额的报名（规则 R-03、R-04）
        held = Registration.objects.active().filter(user=user, item__event_id=event.pk)
        held_item_ids = set(held.values_list("item_id", flat=True))
        held_count = held.count()

        limit = Registration.MAX_ITEMS_PER_EVENT
        # 按提交的顺序逐项校验，遇到第一项不通过就返回。重复报名放在限报之前：
        # 已报过的项目再报一次，提示「已报名」比「超出限报项数」更准确
        for pk in item_ids:
            item = items[pk]
            if registered.get(pk, 0) >= item.max_entries:
                raise RegistrationService._reject(item, "项目已满员")
            if pk in held_item_ids:
                raise RegistrationService._reject(item, "已报名该项目，不能重复报名")
            if held_count + 1 > limit:
                raise RegistrationService._reject(item, f"同一赛事每人最多报 {limit} 个项目")
            registered[pk] = registered.get(pk, 0) + 1
            held_count += 1
            held_item_ids.add(pk)

        prefix = f"{RegistrationService.REG_NO_PREFIX}{timezone.localdate(now):%Y%m%d}"
        sequence = RegistrationService._last_sequence(prefix)
        created = []
        for pk in item_ids:
            sequence += 1
            created.append(
                Registration.objects.create(
                    reg_no=f"{prefix}{sequence:0{RegistrationService.REG_NO_SEQUENCE_DIGITS}d}",
                    item=items[pk],
                    user=user,
                    unit=unit,
                )
            )
        return created

    @staticmethod
    def _last_sequence(prefix):
        """当天已经用到的最大流水号；当天还没有报名时为 0"""
        taken = Registration.objects.filter(reg_no__startswith=prefix).values_list(
            "reg_no", flat=True
        )
        return max(
            (int(no[len(prefix) :]) for no in taken if no[len(prefix) :].isdigit()), default=0
        )

    @staticmethod
    def _reject(item, reason):
        """校验不通过（方案 6.1、6.3 节）：409，data 指出是哪个项目、因为什么原因"""
        return BusinessError(
            "报名失败", {"item_id": item.pk, "item_name": item.name, "reason": reason}
        )

    @staticmethod
    def _conflict(message, **data):
        return BusinessError(message, {**data, "reason": message})
