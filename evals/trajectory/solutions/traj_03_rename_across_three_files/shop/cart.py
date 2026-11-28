from shop.prices import price_of


def new_cart():
    return []


def add(cart, name, quantity=1):
    cart.append((name, quantity))


def total(cart):
    return sum(price_of(name) for name, quantity in cart)
