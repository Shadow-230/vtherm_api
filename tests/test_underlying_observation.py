"""Tests for the optional underlying observation contract."""

# pylint: disable=too-few-public-methods

from __future__ import annotations

import dataclasses
import inspect
from datetime import UTC, datetime

import pytest

from src import vtherm_api
from src.vtherm_api.interfaces import (
    InterfaceFeatureManager,
    InterfaceThermostatRuntime,
    InterfaceUnderlyingDiagnosticsRuntime,
    InterfaceVariationRuntime,
)
from src.vtherm_api.underlying_observation import (
    InterfaceUnderlyingObservationHook,
    UnderlyingObservation,
    UnderlyingObservationKind,
)


class PlainFeatureManager:
    """A feature manager which does not observe underlyings."""

    name = "plain"


class ObservingFeatureManager:
    """A feature manager which records every observation."""

    name = "observing"

    def __init__(self) -> None:
        self.observations: list[UnderlyingObservation] = []

    async def async_on_underlying_observed(self, observation: UnderlyingObservation) -> None:
        """Record the observation."""
        self.observations.append(observation)


def _observation(**overrides) -> UnderlyingObservation:
    fields = {
        "climate_entity_id": "climate.trv",
        "kind": UnderlyingObservationKind.TARGET_TEMPERATURE,
        "old_value": 19.0,
        "new_value": 21.0,
        "observed_hvac_mode": "heat",
        "observed_target_temperature": 21.0,
        "target_temperature_step": 0.5,
        "min_temp": 7.0,
        "max_temp": 30.0,
        "last_sent_temperature": 19.0,
        "last_off_sent_at": None,
        "is_initialized": True,
        "intention_revision": 4,
        "monotonic": 1234.5,
    }
    fields.update(overrides)
    return UnderlyingObservation(**fields)


def test_contract_is_exported() -> None:
    assert vtherm_api.InterfaceUnderlyingObservationHook is InterfaceUnderlyingObservationHook
    assert vtherm_api.UnderlyingObservation is UnderlyingObservation
    assert vtherm_api.UnderlyingObservationKind is UnderlyingObservationKind
    for name in ("InterfaceUnderlyingObservationHook", "UnderlyingObservation", "UnderlyingObservationKind"):
        assert name in vtherm_api.__all__


def test_protocol_has_a_single_coroutine_method() -> None:
    assert set(InterfaceUnderlyingObservationHook.__protocol_attrs__) == {"async_on_underlying_observed"}
    assert list(inspect.signature(InterfaceUnderlyingObservationHook.async_on_underlying_observed).parameters) == ["self", "observation"]
    assert inspect.iscoroutinefunction(InterfaceUnderlyingObservationHook.async_on_underlying_observed)


def test_feature_manager_protocol_is_unchanged() -> None:
    assert "async_on_underlying_observed" not in InterfaceFeatureManager.__protocol_attrs__


def test_capability_is_detected_on_the_manager() -> None:
    assert isinstance(ObservingFeatureManager(), InterfaceUnderlyingObservationHook)
    assert not isinstance(PlainFeatureManager(), InterfaceUnderlyingObservationHook)
    assert not hasattr(PlainFeatureManager(), "async_on_underlying_observed")


def test_kind_values_are_strings() -> None:
    assert {str(kind) for kind in UnderlyingObservationKind} == {
        "hvac_mode",
        "target_temperature",
        "hvac_action",
        "fan_mode",
        "availability",
        "removed",
    }
    assert all(isinstance(kind, str) for kind in UnderlyingObservationKind)


def test_observation_carries_the_delivered_values_and_the_core_facts() -> None:
    observation = _observation()
    assert observation.old_value == 19.0
    assert observation.new_value == 21.0
    assert observation.observed_hvac_mode == "heat"
    assert observation.last_sent_temperature == 19.0
    assert observation.last_off_sent_at is None
    assert observation.intention_revision == 4


def test_observation_accepts_an_unusable_setpoint_with_a_delivered_value() -> None:
    observation = _observation(
        kind=UnderlyingObservationKind.TARGET_TEMPERATURE,
        new_value=45.0,
        observed_target_temperature=None,
    )
    assert observation.new_value == 45.0
    assert observation.observed_target_temperature is None


def test_observation_accepts_a_missing_step() -> None:
    observation = _observation(target_temperature_step=None)
    assert observation.target_temperature_step is None


def test_observation_keeps_the_off_date() -> None:
    off_at = datetime(2026, 12, 1, 22, 30, tzinfo=UTC)
    observation = _observation(kind=UnderlyingObservationKind.AVAILABILITY, last_off_sent_at=off_at)
    assert observation.last_off_sent_at == off_at


def test_observation_is_frozen() -> None:
    observation = _observation()
    with pytest.raises(dataclasses.FrozenInstanceError):
        observation.new_value = 22.0  # type: ignore[misc]


def test_observation_field_order_is_frozen() -> None:
    assert [field for field in UnderlyingObservation.__dataclass_fields__] == [
        "climate_entity_id",
        "kind",
        "old_value",
        "new_value",
        "observed_hvac_mode",
        "observed_target_temperature",
        "target_temperature_step",
        "min_temp",
        "max_temp",
        "last_sent_temperature",
        "last_off_sent_at",
        "is_initialized",
        "intention_revision",
        "monotonic",
    ]


def test_hook_is_awaitable() -> None:
    import asyncio

    manager = ObservingFeatureManager()
    asyncio.run(manager.async_on_underlying_observed(_observation()))
    assert len(manager.observations) == 1


def test_runtime_protocol_exposes_the_observation_facts() -> None:
    """The observation facts sit on dedicated capabilities, not on the base runtime.

    Keeping them off ``InterfaceThermostatRuntime`` is what lets a core that does
    not implement them yet stay an ``InterfaceThermostatRuntime``.
    """
    base = set(InterfaceThermostatRuntime.__protocol_attrs__)
    for name in ("underlying_diagnostics", "requested_target_temperature", "requested_preset", "intention_revision"):
        assert name not in base

    variation = set(InterfaceVariationRuntime.__protocol_attrs__)
    assert {"requested_target_temperature", "requested_preset", "intention_revision"} <= variation

    diagnostics = set(InterfaceUnderlyingDiagnosticsRuntime.__protocol_attrs__)
    assert "underlying_diagnostics" in diagnostics
