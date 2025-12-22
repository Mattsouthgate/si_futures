# Silver Futures Pattern Monitor

Real-time COMEX silver futures pattern detection with 40-second confirmation tracking.

## Features

- ✅ Real-time COMEX silver futures monitoring
- ✅ Candlestick pattern detection (Hammer, Shooting Star, Bullish/Bearish Engulfing)
- ✅ 40-second confirmation tracking (4 x 10-second candles)
- ✅ Live candlestick chart with pattern highlighting
- ✅ Demo mode for testing while markets are closed
- ✅ SQLite database for pattern history and analytics
- ✅ Audio alerts on new pattern detection
- ✅ Market hours display and status indicator

## Project Structure

```
si_futures/
├── monitor.py              # Python backend server
├── templates/
│   └── index.html         # Web dashboard frontend
└── patterns.db            # SQLite database (auto-created)
```

## Installation

### 1. Create virtual environment

```bash
# Using uv (recommended)
uv venv
source .venv/bin/activate  # Mac/Linux
.venv\Scripts\activate     # Windows

# Or using standard venv
python -m venv .venv
source .venv/bin/activate  # Mac/Linux
.venv\Scripts\activate     # Windows
```

### 2. Install dependencies

```bash
# Using uv
uv pip install flask flask-cors yfinance pandas numpy ta-lib

# Or using pip
pip install flask flask-cors yfinance pandas numpy ta-lib
```

### 3. Install TA-Lib (if needed)

**MacOS:**
```bash
brew install ta-lib
pip install ta-lib
```

**Linux:**
```bash
sudo apt-get install ta-lib
pip install ta-lib
```

**Windows:**
Download wheel from: https://www.lfd.uci.edu/~gohlke/pythonlibs/#ta-lib
```bash
pip install TA_Lib‑0.4.XX‑cpXX‑cpXX‑win_amd64.whl
```

## Usage

### Start the server

```bash
python monitor.py
```

### Open your browser

Navigate to: **http://localhost:5000**

### Demo Mode

Click the **"Demo Mode OFF"** button to enable demo mode. This generates realistic price movements and pattern detections for testing while markets are closed.

## COMEX Trading Hours (GMT)

- **Sunday:** Opens 11:00 PM
- **Monday-Thursday:** Continuous (11:00 PM - 10:00 PM next day)
- **Friday:** Closes 8:00 PM
- **Saturday:** Closed all day

## Pattern Detection

The system detects four candlestick patterns:

1. **Hammer** (Bullish) - Long lower wick, small body at top
2. **Shooting Star** (Bearish) - Long upper wick, small body at bottom
3. **Bullish Engulfing** - Green candle completely engulfs previous red candle
4. **Bearish Engulfing** - Red candle completely engulfs previous green candle

## Confirmation Rules

Each pattern is tracked for **40 seconds** (4 x 10-second candles):

- **CONFIRMED:** Price moves at least $0.10 in the expected direction
  - Bullish patterns: Price increases by $0.10+
  - Bearish patterns: Price decreases by $0.10+
- **FAILED:** Price does not meet the confirmation threshold

## Visual Indicators

- 🟡 **Yellow pulsing dot** on chart = Pattern detected, pending confirmation
- 🟢 **Green dot** on chart = Pattern confirmed
- 🔴 **Red dot** on chart = Pattern failed

## Database

All patterns are stored in `patterns.db` with:
- Pattern type
- Detection time
- Entry price
- Confirmation status
- Price change
- Timeframe

Use the `/api/stats` endpoint to analyze pattern success rates.

## API Endpoints

- `GET /` - Dashboard interface
- `GET /api/data` - Current price, OHLC data, and patterns
- `POST /api/toggle_demo` - Toggle demo mode
- `GET /api/stats` - Pattern statistics

## Troubleshooting

**No data received:**
- Markets may be closed (check trading hours)
- Enable demo mode for testing
- Check internet connection

**TA-Lib installation fails:**
- Follow platform-specific instructions above
- Check Python version (3.9-3.11 recommended)

**Port 5000 already in use:**
```python
# In monitor.py, change the last line:
app.run(debug=False, host='0.0.0.0', port=5001)
```

**Chart not displaying:**
- Check browser console for errors
- Ensure Chart.js libraries are loading
- Try disabling ad blockers

## Development

The system updates every:
- **30 seconds** - Fetches new price data and detects patterns
- **5 seconds** - Dashboard refreshes from backend
- **40 seconds** - Pattern confirmation tracking period

## License

MIT License - Free to use and modify

## Support

For issues or questions, check:
1. Python version (3.9-3.11)
2. All dependencies installed
3. Market hours (or use demo mode)
4. Terminal output for error messages
5. Browser console for frontend errors