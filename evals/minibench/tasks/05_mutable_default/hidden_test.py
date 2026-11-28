from basket import add_item

def test_add_item():
    assert add_item("a") == ["a"]
    assert add_item("b") == ["b"]
    assert add_item("c", ["x"]) == ["x", "c"]
