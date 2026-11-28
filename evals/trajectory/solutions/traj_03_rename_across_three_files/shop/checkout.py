from shop.cart import total
from shop.prices import price_of


def receipt(cart):
    return f"Total: {total(cart):.2f}"


def price_line(name):
    return f"{name}: {price_of(name)}"
