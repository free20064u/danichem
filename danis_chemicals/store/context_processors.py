# store/context_processors.py
from .cart import SessionCart


def store_context(request):
    cart = SessionCart(request)
    return {
        'cart_count': cart.total_quantity,
        'shop_whatsapp': '233547905657',  # Replace with Danis Chemicals' WhatsApp number
        'shop_phone': '+233547905657',
        'momo_merchant_number': '+233547905657 (Danis Chemicals)',
    }