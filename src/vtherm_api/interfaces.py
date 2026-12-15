"""Public contracts for VTherm plugins.

Feature managers that keep time-based state must use the thermostat runtime's
``now`` clock, never a local wall clock such as ``datetime.now()``. Two refreshes
within one control cycle share that clock value: the second observes no elapsed
time and must not accumulate state again. A local clock offers no such protection.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol, runtime_checkable

from homeassistant.core import CALLBACK_TYPE, HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo

from .commons_type import ConfigData


@runtime_checkable
class InterfaceThermostat(Protocol):
    """Contrat minimal commun pour manipuler un thermostat VTherm."""

    @property
    def name(self) -> str:
        """Get the name of the thermostat."""
        ...

    def register_manager(self, manager: InterfaceFeatureManager):
        """Register a feature manager to the thermostat."""
        ...

    @property
    def unique_id(self) -> str:
        """Get the unique ID of the thermostat."""
        ...

    @property
    def device_info(self) -> DeviceInfo | None:
        """Get the device information."""
        ...


@runtime_checkable
class InterfaceFeatureManager(Protocol):
    """Contrat commun pour tous les FeatureManagers."""

    def post_init(self, entry_infos: ConfigData | dict[str, Any]) -> None:
        """Initialise le manager avec la configuration fusionnée."""
        ...

    async def start_listening(self, force: bool = False) -> None:
        """Abonne le manager aux événements nécessaires."""
        ...

    def stop_listening(self) -> bool | None:
        """Désabonne les listeners du manager."""
        ...

    async def refresh_state(self) -> bool:
        """Rafraîchit l'état interne et retourne True si changement."""
        ...

    def restore_state(self, old_state: Any) -> None:
        """Restaure l'état du manager depuis un ancien state HA."""
        ...

    def add_listener(self, func: CALLBACK_TYPE) -> None:
        """Ajoute un callback à désinscrire au stop."""
        ...

    @property
    def is_configured(self) -> bool:
        """Le manager est-il correctement configuré ?"""
        ...

    @property
    def is_detected(self) -> bool:
        """Le manager détecte-t-il actuellement sa condition ?"""
        ...

    @property
    def name(self) -> str:
        """Nom logique du manager."""
        ...

    @property
    def hass(self) -> HomeAssistant:
        """Instance Home Assistant."""
        ...


@dataclass(frozen=True, slots=True)
class ValveDiagnosticState:
    """Public valve state used by diagnostic feature managers."""

    entity_id: str
    should_be_active: bool | None
    is_active: bool | None


@dataclass(frozen=True, slots=True)
class UnderlyingDiagnosticState:
    """Public facts about one underlying climate, for plugins that observe it.

    These are facts the core already holds. They are not a handle on the
    underlying object of the core: a plugin reads them and never writes them.
    """

    entity_id: str
    commanded_hvac_mode: str | None
    """HVAC mode the core last commanded to this underlying."""
    observed_hvac_mode: str | None
    """HVAC mode delivered by the device."""
    observed_target_temperature: float | None
    """Target temperature delivered by the device, ``None`` when unusable."""
    last_sent_temperature: float | None
    """Setpoint last sent by the core, or recorded as already present."""
    last_off_sent_at: datetime | None
    """Last time the core sent ``off`` to this underlying, ``None`` if never."""
    target_temperature_step: float | None
    """Setpoint step of the underlying, or of the thermostat if it publishes none."""
    min_temp: float | None
    max_temp: float | None
    is_initialized: bool
    """True once the core received a live state for this underlying."""
    is_available: bool
    """True when the device currently reports a usable state."""


