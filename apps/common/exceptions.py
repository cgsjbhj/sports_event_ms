"""业务异常。"""

from rest_framework.exceptions import APIException

from apps.common.responses import failure


class BusinessError(APIException):
    """违反业务规则。

    对应错误码 409：HTTP 状态码与响应体里的 code 都是 409，data 给出违反的规则与原因
    （产品方案 6.1 节）。由业务逻辑层抛出，接口层不必捕获。
    """

    status_code = 409
    default_detail = "操作失败"

    def __init__(self, message=None, data=None, code=409, status_code=None):
        super().__init__(detail=message or self.default_detail)
        if status_code is not None:
            self.status_code = status_code
        self.body = failure(code, str(message or self.default_detail), data)
