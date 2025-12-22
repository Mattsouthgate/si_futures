# ============ MARKET DATA ============

import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
import time
import random
import threading
import sqlite3

import config
import state
import patterns
import stats

# ============ DEMO MODE ============

def generate_demo_data():
    """Generate realistic demo price data for testing"""
    # Random walk with occasional trend reversals
    change = random.uniform(-0.15, 0.15)
    state.demo_price += change
    
    if random.random() > 0.95:
        state.demo_trend *= -1
    
    state.demo_price += state.demo_trend * 0.02
    state.demo_price = max(28.0, min(33.0, state.demo_price))
    
    # Create 50 OHLC candles
    data = []
    base = state.demo_price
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
    if config.DEMO_MODE:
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


# ============ MAIN MONITORING LOOP ============

def fetch_and_analyze():
    """Main loop: fetch data and detect patterns every 30 seconds"""
    print("Monitoring thread started")
    
    while True:
        try:
            state.current_data['demo_mode'] = config.DEMO_MODE
            state.current_data['market_status'] = get_market_status()
            
            if config.DEMO_MODE:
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
                        state.current_data['price'] = round(current_price, 2)
                        state.current_data['last_update'] = datetime.now().strftime("%H:%M:%S") + " (Closed)"
                    else:
                        state.current_data['last_update'] = "No Data"
                    
                    time.sleep(30)
                    continue
                
                current_price = df['Close'].iloc[-1]
            
            # Update price and timestamp
            state.current_data['price'] = round(current_price, 2)
            state.current_data['last_update'] = datetime.now().strftime("%H:%M:%S")
            
            # Store OHLC data (last 50 candles)
            ohlc_data = []
            for idx, row in df.tail(50).iterrows():
                ohlc_data.append({
                    'open': round(row['Open'], 2),
                    'high': round(row['High'], 2),
                    'low': round(row['Low'], 2),
                    'close': round(row['Close'], 2)
                })
            state.current_data['ohlc'] = ohlc_data
            
            # Detect patterns
            p = patterns.detect_patterns(df)
            
            # Demo mode: occasionally force a pattern
            if config.DEMO_MODE and random.random() > 0.92:
                pattern_types = [
                    ('HAMMER', 'BULLISH'), 
                    ('SHOOTING_STAR', 'BEARISH'), 
                    ('BULLISH_ENGULFING', 'BULLISH'), 
                    ('BEARISH_ENGULFING', 'BEARISH')
                ]
                p = [random.choice(pattern_types)]
            
            # Store new patterns
            for pattern_type, direction in p:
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
                state.current_data['patterns'].insert(0, new_pattern)
                state.current_data['patterns'] = state.current_data['patterns'][:20]  # Keep last 20
                
                # Start confirmation tracking in background
                thread = threading.Thread(
                    target=patterns.track_confirmation,
                    args=(pattern_id, current_price, direction),
                    daemon=True
                )
                thread.start()
                
                print(f"🔔 Pattern detected: {pattern_type} at ${current_price:.2f}")
            
            # Update statistics
            stats.update_stats()
            
        except Exception as e:
            print(f"Error in monitoring loop: {e}")
        
        time.sleep(30)  # Wait 30 seconds before next check
