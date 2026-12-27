"""数据模型：报名表（产品方案 4.2.5）。

一条报名记录对应「一名运动员在一个比赛项目下的一次报名」，运动员与比赛项目的多对多关系由它承担
（方案 4.1 节）。物理表名按方案加 sports_ 前缀，状态类字段直接用方案 4.3 节的中文取值作编码。
被驳回的报名保留为历史记录，不删除；同一个人被驳回后可以重新报名，所以本表没有
（user, item）的唯一约束（方案 4.4 节），重复报名由业务逻辑在提交时校验。
"""

from django.db import models
from django.db.models import Q

from apps.accounts.models import User
from apps.events.models import EventItem


class RegistrationQuerySet(models.QuerySet):
    def active(self):
        """占名额的报名：待审核与已通过（规则 R-02、R-03）"""
        return self.filter(status__in=Registration.ACTIVE_STATUSES)

    def filtered(self, *, event_id=None, item_id=None, status=None, keyword=None):
        """报名列表的筛选：可按赛事、项目、状态筛选（方案 6.2 节）。

        关键字匹配姓名、学号、报名编号。
        """
        queryset = self.select_related("item__event", "user", "reviewer")
        if event_id:
            queryset = queryset.filter(item__event_id=event_id)
        if item_id:
            queryset = queryset.filter(item_id=item_id)
        if status:
            queryset = queryset.filter(status=status)
        if keyword:
            queryset = queryset.filter(
                Q(user__real_name__icontains=keyword)
                | Q(user__student_no__icontains=keyword)
                | Q(reg_no__icontains=keyword)
            )
        return queryset


class Registration(models.Model):
    """一条报名记录"""

    class Status(models.TextChoices):
        PENDING = "待审核", "待审核"
        APPROVED = "已通过", "已通过"
        REJECTED = "已驳回", "已驳回"

    # 占名额的状态
    ACTIVE_STATUSES = (Status.PENDING, Status.APPROVED)
    # 规则 R-03：同一赛事中每名运动员最多报的项目数
    MAX_ITEMS_PER_EVENT = 2

    objects = RegistrationQuerySet.as_manager()

    reg_no = models.CharField("报名编号", max_length=30, unique=True)
    item = models.ForeignKey(
        EventItem, on_delete=models.PROTECT, verbose_name="比赛项目", related_name="registrations"
    )
    user = models.ForeignKey(
        User, on_delete=models.PROTECT, verbose_name="报名人", related_name="registrations"
    )
    # 报名时填写的单位
    unit = models.CharField("单位", max_length=100, null=True, blank=True)
    status = models.CharField("状态", max_length=20, choices=Status.choices, default=Status.PENDING)
    review_remark = models.CharField("审核意见", max_length=200, null=True, blank=True)
    reviewer = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        verbose_name="审核人",
        related_name="reviewed_registrations",
    )
    reviewed_at = models.DateTimeField("审核时间", null=True, blank=True)
    submitted_at = models.DateTimeField("提交时间", auto_now_add=True)

    class Meta:
        db_table = "sports_registration"
        ordering = ("-submitted_at", "-pk")
        # 索引按方案 4.4 节：(item, status) 用于按项目统计报名人数与判断是否满员；
        # (user) 用于「我的报名」
        indexes = [
            models.Index(fields=["item", "status"], name="registration_item_status_idx"),
            models.Index(fields=["user"], name="registration_user_idx"),
        ]
        verbose_name = "报名"
        verbose_name_plural = "报名"

    def __str__(self):
        return self.reg_no
