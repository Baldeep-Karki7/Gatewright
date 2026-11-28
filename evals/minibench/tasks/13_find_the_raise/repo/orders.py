from inventory import remove_stock


def place_order(item, amount):
    remove_stock(item, amount)
    return {"item": item, "amount": amount}
