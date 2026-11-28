from accounts import normalize_email

def test_normalize_email():
    assert normalize_email("  Bob@Example.com ") == "bob@example.com"
    assert normalize_email("ann@x.org") == "ann@x.org"
