from abc import ABC, abstractmethod
from typing import Dict, List

class RFIDReader(ABC):
    @abstractmethod
    def __init__(self, config: dict):
        """Initialize with configuration"""
        
    @abstractmethod
    async def connect(self):
        """Connect to the RFID reader"""
        
    @abstractmethod
    async def disconnect(self):
        """Disconnect from the RFID reader"""
        
    @abstractmethod
    async def read_tags(self) -> List[Dict]:
        """Read available tags from the reader"""
    
    @abstractmethod
    def register_callback(self, callback):
        """Register tag report callback"""