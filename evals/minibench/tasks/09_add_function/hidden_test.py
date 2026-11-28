from text import is_palindrome, word_count

def test_is_palindrome():
    assert is_palindrome("racecar") is True
    assert is_palindrome("Never odd or even") is True
    assert is_palindrome("hello") is False

def test_word_count_still_works():
    assert word_count("a b c") == 3
