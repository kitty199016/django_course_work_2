from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views.generic import TemplateView
from .models import Client, Mailing
from .services import send_mailing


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
        return context


def trigger_mailing_view(request, pk):
    """Контроллер для запуска рассылки по кнопке из интерфейса."""
    mailing = get_object_or_404(Mailing, pk=pk)
    success, msg = send_mailing(mailing)

    if success:
        messages.success(request, msg)
    else:
        messages.error(request, msg)

    return redirect('mailing:mailing_detail', pk=pk)
