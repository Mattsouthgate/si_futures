"""
Silver Futures Pattern Monitor - Backend
Complete production-ready version with candlestick chart and pattern highlighting
Author: Claude & Bob
Date: December 2024
"""

import os
from flask import Flask, jsonify, render_template, send_from_directory
from flask_cors import CORS
import threading
import sqlite3

from database import init_db
from market_data import fetch_and_analyze
from state import current_data
import config


app = Flask(__name__)
CORS(app)


@app.route('/favicon.ico')
def favicon():
    return send_from_directory(os.path.join(app.root_path, 'static'),
                            'favicon.ico', mimetype='image/vnd.microsoft.icon')

# ============ API ENDPOINTS ============ 

@app.route('/api/data')
def get_data():
    """Return current data for dashboard"""
    return jsonify(current_data)

@app.route('/api/toggle_demo', methods=['POST'])
def toggle_demo():
    """Toggle demo mode on/off"""
    config.DEMO_MODE = not config.DEMO_MODE
    print(f"{'' if config.DEMO_MODE else ''} Demo mode: {'ON' if config.DEMO_MODE else 'OFF'}")
    return jsonify({'demo_mode': config.DEMO_MODE})

@app.route('/api/stats')
def get_stats():
    """Return detailed pattern statistics"""
    conn = sqlite3.connect(config.DB_PATH)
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
