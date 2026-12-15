"""Tests for the optional external command contract."""

# pylint: disable=too-few-public-methods

from __future__ import annotations

import dataclasses
import inspect

import pytest

from src import vtherm_api
from src.vtherm_api.external_command import (
    ExternalCommandInfo,
    ExternalCommandKind,
    ExternalCommandSource,
    InterfaceExternalCommandHook,
)
from src.vtherm_api.interfaces import InterfaceFeatureManager


class PlainFeatureManager:
    """A feature manager which does not react to commands."""

    name = "plain"


class CommandListeningManager:
    """A feature manager which records every command."""

    name = "listening"

    def __init__(self) -> None:
        self.commands: list[ExternalCommandInfo] = []

    async def async_on_external_command(self, info: ExternalCommandInfo) -> None:
        """Record the command."""
        self.commands.append(info)


def _info(**overrides) -> ExternalCommandInfo:
    fields = {
        "kind": ExternalCommandKind.TEMPERATURE,
        "source": ExternalCommandSource.USER,
        "origin": None,
        "intention_revision": 3,
        "monotonic": 12.0,
    }
    fields.update(overrides)
    return ExternalCommandInfo(**fields)


def test_contract_is_exported() -> None:
    assert vtherm_api.InterfaceExternalCommandHook is InterfaceExternalCommandHook
    assert vtherm_api.ExternalCommandInfo is ExternalCommandInfo
    assert vtherm_api.ExternalCommandKind is ExternalCommandKind
    assert vtherm_api.ExternalCommandSource is ExternalCommandSource
    for name in ("InterfaceExternalCommandHook", "ExternalCommandInfo", "ExternalCommandKind", "ExternalCommandSource"):
        assert name in vtherm_api.__all__


def test_protocol_has_a_single_coroutine_method() -> None:
    assert set(InterfaceExternalCommandHook.__protocol_attrs__) == {"async_on_external_command"}
    assert list(inspect.signature(InterfaceExternalCommandHook.async_on_external_command).parameters) == ["self", "info"]
    assert inspect.iscoroutinefunction(InterfaceExternalCommandHook.async_on_external_command)


def test_feature_manager_protocol_is_unchanged() -> None:
    assert "async_on_external_command" not in InterfaceFeatureManager.__protocol_attrs__


def test_capability_is_detected_on_the_manager() -> None:
    assert isinstance(CommandListeningManager(), InterfaceExternalCommandHook)
    assert not isinstance(PlainFeatureManager(), InterfaceExternalCommandHook)


def test_kind_values_are_strings() -> None:
    assert {str(kind) for kind in ExternalCommandKind} == {
        "hvac_mode",
        "temperature",
        "preset",
        "fan_mode",
        "humidity",
        "timed_preset",
        "preset_temperature",
        "recalibration",
    }


def test_source_values_are_strings() -> None:
    assert {str(source) for source in ExternalCommandSource} == {"user", "internal"}


def test_info_distinguishes_user_from_internal() -> None:
    user = _info()
    internal = _info(kind=ExternalCommandKind.RECALIBRATION, source=ExternalCommandSource.INTERNAL)
    assert user.source is ExternalCommandSource.USER
    assert internal.source is ExternalCommandSource.INTERNAL


def test_info_carries_the_demand_origin() -> None:
    info = _info(origin="underlying_tracking")
    assert info.origin == "underlying_tracking"


def test_info_is_frozen() -> None:
    with pytest.raises(dataclasses.FrozenInstanceError):
        _info().kind = ExternalCommandKind.PRESET  # type: ignore[misc]


def test_info_field_order_is_frozen() -> None:
    assert [field for field in ExternalCommandInfo.__dataclass_fields__] == [
        "kind",
        "source",
        "origin",
        "intention_revision",
        "monotonic",
    ]


def test_hook_is_awaitable() -> None:
    import asyncio

    manager = CommandListeningManager()
    asyncio.run(manager.async_on_external_command(_info()))
    assert manager.commands[0].intention_revision == 3
