from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.template.loader import get_template
from django.urls import reverse
from django.utils import timezone

from inventory.models import Category, Product
from orders.models import SaleOrder, StaffNotification


class StoreTemplateTests(TestCase):
    def test_catalog_template_is_loadable(self):
        self.assertIsNotNone(get_template('store/catalog.html'))


class AjaxCartAddTests(TestCase):
    def setUp(self):
        category = Category.objects.create(name='Test Category', slug='test-category')
        self.product = Product.objects.create(
            category=category,
            name='Test Medicine',
            dosage_or_pack='500 mg tablets',
            unit_price='2.50',
            stock_quantity=5,
            expiry_date=timezone.localdate() + timedelta(days=30),
        )

    def test_ajax_add_returns_cart_count_without_redirect(self):
        response = self.client.post(
            reverse('store:cart_add', args=[self.product.pk]),
            {'quantity': 1},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['cart_count'], 1)
        self.assertEqual(response.json()['item_quantity'], 1)
        self.assertEqual(self.client.session['danis_cart'][str(self.product.pk)], 1)

    def test_catalog_uses_ajax_cart_form_and_live_cart_count(self):
        response = self.client.get(reverse('store:catalog'))

        self.assertContains(response, 'class="js-cart-add"')
        self.assertContains(response, 'id="cart-count"')

    def test_ajax_add_rejects_invalid_quantity(self):
        response = self.client.post(
            reverse('store:cart_add', args=[self.product.pk]),
            {'quantity': 0},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('error', response.json())


class CustomerOrderNotificationTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.admin = user_model.objects.create_user(
            username='notification-admin',
            email='notification-admin@example.com',
            password='test-password-123',
            role=user_model.Role.ADMIN,
        )
        self.salesperson = user_model.objects.create_user(
            username='notification-salesperson',
            email='notification-salesperson@example.com',
            password='test-password-123',
            role=user_model.Role.SALESPERSON,
        )
        self.inactive_salesperson = user_model.objects.create_user(
            username='inactive-notification-salesperson',
            email='inactive-notification-salesperson@example.com',
            password='test-password-123',
            role=user_model.Role.SALESPERSON,
            is_active=False,
        )
        category = Category.objects.create(name='Notification Category', slug='notification-category')
        self.product = Product.objects.create(
            category=category,
            name='Notification Medicine',
            dosage_or_pack='500 mg tablets',
            unit_price='2.50',
            stock_quantity=5,
            expiry_date=timezone.localdate() + timedelta(days=30),
        )

    def test_customer_checkout_notifies_active_staff_individually(self):
        self.client.post(
            reverse('store:cart_add', args=[self.product.pk]),
            {'quantity': 2},
        )
        response = self.client.post(
            reverse('store:checkout'),
            {
                'customer_name': 'Test Customer',
                'customer_phone': '0241234567',
                'fulfillment_type': 'PICKUP',
                'payment_method': SaleOrder.PaymentMethod.PAY_ON_DELIVERY,
            },
        )

        order = SaleOrder.objects.get(channel=SaleOrder.Channel.ONLINE)
        self.assertRedirects(
            response,
            reverse('store:order_success', args=[order.reference]),
        )
        notifications = StaffNotification.objects.filter(order=order)
        self.assertEqual(notifications.count(), 2)
        self.assertSetEqual(
            set(notifications.values_list('recipient_id', flat=True)),
            {self.admin.pk, self.salesperson.pk},
        )

        salesperson_notification = notifications.get(recipient=self.salesperson)
        self.client.force_login(self.salesperson)
        queue_response = self.client.get(reverse('orders:online_queue'))
        self.assertEqual(queue_response.context['staff_unread_notification_count'], 1)
        self.assertContains(queue_response, order.reference)
        self.client.post(
            reverse('orders:notification_read', args=[salesperson_notification.pk]),
        )
        salesperson_notification.refresh_from_db()
        self.assertIsNotNone(salesperson_notification.read_at)

        admin_notification = notifications.get(recipient=self.admin)
        self.assertIsNone(admin_notification.read_at)
        self.assertFalse(
            StaffNotification.objects.filter(
                recipient=self.inactive_salesperson,
                order=order,
            ).exists()
        )
