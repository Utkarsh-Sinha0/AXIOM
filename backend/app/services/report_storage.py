"""Compatibility re-export for app.services.report_storage"""
from app.application.services.report_storage import ReportStorage, ReportStorageError

ReportStorageService = ReportStorage

__all__ = ["ReportStorage", "ReportStorageService", "ReportStorageError"]
