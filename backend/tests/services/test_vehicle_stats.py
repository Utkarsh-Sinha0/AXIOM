"""
Tests for Vehicle Statistics Service

Sprint 3 Task S3-T5: Verify SIAM/RTO data integration and growth trends.
"""

import pytest
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch, MagicMock

from app.application.services.external.vehicle_stats import (
    VehicleStatsService,
    VehicleStats,
    VehicleCategory,
    DataSource,
    GrowthTrend,
    MOCK_DATA,
)


class TestVehicleCategory:
    """Tests for vehicle category enum."""

    def test_all_categories_defined(self):
        """Should have all standard Indian vehicle categories."""
        expected = [
            "two_wheeler",
            "three_wheeler",
            "passenger_car",
            "utility_vehicle",
            "commercial_vehicle",
            "multi_axle_vehicle",
        ]
        actual = [cat.value for cat in VehicleCategory]
        assert set(expected) == set(actual)


class TestMockData:
    """Tests for mock data structure."""

    def test_mock_data_has_states(self):
        """Mock data should have sample states."""
        assert "KA" in MOCK_DATA
        assert "MH" in MOCK_DATA
        assert "DL" in MOCK_DATA

    def test_mock_data_has_years(self):
        """Mock data should have multiple years."""
        assert 2023 in MOCK_DATA["KA"]
        assert 2024 in MOCK_DATA["KA"]

    def test_mock_data_has_categories(self):
        """Mock data should have all vehicle categories."""
        ka_2024 = MOCK_DATA["KA"][2024]
        for category in VehicleCategory:
            assert category in ka_2024


class TestVehicleStatsService:
    """Tests for VehicleStatsService class."""

    @pytest.fixture
    def service(self):
        """Create service with mock mode enabled."""
        return VehicleStatsService(use_mock=True)

    @pytest.mark.asyncio
    async def test_get_state_stats_known_state(self, service):
        """Should return stats for known state."""
        stats = await service.get_state_stats("KA", 2024)
        
        assert isinstance(stats, VehicleStats)
        assert stats.state_code == "KA"
        assert stats.year == 2024
        assert stats.source == DataSource.MOCK
        assert stats.total_registrations > 0

    @pytest.mark.asyncio
    async def test_get_state_stats_unknown_state(self, service):
        """Should generate synthetic data for unknown state."""
        stats = await service.get_state_stats("XX", 2024)
        
        assert isinstance(stats, VehicleStats)
        assert stats.state_code == "XX"
        assert stats.total_registrations > 0

    @pytest.mark.asyncio
    async def test_category_breakdown_present(self, service):
        """Stats should include category breakdown."""
        stats = await service.get_state_stats("MH", 2024)
        
        assert len(stats.category_breakdown) > 0
        for cat in stats.category_breakdown:
            assert isinstance(cat, VehicleCategory)
            assert stats.category_breakdown[cat] > 0

    @pytest.mark.asyncio
    async def test_yoy_growth_calculated(self, service):
        """Should calculate YoY growth when previous year data exists."""
        stats = await service.get_state_stats("KA", 2024)
        
        # KA has data for 2023 and 2024
        assert stats.yoy_growth_pct is not None
        assert isinstance(stats.yoy_growth_pct, float)

    @pytest.mark.asyncio
    async def test_caching(self, service):
        """Should cache results."""
        stats1 = await service.get_state_stats("KA", 2024)
        stats2 = await service.get_state_stats("KA", 2024)
        
        # Same object from cache
        assert stats1.fetched_at == stats2.fetched_at


class TestGrowthTrend:
    """Tests for growth trend analysis."""

    @pytest.fixture
    def service(self):
        return VehicleStatsService(use_mock=True)

    @pytest.mark.asyncio
    async def test_get_growth_trend(self, service):
        """Should calculate growth trend over multiple years."""
        trend = await service.get_growth_trend(
            "KA",
            VehicleCategory.TWO_WHEELER,
            start_year=2023,
            end_year=2024,
        )
        
        assert isinstance(trend, GrowthTrend)
        assert trend.category == VehicleCategory.TWO_WHEELER
        assert len(trend.years) == 2
        assert len(trend.registrations) == 2

    @pytest.mark.asyncio
    async def test_cagr_calculation(self, service):
        """CAGR should be calculated correctly."""
        trend = await service.get_growth_trend(
            "KA",
            VehicleCategory.PASSENGER_CAR,
            start_year=2023,
            end_year=2024,
        )
        
        assert isinstance(trend.cagr_pct, float)
        # Karnataka car registrations grew ~9% in mock data
        assert trend.cagr_pct > 0

    @pytest.mark.asyncio
    async def test_trend_direction(self, service):
        """Should determine trend direction."""
        trend = await service.get_growth_trend(
            "MH",
            VehicleCategory.TWO_WHEELER,
            start_year=2023,
            end_year=2024,
        )
        
        assert trend.trend_direction in ["increasing", "stable", "decreasing"]
        # Maharashtra two-wheelers are growing
        assert trend.trend_direction == "increasing"


class TestTrafficComposition:
    """Tests for traffic composition estimation."""

    @pytest.fixture
    def service(self):
        return VehicleStatsService(use_mock=True)

    @pytest.mark.asyncio
    async def test_estimate_traffic_composition(self, service):
        """Should estimate traffic composition with PCU factors."""
        composition = await service.estimate_traffic_composition("KA", 2024)
        
        assert isinstance(composition, dict)
        assert len(composition) > 0
        
        # All values should be percentages
        for cat, pct in composition.items():
            assert isinstance(cat, VehicleCategory)
            assert 0 <= pct <= 100

    @pytest.mark.asyncio
    async def test_composition_sums_to_100(self, service):
        """Composition percentages should sum to ~100%."""
        composition = await service.estimate_traffic_composition("DL", 2024)
        
        total = sum(composition.values())
        assert total == pytest.approx(100.0, rel=0.01)

    @pytest.mark.asyncio
    async def test_pcu_weighting_applied(self, service):
        """Heavy vehicles should have higher PCU weight."""
        composition = await service.estimate_traffic_composition("MH", 2024)
        
        # Despite fewer commercial vehicles, their PCU share should be notable
        assert composition[VehicleCategory.COMMERCIAL_VEHICLE] > 0


class TestRealAPIFallback:
    """Tests for real API fallback behavior."""

    @pytest.mark.asyncio
    async def test_vahan_fallback_to_mock(self):
        """Should fall back to mock when real API fails."""
        service = VehicleStatsService(use_mock=False)
        
        # Real API won't work in test environment, should fall back
        stats = await service.get_state_stats("KA", 2024)
        
        # Should still return valid data (from mock fallback)
        assert isinstance(stats, VehicleStats)
        assert stats.total_registrations > 0


class TestSyntheticDataGeneration:
    """Tests for synthetic data generation."""

    @pytest.fixture
    def service(self):
        return VehicleStatsService(use_mock=True)

    @pytest.mark.asyncio
    async def test_synthetic_data_scales_by_year(self, service):
        """Synthetic data should grow with year."""
        stats_2022 = await service.get_state_stats("ZZ", 2022)
        stats_2025 = await service.get_state_stats("ZZ", 2025)
        
        # 3% annual growth over 3 years
        assert stats_2025.total_registrations > stats_2022.total_registrations

    @pytest.mark.asyncio
    async def test_synthetic_data_has_all_categories(self, service):
        """Synthetic data should have all vehicle categories."""
        stats = await service.get_state_stats("YY", 2024)
        
        for cat in VehicleCategory:
            assert cat in stats.category_breakdown
            assert stats.category_breakdown[cat] > 0

