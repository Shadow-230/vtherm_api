"""Underlying observation contract.

An ``over_climate`` thermostat drives underlying ``climate`` entities. A device
can change its own HVAC mode or its own setpoint: a physical gesture on the
device, a schedule of the device, or a value it reports after a command. This
module defines the contract that lets a feature manager provided by a plugin
observe those changes, for example to follow a setpoint set on the device.

The contract is optional. It lives in a dedicated protocol,
:class:`InterfaceUnderlyingObservationHook`, next to the unchanged
:class:`InterfaceFeatureManager`. A feature manager that does not implement it
keeps satisfying :class:`InterfaceFeatureManager`; the core detects the
capability with ``hasattr(manager, "async_on_underlying_observed")``.

Rules of the contract:

* The hook is a notification. It never changes, cancels or delays the behaviour
  of the core. A plugin derives its own decisions and submits them back with
  :meth:`InterfaceExternalDemandRuntime.async_request_external_demand`.
* The core calls the hook only on a feature manager whose ``is_configured`` is
  True, and only for an ``over_climate`` thermostat with at least one
  underlying climate entity.
* The hook is called **after** the core has updated its own observation cache,
  with an immutable :class:`UnderlyingObservation`. The core never passes its
  own underlying object across the boundary.
* The hook is not called during the initialization of the underlyings, nor for
  the state restored at startup: a restored state is not an observation. It is
  called once an underlying has received a live state.
* One call carries one changed attribute. ``observed_hvac_mode`` gives the mode
  context of the change: a setpoint observation also tells in which mode it was
  reported. An unknown ``kind`` value must be ignored rather than fail.
* A disappearing or unavailable underlying always produces an observation
  (``REMOVED`` or ``AVAILABILITY``), so that a plugin can invalidate the state
  it keeps for that entity.
* ``old_value`` and ``new_value`` hold the values **delivered by the device**,
  before the filtering of the core. ``observed_target_temperature`` is ``None``
  when the delivered setpoint is outside ``min_temp..max_temp``, but the
  observation is still emitted: the plugin decides whether that value matters.
* ``intention_revision`` identifies the intention of the core when the
  observation is built. It increases each time the requested state of the
  thermostat changes. A plugin compares it with
  :attr:`InterfaceThermostatRuntime.intention_revision` to ignore an
  observation older than the intention it already knows.
* ``last_sent_temperature`` is the setpoint the core last sent, or last recorded
  as already present on the device. It is the reference an equal setpoint
  reported by the device is an echo of.
* ``last_off_sent_at`` is the time the core last sent ``off`` to that
  underlying, or ``None``. A device can move its own setpoint right after being
  turned off; a plugin that follows setpoints needs this fact to ignore it.
* ``monotonic`` is ``time.monotonic()`` when the observation is built. The hook
  is awaited, so a plugin must use this timestamp and never the reception time.
* An exception or a timeout in the hook is logged and never prevents the core
  from handling the change.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol, runtime_checkable


class UnderlyingObservationKind(StrEnum):
    """Attribute of an underlying climate that changed."""

    HVAC_MODE = "hvac_mode"
    """Delivered HVAC mode differs from the previous delivered one."""

    TARGET_TEMPERATURE = "target_temperature"
    """Delivered target temperature differs from the previous delivered one."""

    HVAC_ACTION = "hvac_action"
    """Delivered HVAC action changed, for example heating to idle."""

    FAN_MODE = "fan_mode"
    """Delivered fan mode changed."""

    AVAILABILITY = "availability"
    """The entity became unavailable or available again."""

    REMOVED = "removed"
    """The entity is gone: no state is left for it."""


@dataclass(frozen=True, slots=True)
class UnderlyingObservation:
    """One observed change of one underlying climate entity."""

    climate_entity_id: str
    kind: UnderlyingObservationKind
    old_value: str | float | None
    """Value delivered before the change, before the filtering of the core."""
    new_value: str | float | None
    """Value delivered after the change, before the filtering of the core."""
    observed_hvac_mode: str | None
    """HVAC mode delivered with this observation, filtered by the core."""
    observed_target_temperature: float | None
    """Target temperature delivered with this observation.

    ``None`` when the device delivered no setpoint or when it is outside
    ``min_temp..max_temp``."""
    target_temperature_step: float | None
    """Setpoint step of the underlying, or the step of the thermostat if the
    underlying publishes none. ``None`` when neither is known."""
    min_temp: float | None
    max_temp: float | None
    last_sent_temperature: float | None
    """Setpoint last sent by the core, or last recorded as already present."""
    last_off_sent_at: datetime | None
    """Last time the core sent ``off`` to this underlying, ``None`` if never."""
    is_initialized: bool
    """True once the core has received a live state for every underlying."""
    intention_revision: int
    """Revision of the requested state of the thermostat when built."""
    monotonic: float
    """``time.monotonic()`` when the observation is built, never a wall clock."""


@runtime_checkable
class InterfaceUnderlyingObservationHook(Protocol):
    """Optional feature manager extension notified of underlying changes."""

    async def async_on_underlying_observed(self, observation: UnderlyingObservation) -> None:
        """Called after the core updated its observation of an underlying."""
        ...
