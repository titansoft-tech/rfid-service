from fastapi import APIRouter, status
from fastapi.responses import JSONResponse
from datetime import datetime, timezone
from src.services.rfid_manager import RFIDManager
from src.config import config

router = APIRouter()

@router.get("/health",
            tags=["Health"],
            summary="Health Check")
def health_check():
    """
    Performs a comprehensive health check on the service.
    - Checks if the service is running.
    - Checks the status of all connected RFID readers.
    - Monitors report freshness and reader health.
    - Provides reconnection status information.
    """
    reader_statuses = RFIDManager.get_status()
    
    # Determine overall health status
    overall_health = "healthy"
    unhealthy_readers = []
    warning_readers = []
    
    for name, reader_status in reader_statuses.items():
        if not reader_status["connected"]:
            overall_health = "unhealthy"
            unhealthy_readers.append(f"{name}: not connected")
        elif reader_status["report_health"] == "unhealthy":
            overall_health = "unhealthy"
            unhealthy_readers.append(f"{name}: no reports for {reader_status['seconds_since_last_report']:.1f}s")
        elif reader_status["report_health"] == "warning":
            if overall_health == "healthy":
                overall_health = "warning"
            warning_readers.append(f"{name}: no reports for {reader_status['seconds_since_last_report']:.1f}s")
    
    # Calculate summary statistics
    total_readers = len(reader_statuses)
    connected_readers = sum(1 for rs in reader_statuses.values() if rs["connected"])
    healthy_reports = sum(1 for rs in reader_statuses.values() if rs["report_health"] == "healthy")
    warning_reports = sum(1 for rs in reader_statuses.values() if rs["report_health"] == "warning")
    unhealthy_reports = sum(1 for rs in reader_statuses.values() if rs["report_health"] == "unhealthy")
    
    body = {
        "status": overall_health,
        "service": "rfid-service",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "monitoring": {
            "enabled": True,
            "config": {
                "healthy_threshold_sec": config.monitoring.healthy_report_threshold_sec,
                "warning_threshold_sec": config.monitoring.warning_report_threshold_sec,
                "reconnect_threshold_sec": config.monitoring.reconnect_threshold_sec,
                "auto_reconnect_enabled": config.monitoring.enable_auto_reconnect,
                "startup_grace_period_sec": config.monitoring.startup_grace_period_sec
            }
        },
        "summary": {
            "total_readers": total_readers,
            "connected_readers": connected_readers,
            "healthy_reports": healthy_reports,
            "warning_reports": warning_reports,
            "unhealthy_reports": unhealthy_reports
        },
        "readers": reader_statuses,
        "issues": {
            "unhealthy": unhealthy_readers,
            "warnings": warning_readers
        }
    }

    http_status = status.HTTP_200_OK if overall_health == "healthy" else status.HTTP_503_SERVICE_UNAVAILABLE
    return JSONResponse(content=body, status_code=http_status)