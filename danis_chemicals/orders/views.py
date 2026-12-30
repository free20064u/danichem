# orders/views.py
from datetime import timedelta
from decimal import Decimal
from string import ascii_uppercase
from django.contrib.auth import get_user_model
from django.contrib import messages
from django.db import transaction
from django.db.models import Count, F, Q, Sum
from django.db.models.functions import Lower
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views import View
from accounts.mixins import AdminOwnerRequiredMixin, StaffRequiredMixin
from inventory.models import Product, Category, MedicineName
from .forms import BatchRestockForm, ProductForm, WalkInSaleForm, CategoryForm, MedicineNameForm
from .models import SaleOrder, SaleOrderItem, StaffNotification


def _low_stock_products():
    return Product.objects.filter(
        is_active=True,
        stock_quantity__lte=F('low_stock_threshold'),
    ).select_related('category').order_by('name')


def _near_expiry_products(today):
    return Product.objects.filter(
        is_active=True,
        expiry_date__gt=today,
        expiry_date__lte=today + timedelta(days=90),
    ).select_related('category').order_by('expiry_date', 'name')


# ==========================================
# 1. SALESPERSON & COUNTER POS VIEWS
# ==========================================
class SalespersonPOSView(StaffRequiredMixin, View):
    template_name = 'staff/salesperson_pos.html'

    def get_context(self, request, form=None):
        today = timezone.localdate()
        my_today_sales = SaleOrder.objects.filter(
            recorded_by=request.user,
            status=SaleOrder.Status.COMPLETED,
            created_at__date=today,
        )
        shift_total = my_today_sales.aggregate(total=Sum('total_amount'))['total'] or Decimal('0.00')
        pending_online_count = SaleOrder.objects.filter(
            channel=SaleOrder.Channel.ONLINE,
            status=SaleOrder.Status.PENDING,
        ).count()
        products = Paginator(
            Product.objects.filter(is_active=True).select_related('category'),
            10,
        ).get_page(request.GET.get('page'))
        available_products = Product.objects.filter(is_active=True, stock_quantity__gt=0)

        return {
            'form': form or WalkInSaleForm(),
            'shift_total': shift_total,
            'shift_count': my_today_sales.count(),
            'pending_online_count': pending_online_count,
            'recent_sales': my_today_sales[:8],
            'products': products,
            'product_prices': {
                str(product.pk): str(product.unit_price)
                for product in available_products
            },
        }

    def get(self, request):
        return render(request, self.template_name, self.get_context(request))

    @transaction.atomic
    def post(self, request):
        form = WalkInSaleForm(request.POST)
        if form.is_valid():
            payment_method = form.cleaned_data['payment_method']
            product_ids = request.POST.getlist('product')
            quantities = request.POST.getlist('quantity')
            if not product_ids or len(product_ids) != len(quantities):
                messages.error(request, "Please add at least one medicine and quantity.")
                return render(request, self.template_name, self.get_context(request, form))

            combined_items = {}
            for product_id, quantity_text in zip(product_ids, quantities):
                try:
                    quantity = int(quantity_text)
                except (TypeError, ValueError):
                    messages.error(request, "Each medicine quantity must be a whole number.")
                    return render(request, self.template_name, self.get_context(request, form))
                if quantity < 1:
                    messages.error(request, "Each medicine quantity must be at least 1.")
                    return render(request, self.template_name, self.get_context(request, form))
                combined_items[product_id] = combined_items.get(product_id, 0) + quantity

            sale_items = []
            total_amount = Decimal('0.00')
            for product_id, quantity in combined_items.items():
                product = Product.objects.filter(
                    pk=product_id,
                    is_active=True,
                    stock_quantity__gt=0,
                ).first()
                if product is None:
                    messages.error(request, "One of the selected medicines is unavailable.")
                    return render(request, self.template_name, self.get_context(request, form))
                if product.is_expired:
                    messages.error(request, f"Blocked: {product.name} batch expired on {product.expiry_date}.")
                    return render(request, self.template_name, self.get_context(request, form))
                if product.stock_quantity < quantity:
                    messages.error(
                        request,
                        f"Insufficient stock for {product.name} ({product.stock_quantity} left).",
                    )
                    return render(request, self.template_name, self.get_context(request, form))
                subtotal = product.unit_price * quantity
                total_amount += subtotal
                sale_items.append((product, quantity))

            order = SaleOrder.objects.create(
                channel=SaleOrder.Channel.WALK_IN,
                payment_method=payment_method,
                total_amount=total_amount,
                recorded_by=request.user,
            )
            for product, quantity in sale_items:
                SaleOrderItem.objects.create(
                    order=order,
                    product=product,
                    quantity=quantity,
                    unit_price=product.unit_price,
                )
            try:
                order.confirm_and_deduct_stock(staff_user=request.user)
                messages.success(request, f"Walk-in sale {order.reference} recorded (GH₵ {order.total_amount}).")
                return redirect('orders:salesperson_pos')
            except ValueError as err:
                transaction.set_rollback(True)
                messages.error(request, str(err))

        return render(request, self.template_name, self.get_context(request, form))


