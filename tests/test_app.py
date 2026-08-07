import sqlite3

import pytest

import config
from app import app


@pytest.fixture
def client(temp_db):
    app.config['TESTING'] = True
    with app.test_client() as client:
        yield client


def _seed(db_path, rows):
    conn = sqlite3.connect(db_path)
    conn.executemany('''INSERT INTO patterns (timestamp, pattern_type, price, status, timeframe)
                        VALUES ('10:00:00', ?, 30.0, ?, '1min')''', rows)
    conn.commit()
    conn.close()


def test_api_data_returns_current_state(client):
    resp = client.get('/api/data')
    assert resp.status_code == 200
    data = resp.get_json()
    for key in ('price', 'patterns', 'stats', 'last_update', 'demo_mode',
                'market_status', 'ohlc'):
        assert key in data


def test_toggle_demo_flips_and_flips_back(client):
    original = config.DEMO_MODE
    resp = client.post('/api/toggle_demo')
    assert resp.status_code == 200
    assert resp.get_json()['demo_mode'] is (not original)
    assert config.DEMO_MODE is (not original)

    resp = client.post('/api/toggle_demo')
    assert resp.get_json()['demo_mode'] is original


def test_stats_empty_db(client):
    resp = client.get('/api/stats')
    assert resp.status_code == 200
    assert resp.get_json() == {'pattern_stats': []}


def test_stats_success_rate_excludes_pending(client, temp_db):
    _seed(temp_db, [
        ('HAMMER', 'CONFIRMED'),
        ('HAMMER', 'CONFIRMED'),
        ('HAMMER', 'FAILED'),
        ('HAMMER', 'PENDING'),          # must not count
        ('SHOOTING_STAR', 'FAILED'),
    ])
    stats = {s['pattern']: s for s in client.get('/api/stats').get_json()['pattern_stats']}

    assert stats['HAMMER']['total'] == 3
    assert stats['HAMMER']['confirmed'] == 2
    assert stats['HAMMER']['success_rate'] == 66.7
    assert stats['SHOOTING_STAR']['total'] == 1
    assert stats['SHOOTING_STAR']['confirmed'] == 0
    assert stats['SHOOTING_STAR']['success_rate'] == 0


def test_index_serves_dashboard(client):
    resp = client.get('/')
    assert resp.status_code == 200
    assert b'html' in resp.data.lower()


def test_favicon(client):
    assert client.get('/favicon.ico').status_code == 200
