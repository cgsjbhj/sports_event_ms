"""赛事与比赛项目的业务规则（F-05、F-06）：增删改，以及赛事状态按日期自动变更。

赛事状态既可以由管理员手动维护，也会按日期自动变更。两处用的是同一套规则（EventService.auto_status）：
管理员保存赛事时执行一次，之后由定时任务（管理命令 update_event_status）每小时执行。

加锁顺序：报名提交、比赛项目的修改与删除、赛事的删除都会锁住赛事行。凡是先锁项目行再锁赛事行的，
一律按「项目行（主键升序）→ 赛事行」的顺序，彼此之间不会互相等待。
"""

from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone

from apps.common.exceptions import BusinessError
from apps.events.models import Event, EventItem
from apps.notices.models import Notice
from apps.registrations.models import Registration


class EventService:
    @staticmethod
    def create(actor, **fields):
        """发布赛事（F-05）。新建的赛事缺省是「未开始」，保存前先按日期执行一次自动变更"""
        event = Event(created_by=actor, **fields)
        EventService._auto_change(event)
        event.save()
        return event

    @staticmethod
    def update(event, **fields):
        """修改赛事（F-05）。status 为 None 表示保持原状态；保存前先按日期执行一次自动变更"""
        if fields.get("status") is None:
            fields.pop("status", None)
        for name, value in fields.items():
            setattr(event, name, value)
        EventService._auto_change(event)
        event.save()
        return event

    @staticmethod
    def delete(event):
        """删除赛事（F-05）：赛事下已有报名或公告时不允许（方案 6.2 节）；
        都没有时连同比赛项目一起删除。

        事务里第一条语句就是加锁读：加锁读读到的是已提交的最新数据，之后的「有没有报名」检查
        不会落在等锁之前的历史快照上。
        """
        with transaction.atomic():
            # 先锁住全部项目行（按主键升序），再锁赛事行，顺序与报名提交一致
            list(EventItem.objects.select_for_update().filter(event_id=event.pk).order_by("pk"))
            try:
                Event.objects.select_for_update().get(pk=event.pk)
            except Event.DoesNotExist:
                raise Http404("赛事不存在") from None
            if Registration.objects.filter(item__event=event).exists():
                raise EventService._blocked("该赛事已有报名，不能删除", event_id=event.pk)
            # 公告关联赛事的外键是 PROTECT：赛事下还有公告时不能删，先删除公告或把它改成不关联
            if Notice.objects.filter(event=event).exists():
                raise EventService._blocked("该赛事已有公告，不能删除", event_id=event.pk)
            event.items.all().delete()
            event.delete()

    @staticmethod
    def auto_status(event, now=None):
        """按日期推算赛事应有的状态；不需要变更时返回 None。

        只做下面四种向前的变更，管理员手动改的其他状态（如提前结束）不会被改回：
          过了结束日期                         未开始 / 报名中 / 进行中 → 已结束
          在比赛日期之内                       未开始 / 报名中         → 进行中
          已到报名开始时间，且未过报名截止时间   未开始                  → 报名中
          已过报名截止时间（或没有截止时间）     报名中                  → 未开始
        """
        now = now or timezone.now()
        today = timezone.localdate(now)
        status = event.status
        if today > event.end_date:
            return None if status == Event.Status.FINISHED else Event.Status.FINISHED
        if today >= event.start_date:
            if status in (Event.Status.NOT_STARTED, Event.Status.REGISTERING):
                return Event.Status.IN_PROGRESS
            return None
        if status == Event.Status.NOT_STARTED:
            opened = event.reg_start is not None and now >= event.reg_start
            before_deadline = event.reg_deadline is not None and now <= event.reg_deadline
            return Event.Status.REGISTERING if opened and before_deadline else None
        if status == Event.Status.REGISTERING and (
            event.reg_deadline is None or now > event.reg_deadline
        ):
            return Event.Status.NOT_STARTED
        return None

    @staticmethod
    def refresh_status(now=None):
        """定时任务调用：对全部赛事执行一次自动变更，返回 [(赛事, 原状态)]。

        逐场锁住赛事行再判断，与管理员保存同一场赛事时先后执行，不会读到对方改到一半的数据。
        """
        changed = []
        with transaction.atomic():
            for event in Event.objects.select_for_update().order_by("pk"):
                previous = event.status
                if EventService._auto_change(event, now):
                    event.save(update_fields=["status"])
                    changed.append((event, previous))
        return changed

    @staticmethod
    def _auto_change(event, now=None):
        """在内存里把赛事状态改成按日期应有的值；返回是否有变更"""
        target = EventService.auto_status(event, now)
        if target is None:
            return False
        event.status = target
        return True

    @staticmethod
    def _blocked(message, **data):
        return BusinessError(message, {**data, "reason": message})


class EventItemService:
    @staticmethod
    def create(event_id, **fields):
        """新增比赛项目（F-06）。先锁住所属赛事：赛事正在被删除时等删除结束，再按「赛事不存在」返回"""
        with transaction.atomic():
            event = get_object_or_404(Event.objects.select_for_update(), pk=event_id)
            return EventItem.objects.create(event=event, **fields)

    @staticmethod
    def update(item_id, **fields):
        """修改比赛项目（F-06）。限报人数不能调到已报人数以下，否则已有的报名会超出限报"""
        with transaction.atomic():
            item = get_object_or_404(EventItem.objects.select_for_update(), pk=item_id)
            Event.objects.select_for_update().get(pk=item.event_id)
            limit = fields.get("max_entries")
            registered = item.registered_count()
            if limit is not None and limit < registered:
                raise EventService._blocked(
                    f"限报人数不能小于已报人数（{registered}）", item_id=item.pk
                )
            for name, value in fields.items():
                setattr(item, name, value)
            item.save()
            return EventItem.objects.with_registered().get(pk=item.pk)

    @staticmethod
    def delete(item_id):
        """删除比赛项目（F-06）：已有报名时不允许（方案 6.2 节）"""
        with transaction.atomic():
            item = get_object_or_404(EventItem.objects.select_for_update(), pk=item_id)
            Event.objects.select_for_update().get(pk=item.event_id)
            if Registration.objects.filter(item=item).exists():
                raise EventService._blocked("该项目已有报名，不能删除", item_id=item.pk)
            item.delete()
