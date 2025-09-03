from datetime import datetime
import pytest

@pytest.mark.asyncio
async def test_health_endpoint(test_client, mock_reader):
    # Register mock reader so health has a reader context
    from src.services.rfid_manager import RFIDManager
    RFIDManager.readers['TEST_READER'] = mock_reader
    response = test_client.get("/health")
    assert response.status_code == 200
    assert "readers" in response.json()

def test_tags_endpoint(test_client, mock_tag_storage):
    mock_tag_storage.update_tags({"epc": "TEST123", "last_seen": datetime.now().timestamp()})
    
    response = test_client.get("/tags")
    assert response.status_code == 200
    assert len(response.json()["tags"]) == 1

def test_invalid_endpoint(test_client):
    response = test_client.get("/invalid")
    assert response.status_code == 404