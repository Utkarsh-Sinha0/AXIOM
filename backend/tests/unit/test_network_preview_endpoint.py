from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.main import app


SAMPLE_OSM_RESPONSE = {
    "elements": [
        {"type": "node", "id": 1, "lat": 12.9711, "lon": 77.5941},
        {"type": "node", "id": 2, "lat": 12.9712, "lon": 77.5942},
        {"type": "node", "id": 3, "lat": 12.9713, "lon": 77.5943},
        {"type": "node", "id": 4, "lat": 12.9714, "lon": 77.5944},
        {"type": "node", "id": 5, "lat": 12.9715, "lon": 77.5945},
        {"type": "node", "id": 6, "lat": 12.9716, "lon": 77.5946},
        {"type": "node", "id": 7, "lat": 12.9717, "lon": 77.5947},
        {
            "type": "way",
            "id": 100,
            "nodes": [1, 2, 3],
            "tags": {"highway": "primary", "name": "Primary Link", "lanes": "3"},
        },
        {
            "type": "way",
            "id": 101,
            "nodes": [3, 4, 5],
            "tags": {"highway": "secondary", "name": "Secondary Link", "lanes": "2"},
        },
        {
            "type": "way",
            "id": 102,
            "nodes": [6, 3, 7],
            "tags": {"highway": "service", "name": "Service Link", "lanes": "1"},
        },
    ]
}


def test_network_preview_returns_links_and_junctions():
    client = TestClient(app)
    with patch("app.interfaces.api.v1.endpoints.network.OSMClient.fetch_highways", new_callable=AsyncMock) as mock_fetch:
        with patch("app.interfaces.api.v1.endpoints.network.OSMClient.close", new_callable=AsyncMock) as mock_close:
            mock_fetch.return_value = SAMPLE_OSM_RESPONSE

            response = client.post(
                "/api/v1/network/preview",
                json={"lat": 12.9716, "lon": 77.5946, "radius_m": 800},
            )

            assert response.status_code == 200
            payload = response.json()
            assert payload["link_count"] >= 3
            assert payload["junction_count"] >= 1
            assert any(item["class"] == "primary" for item in payload["road_classes"])
            assert any(link["link_id"] == 100 for link in payload["links"])
            assert mock_close.await_count == 1


def test_network_preview_applies_road_class_filters():
    client = TestClient(app)
    with patch("app.interfaces.api.v1.endpoints.network.OSMClient.fetch_highways", new_callable=AsyncMock) as mock_fetch:
        with patch("app.interfaces.api.v1.endpoints.network.OSMClient.close", new_callable=AsyncMock):
            mock_fetch.return_value = SAMPLE_OSM_RESPONSE

            response = client.post(
                "/api/v1/network/preview",
                json={
                    "lat": 12.9716,
                    "lon": 77.5946,
                    "radius_m": 800,
                    "road_class_filters": {
                        "classes": ["primary"],
                        "include_service_roads": False,
                    },
                },
            )

            assert response.status_code == 200
            payload = response.json()
            assert payload["link_count"] == 1
            assert payload["links"][0]["highway_type"] == "primary"
