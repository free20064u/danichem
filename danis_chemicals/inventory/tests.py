from django.test import TestCase
from django.urls import reverse

from inventory.models import Category, MedicineName, Product


class ExpandedCatalogTests(TestCase):
    def test_standard_catalog_medicines_exist(self):
        self.assertTrue(MedicineName.objects.filter(name='Naproxen').exists())
        self.assertTrue(MedicineName.objects.filter(name='Artificial Tears').exists())
        self.assertTrue(Category.objects.filter(slug='womens-health').exists())

    def test_seeded_medicine_is_visible_on_catalog(self):
        response = self.client.get(reverse('store:catalog'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Naproxen')
