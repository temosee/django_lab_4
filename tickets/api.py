import json

from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from . import permissions
from .models import AuditLog, Comment, Ticket
from .views import record_history


def login_required_json(view):
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({'detail': 'Требуется авторизация'}, status=401)
        return view(request, *args, **kwargs)
    return wrapper


def ticket_to_dict(ticket):
    return {
        'id': ticket.id,
        'title': ticket.title,
        'service': ticket.service,
        'description': ticket.description,
        'status': ticket.status,
        'priority': ticket.priority,
        'author': ticket.author.username,
        'created_at': ticket.created_at.isoformat(),
        'updated_at': ticket.updated_at.isoformat(),
    }


def comment_to_dict(comment):
    return {
        'id': comment.id,
        'author': comment.author.username,
        'text': comment.text,
        'created_at': comment.created_at.isoformat(),
    }


def parse_body(request):
    try:
        return json.loads(request.body or '{}')
    except json.JSONDecodeError:
        return None


@csrf_exempt
@login_required_json
@require_http_methods(['GET', 'POST'])
def tickets_collection(request):
    if request.method == 'GET':
        qs = Ticket.objects.select_related('author')
        if not permissions.is_moderator(request.user):
            qs = qs.filter(author=request.user)
        status = request.GET.get('status')
        if status:
            qs = qs.filter(status=status)
        return JsonResponse({'results': [ticket_to_dict(t) for t in qs]})

    data = parse_body(request)
    if data is None:
        return JsonResponse({'detail': 'Некорректный JSON'}, status=400)
    title = (data.get('title') or '').strip()
    description = (data.get('description') or '').strip()
    if not title or not description:
        return JsonResponse({'detail': 'Поля title и description обязательны'}, status=400)
    ticket = Ticket.objects.create(
        title=title,
        description=description,
        service=data.get('service', Ticket.IT),
        priority=data.get('priority', Ticket.NORMAL),
        author=request.user,
    )
    return JsonResponse(ticket_to_dict(ticket), status=201)


@csrf_exempt
@login_required_json
@require_http_methods(['GET', 'PATCH', 'DELETE'])
def ticket_item(request, pk):
    ticket = get_object_or_404(Ticket.objects.select_related('author'), pk=pk)

    if request.method == 'GET':
        if not permissions.can_view(request.user, ticket):
            return JsonResponse({'detail': 'Нет доступа'}, status=403)
        return JsonResponse(ticket_to_dict(ticket))

    if request.method == 'DELETE':
        if not permissions.can_delete(request.user, ticket):
            return JsonResponse({'detail': 'Удаление недоступно'}, status=403)
        ticket.delete()
        return JsonResponse({'detail': 'Удалено'})

    data = parse_body(request)
    if data is None:
        return JsonResponse({'detail': 'Некорректный JSON'}, status=400)

    new_status = data.get('status')
    if new_status and new_status != ticket.status:
        if not permissions.can_change_status(request.user, ticket):
            return JsonResponse({'detail': 'Смена статуса недоступна'}, status=403)
        valid = dict(Ticket.STATUS_CHOICES)
        if new_status not in valid:
            return JsonResponse({'detail': 'Неизвестный статус'}, status=400)
        record_history(ticket, request.user, 'status', ticket.get_status_display(), valid[new_status])
        ticket.status = new_status

    for field in ('title', 'description', 'priority', 'service'):
        if field in data:
            if not permissions.can_edit(request.user, ticket):
                return JsonResponse({'detail': 'Редактирование недоступно'}, status=403)
            setattr(ticket, field, data[field])

    ticket.save()
    return JsonResponse(ticket_to_dict(ticket))


@csrf_exempt
@login_required_json
@require_http_methods(['GET', 'POST'])
def ticket_comments(request, pk):
    ticket = get_object_or_404(Ticket, pk=pk)
    if not permissions.can_view(request.user, ticket):
        return JsonResponse({'detail': 'Нет доступа'}, status=403)

    if request.method == 'GET':
        comments = ticket.comments.select_related('author')
        return JsonResponse({'results': [comment_to_dict(c) for c in comments]})

    data = parse_body(request)
    if data is None:
        return JsonResponse({'detail': 'Некорректный JSON'}, status=400)
    text = (data.get('text') or '').strip()
    if not text:
        return JsonResponse({'detail': 'Поле text обязательно'}, status=400)
    comment = Comment.objects.create(ticket=ticket, author=request.user, text=text)
    return JsonResponse(comment_to_dict(comment), status=201)


@login_required_json
@require_http_methods(['GET'])
def audit_collection(request):
    if not permissions.is_admin(request.user):
        return JsonResponse({'detail': 'Только для администраторов'}, status=403)
    entries = AuditLog.objects.select_related('user')[:100]
    results = [
        {
            'id': e.id,
            'user': e.user.username if e.user else None,
            'request_id': e.request_id,
            'ip': e.ip,
            'method': e.method,
            'path': e.path,
            'status_code': e.status_code,
            'created_at': e.created_at.isoformat(),
        }
        for e in entries
    ]
    return JsonResponse({'results': results})
