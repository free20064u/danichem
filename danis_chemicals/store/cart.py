# store/cart.py
from decimal import Decimal
from inventory.models import Product


class SessionCart:
    SESSION_KEY = 'danis_cart'

    def __init__(self, request):
        self.session = request.session
        cart = self.session.get(self.SESSION_KEY)
        if cart is None:
            cart = self.session[self.SESSION_KEY] = {}
        self.cart = cart

    def add(self, product_id, quantity=1):
        pid = str(product_id)
        product = Product.objects.get(pk=product_id, is_active=True)
        current_qty = self.cart.get(pid, 0)
        new_qty = min(current_qty + int(quantity), product.stock_quantity)
        if new_qty > 0:
            self.cart[pid] = new_qty
            self.save()

    def update(self, product_id, quantity):
        pid = str(product_id)
        qty = int(quantity)
        if qty <= 0:
            self.remove(product_id)
        else:
            product = Product.objects.get(pk=product_id, is_active=True)
            self.cart[pid] = min(qty, product.stock_quantity)
            self.save()

    def remove(self, product_id):
        pid = str(product_id)
        if pid in self.cart:
            del self.cart[pid]
            self.save()

    def clear(self):
        self.session[self.SESSION_KEY] = {}
        self.save()

    def save(self):
        self.session.modified = True

    def items(self):
        products = Product.objects.filter(id__in=self.cart.keys(), is_active=True)
        result = []
        for product in products:
            qty = min(self.cart[str(product.id)], product.stock_quantity)
            if qty > 0:
                result.append({
                    'product': product,
                    'quantity': qty,
                    'subtotal': product.unit_price * qty,
                })
        return result

    @property
    def total_quantity(self):
        return sum(self.cart.values())

    @property
    def total_price(self):
        return sum((item['subtotal'] for item in self.items()), Decimal('0.00'))