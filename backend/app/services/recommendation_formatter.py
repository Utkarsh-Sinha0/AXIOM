"""Compatibility re-export for app.services.recommendation_formatter"""
from app.application.services.recommendation_formatter import (
    RecommendationFormatter,
    FormattedRecommendation,
    CostBenefitAnalysis,
)

__all__ = ["RecommendationFormatter", "FormattedRecommendation", "CostBenefitAnalysis"]
