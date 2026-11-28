STOCK = {"pen": 10}


def add_stock(item, amount):
    STOCK[item] = STOCK.get(item, 0) + amount


def remove_stock(item, amount):
    if STOCK.get(item, 0) < amount:
        raise ValueError(f"not enough {item}")
    STOCK[item] -= amount
