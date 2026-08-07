import random
import sqlite3

import pandas as pd
import pytest

import config
import market_data
import state
from tests import candles


# ---------- generate_demo_data (property-style invariants) ----------

def test_demo_data_invariants_hold_across_many_runs():
    random.seed(1234)
    for _ in range(50):
        df = market_data.generate_demo_data()
        assert len(df) == 50
        assert (df['High'] >= df[['Open', 'Close']].max(axis=1)).all()
        assert (df['Low'] <= df[['Open', 'Close']].min(axis=1)).all()
        assert 28.0 <= state.demo_price <= 33.0


def test_demo_price_clamped_from_extremes():
    random.seed(1)
    state.demo_price = 100.0
    market_data.generate_demo_data()
    assert state.demo_price <= 33.0

    state.demo_price = 1.0
    market_data.generate_demo_data()
    assert state.demo_price >= 28.0


# ---------- run_once ----------

class FakeTicker:
    """Configurable stand-in for yf.Ticker"""
    histories = {}
    infos = {}

    def __init__(self, symbol):
        self.symbol = symbol

    def history(self, **kwargs):
        result = self.histories.get(self.symbol, pd.DataFrame())
        if isinstance(result, Exception):
            raise result
        return result

    @property
    def info(self):
        return self.infos.get(self.symbol, {})


@pytest.fixture
def fake_yf(monkeypatch):
    FakeTicker.histories = {}
    FakeTicker.infos = {}
    monkeypatch.setattr(market_data.yf, 'Ticker', FakeTicker)
    return FakeTicker


def test_run_once_demo_mode_updates_state(temp_db, monkeypatch):
    config.DEMO_MODE = True
    monkeypatch.setattr(market_data.random, 'random', lambda: 0.5)  # no forced pattern
    monkeypatch.setattr(market_data.patterns, 'detect_patterns', lambda df: [])

    market_data.run_once()

    assert state.current_data['demo_mode'] is True
    assert state.current_data['market_status'] == 'DEMO MODE'
    assert state.current_data['price'] is not None
    assert len(state.current_data['ohlc']) == 50
    assert state.current_data['last_update'] is not None


def test_run_once_stores_detected_pattern(temp_db, monkeypatch):
    config.DEMO_MODE = True
    monkeypatch.setattr(market_data.random, 'random', lambda: 0.5)
    monkeypatch.setattr(market_data.patterns, 'detect_patterns',
                        lambda df: [('HAMMER', 'BULLISH')])
    tracked = []
    monkeypatch.setattr(market_data.patterns, 'track_confirmation',
                        lambda *args: tracked.append(args))

    market_data.run_once()

    conn = sqlite3.connect(temp_db)
    rows = conn.execute('SELECT pattern_type, status FROM patterns').fetchall()
    conn.close()
    assert rows == [('HAMMER', 'PENDING')]

    assert state.current_data['patterns'][0]['type'] == 'HAMMER'
    assert state.current_data['patterns'][0]['status'] == 'PENDING'
    assert state.current_data['stats']['pending'] == 1


def test_run_once_caps_in_memory_patterns_at_20(temp_db, monkeypatch):
    config.DEMO_MODE = True
    monkeypatch.setattr(market_data.random, 'random', lambda: 0.5)
    monkeypatch.setattr(market_data.patterns, 'detect_patterns',
                        lambda df: [('HAMMER', 'BULLISH')])
    monkeypatch.setattr(market_data.patterns, 'track_confirmation', lambda *a: None)

    state.current_data['patterns'] = [
        {'id': i, 'type': 'HAMMER', 'price': 30.0, 'time': '10:00:00',
         'status': 'FAILED', 'confirmationTime': 40, 'priceChange': 0.0}
        for i in range(20)]

    market_data.run_once()

    assert len(state.current_data['patterns']) == 20
    assert state.current_data['patterns'][0]['type'] == 'HAMMER'
    assert state.current_data['patterns'][0]['status'] == 'PENDING'
    assert state.current_data['patterns'][-1]['id'] == 18  # oldest evicted


def test_run_once_live_ticker_fallback_chain(temp_db, fake_yf, monkeypatch):
    config.DEMO_MODE = False
    fake_yf.histories = {
        'SI=F': RuntimeError('network down'),
        'SIL25.CMX': pd.DataFrame(),          # empty -> keep falling back
        'SI': candles.flat_df(n=15),          # third ticker succeeds
    }

    market_data.run_once()

    assert state.current_data['price'] == 30.05
    assert len(state.current_data['ohlc']) == 15


def test_run_once_market_closed_uses_info_price(temp_db, fake_yf):
    config.DEMO_MODE = False
    fake_yf.infos = {'SI=F': {'regularMarketPrice': 31.55}}

    market_data.run_once()

    assert state.current_data['price'] == 31.55
    assert state.current_data['last_update'].endswith('(Closed)')
    assert state.current_data['ohlc'] == []  # untouched


def test_run_once_no_data_at_all(temp_db, fake_yf):
    config.DEMO_MODE = False

    market_data.run_once()

    assert state.current_data['last_update'] == 'No Data'
    assert state.current_data['price'] is None
