from shop.prices import get_price


def new_cart():
    return []


def add(cart, name, quantity=1):
    cart.append((name, quantity))


def total(cart):
    return sum(get_price(name) * quantity for name, quantity in cart)
