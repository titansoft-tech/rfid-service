from fastapi import APIRouter
from datetime import datetime, timezone
from src.services.rfid_manager import RFIDManager
from src.logger import logger
from src.config import config

router = APIRouter()


@router.get("/tags")
async def get_tags():
    """Get all tags from storage, with a check on reader health."""
    if not RFIDManager.readers:
        logger.warning("No readers initialized, returning empty tag list.")
        return {"tags": []}

    # Optional: Check status of all readers and log a warning if any are down.
    for name, reader in RFIDManager.readers.items():
        if not reader.connected:
            logger.warning(f"Reader '{name}' is disconnected. Data might be stale.")

    tags = RFIDManager.tag_storage.get_tags() if RFIDManager.tag_storage else []
    return {"tags": tags}


@router.get("/readers/status")
async def get_readers_status():
    """Get detailed status of all configured readers"""
    readers_status = {}

    for name, reader in RFIDManager.readers.items():
        try:
            readers_status[name] = {
                "name": name,
                "type": reader.config.get('type', 'unknown'),
                "ip": reader.config.get('ip', 'unknown'),
                "port": reader.config.get('port', 5084),
                "connected": reader.connected,
                "status": reader.status,
                "last_connection_attempt": getattr(reader, '_last_connection_attempt', 0),
                "config": {
                    "startup_delay": reader.config.get('startup_delay', 2.0),
                    "connection_timeout": reader.config.get('connection_timeout', 10.0),
                    "antennas": reader.config.get('antennas', []),
                    "tag_filter_prefixes": reader.config.get('tag_filter_prefixes', [])
                }
            }
        except Exception as e:
            readers_status[name] = {
                "name": name,
                "error": str(e),
                "connected": False,
                "status": "error"
            }

    return {
        "readers": readers_status,
        "total_readers": len(RFIDManager.readers),
        "connected_readers": sum(1 for r in RFIDManager.readers.values() if r.connected),
        "timestamp": datetime.now(timezone.utc).isoformat()
    }


@router.get("/monitoring/status")
async def get_monitoring_status():
    """Get detailed monitoring and report status for all readers"""
    monitoring_data = {
        "config": {
            "enabled": config.monitoring.enable_auto_reconnect,
            "healthy_threshold_sec": config.monitoring.healthy_report_threshold_sec,
            "warning_threshold_sec": config.monitoring.warning_report_threshold_sec,
            "reconnect_threshold_sec": config.monitoring.reconnect_threshold_sec,
            "startup_grace_period_sec": config.monitoring.startup_grace_period_sec,
            "max_reconnect_attempts": config.monitoring.max_reconnect_attempts,
            "reconnect_cooldown_sec": config.monitoring.reconnect_cooldown_sec
        },
        "readers": RFIDManager.get_status(),
        "raw_data": {
            "last_report_times": {name: dt.isoformat() for name, dt in RFIDManager.last_report_times.items()},
            "reader_start_times": {name: dt.isoformat() for name, dt in RFIDManager.reader_start_times.items()},
            "reconnection_attempts": dict(RFIDManager.reconnection_attempts),
            "last_reconnect_time": {name: dt.isoformat() for name, dt in RFIDManager.last_reconnect_time.items()}
        },
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

    return monitoring_data


