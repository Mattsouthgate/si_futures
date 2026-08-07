import copy
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config
import state
from database import init_db


@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    """Point config.DB_PATH at a fresh temp database and initialize the schema"""
    db_path = str(tmp_path / 'test_patterns.db')
    monkeypatch.setattr(config, 'DB_PATH', db_path)
    init_db()
    return db_path


@pytest.fixture(autouse=True)
def reset_state():
    """Snapshot and restore all shared mutable state around every test"""
    saved_data = copy.deepcopy(state.current_data)
    saved_price = state.demo_price
    saved_trend = state.demo_trend
    saved_demo_mode = config.DEMO_MODE
    yield
    state.current_data.clear()
    state.current_data.update(saved_data)
    state.demo_price = saved_price
    state.demo_trend = saved_trend
    config.DEMO_MODE = saved_demo_mode
