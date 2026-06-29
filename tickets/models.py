from datetime import timedelta

from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone


class Profile(models.Model):
    USER = 'user'
    MODERATOR = 'moderator'
    ADMIN = 'admin'
    ROLE_CHOICES = [
        (USER, 'Пользователь'),
        (MODERATOR, 'Модератор'),
        (ADMIN, 'Администратор'),
    ]

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='profile',
        verbose_name='Пользователь',
    )
    role = models.CharField('Роль', max_length=20, choices=ROLE_CHOICES, default=USER)
    items_per_page = models.PositiveIntegerField('Заявок на странице', default=10)
    email_notify = models.BooleanField('Уведомления на почту', default=True)
    created_at = models.DateTimeField('Создан', auto_now_add=True)

    class Meta:
        verbose_name = 'Профиль'
        verbose_name_plural = 'Профили'
        ordering = ['user__username']

    def __str__(self):
        return f'{self.user.username} — {self.get_role_display()}'

    def is_moderator(self):
        return self.role in (self.MODERATOR, self.ADMIN)

    def is_admin(self):
        return self.role == self.ADMIN


class Ticket(models.Model):
    IT = 'it'
    HR = 'hr'
    ACCESS = 'access'
    HARDWARE = 'hardware'
    OTHER = 'other'
    SERVICE_CHOICES = [
        (IT, 'IT-поддержка'),
        (HR, 'Кадры'),
        (ACCESS, 'Доступы'),
        (HARDWARE, 'Оборудование'),
        (OTHER, 'Прочее'),
    ]

    NEW = 'new'
    IN_PROGRESS = 'in_progress'
    RESOLVED = 'resolved'
    REJECTED = 'rejected'
    CLOSED = 'closed'
    STATUS_CHOICES = [
        (NEW, 'Новая'),
        (IN_PROGRESS, 'В работе'),
        (RESOLVED, 'Решена'),
        (REJECTED, 'Отклонена'),
        (CLOSED, 'Закрыта'),
    ]

    LOW = 'low'
    NORMAL = 'normal'
    HIGH = 'high'
    PRIORITY_CHOICES = [
        (LOW, 'Низкий'),
        (NORMAL, 'Обычный'),
        (HIGH, 'Высокий'),
    ]

    # после этого срока автор уже не может редактировать заявку
    EDIT_WINDOW = timedelta(hours=24)

    title = models.CharField('Тема', max_length=200)
    service = models.CharField('Сервис', max_length=20, choices=SERVICE_CHOICES, default=IT)
    description = models.TextField('Описание')
    author = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='tickets',
        verbose_name='Автор',
    )
    status = models.CharField('Статус', max_length=20, choices=STATUS_CHOICES, default=NEW)
    priority = models.CharField('Приоритет', max_length=20, choices=PRIORITY_CHOICES, default=NORMAL)
    created_at = models.DateTimeField('Создана', auto_now_add=True)
    updated_at = models.DateTimeField('Обновлена', auto_now=True)

    class Meta:
        verbose_name = 'Заявка'
        verbose_name_plural = 'Заявки'
        ordering = ['-created_at']

    def __str__(self):
        return f'Заявка #{self.pk} — {self.title}'

    def is_editable(self):
        if self.status in (self.RESOLVED, self.REJECTED, self.CLOSED):
            return False
        return timezone.now() - self.updated_at <= self.EDIT_WINDOW

    def is_open(self):
        return self.status in (self.NEW, self.IN_PROGRESS)

    def comment_count(self):
        return self.comments.count()


class Attachment(models.Model):
    ticket = models.ForeignKey(
        Ticket,
        on_delete=models.CASCADE,
        related_name='attachments',
        verbose_name='Заявка',
    )
    file = models.FileField('Файл', upload_to='attachments/%Y/%m')
    uploaded_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name='attachments',
        verbose_name='Загрузил',
    )
    uploaded_at = models.DateTimeField('Загружен', auto_now_add=True)

    class Meta:
        verbose_name = 'Вложение'
        verbose_name_plural = 'Вложения'
        ordering = ['-uploaded_at']

    def __str__(self):
        return self.file.name


class Comment(models.Model):
    ticket = models.ForeignKey(
        Ticket,
        on_delete=models.CASCADE,
        related_name='comments',
        verbose_name='Заявка',
    )
    author = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='comments',
        verbose_name='Автор',
    )
    text = models.TextField('Текст')
    created_at = models.DateTimeField('Создан', auto_now_add=True)

    class Meta:
        verbose_name = 'Комментарий'
        verbose_name_plural = 'Комментарии'
        ordering = ['created_at']

    def __str__(self):
        return f'Комментарий к заявке #{self.ticket_id}'


class TicketHistory(models.Model):
    ticket = models.ForeignKey(
        Ticket,
        on_delete=models.CASCADE,
        related_name='history',
        verbose_name='Заявка',
    )
    changed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name='changes',
        verbose_name='Кто изменил',
    )
    field = models.CharField('Поле', max_length=50)
    old_value = models.CharField('Старое значение', max_length=255, blank=True)
    new_value = models.CharField('Новое значение', max_length=255, blank=True)
    changed_at = models.DateTimeField('Когда', auto_now_add=True)

    class Meta:
        verbose_name = 'Изменение заявки'
        verbose_name_plural = 'История изменений'
        ordering = ['-changed_at']

    def __str__(self):
        return f'{self.field}: {self.old_value} → {self.new_value}'


class AuditLog(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='audit_entries',
        verbose_name='Пользователь',
    )
    request_id = models.CharField('ID запроса', max_length=36)
    ip = models.GenericIPAddressField('IP', null=True, blank=True)
    user_agent = models.CharField('User-Agent', max_length=300, blank=True)
    method = models.CharField('Метод', max_length=10)
    path = models.CharField('Путь', max_length=255)
    status_code = models.PositiveIntegerField('Код ответа')
    created_at = models.DateTimeField('Время', auto_now_add=True)

    class Meta:
        verbose_name = 'Запись аудита'
        verbose_name_plural = 'Журнал аудита'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.method} {self.path} — {self.status_code}'
