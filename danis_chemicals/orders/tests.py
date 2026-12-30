from datetime import datetime, time, timedelta
from decimal import Decimal

from django.test import TestCase
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone

from inventory.models import Category, MedicineName, Product
from orders.models import SaleOrder, SaleOrderItem


class MedicineNameInventoryTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.admin = user_model.objects.create_user(
            username='inventory-admin',
            email='inventory-admin@example.com',
            password='test-password-123',
            role=user_model.Role.ADMIN,
        )
        self.salesperson = user_model.objects.create_user(
            username='inventory-salesperson',
            email='inventory-salesperson@example.com',
            password='test-password-123',
        )
        self.category = Category.objects.create(
            name='Pain Relief',
            slug='pain-relief',
        )

    def test_admin_can_create_medicine_name_and_select_it_for_stock(self):
        self.client.force_login(self.admin)
        name_url = reverse('orders:medicine_name_add')
        response = self.client.post(
            name_url,
            {
                'name': 'Test Medicine',
                'category': self.category.pk,
                'dosage_or_pack': 'Test 500 mg tablets',
            },
        )

        self.assertRedirects(response, reverse('orders:admin_medicines'))
        medicine = MedicineName.objects.get(name='Test Medicine', dosage_or_pack='Test 500 mg tablets')

        stock_page = self.client.get(reverse('orders:admin_stock'))
        self.assertContains(stock_page, 'Paracetamol')
        self.assertContains(
            stock_page,
            f'<option value="{medicine.pk}">Test Medicine (Test 500 mg tablets)</option>',
            html=True,
        )

        response = self.client.post(
            reverse('orders:product_add'),
            {
                'medicine_name': medicine.pk,
                'unit_price': '2.50',
                'stock_quantity': 24,
                'low_stock_threshold': 15,
                'expiry_date': '2027-12-31',
            },
        )

        self.assertRedirects(response, reverse('orders:admin_stock'))
        product = Product.objects.get(name='Test Medicine')
        self.assertEqual(product.stock_quantity, 24)
        self.assertEqual(product.category, self.category)
        self.assertEqual(product.dosage_or_pack, 'Test 500 mg tablets')
        self.assertTrue(product.is_active)

    def test_salesperson_cannot_create_medicine_name(self):
        self.client.force_login(self.salesperson)
        existing_names = MedicineName.objects.filter(name='Ibuprofen').count()

        response = self.client.post(
            reverse('orders:medicine_name_add'),
            {'name': 'Ibuprofen'},
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(MedicineName.objects.filter(name='Ibuprofen').count(), existing_names)

    def test_medicine_names_are_unique_ignoring_case(self):
        MedicineName.objects.create(
            name='Duplicate Test Medicine',
            category=self.category,
            dosage_or_pack='500 mg tablets',
        )
        self.client.force_login(self.admin)

        self.client.post(
            reverse('orders:medicine_name_add'),
            {
                'name': 'duplicate test medicine',
                'category': self.category.pk,
                'dosage_or_pack': '500 MG TABLETS',
            },
        )

        self.assertEqual(MedicineName.objects.filter(name__iexact='duplicate test medicine').count(), 1)

    def test_same_medicine_can_be_catalogued_with_another_dosage(self):
        self.client.force_login(self.admin)

        self.client.post(
            reverse('orders:medicine_name_add'),
            {
                'name': 'Test Variant Medicine',
                'category': self.category.pk,
                'dosage_or_pack': '500 mg tablets',
            },
        )
        self.client.post(
            reverse('orders:medicine_name_add'),
            {
                'name': 'Test Variant Medicine',
                'category': self.category.pk,
                'dosage_or_pack': '120 ml suspension',
            },
        )

        self.assertEqual(MedicineName.objects.filter(name='Test Variant Medicine').count(), 2)

    def test_admin_management_pages_are_separate_and_use_shared_navigation(self):
        self.client.force_login(self.admin)

        dashboard = self.client.get(reverse('orders:admin_dashboard'))
        categories = self.client.get(reverse('orders:admin_categories'))
        medicines = self.client.get(reverse('orders:admin_medicines'))
        stock = self.client.get(reverse('orders:admin_stock'))

        self.assertNotContains(dashboard, 'name="medicine_name"')
        self.assertContains(categories, 'Add Category')
        self.assertNotContains(categories, 'Add Medicine Name')
        self.assertContains(medicines, 'Add Medicine Name')
        self.assertNotContains(medicines, 'Add Category')
        self.assertContains(stock, 'Add Medicine Stock')
        for response in (dashboard, categories, medicines, stock):
            self.assertContains(response, 'DANIS CHEMICALS')
            self.assertContains(response, 'Workspace')

    def test_medicine_names_and_categories_can_be_filtered_alphabetically(self):
        MedicineName.objects.create(
            name='Zeta Medicine',
            category=self.category,
            dosage_or_pack='100 mg tablets',
        )
        MedicineName.objects.create(
            name='Amber Medicine',
            category=self.category,
            dosage_or_pack='100 mg tablets',
        )
        zebra_category = Category.objects.create(
            name='Zebra Category',
            slug='zebra-category',
        )
        self.client.force_login(self.admin)

        medicine_response = self.client.get(
            reverse('orders:admin_medicines'),
            {'letter': 'z'},
        )
        category_response = self.client.get(
            reverse('orders:admin_categories'),
            {'letter': 'Z'},
        )

        self.assertEqual(medicine_response.context['selected_letter'], 'Z')
        self.assertContains(medicine_response, 'Zeta Medicine')
        self.assertNotContains(medicine_response, 'Amber Medicine')
        self.assertTrue(all(
            medicine.name.upper().startswith('Z')
            for medicine in medicine_response.context['medicine_names']
        ))
        self.assertContains(category_response, zebra_category.name)
        self.assertNotContains(category_response, self.category.name)
        self.assertTrue(all(
            category.name.upper().startswith('Z')
            for category in category_response.context['categories']
        ))

    def test_stock_list_shows_ten_products_per_page(self):
        for index in range(11):
            Product.objects.create(
                category=self.category,
                name=f'Stock Item {index:02d}',
                dosage_or_pack='10 tablets',
                unit_price='1.00',
                stock_quantity=10,
                expiry_date='2027-12-31',
            )
        self.client.force_login(self.admin)

        first_page = self.client.get(reverse('orders:admin_stock'), {'q': 'Stock Item'})
        second_page = self.client.get(reverse('orders:admin_stock'), {'q': 'Stock Item', 'page': 2})

        self.assertEqual(len(first_page.context['products']), 10)
        self.assertEqual(first_page.context['products'].number, 1)
        self.assertEqual(len(second_page.context['products']), 1)
        self.assertEqual(second_page.context['products'].number, 2)
        self.assertContains(first_page, 'q=Stock%20Item&amp;page=2')

    def test_admin_restock_can_update_unit_price(self):
        product = Product.objects.create(
            category=self.category,
            name='Restock Price Test',
            dosage_or_pack='100 mg tablets',
            unit_price='5.00',
            stock_quantity=10,
            expiry_date='2027-12-31',
        )
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse('orders:product_restock', args=[product.pk]),
            {
                'unit_price': '6.75',
                'quantity_added': '20',
                'batch_expiry_date': '2028-06-30',
                'supplier_note': 'New batch',
            },
        )

        self.assertRedirects(response, reverse('orders:admin_stock'))
        product.refresh_from_db()
        self.assertEqual(product.stock_quantity, 30)
        self.assertEqual(product.unit_price, Decimal('6.75'))
        self.assertEqual(product.expiry_date.isoformat(), '2027-12-31')

    def test_admin_stock_search_filters_by_name_dosage_and_category(self):
        pain_category = Category.objects.create(
            name='Pain Medicines',
            slug='pain-medicines',
        )
        cold_category = Category.objects.create(
            name='Cold Medicines',
            slug='cold-medicines',
        )
        Product.objects.create(
            category=pain_category,
            name='Paracetamol',
            dosage_or_pack='500 mg tablets',
            unit_price='2.50',
            stock_quantity=20,
            expiry_date='2027-12-31',
        )
        Product.objects.create(
            category=cold_category,
            name='Cough Syrup',
            dosage_or_pack='100 ml bottle',
            unit_price='8.00',
            stock_quantity=12,
            expiry_date='2027-12-31',
        )
        self.client.force_login(self.admin)

        name_response = self.client.get(reverse('orders:admin_stock'), {'q': 'paracetamol'})
        dosage_response = self.client.get(reverse('orders:admin_stock'), {'q': '100 ml'})
        category_response = self.client.get(reverse('orders:admin_stock'), {'q': 'cold medicines'})

        name_products = list(name_response.context['products'].object_list)
        dosage_products = list(dosage_response.context['products'].object_list)
        category_products = list(category_response.context['products'].object_list)

        self.assertTrue(any(product.name == 'Paracetamol' for product in name_products))
        self.assertFalse(any(product.name == 'Cough Syrup' for product in name_products))
        self.assertTrue(any(product.name == 'Cough Syrup' for product in dosage_products))
        self.assertFalse(any(product.name == 'Paracetamol' for product in dosage_products))
        self.assertTrue(any(product.name == 'Cough Syrup' for product in category_products))
        self.assertFalse(any(product.name == 'Paracetamol' for product in category_products))
        self.assertEqual(name_response.context['stock_query'], 'paracetamol')

    def test_dashboard_inventory_alerts_link_to_matching_detail_items(self):
        today = timezone.localdate()
        low_stock = Product.objects.create(
            category=self.category,
            name='Low Stock Medicine',
            dosage_or_pack='10 tablets',
            unit_price='1.00',
            stock_quantity=0,
            low_stock_threshold=5,
            expiry_date=today + timedelta(days=120),
        )
        Product.objects.create(
            category=self.category,
            name='Inactive Low Stock Medicine',
            dosage_or_pack='10 tablets',
            unit_price='1.00',
            stock_quantity=1,
            low_stock_threshold=5,
            expiry_date=today + timedelta(days=120),
            is_active=False,
        )
        near_expiry = Product.objects.create(
            category=self.category,
            name='Near Expiry Medicine',
            dosage_or_pack='10 tablets',
            unit_price='1.00',
            stock_quantity=20,
            low_stock_threshold=5,
            expiry_date=today + timedelta(days=90),
        )
        Product.objects.create(
            category=self.category,
            name='Expired Medicine',
            dosage_or_pack='10 tablets',
            unit_price='1.00',
            stock_quantity=20,
            low_stock_threshold=5,
            expiry_date=today,
        )

        self.client.force_login(self.admin)
        dashboard = self.client.get(reverse('orders:admin_dashboard'))
        low_stock_page = self.client.get(reverse('orders:admin_low_stock_alerts'))
        near_expiry_page = self.client.get(reverse('orders:admin_near_expiry_alerts'))

        self.assertContains(dashboard, reverse('orders:admin_low_stock_alerts'))
        self.assertContains(dashboard, reverse('orders:admin_near_expiry_alerts'))
        self.assertEqual(dashboard.context['low_stock_count'], 1)
        self.assertEqual(dashboard.context['near_expiry_count'], 1)
        self.assertContains(low_stock_page, low_stock.name)
        self.assertNotContains(low_stock_page, 'Inactive Low Stock Medicine')
        self.assertContains(near_expiry_page, near_expiry.name)
        self.assertNotContains(near_expiry_page, 'Expired Medicine')

    def test_pos_displays_unit_price_times_quantity(self):
        product = Product.objects.create(
            category=self.category,
            name='Paracetamol',
            dosage_or_pack='500 mg tablets',
            unit_price='2.50',
            stock_quantity=10,
            expiry_date='2027-12-31',
        )
        self.client.force_login(self.salesperson)

        response = self.client.get(reverse('orders:salesperson_pos'))

        self.assertContains(response, 'id="sale-total-price"')
        self.assertContains(response, f'"{product.pk}": "2.50"')

    def test_pos_stock_table_is_paginated_to_ten_products(self):
        for index in range(11):
            Product.objects.create(
                category=self.category,
                name=f'POS Pagination Item {index:02d}',
                dosage_or_pack='10 tablets',
                unit_price='1.00',
                stock_quantity=10,
                expiry_date='2027-12-31',
            )
        self.client.force_login(self.salesperson)

        first_page = self.client.get(reverse('orders:salesperson_pos'))
        second_page = self.client.get(reverse('orders:salesperson_pos'), {'page': 2})

        self.assertEqual(len(first_page.context['products']), 10)
        self.assertEqual(first_page.context['products'].number, 1)
        self.assertLessEqual(len(second_page.context['products']), 10)
        self.assertEqual(second_page.context['products'].number, 2)
        self.assertContains(first_page, '?page=2')
        self.assertContains(first_page, '"%s": "1.00"' % Product.objects.get(
            name='POS Pagination Item 10',
        ).pk)

    def test_walk_in_sale_can_record_multiple_medicines(self):
        paracetamol = Product.objects.create(
            category=self.category,
            name='Paracetamol',
            dosage_or_pack='500 mg tablets',
            unit_price='2.50',
            stock_quantity=10,
            expiry_date='2027-12-31',
        )
        ibuprofen = Product.objects.create(
            category=self.category,
            name='Ibuprofen',
            dosage_or_pack='200 mg tablets',
            unit_price='3.00',
            stock_quantity=8,
            expiry_date='2027-12-31',
        )
        self.client.force_login(self.salesperson)

        response = self.client.post(
            reverse('orders:salesperson_pos'),
            {
                'product': [str(paracetamol.pk), str(ibuprofen.pk)],
                'quantity': ['2', '3'],
                'payment_method': SaleOrder.PaymentMethod.CASH,
            },
        )

        self.assertRedirects(response, reverse('orders:salesperson_pos'))
        order = SaleOrder.objects.get(channel=SaleOrder.Channel.WALK_IN)
        self.assertEqual(order.total_amount, Decimal('14.00'))
        self.assertEqual(order.status, SaleOrder.Status.COMPLETED)
        self.assertEqual(
            set(order.items.values_list('product_id', 'quantity')),
            {(paracetamol.pk, 2), (ibuprofen.pk, 3)},
        )
        paracetamol.refresh_from_db()
        ibuprofen.refresh_from_db()
        self.assertEqual(paracetamol.stock_quantity, 8)
        self.assertEqual(ibuprofen.stock_quantity, 5)

    def test_admin_sales_report_shows_each_salesperson_period_totals(self):
        user_model = get_user_model()
        other_salesperson = user_model.objects.create_user(
            username='no-sales-today',
            email='no-sales-today@example.com',
            password='test-password-123',
        )
        today = timezone.localdate()
        week_start = today - timedelta(days=today.weekday())
        month_start = today.replace(day=1)
        year_start = today.replace(month=1, day=1)
        completed_sales = [
            (today, '75.00'),
            (today - timedelta(days=1), '5.00'),
            (week_start - timedelta(days=1), '30.00'),
            (month_start - timedelta(days=1), '20.00'),
            (year_start - timedelta(days=1), '10.00'),
        ]
        for sale_date, amount in completed_sales:
            SaleOrder.objects.create(
                payment_method=SaleOrder.PaymentMethod.CASH,
                status=SaleOrder.Status.COMPLETED,
                total_amount=amount,
                recorded_by=self.salesperson,
                created_at=timezone.make_aware(datetime.combine(sale_date, time(12))),
            )
        SaleOrder.objects.create(
            payment_method=SaleOrder.PaymentMethod.CASH,
            total_amount='20.00',
            recorded_by=self.salesperson,
        )
        self.client.force_login(self.admin)

        response = self.client.get(reverse('orders:admin_reports'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Salesperson Performance')
        reports = {person.pk: person for person in response.context['salespeople']}
        salesperson_report = reports[self.salesperson.pk]
        periods = {
            'daily': today,
            'weekly': week_start,
            'monthly': month_start,
            'annual': year_start,
        }
        for period, start_date in periods.items():
            period_sales = [
                (sale_date, Decimal(amount))
                for sale_date, amount in completed_sales
                if start_date <= sale_date <= today
            ]
            self.assertEqual(
                getattr(salesperson_report, f'{period}_sales_count'),
                len(period_sales),
            )
            self.assertEqual(
                getattr(salesperson_report, f'{period}_revenue'),
                sum((amount for _, amount in period_sales), Decimal('0.00')),
            )
        self.assertEqual(reports[other_salesperson.pk].daily_sales_count, 0)
