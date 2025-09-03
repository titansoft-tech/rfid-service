import pytest
from src.config import AppConfig, RFIDDeviceConfig, Config, TagStorage, MonitoringConfig, LoggingConfig, ServiceConfig
from pydantic import ValidationError

def test_valid_config():
    valid_config = {
        "service": {"name": "test", "env": "development", "version": "1.0"},
        "logging": {"level": "DEBUG", "file": "test.log", "max_size_mb": 1, "backup_count": 1},
        "tag_storage": {"retention_sec": 60, "tag_cleanup_task_sleep_sec": 5},
        "monitoring": {
            "healthy_report_threshold_sec": 10,
            "warning_report_threshold_sec": 5,
            "enable_auto_reconnect": True,
            "reconnect_threshold_sec": 15,
            "max_reconnect_attempts": 3,
            "reconnect_cooldown_sec": 30,
            "startup_grace_period_sec": 30
        },
        "rfid_devices": [{"name": "test_reader", "type": "FX7500", "ip": "192.168.1.100"}]
    }

    config = AppConfig(**valid_config)
    assert config.service.name == "test"
    assert len(config.rfid_devices) == 1

def test_invalid_config():
    with pytest.raises(ValidationError):
        invalid_config = {
            "service": {"name": "test"},
            "logging": {"level": "DEBUG"}
        }
        AppConfig(**invalid_config)

def test_config_singleton():
    config1 = Config.get_config()
    config2 = Config.get_config()
    assert config1 is config2