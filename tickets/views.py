from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render

from . import permissions
from .forms import AttachmentForm, CommentForm, ProfileForm, TicketForm
from .models import Ticket, TicketHistory


def record_history(ticket, user, field, old, new):
    TicketHistory.objects.create(
        ticket=ticket,
        changed_by=user,
        field=field,
        old_value=str(old),
        new_value=str(new),
    )


@login_required
def ticket_list(request):
    user = request.user
    tickets = Ticket.objects.select_related('author')
    if not permissions.is_moderator(user):
        tickets = tickets.filter(author=user)

    status = request.GET.get('status', '')
    priority = request.GET.get('priority', '')
    service = request.GET.get('service', '')
    query = request.GET.get('q', '').strip()
    mine = request.GET.get('mine', '')

    if status:
        tickets = tickets.filter(status=status)
    if priority:
        tickets = tickets.filter(priority=priority)
    if service:
        tickets = tickets.filter(service=service)
    if query:
        tickets = tickets.filter(title__icontains=query)
    if mine:
        tickets = tickets.filter(author=user)

    profile = getattr(user, 'profile', None)
    per_page = profile.items_per_page if profile else 10
    paginator = Paginator(tickets, per_page)
    page = paginator.get_page(request.GET.get('page'))

    context = {
        'page': page,
        'status': status,
        'priority': priority,
        'service': service,
        'query': query,
        'mine': mine,
        'status_choices': Ticket.STATUS_CHOICES,
        'priority_choices': Ticket.PRIORITY_CHOICES,
        'service_choices': Ticket.SERVICE_CHOICES,
    }
    return render(request, 'tickets/ticket_list.html', context)


@login_required
def ticket_detail(request, pk):
    ticket = get_object_or_404(
        Ticket.objects.select_related('author'), pk=pk
    )
    if not permissions.can_view(request.user, ticket):
        return HttpResponseForbidden('Нет доступа к этой заявке')

    comments = ticket.comments.select_related('author')
    attachments = ticket.attachments.select_related('uploaded_by')
    history = ticket.history.select_related('changed_by')

    context = {
        'ticket': ticket,
        'comments': comments,
        'attachments': attachments,
        'history': history,
        'comment_form': CommentForm(),
        'attachment_form': AttachmentForm(),
        'status_choices': Ticket.STATUS_CHOICES,
        'can_edit': permissions.can_edit(request.user, ticket),
        'can_change_status': permissions.can_change_status(request.user, ticket),
        'can_delete': permissions.can_delete(request.user, ticket),
    }
    return render(request, 'tickets/ticket_detail.html', context)


@login_required
def ticket_create(request):
    if request.method == 'POST':
        form = TicketForm(request.POST)
        if form.is_valid():
            ticket = form.save(commit=False)
            ticket.author = request.user
            ticket.save()
            messages.success(request, 'Заявка создана')
            return redirect('ticket_detail', pk=ticket.pk)
    else:
        form = TicketForm()
    return render(request, 'tickets/ticket_form.html', {'form': form, 'title': 'Новая заявка'})


@login_required
def ticket_edit(request, pk):
    ticket = get_object_or_404(Ticket, pk=pk)
    if not permissions.can_edit(request.user, ticket):
        return HttpResponseForbidden('Редактирование недоступно')

    if request.method == 'POST':
        form = TicketForm(request.POST, instance=ticket)
        if form.is_valid():
            for field in form.changed_data:
                record_history(
                    ticket, request.user, field,
                    form.initial.get(field, ''), form.cleaned_data[field],
                )
            form.save()
            messages.success(request, 'Заявка обновлена')
            return redirect('ticket_detail', pk=ticket.pk)
    else:
        form = TicketForm(instance=ticket)
    return render(request, 'tickets/ticket_form.html', {'form': form, 'title': f'Заявка #{ticket.pk}'})


@login_required
def change_status(request, pk):
    ticket = get_object_or_404(Ticket, pk=pk)
    if not permissions.can_change_status(request.user, ticket):
        return HttpResponseForbidden('Смена статуса недоступна')
    if request.method == 'POST':
        new_status = request.POST.get('status')
        valid = dict(Ticket.STATUS_CHOICES)
        if new_status in valid and new_status != ticket.status:
            record_history(ticket, request.user, 'status', ticket.get_status_display(), valid[new_status])
            ticket.status = new_status
            ticket.save()
            messages.success(request, 'Статус изменён')
    return redirect('ticket_detail', pk=ticket.pk)


@login_required
def add_comment(request, pk):
    ticket = get_object_or_404(Ticket, pk=pk)
    if not permissions.can_comment(request.user, ticket):
        return HttpResponseForbidden('Комментирование недоступно')
    if request.method == 'POST':
        form = CommentForm(request.POST)
        if form.is_valid():
            comment = form.save(commit=False)
            comment.ticket = ticket
            comment.author = request.user
            comment.save()
            messages.success(request, 'Комментарий добавлен')
    return redirect('ticket_detail', pk=ticket.pk)


@login_required
def upload_attachment(request, pk):
    ticket = get_object_or_404(Ticket, pk=pk)
    if not permissions.can_comment(request.user, ticket):
        return HttpResponseForbidden('Загрузка недоступна')
    if request.method == 'POST':
        form = AttachmentForm(request.POST, request.FILES)
        if form.is_valid():
            attachment = form.save(commit=False)
            attachment.ticket = ticket
            attachment.uploaded_by = request.user
            attachment.save()
            messages.success(request, 'Файл загружен')
    return redirect('ticket_detail', pk=ticket.pk)


@login_required
def ticket_delete(request, pk):
    ticket = get_object_or_404(Ticket, pk=pk)
    if not permissions.can_delete(request.user, ticket):
        return HttpResponseForbidden('Удаление недоступно')
    if request.method == 'POST':
        ticket.delete()
        messages.success(request, 'Заявка удалена')
        return redirect('ticket_list')
    return render(request, 'tickets/ticket_confirm_delete.html', {'ticket': ticket})


@login_required
def moderator_panel(request):
    if not permissions.is_moderator(request.user):
        return HttpResponseForbidden('Доступно только модераторам')
    tickets = Ticket.objects.select_related('author').filter(status__in=[Ticket.NEW, Ticket.IN_PROGRESS])
    status = request.GET.get('status', '')
    if status:
        tickets = tickets.filter(status=status)
    context = {
        'tickets': tickets,
        'status': status,
        'status_choices': Ticket.STATUS_CHOICES,
        'open_count': tickets.count(),
    }
    return render(request, 'tickets/moderator_panel.html', context)


@login_required
def audit_log(request):
    if not permissions.is_admin(request.user):
        return HttpResponseForbidden('Доступно только администраторам')
    from .models import AuditLog
    entries = AuditLog.objects.select_related('user')
    paginator = Paginator(entries, 30)
    page = paginator.get_page(request.GET.get('page'))
    return render(request, 'tickets/audit_log.html', {'page': page})


@login_required
def settings_view(request):
    profile = request.user.profile
    if request.method == 'POST':
        form = ProfileForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, 'Настройки сохранены')
            return redirect('settings')
    else:
        form = ProfileForm(instance=profile)
    return render(request, 'tickets/settings.html', {'form': form, 'profile': profile})
