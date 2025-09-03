from typing import Dict, Type
from src.models.abstract_reader import RFIDReader
from src.models.fx7500_reader import FX7500Reader
from src.logger import logger

class RFIDReaderFactory:
    """Factory for creating RFID reader instances based on configuration"""
    
    _readers: Dict[str, Type[RFIDReader]] = {
        "FX7500": FX7500Reader
    }
    
    @classmethod
    def create_reader(cls, config: dict) -> RFIDReader:
        """Create an RFID reader instance from configuration"""
        reader_type = config.get('type')
        
        if not reader_type or reader_type not in cls._readers:
            available = ", ".join(cls._readers.keys())
            raise ValueError(f"Unsupported RFID reader type: {reader_type}. Available types: {available}")
        
        logger.info(f"Creating {reader_type} reader: {config['name']}")
        return cls._readers[reader_type](config)
    
    @classmethod
    def register_reader(cls, reader_type: str, reader_class: Type[RFIDReader]):
        """Register a new reader type dynamically"""
        cls._readers[reader_type] = reader_class
        logger.debug(f"Registered new reader type: {reader_type}")