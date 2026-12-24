from django.contrib.auth import logout
from django.contrib.auth import update_session_auth_hash
from django.db import transaction
from django.utils import timezone
import logging
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from ..services import delete_user_account, send_password_reset_email
from ..models import PasswordResetToken
from ..views import get_valid_password_reset_token
from .serializers import (
    AccountCreationSerializer,
    AccountDeletionSerializer,
    AccountInformationSerializer,
    ForgotPasswordSerializer,
    PasswordResetConfirmSerializer,
    PasswordChangeSerializer,
)

logger = logging.getLogger(__name__)


@api_view(['POST'])
@permission_classes([AllowAny])
def create_account(request):
    serializer = AccountCreationSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    user = serializer.save()
    return Response(AccountInformationSerializer(user).data, status=201)


@api_view(['POST'])
@permission_classes([AllowAny])
def forgot_password(request):
    serializer = ForgotPasswordSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    send_password_reset_email(request, serializer.validated_data['email'])
    return Response({
        'detail': 'If an account exists for that email, password reset instructions have been sent.',
    })


@api_view(['POST'])
@permission_classes([AllowAny])
def confirm_password_reset(request):
    serializer = PasswordResetConfirmSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    with transaction.atomic():
        reset_token, invalid_reason = get_valid_password_reset_token(
            serializer.validated_data['uidb64'],
            serializer.validated_data['token'],
            lock=True,
        )
        if reset_token is None:
            logger.warning('API password reset rejected (%s).', invalid_reason)
            raise ValidationError({
                'token': 'This password reset link is invalid or has expired.',
            })

        user = reset_token.user
        user.set_password(serializer.validated_data['new_password'])
        user.save(update_fields=['password'])
        PasswordResetToken.objects.filter(
            user=user,
            used_at__isnull=True,
        ).update(used_at=timezone.now())

    return Response({'detail': 'Password reset successfully.'})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def change_password(request):
    serializer = PasswordChangeSerializer(
        data=request.data,
        context={'user': request.user},
    )
    serializer.is_valid(raise_exception=True)
    user = request.user
    user.set_password(serializer.validated_data['new_password'])
    user.save(update_fields=['password'])
    if not isinstance(request.auth, Token):
        update_session_auth_hash(request._request, user)
    return Response({'detail': 'Password changed successfully.'})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def log_out(request):
    if isinstance(request.auth, Token):
        request.auth.delete()
    else:
        logout(request)
    return Response(status=204)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@permission_classes([IsAuthenticated])
def change_account_information(request):
    if request.method == 'DELETE':
        serializer = AccountDeletionSerializer(
            data=request.data,
            context={'user': request.user},
        )
        serializer.is_valid(raise_exception=True)
        user = request.user
        if not isinstance(request.auth, Token):
            logout(request)
        delete_user_account(user)
        return Response(status=204)

    if request.method == 'GET':
        return Response(AccountInformationSerializer(request.user).data)

    serializer = AccountInformationSerializer(
        request.user,
        data=request.data,
        partial=request.method == 'PATCH',
    )
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data)
