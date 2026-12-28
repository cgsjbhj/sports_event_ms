"""公告的业务规则（F-20，规则 R-10）。

公告有「草稿」「已发布」两种状态，由保存时的 status 决定，没有单独的发布接口（方案 6.2 节）。
草稿第一次发布时记下发布时间；已发布的公告保存后仍是已发布，发布时间不变——首页按发布时间
排列公告，改一处错别字不该让公告跳到最前面。不想再展示的公告直接删除。

加锁顺序：公告的修改先锁公告行、再锁关联赛事的赛事行；赛事的删除锁比赛项目行与赛事行，
读公告时不加锁。彼此之间不会互相等待。
"""

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from apps.events.models import Event
from apps.notices.models import Notice

DRAFT = Notice.Status.DRAFT
PUBLISHED = Notice.Status.PUBLISHED


def _detail_row(pk):
    """取公告详情：带上关联赛事与发布人，序列化时不必逐项再查数据库"""
    return Notice.objects.select_related("event", "created_by").get(pk=pk)


class NoticeService:
    @staticmethod
    def create(actor, *, title, content, event=None, is_top=False, status=DRAFT):
        """新增公告（F-20）。status 为已发布时记下发布时间"""
        with transaction.atomic():
            notice = Notice.objects.create(
                title=title,
                content=content,
                event=NoticeService._locked_event(event),
                is_top=is_top,
                status=status,
                published_at=timezone.now() if status == PUBLISHED else None,
                created_by=actor,
            )
            return _detail_row(notice.pk)

    @staticmethod
    def update(notice_id, **fields):
        """修改公告（F-20）。

        已发布的公告保存后仍是已发布，发布时间不变；草稿按传入的 status 保存，第一次发布时
        记下发布时间。事务里第一条语句是加锁读：并发的两次保存先后执行，后一次按前一次
        保存后的状态判断是不是第一次发布。
        """
        with transaction.atomic():
            notice = get_object_or_404(Notice.objects.select_for_update(), pk=notice_id)
            fields["event"] = NoticeService._locked_event(fields.get("event"))
            if notice.status == PUBLISHED or fields.pop("status", None) == PUBLISHED:
                fields["status"] = PUBLISHED
                fields["published_at"] = notice.published_at or timezone.now()
            else:
                fields["status"] = DRAFT
                fields["published_at"] = None
            for name, value in fields.items():
                setattr(notice, name, value)
            notice.save()
            return _detail_row(notice.pk)

    @staticmethod
    def delete(notice_id):
        """删除公告（F-20）。草稿与已发布的都能删，公告没有别的数据关联它"""
        with transaction.atomic():
            notice = get_object_or_404(Notice.objects.select_for_update(), pk=notice_id)
            notice.delete()

    @staticmethod
    def _locked_event(event):
        """关联赛事的加锁读；没有关联赛事时返回 None。

        赛事正在被删除时等删除结束，再按「赛事不存在」返回，不会存下一条指向已删赛事的公告
        （与新增比赛项目的做法一致）。
        """
        if event is None:
            return None
        return get_object_or_404(Event.objects.select_for_update(), pk=event.pk)
