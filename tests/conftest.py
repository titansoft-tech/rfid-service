import pytest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock
from fastapi.testclient import TestClient
from src.main import app
from src.models.tag_storage import TagStorage
from src.models.fx7500_reader import FX7500Reader
from src.services.rfid_manager import RFIDManager

@pytest.fixture
def test_client(mock_tag_storage):
    app.state.tag_storage = mock_tag_storage
    RFIDManager.set_app(app)
    return TestClient(app)

@pytest.fixture
def mock_tag_storage():
    return TagStorage(retention_seconds=60)

@pytest.fixture
def mock_reader_config():
    return {
        "name": "TEST_READER",
        "type": "FX7500",
        "ip": "127.0.0.1",
        "port": 5084,
        "antenna_map": {"1": "ant1"},
        "tag_filter_prefixes": ["TEST"],
        "mock": True
    }

# The mock_reader fixture sets up a reader with default (dummy) process_tag.
@pytest.fixture
def mock_reader(mock_reader_config):
    reader = FX7500Reader(mock_reader_config)
    reader.host = "127.0.0.1"
    reader.factory = MagicMock()
    reader.factory.tag_report_buffer = [{'EPC-96': b'TEST123'}]
    reader.factory.callbacks = []
    # Initially, provide a dummy process_tag; tests can override it.
    reader.process_tag = lambda tag, ip: {'epc': 'TEST123'}
    reader.connected = True  # Simulate successful connection
    return reader

@pytest.fixture
def sample_timestamp():
    # Returns a sample integer timestamp in microseconds.
    return int(datetime.now().timestamp() * 1000000)

@pytest.fixture
def sample_tag_report(sample_timestamp):
    # Returns a plain data object (via SimpleNamespace) mimicking a real tag report.
    return SimpleNamespace(
        peername=["127.0.0.1"],
        msgdict={
            "RO_ACCESS_REPORT": {
                "TagReportData": [{
                    "EPC-96": b"TEST123",
                    "AntennaID": [1],
                    "LastSeenTimestampUTC": [sample_timestamp],
                    "TagSeenCount": [5],
                    "PeakRSSI": [-55]
                }]
            }
        }
    )