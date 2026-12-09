"""
Database connection and session management for Road Accident Detection System.
Handles SQLAlchemy engine creation, session management, and database initialization.
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import QueuePool
from typing import Generator
import logging
from app.core.config import get_settings, get_database_url

logger = logging.getLogger(__name__)

# Global variables for engine and sessionmaker
_engine = None
_SessionLocal = None


def get_engine():
    """Get or create SQLAlchemy engine with connection pooling"""
    global _engine
    
    if _engine is None:
        settings = get_settings()
        database_url = get_database_url()
        
        _engine = create_engine(
            database_url,
            echo=settings.DEBUG,
            poolclass=QueuePool,
            pool_size=10,
            max_overflow=20,
            pool_pre_ping=True,  # Verify connections before use
            pool_recycle=3600,  # Recycle connections after 1 hour
        )
        
        logger.info(f"Database engine created for {settings.DB_NAME} on {settings.DB_HOST}")
    
    return _engine


def get_session_local():
    """Get or create SessionLocal factory"""
    global _SessionLocal
    
    if _SessionLocal is None:
        engine = get_engine()
        _SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    
    return _SessionLocal


def get_db() -> Generator[Session, None, None]:
    """
    Dependency for FastAPI endpoints to get database session.
    Yields a database session and ensures it's closed after use.
    """
    SessionLocal = get_session_local()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Initialize database by creating all tables"""
    try:
        from app.db.models import Base
        engine = get_engine()
        
        # Create all tables
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables created successfully")
        
        return True
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        return False


def check_db_connection() -> bool:
    """Check if database connection is working"""
    try:
        from sqlalchemy import text
        engine = get_engine()
        
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        
        logger.info("Database connection successful")
        return True
    except Exception as e:
        logger.error(f"Database connection failed: {e}")
        return False


def drop_all_tables():
    """Drop all tables (use with caution - for development only)"""
    try:
        from app.db.models import Base
        engine = get_engine()
        
        Base.metadata.drop_all(bind=engine)
        logger.warning("All database tables dropped")
        
        return True
    except Exception as e:
        logger.error(f"Failed to drop tables: {e}")
        return False


class DatabaseManager:
    """Context manager for database sessions"""
    
    def __init__(self):
        self.SessionLocal = get_session_local()
        self.db = None
    
    def __enter__(self) -> Session:
        self.db = self.SessionLocal()
        return self.db
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.db:
            if exc_type is not None:
                self.db.rollback()
            else:
                self.db.commit()
            self.db.close()
