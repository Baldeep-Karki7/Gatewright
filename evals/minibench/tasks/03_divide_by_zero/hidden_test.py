from calc import divide

def test_divide():
    assert divide(6, 3) == 2
    assert divide(1, 4) == 0.25
    assert divide(1, 0) is None
