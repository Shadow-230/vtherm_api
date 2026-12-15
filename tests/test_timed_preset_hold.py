"""Tests for the optional timed-preset expiration hold contract."""

# pylint: disable=too-few-public-methods

from __future__ import annotations

import asyncio
import inspect

from src import vtherm_api
from src.vtherm_api.interfaces import InterfaceThermostatRuntime
from src.vtherm_api.timed_preset import InterfacePresetExpirationHold


class BoundedHoldRuntime:
    """A runtime double which hands out sequential tokens and releases idempotently."""

    def __init__(self, limit_sec: float = 10.0) -> None:
        self.limit_sec = limit_sec
        self.holds: dict[str, float] = {}
        self._sequence = 0

    async def async_hold_preset_expiration(self, origin: str, max_hold_sec: float) -> str:
        """Return a new token, bounded by the runtime limit."""
        self._sequence += 1
        token = f"{origin}-{self._sequence}"
        self.holds[token] = min(max_hold_sec, self.limit_sec)
        return token

    async def async_release_preset_expiration(self, token: str) -> None:
        """Release a token, ignoring an unknown one."""
        self.holds.pop(token, None)


def test_contract_is_exported() -> None:
    assert vtherm_api.InterfacePresetExpirationHold is InterfacePresetExpirationHold
    assert "InterfacePresetExpirationHold" in vtherm_api.__all__


def test_protocol_has_the_two_coroutine_methods() -> None:
    assert set(InterfacePresetExpirationHold.__protocol_attrs__) == {
        "async_hold_preset_expiration",
        "async_release_preset_expiration",
    }
    assert list(inspect.signature(InterfacePresetExpirationHold.async_hold_preset_expiration).parameters) == [
        "self",
        "origin",
        "max_hold_sec",
    ]
    assert list(inspect.signature(InterfacePresetExpirationHold.async_release_preset_expiration).parameters) == [
        "self",
        "token",
    ]
    assert inspect.iscoroutinefunction(InterfacePresetExpirationHold.async_hold_preset_expiration)
    assert inspect.iscoroutinefunction(InterfacePresetExpirationHold.async_release_preset_expiration)


def test_extension_is_separate_from_the_base_runtime() -> None:
    assert set(InterfacePresetExpirationHold.__protocol_attrs__).isdisjoint(InterfaceThermostatRuntime.__protocol_attrs__)


def test_runtime_double_satisfies_the_protocol() -> None:
    runtime = BoundedHoldRuntime()
    assert isinstance(runtime, InterfacePresetExpirationHold)


def test_hold_returns_a_distinct_token_per_call() -> None:
    async def scenario() -> tuple[str, str]:
        runtime = BoundedHoldRuntime()
        return (
            await runtime.async_hold_preset_expiration("underlying_tracking", 5.0),
            await runtime.async_hold_preset_expiration("underlying_tracking", 5.0),
        )

    first, second = asyncio.run(scenario())
    assert first != second


def test_requested_duration_is_bounded_by_the_runtime() -> None:
    async def scenario() -> float:
        runtime = BoundedHoldRuntime(limit_sec=10.0)
        token = await runtime.async_hold_preset_expiration("underlying_tracking", 60.0)
        return runtime.holds[token]

    assert asyncio.run(scenario()) == 10.0


def test_release_removes_only_the_given_token() -> None:
    async def scenario() -> dict[str, float]:
        runtime = BoundedHoldRuntime()
        first = await runtime.async_hold_preset_expiration("a", 5.0)
        await runtime.async_hold_preset_expiration("b", 5.0)
        await runtime.async_release_preset_expiration(first)
        return dict(runtime.holds)

    remaining = asyncio.run(scenario())
    assert list(remaining) == ["b-2"]


def test_release_is_idempotent_and_accepts_an_unknown_token() -> None:
    async def scenario() -> None:
        runtime = BoundedHoldRuntime()
        token = await runtime.async_hold_preset_expiration("a", 5.0)
        await runtime.async_release_preset_expiration(token)
        await runtime.async_release_preset_expiration(token)
        await runtime.async_release_preset_expiration("never-issued")

    asyncio.run(scenario())
