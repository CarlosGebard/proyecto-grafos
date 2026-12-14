import json
from pathlib import Path

import geopandas as gpd
from shapely.geometry import Point, box

from src.visualization.web_layers import build_pilot


def write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value), encoding="utf-8")


def test_build_pilot_exports_exact_states_and_deterministic_mst(tmp_path: Path) -> None:
    output = tmp_path / "pilot"
    output.mkdir()
    gpd.GeoDataFrame(
        [
            {
                "id": "d1",
                "population": 10,
                "status": "covered",
                "geometry": box(-71, -34, -70.9, -33.9),
            },
            {
                "id": "d2",
                "population": 20,
                "status": "reachable",
                "geometry": box(-70.9, -34, -70.8, -33.9),
            },
        ],
        crs=4326,
    ).to_file(output / "demand.geojson", driver="GeoJSON")
    gpd.GeoDataFrame(
        [
            {
                "id": "a1",
                "radius_m": 6000,
                "constraint_status": "valid",
                "geometry": Point(-70.98, -33.95),
            },
            {
                "id": "a2",
                "radius_m": 12000,
                "constraint_status": "valid",
                "geometry": Point(-70.90, -33.95),
            },
            {
                "id": "a3",
                "radius_m": 30000,
                "constraint_status": "valid",
                "geometry": Point(-70.82, -33.95),
            },
        ],
        crs=4326,
    ).to_file(output / "candidates.geojson", driver="GeoJSON")
    write_json(
        output / "metrics.json",
        {
            "results": [
                {
                    "algorithm": "exact_connected",
                    "selected": ["a1", "a2", "a3"],
                }
            ]
        },
    )
    write_json(
        output / "graph.json",
        {
            "coverage": {"a1": ["d1"], "a2": ["d1", "d2"], "a3": []},
            "population": {"d1": 10, "d2": 20},
        },
    )
    write_json(
        output / "connectivity.json",
        {"a1": ["a2", "a3"], "a2": ["a1", "a3"], "a3": ["a1", "a2"]},
    )
    write_json(
        output / "manifest.json",
        {
            "metric_crs": "EPSG:32719",
            "config": {},
            "study_bounds_wgs84": [-71, -34, -70.8, -33.9],
        },
    )

    manifest = build_pilot(
        output,
        include_viewsheds=False,
        selected_only=False,
        ghs=None,
        buildings=False,
        cache=tmp_path / "cache",
    )

    localities = gpd.read_file(output / "viz/localities.geojson")
    d2 = localities.set_index("locality_id").loc["d2"]
    assert d2["coverage_status"] == "reachable_uncovered"
    assert d2["serving_antennas"] == "a2"
    assert d2["serving_count"] == 1

    network = gpd.read_file(output / "viz/solution_network.geojson")
    links = network[network["feature_type"] == "link"]
    assert (links["is_mst"] == 1).sum() == 2
    assert (links["is_mst"] == 0).sum() == 1
    antenna = network[
        (network["feature_type"] == "antenna") & (network["antenna_id"] == "a2")
    ].iloc[0]
    assert antenna["unique_population"] == 20
    assert set(manifest["artifacts"]) == {
        "localities.geojson",
        "nominal_radii.geojson",
        "solution_network.geojson",
    }


def test_published_censo2024_benchmarks_are_unchanged() -> None:
    root = Path(__file__).resolve().parents[1] / "outputs"
    expected = {
        "biobio": (4156, 55, 2422),
        "metropolitana": (28736, 0, 2166),
        "yumbel-criterio": (11025, 3747, 21709),
    }
    for pilot, benchmark in expected.items():
        metrics = json.loads(
            (root / pilot / "metrics.json").read_text(encoding="utf-8")
        )
        result = next(
            item
            for item in metrics["results"]
            if item["algorithm"] == "exact_connected"
        )
        actual = (
            round(result["population_covered"]),
            round(result["population_uncovered_reachable"]),
            round(result["population_unreachable"]),
        )
        assert actual == benchmark
