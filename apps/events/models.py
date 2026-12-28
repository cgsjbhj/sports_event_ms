"""数据模型：赛事表、比赛项目表（产品方案 4.2.3、4.2.4）。

物理表名按方案加 sports_ 前缀，主键为自增 BIGINT。状态类字段直接用方案 4.3 节的中文取值作编码，
前后端共用同一组值。与方案相比，赛事表多一个可空的 reg_start（报名开始时间）：有了它，报名何时开放
才有依据，赛事状态也才能按日期自动变更（见 EventService）。
"""

from django.db import models
from django.db.models import Case, Count, F, IntegerField, Q, Value, When
from django.utils import timezone

from apps.accounts.models import User


class EventQuerySet(models.QuerySet):
    def display_order(self):
        """列表的展示顺序：进行中 → 报名中 → 未开始 → 已结束。

        未结束的按开始日期升序（最早开赛的在前），已结束的按开始日期降序（最近开赛的在前）。
        两个辅助列只在对应状态的行上有值，其余行为 NULL，不影响组内顺序。
        """
        finished = Event.Status.FINISHED
        return self.annotate(
            status_rank=Case(
                *[When(status=status, then=rank) for rank, status in enumerate(Event.STATUS_ORDER)],
                output_field=IntegerField(),
            ),
            upcoming=Case(
                When(status=finished, then=Value(None)),
                default=F("start_date"),
                output_field=models.DateField(),
            ),
            recent=Case(
                When(status=finished, then=F("start_date")),
                default=Value(None),
                output_field=models.DateField(),
            ),
        ).order_by("status_rank", "upcoming", "-recent", "-pk")

    def with_stats(self):
        """带上项目数与报名人次（待审核与已通过之和），供列表与详情展示"""
        from apps.registrations.models import Registration  # 报名模型引用了比赛项目，只能延迟导入

        return self.annotate(
            item_count=Count("items", distinct=True),
            registration_count=Count(
                "items__registrations",
                filter=Q(items__registrations__status__in=Registration.ACTIVE_STATUSES),
            ),
        )


class Event(models.Model):
    """一场赛事。状态由管理员手动维护，也会按日期自动变更"""

    class Status(models.TextChoices):
        NOT_STARTED = "未开始", "未开始"
        REGISTERING = "报名中", "报名中"
        IN_PROGRESS = "进行中", "进行中"
        FINISHED = "已结束", "已结束"

    # 列表的展示顺序（见 EventQuerySet.display_order）
    STATUS_ORDER = (Status.IN_PROGRESS, Status.REGISTERING, Status.NOT_STARTED, Status.FINISHED)

    class RegistrationState(models.TextChoices):
        """现在能否报名（规则 R-01）。前三项的名称就是不能报名的原因"""

        OPEN = "open", "可以报名"
        NOT_STARTED = "not_started", "尚未到报名时间"
        CLOSED = "closed", "报名已截止"
        NOT_OPEN = "not_open", "该赛事未开放报名"

    objects = EventQuerySet.as_manager()

    name = models.CharField("赛事名称", max_length=100)
    start_date = models.DateField("开始日期")
    end_date = models.DateField("结束日期")
    venue = models.CharField("比赛地点", max_length=100, null=True, blank=True)
    organizer = models.CharField("主办单位", max_length=100, null=True, blank=True)
    reg_start = models.DateTimeField("报名开始时间", null=True, blank=True)
    reg_deadline = models.DateTimeField("报名截止时间", null=True, blank=True)
    status = models.CharField(
        "赛事状态", max_length=20, choices=Status.choices, default=Status.NOT_STARTED
    )
    description = models.TextField("赛事简介", null=True, blank=True)
    created_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        verbose_name="创建人",
        related_name="events",
    )
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        db_table = "sports_event"
        ordering = ("-start_date", "-pk")
        verbose_name = "赛事"
        verbose_name_plural = "赛事"

    def __str__(self):
        return self.name

    def registration_state(self, now=None):
        """现在能否报名（规则 R-01），取值见 RegistrationState。

        填了报名开始时间的，到了开始时间才能报；没有填报名截止时间的不开放报名。
        """
        now = now or timezone.now()
        if self.reg_deadline is None:
            return self.RegistrationState.NOT_OPEN
        if now > self.reg_deadline:
            return self.RegistrationState.CLOSED
        if self.reg_start is not None and now < self.reg_start:
            return self.RegistrationState.NOT_STARTED
        return self.RegistrationState.OPEN

    def registration_closed_reason(self, now=None):
        """现在不能报名的原因；可以报名时返回 None"""
        state = self.registration_state(now)
        return None if state == self.RegistrationState.OPEN else state.label


class EventItemQuerySet(models.QuerySet):
    def with_registered(self):
        """带上已报人数（待审核与已通过之和，规则 R-02），列表里不必逐项再查数据库"""
        from apps.registrations.models import Registration  # 报名模型引用了比赛项目，只能延迟导入

        # 末尾的 order_by 不能省：加了聚合注解后模型的默认排序不再生效（Django 5.2 实测，
        # SQL 里没有 ORDER BY），赛事详情里比赛项目的顺序会交给数据库决定
        return self.annotate(
            registered=Count(
                "registrations", filter=Q(registrations__status__in=Registration.ACTIVE_STATUSES)
            )
        ).order_by("pk")


class EventItem(models.Model):
    """赛事下的一个比赛项目"""

    class RankRule(models.TextChoices):
        ASC = "asc", "用时短者名次在前"
        DESC = "desc", "成绩大者名次在前"

    class Unit(models.TextChoices):
        SECOND = "秒", "秒"
        METER = "米", "米"
        TIMES = "次", "次"

    objects = EventItemQuerySet.as_manager()

    event = models.ForeignKey(
        Event, on_delete=models.PROTECT, verbose_name="所属赛事", related_name="items"
    )
    name = models.CharField("项目名称", max_length=50)
    group_name = models.CharField("组别", max_length=20)
    format = models.CharField("赛制", max_length=50, null=True, blank=True)
    rank_rule = models.CharField("排名规则", max_length=10, choices=RankRule.choices)
    unit = models.CharField("成绩单位", max_length=10, choices=Unit.choices)
    max_entries = models.PositiveIntegerField("限报人数")
    rule = models.TextField("竞赛规则", null=True, blank=True)

    class Meta:
        db_table = "sports_event_item"
        ordering = ("pk",)
        verbose_name = "比赛项目"
        verbose_name_plural = "比赛项目"

    def __str__(self):
        return self.name

    def registered_count(self):
        """已报人数：待审核与已通过的报名数（规则 R-02）"""
        from apps.registrations.models import Registration  # 报名模型引用了比赛项目，只能延迟导入

        # 不写 self.registrations.active()：关联管理器上没有自定义的查询集方法
        return Registration.objects.active().filter(item=self).count()

    def is_full(self):
        """项目是否已满员（规则 R-02），供报名校验调用（方案 5.1 节）。

        对象上带有 with_registered() 给出的 registered 列时直接用，不再查数据库。
        """
        count = getattr(self, "registered", None)
        if count is None:
            count = self.registered_count()
        return count >= self.max_entries
