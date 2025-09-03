from fastapi import FastAPI, Depends, HTTPException, status
from contextlib import asynccontextmanager
from src.services.rfid_manager import RFIDManager
from src.models.tag_storage import TagStorage
from src.logger import logger
import asyncio
from datetime import datetime
from src.config import config
from src.models.abstract_reader import RFIDReader
from src.routes import health_router, api_router

async def tag_cleanup_task(app: FastAPI):
    """Background task for tag storage maintenance"""
    while True:
        await asyncio.sleep(config.tag_storage.tag_cleanup_task_sleep_sec)
        app.state.tag_storage.cleanup()
        logger.debug(f"Performed periodic tag storage cleanup every {config.tag_storage.tag_cleanup_task_sleep_sec}")


async def report_monitor_task(app: FastAPI):
    """Monitor RFID reader report freshness and handle reconnection if needed"""
    logger.info("Starting report monitor task")
    
    while True:
        # Check every 5 seconds (frequent enough to catch issues quickly)
        await asyncio.sleep(5)
        
        try:
            # Check for unhealthy readers and handle reconnection if configured
            await RFIDManager.check_and_handle_unhealthy_readers()
            
        except Exception as e:
            logger.error(f"Error in report monitor task: {str(e)}")
            # Don't let errors stop the monitoring loop
            continue


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize components
    app.state.tag_storage = TagStorage(retention_seconds=config.tag_storage.retention_sec)
    
    # Set the app reference in RFIDManager
    RFIDManager.set_app(app)
    
    # Start RFID readers
    await RFIDManager.initialize()
    
    # Start background tasks
    asyncio.create_task(tag_cleanup_task(app))
    asyncio.create_task(report_monitor_task(app))
    
    yield
    
    # Cleanup on shutdown
    await RFIDManager.shutdown()


app = FastAPI(lifespan=lifespan)
app.include_router(health_router)
app.include_router(api_router)


# API Endpoints moved to routes/api.py
