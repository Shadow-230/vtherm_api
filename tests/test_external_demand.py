"""Tests for the external demand and induced command contracts."""

# pylint: disable=too-few-public-methods

from __future__ import annotations

import dataclasses
import inspect

import pytest

from src import vtherm_api
from src.vtherm_api.external_demand import (
    ExternalDemand,
    ExternalDemandResult,
    ExternalDemandStatus,
    InterfaceExternalDemandRuntime,
    InterfaceUnderlyingCommandSentHook,
    UnderlyingCommandKind,
    UnderlyingCommandOutcome,
    UnderlyingCommandReport,
)
from src.vtherm_api.interfaces import (
    InterfaceFeatureManager,
    InterfaceThermostatRuntime,
)


class PlainFeatureManager:
    """A feature manager which implements no induced-command hook."""

    name = "plain"


class ReportingFeatureManager:
    """A feature manager which records every induced command report."""

    name = "reporting"

    def __init__(self) -> None:
        self.reports: list[UnderlyingCommandReport] = []

    async def async_on_underlying_command_sent(self, report: UnderlyingCommandReport) -> None:
        """Record the report."""
        self.reports.append(report)


def _report(**overrides) -> UnderlyingCommandReport:
    fields = {
        "climate_entity_id": "climate.trv",
        "kind": UnderlyingCommandKind.TARGET_TEMPERATURE,
        "hvac_mode": None,
        "target_temperature": 21.0,
        "origin": "underlying_tracking",
        "outcome": UnderlyingCommandOutcome.SENT,
        "is_deferred": False,
        "demand_id": "d-1",
        "monotonic": 42.0,
    }
    fields.update(overrides)
    return UnderlyingCommandReport(**fields)


def _demand(**overrides) -> ExternalDemand:
    fields = {"origin": "underlying_tracking"}
    fields.update(overrides)
    return ExternalDemand(**fields)


def _result(**overrides) -> ExternalDemandResult:
    fields = {
        "status": ExternalDemandStatus.APPLIED,
        "reason": "target_temperature_applied",
        "adopted_hvac_mode": "heat",
        "adopted_target_temperature": 21.0,
        "intention_revision": 7,
        "demand_id": "d-1",
    }
    fields.update(overrides)
    return ExternalDemandResult(**fields)


def test_contracts_are_exported() -> None:
    assert vtherm_api.ExternalDemand is ExternalDemand
    assert vtherm_api.ExternalDemandResult is ExternalDemandResult
    assert vtherm_api.ExternalDemandStatus is ExternalDemandStatus
    assert vtherm_api.InterfaceExternalDemandRuntime is InterfaceExternalDemandRuntime
    assert vtherm_api.InterfaceUnderlyingCommandSentHook is InterfaceUnderlyingCommandSentHook
    assert vtherm_api.UnderlyingCommandReport is UnderlyingCommandReport
    assert vtherm_api.UnderlyingCommandKind is UnderlyingCommandKind
    assert vtherm_api.UnderlyingCommandOutcome is UnderlyingCommandOutcome
    for name in (
        "ExternalDemand",
        "ExternalDemandResult",
        "ExternalDemandStatus",
        "InterfaceExternalDemandRuntime",
        "InterfaceUnderlyingCommandSentHook",
        "UnderlyingCommandReport",
        "UnderlyingCommandKind",
        "UnderlyingCommandOutcome",
    ):
        assert name in vtherm_api.__all__


def test_runtime_extension_has_a_single_coroutine_method() -> None:
    assert set(InterfaceExternalDemandRuntime.__protocol_attrs__) == {"async_request_external_demand"}
    assert list(inspect.signature(InterfaceExternalDemandRuntime.async_request_external_demand).parameters) == ["self", "demand"]
    assert inspect.iscoroutinefunction(InterfaceExternalDemandRuntime.async_request_external_demand)


def test_command_hook_has_a_single_coroutine_method() -> None:
    assert set(InterfaceUnderlyingCommandSentHook.__protocol_attrs__) == {"async_on_underlying_command_sent"}
    assert list(inspect.signature(InterfaceUnderlyingCommandSentHook.async_on_underlying_command_sent).parameters) == ["self", "report"]
    assert inspect.iscoroutinefunction(InterfaceUnderlyingCommandSentHook.async_on_underlying_command_sent)


