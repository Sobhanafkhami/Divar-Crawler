"""Adapter and category registry for modular multi-source extensibility."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from backend.app.core.exceptions import CompliancePolicyError
from backend.app.crawler.adapters.divar_fixture import DivarFixtureAdapter
from backend.app.crawler.adapters.divar_ssr import DivarPublicSSRAdapter
from backend.app.crawler.base import SourceAdapter


@dataclass(frozen=True)
class CategoryMeta:
    """Metadata describing supported and roadmap property categories."""

    code: str
    label_en: str
    label_fa: str
    enabled_v1: bool


SUPPORTED_CATEGORIES: tuple[CategoryMeta, ...] = (
    CategoryMeta("apartment_sell", "Apartment Sale", "فروش آپارتمان", True),
    CategoryMeta("apartment_rent", "Apartment Rent (Roadmap)", "اجاره آپارتمان", False),
    CategoryMeta("apartment_mortgage", "Mortgage / Rahna (Roadmap)", "رهن کامل", False),
    CategoryMeta("villa_sell", "Villa / House Sale (Roadmap)", "فروش خانه و ویلا", False),
    CategoryMeta("commercial_sell", "Commercial Sale (Roadmap)", "فروش اداری و تجاری", False),
)


class AdapterRegistry:
    """Factory registry mapping adapter names to concrete SourceAdapter instances."""

    def __init__(self) -> None:
        self._factories: dict[str, Callable[[], SourceAdapter]] = {
            "divar_public_ssr": DivarPublicSSRAdapter,
            "divar_fixture": DivarFixtureAdapter,
        }

    def register(self, name: str, factory: Callable[[], SourceAdapter]) -> None:
        self._factories[name] = factory

    def create(self, name: str) -> SourceAdapter:
        factory = self._factories.get(name)
        if factory is None:
            raise CompliancePolicyError(f"Adapter '{name}' is not registered.")
        return factory()

    def available_adapters(self) -> list[str]:
        return sorted(self._factories.keys())
