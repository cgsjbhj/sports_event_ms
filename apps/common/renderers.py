"""把视图返回的数据包装成统一响应体的 JSON 渲染器。"""

from rest_framework.renderers import JSONRenderer

from apps.common.responses import success


class UnifiedJSONRenderer(JSONRenderer):
    """成功响应在这里包上一层 {code, message, data}。

    失败响应统一由异常处理器（apps.common.handlers）生成，已是最终结构，这里原样输出。
    """

    ensure_ascii = False

    def render(self, data, accepted_media_type=None, renderer_context=None):
        response = renderer_context.get("response") if renderer_context else None
        if response is not None and not getattr(response, "exception", False):
            data = success(data, getattr(response, "message", "成功"))
        return super().render(data, accepted_media_type, renderer_context)
