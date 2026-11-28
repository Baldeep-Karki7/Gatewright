from shop.cart import total
from shop.prices import get_price


def receipt(cart):
    return f"Total: ${total(cart):.2f}"


def price_line(name):
    return f"{name}: {get_price(name)}"
