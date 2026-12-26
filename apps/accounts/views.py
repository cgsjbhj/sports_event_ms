"""接口层：认证、用户、角色与权限（产品方案 6.2 节「认证与用户」）。

视图只做参数校验与序列化，业务规则在 AccountService。
"""

from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated

from apps.accounts.models import Permission, Role, User
from apps.accounts.permissions import RolePermission, require_permission
from apps.accounts.serializers import (
    CurrentUserSerializer,
    LoginSerializer,
    PermissionSerializer,
    RegisterSerializer,
    RolePermissionUpdateSerializer,
    RoleSerializer,
    UserCreateSerializer,
    UserFilterSerializer,
    UserSerializer,
    UserStatusSerializer,
    UserUpdateSerializer,
)
from apps.accounts.services import AccountService
from apps.accounts.tokens import AccessToken
from apps.common.responses import OkResponse
from apps.common.views import BaseAPIView


class _PublicView(BaseAPIView):
    """公开接口：不需要登录，也不解析 Token"""

    authentication_classes = []
    permission_classes = [AllowAny]

    def get_authenticate_header(self, request):
        """DRF 只在拿得到认证头时才保留 401，否则改成 403。
        登录失败要按方案返回 401，所以这里直接给出认证头。"""
        return 'Bearer realm="api"'


class RegisterView(_PublicView):
    """POST /auth/register 运动员注册（F-01）"""

    serializer_class = RegisterSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        data.pop("confirm_password")
        user = AccountService.register(**data)
        return OkResponse(UserSerializer(user).data, status=201)


class LoginView(_PublicView):
    """POST /auth/login 登录（F-02），返回 Token 与用户（含角色和权限）"""

    serializer_class = LoginSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = AccountService.authenticate(data["username"], data["password"])
        return OkResponse(
            {"token": str(AccessToken.for_user(user)), "user": CurrentUserSerializer(user).data}
        )


class MeView(BaseAPIView):
    """GET /auth/me 当前用户信息，所有登录角色可用"""

    permission_classes = [IsAuthenticated]
    serializer_class = CurrentUserSerializer

    def get(self, request):
        return OkResponse(self.get_serializer(request.user).data)


class LogoutView(BaseAPIView):
    """POST /auth/logout 退出登录：把当前 Token 加入黑名单"""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        request.auth.blacklist()
        return OkResponse(message="已退出登录")


@require_permission(Permission.Codes.USER_MANAGE)
class UserViewSet(viewsets.GenericViewSet):
    """用户账号维护与角色分配（F-04）"""

    permission_classes = [RolePermission]
    # 主键是整数：/users/abc 这类地址直接按 404 处理，不会在转换时出错
    lookup_value_regex = r"\d+"

    def get_serializer_class(self):
        if self.action == "create":
            return UserCreateSerializer
        if self.action == "update":
            return UserUpdateSerializer
        if self.action == "set_status":
            return UserStatusSerializer
        return UserSerializer

    def get_queryset(self):
        """用户列表：可按角色、状态、关键字（姓名、学号、手机号）筛选"""
        filters = UserFilterSerializer(data=self.request.query_params)
        filters.is_valid(raise_exception=True)
        conditions = filters.validated_data

        queryset = User.objects.select_related("role").order_by("-created_at", "pk")
        if conditions.get("role"):
            queryset = queryset.filter(role__code=conditions["role"])
        if conditions.get("status") is not None:
            queryset = queryset.filter(status=conditions["status"])
        if conditions.get("keyword"):
            keyword = conditions["keyword"]
            queryset = queryset.filter(
                Q(real_name__icontains=keyword)
                | Q(student_no__icontains=keyword)
                | Q(phone__icontains=keyword)
            )
        return queryset

    def list(self, request, *args, **kwargs):
        """GET /users"""
        page = self.paginate_queryset(self.get_queryset())
        return self.get_paginated_response(UserSerializer(page, many=True).data)

    def create(self, request):
        """POST /users 新增用户"""
        serializer = UserCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = AccountService.create(**serializer.validated_data, actor=request.user)
        return OkResponse(UserSerializer(user).data, status=201)

    def update(self, request, pk=None):
        """PUT /users/{id} 修改用户，含角色分配"""
        serializer = UserUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = AccountService.update(request.user, self.get_object(), **serializer.validated_data)
        return OkResponse(UserSerializer(user).data)

    @action(detail=True, methods=["patch"], url_path="status", url_name="status")
    def set_status(self, request, pk=None):
        """PATCH /users/{id}/status 启用或禁用用户"""
        serializer = UserStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = AccountService.set_status(
            request.user, self.get_object(), serializer.validated_data["status"]
        )
        return OkResponse(UserSerializer(user).data)

    def destroy(self, request, pk=None):
        """DELETE /users/{id} 删除用户"""
        AccountService.delete(request.user, self.get_object())
        return OkResponse(message="删除成功")


@require_permission(Permission.Codes.USER_MANAGE, Permission.Codes.ROLE_MANAGE)
class RoleListView(BaseAPIView):
    """GET /roles 角色清单及各自的权限；用户管理与角色权限设置两页共用"""

    permission_classes = [RolePermission]
    serializer_class = RoleSerializer

    def get(self, request):
        return OkResponse(self.get_serializer(Role.objects.all(), many=True).data)


@require_permission(Permission.Codes.ROLE_MANAGE)
class PermissionListView(BaseAPIView):
    """GET /permissions 权限清单"""

    permission_classes = [RolePermission]
    serializer_class = PermissionSerializer

    def get(self, request):
        return OkResponse(self.get_serializer(Permission.objects.all(), many=True).data)


@require_permission(Permission.Codes.ROLE_MANAGE)
class RolePermissionView(BaseAPIView):
    """PUT /roles/{code}/permissions 设置角色的权限"""

    permission_classes = [RolePermission]
    serializer_class = RolePermissionUpdateSerializer

    def put(self, request, code):
        role = get_object_or_404(Role, code=code)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        AccountService.set_role_permissions(
            request.user, role, serializer.validated_data["permissions"]
        )
        return OkResponse(RoleSerializer(role).data)
