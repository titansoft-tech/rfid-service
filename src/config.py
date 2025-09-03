import os
from pathlib import Path
from typing import List, Dict, Optional, Any
import yaml
from pydantic import BaseModel, ValidationError

# Configuration Models
# Change RFIDDeviceConfig to:
class TagStorage(BaseModel):
    retention_sec: int
    tag_cleanup_task_sleep_sec: int


class MonitoringConfig(BaseModel):
    """
    Configuration for RFID reader monitoring and health checks
    """
    healthy_report_threshold_sec: int = 10
    warning_report_threshold_sec: int = 5
    enable_auto_reconnect: bool = True
    reconnect_threshold_sec: int = 15
    max_reconnect_attempts: int = 3
    reconnect_cooldown_sec: int = 30
    startup_grace_period_sec: int = 30


class RFIDDeviceConfig(BaseModel):
    """
    Configuration for a single RFID reader device. All fields are optional except name, type, and ip.
    """
    name: str
    type: str
    ip: str
    port: int = 5084
    antennas: List[int] = []
    tag_filter_prefixes: List[str] = []
    duration: int = 20
    disconnect_when_done: bool = False
    reconnect: bool = True
    tag_content_selector: Dict[str, bool] = {
        "EnableAntennaID": True,
        "EnableLastSeenTimestamp": True,
        "EnableTagSeenCount": True,
        "EnablePeakRSSI": True,
    }
    # Advanced optional RF parameters
    tx_power: Optional[int] = None  # dBm
    session: Optional[int] = None
    tag_population: Optional[int] = None
    start_inventory: Optional[bool] = None
    mode_identifier: Optional[int] = None
    # Add any additional fields as needed


class LoggingConfig(BaseModel):
    level: str
    file: Optional[str] = None
    max_size_mb: int
    backup_count: int

class ServiceConfig(BaseModel):
    name: str
    env: str
    version: str

class AppConfig(BaseModel):
    service: ServiceConfig
    logging: LoggingConfig
    rfid_devices: List[RFIDDeviceConfig]
    tag_storage: TagStorage
    monitoring: MonitoringConfig

class Config:
    _instance = None

    def __init__(self):
        self.config = self._load_config()

    @classmethod
    def get_config(cls) -> AppConfig:
        """
        Returns a singleton instance of the application configuration.
        """
        if not cls._instance:
            cls._instance = cls()
        return cls._instance.config

    def _load_config(self) -> AppConfig:
        """
        Load configuration from a YAML file.
        """
        base_dir = Path(__file__).parent

        # Allow override through environment variable
        config_file_env = os.getenv("CONFIG_FILE")
        if config_file_env:
            config_path = Path(config_file_env)
            if not config_path.is_absolute():
                config_path = base_dir / config_path
        else:
            config_path = base_dir / "config.yaml"

        if not config_path.exists():
            raise FileNotFoundError(f"Config file not found: {config_path}")

        with open(config_path, "r") as f:
            raw_config = yaml.safe_load(f)

        try:
            return AppConfig(**raw_config)
        except ValidationError as e:
            raise ValueError(f"Configuration error: {e}")

# Shortcut for accessing configuration
config = Config.get_config()