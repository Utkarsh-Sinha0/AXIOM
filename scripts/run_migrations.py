#!/usr/bin/env python3
"""
AXIOM Urban V3.0 - Database Migration Runner
Sprint 7: DevOps & Production Deployment - S7-T4

Automated database migration script for production deployments.
"""

import asyncio
import logging
import sys
import os
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

from alembic.config import Config
from alembic import command
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from app.core.config import get_settings

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class MigrationRunner:
    """Database migration runner for production deployments."""
    
    def __init__(self):
        self.settings = get_settings()
        self.alembic_cfg = Config("backend/alembic.ini")
        
    async def check_database_connection(self) -> bool:
        """Check if database is accessible."""
        try:
            engine = create_async_engine(self.settings.database_url)
            async with engine.begin() as conn:
                result = await conn.execute(text("SELECT 1"))
                await engine.dispose()
            logger.info("Database connection successful")
            return True
        except Exception as e:
            logger.error(f"Database connection failed: {e}")
            return False
    
    def get_current_revision(self) -> str:
        """Get current database revision."""
        try:
            command.current(self.alembic_cfg, verbose=True)
            return "success"
        except Exception as e:
            logger.error(f"Failed to get current revision: {e}")
            return "error"
    
    def upgrade_database(self, revision: str = "head") -> bool:
        """Upgrade database to specified revision."""
        try:
            logger.info(f"Upgrading database to revision: {revision}")
            command.upgrade(self.alembic_cfg, revision, verbose=True)
            logger.info("Database upgrade completed successfully")
            return True
        except Exception as e:
            logger.error(f"Database upgrade failed: {e}")
            return False
    
    def downgrade_database(self, revision: str) -> bool:
        """Downgrade database to specified revision."""
        try:
            logger.info(f"Downgrading database to revision: {revision}")
            command.downgrade(self.alembic_cfg, revision, verbose=True)
            logger.info("Database downgrade completed successfully")
            return True
        except Exception as e:
            logger.error(f"Database downgrade failed: {e}")
            return False
    
    def get_migration_history(self) -> bool:
        """Get migration history."""
        try:
            logger.info("Getting migration history")
            command.history(self.alembic_cfg, verbose=True)
            return True
        except Exception as e:
            logger.error(f"Failed to get migration history: {e}")
            return False
    
    async def run_migrations(self, action: str = "upgrade", revision: str = "head") -> bool:
        """Run database migrations."""
        logger.info(f"Starting migration process - Action: {action}, Revision: {revision}")
        
        # Check database connection
        if not await self.check_database_connection():
            logger.error("Cannot proceed with migrations - database connection failed")
            return False
        
        # Get current revision
        logger.info("Checking current database revision")
        current_rev = self.get_current_revision()
        
        if current_rev == "error":
            logger.error("Cannot proceed with migrations - failed to get current revision")
            return False
        
        # Run migration based on action
        if action == "upgrade":
            success = self.upgrade_database(revision)
        elif action == "downgrade":
            success = self.downgrade_database(revision)
        elif action == "current":
            success = self.get_migration_history()
        else:
            logger.error(f"Unknown migration action: {action}")
            return False
        
        if success:
            logger.info("Migration process completed successfully")
        else:
            logger.error("Migration process failed")
        
        return success


async def main():
    """Main migration runner."""
    import argparse
    
    parser = argparse.ArgumentParser(description="AXIOM Urban Database Migration Runner")
    parser.add_argument(
        "--action", 
        choices=["upgrade", "downgrade", "current"],
        default="upgrade",
        help="Migration action to perform"
    )
    parser.add_argument(
        "--revision",
        default="head",
        help="Target revision for migration"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be done without executing"
    )
    
    args = parser.parse_args()
    
    # Set environment variables if not set
    if not os.getenv("DATABASE_URL"):
        logger.error("DATABASE_URL environment variable is required")
        sys.exit(1)
    
    runner = MigrationRunner()
    
    if args.dry_run:
        logger.info("DRY RUN MODE - No changes will be applied")
        logger.info(f"Would execute: {args.action} to revision {args.revision}")
        return
    
    success = await runner.run_migrations(args.action, args.revision)
    
    if not success:
        logger.error("Migration failed")
        sys.exit(1)
    
    logger.info("Migration completed successfully")


if __name__ == "__main__":
    asyncio.run(main())
