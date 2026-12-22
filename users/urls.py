from django.contrib.auth.views import (
    LoginView, LogoutView,
    PasswordResetCompleteView, PasswordResetConfirmView,
    PasswordResetDoneView, PasswordResetView,
)
from django.urls import path, reverse_lazy
from .apps import UsersConfig
from .forms import CustomPasswordResetForm, CustomSetPasswordForm, UserLoginForm
from .views import RegisterView, UserListView, email_verification, toggle_user_block

app_name = UsersConfig.name

urlpatterns = [
    # Вход и выход
    path('login/', LoginView.as_view(
        template_name='users/login.html',
        authentication_form=UserLoginForm
    ), name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),

    # Регистрация и подтверждение email
    path('register/', RegisterView.as_view(), name='register'),
    path('email-confirm/<str:token>/', email_verification, name='email_confirm'),

    # Управление пользователями (для менеджера)
    path('list/', UserListView.as_view(), name='user_list'),
    path('<int:pk>/toggle-block/', toggle_user_block, name='toggle_block'),

    # Восстановление пароля (4 этапа)
    path('password-reset/', PasswordResetView.as_view(
        template_name='users/password_reset_form.html',
        form_class=CustomPasswordResetForm,
        email_template_name='users/password_reset_email.html',
        success_url=reverse_lazy('users:password_reset_done')
    ), name='password_reset'),

    path('password-reset/done/', PasswordResetDoneView.as_view(
        template_name='users/password_reset_done.html'
    ), name='password_reset_done'),

    path('password-reset/<uidb64>/<token>/', PasswordResetConfirmView.as_view(
        template_name='users/password_reset_confirm.html',
        form_class=CustomSetPasswordForm,
        success_url=reverse_lazy('users:password_reset_complete')
    ), name='password_reset_confirm'),

    path('password-reset/complete/', PasswordResetCompleteView.as_view(
        template_name='users/password_reset_complete.html'
    ), name='password_reset_complete'),
]
