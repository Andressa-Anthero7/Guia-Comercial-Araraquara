"""Daily reminders, once per invoice/due date/stage; never generate payment links."""
from datetime import timedelta
from django.utils import timezone
from .email_queue import enqueue
from .email_service import format_brl, portal_url
from .models import Invoice


def queue_reminders(today=None):
    today = today or timezone.localdate()
    count = 0
    for offset, label in [(3, 'Sua fatura vence em três dias'), (0, 'Sua fatura vence hoje'), (-3, 'Lembrete de fatura em atraso')]:
        due = today + timedelta(days=offset)
        for invoice in Invoice.objects.filter(status__in=['open', 'overdue'], due_date=due).select_related('subscription__advertiser'):
            advertiser = invoice.subscription.advertiser
            message = enqueue('invoice_reminder', advertiser.billing_email or advertiser.email, label, [
                f'Fatura #{invoice.pk}. Valor: {format_brl(invoice.total)}. Vencimento: {due:%d/%m/%Y}.',
                {3: 'O vencimento desta fatura está previsto para daqui a três dias. Acesse a área Financeiro para consultar os detalhes.',
                 0: 'O vencimento desta fatura é hoje. Consulte os detalhes na área Financeiro.',
                 -3: 'Até o momento, esta fatura consta em aberto no sistema e venceu há três dias. Acesse a área Financeiro para acompanhar a situação.'}[offset],
                'Se você já realizou o pagamento, procure o atendimento pelo site para conferir o registro antes de pagar novamente.',
            ], url=portal_url('/area-do-anunciante/financeiro'),
                key=f'invoice-reminder:{invoice.pk}:{due}:{offset}',
                guard={'model': 'Invoice', 'filters': {'pk': invoice.pk, 'status__in': ['open', 'overdue'],
                    'due_date': due.isoformat(), 'amount': str(invoice.amount),
                    'discount': str(invoice.discount), 'late_fee': str(invoice.late_fee)}})
            if message:
                # A reminder queued yesterday should not claim "today" after a long outage.
                deadline = timezone.now() + timedelta(hours=12)
                if message.expires_at > deadline:
                    message.expires_at = deadline
                    message.save(update_fields=['expires_at'])
                count += 1
    return count
