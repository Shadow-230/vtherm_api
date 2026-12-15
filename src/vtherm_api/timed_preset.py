"""Timed-preset expiration coordination contract.

A thermostat can run a timed preset: a preset with an expiration date. When a
plugin debounces an observed value before submitting it as a demand, that
expiration may fall during the debounce and change the requested state under the
pending decision.

This module defines the contract that lets a feature manager provided by a
plugin hold the processing of that expiration while it debounces a value. The
contract is optional. It lives in a dedicated protocol,
:class:`InterfacePresetExpirationHold`, and is reached through the thermostat
runtime. A plugin detects it with ``isinstance(runtime, InterfacePresetExpirationHold)``.

Rules of the contract:

* The hold suspends the **processing** of the expiration. It does not move the
  expiration date: the core keeps the date the timed preset was given.
* The hold is bounded. ``max_hold_sec`` is a request; the core applies its own
  limit. The core releases the hold by itself at the latest at that limit, when
  the intention of the thermostat changes, and when the thermostat is unloaded.
  A plugin must therefore never rely on the hold lasting longer than its request,
  and never treats the hold as a way to postpone an expiration.
* A hold returns an opaque token. The token is the only way to release it;
  holding twice with the same ``origin`` returns two distinct tokens and needs
  two releases.
* Releasing a token releases only that hold. Releasing an unknown, already
  released or expired token does nothing and raises nothing: release is
  idempotent, so a plugin can release in a cancellation handler without tracking
  the reason the hold ended.
* When the last hold is released, the core processes the expiration again: an
  already elapsed expiration is applied then, not discarded. A plugin that
  submits a demand instead of releasing must release its hold once the demand is
  decided, so that the core reconciles the expired preset with the new
  intention.
* The methods are coroutines. They must return quickly and must not block.
* An exception or a timeout in the plugin side of the coordination is logged and
  never stops the core from expiring the preset.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class InterfacePresetExpirationHold(Protocol):
    """Optional runtime extension holding the processing of a timed-preset expiration."""

    async def async_hold_preset_expiration(self, origin: str, max_hold_sec: float) -> str:
        """Suspend the processing of the timed-preset expiration and return a token.

        ``origin`` identifies the holder, for logging. ``max_hold_sec`` is the
        requested duration, bounded by the core. The token is opaque: the caller
        uses it only to release the hold.
        """
        ...

    async def async_release_preset_expiration(self, token: str) -> None:
        """Release a hold. Idempotent: an unknown token does nothing."""
        ...
