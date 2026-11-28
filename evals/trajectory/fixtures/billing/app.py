from billing import format_price


def receipt(item, amount):
    return f"{item}: {format_price(amount)}"
