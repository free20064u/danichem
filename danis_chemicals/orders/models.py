# orders/models.py
import uuid
from django.conf import settings
from django.db import models, transaction
from django.utils import timezone
from inventory.models import Product


class SaleOrder(models.Model):
    class Channel(models.TextChoices):
        WALK_IN = 'WALK_IN', 'Walk-In Counter Sale'
        ONLINE = 'ONLINE', 'Online Storefront Order'

    class PaymentMethod(models.TextChoices):
        CASH = 'CASH', 'Cash'
        MOMO = 'MOMO', 'Mobile Money (MoMo)'
        PAY_ON_DELIVERY = 'PAY_ON_DELIVERY', 'Pay on Delivery'

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending Confirmation / Payment'
        COMPLETED = 'COMPLETED', 'Completed & Stock Deducted'
        CANCELLED = 'CANCELLED', 'Cancelled / Voided'

    reference = models.CharField(max_length=20, unique=True, editable=False)
    channel = models.CharField(max_length=15, choices=Channel.choices, default=Channel.WALK_IN)
    customer_name = models.CharField(max_length=150, blank=True)
    customer_phone = models.CharField(max_length=25, blank=True)
    fulfillment_type = models.CharField(
        max_length=20,
        choices=[('PICKUP', 'In-Store Pickup'), ('DELIVERY', 'Home Delivery')],
        default='PICKUP',
    )
    delivery_address = models.CharField(max_length=255, blank=True)
    payment_method = models.CharField(max_length=20, choices=PaymentMethod.choices)
    momo_number = models.CharField(max_length=25, blank=True)
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.PENDING)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    stock_deducted = models.BooleanField(default=False)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='recorded_sales',
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self.reference:
            self.reference = f"DC-{uuid.uuid4().hex[:6].upper()}"
        super().save(*args, **kwargs)

    @transaction.atomic
    def confirm_and_deduct_stock(self, staff_user=None):
        """Atomically deducts ordered item quantities from inventory once."""
        if self.stock_deducted:
            return
        for item in self.items.select_related('product'):
            product = Product.objects.select_for_update().get(pk=item.product_id)
            if product.stock_quantity < item.quantity:
                raise ValueError(f"Insufficient stock for {product.name} ({product.stock_quantity} left).")
            product.stock_quantity -= item.quantity
            product.save(update_fields=['stock_quantity', 'updated_at'])
        self.status = self.Status.COMPLETED
        self.stock_deducted = True
        if staff_user:
            self.recorded_by = staff_user
        self.save(update_fields=['status', 'stock_deducted', 'recorded_by'])


class SaleOrderItem(models.Model):
    order = models.ForeignKey(SaleOrder, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)

    @property
    def subtotal(self):
        return self.quantity * self.unit_price


class StaffNotification(models.Model):
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='staff_notifications',
    )
    order = models.ForeignKey(
        SaleOrder,
        on_delete=models.CASCADE,
        related_name='staff_notifications',
    )
    created_at = models.DateTimeField(default=timezone.now)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['recipient', 'order'],
                name='uniq_staff_order_notice',
            ),
        ]