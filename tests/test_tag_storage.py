import time
from datetime import datetime, timedelta

def test_tag_storage_update(mock_tag_storage):
    test_tag = {"epc": "TEST123", "last_seen": datetime.now().timestamp()}
    mock_tag_storage.update_tags(test_tag)
    
    tags = mock_tag_storage.get_tags()
    assert len(tags) == 1
    assert tags[0]["epc"] == "TEST123"

def test_tag_cleanup(mock_tag_storage):
    old_tag = {
        "epc": "OLD123",
        "last_seen": (datetime.now() - timedelta(minutes=10)).timestamp()
    }
    
    mock_tag_storage.update_tags(old_tag)
    mock_tag_storage.cleanup()
    
    assert len(mock_tag_storage.get_tags()) == 0

def test_concurrent_access(mock_tag_storage):
    import threading
    
    def update_tags():
        for i in range(100):
            mock_tag_storage.update_tags({
                "epc": f"TEST{i}",  # Match filter prefix
                "last_seen": time.time()
            })
    
    threads = [threading.Thread(target=update_tags) for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    
    assert len(mock_tag_storage.get_tags()) == 100