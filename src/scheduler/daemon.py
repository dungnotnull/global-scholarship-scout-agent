"""Scheduler daemon ? runs recurring crawl jobs and deadline alerts."""

from __future__ import annotations

import asyncio
import logging
import sys
from pathlib import Path

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from src.config import settings
from src.crawler.manager import CrawlerManager
from src.search.alert_manager import AlertManager
from src.storage.database import init_db

logger = logging.getLogger(__name__)


def run_crawl_job(source_name: str = "all") -> None:
    """Run a crawl job for the specified source (or all enabled sources)."""
    logger.info(f"Starting crawl job for: {source_name}")
    try:
        manager = CrawlerManager()
        if source_name == "all":
            results = asyncio.run(manager.crawl_all(enabled_only=True))
            for r in results:
                logger.info(f"  {r.source_name}: {r.status} ({r.records_normalized} normalized)")
        else:
            result = asyncio.run(manager.crawl_source(source_name))
            logger.info(f"  {result.source_name}: {result.status} ({result.records_normalized} normalized)")
    except Exception as e:
        logger.error(f"Crawl job failed: {e}")


def run_daily_crawl() -> None:
    """Daily crawl for high-frequency sources (opportunitydesk)."""
    run_crawl_job("opportunitydesk")


def run_weekly_crawl() -> None:
    """Weekly crawl for all enabled sources."""
    run_crawl_job("all")


def run_deadline_alerts() -> None:
    """Check for upcoming deadlines and optionally send email alerts."""
    logger.info("Checking deadline alerts...")
    try:
        am = AlertManager()
        alerts = am.check_deadlines(days_ahead=30)
        if alerts:
            logger.info(f"Found {len(alerts)} upcoming deadlines")
            formatted = am.format_alerts(alerts)
            print(formatted)
            if settings.alert_email_enabled:
                am.send_email_alerts(alerts)
        else:
            logger.info("No upcoming deadlines found")
    except Exception as e:
        logger.error(f"Deadline alert check failed: {e}")


def main() -> None:
    """Run the scheduler daemon."""
    logging.basicConfig(
        level=getattr(logging, settings.log_level, logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(settings.log_file) if settings.log_file else logging.NullHandler(),
        ],
    )

    # Ensure DB is initialized
    init_db(settings.db_path_resolved)

    scheduler = BlockingScheduler()

    # Daily crawl at configured hour (default 3 AM)
    scheduler.add_job(
        run_daily_crawl,
        trigger=CronTrigger(hour=settings.scheduler_daily_hour, minute=0),
        id="daily_crawl",
        name="Daily crawl (opportunitydesk)",
        replace_existing=True,
    )

    # Weekly crawl on configured day (default Monday at 4 AM)
    scheduler.add_job(
        run_weekly_crawl,
        trigger=CronTrigger(day_of_week=settings.scheduler_weekly_day, hour=4, minute=0),
        id="weekly_crawl",
        name="Weekly crawl (all sources)",
        replace_existing=True,
    )

    # Daily deadline check at 8 AM
    scheduler.add_job(
        run_deadline_alerts,
        trigger=CronTrigger(hour=8, minute=0),
        id="deadline_alerts",
        name="Daily deadline alerts",
        replace_existing=True,
    )

    logger.info("Scheduler started. Press Ctrl+C to exit.")
    logger.info(f"  Daily crawl: {settings.scheduler_daily_hour}:00")
    logger.info(f"  Weekly crawl: {settings.scheduler_weekly_day} at 04:00")
    logger.info(f"  Deadline alerts: 08:00")

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler stopped.")


if __name__ == "__main__":
    main()
