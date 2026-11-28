from greeting import greet

def test_greet():
    assert greet("Ann") == "Hello, Ann!"
    assert greet("Ann", punctuation="?") == "Hello, Ann?"
    assert greet("Bo", "...") == "Hello, Bo..."