@runtime_checkable
class InterfaceThermostatRuntime(Protocol):
    """Runtime view of a VTherm exposed to algorithm plugins and feature managers."""

    prop_algorithm: Any
    minimal_activation_delay: int
    minimal_deactivation_delay: int

    @property
    def hass(self) -> HomeAssistant:
        """Return the Home Assistant instance."""
        ...

    @property
    def entity_id(self) -> str:
        """Return the Home Assistant entity identifier."""
        ...

    @property
    def name(self) -> str:
        """Return the thermostat name."""
        ...

    @property
    def unique_id(self) -> str:
        """Return the thermostat unique identifier."""
        ...

    @property
    def entry_infos(self) -> ConfigData | dict[str, Any]:
        """Return the merged thermostat configuration."""
        ...

    @property
    def has_prop(self) -> bool:
        """Return True when a proportional algorithm is configured."""
        ...

    @property
    def has_valve_regulation(self) -> bool:
        """Return True when the thermostat uses valve regulation."""
        ...

    @property
    def requested_hvac_mode(self) -> str | None:
        """Return the requested HVAC mode, before feature overrides."""
        ...

    @property
    def now(self) -> datetime:
        """Return the shared cycle clock managers must use for time-based state."""
        ...

    @property
    def on_percent(self) -> float | None:
        """Return the current proportional output as a fraction."""
        ...

    @property
    def valve_diagnostics(self) -> tuple[ValveDiagnosticState, ...]:
        """Return public requested and observed states for valve underlyings."""
        ...

    @property
    def current_temperature(self) -> float | None:
        """Return the current room temperature."""
        ...

    @property
    def current_outdoor_temperature(self) -> float | None:
        """Return the current outdoor temperature."""
        ...

    @property
    def target_temperature(self) -> float | None:
        """Return the target temperature."""
        ...

    @property
    def regulated_target_temperature(self) -> float | None:
        """Return the regulated target temperature used to drive the underlying."""
        ...

    @property
    def last_temperature_slope(self) -> float | None:
        """Return the latest computed temperature slope."""
        ...

    @property
    def vtherm_hvac_mode(self) -> str | None:
        """Return the VTherm HVAC mode."""
        ...

    @property
    def vtherm_hvac_modes(self) -> Sequence[object]:
        """Return the modes currently accepted by the thermostat.

        Modes may be core-specific objects rather than strings. Compare a
        candidate with their string representations; disabled modes are excluded.
        """
        ...

    @property
    def hvac_action(self) -> str | None:
        """Return the current HVAC action."""
        ...

    @property
    def hvac_off_reason(self) -> str | None:
        """Return the current HVAC off reason."""
        ...

    @property
    def cycle_min(self) -> int:
        """Return the cycle duration in minutes."""
        ...

    @property
    def cycle_scheduler(self) -> InterfaceCycleScheduler | None:
        """Return the cycle scheduler when available."""
        ...

    @property
    def is_device_active(self) -> bool:
        """Return True when at least one underlying device is active."""
        ...

    @property
    def is_overpowering_detected(self) -> bool:
        """Return True when power shedding is currently active."""
        ...

    @property
    def underlying_fan_modes(self) -> list[str] | None:
        """Return the fan modes exposed by the underlying climate(s)."""
        ...

    async def async_set_underlying_fan_mode(self, fan_mode: str) -> None:
        """Send a fan mode to the underlying climate(s)."""
        ...

    async def async_underlying_entity_turn_off(self) -> None:
        """Turn off the underlying entities."""
        ...

    async def async_request_state_refresh(self) -> None:
        """Force an immediate state recalculation after a manager decision.

        Mark the requested state as changed, force recalculation of the current
        state, and publish the result before returning. An unchanged effective
        state is harmless. If the thermostat is not ready, log and return without
        raising or changing its published state. Call on transitions, not per cycle.
        """
        ...

    async def async_control_heating(
        self,
        timestamp: datetime | None = None,
        force: bool = False,
    ) -> bool:
        """Run the thermostat control loop."""
        ...

    def update_custom_attributes(self) -> None:
        """Refresh the thermostat state attributes."""
        ...

    def async_write_ha_state(self) -> None:
        """Publish the thermostat state to Home Assistant."""
        ...

    def get_feature_manager(self, name: str) -> InterfaceFeatureManager | None:
        """Return the feature manager registered under a stable name."""
        ...

    def send_event(self, event_type: Any, data: dict[str, Any]) -> None:
        """Send a Versatile Thermostat event."""
        ...


@runtime_checkable
class InterfaceTemperatureTimestampRuntime(InterfaceThermostatRuntime, Protocol):
    """Optional runtime extension exposing VTherm's temperature freshness clocks.

    These legacy clocks may be initialized or reset without a new temperature
    observation. They are neither sensor acquisition times nor observation IDs.
    Adding this extension leaves the base runtime protocol unchanged.
    """

    @property
    def last_temperature_measure(self) -> datetime | None:
        """Return the room-temperature freshness timestamp, or None if unavailable.

        VTherm uses a timezone-aware datetime in the Home Assistant time zone.
        A last-seen update or a freshness reset can change it without changing
        current_temperature. A value alone does not prove a measurement exists.
        """
        ...

    @property
    def last_ext_temperature_measure(self) -> datetime | None:
        """Return the outdoor-temperature freshness timestamp, or None if unavailable.

        VTherm uses a timezone-aware datetime in the Home Assistant time zone.
        Initialization or a freshness reset can change it without changing
        current_outdoor_temperature.
        """
        ...


