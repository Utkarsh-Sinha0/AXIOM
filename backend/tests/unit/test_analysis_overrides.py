from app.interfaces.api.v1.endpoints.analysis import (
    RoadClassFiltersPayload,
    SegmentOverridesPayload,
    _build_extra_params,
)


def test_build_extra_params_includes_new_override_fields():
    payload = _build_extra_params(
        dataset_mode="external",
        road_class_filters=RoadClassFiltersPayload(
            classes=["primary", "secondary"],
            include_service_roads=False,
        ),
        segment_overrides=SegmentOverridesPayload(
            include_link_ids=[10, 12],
            exclude_link_ids=[20],
            include_junction_ids=[101],
            exclude_junction_ids=[109],
        ),
    )

    assert payload["dataset_mode"] == "external"
    assert payload["road_class_filters"] == {
        "classes": ["primary", "secondary"],
        "include_service_roads": False,
    }
    assert payload["segment_overrides"] == {
        "include_link_ids": [10, 12],
        "exclude_link_ids": [20],
        "include_junction_ids": [101],
        "exclude_junction_ids": [109],
    }


def test_shared_and_point_overrides_can_be_merged_with_point_precedence():
    shared = _build_extra_params(
        dataset_mode="external",
        road_class_filters=RoadClassFiltersPayload(classes=["primary"], include_service_roads=True),
        segment_overrides=SegmentOverridesPayload(include_link_ids=[1]),
    )
    point = _build_extra_params(
        dataset_mode="observed",
        segment_overrides=SegmentOverridesPayload(include_link_ids=[2, 3]),
    )
    merged = {**shared, **point}

    assert merged["dataset_mode"] == "observed"
    assert merged["road_class_filters"]["classes"] == ["primary"]
    assert merged["segment_overrides"]["include_link_ids"] == [2, 3]
