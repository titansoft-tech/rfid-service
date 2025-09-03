from datetime import datetime, timezone
from sllurp.llrp import LLRPReaderConfig, LLRPReaderClient, LLRPReaderState
from .abstract_reader import RFIDReader
from src.logger import logger
import asyncio
import pprint
import traceback
import time


class FX7500Reader(RFIDReader):
    def __init__(self, config: dict):
        self.config = config
        self.connected = False
        self.reader = None
        self.tag_buffer = []
        self._running = False
        self._last_connection_attempt = 0
        self._min_retry_interval = 5  # Minimum seconds between connection attempts
        self._connect_in_flight = False

    @staticmethod
    def process_tag(tag, ip):
        """Process a tag from the reader and return a standardized dictionary"""
        try:
            raw_ts = tag.get('LastSeenTimestampUTC', None)
            
            return {
                'epc': tag.get('EPC-96', b'').decode(errors='ignore'),
                'antenna_id': tag.get('AntennaID', None),
                'last_seen': datetime.fromtimestamp(raw_ts / 1000000, tz=timezone.utc).isoformat() if raw_ts else None,
                'count': tag.get('TagSeenCount', 0),
                'rssi': tag.get('PeakRSSI', 0),
                'reader_ip': ip
            }
        except Exception as e:
            logger.error(f"Error in process_tag: {str(e)}")
            return {
                'epc': 'unknown',
                'reader_ip': ip,
                'last_seen': datetime.now(timezone.utc).isoformat(),
                'antenna_id': None,
                'count': 0,
                'rssi': 0
            }

    def _create_config(self):
        # Filter out unnecessary parameters for LLRPReaderConfig
        relevant_config_keys = [
            'duration',
            'antennas',
            'tx_power',
            'session',
            'tag_population',
            'disconnect_when_done',
            'start_inventory',
            'reconnect',
            'tag_content_selector',
            'mode_identifier'
        ]
        filtered_config = {key: self.config[key] for key in relevant_config_keys if key in self.config}
        logger.debug(f'filtered config for reader: {filtered_config}')
        return LLRPReaderConfig(filtered_config)

    async def connect(self):
        """Connect to the RFID reader using the sllurp API with improved error handling"""
        # Rate limiting - don't try to connect too frequently
        current_time = time.time()
        if current_time - self._last_connection_attempt < self._min_retry_interval:
            logger.debug(f"Rate limiting connection attempt to {self.config['name']} "
                        f"(last attempt {current_time - self._last_connection_attempt:.1f}s ago)")
            return
        
        if self._connect_in_flight:
            logger.debug(f"Connect already in flight for {self.config['name']}, skipping")
            return
        
        self._last_connection_attempt = current_time
        self._connect_in_flight = True
        
        try:
            self.host = self.config['ip']
            self.port = self.config.get('port', 5084)
            
            logger.info(f"Attempting to connect to {self.config['name']} at {self.host}:{self.port}")
            
            # Increase timeout for hardware that may be slow to respond
            connection_timeout = self.config.get('connection_timeout', 10.0)
            
            self._config = self._create_config()
            self.reader = LLRPReaderClient(self.host, self.port, self._config, timeout=connection_timeout)

            # Ensure we receive explicit disconnect notifications from sllurp
            # and only log (RFIDManager orchestrates reconnection)
            try:
                self.reader.add_disconnected_callback(self._disconnect_cb)
            except Exception as e:
                logger.debug(f"Failed to register disconnected callback: {e}")

            # Add startup delay to allow hardware to fully initialize
            startup_delay = self.config.get('startup_delay', 2.0)
            if startup_delay > 0:
                logger.info(f"Waiting {startup_delay}s for hardware initialization...")
                await asyncio.sleep(startup_delay)

            # Attempt connection with timeout
            await asyncio.wait_for(
                asyncio.to_thread(self.reader.connect), 
                timeout=connection_timeout
            )
            
            self.connected = True
            self._running = True
            logger.info(f"Successfully connected to {self.config['name']} at {self.host}:{self.port}")

        except asyncio.TimeoutError:
            self.connected = False
            logger.error(f"Connection timeout to {self.config['name']} at {self.host}:{self.port}")
            raise Exception(f"Connection timeout after {connection_timeout}s")
            
        except Exception as e:
            self.connected = False
            logger.error(f"Connection failed to {self.config['name']}: {str(e)}")
            logger.debug("Traceback: %s", traceback.format_exc())
            raise

        finally:
            self._connect_in_flight = False

    def _tag_report_cb(self, reader, tags):
        """Handle incoming tag reports"""
        try:
            logger.debug(f"=== _tag_report_cb called ===")
            logger.debug(f"FULL TAGS LIST: {pprint.pformat(tags)}")
            logger.debug(f"--- END OF TAGS LIST ---")
            reader_ip = reader._host  # your host string
            if len(tags):
                logger.info(f'Raw tags received from {self.host}: {len(tags)} tags')
                logger.debug('Raw tags details: %s', pprint.pformat(tags))
                
                for tag in tags:
                    raw = tag.get('EPC-96')
                    if not raw:
                        continue

                    # raw might be bytes or a str; decode if needed
                    epc = raw.decode() if isinstance(raw, (bytes, bytearray)) else raw

                    #if not any(epc.startswith(p) for p in VALID_PREFIXES):
                     #   print(f'EPC is bad, continue: {epc}')
                     #   continue

                    # now these come back as ints, not [int]
                    ant  = tag.get('AntennaID')
                    cnt  = tag.get('TagSeenCount')
                    rssi = tag.get('PeakRSSI')
                    ts_us = tag.get('LastSeenTimestampUTC')  # microseconds
                    dt    = datetime.fromtimestamp(ts_us / 1_000_000, tz=timezone.utc)
                    
                    logger.info(f'EPC: {epc}, AntennaID: {ant}, LastSeenTimestamp: {dt}, '
                            f'SeenCount: {cnt}, RSSI: {rssi}')
            else:
                logger.debug('No tags seen in this report.')
                
        except Exception as e:
            logger.exception(f"Error in _tag_report_cb: {str(e)}")


    def _inventory_start_cb(self, reader, state, host):
        """Handle inventory start event"""
        logger.info(f"Inventory started on {host}")

    def _disconnect_cb(self, reader):
        """Handle disconnection events"""
        self.connected = False
        # Warning-level log explicitly when sllurp notifies disconnect
        try:
            peer = getattr(reader, 'host', self.host)
        except Exception:
            peer = self.host
        logger.warning(f"SLLURP disconnected callback: reader at {peer} marked disconnected")
        # Do not auto-reconnect here; RFIDManager controls reconnection

    async def disconnect(self):
        """Disconnect from the RFID reader"""
        if self.reader:
            self._running = False
            try:
                await asyncio.to_thread(self.reader.disconnect)
            finally:
                self.connected = False
                logger.warning(f"Disconnected from {self.config['name']}")

    async def read_tags(self) -> list:
        """Return and clear the tag buffer"""
        tags = self.tag_buffer.copy()
        self.tag_buffer.clear()
        logger.debug(f"Reading tags from reader: {tags}")
        return tags

    @property
    def status(self):
        return "connected" if self.connected else "disconnected"

    def register_callback(self, callback):
        """Register external callback for tag reports"""
        # Initialize callbacks list if it doesn't exist
        if not hasattr(self, 'callbacks'):
            self.callbacks = []
            logger.debug(f"There are no callbacks registered for {self.host}")
        
        # Add the callback to our list
        self.callbacks.append(callback)
        logger.debug(f"appending callback for tag reports on {self.host}")
        
        # Create a wrapper that will call our callback with the expected format
        def wrapper(reader, tags):
            logger.debug(f"Wrapper called with {len(tags)} tags from {self.host}")
            try:
                # Create a structure similar to what RFIDManager.tag_callback expects
                from types import SimpleNamespace
                tag_report = SimpleNamespace(
                    peername=[self.host],  # Use the reader's host as peername
                    msgdict={
                        'RO_ACCESS_REPORT': {
                            'TagReportData': tags  # This will be empty list for empty reports
                        }
                    }
                )
                
                # Call the original callback - this will track empty reports too
                callback(tag_report)
                
            except Exception as e:
                logger.exception(f"Error in callback wrapper: {str(e)}")
        
        # Register the wrapper with the SLLURP reader
        # Note: We should only register the wrapper, not the internal _tag_report_cb
        if self.reader:
            self.reader.add_tag_report_callback(wrapper)
            logger.info(f"Registered callback for tag reports on {self.host}")
        else:
            logger.warning(f"Reader not initialized, cannot register callback")