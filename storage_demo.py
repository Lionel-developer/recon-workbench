
from storage import init_db, save_scan
init_db()

hosts = [
    {
        "addresses": ["10.10.10.10"],
        "status": "up",
        "ports": []
    }
]

scan_id = save_scan(hosts)
print(f"Scan saved with ID: {scan_id}")