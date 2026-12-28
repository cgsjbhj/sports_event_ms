"""没有路由匹配、或视图之外发生异常时的兜底视图，以及健康检查。都返回统一响应体。"""

from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.views.decorators.http import require_safe

from apps.common.responses import failure, success


def page_not_found(request, exception=None):
    """404：访问的地址不存在"""
    return JsonResponse(failure(404, "访问的地址不存在"), status=404)


def server_error(request):
    """500：未预期的错误。异常堆栈由 Django 记录到日志，不返回给客户端"""
    return JsonResponse(failure(500, "服务器错误"), status=500)


@require_safe
def health(request):
    """健康检查：进程还在、能处理请求就应答。不查数据库，数据库出故障时重启进程没有用"""
    return JsonResponse(success({"status": "ok"}))


@require_safe
def readiness(request):
    """就绪检查：数据库连得上、能执行查询才算就绪；连不上时返回 503，请求不转发过来"""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except DatabaseError:
        return JsonResponse(failure(503, "数据库暂时不可用"), status=503)
    return JsonResponse(success({"status": "ok"}))
