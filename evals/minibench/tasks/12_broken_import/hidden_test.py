import report

def test_line():
    assert report.line("tea", 2) == "tea: $2.00"
    assert report.line("cake", 3.5) == "cake: $3.50"
