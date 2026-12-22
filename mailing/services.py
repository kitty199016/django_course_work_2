import smtplib
from django.conf import settings
from django.core.cache import cache
from django.core.mail import send_mail
from django.utils import timezone
from .models import Client, Mailing, MailingAttempt


def get_cached_clients(user):
    """Возвращает кешированный список клиентов с учетом прав доступа."""
    if not settings.CACHE_ENABLED:
        if user.groups.filter(name='Managers').exists() or user.is_superuser:
            return Client.objects.all()
        return Client.objects.filter(owner=user)

    key = f'clients_list_{user.pk}'
    clients = cache.get(key)
    if clients is None:
        if user.groups.filter(name='Managers').exists() or user.is_superuser:
            clients = list(Client.objects.all())
        else:
            clients = list(Client.objects.filter(owner=user))
        cache.set(key, clients, 60 * 15)  # 15 минут
    return clients


def send_mailing(mailing: Mailing) -> tuple[bool, str]:
    """Ручной запуск рассылки с проверкой времени и записью попыток через batch."""
    now = timezone.now()

    if not (mailing.start_time <= now <= mailing.end_time):
        return False, 'Ошибка: текущее время не входит в период активности рассылки.'

    if mailing.status != Mailing.STATUS_STARTED:
        mailing.status = Mailing.STATUS_STARTED
        mailing.save(update_fields=['status'])

    recipients = mailing.recipients.all()
    if not recipients.exists():
        return False, 'Ошибка: у рассылки нет получателей.'

    attempts_to_create = []

    for client in recipients:
        try:
            send_mail(
                subject=mailing.message.subject,
                message=mailing.message.body,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[client.email],
                fail_silently=False,
            )
            attempts_to_create.append(
                MailingAttempt(
                    status=MailingAttempt.STATUS_SUCCESS,
                    server_response='Письмо успешно отправлено',
                    mailing=mailing,
                )
            )
        except (smtplib.SMTPException, Exception) as e:
            attempts_to_create.append(
                MailingAttempt(
                    status=MailingAttempt.STATUS_FAILED,
                    server_response=str(e),
                    mailing=mailing,
                )
            )

    MailingAttempt.objects.bulk_create(attempts_to_create)
    return True, f'Рассылка выполнена. Обработано получателей: {len(attempts_to_create)}.'
