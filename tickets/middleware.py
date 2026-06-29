import logging
import threading
import uuid

from django.conf import settings
from django.core.cache import cache
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect
from django.utils import timezone

logger = logging.getLogger('tickets')

_local = threading.local()


def get_current_user():
    return getattr(_local, 'user', None)


def get_current_request_id():
    return getattr(_local, 'request_id', '-')


class RequestIDLogFilter(logging.Filter):
    def filter(self, record):
        record.request_id = get_current_request_id()
        return True


class RequestIDMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request_id = request.headers.get('X-Request-ID') or uuid.uuid4().hex
        request.request_id = request_id
        _local.request_id = request_id
        response = self.get_response(request)
        response['X-Request-ID'] = request_id
        return response


class CurrentUserMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, 'user', None)
        _local.user = user if user and user.is_authenticated else None
        request.profile = self._profile(user)
        try:
            return self.get_response(request)
        finally:
            _local.user = None

    def _profile(self, user):
        if user and user.is_authenticated:
            return getattr(user, 'profile', None)
        return None


class RateLimitMiddleware:
    # ограничиваем частоту записи через API и попытки входа
    limited_prefixes = ('/api/', '/login/')

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method == 'POST' and self._is_limited(request.path):
            ip = client_ip(request)
            key = f'rl:{ip}:{request.path}'
            count = cache.get(key, 0) + 1
            cache.set(key, count, settings.RATE_LIMIT_WINDOW)
            if count > settings.RATE_LIMIT_REQUESTS:
                logger.warning('rate limit hit %s %s', ip, request.path)
                return self._too_many(request)
        return self.get_response(request)

    def _is_limited(self, path):
        return any(path.startswith(p) for p in self.limited_prefixes)

    def _too_many(self, request):
        if request.path.startswith('/api/'):
            return JsonResponse({'detail': 'Слишком много запросов'}, status=429)
        return HttpResponse('Слишком много запросов, попробуйте позже', status=429)


class WorkingHoursMiddleware:
    # опасные операции вне рабочего времени разрешены только администраторам
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if self._is_dangerous(request) and not self._is_admin(request):
            if not self._within_hours():
                logger.warning('blocked off-hours %s %s', request.method, request.path)
                return self._blocked(request)
        return self.get_response(request)

    def _is_dangerous(self, request):
        if request.method == 'DELETE':
            return True
        if request.method == 'POST':
            return '/delete' in request.path or '/status' in request.path
        return False

    def _is_admin(self, request):
        profile = getattr(request, 'profile', None)
        return bool(profile and profile.is_admin())

    def _within_hours(self):
        now = timezone.localtime()
        if now.weekday() not in settings.WORK_DAYS:
            return False
        return settings.WORK_HOURS_START <= now.hour < settings.WORK_HOURS_END

    def _blocked(self, request):
        text = 'Операция доступна только в рабочее время (Пн-Пт, 09:00–18:00)'
        if request.path.startswith('/api/'):
            return JsonResponse({'detail': text}, status=403)
        from django.contrib import messages
        messages.error(request, text)
        return redirect(request.META.get('HTTP_REFERER', 'ticket_list'))


class AuditMiddleware:
    skip_prefixes = ('/static/', '/media/', '/admin/jsi18n')

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if not self._skip(request.path):
            self._write(request, response)
        return response

    def _skip(self, path):
        return any(path.startswith(p) for p in self.skip_prefixes)

    def _write(self, request, response):
        from .models import AuditLog
        user = request.user if getattr(request, 'user', None) and request.user.is_authenticated else None
        try:
            AuditLog.objects.create(
                user=user,
                request_id=getattr(request, 'request_id', ''),
                ip=client_ip(request),
                user_agent=request.META.get('HTTP_USER_AGENT', '')[:300],
                method=request.method,
                path=request.path[:255],
                status_code=response.status_code,
            )
        except Exception:
            logger.exception('audit write failed')


def client_ip(request):
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
    if forwarded:
        return forwarded.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')
