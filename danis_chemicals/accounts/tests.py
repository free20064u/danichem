from django.test import TestCase
from django.contrib.auth import get_user_model
from django.urls import reverse


class StaffEmailLoginTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='customeruser',
            email='customer@example.com',
            password='test-password-123',
        )

    def test_user_can_log_in_with_email(self):
        response = self.client.post(
            reverse('accounts:login'),
            {'email': 'CUSTOMER@example.com', 'password': 'test-password-123'},
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            self.client.session['_auth_user_id'],
            str(self.user.pk),
        )

    def test_username_cannot_be_used_to_log_in(self):
        response = self.client.post(
            reverse('accounts:login'),
            {'email': 'customeruser', 'password': 'test-password-123'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)


class ForcedPasswordChangeTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='new-salesperson',
            email='new-salesperson@example.com',
            password='Temporary-password-482!',
            must_change_password=True,
        )

    def test_first_login_redirects_to_password_change(self):
        response = self.client.post(
            reverse('accounts:login'),
            {'email': self.user.email, 'password': 'Temporary-password-482!'},
        )

        self.assertRedirects(response, reverse('accounts:password_change'))

    def test_staff_routes_are_blocked_until_password_is_changed(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse('orders:salesperson_pos'))

        self.assertRedirects(response, reverse('accounts:password_change'))

    def test_password_change_clears_the_first_login_requirement(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse('accounts:password_change'),
            {
                'old_password': 'Temporary-password-482!',
                'new_password1': 'Completely-New-Password-715!',
                'new_password2': 'Completely-New-Password-715!',
            },
        )

        self.assertRedirects(response, reverse('orders:salesperson_pos'))
        self.user.refresh_from_db()
        self.assertFalse(self.user.must_change_password)
        self.assertTrue(self.user.check_password('Completely-New-Password-715!'))
        self.assertEqual(self.client.get(reverse('orders:salesperson_pos')).status_code, 200)


class AdminSalespersonRegistrationTests(TestCase):
    def test_admin_can_create_salesperson_with_one_time_temporary_password(self):
        user_model = get_user_model()
        admin = user_model.objects.create_user(
            username='registering-admin',
            email='registering-admin@example.com',
            password='admin-password-123',
            role=user_model.Role.ADMIN,
        )
        self.client.force_login(admin)

        response = self.client.post(
            reverse('accounts:salespeople'),
            {
                'first_name': 'New',
                'last_name': 'Colleague',
                'email': 'new.colleague@example.com',
                'phone': '0240000000',
            },
        )

        self.assertEqual(response.status_code, 200)
        salesperson = user_model.objects.get(email='new.colleague@example.com')
        temporary_password = response.context['temporary_password']
        self.assertEqual(salesperson.role, user_model.Role.SALESPERSON)
        self.assertTrue(salesperson.must_change_password)
        self.assertTrue(salesperson.check_password(temporary_password))
        self.assertIn('no-store', response['Cache-Control'])

    def test_salesperson_cannot_register_another_salesperson(self):
        user_model = get_user_model()
        salesperson = user_model.objects.create_user(
            username='existing-salesperson',
            email='existing-salesperson@example.com',
            password='sales-password-123',
        )
        self.client.force_login(salesperson)

        response = self.client.post(
            reverse('accounts:salespeople'),
            {
                'first_name': 'Someone',
                'last_name': 'Else',
                'email': 'someone@example.com',
                'phone': '',
            },
        )

        self.assertEqual(response.status_code, 403)
        self.assertFalse(user_model.objects.filter(email='someone@example.com').exists())
