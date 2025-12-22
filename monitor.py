"""
Silver Futures Pattern Monitor - Backend
Complete production-ready version with candlestick chart and pattern highlighting
Author: Claude & Bob
Date: December 2024
"""

import os
from flask import Flask, jsonify, render_template, send_from_directory
from flask_cors import CORS
import yfinance as yf
import pandas as pd
import numpy as np
import talib
import sqlite3
from datetime import datetime, timedelta
import threading
import time
import random

app = Flask(__name__)
CORS(app)


# @app.route('/favicon.ico')
# def favicon():
#     return send_from_directory(os.path.join(app.root_path, 'static'),
#                             'favicon.ico', mimetype='image/vnd.microsoft.icon')


# ============ CONFIGURATION ============

DEMO_MODE = False  # Toggle via API endpoint

# ============ DATABASE ============

def init_db():
    """Initialize SQLite database for pattern storage"""
    conn = sqlite3.connect('patterns.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS patterns
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  timestamp TEXT,
                  pattern_type TEXT,
                  price REAL,
                  status TEXT,
                  confirmation_time INTEGER,
                  price_change REAL,
                  timeframe TEXT)''')
    conn.commit()
    conn.close()
    print("✓ Database initialized")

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

# ============ DEMO MODE ============

def generate_demo_data():
    """Generate realistic demo price data for testing"""
    global demo_price, demo_trend
    
    # Random walk with occasional trend reversals
    change = random.uniform(-0.15, 0.15)
    demo_price += change
    
    if random.random() > 0.95:
        demo_trend *= -1
    
    demo_price += demo_trend * 0.02
    demo_price = max(28.0, min(33.0, demo_price))
    
    # Create 50 OHLC candles
    data = []
    base = demo_price
    for i in range(50):
        open_price = base + random.uniform(-0.05, 0.05)
        close_price = open_price + random.uniform(-0.10, 0.10)
        high_price = max(open_price, close_price) + random.uniform(0, 0.08)
        low_price = min(open_price, close_price) - random.uniform(0, 0.08)
        data.append({
            'Open': open_price,
            'High': high_price,
            'Low': low_price,
            'Close': close_price
        })
        base = close_price
    
    return pd.DataFrame(data)

# ============ MARKET STATUS ============

def is_market_open():
    """Check if COMEX silver market is currently open (GMT)"""
    now = datetime.utcnow()
    weekday = now.weekday()  # 0=Monday, 6=Sunday
    hour = now.hour
    
    # COMEX hours: Sunday 23:00 GMT - Friday 20:00 GMT
    if weekday == 6:  # Sunday
        return hour >= 23
    elif weekday < 5:  # Monday-Thursday
        return True
    elif weekday == 4:  # Friday
        return hour < 20
    
    return False

def get_market_status():
    """Get human-readable market status"""
    if DEMO_MODE:
        return "DEMO MODE"
    
    if is_market_open():
        return "OPEN"
    
    now = datetime.utcnow()
    weekday = now.weekday()
    
    if weekday == 6 and now.hour < 23:  # Sunday before open
        next_open = now.replace(hour=23, minute=0, second=0)
        hours_until = (next_open - now).total_seconds() / 3600
        return f"CLOSED (Opens in {hours_until:.1f}h)"
    elif weekday == 5:  # Saturday
        return "CLOSED (Opens Sunday 11 PM GMT)"
    elif weekday == 4 and now.hour >= 20:  # Friday after close
        return "CLOSED (Opens Sunday 11 PM GMT)"
    
    return "CLOSED"

# ============ PATTERN DETECTION ============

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

# ============ CONFIRMATION TRACKING ============

def track_confirmation(pattern_id, entry_price, direction):
    """Track pattern for 40 seconds (4 x 10-second candles) to determine confirmation"""
    time.sleep(40)
    
    try:
        # Get current price after 40 seconds
        if DEMO_MODE:
            current_price = demo_price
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
        for p in current_data['patterns']:
            if p['id'] == pattern_id:
                p['status'] = 'CONFIRMED' if confirmed else 'FAILED'
                p['confirmationTime'] = 40
                p['priceChange'] = round(price_change, 2)
                break
        
        update_stats()
        
        status_symbol = "✓" if confirmed else "✗"
        print(f"{status_symbol} Pattern {pattern_id} {p['status']}: {direction} ${entry_price} → ${current_price} ({price_change:+.2f})")
        
    except Exception as e:
        print(f"Error tracking confirmation for pattern {pattern_id}: {e}")

# ============ STATISTICS ============

def update_stats():
    """Update statistics from database"""
    conn = sqlite3.connect('patterns.db')
    c = conn.cursor()
    
    c.execute("SELECT COUNT(*) FROM patterns")
    total = c.fetchone()[0]
    
    c.execute("SELECT COUNT(*) FROM patterns WHERE status = 'CONFIRMED'")
    confirmed = c.fetchone()[0]
    
    c.execute("SELECT COUNT(*) FROM patterns WHERE status = 'FAILED'")
    failed = c.fetchone()[0]
    
    c.execute("SELECT COUNT(*) FROM patterns WHERE status = 'PENDING'")
    pending = c.fetchone()[0]
    
    conn.close()
    
    current_data['stats'] = {
        'total': total,
        'confirmed': confirmed,
        'failed': failed,
        'pending': pending
    }

# ============ MAIN MONITORING LOOP ============

def fetch_and_analyze():
    """Main loop: fetch data and detect patterns every 30 seconds"""
    global DEMO_MODE
    
    print("Monitoring thread started")
    
    while True:
        try:
            current_data['demo_mode'] = DEMO_MODE
            current_data['market_status'] = get_market_status()
            
            if DEMO_MODE:
                # Demo mode: generate fake data
                df = generate_demo_data()
                current_price = df['Close'].iloc[-1]
            else:
                # Live mode: fetch real COMEX data
                tickers_to_try = ["SI=F", "SIL25.CMX", "SI"]
                df = None
                
                for ticker_symbol in tickers_to_try:
                    try:
                        ticker = yf.Ticker(ticker_symbol)
                        df = ticker.history(period="1d", interval="1m")
                        if not df.empty:
                            break
                    except:
                        continue
                
                # Handle market closed or no data
                if df is None or df.empty:
                    ticker = yf.Ticker("SI=F")
                    info = ticker.info
                    current_price = info.get('regularMarketPrice') or info.get('previousClose')
                    
                    if current_price:
                        current_data['price'] = round(current_price, 2)
                        current_data['last_update'] = datetime.now().strftime("%H:%M:%S") + " (Closed)"
                    else:
                        current_data['last_update'] = "No Data"
                    
                    time.sleep(30)
                    continue
                
                current_price = df['Close'].iloc[-1]
            
            # Update price and timestamp
            current_data['price'] = round(current_price, 2)
            current_data['last_update'] = datetime.now().strftime("%H:%M:%S")
            
            # Store OHLC data (last 50 candles)
            ohlc_data = []
            for idx, row in df.tail(50).iterrows():
                ohlc_data.append({
                    'open': round(row['Open'], 2),
                    'high': round(row['High'], 2),
                    'low': round(row['Low'], 2),
                    'close': round(row['Close'], 2)
                })
            current_data['ohlc'] = ohlc_data
            
            # Detect patterns
            patterns = detect_patterns(df)
            
            # Demo mode: occasionally force a pattern
            if DEMO_MODE and random.random() > 0.92:
                pattern_types = [
                    ('HAMMER', 'BULLISH'), 
                    ('SHOOTING_STAR', 'BEARISH'), 
                    ('BULLISH_ENGULFING', 'BULLISH'), 
                    ('BEARISH_ENGULFING', 'BEARISH')
                ]
                patterns = [random.choice(pattern_types)]
            
            # Store new patterns
            for pattern_type, direction in patterns:
                timestamp = datetime.now().strftime("%H:%M:%S")
                
                # Save to database
                conn = sqlite3.connect('patterns.db')
                c = conn.cursor()
                c.execute('''INSERT INTO patterns 
                             (timestamp, pattern_type, price, status, timeframe)
                             VALUES (?, ?, ?, 'PENDING', '1min')''',
                          (timestamp, pattern_type, current_price))
                pattern_id = c.lastrowid
                conn.commit()
                conn.close()
                
                # Add to in-memory list
                new_pattern = {
                    'id': pattern_id,
                    'type': pattern_type,
                    'price': round(current_price, 2),
                    'time': timestamp,
                    'status': 'PENDING',
                    'confirmationTime': None,
                    'priceChange': None
                }
                current_data['patterns'].insert(0, new_pattern)
                current_data['patterns'] = current_data['patterns'][:20]  # Keep last 20
                
                # Start confirmation tracking in background
                thread = threading.Thread(
                    target=track_confirmation,
                    args=(pattern_id, current_price, direction),
                    daemon=True
                )
                thread.start()
                
                print(f"🔔 Pattern detected: {pattern_type} at ${current_price:.2f}")
            
            # Update statistics
            update_stats()
            
        except Exception as e:
            print(f"Error in monitoring loop: {e}")
        
        time.sleep(30)  # Wait 30 seconds before next check

# ============ API ENDPOINTS ============

@app.route('/api/data')
def get_data():
    """Return current data for dashboard"""
    return jsonify(current_data)

@app.route('/api/toggle_demo', methods=['POST'])
def toggle_demo():
    """Toggle demo mode on/off"""
    global DEMO_MODE
    DEMO_MODE = not DEMO_MODE
    print(f"{'🎮' if DEMO_MODE else '📊'} Demo mode: {'ON' if DEMO_MODE else 'OFF'}")
    return jsonify({'demo_mode': DEMO_MODE})

@app.route('/api/stats')
def get_stats():
    """Return detailed pattern statistics"""
    conn = sqlite3.connect('patterns.db')
    c = conn.cursor()
    
    c.execute('''SELECT pattern_type, 
                        COUNT(*) as total,
                        SUM(CASE WHEN status = 'CONFIRMED' THEN 1 ELSE 0 END) as confirmed
                 FROM patterns 
                 WHERE status != 'PENDING'
                 GROUP BY pattern_type''')
    
    pattern_stats = []
    for row in c.fetchall():
        pattern_type, total, confirmed = row
        success_rate = (confirmed / total * 100) if total > 0 else 0
        pattern_stats.append({
            'pattern': pattern_type,
            'total': total,
            'confirmed': confirmed,
            'success_rate': round(success_rate, 1)
        })
    
    conn.close()
    
    return jsonify({'pattern_stats': pattern_stats})

@app.route('/')
def index():
    """Serve the dashboard HTML"""
    return render_template('index.html')

# ============ MAIN ============

if __name__ == '__main__':
    print("=" * 60)
    print("Silver Futures Pattern Monitor")
    print("COMEX SI=F • 40-Second Confirmation Tracking")
    print("=" * 60)
    
    # Initialize database
    init_db()
    
    # Start background monitoring thread
    print("Starting background monitoring...")
    monitor_thread = threading.Thread(target=fetch_and_analyze, daemon=True)
    monitor_thread.start()
    
    print("\n✓ Server ready!")
    print("📊 Dashboard: http://localhost:5000")
    print("Press Ctrl+C to stop\n")
    
    # Start Flask server
    app.run(debug=False, host='0.0.0.0', port=5000)