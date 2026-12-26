"""统一响应体。

前后端之间所有接口都返回 {"code": 错误码, "message": "提示信息", "data": {...}}
（产品方案 6.1 节）。成功时 code 为 0，失败时 code 与 HTTP 状态码一致。
"""

from rest_framework.response import Response

SUCCESS = 0


def success(data=None, message="成功"):
    """构造成功响应体"""
    return {"code": SUCCESS, "message": message, "data": data}


def failure(code, message, data=None):
    """构造失败响应体；data 可给出出错的具体字段或违反的业务规则"""
    return {"code": code, "message": message, "data": data}


class OkResponse(Response):
    """成功响应：渲染时由 UnifiedJSONRenderer 包成统一响应体，message 可按需指定"""

    def __init__(self, data=None, message="成功", status=200, **kwargs):
        super().__init__(data, status=status, **kwargs)
        self.message = message
