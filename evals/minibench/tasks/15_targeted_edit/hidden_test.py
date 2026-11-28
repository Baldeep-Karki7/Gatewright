def test_guide_fixed_and_nothing_else_changed():
    with open("docs/guide.md") as f:
        text = f.read()
    assert text == (
        "# Guide\n\n"
        "After you place an order you will receive an email.\n"
        "Keep the email for your records.\n"
    )
