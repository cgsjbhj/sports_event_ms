"""异常处理：把各类异常统一转成 {code, message, data}（产品方案 6.1 节）。

错误码与 HTTP 状态码一致：400 参数错误、401 未登录或登录失效、403 无权限、
404 不存在、409 业务冲突、500 服务器错误。
"""

import logging

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.http import Http404
from rest_framework import exceptions
from rest_framework.response import Response
from rest_framework.settings import api_settings
from rest_framework.views import exception_handler as drf_exception_handler

from apps.common.exceptions import BusinessError
from apps.common.responses import failure

logger = logging.getLogger(__name__)

# DRF 自带提示里的这些编码，换成方案 6.1 节的说法
_CODE_MESSAGES = {
    "parse_error": "请求体不是合法的 JSON",
    "not_found": "访问的对象不存在",
    "not_authenticated": "请先登录",
    "token_not_valid": "登录已失效，请重新登录",
}

# 不加字段名前缀的错误键
_UNLABELED_KEYS = frozenset({api_settings.NON_FIELD_ERRORS_KEY, "detail"})


def exception_handler(exc, context):
    """DRF 的自定义异常处理器：所有失败响应都从这里生成"""
    if isinstance(exc, BusinessError):
        return Response(exc.body, status=exc.status_code)

    # Django 的 Http404、PermissionDenied 没有 detail，先转成 DRF 的同类异常
    if isinstance(exc, Http404):
        exc = exceptions.NotFound(*exc.args)
    elif isinstance(exc, DjangoPermissionDenied):
        exc = exceptions.PermissionDenied(*exc.args)

    response = drf_exception_handler(exc, context)
    if response is None:
        request = context.get("request")
        logger.exception(
            "未处理的异常：%s %s", getattr(request, "method", None), getattr(request, "path", None)
        )
        return Response(failure(500, "服务器错误"), status=500)

    status = response.status_code
    if status == 401:
        # 未登录或登录失效只给一句提示，不透出 Token 的内部细节
        message, data = _auth_message(exc), None
    else:
        message, data = _describe(exc, context.get("view"))
        if not data:
            message = _CODE_MESSAGES.get(_code(exc.detail), message)
    return Response(
        failure(status, message, data), status=status, headers=dict(response.headers.items())
    )


def _code(detail):
    return getattr(detail, "code", None)


def _auth_message(exc):
    detail = exc.detail
    if isinstance(detail, dict):
        # SimpleJWT 的认证异常把文本和编码放在 {"detail": …, "code": …} 里
        code, detail = detail.get("code"), detail.get("detail")
    else:
        code = _code(detail)
    if code in _CODE_MESSAGES:
        return _CODE_MESSAGES[code]
    return "；".join(str(item) for item in _flatten(detail) if item) or "登录已失效，请重新登录"


def _flatten(detail):
    """把 detail（字符串、列表或嵌套字典）摊平成一组消息"""
    if isinstance(detail, dict):
        return [item for child in detail.values() for item in _flatten(child)]
    if isinstance(detail, str | type(None)):
        return [detail]
    return [item for child in detail for item in _flatten(child)]


def _field_labels(view):
    """取视图所用序列化器的字段中文名，用于把校验信息写成「学号：…」"""
    try:
        serializer = view.get_serializer()
    except AttributeError:
        return {}
    return {name: str(field.label) for name, field in serializer.fields.items() if field.label}


def _describe(exc, view):
    """把异常的 detail 转成一句话提示，以及按字段组织的详细数据"""
    detail = exc.detail
    if not isinstance(detail, dict):
        return "；".join(str(item) for item in _flatten(detail) if item), None

    labels = _field_labels(view)
    parts, data = [], {}
    for field, errors in detail.items():
        messages = [str(item) for item in _flatten(errors) if item]
        data[field] = messages
        if field in _UNLABELED_KEYS or field not in labels:
            parts.extend(messages)
        else:
            parts.extend(f"{labels[field]}：{message}" for message in messages)
    return "；".join(parts), data
