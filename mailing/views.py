from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView, DeleteView, DetailView, ListView, TemplateView, UpdateView

from .forms import ClientForm, MailingForm, MessageForm
from .models import Client, Mailing, MailingAttempt, Message
from .services import get_cached_clients, send_mailing


class OwnerRequiredMixin:
    """Запрещает редактирование и удаление чужих объектов."""
    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        if obj.owner != self.request.user and not self.request.user.is_superuser:
            raise PermissionDenied('Вы не можете изменять или удалять чужие данные.')
        return obj


class OwnerOrManagerMixin:
    """Разрешает просмотр объекта только владельцу или менеджеру."""
    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        user = self.request.user
        is_manager = user.groups.filter(name='Managers').exists()
        if obj.owner != user and not is_manager and not user.is_superuser:
            raise PermissionDenied('У вас нет доступа к просмотру этого объекта.')
        return obj


class HomeView(TemplateView):
    template_name = 'mailing/home.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        now = timezone.now()

        context['total_mailings'] = Mailing.objects.count()
        context['active_mailings'] = Mailing.objects.filter(
            status=Mailing.STATUS_STARTED,
            start_time__lte=now,
            end_time__gte=now
        ).count()
        context['unique_clients'] = Client.objects.distinct().count()

        if self.request.user.is_authenticated:
            user_attempts = MailingAttempt.objects.filter(mailing__owner=self.request.user)
            context['successful_attempts'] = user_attempts.filter(status=MailingAttempt.STATUS_SUCCESS).count()
            context['failed_attempts'] = user_attempts.filter(status=MailingAttempt.STATUS_FAILED).count()

        return context


# --- РАССЫЛКИ ---

class MailingListView(LoginRequiredMixin, ListView):
    model = Mailing

    def get_queryset(self):
        user = self.request.user
        if user.groups.filter(name='Managers').exists() or user.is_superuser:
            return Mailing.objects.all()
        return Mailing.objects.filter(owner=user)


class MailingDetailView(LoginRequiredMixin, OwnerOrManagerMixin, DetailView):
    model = Mailing


class MailingCreateView(LoginRequiredMixin, CreateView):
    model = Mailing
    form_class = MailingForm
    success_url = reverse_lazy('mailing:mailing_list')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def form_valid(self, form):
        obj = form.save(commit=False)
        obj.owner = self.request.user
        obj.save()
        form.save_m2m()
        return super().form_valid(form)


class MailingUpdateView(LoginRequiredMixin, OwnerRequiredMixin, UpdateView):
    model = Mailing
    form_class = MailingForm
    success_url = reverse_lazy('mailing:mailing_list')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs


class MailingDeleteView(LoginRequiredMixin, OwnerRequiredMixin, DeleteView):
    model = Mailing
    success_url = reverse_lazy('mailing:mailing_list')


@login_required
def trigger_mailing_view(request, pk):
    mailing = get_object_or_404(Mailing, pk=pk)
    if mailing.owner != request.user and not request.user.is_superuser:
        raise PermissionDenied('Запускать рассылку может только её владелец.')

    success, msg = send_mailing(mailing)
    if success:
        messages.success(request, msg)
    else:
        messages.error(request, msg)

    return redirect('mailing:mailing_detail', pk=pk)


@permission_required('mailing.can_disable_mailing')
def toggle_mailing_status(request, pk):
    mailing = get_object_or_404(Mailing, pk=pk)
    mailing.status = Mailing.STATUS_COMPLETED
    mailing.save(update_fields=['status'])
    messages.info(request, f'Рассылка #{mailing.pk} отключена менеджером.')
    return redirect('mailing:mailing_list')


# --- КЛИЕНТЫ ---

class ClientListView(LoginRequiredMixin, ListView):
    model = Client

    def get_queryset(self):
        return get_cached_clients(self.request.user)


class ClientCreateView(LoginRequiredMixin, CreateView):
    model = Client
    form_class = ClientForm
    success_url = reverse_lazy('mailing:client_list')

    def form_valid(self, form):
        obj = form.save(commit=False)
        obj.owner = self.request.user
        obj.save()
        cache.delete(f'clients_list_{self.request.user.pk}')
        return super().form_valid(form)


class ClientUpdateView(LoginRequiredMixin, OwnerRequiredMixin, UpdateView):
    model = Client
    form_class = ClientForm
    success_url = reverse_lazy('mailing:client_list')

    def form_valid(self, form):
        cache.delete(f'clients_list_{self.request.user.pk}')
        return super().form_valid(form)


class ClientDeleteView(LoginRequiredMixin, OwnerRequiredMixin, DeleteView):
    model = Client
    success_url = reverse_lazy('mailing:client_list')

    def form_valid(self, form):
        cache.delete(f'clients_list_{self.request.user.pk}')
        return super().form_valid(form)


# --- СООБЩЕНИЯ ---

class MessageListView(LoginRequiredMixin, ListView):
    model = Message

    def get_queryset(self):
        user = self.request.user
        if user.groups.filter(name='Managers').exists() or user.is_superuser:
            return Message.objects.all()
        return Message.objects.filter(owner=user)


class MessageCreateView(LoginRequiredMixin, CreateView):
    model = Message
    form_class = MessageForm
    success_url = reverse_lazy('mailing:message_list')

    def form_valid(self, form):
        obj = form.save(commit=False)
        obj.owner = self.request.user
        obj.save()
        return super().form_valid(form)


class MessageUpdateView(LoginRequiredMixin, OwnerRequiredMixin, UpdateView):
    model = Message
    form_class = MessageForm
    success_url = reverse_lazy('mailing:message_list')


class MessageDeleteView(LoginRequiredMixin, OwnerRequiredMixin, DeleteView):
    model = Message
    success_url = reverse_lazy('mailing:message_list')


# --- ПОПЫТКИ РАССЫЛОК ---

class MailingAttemptListView(LoginRequiredMixin, ListView):
    model = MailingAttempt
    template_name = 'mailing/attempt_list.html'

    def get_queryset(self):
        user = self.request.user
        if user.groups.filter(name='Managers').exists() or user.is_superuser:
            return MailingAttempt.objects.all().order_by('-attempt_time')
        return MailingAttempt.objects.filter(mailing__owner=user).order_by('-attempt_time')
