from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Profile, Ticket

OPEN_HOURS = dict(WORK_DAYS=(0, 1, 2, 3, 4, 5, 6), WORK_HOURS_START=0, WORK_HOURS_END=24)


@override_settings(**OPEN_HOURS)
class PermissionTests(TestCase):
    def setUp(self):
        self.author = User.objects.create_user('author', password='pass12345')
        self.other = User.objects.create_user('other', password='pass12345')
        self.moder = User.objects.create_user('moder', password='pass12345')
        self.moder.profile.role = Profile.MODERATOR
        self.moder.profile.save()
        self.ticket = Ticket.objects.create(
            title='Тест', description='Описание', author=self.author,
        )

    def test_profile_created_on_user(self):
        self.assertTrue(hasattr(self.author, 'profile'))
        self.assertEqual(self.author.profile.role, Profile.USER)

    def test_author_sees_only_own_tickets(self):
        Ticket.objects.create(title='Чужая', description='x', author=self.other)
        self.client.login(username='author', password='pass12345')
        response = self.client.get(reverse('ticket_list'))
        self.assertContains(response, 'Тест')
        self.assertNotContains(response, 'Чужая')

    def test_moderator_sees_all_tickets(self):
        Ticket.objects.create(title='Чужая', description='x', author=self.other)
        self.client.login(username='moder', password='pass12345')
        response = self.client.get(reverse('ticket_list'))
        self.assertContains(response, 'Тест')
        self.assertContains(response, 'Чужая')

    def test_other_user_cannot_view_ticket(self):
        self.client.login(username='other', password='pass12345')
        response = self.client.get(reverse('ticket_detail', args=[self.ticket.pk]))
        self.assertEqual(response.status_code, 403)

    def test_user_cannot_change_status(self):
        self.client.login(username='author', password='pass12345')
        response = self.client.post(
            reverse('change_status', args=[self.ticket.pk]), {'status': Ticket.RESOLVED}
        )
        self.assertEqual(response.status_code, 403)


class TicketModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('u', password='pass12345')

    def test_new_ticket_is_editable(self):
        ticket = Ticket.objects.create(title='t', description='d', author=self.user)
        self.assertTrue(ticket.is_editable())

    def test_closed_ticket_not_editable(self):
        ticket = Ticket.objects.create(
            title='t', description='d', author=self.user, status=Ticket.CLOSED,
        )
        self.assertFalse(ticket.is_editable())


@override_settings(**OPEN_HOURS)
class ApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('u', password='pass12345')

    def test_api_requires_auth(self):
        response = self.client.get(reverse('api_tickets'))
        self.assertEqual(response.status_code, 401)

    def test_api_create_ticket(self):
        self.client.login(username='u', password='pass12345')
        response = self.client.post(
            reverse('api_tickets'),
            data='{"title": "API", "description": "из api"}',
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(Ticket.objects.filter(title='API').exists())


class MiddlewareTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('u', password='pass12345')

    def test_request_id_header(self):
        self.client.login(username='u', password='pass12345')
        response = self.client.get(reverse('ticket_list'))
        self.assertIn('X-Request-ID', response)

    def test_audit_log_written(self):
        from .models import AuditLog
        self.client.login(username='u', password='pass12345')
        self.client.get(reverse('ticket_list'))
        self.assertTrue(AuditLog.objects.filter(path=reverse('ticket_list')).exists())


class WorkingHoursTests(TestCase):
    def setUp(self):
        self.moder = User.objects.create_user('moder', password='pass12345')
        self.moder.profile.role = Profile.MODERATOR
        self.moder.profile.save()
        self.admin = User.objects.create_user('boss', password='pass12345')
        self.admin.profile.role = Profile.ADMIN
        self.admin.profile.save()
        self.ticket = Ticket.objects.create(title='t', description='d', author=self.moder)

    @override_settings(WORK_DAYS=(), WORK_HOURS_START=0, WORK_HOURS_END=0)
    def test_moderator_blocked_off_hours(self):
        self.client.login(username='moder', password='pass12345')
        response = self.client.post(
            reverse('change_status', args=[self.ticket.pk]), {'status': Ticket.RESOLVED}
        )
        self.assertEqual(response.status_code, 302)
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.status, Ticket.NEW)

    @override_settings(WORK_DAYS=(), WORK_HOURS_START=0, WORK_HOURS_END=0)
    def test_admin_allowed_off_hours(self):
        self.client.login(username='boss', password='pass12345')
        self.client.post(
            reverse('change_status', args=[self.ticket.pk]), {'status': Ticket.RESOLVED}
        )
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.status, Ticket.RESOLVED)