class OnlineOrdersQueueView(StaffRequiredMixin, View):
    template_name = 'staff/online_orders.html'

    def get(self, request):
        orders = SaleOrder.objects.filter(channel=SaleOrder.Channel.ONLINE).prefetch_related('items__product')
        return render(request, self.template_name, {'orders': orders})

    def post(self, request):
        order = get_object_or_404(SaleOrder, pk=request.POST.get('order_id'), channel=SaleOrder.Channel.ONLINE)
        action = request.POST.get('action')
        if action == 'confirm':
            try:
                order.confirm_and_deduct_stock(staff_user=request.user)
                messages.success(request, f"Order {order.reference} confirmed and stock deducted.")
            except ValueError as err:
                messages.error(request, str(err))
        elif action == 'cancel' and order.status == SaleOrder.Status.PENDING:
            order.status = SaleOrder.Status.CANCELLED
            order.save(update_fields=['status'])
            messages.info(request, f"Order {order.reference} cancelled.")
        return redirect('orders:online_queue')


class MarkStaffNotificationReadView(StaffRequiredMixin, View):
    def post(self, request, notification_id):
        notification = get_object_or_404(
            StaffNotification,
            pk=notification_id,
            recipient=request.user,
        )
        if notification.read_at is None:
            notification.read_at = timezone.now()
            notification.save(update_fields=['read_at'])
        return redirect('orders:online_queue')


# ==========================================
# 2. ADMINISTRATOR / OWNER EXECUTIVE VIEWS
# ==========================================
# orders/views.py (additions / updates to Admin section)



class AdminDashboardView(AdminOwnerRequiredMixin, View):
    template_name = 'staff/admin_dashboard.html'

    def get(self, request):
        today = timezone.localdate()
        completed_today = SaleOrder.objects.filter(status=SaleOrder.Status.COMPLETED, created_at__date=today)
        walkin_total = completed_today.filter(channel=SaleOrder.Channel.WALK_IN).aggregate(s=Sum('total_amount'))['s'] or Decimal('0.00')
        online_total = completed_today.filter(channel=SaleOrder.Channel.ONLINE).aggregate(s=Sum('total_amount'))['s'] or Decimal('0.00')

        low_stock_products = _low_stock_products()
        near_expiry_products = _near_expiry_products(today)

        return render(request, self.template_name, {
            'today_total': walkin_total + online_total,
            'walkin_total': walkin_total,
            'online_total': online_total,
            'low_stock_count': low_stock_products.count(),
            'near_expiry_count': near_expiry_products.count(),
        })


class AdminLowStockAlertsView(AdminOwnerRequiredMixin, View):
    template_name = 'staff/admin_inventory_alerts.html'

    def get(self, request):
        return render(request, self.template_name, {
            'title': 'Low Stock Items',
            'description': 'Active products at or below their low-stock threshold.',
            'products': _low_stock_products(),
        })


class AdminNearExpiryAlertsView(AdminOwnerRequiredMixin, View):
    template_name = 'staff/admin_inventory_alerts.html'

    def get(self, request):
        today = timezone.localdate()
        return render(request, self.template_name, {
            'title': 'Near-Expiry Items',
            'description': 'Active products expiring within the next 90 days.',
            'products': _near_expiry_products(today),
        })


class AdminCategoryManagementView(AdminOwnerRequiredMixin, View):
    template_name = 'staff/admin_categories.html'

    def get(self, request):
        selected_letter = request.GET.get('letter', '').strip().upper()
        if selected_letter not in ascii_uppercase:
            selected_letter = ''
        categories = Category.objects.order_by(Lower('name'), 'name')
        if selected_letter:
            categories = categories.filter(name__istartswith=selected_letter)
        return render(request, self.template_name, {
            'categories': categories,
            'category_form': CategoryForm(),
            'alphabet': ascii_uppercase,
            'selected_letter': selected_letter,
        })


class AdminCategoryCreateView(AdminOwnerRequiredMixin, View):
    def post(self, request):
        form = CategoryForm(request.POST)
        if form.is_valid():
            category = form.save()
            messages.success(request, f"Added new OTC category: {category.name}.")
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f"{error}")
        return redirect('orders:admin_categories')


class AdminMedicineNameManagementView(AdminOwnerRequiredMixin, View):
    template_name = 'staff/admin_medicine_names.html'

    def get(self, request):
        selected_letter = request.GET.get('letter', '').strip().upper()
        if selected_letter not in ascii_uppercase:
            selected_letter = ''
        medicine_names = MedicineName.objects.select_related('category').order_by(
            Lower('name'),
            'name',
            'dosage_or_pack',
        )
        if selected_letter:
            medicine_names = medicine_names.filter(name__istartswith=selected_letter)
        return render(request, self.template_name, {
            'medicine_names': medicine_names,
            'medicine_name_form': MedicineNameForm(),
            'alphabet': ascii_uppercase,
            'selected_letter': selected_letter,
        })