def test_runtime_extension_is_separate_from_the_base_runtime() -> None:
    """A plugin detects the extension with isinstance and the base runtime is unchanged."""
    assert set(InterfaceExternalDemandRuntime.__protocol_attrs__).isdisjoint(InterfaceThermostatRuntime.__protocol_attrs__)


def test_feature_manager_protocol_is_unchanged() -> None:
    assert "async_on_underlying_command_sent" not in InterfaceFeatureManager.__protocol_attrs__
    assert "async_request_external_demand" not in InterfaceFeatureManager.__protocol_attrs__


def test_capability_is_detected_on_the_manager() -> None:
    assert isinstance(ReportingFeatureManager(), InterfaceUnderlyingCommandSentHook)
    assert not isinstance(PlainFeatureManager(), InterfaceUnderlyingCommandSentHook)


def test_demand_defaults_ask_for_a_manual_gesture() -> None:
    demand = _demand()
    assert demand.hvac_mode is None
    assert demand.target_temperature is None
    assert demand.as_manual_gesture is True
    assert demand.echo_of_device_state is False
    assert demand.expected_revision is None
    assert demand.monotonic is None


def test_demand_can_describe_an_echo_of_the_device_state() -> None:
    demand = _demand(target_temperature=21.0, echo_of_device_state=True, expected_revision=6)
    assert demand.echo_of_device_state is True
    assert demand.expected_revision == 6


def test_demand_status_values_are_strings() -> None:
    assert {str(status) for status in ExternalDemandStatus} == {
        "applied",
        "unchanged",
        "refused",
        "stale",
        "not_ready",
    }


def test_command_kind_and_outcome_values_are_strings() -> None:
    assert {str(kind) for kind in UnderlyingCommandKind} == {"hvac_mode", "target_temperature"}
    assert {str(outcome) for outcome in UnderlyingCommandOutcome} == {
        "sent",
        "already_in_place",
        "blocked",
        "shed",
        "failed",
    }


def test_demand_and_result_are_frozen() -> None:
    with pytest.raises(dataclasses.FrozenInstanceError):
        _demand().origin = "other"  # type: ignore[misc]
    with pytest.raises(dataclasses.FrozenInstanceError):
        _result().status = ExternalDemandStatus.REFUSED  # type: ignore[misc]


def test_report_distinguishes_no_send_from_deferred_send() -> None:
    blocked = _report(outcome=UnderlyingCommandOutcome.BLOCKED, demand_id=None)
    deferred = _report(outcome=UnderlyingCommandOutcome.SENT, is_deferred=True)
    assert blocked.outcome is UnderlyingCommandOutcome.BLOCKED
    assert deferred.is_deferred is True
    assert deferred.demand_id == "d-1"


def test_report_field_order_is_frozen() -> None:
    assert [field for field in UnderlyingCommandReport.__dataclass_fields__] == [
        "climate_entity_id",
        "kind",
        "hvac_mode",
        "target_temperature",
        "origin",
        "outcome",
        "is_deferred",
        "demand_id",
        "monotonic",
    ]


def test_demand_field_order_is_frozen() -> None:
    assert [field for field in ExternalDemand.__dataclass_fields__] == [
        "origin",
        "hvac_mode",
        "target_temperature",
        "as_manual_gesture",
        "echo_of_device_state",
        "expected_revision",
        "monotonic",
    ]


def test_demand_result_field_order_is_frozen() -> None:
    assert [field for field in ExternalDemandResult.__dataclass_fields__] == [
        "status",
        "reason",
        "adopted_hvac_mode",
        "adopted_target_temperature",
        "intention_revision",
        "demand_id",
    ]


def test_command_hook_is_awaitable() -> None:
    import asyncio

    manager = ReportingFeatureManager()
    asyncio.run(manager.async_on_underlying_command_sent(_report()))
    assert manager.reports[0].outcome is UnderlyingCommandOutcome.SENT
