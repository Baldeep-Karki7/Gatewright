TAX_RATE = 0.25


def add_tax(amount):
    return amount * (1 + TAX_RATE)


def format_price(amount):
    return f"${amount}"
