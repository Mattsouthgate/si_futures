# ============ PATTERN DETECTION & CONFIRMATION ============

import talib
import time
import sqlite3
import yfinance as yf

import config
import state
import stats

def detect_patterns(df):
    """Detect candlestick patterns using TA-Lib"""
    if len(df) < 10:  # Need minimum candles for pattern detection
        return []
    
    patterns_found = []
    
    # Extract OHLC data
    open_prices = df['Open'].values
    high_prices = df['High'].values
    low_prices = df['Low'].values
    close_prices = df['Close'].values
    
    # Detect patterns on last candle
    hammer = talib.CDLHAMMER(open_prices, high_prices, low_prices, close_prices)
    shooting_star = talib.CDLSHOOTINGSTAR(open_prices, high_prices, low_prices, close_prices)
    engulfing = talib.CDLENGULFING(open_prices, high_prices, low_prices, close_prices)
    
    # Check last candle for patterns
    if hammer[-1] != 0:
        patterns_found.append(('HAMMER', 'BULLISH'))
    if shooting_star[-1] != 0:
        patterns_found.append(('SHOOTING_STAR', 'BEARISH'))
    if engulfing[-1] > 0:
        patterns_found.append(('BULLISH_ENGULFING', 'BULLISH'))
    elif engulfing[-1] < 0:
        patterns_found.append(('BEARISH_ENGULFING', 'BEARISH'))
    
    return patterns_found

def track_confirmation(pattern_id, entry_price, direction):
    """Track pattern for 40 seconds (4 x 10-second candles) to determine confirmation"""
    time.sleep(40)
    
    try:
        # Get current price after 40 seconds
        if config.DEMO_MODE:
            current_price = state.demo_price
        else:
            ticker = yf.Ticker("SI=F")
            current_price = ticker.info.get('regularMarketPrice', entry_price)
        
        price_change = current_price - entry_price
        
        # Confirmation rules: $0.10 move in expected direction
        if direction == 'BULLISH':
            confirmed = price_change > 0.10
        else:
            confirmed = price_change < -0.10
        
        # Update database
        conn = sqlite3.connect('patterns.db')
        c = conn.cursor()
        c.execute('''UPDATE patterns
                     SET status = ?, confirmation_time = 40, price_change = ?
                     WHERE id = ?''',
                  ('CONFIRMED' if confirmed else 'FAILED', price_change, pattern_id))
        conn.commit()
        conn.close()
        
        # Update in-memory data
        for p in state.current_data['patterns']:
            if p['id'] == pattern_id:
                p['status'] = 'CONFIRMED' if confirmed else 'FAILED'
                p['confirmationTime'] = 40
                p['priceChange'] = round(price_change, 2)
                break
        
        stats.update_stats()
        
        status_symbol = "✓" if confirmed else "✗"
        print(f"{status_symbol} Pattern {pattern_id} {p['status']}: {direction} ${entry_price} → ${current_price} ({price_change:+.2f})")
        
    except Exception as e:
        print(f"Error tracking confirmation for pattern {pattern_id}: {e}")
