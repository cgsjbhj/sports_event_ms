"""数据模型：赛程表（产品方案 4.2.6）。

一场赛程是某个比赛项目在某一轮次的一场比赛：决赛通常一场，预赛可以分若干组、每组一场。
运动员与赛程的对应关系由成绩表承担——编排时为每名参赛的运动员建一条成绩记录（见 4.2.7），
裁判在其上录入成绩。

与方案相比多一个 duration_minutes（预计时长）：规则 R-06 要判断比赛时间是否重叠，
「赛程是否结束」也按它推算。
"""

from datetime import datetime, time, timedelta

from django.db import models
from django.db.models import Count, Q
from django.utils import timezone

from apps.accounts.models import User
from apps.common.fields import TinyIntegerField
from apps.events.models import EventItem


class ScheduleQuerySet(models.QuerySet):
    def with_counts(self):
        """带上参赛人数与已录人数，列表里不必逐场再查数据库。

        末尾的 order_by 不能省：加了聚合注解后模型的默认排序不再生效（Django 5.2 实测，
        SQL 里没有 ORDER BY，返回顺序由数据库决定），三条赛程列表都靠它排序。
        """
        return self.annotate(
            participant_count=Count("results"),
            entered_count=Count("results", filter=Q(results__entered_at__isnull=False)),
        ).order_by("start_time", "heat_no", "pk")

    def on_date(self, day):
        """某个比赛日（北京时间）的赛程"""
        start = timezone.make_aware(
            datetime.combine(day, time.min), timezone.get_current_timezone()
        )
        return self.filter(start_time__gte=start, start_time__lt=start + timedelta(days=1))


class Schedule(models.Model):
    """一场赛程"""

    class Round(models.TextChoices):
        PRELIM = "预赛", "预赛"
        FINAL = "决赛", "决赛"

    class Status(models.TextChoices):
        NOT_STARTED = "未开始", "未开始"
        IN_PROGRESS = "进行中", "进行中"
        FINISHED = "已结束", "已结束"

    class ResultStatus(models.TextChoices):
        NONE = "未录入", "未录入"
        ENTERING = "录入中", "录入中"
        PENDING = "待发布", "待发布"
        PUBLISHED = "已发布", "已发布"
        REVOKED = "已撤回", "已撤回"

    # 预计时长的缺省值（分钟）与上限（一天）
    DEFAULT_DURATION = 30
    MAX_DURATION = 24 * 60
    # 不分组的比赛（决赛）的组号
    NO_HEAT = 0

    objects = ScheduleQuerySet.as_manager()

    schedule_no = models.CharField("赛程编号", max_length=30, unique=True)
    item = models.ForeignKey(
        EventItem, on_delete=models.PROTECT, verbose_name="比赛项目", related_name="schedules"
    )
    round = models.CharField("轮次", max_length=20, choices=Round.choices)
    heat_no = models.PositiveSmallIntegerField("第几组", default=NO_HEAT)
    start_time = models.DateTimeField("开始时间")
    venue = models.CharField("场地", max_length=100)
    judge = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        verbose_name="录入裁判",
        related_name="judged_schedules",
    )
    status = models.CharField(
        "比赛状态", max_length=20, choices=Status.choices, default=Status.NOT_STARTED
    )
    published = TinyIntegerField("是否发布", choices=((0, "未发布"), (1, "已发布")), default=0)
    result_status = models.CharField(
        "成绩状态", max_length=20, choices=ResultStatus.choices, default=ResultStatus.NONE
    )
    duration_minutes = models.PositiveSmallIntegerField(
        "预计时长", default=DEFAULT_DURATION, help_text="分钟"
    )
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        db_table = "sports_schedule"
        ordering = ("start_time", "heat_no", "pk")
        verbose_name = "赛程"
        verbose_name_plural = "赛程"
        # 索引按方案 4.4 节：(item, start_time) 用于按项目查赛程；
        # (judge, start_time) 用于裁判查执裁赛程
        indexes = [
            models.Index(fields=["item", "start_time"], name="schedule_item_start_idx"),
            models.Index(fields=["judge", "start_time"], name="schedule_judge_start_idx"),
        ]

    def __str__(self):
        return self.schedule_no

    @property
    def end_time(self):
        """预计结束时间：开始时间加预计时长"""
        return self.start_time + timedelta(minutes=self.duration_minutes)

    def status_at(self, now=None):
        """此刻的比赛状态。

        手动置为「已结束」的保持不变（比赛提前结束时不必等预计时长过去），其余按时间推算：
        没到开始时间是未开始，开始之后、预计结束之前是进行中，之后是已结束。
        """
        if self.status == self.Status.FINISHED:
            return self.Status.FINISHED
        now = now or timezone.now()
        if now < self.start_time:
            return self.Status.NOT_STARTED
        if now < self.end_time:
            return self.Status.IN_PROGRESS
        return self.Status.FINISHED

    @property
    def round_label(self):
        """「预赛 第 1 组」「决赛」这样的说法"""
        if self.heat_no == self.NO_HEAT:
            return self.round
        return f"{self.round} 第 {self.heat_no} 组"
