def new_cart():
    return []


def add(cart, item):
    cart.append(item)


def remove(cart, item):
    cart.remove(item)


def size(cart):
    return len(cart)
