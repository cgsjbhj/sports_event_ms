"""没有路由匹配、或视图之外发生异常时的兜底视图：同样返回统一响应体。"""

from django.http import JsonResponse

from apps.common.responses import failure


def page_not_found(request, exception=None):
    """404：访问的地址不存在"""
    return JsonResponse(failure(404, "访问的地址不存在"), status=404)


def server_error(request):
    """500：未预期的错误。异常堆栈由 Django 记录到日志，不返回给客户端"""
    return JsonResponse(failure(500, "服务器错误"), status=500)
