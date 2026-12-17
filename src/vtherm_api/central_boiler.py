"""Central boiler decider contract.

The central boiler of Versatile Thermostat switches a central heat source - a
boiler, a heat pump, a district-heating valve or pump, or a helper that another
integration follows - through the activation and deactivation commands the user
configured. The core decides from two thresholds: the number of active VTherms
and their total power. This module defines the contract that lets one plugin
take that decision instead.

Rules of the contract:

* One decider at a time. ``VThermAPI.register_central_boiler_decider`` refuses a
  second one and returns the function that removes the registration; a plugin
  passes it to ``entry.async_on_unload``, which Home Assistant also runs after a
  failed setup.
* At each decision, the core calls ``decide_central_boiler`` with a
  :class:`CentralBoilerDecisionRequest`. ``True``: heat. ``False``: do not heat.
  ``None``: the thresholds decide, as without a decider.
* The method is a plain function, not a coroutine. It answers from memory,
  without input or output, and can be called more than once in one decision.
  It runs in the event loop: an answer that blocks blocks Home Assistant.
* Register last in ``async_setup_entry``, after everything that can fail or
  wait: registering and removing each make the core decide.
* It does not request a decision, which would queue a decision that asks it
  again, an endless chain; nor does it register or remove a decider.
* The core keeps its commands, its activation delay and its keep-alive, and adds
  no rule of its own. The decider is responsible for what its answer does to the
  equipment (for example an open circuit). The thresholds remain the fallback:
  they decide while no decider is registered, when it answers ``None``, raises
  an ``Exception`` or returns something other than a bool, and as soon as it is
  removed ("off" has no delay). A ``BaseException`` that is not an
  ``Exception`` (a cancellation, for example) is not caught.
* When its own state changes, the plugin calls
  ``VThermAPI.request_central_boiler_decision``. The core decides after the
  caller returns to the event loop, never inside the call.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from homeassistant.exceptions import HomeAssistantError

ERROR_DECIDER_NOT_SUPPORTED = "The Versatile Thermostat core does not support a central boiler decider"
ERROR_DECIDER_NOT_CONFIGURED = "The central boiler of Versatile Thermostat has no activation or deactivation command, or its central configuration is not loaded"
ERROR_DECIDER_ALREADY_REGISTERED = "A central boiler decider is already registered: {decider}"
ERROR_NOT_A_DECIDER = "The central boiler decider must be an object implementing InterfaceCentralBoilerDecider with a plain decide_central_boiler"


@dataclass(frozen=True, slots=True)
class CentralBoilerDecisionRequest:
    """What the core knows when it asks the decider."""

    threshold_decision: bool
    """True if the thresholds ask for heat now, as the core computes them. The core uses it when the decider answers None."""
    is_on: bool | None
    """State of the last command the core sent, or of a state with no command configured. Not a reading of the equipment:
    the core does not check that the command took effect. Unchanged while the activation delay runs. None while unknown:
    after a start or a change of the commands, until the first state is applied."""


@runtime_checkable
class InterfaceCentralBoilerDecider(Protocol):
    """Plugin deciding whether the central boiler heats."""

    def decide_central_boiler(self, request: CentralBoilerDecisionRequest) -> bool | None:
        """Return True to heat, False not to heat, or None to let the thresholds decide."""
        ...


class InterfaceCentralBoilerRuntime(Protocol):
    """Central boiler of the core, as the facade reaches it. Implemented by the core, not by plugins."""

    @property
    def is_configured(self) -> bool:
        """True if the central boiler has an activation or a deactivation command and the central configuration is loaded."""
        ...

    def request_decision(self) -> None:
        """Decide the state of the central boiler again, after the caller returns to the event loop.

        Never decides inside the call. While the core cannot decide yet (for example while Home
        Assistant starts), it decides, and asks the decider, as soon as it can.
        """
        ...


class CentralBoilerDeciderError(HomeAssistantError):
    """Base class of the errors raised by the central boiler decider facade."""


class CentralBoilerDeciderNotSupportedError(CentralBoilerDeciderError):
    """The running core does not consult a central boiler decider. Nothing was registered or requested."""


class CentralBoilerDeciderNotConfiguredError(CentralBoilerDeciderError):
    """The central boiler of the core has no activation or deactivation command, or the central configuration
    is not loaded (during its reload, or with its central boiler turned off). No decision was requested."""


class CentralBoilerDeciderAlreadyRegisteredError(CentralBoilerDeciderError):
    """Another decider is registered. It is kept and nothing was registered."""