@runtime_checkable
class InterfaceVariationRuntime(InterfaceThermostatRuntime, Protocol):
    """Optional runtime extension exposing the requested state before overrides.

    These members describe what the user asked for, before feature managers
    override it. They are kept out of the base runtime protocol so that a core
    which does not implement them keeps satisfying ``InterfaceThermostatRuntime``.
    A plugin must test this capability with ``isinstance`` and fall back when the
    core does not provide it.
    """

    @property
    def requested_target_temperature(self) -> float | None:
        """Return the requested target temperature, before feature overrides."""
        ...

    @property
    def requested_preset(self) -> str | None:
        """Return the requested preset, before feature overrides."""
        ...

    @property
    def intention_revision(self) -> int:
        """Return the revision of the requested state of the thermostat.

        It increases each time the requested state changes, including through a
        demand submitted with ``async_request_external_demand``. A plugin compares
        it with the revision carried by an observation to ignore an observation
        older than the intention it already knows.
        """
        ...


@runtime_checkable
class InterfaceUnderlyingDiagnosticsRuntime(InterfaceThermostatRuntime, Protocol):
    """Optional runtime extension exposing a read-only view of the underlyings.

    The core keeps ownership of the underlying objects; this view carries copied
    facts only. A plugin reads them and never writes them. A thermostat without an
    underlying climate returns an empty tuple.
    """

    @property
    def underlying_diagnostics(self) -> tuple[UnderlyingDiagnosticState, ...]:
        """Return public facts about each underlying climate."""
        ...


@runtime_checkable
class InterfaceCycleScheduler(Protocol):
    """Contract exposed by the VTherm cycle scheduler."""

    @property
    def is_cycle_running(self) -> bool:
        """Return True when a cycle is active or transitioning."""
        ...

    def register_cycle_start_callback(self, callback: Callable[..., Any]) -> None:
        """Register a callback fired at the start of each cycle."""
        ...

    def register_cycle_end_callback(self, callback: Callable[..., Any]) -> None:
        """Register a callback fired at the end of each cycle."""
        ...

    async def start_cycle(
        self,
        hvac_mode: Any,
        on_percent: float,
        force: bool = False,
    ) -> None:
        """Start or update a cycle."""
        ...

    async def cancel_cycle(self) -> None:
        """Cancel the current cycle."""
        ...


@runtime_checkable
class InterfacePropAlgorithmHandler(Protocol):
    """Lifecycle contract implemented by an external proportional algorithm handler."""

    def init_algorithm(self) -> None:
        """Initialize the runtime algorithm state."""
        ...

    async def async_added_to_hass(self) -> None:
        """Run startup actions when the thermostat entity is added."""
        ...

    async def async_startup(self) -> None:
        """Run startup actions after thermostat initialization."""
        ...

    def remove(self) -> None:
        """Release resources held by the handler."""
        ...

    async def control_heating(
        self,
        timestamp: datetime | None = None,
        force: bool = False,
    ) -> None:
        """Execute one proportional control iteration."""
        ...

    async def on_state_changed(self, changed: bool) -> None:
        """React to a thermostat state change."""
        ...

    def on_scheduler_ready(self, scheduler: InterfaceCycleScheduler) -> None:
        """Bind the handler to the cycle scheduler."""
        ...

    def should_publish_intermediate(self) -> bool:
        """Return True when VT may publish intermediate thermostat states."""
        ...


@runtime_checkable
class InterfacePropAlgorithmFactory(Protocol):
    """Factory used by external integrations to register a proportional algorithm."""

    @property
    def name(self) -> str:
        """Return the proportional algorithm identifier."""
        ...

    def create(
        self,
        thermostat: InterfaceThermostatRuntime,
    ) -> InterfacePropAlgorithmHandler:
        """Create a proportional algorithm handler bound to the runtime thermostat."""
        ...


@runtime_checkable
class InterfaceFeatureManagerFactory(Protocol):
    """Factory used by external integrations to register a feature manager."""

    @property
    def name(self) -> str:
        """Return the feature manager identifier."""
        ...

    def supports(self, thermostat: InterfaceThermostatRuntime) -> bool:
        """Return True when the feature manager is eligible for the thermostat.

        This lets the core skip incompatible thermostats (e.g. a manager
        restricted to the ``over_climate`` scope).
        """
        ...

    def create(
        self,
        thermostat: InterfaceThermostatRuntime,
    ) -> InterfaceFeatureManager:
        """Create a feature manager bound to the runtime thermostat."""
        ...
