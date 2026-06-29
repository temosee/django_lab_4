from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from tickets.models import Comment, Profile, Ticket, TicketHistory

USERS = [
    ('admin', 'admin12345', Profile.ADMIN),
    ('moderator', 'moder12345', Profile.MODERATOR),
    ('ivanov', 'user12345', Profile.USER),
    ('petrova', 'user12345', Profile.USER),
]

TICKETS = [
    ('ivanov', 'Не открывается корпоративная почта', Ticket.IT, Ticket.HIGH, Ticket.NEW,
     'После смены пароля не могу зайти в почтовый клиент, выдаёт ошибку авторизации.'),
    ('ivanov', 'Запрос доступа к 1С', Ticket.ACCESS, Ticket.NORMAL, Ticket.IN_PROGRESS,
     'Нужен доступ к модулю склада в 1С для нового сотрудника.'),
    ('petrova', 'Замена монитора', Ticket.HARDWARE, Ticket.LOW, Ticket.RESOLVED,
     'Монитор мерцает, прошу заменить на рабочем месте 214.'),
    ('petrova', 'Справка 2-НДФЛ', Ticket.HR, Ticket.NORMAL, Ticket.NEW,
     'Прошу подготовить справку о доходах за прошлый год.'),
]


class Command(BaseCommand):
    help = 'Создаёт демо-данные: пользователей всех ролей и примеры заявок'

    def handle(self, *args, **options):
        users = {}
        for username, password, role in USERS:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={'email': f'{username}@example.com'},
            )
            if created:
                user.set_password(password)
                if role == Profile.ADMIN:
                    user.is_staff = True
                    user.is_superuser = True
                user.save()
            profile = user.profile
            profile.role = role
            profile.save()
            users[username] = user

        moderator = users['moderator']
        for author, title, service, priority, status, description in TICKETS:
            ticket, created = Ticket.objects.get_or_create(
                title=title,
                author=users[author],
                defaults={
                    'service': service,
                    'priority': priority,
                    'status': status,
                    'description': description,
                },
            )
            if created:
                Comment.objects.create(
                    ticket=ticket,
                    author=moderator,
                    text='Заявка принята в работу, ожидайте ответа.',
                )
                if status != Ticket.NEW:
                    TicketHistory.objects.create(
                        ticket=ticket,
                        changed_by=moderator,
                        field='status',
                        old_value='Новая',
                        new_value=ticket.get_status_display(),
                    )

        self.stdout.write(self.style.SUCCESS('Демо-данные готовы. Учётные записи:'))
        for username, password, role in USERS:
            self.stdout.write(f'  {username} / {password} ({dict(Profile.ROLE_CHOICES)[role]})')
