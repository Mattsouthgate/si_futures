# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Real-time COMEX silver futures pattern detection application with 40-second confirmation tracking. This is a Flask-based web application that monitors silver futures (SI=F) and detects candlestick patterns using TA-Lib, then tracks their confirmation over 40 seconds (4 x 10-second candles).

## Key Commands

### Setup
```bash
# Create and activate virtual environment
python -m venv .venv
source .venv/bin/activate  # Mac/Linux
.venv\Scripts\activate     # Windows

# Install dependencies
pip install flask flask-cors yfinance pandas numpy ta-lib
```

### Running the Application
```bash
# Start the Flask server (runs on port 5000)
python monitor.py

# Access dashboard at http://localhost:5000
```

### Database
- SQLite database auto-created at `patterns.db`
- No migrations needed - schema created on first run

## Architecture

### Backend Architecture (monitor.py)

**Threading Model:**
- Main Flask thread serves HTTP requests
- Background daemon thread (`fetch_and_analyze()`) runs every 30 seconds to fetch price data and detect patterns
- Individual daemon threads spawned for each pattern to track 40-second confirmation period

**Data Flow:**
1. Background thread fetches COMEX data via yfinance every 30 seconds
2. TA-Lib pattern detection runs on 50 most recent 1-minute candles
3. New patterns stored in SQLite database with PENDING status
4. Confirmation tracking thread sleeps 40 seconds, then checks price movement
5. Pattern updated to CONFIRMED ($0.10+ move in expected direction) or FAILED
6. Frontend polls `/api/data` endpoint every 5 seconds for updates

**Global State:**
- `current_data` dictionary holds all dashboard state (price, patterns, stats, OHLC data)
- `DEMO_MODE` boolean toggles between live data and simulated price movements
- Patterns list limited to last 20 entries to prevent unbounded memory growth

### Pattern Detection Logic

Located in `detect_patterns()` function (monitor.py:138-166):
- Requires minimum 10 candles for detection
- Uses TA-Lib functions: CDLHAMMER, CDLSHOOTINGSTAR, CDLENGULFING
- Only checks last candle for patterns (not entire history)
- Returns list of (pattern_type, direction) tuples

**Pattern Types:**
- HAMMER (bullish) - Long lower wick, small body at top
- SHOOTING_STAR (bearish) - Long upper wick, small body at bottom
- BULLISH_ENGULFING - Green candle completely engulfs previous red
- BEARISH_ENGULFING - Red candle completely engulfs previous green

### Confirmation Tracking

Located in `track_confirmation()` function (monitor.py:170-214):
- Sleeps for exactly 40 seconds after pattern detection
- Confirmation threshold: $0.10 movement in expected direction
- Updates database AND in-memory `current_data['patterns']` list
- Must update both locations to ensure consistency between persistence and live display

### Market Hours Logic

COMEX hours in GMT (monitor.py:98-134):
- Sunday: Opens 23:00 GMT
- Monday-Thursday: Continuous trading
- Friday: Closes 20:00 GMT
- Saturday: Closed all day

When markets closed, yfinance returns empty dataframe - code falls back to `regularMarketPrice` or `previousClose` from ticker info.

### Demo Mode

Located in `generate_demo_data()` (monitor.py:64-94):
- Random walk price simulation with trend reversals
- Generates 50 synthetic OHLC candles
- Occasionally forces pattern detection (8% chance per cycle)
- Price bounded between $28-$33

## Frontend Architecture (templates/index.html)

**Technologies:**
- Tailwind CSS for styling
- Chart.js for candlestick visualization
- Vanilla JavaScript (no frameworks)

**Key Functions:**
- `updateDashboard()` - Polls `/api/data` every 5 seconds
- `createChart()` - Renders candlestick chart with pattern highlighting
- `toggleDemo()` - POST to `/api/toggle_demo` endpoint

**Visual Indicators:**
- Yellow pulsing dot = PENDING pattern (checking confirmation)
- Green dot = CONFIRMED pattern
- Red dot = FAILED pattern

## API Endpoints

- `GET /` - Serves dashboard HTML
- `GET /api/data` - Returns current_data dict (price, patterns, stats, OHLC, market status)
- `POST /api/toggle_demo` - Toggles DEMO_MODE flag
- `GET /api/stats` - Returns per-pattern success rate statistics from database

## Database Schema

Single table: `patterns`
```sql
id INTEGER PRIMARY KEY AUTOINCREMENT
timestamp TEXT
pattern_type TEXT (HAMMER, SHOOTING_STAR, BULLISH_ENGULFING, BEARISH_ENGULFING)
price REAL
status TEXT (PENDING, CONFIRMED, FAILED)
confirmation_time INTEGER (always 40 seconds)
price_change REAL
timeframe TEXT (always '1min')
```

## Important Implementation Details

**Thread Safety:**
- Database connections are NOT shared across threads (each thread creates its own)
- Global `current_data` dict is modified by background threads without locks - this works because Python dict operations are atomic and GIL protects against corruption
- If adding complex multi-step updates to `current_data`, consider adding threading.Lock

**Error Handling:**
- yfinance can fail silently or return empty data - always check `df.empty` before processing
- Multiple ticker symbols tried as fallback: SI=F, SIL25.CMX, SI
- Confirmation tracking wrapped in try/except to prevent thread crashes

**Performance Considerations:**
- OHLC data limited to last 50 candles to reduce payload size
- Patterns list limited to last 20 entries
- Background thread sleeps 30 seconds between cycles (not configurable)
- Each confirmation thread blocks for 40 seconds (NOT async)

## Dependencies

Required: flask, flask-cors, yfinance, pandas, numpy, ta-lib

**TA-Lib Installation (Critical):**
- Requires system library installation before Python package
- MacOS: `brew install ta-lib`
- Linux: `sudo apt-get install ta-lib`
- Windows: Download wheel from https://www.lfd.uci.edu/~gohlke/pythonlibs/#ta-lib

Without TA-Lib system library, `import talib` will fail even if pip package installs successfully.

## Common Modification Patterns

**Adding New Pattern:**
1. Add TA-Lib detection in `detect_patterns()`
2. Add pattern name to database inserts
3. Update frontend pattern display logic
4. Update README pattern list

**Changing Confirmation Rules:**
- Modify threshold in `track_confirmation()` (currently $0.10)
- Modify time period by changing `time.sleep(40)` duration

**Changing Data Fetch Frequency:**
- Modify `time.sleep(30)` in `fetch_and_analyze()` loop
- Note: Frontend polls every 5 seconds regardless of backend frequency
