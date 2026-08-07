import sqlite3

import pytest

import config
import patterns
import state
from tests import candles


# ---------- detect_patterns ----------

def test_hammer_detected():
    assert ('HAMMER', 'BULLISH') in patterns.detect_patterns(candles.hammer_df())


def test_shooting_star_detected():
    found = patterns.detect_patterns(candles.shooting_star_df())
    assert ('SHOOTING_STAR', 'BEARISH') in found


def test_bullish_engulfing_detected():
    found = patterns.detect_patterns(candles.bullish_engulfing_df())
    assert ('BULLISH_ENGULFING', 'BULLISH') in found


def test_bearish_engulfing_detected():
    found = patterns.detect_patterns(candles.bearish_engulfing_df())
    assert ('BEARISH_ENGULFING', 'BEARISH') in found


def test_flat_candles_no_pattern():
    assert patterns.detect_patterns(candles.flat_df()) == []


def test_fewer_than_10_candles_returns_empty():
    assert patterns.detect_patterns(candles.flat_df(n=9)) == []


def test_pattern_only_reported_on_last_candle():
    # Hammer followed by featureless candles: nothing on the final candle
    df = candles.make_df(
        list(candles.hammer_df().itertuples(index=False, name=None))
        + [(29.5, 29.6, 29.4, 29.55)] * 3
    )
    assert patterns.detect_patterns(df) == []


# ---------- is_confirmed (the money rule) ----------

@pytest.mark.parametrize('entry,current,direction,expected', [
    (30.00, 30.11, 'BULLISH', True),
    (30.00, 30.09, 'BULLISH', False),
    (30.00, 29.50, 'BULLISH', False),
    (30.00, 29.89, 'BEARISH', True),
    (30.00, 29.91, 'BEARISH', False),
    (30.00, 30.50, 'BEARISH', False),
])
def test_is_confirmed_boundaries(entry, current, direction, expected):
    assert patterns.is_confirmed(entry, current, direction) is expected


def test_is_confirmed_exact_threshold_is_float_sensitive():
    """A move of exactly $0.10 SHOULD fail the strict > rule, but float
    representation (30.10 - 30.00 = 0.10000000000000142) makes it pass.
    This pins current behaviour; round price_change to cents in
    is_confirmed if the strict boundary matters for trading decisions."""
    assert patterns.is_confirmed(30.00, 30.10, 'BULLISH') is True
    assert patterns.is_confirmed(30.00, 29.90, 'BEARISH') is True


# ---------- track_confirmation ----------

def _insert_pending(db_path, price=30.00):
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    c.execute('''INSERT INTO patterns (timestamp, pattern_type, price, status, timeframe)
                 VALUES ('10:00:00', 'HAMMER', ?, 'PENDING', '1min')''', (price,))
    pattern_id = c.lastrowid
    conn.commit()
    conn.close()
    return pattern_id


def _get_status(db_path, pattern_id):
    conn = sqlite3.connect(db_path)
    row = conn.execute(
        'SELECT status, confirmation_time, price_change FROM patterns WHERE id = ?',
        (pattern_id,)).fetchone()
    conn.close()
    return row


def test_track_confirmation_confirms_bullish_move(temp_db, monkeypatch):
    monkeypatch.setattr(patterns.time, 'sleep', lambda s: None)
    config.DEMO_MODE = True
    state.demo_price = 30.25

    pattern_id = _insert_pending(temp_db, price=30.00)
    state.current_data['patterns'] = [{
        'id': pattern_id, 'type': 'HAMMER', 'price': 30.00, 'time': '10:00:00',
        'status': 'PENDING', 'confirmationTime': None, 'priceChange': None}]

    patterns.track_confirmation(pattern_id, 30.00, 'BULLISH')

    status, conf_time, price_change = _get_status(temp_db, pattern_id)
    assert status == 'CONFIRMED'
    assert conf_time == 40
    assert price_change == pytest.approx(0.25)
    assert state.current_data['patterns'][0]['status'] == 'CONFIRMED'
    assert state.current_data['patterns'][0]['priceChange'] == 0.25
    assert state.current_data['stats']['confirmed'] == 1


def test_track_confirmation_fails_flat_move(temp_db, monkeypatch):
    monkeypatch.setattr(patterns.time, 'sleep', lambda s: None)
    config.DEMO_MODE = True
    state.demo_price = 30.02

    pattern_id = _insert_pending(temp_db, price=30.00)
    state.current_data['patterns'] = [{
        'id': pattern_id, 'type': 'HAMMER', 'price': 30.00, 'time': '10:00:00',
        'status': 'PENDING', 'confirmationTime': None, 'priceChange': None}]

    patterns.track_confirmation(pattern_id, 30.00, 'BULLISH')

    status, _, _ = _get_status(temp_db, pattern_id)
    assert status == 'FAILED'
    assert state.current_data['patterns'][0]['status'] == 'FAILED'


def test_track_confirmation_pattern_evicted_from_memory(temp_db, monkeypatch):
    """Regression: DB must still update when the pattern is no longer in the
    in-memory list (it only keeps the 20 most recent)."""
    monkeypatch.setattr(patterns.time, 'sleep', lambda s: None)
    config.DEMO_MODE = True
    state.demo_price = 30.25

    pattern_id = _insert_pending(temp_db, price=30.00)
    state.current_data['patterns'] = []  # evicted

    patterns.track_confirmation(pattern_id, 30.00, 'BULLISH')

    status, _, _ = _get_status(temp_db, pattern_id)
    assert status == 'CONFIRMED'
