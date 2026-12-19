import psutil
import time

def get_system_stats():
    """Mengambil penggunaan CPU, RAM, dan Disk secara real-time."""
    try:
        cpu = psutil.cpu_percent(interval=None)
        ram = psutil.virtual_memory().percent
        disk = psutil.disk_usage('/').percent
        return {
            "cpu": round(cpu, 1),
            "ram": round(ram, 1),
            "disk": round(disk, 1),
            "status": "OPTIMAL"
        }
    except Exception:
        return {"cpu": 0.0, "ram": 0.0, "disk": 0.0, "status": "ERROR"}
