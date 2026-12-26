"""列表接口的分页。

支持 page 与 page_size 两个参数，data 中返回 count、next、previous、results
（产品方案 6.1 节）。
"""

from urllib.parse import urlsplit

from rest_framework.pagination import PageNumberPagination

from apps.common.responses import OkResponse


class StandardPagination(PageNumberPagination):
    page_query_param = "page"
    page_size_query_param = "page_size"
    page_size = 10
    max_page_size = 100

    def get_paginated_response(self, data):
        return OkResponse(
            {
                "count": self.page.paginator.count,
                "next": self.get_next_link(),
                "previous": self.get_previous_link(),
                "results": data,
            }
        )

    def get_next_link(self):
        return _to_relative(super().get_next_link())

    def get_previous_link(self):
        return _to_relative(super().get_previous_link())


def _to_relative(link):
    """把翻页链接变成相对地址。

    开发与部署时，接口都经代理（Vite 开发服务器或 Nginx）从 /api 转发到 Django，
    绝对地址里的主机名是 Django 自己看到的，浏览器不能直接使用；相对地址与页面同源。
    """
    if link is None:
        return None
    parts = urlsplit(link)
    return f"{parts.path}?{parts.query}" if parts.query else parts.path
