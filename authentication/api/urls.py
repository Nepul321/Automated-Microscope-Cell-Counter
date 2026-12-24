from django.urls import path
from django.views.generic.base import RedirectView
from rest_framework.authtoken.views import ObtainAuthToken
from rest_framework.throttling import AnonRateThrottle

from . import views


app_name = 'authentication_api'


class ThrottledObtainAuthToken(ObtainAuthToken):
    throttle_classes = [AnonRateThrottle]

urlpatterns = [
    path('register/', views.create_account, name='register'),
    path('login/', ThrottledObtainAuthToken.as_view(), name='login'),
    path('token/', ThrottledObtainAuthToken.as_view(), name='token'),
    path('logout/', views.log_out, name='logout'),
    path('forgot-password/', views.forgot_password, name='forgot_password'),
    path(
        'reset-password/',
        views.confirm_password_reset,
        name='reset_password',
    ),
    path('change-password/', views.change_password, name='change_password'),
    path('account/', views.change_account_information, name='change_account_information'),
    path(
        'password-reset-confirm/<uidb64>/<token>/',
        RedirectView.as_view(
            pattern_name='account:password_reset_confirm',
            permanent=False,
        ),
        name='legacy_password_reset_confirm',
    ),
]
