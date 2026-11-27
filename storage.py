
import json
from datetime import datetime, timezone
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "data" / "recon.db"
def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    
    connection = sqlite3.connect(DB_PATH)
    
    try:
        connection.execute("""
                           create table if not exists scans (
                               id integer primary key,
                               created_at TEXT NOT NULL,
                               host_count integer not null check (host_count >= 0),
                               results_json text not null
                               )
                           """)
        
        connection.commit()
    finally:
        connection.close()
        
def save_scan(hosts):
    create_at = datetime.now(timezone.utc).isoformat()
    results_json = json.dumps(hosts)
    
    connection = sqlite3.connect(DB_PATH)
    try:
        
        cursor = connection.execute("""
                                    insert into scans (
                                        created_at,
                                        host_count,
                                        results_json
                                    )
                                    values (?, ?, ?)
                                    """, (create_at, 
                                          len(hosts), 
                                          results_json))
        connection.commit()
        return cursor.lastrowid
    except sqlite3.Error:
        connection.rollback()
        raise
    finally:
        connection.close()

def list_scans(limit=20):
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    
    try:
        rows = connection.execute("""
                                  select id, created_at, host_count
                                  from scans
                                  order by id desc
                                  limit ?
                                  """, (limit,)).fetchall()
        return[dict(row) for row in rows]
    finally:
        connection.close()
        
def get_scan(scan_id):
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    
    try:
        row = connection.execute("""
                                 select id, created_at, host_count, results_json
                                 from scans
                                 where id = ?
                                 """, (scan_id,)).fetchone()
        
        if row is None:
            return None
        
        scan = dict(row)
        scan["hosts"] = json.loads(scan.pop("results_json"))
        
        return scan
    finally:
        connection.close()
    
if __name__ == "__main__":
    init_db()
    print(f"Database ready at {DB_PATH}")