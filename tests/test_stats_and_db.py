import sqlite3

import state
import stats
from database import init_db


def test_init_db_creates_expected_schema(temp_db):
    conn = sqlite3.connect(temp_db)
    cols = [r[1] for r in conn.execute('PRAGMA table_info(patterns)')]
    conn.close()
    assert cols == ['id', 'timestamp', 'pattern_type', 'price', 'status',
                    'confirmation_time', 'price_change', 'timeframe']


def test_init_db_is_idempotent(temp_db):
    init_db()  # second run against the same file must not raise or wipe data
    conn = sqlite3.connect(temp_db)
    conn.execute('''INSERT INTO patterns (timestamp, pattern_type, price, status, timeframe)
                    VALUES ('10:00:00', 'HAMMER', 30.0, 'PENDING', '1min')''')
    conn.commit()
    init_db()
    count = conn.execute('SELECT COUNT(*) FROM patterns').fetchone()[0]
    conn.close()
    assert count == 1


def test_update_stats_counts_by_status(temp_db):
    conn = sqlite3.connect(temp_db)
    conn.executemany('''INSERT INTO patterns (timestamp, pattern_type, price, status, timeframe)
                        VALUES ('10:00:00', 'HAMMER', 30.0, ?, '1min')''',
                     [('CONFIRMED',), ('CONFIRMED',), ('FAILED',), ('PENDING',)])
    conn.commit()
    conn.close()

    stats.update_stats()

    assert state.current_data['stats'] == {
        'total': 4, 'confirmed': 2, 'failed': 1, 'pending': 1}


def test_update_stats_empty_db(temp_db):
    stats.update_stats()
    assert state.current_data['stats'] == {
        'total': 0, 'confirmed': 0, 'failed': 0, 'pending': 0}
