import secrets
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import permission_required
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.core.mail import send_mail
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, ListView

from .forms import UserRegisterForm
from .models import User


class RegisterView(CreateView):
    model = User
    form_class = UserRegisterForm
    template_name = 'users/register.html'
    success_url = reverse_lazy('users:login')

    def form_valid(self, form):
        user = form.save()
        user.is_active = False
        token = secrets.token_hex(16)
        user.token = token
        user.save()

        host = self.request.get_host()
        url = f'http://{host}{reverse("users:email_confirm", args=[token])}'
        send_mail(
            subject='Подтверждение регистрации',
            message=f'Перейдите по ссылке для активации аккаунта: {url}',
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
        )
        messages.info(self.request, 'Письмо с подтверждением отправлено на ваш email.')
        return super().form_valid(form)


def email_verification(request, token):
    user = get_object_or_404(User, token=token)
    user.is_active = True
    user.token = None
    user.save()
    messages.success(request, 'Email успешно подтверждён! Теперь вы можете войти.')
    return redirect('users:login')


class UserListView(PermissionRequiredMixin, ListView):
    model = User
    template_name = 'users/user_list.html'
    permission_required = 'users.view_user'


@permission_required('users.can_block_user')
def toggle_user_block(request, pk):
    user_to_block = get_object_or_404(User, pk=pk)
    if not user_to_block.is_superuser:
        user_to_block.is_active = not user_to_block.is_active
        user_to_block.save(update_fields=['is_active'])
        status_text = 'разблокирован' if user_to_block.is_active else 'заблокирован'
        messages.info(request, f'Пользователь {user_to_block.email} {status_text}.')
    return redirect('users:user_list')
