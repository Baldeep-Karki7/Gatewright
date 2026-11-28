from shop.prices import PRICES, get_price

def test_get_price():
    assert get_price("apple") == 0.5
    assert get_price("caviar") == 0.0
    assert PRICES == {"apple": 0.5, "bread": 2.0}
