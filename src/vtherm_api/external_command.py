"""External command contract.

A command received by a thermostat through a public action — a service call, a
public method, or an internal operation that behaves like one — starts a new
intention: the user changed something. A plugin that debounces observed values
must forget its pending candidates when that happens, and must not mistake an
internal write of the core for a user gesture.

This module defines the contract that lets a feature manager provided by a
plugin receive that signal. The contract is optional. It lives in a dedicated
protocol, :class:`InterfaceExternalCommandHook`, next to the unchanged
:class:`InterfaceFeatureManager`. The core detects the capability with
``hasattr(manager, "async_on_external_command")``.

Rules of the contract:

* The hook is a notification. It never changes or cancels the command.
* The core calls the hook only on a feature manager whose ``is_configured`` is
  True, once per accepted command, after the lock and the validation of the
  thermostat, before the command is applied.
* ``source`` distinguishes ``"user"`` from ``"internal"``. An internal source is
  an operation the core runs on its own, such as the recalibration of the
  valves, or the resumption of the expiration of a timed preset. A plugin that
  only reacts to a user gesture ignores the internal source.
* ``origin`` is ``None`` for a gesture made on the thermostat itself, and the
  author string of the demand when the command comes from a plugin demand.
* ``intention_revision`` is the revision the command is about to create.
* An unknown ``kind`` value must be ignored rather than fail: the enumeration
  can grow in a minor version.
* An exception or a timeout in the hook is logged and never prevents the
  command.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol, runtime_checkable


class ExternalCommandKind(StrEnum):
    """Kind of command received by the thermostat."""

    HVAC_MODE = "hvac_mode"
    """A requested HVAC mode was set."""

    TEMPERATURE = "temperature"
    """A requested target temperature was set."""

    PRESET = "preset"
    """A preset was selected."""

    FAN_MODE = "fan_mode"
    """A fan mode was requested."""

    HUMIDITY = "humidity"
    """A target humidity was requested."""

    TIMED_PRESET = "timed_preset"
    """A timed preset was set or cancelled."""

    PRESET_TEMPERATURE = "preset_temperature"
    """The temperature of a preset was changed."""

    RECALIBRATION = "recalibration"
    """The recalibration of the valves was requested."""


class ExternalCommandSource(StrEnum):
    """Who is at the origin of a command."""

    USER = "user"
    """A user gesture or a service call directed at the thermostat."""

    INTERNAL = "internal"
    """An operation the core runs on its own."""


@dataclass(frozen=True, slots=True)
class ExternalCommandInfo:
    """Command received by the thermostat, before it is applied."""

    kind: ExternalCommandKind
    source: ExternalCommandSource
    origin: str | None
    """Author of a plugin demand, ``None`` for a gesture on the thermostat."""
    intention_revision: int
    """Revision the command is about to create."""
    monotonic: float
    """``time.monotonic()`` when the command is received."""


@runtime_checkable
class InterfaceExternalCommandHook(Protocol):
    """Optional feature manager extension notified of commands received."""

    async def async_on_external_command(self, info: ExternalCommandInfo) -> None:
        """Called when the thermostat receives a command."""
        ...
