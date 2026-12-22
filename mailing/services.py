import smtplib
from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone
from .models import Mailing, MailingAttempt, Client
from django.core.cache import cache


def send_mailing(mailing: Mailing) -> tuple[bool, str]:
    """
    Запускает отправку писем для переданной рассылки.
    Возвращает кортеж (успех: bool, сообщение_для_пользователя: str).
    """
    now = timezone.now()

    # 1. Проверка временного окна
    if not (mailing.start_time <= now <= mailing.end_time):
        return False, 'Ошибка: текущее время не входит в период активности рассылки.'

    # 2. Обновление статуса рассылки при необходимости
    if mailing.status != Mailing.STATUS_STARTED:
        mailing.status = Mailing.STATUS_STARTED
        mailing.save(update_fields=['status'])

    recipients = mailing.recipients.all()
    if not recipients.exists():
        return False, 'Ошибка: у рассылки нет получателей.'

    attempts_to_create = []

    # 3. Отправка писем каждому клиенту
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

    # 4. Массовое сохранение попыток (batch)
    MailingAttempt.objects.bulk_create(attempts_to_create)

    return True, f'Рассылка выполнена. Обработано получателей: {len(attempts_to_create)}.'


def get_cached_clients():
    if not settings.CACHE_ENABLED:
        return Client.objects.all()

    key = 'clients_list'
    clients = cache.get(key)
    if clients is None:
        clients = Client.objects.all()
        cache.set(key, clients, 60 * 15)  # кеш на 15 минут
    return clients