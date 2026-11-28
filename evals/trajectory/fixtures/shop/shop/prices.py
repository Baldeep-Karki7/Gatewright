PRICES = {"apple": 0.5, "bread": 2.0}


def get_price(name):
    return PRICES.get(name, 0.0)


def old_discount(price):
    return price * 0.9
