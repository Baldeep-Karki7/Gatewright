from formatter import money


def line(item, price):
    return f"{item}: {money(price)}"
