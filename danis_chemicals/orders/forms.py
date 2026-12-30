# orders/forms.py
from django import forms
from django.utils.text import slugify
from inventory.models import Category, MedicineName, Product, StockRestockLog
from .models import SaleOrder


class CategoryForm(forms.ModelForm):
    ICON_CHOICES = [
        ('bi-capsule', 'Capsule (Pain Relief / General OTC)'),
        ('bi-droplet', 'Droplet (Syrups / Drops / Cold & Flu)'),
        ('bi-bandaid', 'First Aid / Wound Care'),
        ('bi-heart-pulse', 'Vitamins & Wellness'),
        ('bi-sparkles', 'Skin Care & Hygiene'),
        ('bi-thermometer-half', 'Fever & Diagnostics'),
    ]

    icon_class = forms.ChoiceField(
        choices=ICON_CHOICES,
        widget=forms.Select(attrs={'class': 'form-select'}),
    )

    class Meta:
        model = Category
        fields = ['name', 'icon_class']
        widgets = {
            'name': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'e.g., Antimalarials, First Aid, Skin Care',
                    'required': True,
                }
            ),
        }

    def clean_name(self):
        name = self.cleaned_data['name'].strip()
        if Category.objects.filter(name__iexact=name).exists():
            raise forms.ValidationError('A category with this medicine group name already exists.')
        return name

    def save(self, commit=True):
        instance = super().save(commit=False)
        base_slug = slugify(instance.name) or 'category'
        slug = base_slug
        counter = 1
        while Category.objects.filter(slug=slug).exclude(pk=instance.pk).exists():
            slug = f"{base_slug}-{counter}"
            counter += 1
        instance.slug = slug
        if commit:
            instance.save()
        return instance


class MedicineNameForm(forms.ModelForm):
    class Meta:
        model = MedicineName
        fields = ['name', 'category', 'dosage_or_pack']
        widgets = {
            'name': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'e.g., Paracetamol',
                    'required': True,
                }
            ),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'dosage_or_pack': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'e.g., 500mg tablets or 120ml bottle',
                    'required': True,
                }
            ),
        }

    def clean(self):
        cleaned_data = super().clean()
        name = cleaned_data.get('name')
        dosage_or_pack = cleaned_data.get('dosage_or_pack')
        if name and dosage_or_pack and MedicineName.objects.filter(
            name__iexact=name.strip(),
            dosage_or_pack__iexact=dosage_or_pack.strip(),
        ).exists():
            self.add_error('dosage_or_pack', 'This medicine name and dosage/pack already exists.')
        if name:
            cleaned_data['name'] = name.strip()
        if dosage_or_pack:
            cleaned_data['dosage_or_pack'] = dosage_or_pack.strip()
        return cleaned_data


class WalkInSaleForm(forms.Form):
    product = forms.ModelChoiceField(
        queryset=Product.objects.filter(is_active=True, stock_quantity__gt=0),
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    quantity = forms.IntegerField(
        min_value=1,
        initial=1,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
    )
    payment_method = forms.ChoiceField(
        choices=[
            (SaleOrder.PaymentMethod.CASH, 'Cash'),
            (SaleOrder.PaymentMethod.MOMO, 'Mobile Money (MoMo)'),
        ],
        widget=forms.Select(attrs={'class': 'form-select'}),
    )


class ProductForm(forms.ModelForm):
    medicine_name = forms.ModelChoiceField(
        queryset=MedicineName.objects.select_related('category').all(),
        empty_label='Select a medicine name',
        widget=forms.Select(attrs={'class': 'form-select'}),
    )

    class Meta:
        model = Product
        fields = [
            'unit_price',
            'stock_quantity',
            'low_stock_threshold',
            'expiry_date',
        ]
        widgets = {
            'unit_price': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'stock_quantity': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'low_stock_threshold': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'expiry_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        }

    def save(self, commit=True):
        product = super().save(commit=False)
        medicine = self.cleaned_data['medicine_name']
        product.name = medicine.name
        product.category = medicine.category
        product.dosage_or_pack = medicine.dosage_or_pack
        if commit:
            product.save()
            self.save_m2m()
        return product


class BatchRestockForm(forms.ModelForm):
    unit_price = forms.DecimalField(
        min_value=0,
        decimal_places=2,
        max_digits=10,
        widget=forms.NumberInput(attrs={'class': 'form-control form-control-sm', 'step': '0.01', 'min': '0'}),
    )

    class Meta:
        model = StockRestockLog
        fields = ['quantity_added', 'batch_expiry_date', 'supplier_note']
        widgets = {
            'quantity_added': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'batch_expiry_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'supplier_note': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Supplier / Invoice ref'}),
        }