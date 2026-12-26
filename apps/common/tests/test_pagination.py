"""StandardPagination（apps.common.pagination）：翻页链接是相对地址。

不访问数据库：page 对象用 SimpleNamespace 代替，只提供 DRF 基类会用到的几个方法。
经 HTTP 的分页表现见 apps/accounts/tests/test_user_management.py 的 UserListTest。
"""

from types import SimpleNamespace

from django.test import SimpleTestCase
from rest_framework.request import Request
from rest_framework.test import APIRequestFactory

from apps.common.pagination import StandardPagination

USERS_PATH = "/api/v1/users"


def _request(path):
    return Request(APIRequestFactory().get(path))


def _paginator(
    path, *, has_next=False, has_previous=False, next_number=None, previous_number=None, count=0
):
    """构造一个已「翻好页」的分页器，page 的行为由参数决定"""
    pager = StandardPagination()
    pager.request = _request(path)
    pager.page = SimpleNamespace(
        has_next=lambda: has_next,
        next_page_number=lambda: next_number,
        has_previous=lambda: has_previous,
        previous_page_number=lambda: previous_number,
        paginator=SimpleNamespace(count=count),
    )
    return pager


class NextLinkTest(SimpleTestCase):
    def test_有下一页时next是相对地址(self):
        pager = _paginator(USERS_PATH, has_next=True, next_number=2)
        self.assertEqual(pager.get_next_link(), f"{USERS_PATH}?page=2", "next 不应带协议与主机名")

    def test_没有下一页时next为None(self):
        pager = _paginator(USERS_PATH)
        self.assertIsNone(pager.get_next_link(), "已在最后一页时 next 应为 null")

    def test_next保留请求里的其他查询参数(self):
        pager = _paginator(f"{USERS_PATH}?page_size=5", has_next=True, next_number=2)
        self.assertEqual(
            pager.get_next_link(), f"{USERS_PATH}?page=2&page_size=5", "翻页不应丢失每页条数"
        )


class PreviousLinkTest(SimpleTestCase):
    def test_没有上一页时previous为None(self):
        pager = _paginator(USERS_PATH)
        self.assertIsNone(pager.get_previous_link(), "已在第一页时 previous 应为 null")

    def test_上一页是第一页时previous不带page参数(self):
        pager = _paginator(f"{USERS_PATH}?page=2", has_previous=True, previous_number=1)
        self.assertEqual(pager.get_previous_link(), USERS_PATH, "回到第一页时不必带 page=1")

    def test_上一页不是第一页时previous带page参数(self):
        pager = _paginator(f"{USERS_PATH}?page=3", has_previous=True, previous_number=2)
        self.assertEqual(pager.get_previous_link(), f"{USERS_PATH}?page=2", "previous 应指向上一页")


class PaginatedResponseTest(SimpleTestCase):
    def test_分页响应含count_next_previous_results(self):
        pager = _paginator(USERS_PATH, has_next=True, next_number=2, count=21)
        response = pager.get_paginated_response([{"id": 1}])
        self.assertEqual(
            response.data,
            {"count": 21, "next": f"{USERS_PATH}?page=2", "previous": None, "results": [{"id": 1}]},
            "分页 data 应含 count、next、previous、results",
        )

    def test_分页响应是OkResponse以便渲染器包信封(self):
        pager = _paginator(USERS_PATH)
        self.assertEqual(
            pager.get_paginated_response([]).status_code, 200, "分页响应应是普通的成功响应"
        )


class PageSizeTest(SimpleTestCase):
    def test_默认每页10条(self):
        self.assertEqual(
            StandardPagination().get_page_size(_request(USERS_PATH)), 10, "未传 page_size 时应为 10"
        )

    def test_page_size参数生效(self):
        self.assertEqual(
            StandardPagination().get_page_size(_request(f"{USERS_PATH}?page_size=5")), 5
        )

    def test_page_size超过上限时按上限计(self):
        self.assertEqual(
            StandardPagination().get_page_size(_request(f"{USERS_PATH}?page_size=500")),
            100,
            "上限为 100",
        )

    def test_page_size非法时回默认值(self):
        for value in ("0", "-1", "abc"):
            with self.subTest(value=value):
                size = StandardPagination().get_page_size(
                    _request(f"{USERS_PATH}?page_size={value}")
                )
                self.assertEqual(size, 10, f"page_size={value} 不是正整数，应回默认值")
