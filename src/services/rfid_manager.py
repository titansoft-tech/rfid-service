from typing import Dict, List
from fastapi import FastAPI
from src.config import config
from src.logger import logger
from datetime import datetime, timezone
from src.models.abstract_reader import RFIDReader
from src.models.rfid_factory import RFIDReaderFactory
import asyncio
import time
import os

class RFIDManager:
    readers: Dict[str, RFIDReader] = {}
    app: FastAPI = None  # Add class variable to hold app reference
    tag_storage = None  # Add direct storage reference
    connection_locks: Dict[str, asyncio.Lock] = {}
    
    # Report monitoring data
    last_report_times: Dict[str, datetime] = {}  # Track last report time per reader
    reader_start_times: Dict[str, datetime] = {}  # Track when reader started
    reconnection_attempts: Dict[str, int] = {}  # Track reconnection attempts per reader
    last_reconnect_time: Dict[str, datetime] = {}  # Track last reconnection attempt time
    
    @classmethod
    def set_app(cls, app: FastAPI):
        """Initialize from FastAPI app context"""
        cls.app = app
        cls.tag_storage = app.state.tag_storage if app else None

    @classmethod
    def tag_callback(cls, tag_report):
        logger.debug(f"Received tag_report from {tag_report.peername[0] if hasattr(tag_report, 'peername') else 'unknown'}")
        
        try:
            if not cls.readers or not cls.tag_storage:
                logger.warning("No readers or tag storage available")
                logger.info(f"Readers: {cls.readers}")
                logger.info(f"Tag storage: {cls.tag_storage}")
                return
            
            # Check if tag_report has the expected structure
            if not hasattr(tag_report, 'msgdict'):
                logger.error("tag_report missing msgdict attribute")
                return
            if 'RO_ACCESS_REPORT' not in tag_report.msgdict:
                logger.error("msgdict missing RO_ACCESS_REPORT key")
                return
                
            tag_data = tag_report.msgdict['RO_ACCESS_REPORT'].get('TagReportData', [])
            logger.debug(f"Processing tag report with {len(tag_data)} tags")
            
            # Get the reader that sent this report
            reader_ip = tag_report.peername[0] if hasattr(tag_report, 'peername') else None
            reader = None
            reader_name = None
            for name, r in cls.readers.items():
                if hasattr(r, 'host') and r.host == reader_ip:
                    reader = r
                    reader_name = name
                    break
            
            if not reader:
                logger.warning(f"Could not find reader for IP {reader_ip}")
                return
                
            # Update last report time for this reader (even if no tags)
            cls.last_report_times[reader_name] = datetime.now(timezone.utc)
            
            # Reset reconnection attempts counter on successful report
            if reader_name in cls.reconnection_attempts:
                if cls.reconnection_attempts[reader_name] > 0:
                    logger.info(f"Reader {reader_name} is sending reports again, resetting reconnection attempts")
                cls.reconnection_attempts[reader_name] = 0
                
            # Process each tag
            for tag in tag_data:
                processed_tag = reader.process_tag(tag, reader_ip)
                logger.debug(f"Processed tag in manager: {processed_tag}")
                
                # Filter out invalid tags based on configured EPC prefixes
                if not cls._is_valid_tag(processed_tag['epc']):
                    logger.debug(f"Tag {processed_tag['epc']} rejected by prefix filter")
                    continue
                
                # Store the tag
                if cls.tag_storage:
                    cls.tag_storage.update_tags(processed_tag)
                    logger.debug(f"Tag {processed_tag['epc']} stored successfully")
                else:
                    logger.warning("Tag storage not available")
                    
        except Exception as e:
            logger.exception(f"Error in tag_callback: {str(e)}")

    @classmethod
    async def initialize(cls):
        """Initialize readers using factory - always register readers even if connection fails"""
        logger.info("Starting RFID reader initialization...")
        
        for device in config.rfid_devices:
            try:
                # Always create and register the reader, even if connection fails
                reader = RFIDReaderFactory.create_reader(device.dict())
                cls.readers[device.name] = reader
                cls.connection_locks[device.name] = asyncio.Lock()
                cls.reader_start_times[device.name] = datetime.now(timezone.utc)
                cls.reconnection_attempts[device.name] = 0
                logger.info(f"Registered reader {device.name} ({device.type})")
                
                # Attempt initial connection
                await cls._attempt_reader_connection(device.name, reader)
                
            except Exception as e:
                logger.error(f"Reader {device.name} creation error: {str(e)}")
                # Continue with other readers even if one fails to create
        
        logger.info(f"Initialization complete. Registered {len(cls.readers)} readers")

    @classmethod
    async def _attempt_reader_connection(cls, name: str, reader: RFIDReader, is_retry: bool = False):
        """Attempt to connect to a reader with proper error handling"""
        try:
            logger.info(f"{'Retrying' if is_retry else 'Attempting'} connection to {name}...")
            # Serialize connect attempts per reader
            lock = cls.connection_locks.get(name)
            if lock is None:
                lock = asyncio.Lock()
                cls.connection_locks[name] = lock

            async with lock:
                # Try to connect
                await reader.connect()
                
                if reader.connected:
                    reader.register_callback(cls.tag_callback)
                    logger.info(f"Successfully connected to {name}")
                    return True
                else:
                    logger.warning(f"Connection to {name} failed - reader not connected")
                    return False
                
        except Exception as e:
            logger.error(f"Connection attempt to {name} failed: {str(e)}")
            return False

    @classmethod
    async def shutdown(cls):
        """Shutdown all RFID readers"""
        for name, reader in cls.readers.items():
            try:
                await reader.disconnect()
                logger.info(f"Successfully disconnected {name}")
            except Exception as e:
                logger.error(f"Error disconnecting {name}: {str(e)}")
        cls.readers.clear()
        cls.last_report_times.clear()
        cls.reader_start_times.clear()
        cls.reconnection_attempts.clear()
        cls.last_reconnect_time.clear()

    @classmethod
    def _is_valid_tag(cls, epc: str) -> bool:
        """Validate EPC against configured prefixes"""
        if not epc:
            logger.debug("Empty EPC, rejecting")
            return False
        
        # Get all configured prefixes from all devices
        all_prefixes = []
        for device in config.rfid_devices:
            all_prefixes.extend(device.tag_filter_prefixes)
        
        # If no prefixes are configured, accept all tags
        if not all_prefixes:
            logger.debug(f"No prefixes configured, accepting tag: {epc}")
            return True
        
        # Check if the tag matches any prefix
        for prefix in all_prefixes:
            if epc.startswith(prefix):
                logger.debug(f"Tag {epc} matches prefix {prefix}, accepting")
                return True
        
        logger.debug(f"Tag {epc} doesn't match any prefix {all_prefixes}, rejecting")
        return False
    
    @classmethod
    def get_status(cls):
        """Get current status of all readers with report monitoring"""
        now = datetime.now(timezone.utc)
        reader_statuses = {}
        
        for name, reader in cls.readers.items():
            # Get basic reader info
            reader_status = {
                "status": reader.status,
                "ip": reader.config['ip'],
                "connected": reader.connected,
                "last_seen": now.isoformat()
            }
            
            # Add monitoring information
            start_time = cls.reader_start_times.get(name)
            last_report = cls.last_report_times.get(name)
            
            if start_time:
                reader_status["start_time"] = start_time.isoformat()
                startup_elapsed = (now - start_time).total_seconds()
                reader_status["startup_elapsed_sec"] = startup_elapsed
                
                # Check if we're still in startup grace period
                in_grace_period = startup_elapsed < config.monitoring.startup_grace_period_sec
                reader_status["in_startup_grace_period"] = in_grace_period
            else:
                reader_status["start_time"] = None
                reader_status["startup_elapsed_sec"] = 0
                reader_status["in_startup_grace_period"] = False
            
            if last_report:
                reader_status["last_report_time"] = last_report.isoformat()
                seconds_since_report = (now - last_report).total_seconds()
                reader_status["seconds_since_last_report"] = seconds_since_report
                
                # Determine health status based on report freshness
                if not reader_status["in_startup_grace_period"]:
                    if seconds_since_report > config.monitoring.healthy_report_threshold_sec:
                        reader_status["report_health"] = "unhealthy"
                    elif seconds_since_report > config.monitoring.warning_report_threshold_sec:
                        reader_status["report_health"] = "warning"
                    else:
                        reader_status["report_health"] = "healthy"
                else:
                    reader_status["report_health"] = "startup_grace_period"
            else:
                reader_status["last_report_time"] = None
                reader_status["seconds_since_last_report"] = None
                reader_status["report_health"] = "no_reports_yet" if not reader_status["in_startup_grace_period"] else "startup_grace_period"
            
            # Add reconnection info
            reader_status["reconnection_attempts"] = cls.reconnection_attempts.get(name, 0)
            last_reconnect = cls.last_reconnect_time.get(name)
            if last_reconnect:
                reader_status["last_reconnect_time"] = last_reconnect.isoformat()
                reader_status["seconds_since_last_reconnect"] = (now - last_reconnect).total_seconds()
            else:
                reader_status["last_reconnect_time"] = None
                reader_status["seconds_since_last_reconnect"] = None
            
            reader_statuses[name] = reader_status
        
        return reader_statuses

    @classmethod
    async def check_and_handle_unhealthy_readers(cls):
        """Check for unhealthy readers and handle reconnection if configured"""
        if not config.monitoring.enable_auto_reconnect:
            return
        
        now = datetime.now(timezone.utc)
        
        for name, reader in cls.readers.items():
            start_time = cls.reader_start_times.get(name)
            last_report = cls.last_report_times.get(name)
            
            # Always attempt reconnection promptly if physically disconnected
            needs_reconnect = False
            if not reader.connected:
                needs_reconnect = True
            else:
                # If connected, use report freshness to judge health
                if last_report:
                    seconds_since_report = (now - last_report).total_seconds()
                    if seconds_since_report > config.monitoring.reconnect_threshold_sec:
                        needs_reconnect = True
                else:
                    # No reports received at all, and past grace period
                    if start_time and (now - start_time).total_seconds() > config.monitoring.startup_grace_period_sec:
                        needs_reconnect = True
            
            if needs_reconnect:
                await cls._handle_reader_reconnection(name, reader)

    @classmethod
    async def _handle_reader_reconnection(cls, name: str, reader: RFIDReader):
        """Handle reconnection logic for a specific reader"""
        now = datetime.now(timezone.utc)
        
        # Check if we're in cooldown period
        last_reconnect = cls.last_reconnect_time.get(name)
        if last_reconnect:
            seconds_since_reconnect = (now - last_reconnect).total_seconds()
            if seconds_since_reconnect < config.monitoring.reconnect_cooldown_sec:
                logger.debug(f"Reader {name} in reconnection cooldown ({seconds_since_reconnect:.1f}s)")
                return
        
        # Check if we've exceeded max attempts
        attempts = cls.reconnection_attempts.get(name, 0)
        if attempts >= config.monitoring.max_reconnect_attempts:
            logger.warning(f"Reader {name} exceeded max reconnection attempts ({attempts})")
            # Exit to allow Docker restart per policy
            try:
                logger.error(f"Max reconnection attempts reached for {name}. Exiting to allow Docker to restart the service.")
                os._exit(1)
            except Exception:
                return
        
        # Attempt reconnection with jittered backoff metadata
        logger.warning(f"Reader {name} appears unhealthy, attempting reconnection (attempt {attempts + 1})")
        cls.last_reconnect_time[name] = now
        cls.reconnection_attempts[name] = attempts + 1
        
        try:
            # Disconnect first on every retry to avoid socket races
            try:
                await reader.disconnect()
            except Exception as e:
                logger.debug(f"Disconnect before retry for {name} raised: {e}")

            # Add small randomized jitter to reduce sync across multiple readers
            # Base 1s + jitter up to 500ms
            import random
            base_delay_sec = 1.0
            jitter_sec = random.uniform(0.0, 0.5)
            await asyncio.sleep(base_delay_sec + jitter_sec)

            # Attempt reconnection
            success = await cls._attempt_reader_connection(name, reader, is_retry=True)
            
            if success:
                logger.info(f"Successfully reconnected reader {name}")
                # Reset the start time to restart grace period
                cls.reader_start_times[name] = now
            else:
                logger.error(f"Failed to reconnect reader {name}")
                # If we've just hit max attempts, trigger container restart by exiting
                if cls.reconnection_attempts.get(name, 0) >= config.monitoring.max_reconnect_attempts:
                    logger.error(f"Max reconnection attempts reached for {name}. Exiting to allow Docker to restart the service.")
                    try:
                        os._exit(1)  # Let Docker restart the container
                    except Exception:
                        pass
                
        except Exception as e:
            logger.exception(f"Error during reconnection attempt for reader {name}: {str(e)}")