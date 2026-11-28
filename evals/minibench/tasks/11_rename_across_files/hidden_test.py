import app
import helpers

def test_renamed():
    assert helpers.total_price([1, 2]) == 3
    assert not hasattr(helpers, "calc_total"), "the old name must be gone"

def test_app_still_works():
    assert app.checkout([1, 2]) == "Total: 3"
