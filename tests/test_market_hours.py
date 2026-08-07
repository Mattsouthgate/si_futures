from datetime import datetime

import pytest

import config
from market_data import get_market_status, is_market_open

# NOTE: current behaviour treats Mon-Thu as open 24h. Real COMEX has a daily
# maintenance halt (~22:00-23:00 GMT); if that gap is ever fixed, the
# Mon-Thu cases here must gain closed hours.

@pytest.mark.parametrize('when,expected', [
    (datetime(2026, 8, 3, 12, 0), True),    # Monday noon
    (datetime(2026, 8, 5, 3, 0), True),     # Wednesday early morning
    (datetime(2026, 8, 6, 23, 30), True),   # Thursday late night
    (datetime(2026, 8, 7, 19, 59), True),   # Friday just before close
    (datetime(2026, 8, 7, 20, 0), False),   # Friday at close
    (datetime(2026, 8, 7, 23, 0), False),   # Friday evening
    (datetime(2026, 8, 8, 12, 0), False),   # Saturday
    (datetime(2026, 8, 9, 22, 59), False),  # Sunday just before open
    (datetime(2026, 8, 9, 23, 0), True),    # Sunday at open
])
def test_is_market_open(when, expected):
    assert is_market_open(when) is expected


def test_status_demo_mode_wins():
    config.DEMO_MODE = True
    assert get_market_status(datetime(2026, 8, 8, 12, 0)) == 'DEMO MODE'


def test_status_open():
    config.DEMO_MODE = False
    assert get_market_status(datetime(2026, 8, 3, 12, 0)) == 'OPEN'


def test_status_saturday():
    config.DEMO_MODE = False
    status = get_market_status(datetime(2026, 8, 8, 12, 0))
    assert status == 'CLOSED (Opens Sunday 11 PM GMT)'


def test_status_friday_after_close():
    config.DEMO_MODE = False
    status = get_market_status(datetime(2026, 8, 7, 21, 0))
    assert status == 'CLOSED (Opens Sunday 11 PM GMT)'


def test_status_sunday_countdown():
    config.DEMO_MODE = False
    status = get_market_status(datetime(2026, 8, 9, 11, 0))
    assert status == 'CLOSED (Opens in 12.0h)'