class AdminMedicineNameCreateView(AdminOwnerRequiredMixin, View):
    def post(self, request):
        form = MedicineNameForm(request.POST)
        if form.is_valid():
            medicine = form.save()
            messages.success(request, f"Added medicine name: {medicine.name}.")
        else:
            for errors in form.errors.values():
                for error in errors:
                    messages.error(request, str(error))
        return redirect('orders:admin_medicines')


class AdminStockManagementView(AdminOwnerRequiredMixin, View):
    template_name = 'staff/admin_stock.html'

    def get(self, request):
        query = request.GET.get('q', '').strip()
        products_queryset = Product.objects.select_related('category').all()
        if query:
            products_queryset = products_queryset.filter(
                Q(name__icontains=query)
                | Q(dosage_or_pack__icontains=query)
                | Q(category__name__icontains=query)
            )

        products = Paginator(
            products_queryset,
            10,
        ).get_page(request.GET.get('page'))
        return render(request, self.template_name, {
            'products': products,
            'product_form': ProductForm(),
            'has_medicine_names': MedicineName.objects.exists(),
            'stock_query': query,
        })


class AdminProductCreateView(AdminOwnerRequiredMixin, View):
    def post(self, request):
        form = ProductForm(request.POST)
        if form.is_valid():
            product = form.save()
            messages.success(request, f"Added medicine '{product.name}' under {product.category.name}.")
        else:
            messages.error(request, "Please check the medicine name, category, stock, price, and expiry date.")
        return redirect('orders:admin_stock')


class AdminBatchRestockView(AdminOwnerRequiredMixin, View):
    @transaction.atomic
    def post(self, request, product_id):
        product = get_object_or_404(Product, pk=product_id)
        form = BatchRestockForm(request.POST)
        if form.is_valid():
            log = form.save(commit=False)
            log.product = product
            log.recorded_by = request.user
            log.save()

            product.stock_quantity += log.quantity_added
            product.unit_price = form.cleaned_data['unit_price']
            # Track earliest active expiry date if new batch expires sooner or current stock was empty
            if product.stock_quantity == log.quantity_added or log.batch_expiry_date < product.expiry_date:
                product.expiry_date = log.batch_expiry_date
            product.save(update_fields=['stock_quantity', 'unit_price', 'expiry_date', 'updated_at'])
            messages.success(request, f"Restocked +{log.quantity_added} units of {product.name}.")
        return redirect('orders:admin_stock')


class AdminSalesAuditView(AdminOwnerRequiredMixin, View):
    template_name = 'staff/admin_reports.html'

    def get(self, request):
        today = timezone.localdate()
        week_start = today - timedelta(days=today.weekday())
        month_start = today.replace(day=1)
        year_start = today.replace(month=1, day=1)

        def completed_sales_between(start_date):
            return Q(
                recorded_sales__status=SaleOrder.Status.COMPLETED,
                recorded_sales__created_at__date__range=(start_date, today),
            )

        salespeople = get_user_model().objects.filter(
            role=get_user_model().Role.SALESPERSON,
        ).annotate(
            daily_sales_count=Count(
                'recorded_sales',
                filter=completed_sales_between(today),
            ),
            daily_revenue=Sum(
                'recorded_sales__total_amount',
                filter=completed_sales_between(today),
            ),
            weekly_sales_count=Count(
                'recorded_sales',
                filter=completed_sales_between(week_start),
            ),
            weekly_revenue=Sum(
                'recorded_sales__total_amount',
                filter=completed_sales_between(week_start),
            ),
            monthly_sales_count=Count(
                'recorded_sales',
                filter=completed_sales_between(month_start),
            ),
            monthly_revenue=Sum(
                'recorded_sales__total_amount',
                filter=completed_sales_between(month_start),
            ),
            annual_sales_count=Count(
                'recorded_sales',
                filter=completed_sales_between(year_start),
            ),
            annual_revenue=Sum(
                'recorded_sales__total_amount',
                filter=completed_sales_between(year_start),
            ),
        ).order_by('last_name', 'first_name', 'username')

        sales = SaleOrder.objects.select_related('recorded_by').prefetch_related('items__product')[:100]
        total_revenue = SaleOrder.objects.filter(status=SaleOrder.Status.COMPLETED).aggregate(s=Sum('total_amount'))['s'] or Decimal('0.00')
        return render(request, self.template_name, {
            'sales': sales,
            'total_revenue': total_revenue,
            'salespeople': salespeople,
            'report_date': today,
            'week_start': week_start,
            'month_start': month_start,
            'year_start': year_start,
        })