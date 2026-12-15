"""External demand and induced command contracts.

A plugin that observes the underlyings of an ``over_climate`` thermostat may
want to apply a value it read on a device as if the user had asked for it: the
same admission rules, the same preset override semantics, the same effective
state recalculation and the same command gating as a Home Assistant service
call. This module defines the two contracts that make that possible without
touching the private state of the thermostat.

The contracts are optional. They live in dedicated protocols next to the
unchanged :class:`InterfaceFeatureManager` and are detected with ``hasattr``:

* :class:`InterfaceExternalDemandRuntime` is provided by the core and used by a
  plugin to submit a demand.
* :class:`InterfaceUnderlyingCommandSentHook` is implemented by a plugin and
  called by the core for each command induced by a demand.

``async_request_external_demand`` rules:

* The core applies the demand with the semantics of a manual gesture: when
  ``as_manual_gesture`` is True, a configured manual-override duration reverts
  to the previous preset, otherwise the preset becomes ``none`` and an active
  timed preset is cancelled without restoring its previous demand.
* A demand never turns a thermostat off by itself and never bypasses the
  protections, the lock or the load shedding: it changes the requested state
  only, exactly like a service call.
* ``origin`` identifies the author of the demand. It becomes the ``command_cause``
  of the commands the core derives from it, and is echoed in
  :class:`UnderlyingCommandReport`. The core attaches no meaning to its value
  other than "not ``None`` means an induced command", so a plugin uses one stable
  string of its own. ``"underlying_tracking"`` stays a valid value.
* ``echo_of_device_state`` is for a value the device already holds. The core
  records it as the setpoint it last sent, so the regulation does not send it
  back to the device. A plugin never writes that reference itself.
* ``expected_revision`` makes the demand abandonable: when the intention of the
  thermostat changed since the revision the plugin knows, the core returns
  ``STALE`` and changes nothing.
* A demand is atomic in the sense that the returned status and the requested
  state it reports are consistent: ``APPLIED`` means the requested state
  changed, ``UNCHANGED`` means it was already exactly that.
* An exception raised by the core is logged and returned as ``REFUSED``; the
  thermostat keeps its previous requested state.

``async_on_underlying_command_sent`` rules:

* The core calls it once per command attempt that carries an ``origin``, after
  it decided. For ``SENT`` it is called after the ``climate`` service returned.
* It is called for an attempt that produced no command: ``ALREADY_IN_PLACE``,
  ``BLOCKED``, ``SHED`` and ``FAILED`` distinguish the reasons, so a plugin never
  confuses "the core sent nothing" with "the core sent it".
* ``is_deferred`` is True for a command the core sent later than the decision,
  for example the setpoint resent after a device turned back on. A deferred
  command arrives after other reports and must not be mistaken for a fresh one.
* A command whose ``origin`` is ``None`` produces no report: the ordinary
  commands of the thermostat are never reported, so a plugin counters only the
  commands it induced.
* ``demand_id`` echoes the opaque identifier of the demand that produced the
  command, ``None`` for a command the core issued without a demand. Two commands
  produced by one demand share the identifier.
* The report is a notification. It arrives after the command, so a plugin that
  caps its induced commands learns the count after the send, not before.
* An exception or a timeout in the hook is logged and never blocks the core.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol, runtime_checkable


class ExternalDemandStatus(StrEnum):
    """Outcome of a demand submitted to the core."""

    APPLIED = "applied"
    """The requested state of the thermostat changed."""

    UNCHANGED = "unchanged"
    """The requested state of the thermostat was already exactly the demand."""

    REFUSED = "refused"
    """The demand was rejected: lock, mode not offered, value out of range."""

    STALE = "stale"
    """``expected_revision`` no longer matches the intention of the thermostat."""

    NOT_READY = "not_ready"
    """The thermostat has not finished its startup."""


@dataclass(frozen=True, slots=True)
class ExternalDemand:
    """Value a plugin asks the core to apply as a manual gesture."""

    origin: str
    """Author of the demand, echoed as ``command_cause`` of the induced commands."""
    hvac_mode: str | None = None
    target_temperature: float | None = None
    as_manual_gesture: bool = True
    """Apply the manual override semantics of a service call."""
    echo_of_device_state: bool = False
    """The value is already on the device: record it as the last sent setpoint."""
    expected_revision: int | None = None
    """Intention revision the plugin based its decision on, if it checks it."""
    monotonic: float | None = None
    """``time.monotonic()`` when the plugin built the demand, for its own timing."""


@dataclass(frozen=True, slots=True)
class ExternalDemandResult:
    """What the core did with an :class:`ExternalDemand`."""

    status: ExternalDemandStatus
    reason: str
    """Short machine-readable explanation, stable enough to be logged or asserted."""
    adopted_hvac_mode: str | None
    """Requested HVAC mode after the demand."""
    adopted_target_temperature: float | None
    """Requested target temperature after the demand."""
    intention_revision: int
    """Intention revision after the demand."""
    demand_id: str | None
    """Opaque identifier echoed in the command reports of this demand."""


class UnderlyingCommandKind(StrEnum):
    """Command sent to an underlying climate."""

    HVAC_MODE = "hvac_mode"
    TARGET_TEMPERATURE = "target_temperature"


class UnderlyingCommandOutcome(StrEnum):
    """What happened to an induced command."""

    SENT = "sent"
    """The command was sent to the underlying."""

    ALREADY_IN_PLACE = "already_in_place"
    """The underlying already reported the requested value: nothing was sent."""

    BLOCKED = "blocked"
    """The inhibition gate blocked the command."""

    SHED = "shed"
    """The load shedding refused to switch the underlying on."""

    FAILED = "failed"
    """The command was sent but the ``climate`` service call failed."""


@dataclass(frozen=True, slots=True)
class UnderlyingCommandReport:
    """Command induced by a demand, or the reason no command was sent."""

    climate_entity_id: str
    kind: UnderlyingCommandKind
    hvac_mode: str | None
    target_temperature: float | None
    origin: str
    outcome: UnderlyingCommandOutcome
    is_deferred: bool
    """True when the core sent the command later than the decision."""
    demand_id: str | None
    """Opaque identifier of the demand, ``None`` without one."""
    monotonic: float
    """``time.monotonic()`` when the report is built."""


@runtime_checkable
class InterfaceExternalDemandRuntime(Protocol):
    """Optional runtime extension letting a plugin submit a manual demand."""

    async def async_request_external_demand(self, demand: ExternalDemand) -> ExternalDemandResult:
        """Apply a demand with the manual-gesture semantics of the thermostat."""
        ...


@runtime_checkable
class InterfaceUnderlyingCommandSentHook(Protocol):
    """Optional feature manager extension notified of induced commands."""

    async def async_on_underlying_command_sent(self, report: UnderlyingCommandReport) -> None:
        """Called after the core decided about a command carrying an ``origin``."""
        ...
