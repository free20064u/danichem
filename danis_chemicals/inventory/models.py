# inventory/models.py
from datetime import timedelta
from django.conf import settings
from django.db import models
from django.utils import timezone


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    icon_class = models.CharField(max_length=50, default='bi-capsule')

    class Meta:
        verbose_name_plural = 'Categories'
        ordering = ['name']

    def __str__(self):
        return self.name


class MedicineName(models.Model):
    name = models.CharField(max_length=180)
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name='medicines',
    )
    dosage_or_pack = models.CharField(
        max_length=100,
        help_text="e.g., 500mg tablets or 120ml bottle",
    )

    class Meta:
        ordering = ['name']
        constraints = [
            models.UniqueConstraint(
                fields=['name', 'dosage_or_pack'],
                name='unique_medicine_name_dosage',
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.dosage_or_pack})"


class Product(models.Model):
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='products')
    name = models.CharField(max_length=180)
    dosage_or_pack = models.CharField(max_length=100, help_text="e.g., 500mg • 100 tablets or 120ml")
    description = models.TextField(blank=True)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    stock_quantity = models.PositiveIntegerField(default=0)
    low_stock_threshold = models.PositiveIntegerField(default=15)
    expiry_date = models.DateField(help_text="Earliest active batch expiry date")
    image = models.ImageField(upload_to='products/', blank=True, null=True)
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.dosage_or_pack})"

    @property
    def is_out_of_stock(self):
        return self.stock_quantity == 0

    @property
    def is_low_stock(self):
        return 0 < self.stock_quantity <= self.low_stock_threshold

    @property
    def is_expired(self):
        return self.expiry_date <= timezone.localdate()

    @property
    def is_near_expiry(self):
        today = timezone.localdate()
        return today < self.expiry_date <= (today + timedelta(days=90))


class StockRestockLog(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='restock_logs')
    quantity_added = models.PositiveIntegerField()
    batch_expiry_date = models.DateField()
    supplier_note = models.CharField(max_length=200, blank=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)