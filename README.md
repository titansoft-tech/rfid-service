# RFID Service

![License](https://img.shields.io/badge/License-MIT-blue.svg)
![Python](https://img.shields.io/badge/Python-3.11-blue)
![Framework](https://img.shields.io/badge/FastAPI-0.115.x-009485)
![Tests](https://img.shields.io/badge/tests-13%20passing-brightgreen)

A FastAPI-based RFID reader service that provides robust hardware integration with automatic reconnection capabilities.

## Quickstart

### Local (no hardware)

1) Install dependencies

```bash
python -m venv .venv && .venv/Scripts/activate  # Windows PowerShell: .venv\\Scripts\\Activate.ps1
python -m pip install -U pip
pip install -r requirements.txt
```

2) Configure

```bash
copy src/config.example.yaml src/config.yaml   # Windows
# cp src/config.example.yaml src/config.yaml   # macOS/Linux
```

By default, the example config has no readers and auto-reconnect disabled, so the app runs without hardware.

3) Run the API

```bash
uvicorn src.main:app --reload --port 8003
```

4) Try endpoints

```bash
curl http://localhost:8003/health
curl http://localhost:8003/tags
```

5) Run tests

```bash
pytest -q
```

### Docker Compose

```bash
docker compose build
docker compose up -d

# Healthcheck
curl http://localhost:8003/health
```

To use real hardware, edit `src/config.yaml` and add your reader under `rfid_devices`.

## Features

- **Robust Hardware Integration**: Handles RFID reader initialization with proper error handling
- **Automatic Reconnection**: Monitors reader connections and automatically attempts reconnection with a fixed cooldown and small jitter
- **Race Condition Protection**: Prevents startup issues when hardware initializes slower than the service
- **Multiple Reader Support**: Supports multiple RFID readers simultaneously
- **Tag Filtering**: Configurable EPC prefix filtering
- **Health Monitoring**: Comprehensive health checks and status reporting

## Fixed Issues

### Race Condition After Power Loss

**Problem**: After power loss, the RFID service would start faster than the hardware, causing:
- Initialization failures that weren't retried
- Readers becoming permanently unavailable until service restart
- Warning messages about failed initialization

**Solution**: 
- Always register readers even if initial connection fails
- Enhanced connection monitoring with fixed cooldown retry (plus small jitter)
- Hardware initialization delays and connection timeouts
- Proper error handling and recovery mechanisms

## Configuration

### Hardware Initialization Settings

New configuration options in `config.yaml`:

```yaml
rfid_devices:
  - name: "RFID7500"
    type: "FX7500"
    ip: "192.168.1.253"
    port: 5084
    # Hardware initialization settings
    startup_delay: 5.0        # Wait time before connecting (seconds)
    connection_timeout: 15.0  # Connection timeout (seconds)
    # ... other settings
```

### Key Configuration Parameters

- `startup_delay`: Time to wait before attempting connection (allows hardware to initialize)
- `connection_timeout`: Maximum time to wait for connection establishment
- `tag_filter_prefixes`: List of valid EPC prefixes to filter tags
- `antennas`: List of active antenna IDs

## API Endpoints

### Health and Status

- `GET /health` - Comprehensive health check with reader status and monitoring
- `GET /readers/status` - Detailed reader status and configuration
- `GET /monitoring/status` - Detailed monitoring and report status

### Tag Operations

- `GET /tags` - Get all current tags from storage

## Connection Management

The service implements a sophisticated connection management system:

1. **Initialization**: All configured readers are registered, even if connection fails
2. **Monitoring**: Background task monitors all readers every 5 seconds (current configuration)
3. **Retry Logic**: Fixed cooldown between reconnection attempts with a small randomized jitter
4. **Rate Limiting**: Prevents excessive connection attempts
5. **Error Isolation**: One reader failure doesn't affect others

## Monitoring

### Connection Monitor Features

- **Fixed Cooldown + Jitter**: Each reconnection waits a configured cooldown plus a small randomized jitter
- **Status Tracking**: Tracks per-reader last report time, reader start time, reconnection attempt count, and last reconnection time
- **Error Logging**: Comprehensive error logging with stack traces
- **Health Reporting**: Real-time status via API endpoints

### Log Messages

Look for these log messages:

- `Reader {name} disconnected (attempt #{count}), waiting {delay}s before retry...`
- `Successfully reconnected to {name}`
- `Reconnection failed for {name}`
- `Rate limiting connection attempt to {name}`

### Process exit on maximum reconnection attempts

If a reader exceeds the configured maximum reconnection attempts, the service intentionally exits the process. When running under Docker with `restart: always`, this causes the container to restart automatically, helping recover from persistent faults.

## Troubleshooting

### Common Issues

1. **Hardware not ready after power loss**
   - Service now waits and retries automatically
   - Check `/readers/status` for connection attempts
   - Automatic reconnection is handled by the monitoring system

2. **Connection timeouts**
   - Increase `connection_timeout` in config
   - Increase `startup_delay` for slower hardware
   - Check network connectivity to reader IP

3. **Reader not found**
   - Verify reader configuration in `config.yaml`
   - Check if reader is properly registered in initialization

### Debug Commands

```bash
# Check service health
curl http://localhost:8003/health

# Get detailed reader status
curl http://localhost:8003/readers/status

# Get monitoring status
curl http://localhost:8003/monitoring/status

# Get current tags
curl http://localhost:8003/tags
```

## Docker Integration

The service runs in a Docker container with:
- Privileged mode for hardware access
- Proper network configuration
- Health checks
- Automatic restart on failure

```yaml
# docker-compose.yml
rfid-api:
  build: ./RFID
  ports:
    - "8003:8003"
  privileged: true
  healthcheck:
    test: ["CMD", "python3", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8003/health')"]
    interval: 10s
    timeout: 3s
    retries: 5
    start_period: 5s
```

## Architecture

### Service Structure

```
RFID/
├── src/
│   ├── main.py                 # FastAPI application & connection monitoring
│   │   └── rfid_manager.py     # Reader management & initialization
│   ├── models/
│   │   └── fx7500_reader.py    # FX7500 reader implementation (current model)
│   └── config.yaml             # Service configuration
└── requirements.txt
```

### Key Components

- **RFIDManager**: Handles reader registration, initialization, and callbacks
- **Connection Monitor**: Background task for automatic reconnection (fixed cooldown + jitter)
- **Reader Implementations**: Hardware-specific connection logic (currently FX7500)
- **Tag Storage**: In-memory tag storage with cleanup
