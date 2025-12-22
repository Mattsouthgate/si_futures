# ============ GLOBAL STATE ============

current_data = {
    'price': None,
    'patterns': [],
    'stats': {'total': 0, 'confirmed': 0, 'failed': 0, 'pending': 0},
    'last_update': None,
    'demo_mode': False,
    'market_status': 'UNKNOWN',
    'ohlc': []  # OHLC candlestick data
}

# Demo mode state
demo_price = 30.50
demo_trend = 1
