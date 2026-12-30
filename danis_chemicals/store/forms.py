# store/forms.py
from django import forms
from orders.models import SaleOrder


class CheckoutForm(forms.ModelForm):
    class Meta:
        model = SaleOrder
        fields = [
            'customer_name',
            'customer_phone',
            'fulfillment_type',
            'delivery_address',
            'payment_method',
            'momo_number',
        ]
        widgets = {
            'customer_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Full Name', 'required': True}),
            'customer_phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., 024 123 4567', 'required': True}),
            'fulfillment_type': forms.Select(attrs={'class': 'form-select'}),
            'delivery_address': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Street, landmark, or area (for delivery)'}),
            'payment_method': forms.Select(attrs={'class': 'form-select'}),
            'momo_number': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'MoMo number if paying via Mobile Money'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['payment_method'].choices = [
            (SaleOrder.PaymentMethod.PAY_ON_DELIVERY, 'Pay on Delivery / Pickup'),
            (SaleOrder.PaymentMethod.MOMO, 'Mobile Money (MTN MoMo / Telecel Cash)'),
        ]