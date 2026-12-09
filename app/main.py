"""
FastAPI main application for Road Accident Detection System.
Entry point for the application with all route definitions.
"""
import logging
from pathlib import Path
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request, HTTPException, Depends
from fastapi.responses import HTMLResponse, FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from app.core.config import get_settings, create_directories
from app.db.database import init_db, check_db_connection, get_db
from app.core.sse import sse_manager, get_sse_manager
from app.api import upload, incidents, alerts

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Create directories on startup
create_directories()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Application lifespan manager.
    Handles startup and shutdown events.
    """
    # Startup
    logger.info("Starting Road Accident Detection System...")
    
    # Initialize database
    try:
        if init_db():
            logger.info("Database initialized successfully")
        else:
            logger.warning("Database initialization failed - will retry on first request")
    except Exception as e:
        logger.error(f"Database initialization error: {e}")
    
    # Check database connection
    if check_db_connection():
        logger.info("Database connection verified")
    else:
        logger.warning("Database connection not available - check configuration")
    
    yield
    
    # Shutdown
    logger.info("Shutting down Road Accident Detection System...")


# Create FastAPI application
app = FastAPI(
    title="Road Accident Detection System",
    description="AI-powered road accident detection using YOLOv8",
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files
app.mount("/static", StaticFiles(directory="app/static"), name="static")
app.mount("/media", StaticFiles(directory="app/media"), name="media")

# Setup Jinja2 templates
templates = Jinja2Templates(directory="app/templates")

# Include API routers
app.include_router(upload.router, prefix="/api", tags=["upload"])
app.include_router(incidents.router, prefix="/api", tags=["incidents"])
app.include_router(alerts.router, prefix="/api", tags=["alerts"])


@app.get("/", response_class=HTMLResponse, summary="Home page")
async def home(request: Request):
    """Serve the main dashboard page"""
    return templates.TemplateResponse("dashboard.html", {"request": request})


@app.get("/upload", response_class=HTMLResponse, summary="Upload page")
async def upload_page(request: Request):
    """Serve the upload page"""
    return templates.TemplateResponse("upload.html", {"request": request})


@app.get("/health", summary="Health check")
async def health_check(db = Depends(get_db)):
    """
    Health check endpoint.
    Returns status of application components.
    """
    status = {
        "status": "healthy",
        "database": "connected" if check_db_connection() else "disconnected",
        "version": "1.0.0"
    }
    
    # Check model status
    try:
        from app.core.detector import AccidentDetector
        settings = get_settings()
        detector = AccidentDetector(
            model_path=settings.MODEL_PATH,
            fallback_model_path=settings.FALLBACK_MODEL_PATH,
            confidence_threshold=settings.CONFIDENCE_THRESHOLD
        )
        model_info = detector.get_model_info()
        status["model"] = model_info
    except Exception as e:
        status["model"] = {"status": "error", "message": str(e)}
    
    return status


@app.get("/api/sse/alerts", summary="SSE endpoint for real-time alerts")
async def sse_alerts():
    """
    Server-Sent Events endpoint for real-time alert notifications.
    Clients can connect to this endpoint to receive instant alert updates.
    """
    manager = get_sse_manager()
    queue = await manager.connect()
    
    async def event_generator():
        try:
            async for event in manager.event_generator(queue):
                yield event
        except Exception as e:
            logger.error(f"SSE connection error: {e}")
            await manager.disconnect(queue)
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )


# Error handlers
@app.exception_handler(404)
async def not_found_handler(request: Request, exc: HTTPException):
    """Custom 404 handler"""
    return templates.TemplateResponse(
        "404.html",
        {"request": request, "detail": "Page not found"},
        status_code=404
    )


@app.exception_handler(500)
async def internal_error_handler(request: Request, exc: HTTPException):
    """Custom 500 handler"""
    logger.error(f"Internal server error: {exc}")
    return templates.TemplateResponse(
        "500.html",
        {"request": request, "detail": "Internal server error"},
        status_code=500
    )


if __name__ == "__main__":
    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level="info" if not settings.DEBUG else "debug"
    )
