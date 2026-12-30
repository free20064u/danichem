# store/views.py
from urllib.parse import quote
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponseNotAllowed, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from inventory.models import Category, Product
from orders.models import SaleOrder, SaleOrderItem, StaffNotification
from .cart import SessionCart
from .forms import CheckoutForm


def home_and_catalog(request):
    today = timezone.localdate()
    categories = Category.objects.all()
    products = Product.objects.filter(is_active=True, expiry_date__gt=today).select_related('category')

    selected_slug = request.GET.get('category', '').strip()
    query = request.GET.get('q', '').strip()

    if selected_slug:
        products = products.filter(category__slug=selected_slug)
    if query:
        products = products.filter(Q(name__icontains=query) | Q(dosage_or_pack__icontains=query))

    return render(request, 'store/catalog.html', {
        'categories': categories,
        'products': products,
        'selected_slug': selected_slug,
        'query': query,
    })


def about_location(request):
    return render(request, 'store/about.html')


def cart_detail(request):
    cart = SessionCart(request)
    return render(request, 'store/cart.html', {
        'cart_items': cart.items(),
        'cart_total': cart.total_price,
    })


def cart_add(request, product_id):
    if request.method != 'POST':
        return HttpResponseNotAllowed(['POST'])

    wants_json = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    product = Product.objects.filter(pk=product_id, is_active=True).first()
    if product is None:
        if wants_json:
            return JsonResponse({'error': 'This product is no longer available.'}, status=404)
        return get_object_or_404(Product, pk=product_id, is_active=True)

    try:
        quantity = int(request.POST.get('quantity', 1))
    except (TypeError, ValueError):
        quantity = 0

    if quantity < 1:
        message = 'Choose a valid quantity.'
        if wants_json:
            return JsonResponse({'error': message}, status=400)
        messages.error(request, message)
        return redirect(request.META.get('HTTP_REFERER', 'store:catalog'))

    if product.stock_quantity < 1 or product.expiry_date <= timezone.localdate():
        message = 'This product is currently unavailable.'
        if wants_json:
            return JsonResponse({'error': message}, status=409)
        messages.error(request, message)
        return redirect(request.META.get('HTTP_REFERER', 'store:catalog'))

    cart = SessionCart(request)
    cart.add(product_id, quantity=quantity)
    if wants_json:
        return JsonResponse({
            'message': f'{product.name} added to your order.',
            'cart_count': cart.total_quantity,
            'item_quantity': cart.cart.get(str(product_id), 0),
        })

    messages.success(request, 'Item added to your order.')
    return redirect(request.META.get('HTTP_REFERER', 'store:catalog'))


def cart_update(request, product_id):
    if request.method == 'POST':
        cart = SessionCart(request)
        qty = int(request.POST.get('quantity', 0))
        cart.update(product_id, quantity=qty)
    return redirect('store:cart_detail')


@transaction.atomic
def checkout(request):
    cart = SessionCart(request)
    items = cart.items()
    if not items:
        messages.warning(request, 'Your cart is empty.')
        return redirect('store:catalog')

    if request.method == 'POST':
        form = CheckoutForm(request.POST)
        if form.is_valid():
            order = form.save(commit=False)
            order.channel = SaleOrder.Channel.ONLINE
            order.status = SaleOrder.Status.PENDING
            order.total_amount = cart.total_price
            order.save()

            for item in items:
                SaleOrderItem.objects.create(
                    order=order,
                    product=item['product'],
                    quantity=item['quantity'],
                    unit_price=item['product'].unit_price,
                )
            user_model = get_user_model()
            recipients = user_model.objects.filter(is_active=True).filter(
                Q(role__in=[user_model.Role.SALESPERSON, user_model.Role.ADMIN])
                | Q(is_superuser=True)
            )
            StaffNotification.objects.bulk_create([
                StaffNotification(recipient=recipient, order=order)
                for recipient in recipients
            ])
            cart.clear()
            return redirect('store:order_success', reference=order.reference)
    else:
        form = CheckoutForm()

    return render(request, 'store/checkout.html', {
        'form': form,
        'cart_items': items,
        'cart_total': cart.total_price,
    })


def order_success(request, reference):
    order = get_object_or_404(SaleOrder, reference=reference, channel=SaleOrder.Channel.ONLINE)
    wa_text = (
        f"Hello Danis Chemicals, I placed online order {order.reference} "
        f"(Total: GH₵ {order.total_amount}, Payment: {order.get_payment_method_display()})."
    )
    whatsapp_url = f"https://wa.me/233547905657?text={quote(wa_text)}"
    return render(request, 'store/order_success.html', {
        'order': order,
        'whatsapp_url': whatsapp_url,
    })