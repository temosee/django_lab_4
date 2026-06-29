from datetime import date

from django import template

from tickets.models import Ticket

register = template.Library()


@register.filter
def pluralize_ru(number, forms):
    parts = [p.strip() for p in forms.split(',')]
    if len(parts) != 3:
        return forms
    one, few, many = parts
    try:
        n = abs(int(number))
    except (TypeError, ValueError):
        return forms
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


@register.filter
def status_class(status):
    mapping = {
        Ticket.NEW: 'new',
        Ticket.IN_PROGRESS: 'progress',
        Ticket.RESOLVED: 'resolved',
        Ticket.REJECTED: 'rejected',
        Ticket.CLOSED: 'closed',
    }
    return mapping.get(status, 'new')


@register.filter
def priority_class(priority):
    return {'low': 'low', 'normal': 'normal', 'high': 'high'}.get(priority, 'normal')


@register.simple_tag
def current_year():
    return date.today().year


@register.simple_tag
def open_tickets():
    return Ticket.objects.filter(status__in=[Ticket.NEW, Ticket.IN_PROGRESS]).count()
