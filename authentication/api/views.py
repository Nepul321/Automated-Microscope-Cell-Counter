from django.contrib.auth import logout
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from ..services import delete_user_account, send_password_reset_email
from .serializers import (
    AccountCreationSerializer,
    AccountDeletionSerializer,
    AccountInformationSerializer,
    ForgotPasswordSerializer,
    PasswordChangeSerializer,
)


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
    return Response({'detail': 'Password changed successfully.'})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def log_out(request):
    if isinstance(request.auth, Token):
        request.auth.delete()
    else:
        logout(request)
    return Response(status=204)


@api_view(['PATCH', 'DELETE'])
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

    serializer = AccountInformationSerializer(
        request.user,
        data=request.data,
        partial=True,
    )
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data)
