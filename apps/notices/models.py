"""数据模型：公告表（产品方案 4.2.8）。

一条公告是管理员发布的一则通知（赛事通知、赛程变更等），可以关联一场赛事，也可以不关联。
状态只有「草稿」「已发布」两种，直接用方案 4.3 节的中文取值作编码；只有已发布的对外可见
（规则 R-10）。与方案相比多一个 updated_at（最后修改时间）：原型的编辑区要显示「最后修改」。
物理表名按方案加 sports_ 前缀，主键为自增 BIGINT。
"""

from django.db import models
from django.db.models import Case, IntegerField, Value, When

from apps.accounts.models import User
from apps.common.fields import TinyIntegerField
from apps.events.models import Event


class NoticeQuerySet(models.QuerySet):
    def display_order(self):
        """后台公告列表的展示顺序：已发布的在前，其中置顶的在前、再按发布时间倒序；草稿排在最后。

        草稿没有发布时间，先按 draft_last 把它排到已发布的后面，不依赖数据库对空值的排序。
        末尾的 order_by 写全排序键：带了注解的查询集一律显式排序，返回顺序不交给数据库决定。
        """
        return self.annotate(
            draft_last=Case(
                When(status=Notice.Status.DRAFT, then=Value(1)),
                default=Value(0),
                output_field=IntegerField(),
            ),
        ).order_by("draft_last", "-is_top", "-published_at", "-pk")


class Notice(models.Model):
    """一则公告"""

    class Status(models.TextChoices):
        DRAFT = "草稿", "草稿"
        PUBLISHED = "已发布", "已发布"

    objects = NoticeQuerySet.as_manager()

    event = models.ForeignKey(
        Event,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        verbose_name="关联赛事",
        related_name="notices",
    )
    title = models.CharField("标题", max_length=100)
    content = models.TextField("内容")
    is_top = TinyIntegerField("是否置顶", choices=((0, "不置顶"), (1, "置顶")), default=0)
    status = models.CharField("状态", max_length=20, choices=Status.choices, default=Status.DRAFT)
    published_at = models.DateTimeField("发布时间", null=True, blank=True)
    created_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        verbose_name="发布人",
        related_name="notices",
    )
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("最后修改时间", auto_now=True)

    class Meta:
        db_table = "sports_notice"
        # 对外的公告列表：置顶的在前，其余按发布时间倒序（方案 6.2 节）
        ordering = ("-is_top", "-published_at", "-pk")
        verbose_name = "公告"
        verbose_name_plural = "公告"
        # 索引按方案 4.4 节：(status, is_top, published_at) 用于公告排序
        indexes = [
            models.Index(fields=["status", "is_top", "published_at"], name="notice_status_top_idx"),
        ]

    def __str__(self):
        return self.title
