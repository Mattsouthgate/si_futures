# ============ STATISTICS ============

import sqlite3
import state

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
    
    state.current_data['stats'] = {
        'total': total,
        'confirmed': confirmed,
        'failed': failed,
        'pending': pending
    }
