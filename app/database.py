"""Database schema and initialization."""

import aiosqlite
from pathlib import Path


# SQL schema for the database
SCHEMA = """
-- Jobs table
CREATE TABLE IF NOT EXISTS jobs (
    job_id TEXT PRIMARY KEY,
    parent_directory TEXT NOT NULL,
    output_directory TEXT NOT NULL,
    quality INTEGER NOT NULL,
    status TEXT NOT NULL,
    total_images INTEGER NOT NULL,
    processed_images INTEGER NOT NULL,
    created_at TIMESTAMP NOT NULL,
    started_at TIMESTAMP,
    completed_at TIMESTAMP
);

-- Discovered images
CREATE TABLE IF NOT EXISTS images (
    job_id TEXT NOT NULL,
    relative_path TEXT NOT NULL,
    absolute_path TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    extension TEXT NOT NULL,
    completed BOOLEAN DEFAULT FALSE,
    completed_at TIMESTAMP,
    output_size_bytes INTEGER,
    error TEXT,
    PRIMARY KEY (job_id, relative_path),
    FOREIGN KEY (job_id) REFERENCES jobs(job_id)
);

-- Completed directories
CREATE TABLE IF NOT EXISTS completed_directories (
    job_id TEXT NOT NULL,
    directory_path TEXT NOT NULL,
    completed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (job_id, directory_path),
    FOREIGN KEY (job_id) REFERENCES jobs(job_id)
);

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
CREATE INDEX IF NOT EXISTS idx_images_job_id ON images(job_id);
CREATE INDEX IF NOT EXISTS idx_images_completed ON images(job_id, completed);
CREATE INDEX IF NOT EXISTS idx_completed_dirs_job_id ON completed_directories(job_id);
"""


async def init_database(db_path: str = "data/compressor.db") -> aiosqlite.Connection:
    """
    Initialize the database with schema and enable WAL mode.
    
    Args:
        db_path: Path to the SQLite database file
        
    Returns:
        Database connection
    """
    # Ensure the directory exists
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    
    # Connect to database
    db = await aiosqlite.connect(db_path)
    
    # Enable WAL mode for better concurrent access
    await db.execute("PRAGMA journal_mode=WAL")
    
    # Enable foreign keys
    await db.execute("PRAGMA foreign_keys=ON")
    
    # Create schema
    await db.executescript(SCHEMA)
    await db.commit()
    
    return db


async def get_database(db_path: str = "data/compressor.db") -> aiosqlite.Connection:
    """
    Get a database connection.
    
    Args:
        db_path: Path to the SQLite database file
        
    Returns:
        Database connection
    """
    db = await aiosqlite.connect(db_path)
    db.row_factory = aiosqlite.Row
    await db.execute("PRAGMA foreign_keys=ON")
    return db
