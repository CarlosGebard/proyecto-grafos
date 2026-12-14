"""Parámetros explícitos compartidos por CLI y configuración TOML."""

import math
from dataclasses import dataclass

from src.visualization.palettes import PALETTES


@dataclass(frozen=True)
class AntennaClass:
    """Clase de potencia → radio efectivo (docs/referencias-potencia-antenas.md)."""

    name: str
    radius_m: float
    count: int

    def validate(self) -> None:
        if not self.name or not isinstance(self.name, str):
            raise ValueError("antenna_class.name debe ser un texto no vacío")
        if not math.isfinite(self.radius_m) or self.radius_m <= 0:
            raise ValueError(f"antenna_class '{self.name}': radius_m debe ser positivo")
        if type(self.count) is not int or self.count < 1:
            raise ValueError(f"antenna_class '{self.name}': count debe ser entero ≥ 1")


@dataclass(frozen=True)
class PipelineConfig:
    region: str = "biobio"
    bbox: tuple[float, ...] | None = None
    polygon: str | None = None
    center: tuple[float, float] | None = None
    study_size_m: float | None = None
    k: int = 5
    max_distance_m: float = 30000.0
    antenna_height_m: float = 30.0
    receiver_height_m: float = 1.5
    max_slope_deg: float = 30.0
    highsite_window_m: float = 1000.0
    candidate_separation_m: float = 1000.0
    sample_step_m: float | None = None
    dem_resolution_m: float | None = None
    dem_source: str = "alos"
    hypsometric_palette: str = "warm_humid"
    dem: str | None = None
    dem_label: str | None = None
    population: str | None = None
    population_source: str = "subdere_2017"
    population_field: str = "HABITANTES"
    id_field: str = "ID"
    layer: str | None = None
    data_dir: str = "data"
    output: str = "outputs/pilot"
    download_population: bool = False
    download_osm_roads: bool = False
    osm_roads: str | None = None
    prc_directory: str | None = None
    prc_mode: str = "screening"
    sensitive_directory: str | None = None
    exclude_water: bool = True
    water_file: str | None = None
    max_evaluations: int = 100_000
    free_variant: bool = (
        False  # correr también la cobertura libre (fuerza bruta Σ C(n,r))
    )
    gateways: tuple[str, ...] | None = None
    min_population: float | None = None
    antenna_classes: tuple[AntennaClass, ...] = ()
    max_candidates: int = 10_000
    max_pairs: int = 2_000_000
    max_dem_pixels: int = 10_000_000

    def validate(self) -> None:
        if type(self.free_variant) is not bool:
            raise ValueError("free_variant debe ser booleano")
        for name in (
            "k",
            "max_evaluations",
            "max_candidates",
            "max_pairs",
            "max_dem_pixels",
        ):
            value = getattr(self, name)
            if type(value) is not int or value < (0 if name == "k" else 1):
                raise ValueError(
                    f"{name} debe ser un entero {'no negativo' if name == 'k' else 'positivo'}"
                )
        for name in (
            "max_distance_m",
            "antenna_height_m",
            "receiver_height_m",
            "sample_step_m",
            "dem_resolution_m",
            "max_slope_deg",
            "highsite_window_m",
            "candidate_separation_m",
        ):
            value = getattr(self, name)
            if value is None and name in {"sample_step_m", "dem_resolution_m"}:
                continue
            minimum_ok = (
                value >= 0
                if name in {"antenna_height_m", "receiver_height_m"}
                else value > 0
            )
            if not math.isfinite(value) or not minimum_ok:
                raise ValueError(f"{name} inválido")
        if self.max_slope_deg >= 90:
            raise ValueError("max_slope_deg debe ser menor a 90 grados")
        if self.region not in {"biobio", "metropolitana"}:
            raise ValueError(
                "region debe ser biobio o metropolitana; usar bbox/polygon para otras áreas"
            )
        if self.dem_source not in {"alos", "copernicus"}:
            raise ValueError("dem_source debe ser alos o copernicus")
        if self.population_source not in {"subdere_2017", "ine_censo_2024"}:
            raise ValueError("population_source debe ser subdere_2017 o ine_censo_2024")
        if self.hypsometric_palette not in PALETTES:
            raise ValueError(
                f"hypsometric_palette debe ser una de {sorted(PALETTES)}; "
                f"recibió {self.hypsometric_palette!r}"
            )
        if (self.center is None) != (self.study_size_m is None):
            raise ValueError("center y study_size_m deben usarse juntos")
        if self.center is not None:
            if len(self.center) != 2 or not all(
                math.isfinite(value) for value in self.center
            ):
                raise ValueError("center requiere longitud y latitud finitas")
            longitude, latitude = self.center
            if not (-180 <= longitude <= 180 and -80 <= latitude <= 84):
                raise ValueError("center WGS84 inválido")
            if not math.isfinite(self.study_size_m) or self.study_size_m <= 0:
                raise ValueError("study_size_m debe ser positivo")
            if self.bbox is not None or self.polygon is not None:
                raise ValueError("center/study_size_m no se combinan con bbox/polygon")
        if self.prc_mode not in {"screening", "strict"}:
            raise ValueError("prc_mode debe ser screening o strict")
        if self.gateways is not None:
            if not self.gateways:
                raise ValueError(
                    "gateways vacío: omitir el campo si no se exige salida a Internet"
                )
            if len(set(self.gateways)) != len(self.gateways):
                raise ValueError("gateways contiene identificadores repetidos")
            if any(not gateway for gateway in self.gateways):
                raise ValueError("gateways contiene identificadores vacíos")
        if self.min_population is not None and (
            not math.isfinite(self.min_population) or self.min_population < 0
        ):
            raise ValueError("min_population debe ser un número finito no negativo")
        names = [antenna_class.name for antenna_class in self.antenna_classes]
        if len(names) != len(set(names)):
            raise ValueError("antenna_class con nombres repetidos")
        for antenna_class in self.antenna_classes:
            antenna_class.validate()
