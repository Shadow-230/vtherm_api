# API Reference

## VThermAPI

**Module**: `vtherm_api.vtherm_api`

Singleton stored in `hass.data[DOMAIN][VTHERM_API_NAME]`.

### Class methods

#### `VThermAPI.get_vtherm_api(hass=None) -> VThermAPI | None`

Get or create the singleton instance.

- If `hass` is provided, the singleton is created on first call and stored in `hass.data`.
- If `hass` is omitted, the existing singleton is returned if already created.

#### `VThermAPI.reset_vtherm_api() -> None`

Reset the singleton, clear the proportional-algorithm, feature-manager and UI plugin registries and remove the central
boiler decider.
Mainly useful in tests.

### Properties

| Property | Type            | Description                                           |
| -------- | --------------- | ----------------------------------------------------- |
| `hass`   | `HomeAssistant` | Home Assistant instance associated with the singleton |
| `name`   | `str`           | Always `"VThermAPI"`                                  |
| `now`    | `datetime`      | Timezone-aware datetime from Home Assistant           |

### Instance methods

#### `register_prop_algorithm(factory: InterfacePropAlgorithmFactory) -> None`

Register or replace a proportional algorithm factory by name.

#### `unregister_prop_algorithm(name: str) -> None`

Remove a proportional algorithm factory by name.

#### `get_prop_algorithm(name: str) -> InterfacePropAlgorithmFactory | None`

Return the factory registered for `name`, or `None`.

#### `list_prop_algorithms() -> list[str]`

Return registered factory names in sorted order.

#### `register_feature_manager(factory: InterfaceFeatureManagerFactory) -> None`

Register or replace a feature manager factory by name.

Unlike `register_manager(...)`, which attaches a single manager instance to the thermostats that already exist, this registry lets the core instantiate **one manager per thermostat** by calling `factory.create(runtime)` for every eligible thermostat (including thermostats built later).

Raises `ValueError` if `factory.name` is empty.

#### `unregister_feature_manager(name: str) -> None`

Remove a feature manager factory by name.

#### `get_feature_manager(name: str) -> InterfaceFeatureManagerFactory | None`

Return the feature manager factory registered for `name`, or `None`.

#### `list_feature_managers() -> list[str]`

Return registered feature manager factory names in sorted order.

#### `get_feature_manager_factories() -> list[InterfaceFeatureManagerFactory]`

Return the registered feature manager factories, sorted by name.
The core iterates over these factories when building a thermostat to instantiate one feature manager per eligible thermostat.

#### `await set_inhibition(vtherm_entity_id: str, stop_underlyings: bool) -> None`

Ask the targeted VTherm core to enter inhibition. `stop_underlyings` authorizes
only the optional physical entry stop; the core independently closes its command
gate, resolves the effective HVAC state, and suspends normal control.

Raises `LookupError` when no climate entity matches `vtherm_entity_id`, `TypeError`
when the matched entity does not implement the updated core operations or when
`stop_underlyings` is not a boolean, and `ValueError` for an empty entity ID.

Raises `InhibitionNotStartedError` while the VTherm has not restored its
inhibition state at startup; nothing is changed (see `is_inhibition_started`).

#### `await unset_inhibition(vtherm_entity_id: str) -> None`

Ask the targeted VTherm core to leave inhibition. Plugins call this only after
they confirm their own `INACTIVE` state. The core performs the exit
reconciliation and opens its command gate only when that operation succeeds.

Raises `InhibitionNotStartedError` while the VTherm has not restored its
inhibition state at startup; nothing is changed. Other errors are raised like
`set_inhibition`, plus the core's error when the exit reconciliation fails.

#### `is_inhibition_started(vtherm_entity_id: str) -> bool`

Return `True` once the targeted VTherm accepts `set_inhibition` and
`unset_inhibition`. A VTherm restores its inhibition state at the very
beginning of its startup; before that, both operations raise
`InhibitionNotStartedError`. A plugin checks this before calling, and checks
again later (for example at the VTherm's next state change) while it is
`False`. A core that does not expose this state accepts the operations at any
time and is reported started. Raises like `set_inhibition` when the target is
missing or does not support inhibition.

#### `link_to_vtherm(vtherm, plugin_vtherm_entity_id: str) -> None`

Search the Home Assistant climate component for a plugin climate entity matching `plugin_vtherm_entity_id`, then call `plugin.link_to_vtherm(vtherm)`.

This helper is only useful when your plugin climate is itself an HA climate entity.
For many integrations, direct linking through `PluginClimate.link_to_vtherm(...)` is simpler.

#### `register_manager(manager: InterfaceFeatureManager) -> None`

Register a feature manager across VTherm thermostat entities found in the Home Assistant climate component.

Only entities implementing `InterfaceThermostat` and exposing `device_info["model"] == DOMAIN` receive the manager.

#### `_set_now(now: datetime) -> None`

Testing helper that overrides the value returned by `api.now`.

### UI plugin registry

A UI plugin is an integration that adds screens to the
[Versatile Thermostat dashboard](https://github.com/bontiv/vtherm_dashboard). It declares itself here and serves a
JavaScript module that the dashboard loads. The guide for plugin authors (JavaScript side, load order, plugin status
page) is the dashboard's [Python API for UI plugins](https://github.com/bontiv/vtherm_dashboard/blob/main/docs/plugins/python-api.md).

The registry is **passive**. It checks the structure of a declaration and the uniqueness of its identifier, and keeps
the declarations in registration order. It does not sort the plugins, and it does not check the URL, the version
constraint, the identifiers `core` and `core_*` reserved for the native plugins of the dashboard, or the dependencies.
The dashboard does that each time it builds the list of plugins to load. Call these methods from the Home Assistant
event loop, for example in `async_setup_entry` and `async_unload_entry`. The registry is independent of the
proportional-algorithm and feature-manager registries.

<!-- example: ui-plugin-registry -->
```python
from vtherm_api import VThermAPI

PLUGIN_ID = "my_plugin"


async def async_setup_entry(hass, entry) -> bool:
    # Serve /my_plugin_static/my-plugin.js with a static path of your integration first.
    VThermAPI.get_vtherm_api(hass).register_ui_plugin(
        PLUGIN_ID,
        "/my_plugin_static/my-plugin.js",
        ">=1.0,<2.0",
        requires=["core"],
        load_after=["core_tpi"],
    )
    return True


async def async_unload_entry(hass, entry) -> bool:
    VThermAPI.get_vtherm_api(hass).unregister_ui_plugin(PLUGIN_ID)
    return True
```

#### `register_ui_plugin(plugin_id: str, js_url: str, dashboard_version: str, *, requires=None, load_after=None, load_before=None) -> None`

Declare a UI plugin.

| Parameter           | Type                         | Meaning                                                                                                            |
| ------------------- | ---------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| `plugin_id`         | `str`                        | Unique identifier. Surrounding spaces are removed.                                                                 |
| `js_url`            | `str`                        | URL of the JavaScript module, kept as given. The dashboard only loads a path of the instance that starts with `/`. |
| `dashboard_version` | `str`                        | Versions of the dashboard that the plugin supports, for example `">=1.0,<2.0"`, kept as given.                     |
| `requires`          | `list[str] \| tuple \| None` | Plugins that must be present. Surrounding spaces of each identifier are removed.                                   |
| `load_after`        | `list[str] \| tuple \| None` | Plugins to load before this one when they are present.                                                             |
| `load_before`       | `list[str] \| tuple \| None` | Plugins to load after this one when they are present.                                                              |

Registering again a declaration equal to the registered one (same identifier after removing spaces, same URL,
version constraint and dependencies) does nothing: `async_setup_entry` can run again, after a setup retry or for each
config entry of the integration, without unregistering first. The plugin keeps its place in `get_ui_plugins()`.

Raises `ValueError` in these cases. Nothing is registered, and an existing plugin is kept.

| Cause                                                                                                   | Message                                                                                                    |
| ------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| `plugin_id`, `js_url` or `dashboard_version` is not a string, or is empty after removing spaces         | `The UI plugin field '<name>' is required and must be a non-empty string`                                  |
| `requires`, `load_after` or `load_before` is not `None`, a list or a tuple (a single string is refused) | `The UI plugin field '<name>' must be a list of plugin identifiers`                                        |
| An item of `requires`, `load_after` or `load_before` is not a string, or is empty after removing spaces | `The UI plugin field '<name>' must only contain non-empty strings, got <value>` (the `repr()` of the item) |
| A different plugin with the same identifier is already registered                                       | `A UI plugin with the identifier '<id>' is already registered`                                             |

#### `unregister_ui_plugin(plugin_id: str) -> None`

Remove a UI plugin. Surrounding spaces are removed. An unknown identifier, or a value that is not a string, is
ignored. A removed identifier can be registered again; it then comes last in `get_ui_plugins()`.

#### `get_ui_plugins() -> list[UiPlugin]`

Return the registered UI plugins in registration order, or an empty list. The order is not a load order: a plugin
that requires another one can come first. Each call returns a new list.

#### `UiPlugin`

**Module**: `vtherm_api.ui_plugin`, exported by `vtherm_api`.

Immutable dataclass (`frozen=True`) that compares by value. Its constructor does not validate: `register_ui_plugin`
does.

| Field               | Type              | Default |
| ------------------- | ----------------- | ------- |
| `id`                | `str`             | none    |
| `js_url`            | `str`             | none    |
| `dashboard_version` | `str`             | none    |
| `requires`          | `tuple[str, ...]` | `()`    |
| `load_after`        | `tuple[str, ...]` | `()`    |
| `load_before`       | `tuple[str, ...]` | `()`    |

### Central boiler decider

The central boiler of Versatile Thermostat switches a central heat source - a boiler, a heat pump, a district-heating
valve or pump, or a helper that another integration follows - through the activation and deactivation commands of its
central configuration. Without a decider, two thresholds decide: the number of active VTherms and their total power. A
**central boiler decider** lets one plugin take that decision instead. The core still sends the commands, applies the
activation delay and the keep-alive, updates its central boiler binary sensor and fires `CENTRAL_BOILER_EVENT`: only
who decides changes.

At each decision, the core calls `decide_central_boiler(request)` on the registered decider:

| Answer  | Effect                                      |
| ------- | ------------------------------------------- |
| `True`  | heat                                        |
| `False` | do not heat                                 |
| `None`  | the thresholds decide, as without a decider |

The thresholds also decide while no decider is registered, when the decider raises an `Exception` or returns something
other than a bool or `None` (the core logs it), and as soon as its registration is removed. A `BaseException` that is
not an `Exception` (a cancellation, for example) is not caught. Turning off has no delay, so reloading a plugin can turn
the boiler off and on again. Keep the thresholds at values that are safe on their own. While the core's central
configuration is not loaded (during its reload, or with its central boiler turned off), the decider is not asked and
the boiler keeps its state; `request_central_boiler_decision` then raises `CentralBoilerDeciderNotConfiguredError`.

The core adds no rule of its own to the answer; for example, it does not check that a room asks for heat. The decider
is responsible for what its answer does to the equipment, for example that a circuit is open while the pump runs.

Rules for the decider:

- `decide_central_boiler` is a plain function, not a coroutine. It answers from memory, without input or output: it
  runs in the event loop, inside the decision of the core, which can call it more than once in one decision. An answer
  that blocks blocks Home Assistant; nothing interrupts it.
- It does not call `request_central_boiler_decision`, which would queue a decision that asks it again, an endless
  chain; nor does it register or remove a decider.
- When the plugin's own state changes, the plugin calls `request_central_boiler_decision()`. The core decides after
  the caller returns to the event loop.
- Since when the boiler is on or off: the core does not report it. The `last_changed` of its central boiler binary
  sensor is not the time of a switch: the sensor starts off at each start of Home Assistant, and it changes when the
  core sends a command, not when the equipment switches. A decider that needs on and off durations measures them
  itself, for example on the equipment, or from the time `request.is_on` changes between two decisions.

One decider at a time: a plugin with several config entries registers one decider, not one per entry, and a plugin
that only observes `threshold_decision` also takes the place. Call these methods, and the returned remove function,
from the Home Assistant event loop: from another thread they raise `RuntimeError` before changing anything. The core
also refuses, with `RuntimeError`, a request made from inside the decider's answer.

Register last in `async_setup_entry`, after everything that can fail or wait: registering and removing each make the
core decide, so a setup that fails after registering would hand the boiler to the decider and back at every retry.

Declare `versatile_thermostat` in the `dependencies` or `after_dependencies` of the plugin's manifest, so that Versatile
Thermostat is set up first: an API created by a plugin before it is a plain `VThermAPI`, which does not support the
decider and with which Versatile Thermostat's own setup fails.

<!-- example: central-boiler-decider -->
```python
from homeassistant.exceptions import ConfigEntryError

from vtherm_api import (
    CentralBoilerDeciderNotConfiguredError,
    CentralBoilerDeciderNotSupportedError,
    CentralBoilerDecisionRequest,
    VThermAPI,
)


class MyDecider:
    """Answers from the plugin's own state, kept in memory."""

    def __init__(self) -> None:
        # None until the plugin knows: the thresholds decide meanwhile.
        self.wants_heat: bool | None = None

    def decide_central_boiler(self, request: CentralBoilerDecisionRequest) -> bool | None:
        return self.wants_heat


async def async_setup_entry(hass, entry) -> None:
    decider = MyDecider()
    entry.runtime_data = decider
    # ... everything that can fail or wait comes before the registration ...
    try:
        # Home Assistant runs the removal at unload and after a failed setup.
        entry.async_on_unload(VThermAPI.get_vtherm_api(hass).register_central_boiler_decider(decider))
    except CentralBoilerDeciderNotSupportedError as err:
        raise ConfigEntryError("This Versatile Thermostat does not consult a central boiler decider") from err


def async_set_wants_heat(hass, entry, wants_heat: bool | None) -> None:
    """Called by the plugin when its own decision changes."""
    entry.runtime_data.wants_heat = wants_heat
    try:
        VThermAPI.get_vtherm_api(hass).request_central_boiler_decision()
    except CentralBoilerDeciderNotConfiguredError:
        return  # no command, or the central configuration is not loaded: nothing to decide
```

#### `register_central_boiler_decider(decider: InterfaceCentralBoilerDecider) -> Callable[[], None]`

Register the decider; one at a time. Return the function that removes this registration. Pass it to
`entry.async_on_unload`: Home Assistant runs it at unload and after a failed setup, so a setup retry registers again.
Calling it again, or after another decider registered, does nothing. Registering and removing ask the core to decide
again when its central boiler is configured.

| Cause                                                                                                                                                                | Error                                        | Message                                                                                                                      |
| -------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| The running core does not consult a decider (an older Versatile Thermostat)                                                                                          | `CentralBoilerDeciderNotSupportedError`      | `The Versatile Thermostat core does not support a central boiler decider`                                                    |
| `decider` is a class, does not implement `InterfaceCentralBoilerDecider`, or its `decide_central_boiler` is not a plain function (a coroutine function, for example) | `TypeError`                                  | `The central boiler decider must be an object implementing InterfaceCentralBoilerDecider with a plain decide_central_boiler` |
| A decider is already registered, this one or another; it is kept                                                                                                     | `CentralBoilerDeciderAlreadyRegisteredError` | `A central boiler decider is already registered: <module>.<class>`                                                           |

#### `request_central_boiler_decision() -> None`

Ask the core to decide the central boiler again. The core decides after the caller returns to the event loop, never
inside the call. While the core cannot decide yet (for example while Home Assistant starts), it decides, and asks the
decider, as soon as it can.

| Cause                                                                                                           | Error                                    | Message                                                                                                                            |
| --------------------------------------------------------------------------------------------------------------- | ---------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| The running core does not consult a decider (an older Versatile Thermostat)                                     | `CentralBoilerDeciderNotSupportedError`  | `The Versatile Thermostat core does not support a central boiler decider`                                                          |
| The central boiler has no activation or deactivation command, or the core's central configuration is not loaded | `CentralBoilerDeciderNotConfiguredError` | `The central boiler of Versatile Thermostat has no activation or deactivation command, or its central configuration is not loaded` |

#### `get_central_boiler_decider() -> InterfaceCentralBoilerDecider | None`

Return the registered decider, or `None`. The core reads it at each decision.

#### `CentralBoilerDecisionRequest`

**Module**: `vtherm_api.central_boiler`, exported by `vtherm_api`. Immutable dataclass (`frozen=True, slots=True`).

| Field                | Type           | Meaning                                                                                                                                                                                                                                                                                                                |
| -------------------- | -------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `threshold_decision` | `bool`         | True if the thresholds ask for heat now, as the core computes them. The core uses it when the decider answers `None`.                                                                                                                                                                                                  |
| `is_on`              | `bool \| None` | State of the last command the core sent, or of a state with no command configured. Not a reading of the equipment: the core does not check that the command took effect. Unchanged while the activation delay runs. `None` while unknown: after a start or a change of the commands, until the first state is applied. |

A later minor version can add fields at the end, with a default. Build the request by keyword in plugin tests.

#### `InterfaceCentralBoilerDecider`

**Module**: `vtherm_api.central_boiler`, exported by `vtherm_api`. Runtime-checkable protocol implemented by the
plugin: `decide_central_boiler(request: CentralBoilerDecisionRequest) -> bool | None`.

#### `InterfaceCentralBoilerRuntime`

**Module**: `vtherm_api.central_boiler`, exported by `vtherm_api`. Protocol implemented by the core, not by plugins:
`is_configured` (property) and `request_decision()`. The core's subclass of `VThermAPI` returns it from
`_get_central_boiler_runtime()`. `VThermAPI` itself returns `None`, so its `register_central_boiler_decider` and
`request_central_boiler_decision` raise `CentralBoilerDeciderNotSupportedError`.

#### Errors

`CentralBoilerDeciderError`, a `HomeAssistantError`, is the base of `CentralBoilerDeciderNotSupportedError`,
`CentralBoilerDeciderNotConfiguredError` and `CentralBoilerDeciderAlreadyRegisteredError`. **Module**:
`vtherm_api.central_boiler`, exported by `vtherm_api`.

---

## PluginClimate

**Module**: `vtherm_api.plugin_climate`

Helper bound to exactly one linked VTherm thermostat.
It can subscribe to VTherm events, cache the latest payload for each event type, and forward HA service calls to the linked thermostat.

### Constructor

```python
plugin = PluginClimate(hass)
```

### Linking methods

#### `link_to_vtherm(vtherm: Any) -> None`

Link the helper to a VTherm object.

- removes previous listeners
- stores the VTherm reference in `linked_vtherm`
- registers one HA listener for every `EventType`

Only events whose payload `entity_id` matches `linked_vtherm.entity_id` are processed.

#### `remove_listeners() -> None`

Remove all registered HA listeners.

### Properties

#### `linked_vtherm`

Return the currently linked VTherm object, or `None`.

#### `last_event_type`

Return the last handled `EventType`, or `None`.

### Event data helpers

#### `get_event_data(event_type: EventType) -> dict[str, Any]`

Return the most recent payload received for the given event type.
Returns `{}` if no event of that type has been seen yet.

### Event entrypoint

#### `handle_vtherm_event(event: Event) -> None`

Public wrapper around the internal event handling path.
Useful in tests or when invoking the dispatcher manually.

### Event handlers

Override only the handlers you need in a subclass:

| Method                                | Triggered by                      |
| ------------------------------------- | --------------------------------- |
| `handle_safety_event(event)`          | `EventType.SAFETY_EVENT`          |
| `handle_power_event(event)`           | `EventType.POWER_EVENT`           |
| `handle_temperature_event(event)`     | `EventType.TEMPERATURE_EVENT`     |
| `handle_hvac_mode_event(event)`       | `EventType.HVAC_MODE_EVENT`       |
| `handle_central_boiler_event(event)`  | `EventType.CENTRAL_BOILER_EVENT`  |
| `handle_preset_event(event)`          | `EventType.PRESET_EVENT`          |
| `handle_window_auto_event(event)`     | `EventType.WINDOW_AUTO_EVENT`     |
| `handle_auto_start_stop_event(event)` | `EventType.AUTO_START_STOP_EVENT` |
| `handle_timed_preset_event(event)`    | `EventType.TIMED_PRESET_EVENT`    |
| `handle_heating_failure_event(event)` | `EventType.HEATING_FAILURE_EVENT` |

### Action forwarding

#### `await call_linked_vtherm_action(action_name, action_data=None, blocking=False, context=None, return_response=False) -> Any`

Forward a service call to the linked VTherm thermostat.

Internally this becomes:

```python
await hass.services.async_call(
    domain=DOMAIN,
    service=action_name,
    service_data=action_data,
    blocking=blocking,
    context=context,
    target={"entity_id": linked_vtherm.entity_id},
    return_response=return_response,
)
```

Raises `RuntimeError` if no thermostat is linked.

---

## Interfaces

All interfaces are defined as runtime-checkable `Protocol` classes in `vtherm_api.interfaces`.

### InterfaceThermostat

Minimal contract expected of a VTherm thermostat entity.

| Member                      | Type           | Description               |
| --------------------------- | -------------- | ------------------------- |
| `name`                      | `str` property | Human-readable name       |
| `unique_id`                 | `str` property | Unique identifier         |
| `device_info`               | `DeviceInfo    | None` property            | HA device info |
| `register_manager(manager)` | method         | Accepts a feature manager |

### InterfaceFeatureManager

Contract for a feature manager registered through `VThermAPI.register_manager(...)`.

| Member                     | Signature                 | Description                                 |
| -------------------------- | ------------------------- | ------------------------------------------- |
| `name`                     | `str` property            | Logical manager name                        |
| `hass`                     | `HomeAssistant` property  | Home Assistant instance                     |
| `is_configured`            | `bool` property           | Whether the manager is configured           |
| `is_detected`              | `bool` property           | Whether the condition is currently detected |
| `post_init(entry_infos)`   | `(dict) -> None`          | Receive merged config                       |
| `start_listening(force)`   | `async (bool) -> None`    | Start subscriptions                         |
| `stop_listening()`         | `() -> bool               | None`                                       | Stop subscriptions |
| `refresh_state()`          | `async () -> bool`        | Refresh internal state                      |
| `restore_state(old_state)` | `(Any) -> None`           | Restore old state                           |
| `add_listener(func)`       | `(CALLBACK_TYPE) -> None` | Register cleanup callbacks                  |

### InterfaceThermostatRuntime

Runtime view exposed to proportional algorithm handlers and feature managers.

Version `0.13.0` adds `async_request_state_refresh()`, `has_valve_regulation` and
`vtherm_hvac_modes` to this protocol. Runtime implementations and plugin test
doubles must provide these three members; existing plugin manager and algorithm
interfaces are unchanged. The VTherm core must implement them before raising its
minimum API dependency to `0.13.0`.

#### Writable attributes

| Attribute                    | Type  | Description                |
| ---------------------------- | ----- | -------------------------- |
| `prop_algorithm`             | `Any` | Current algorithm object   |
| `minimal_activation_delay`   | `int` | Minimum activation delay   |
| `minimal_deactivation_delay` | `int` | Minimum deactivation delay |

#### Read-only properties

| Property                       | Type                     | Description                                                      |
| ------------------------------ | ------------------------ | ---------------------------------------------------------------- |
| `hass`                         | `HomeAssistant`          | Home Assistant instance                                          |
| `entity_id`                    | `str`                    | Entity id                                                        |
| `name`                         | `str`                    | Thermostat name                                                  |
| `unique_id`                    | `str`                    | Unique id                                                        |
| `entry_infos`                  | `ConfigData              | dict`                                                            | Merged thermostat config                                  |
| `now`                          | `datetime`               | Shared thermostat clock for runtime calculations                 |
| `has_valve_regulation`         | `bool`                   | Whether the thermostat uses valve regulation                     |
| `current_temperature`          | `float                   | None`                                                            | Room temperature                                          |
| `current_outdoor_temperature`  | `float                   | None`                                                            | Outdoor temperature                                       |
| `target_temperature`           | `float                   | None`                                                            | Target temperature                                        |
| `regulated_target_temperature` | `float                   | None`                                                            | Regulated target temperature used to drive the underlying |
| `last_temperature_slope`       | `float                   | None`                                                            | Latest temperature slope                                  |
| `vtherm_hvac_mode`             | `str                     | None`                                                            | VTherm HVAC mode                                          |
| `vtherm_hvac_modes`            | `Sequence[object]`       | Modes the thermostat currently accepts, excluding disabled modes |
| `hvac_action`                  | `str                     | None`                                                            | HVAC action                                               |
| `hvac_off_reason`              | `str                     | None`                                                            | HVAC off reason                                           |
| `cycle_min`                    | `int`                    | Cycle length in minutes                                          |
| `cycle_scheduler`              | `InterfaceCycleScheduler | None`                                                            | Cycle scheduler                                           |
| `is_device_active`             | `bool`                   | Whether the underlying device is on                              |
| `is_overpowering_detected`     | `bool`                   | Whether power shedding is active                                 |
| `underlying_fan_modes`         | `list[str]               | None`                                                            | Fan modes exposed by the underlying climate(s)            |

`has_valve_regulation` is a runtime fact, not a configuration key: auto-start/stop
managers use it to exclude valve-regulated thermostats. `vtherm_hvac_modes` is a
separate fact for validating a candidate stop mode. Its elements can be
core-specific HVAC mode objects; compare their string representations with the
candidate, rather than assuming they are Home Assistant enums or strings.

Managers keeping time-based state must read `thermostat.now`, never a local wall
clock such as `datetime.now()`. Two refreshes in the same control cycle observe
the same runtime clock value, so the second has no elapsed time and must not
accumulate state again. A local clock does not provide this deduplication.

#### Methods

| Method                                    | Signature             | Description                                                                  |
| ----------------------------------------- | --------------------- | ---------------------------------------------------------------------------- |
| `async_set_underlying_fan_mode(fan_mode)` | `async (str) -> None` | Send a fan mode to the underlying climate(s)                                 |
| `async_underlying_entity_turn_off()`      | `async () -> None`    | Turn off the underlying entities                                             |
| `async_request_state_refresh()`           | `async () -> None`    | Force immediate state recalculation and publication after a manager decision |
| `async_control_heating(timestamp, force)` | `async (datetime      | None, bool) -> bool`                                                         | Trigger VTherm control |
| `update_custom_attributes()`              | `() -> None`          | Refresh custom state attributes                                              |
| `async_write_ha_state()`                  | `() -> None`          | Publish state to Home Assistant                                              |

Await `thermostat.async_request_state_refresh()` on a manager state transition,
not on every control cycle. The thermostat marks its requested state as changed,
forces recalculation of its current state through the existing arbitration, and
publishes the result before returning. It does not override an HVAC mode or
expose the state manager. If the effective state is unchanged, the request
completes harmlessly. If the thermostat is not ready, it logs and returns without
raising or changing the published state; the plugin owns any retry policy.

### InterfaceTemperatureTimestampRuntime

Optional, runtime-checkable extension of `InterfaceThermostatRuntime`, exported
from `vtherm_api` and `vtherm_api.interfaces`. This extension adds no timestamp
requirements to the base runtime protocol; runtimes and plugin test doubles can
continue to implement the base protocol without timestamps.

| Property                       | Type                 | Description                         |
| ------------------------------ | -------------------- | ----------------------------------- |
| `last_temperature_measure`     | `datetime` or `None` | Room-temperature freshness clock    |
| `last_ext_temperature_measure` | `datetime` or `None` | Outdoor-temperature freshness clock |

VTherm exposes timezone-aware values in the Home Assistant time zone. `None` means
the timestamp is unavailable. Check the corresponding current temperature as well:
VTherm may initialize these clocks before a sensor value is available. Room
freshness can also be updated by a last-seen sensor, and both clocks can be reset
on a preset transition without a new temperature reading. Normal temperature
updates use the Home Assistant state's `last_updated`, with the runtime clock as
a fallback.

These properties expose the existing freshness semantics. They do not provide a
sensor acquisition timestamp, a unique observation ID, or a way to measure sensor
transport latency. Do not use timestamp changes alone to trigger observer
assimilation or learning. A plugin needing those guarantees still needs a separate
measurement source or a future core-backed observation contract.

### InterfaceVariationRuntime

Optional, runtime-checkable extension of `InterfaceThermostatRuntime`, exported
from `vtherm_api` and `vtherm_api.interfaces`.

| Property                       | Type            | Description                                            |
| ------------------------------ | --------------- | ------------------------------------------------------ |
| `requested_target_temperature` | `float \| None` | Target temperature requested, before feature overrides |
| `requested_preset`             | `str \| None`   | Preset requested, before feature overrides             |
| `intention_revision`           | `int`           | Revision of the requested state                        |

`intention_revision` increases each time the requested state changes, including
through a demand submitted with `async_request_external_demand`. A plugin compares
it with the revision carried by an observation to ignore an observation older
than the intention it already knows.

These members describe what the user asked for, before feature managers override
it. They are deliberately kept out of the base runtime protocol: a core that does
not implement them yet keeps satisfying `isinstance(thermostat,
InterfaceThermostatRuntime)`. Test the capability with `isinstance`.

### InterfaceUnderlyingDiagnosticsRuntime

Optional, runtime-checkable extension of `InterfaceThermostatRuntime`, exported
from `vtherm_api` and `vtherm_api.interfaces`.

| Property                 | Type                                    | Description                        |
| ------------------------ | --------------------------------------- | ---------------------------------- |
| `underlying_diagnostics` | `tuple[UnderlyingDiagnosticState, ...]` | Public facts about each underlying |

`UnderlyingDiagnosticState` carries `entity_id`, `commanded_hvac_mode`,
`observed_hvac_mode`, `observed_target_temperature`, `last_sent_temperature`,
`last_off_sent_at`, `target_temperature_step`, `min_temp`, `max_temp`,
`is_initialized` and `is_available`, in that order.

The core keeps ownership of the underlying objects; this view carries copied
facts only, and a plugin reads them without ever writing them. A thermostat
without an underlying climate returns an empty tuple. This view does not replace
`valve_diagnostics`, which stays dedicated to valve regulation.

### InterfacePropAlgorithmHandler

Lifecycle contract for one proportional algorithm handler instance.

| Method                              | Signature                           | Description                                           |
| ----------------------------------- | ----------------------------------- | ----------------------------------------------------- |
| `init_algorithm()`                  | `() -> None`                        | Initialize algorithm state                            |
| `async_added_to_hass()`             | `async () -> None`                  | Called when entity is added to HA                     |
| `async_startup()`                   | `async () -> None`                  | Called after VTherm startup                           |
| `remove()`                          | `() -> None`                        | Cleanup resources                                     |
| `control_heating(timestamp, force)` | `async (datetime                    | None, bool) -> None`                                  | Run one control iteration |
| `on_state_changed(changed)`         | `async (bool) -> None`              | React to thermostat state refreshes and state changes |
| `on_scheduler_ready(scheduler)`     | `(InterfaceCycleScheduler) -> None` | Receive scheduler                                     |
| `should_publish_intermediate()`     | `() -> bool`                        | Allow intermediate state publication                  |

### InterfacePropAlgorithmFactory

Factory registered in `VThermAPI`.

| Member               | Signature                                                       | Description                 |
| -------------------- | --------------------------------------------------------------- | --------------------------- |
| `name`               | `str` property                                                  | Unique algorithm identifier |
| `create(thermostat)` | `(InterfaceThermostatRuntime) -> InterfacePropAlgorithmHandler` | Create a handler            |

### InterfaceFeatureManagerFactory

Factory used by external integrations to register a feature manager instantiated **once per thermostat**. Registered through `VThermAPI.register_feature_manager(...)`.

| Member                 | Signature                                                 | Description                                                                                                                                                                  |
| ---------------------- | --------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `name`                 | `str` property                                            | Feature manager identifier (e.g. `"auto_fan"`)                                                                                                                               |
| `supports(thermostat)` | `(InterfaceThermostatRuntime) -> bool`                    | Return `True` when the manager is eligible for the thermostat, letting the core skip incompatible thermostats (for example a manager restricted to the `over_climate` scope) |
| `create(thermostat)`   | `(InterfaceThermostatRuntime) -> InterfaceFeatureManager` | Create a feature manager bound to the runtime thermostat                                                                                                                     |

### InterfaceCycleScheduler

Contract exposed by the VTherm cycle scheduler.

| Member                                      | Signature                          | Description                   |
| ------------------------------------------- | ---------------------------------- | ----------------------------- |
| `is_cycle_running`                          | `bool` property                    | Whether a cycle is active     |
| `register_cycle_start_callback(callback)`   | `(Callable) -> None`               | Register cycle start callback |
| `register_cycle_end_callback(callback)`     | `(Callable) -> None`               | Register cycle end callback   |
| `start_cycle(hvac_mode, on_percent, force)` | `async (Any, float, bool) -> None` | Start or update a cycle       |
| `cancel_cycle()`                            | `async () -> None`                 | Cancel the current cycle      |

### Command receipts

Module `vtherm_api.command_receipt`, all names re-exported from `vtherm_api`.

An optional extension of `InterfaceCycleScheduler`. `InterfaceCycleScheduler` itself is unchanged: a scheduler that does not implement the extension still satisfies it, and an algorithm plugin that ignores the extension keeps working as before.

A plugin tags each request with an opaque `request_id`; the scheduler echoes it in a receipt for the command it really applies, with the applied actuator power and the reasons why it differs from the request.

| Name                               | Kind             | Values / members                                                                                                                                                                                       |
| ---------------------------------- | ---------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `CommandReceiptKind`               | `StrEnum`        | `CYCLE_START="cycle_start"`, `UPDATE="update"`                                                                                                                                                         |
| `CommandAlteration`                | `StrEnum`        | `MIN_ON_OFF="min_on_off"` (switch), `VALVE_RETAINED="valve_retained"` (valve)                                                                                                                          |
| `AppliedCommandReceipt`            | frozen dataclass | `kind`, `request_id`, `hvac_mode`, `requested_on_percent`, `applied_on_percent`, `on_time_sec`, `off_time_sec`, `cycle_duration_sec`, `cycle_start_monotonic`, `monotonic`, `is_repeat`, `alterations` |
| `CommandReceiptCallback`           | type             | `Callable[[AppliedCommandReceipt], Awaitable[None]]`                                                                                                                                                   |
| `InterfaceCommandReceiptScheduler` | runtime protocol | extends `InterfaceCycleScheduler` with `is_valve_mode`, `register_command_receipt_callback(callback)` and `start_cycle(hvac_mode, on_percent, force=False, *, request_id=None)`                        |

`AppliedCommandReceipt` fields:

| Field                   | Type                           | Description                                                                                             |
| ----------------------- | ------------------------------ | ------------------------------------------------------------------------------------------------------- |
| `kind`                  | `CommandReceiptKind`           | Origin of the receipt                                                                                   |
| `request_id`            | `int` or `None`                | Echo of the `request_id` of `start_cycle`; `None` for an internal scheduler path or an untagged request |
| `hvac_mode`             | `str`                          | HVAC mode of the applied command                                                                        |
| `requested_on_percent`  | `float`                        | Request received for this `request_id`, clamped to [0, 1]                                               |
| `applied_on_percent`    | `float`                        | Actuator power applied: `on_time / cycle_duration` for a switch, the retained ratio for a valve         |
| `on_time_sec`           | `int`                          | On time of the cycle in seconds (diagnostic for a valve)                                                |
| `off_time_sec`          | `int`                          | Off time of the cycle in seconds (diagnostic for a valve)                                               |
| `cycle_duration_sec`    | `float`                        | Master cycle duration in seconds                                                                        |
| `cycle_start_monotonic` | `float` or `None`              | `time.monotonic()` at the start of the current master cycle; `None` for an `UPDATE` outside a cycle     |
| `monotonic`             | `float`                        | `time.monotonic()` at the emission of the receipt                                                       |
| `is_repeat`             | `bool`                         | `True` for an automatic restart at the end of a master cycle                                            |
| `alterations`           | `frozenset[CommandAlteration]` | Reasons why applied differs from requested; empty when only the normal quantization applies             |

Rules:

- **Tagging.** The plugin passes `request_id=` to `start_cycle`. The scheduler never interprets it: it stores it with the pending and the active request and echoes it in the receipt of the command it really applies. When the scheduler applies an older request than the latest one received, the receipt carries the older identifier.
- **`CYCLE_START`.** Emitted for each master-cycle start, including the automatic restart at the end of a master cycle (`is_repeat=True`, same `request_id`). It is emitted right after the cycle start callbacks and before the actuation.
- **`UPDATE`.** Emitted for each valve `start_cycle` that goes through the running-cycle path, even when the value is unchanged, and for each deferred valve update (`request_id=None`).
- **No receipt** for a switch request stored as pending during an active cycle; its receipt is emitted when it is applied.
- **Sticky alterations.** Alterations are sticky per `request_id`: an automatic restart inherits the alterations of the cycle that first applied the request.
- **Interruptions.** Command receipts do not cover cancellation, HVAC OFF or power shedding. Cycle-end callbacks can report a shortened cycle, while the optional [underlying power hook](#underlying-hooks) reports `STOP` to feature managers when the scheduler cancels a running cycle on a covered path.
- **Callbacks** are coroutines and are awaited. An exception raised by a callback is logged and does not break the cycle.
- **Capability detection.** Check `isinstance(scheduler, InterfaceCommandReceiptScheduler)` (or `hasattr(scheduler, "register_command_receipt_callback")`) before passing `request_id`, since a scheduler without the extension does not accept it.
- The receipt callback is registered separately from the cycle start callback, whose keyword signature is unchanged.

#### Limits for model-based algorithms

`requested_on_percent` is the value received by `start_cycle`, after any upstream
safety substitution or `max_on_percent` clipping. The current alterations describe
scheduler changes; an empty set does not establish that the algorithm's original
output reached the scheduler unchanged.

A receipt describes a scheduler command. It does not confirm device actuation or
measure physical power. For switches, the ratio is the scheduled duty cycle over
the master cycle, rather than a timestamped record of individual ON/OFF edges.
The cycle-start receipt is emitted before actuation.

`hvac_off_reason` and `is_overpowering_detected` provide runtime context. Polling
them does not supply the effective time of an interruption or its request identity.
Keep cycle-end handling and any power-history logic required by your model;
receipts alone are not a complete applied-power trace.

The [underlying power hook](#underlying-hooks) complements receipts with
per-device notifications, including `STOP` on covered paths. Its stop timestamp
marks the notification and carries no algorithm request ID or alteration reasons.

```python
from vtherm_api import AppliedCommandReceipt, InterfaceCommandReceiptScheduler


def on_scheduler_ready(self, scheduler) -> None:
    if isinstance(scheduler, InterfaceCommandReceiptScheduler):
        self._remove_receipt = scheduler.register_command_receipt_callback(self._on_receipt)


async def _on_receipt(self, receipt: AppliedCommandReceipt) -> None:
    ...
```

### Regulated temperature modifier

Module `vtherm_api.setpoint_modifier`, name re-exported from `vtherm_api`.

An optional extension of the feature manager contract. `InterfaceFeatureManager` is unchanged: a manager that does not implement the extension still satisfies it, and the core detects the capability with `hasattr(manager, "adjust_regulated_temperature")`.

| Name                        | Kind             | Members                                                                                  |
| --------------------------- | ---------------- | ---------------------------------------------------------------------------------------- |
| `InterfaceSetpointModifier` | runtime protocol | `adjust_regulated_temperature(desired, regulation_step, command_cause) -> float \| None` |

Rules:

- The core calls the method on a feature manager whose `is_configured` is `True`, each time an `over_climate` thermostat computes the regulated temperature. The call comes after the self-regulation and before the core adds the device temperature offset, rounds to `regulation_step`, filters a change smaller than the regulation delta and sends the result. The regulation period, the delta filter and the cycle stay under the control of the core.
- `desired` is the regulated temperature computed by the core. `regulation_step` is the step the core rounds to: a change smaller than this step is swallowed. `command_cause` is `None` for a regular regulation and `"underlying_tracking"` when the thermostat follows a change made on the device itself.
- The method returns the temperature to use, or `None` to keep `desired`.
- The method is a plain function, not a coroutine. It must be quick and must not block.
- When at least one configured manager implements the method, the core sends the regulated temperature to the underlyings before it changes their HVAC mode, so that a device does not start at its own stored setpoint. This does not happen when the device itself changed its mode.
- The manager sees the thermostat go OFF through `refresh_state`, which the core calls on every control cycle.
- An exception raised by the method is logged and does not break the regulation: `desired` is used.

### Underlying hooks

Module `vtherm_api.underlying_hooks`, names re-exported from `vtherm_api`. `UNDERLYING_HOOK_TIMEOUT_SEC` is in `vtherm_api.const` and re-exported too.

Three optional extensions of the feature manager contract that let a plugin follow the commands the core sends to the underlyings, for example to work around the quirks of a device model. `InterfaceFeatureManager` is unchanged: a manager implements only the hooks it needs, and the core detects each capability with `hasattr` on the method name.

| Name                              | Kind             | Members                                                                                                     |
| --------------------------------- | ---------------- | ----------------------------------------------------------------------------------------------------------- |
| `InterfaceUnderlyingHvacModeHook` | runtime protocol | `async_before_underlying_hvac_mode(climate_entity_id, hvac_mode, current_hvac_mode, command_cause) -> None` |
| `InterfaceValveCommandHook`       | runtime protocol | `async_after_valve_command(command: ValveCommand) -> None`                                                  |
| `InterfaceUnderlyingPowerHook`    | runtime protocol | `async_on_underlying_power(command: UnderlyingPowerCommand) -> None`                                        |
| `ValveCommand`                    | frozen dataclass | valve command really sent to a `valve_regulation` underlying                                                |
| `ValveCommandCause`               | `StrEnum`        | `REGULATION`, `TURN_OFF`, `STARTUP`, `REPAIR`, `RECALIBRATION`                                              |
| `UnderlyingPowerCommand`          | frozen dataclass | power requested from and applied to one underlying                                                          |
| `PowerCommandKind`                | `StrEnum`        | `CYCLE_START`, `UPDATE`, `STOP`                                                                             |
| `UNDERLYING_HOOK_TIMEOUT_SEC`     | constant         | `10`                                                                                                        |

Common rules:

- The hooks are notifications. None of them modifies or cancels the command of the core.
- Each hook is optional and independent. A manager can implement only one.
- The core calls a hook only on a feature manager whose `is_configured` is `True`.
- A hook is a coroutine awaited by the core. It must return quickly: a long treatment (waiting, kick) is scheduled with `async_call_later` or a task, without blocking the hook. The core stops waiting after `UNDERLYING_HOOK_TIMEOUT_SEC` seconds.
- An exception or a timeout is logged and never prevents the command of the core.
- A hook is called only if the command is really sent, by the core or, for a valve, by a plugin that took the write over through `InterfaceValveWriteHook`. It is not called if the inhibition gate blocks the command, if the requested mode is already in place or if the load shedding refuses to switch on.
- New enum values can be added in a minor version (`RECALIBRATION` came in 0.10.0). A hook must accept a `cause` or a `kind` it does not know, for example by ignoring it, rather than fail on it.
- HVAC modes are passed as `str`, like `InterfaceThermostatRuntime.vtherm_hvac_mode`.

`async_before_underlying_hvac_mode`:

- Called just before `climate.set_hvac_mode` is sent to the underlying climate, while this one is still in `current_hvac_mode`.
- `command_cause` is `None` for a regular command and `"underlying_tracking"` when the thermostat copies a change made on the device.
- For an `over_climate` with direct valve control going OFF, this hook is called before the OFF mode is sent, while the climate is still in `current_hvac_mode`. The valve is closed afterwards, by the regulation, with a `ValveCommand` whose `cause` is `REGULATION` and whose `hvac_mode` is `"off"`.
- A plugin that needs to act before OFF must do it in this hook. This hook receives no command object: the target mode is its `hvac_mode` parameter (`"off"` here). Use it, and not the Home Assistant state of the climate, which can still be on. `command.hvac_mode` only exists on the `ValveCommand` of `async_after_valve_command`.

`async_after_valve_command`:

- Called after the opening and closing degrees have been sent to a `valve_regulation` underlying.
- `ValveCommand` carries `climate_entity_id`, `opening_degree_entity_id`, `closing_degree_entity_id` (or `None`), `percent_open` (raw request, 0..100), `opening_degree`, `closing_degree` (or `None`), `hvac_mode`, `cause`, `requested_opening_degree` (the value of the core when the final value, changed through `InterfaceValveWriteHook`, differs from it, otherwise `None`) and `written_by_plugin` (`True` when a plugin wrote the valve itself).
- `cause` is `REGULATION` for the regulation cycle, `TURN_OFF` when an underlying is turned off directly or when an inhibition stops, `STARTUP` for the initial state check, `REPAIR` for a valve that drifted from the requested value or that is resynchronized after an inhibition, and `RECALIBRATION` for a valve forced to a full opening or a full closing by the valve recalibration of the core.
- To know the mode of the thermostat in this hook, read `command.hvac_mode` of the `ValveCommand` rather than the Home Assistant state of the climate.
- Since 0.10.0, the hook is called after each forced write of the valve recalibration, which did not call it in 0.9.0. A plugin that tracks the regulation must filter these commands on `cause`. It is called with `cause=RECALIBRATION`. `opening_degree` and `closing_degree` are the values forced on the entities (`closing_degree` is `None` when the thermostat has no closing entity), `percent_open` is 100 for the full opening and 0 for the full closing, `written_by_plugin` is `False` and `requested_opening_degree` is `None`.
- The initial priming of unknown degrees does not call this hook.
- `async_before_valve_write` is not called for the recalibration: it must travel the whole stroke, so a plugin cannot change or take over these writes. A plugin that owns a companion entity (for example a closing degree the thermostat does not drive) aligns it in `async_after_valve_command`.
- The hook is also called when a plugin wrote the valve itself, with the final value.

`async_on_underlying_power`:

- `UnderlyingPowerCommand` carries `underlying_entity_id`, `underlying_type` (`"switch"`, `"valve"` or `"valve_regulation"`), `climate_entity_id` (the climate driven by a `valve_regulation` underlying, otherwise `None`), `hvac_mode`, `kind`, `requested_on_percent` (clamped to [0, 1]), `applied_on_percent`, `on_time_sec`, `off_time_sec`, `cycle_duration_sec`, `start_offset_sec` (switch only, otherwise `None`), `is_repeat`, `cycle_start_monotonic` (`time.monotonic()` at the start of the master cycle the command belongs to, `None` when no cycle is running) and `monotonic` (`time.monotonic()` when the notification is built).
- `CYCLE_START`: at each cycle start, including the automatic restart (`is_repeat=True`). For a switch, one call per underlying with its `start_offset_sec`.
- `UPDATE`: at each valve update during a running cycle, even if the value does not change.
- `STOP`: when a running cycle is cancelled (OFF, load shedding, shutdown). `applied_on_percent` is then 0 and `cycle_start_monotonic` is `None`, as the cycle is over.
- `cycle_start_monotonic` is also `None` for an `UPDATE` emitted outside a cycle, like `AppliedCommandReceipt.cycle_start_monotonic`.
- The on/off toggles of a switch during the cycle do not trigger a notification. A switch turns on at `cycle_start_monotonic + start_offset_sec` and turns off `on_time_sec` later. The cycle is circular: when `start_offset_sec + on_time_sec` exceeds `cycle_duration_sec`, the off time wraps to the beginning of the cycle. These times are nominal, as the minimal activation and deactivation delays of the core can shift a toggle.
- The hook is called after the cycle start has been actuated, and the core awaits the managers one after the other (up to `UNDERLYING_HOOK_TIMEOUT_SEC` each). A notification can therefore arrive several seconds after the actuation: use `cycle_start_monotonic` and `monotonic`, never the reception time, to synchronize a device.
- It is distinct from `AppliedCommandReceipt`: the receipt is for the algorithm plugin and describes the whole thermostat, this hook is for feature managers and describes each underlying.

### Valve write hook

Module `vtherm_api.valve_write`, names re-exported from `vtherm_api`.

An optional extension of the feature manager contract that lets a plugin change the opening degree before the core writes it to a `valve_regulation` underlying, or write the valve itself. Unlike the underlying hooks, it can change the command of the core. `InterfaceFeatureManager` is unchanged, and the core detects the capability with `hasattr(manager, "async_before_valve_write")`.

| Name                      | Kind             | Members                                                                                    |
| ------------------------- | ---------------- | ------------------------------------------------------------------------------------------ |
| `InterfaceValveWriteHook` | runtime protocol | `async async_before_valve_write(request: ValveWriteRequest) -> ValveWriteDecision \| None` |
| `ValveWriteRequest`       | frozen dataclass | the write about to be done                                                                 |
| `ValveWriteDecision`      | frozen dataclass | the answer of the manager                                                                  |

`ValveWriteRequest` fields, in order:

| Field                      | Type                | Meaning                                                                      |
| -------------------------- | ------------------- | ---------------------------------------------------------------------------- |
| `climate_entity_id`        | `str`               | climate entity of the underlying                                             |
| `opening_degree_entity_id` | `str`               | opening degree entity                                                        |
| `closing_degree_entity_id` | `str \| None`       | closing degree entity, `None` when there is none                             |
| `percent_open`             | `int`               | raw request of the regulation, 0..100                                        |
| `opening_degree`           | `int`               | proposed value: the one of the core, or the one left by the previous manager |
| `requested_opening_degree` | `int`               | value computed by the core, before any manager                               |
| `max_opening_degree`       | `float`             | maximum of the opening degree entity                                         |
| `hvac_mode`                | `str`               | VTherm HVAC mode                                                             |
| `cause`                    | `ValveCommandCause` | why the core writes the valve                                                |

`ValveWriteDecision` fields, in order:

| Field            | Type            | Default | Meaning                                                                           |
| ---------------- | --------------- | ------- | --------------------------------------------------------------------------------- |
| `opening_degree` | `float \| None` | `None`  | new proposed value, `None` leaves it unchanged; rounded to an integer by the core |
| `handled`        | `bool`          | `False` | `True` when the plugin writes the valve itself                                    |
| `settle_sec`     | `float \| None` | `None`  | time before the core repairs the valve, `None` for the resend delay of the core   |

Rules:

- The core calls the method on a feature manager whose `is_configured` is `True`, in the order of the names of their factories (alphabetical), as returned by `get_feature_manager_factories()`.
- The call is made by `send_percent_open` of a `valve_regulation` underlying, for every cause, after the degrees are computed and before they are written. It is not made for the recalibration (see `async_after_valve_command`, called with `cause=RECALIBRATION`), for the initial priming of unknown degrees, nor when the inhibition gate blocks the write. `over_valve` is not covered.
- The method is a coroutine awaited by the core, which cancels the call after `UNDERLYING_HOOK_TIMEOUT_SEC` seconds and then writes the value it had before that manager. The method must therefore not write the valve itself: a plugin that takes the write over starts its sequence in a background task and returns its decision at once. Otherwise a write cut by the timeout races with the write of the core.
- The managers form a chain: each one receives in `opening_degree` the value left by the previous one.
- Returning `None` or an empty decision leaves the value unchanged.
- `opening_degree=X` makes X the value proposed to the next manager. X can be a float: the core rounds it to an integer and clamps it to `0..max_opening_degree`.
- `handled=True` means the plugin writes the valve itself. The chain stops and the core writes neither the opening nor the closing degree. `opening_degree`, when given, is the value the valve will end at, otherwise it is the proposed value. The plugin is then responsible for the closing degree too: the core does not check nor repair it after such a write.
- `settle_sec` is the time the core waits after the decision before it repairs the valve. It is taken into account with or without `handled`. When several managers give one, the largest is kept. `None` keeps the resend delay of the core. A negative or non-finite value is ignored. There is no upper bound: announce the real duration of the sequence, not a larger one, or a drifted valve stays unrepaired for that long.
- A repair goes through this method again, with the cause `REPAIR`.
- `async_after_valve_command` is called in all cases, with the final value. `ValveCommand.requested_opening_degree` is the value of the core when the final value differs from it, otherwise `None`. `ValveCommand.written_by_plugin` is `True` when a plugin wrote the valve.
- An exception, an invalid value or a timeout is logged, and the core goes on with the value it had before that manager.

### Calibration offset modifier

Module `vtherm_api.calibration_modifier`, names re-exported from `vtherm_api`.

An optional extension of the feature manager contract that lets a plugin adjust the calibration offset an `over_climate` thermostat writes to the calibration entity of a device. `InterfaceFeatureManager` is unchanged, and the core detects the capability with `hasattr(manager, "adjust_calibration_offset")`.

| Name                                 | Kind             | Members                                                                         |
| ------------------------------------ | ---------------- | ------------------------------------------------------------------------------- |
| `InterfaceCalibrationOffsetModifier` | runtime protocol | `adjust_calibration_offset(request: CalibrationOffsetRequest) -> float \| None` |
| `CalibrationOffsetRequest`           | frozen dataclass | the offset about to be written                                                  |

`CalibrationOffsetRequest` fields, in order:

| Field                   | Type    | Meaning                                                                       |
| ----------------------- | ------- | ----------------------------------------------------------------------------- |
| `climate_entity_id`     | `str`   | climate entity of the underlying                                              |
| `calibration_entity_id` | `str`   | calibration entity                                                            |
| `offset`                | `float` | proposed offset: the one of the core, or the one left by the previous manager |
| `requested_offset`      | `float` | offset computed by the core, clamped and rounded                              |
| `current_offset`        | `float` | raw value read from the calibration entity                                    |
| `local_temperature`     | `float` | temperature read from the device                                              |
| `room_temperature`      | `float` | temperature of the room, from the sensor of the VTherm                        |
| `min_offset`            | `float` | minimum of the calibration entity                                             |
| `max_offset`            | `float` | maximum of the calibration entity                                             |
| `step`                  | `float` | step of the calibration entity                                                |

Rules:

- The core calls the method on a feature manager whose `is_configured` is `True`, in the order of the names of their factories (alphabetical), as returned by `get_feature_manager_factories()`.
- The call is made by `synchronize_device_temperature` of an `over_climate` thermostat, only in calibration mode (`sync_with_calibration`), after the offset is computed and before it is compared with `current_offset`.
- The method is a plain function and does no input or output.
- The managers form a chain: each one receives in `offset` the value left by the previous one. Returning `None` keeps the value.
- The values are in the unit and the direction of the device. A device with an inverted sign receives `current_offset` as it is, and has all the data to compute the offset again.
- The core clamps the result to `min_offset..max_offset`, rounds it to `step`, and writes it only if it differs from `current_offset`.
- An exception or an invalid value is logged, and the core goes on with the value it had before that manager.

---

## Underlying observation

**Module**: `vtherm_api.underlying_observation`

Entry-side contract for a plugin that watches the underlying climates of an `over_climate` thermostat.

### Protocol

| Member                         | Signature                               | Description                   |
| ------------------------------ | --------------------------------------- | ----------------------------- |
| `async_on_underlying_observed` | `async (UnderlyingObservation) -> None` | Receive one changed attribute |

### `UnderlyingObservationKind`

| Value                | Meaning                            |
| -------------------- | ---------------------------------- |
| `hvac_mode`          | The delivered HVAC mode changed    |
| `target_temperature` | The delivered setpoint changed     |
| `hvac_action`        | The reported action changed        |
| `fan_mode`           | The reported fan mode changed      |
| `availability`       | The device became available or not |
| `removed`            | The underlying climate disappeared |

### `UnderlyingObservation` fields, in order

| Field                         | Type                        | Description                                                        |
| ----------------------------- | --------------------------- | ------------------------------------------------------------------ |
| `climate_entity_id`           | `str`                       | Underlying climate that changed                                    |
| `kind`                        | `UnderlyingObservationKind` | Which attribute changed                                            |
| `old_value`                   | `str \| float \| None`      | Previous delivered value                                           |
| `new_value`                   | `str \| float \| None`      | New delivered value                                                |
| `observed_hvac_mode`          | `str \| None`               | Mode context of the change                                         |
| `observed_target_temperature` | `float \| None`             | Usable delivered setpoint, `None` when out of `min_temp..max_temp` |
| `target_temperature_step`     | `float \| None`             | Setpoint step of the underlying                                    |
| `min_temp`                    | `float \| None`             | Lower bound of the thermostat                                      |
| `max_temp`                    | `float \| None`             | Upper bound of the thermostat                                      |
| `last_sent_temperature`       | `float \| None`             | Setpoint last sent by the core, the echo reference                 |
| `last_off_sent_at`            | `datetime \| None`          | Last time the core sent `off`, for a plugin-side post-OFF delay    |
| `is_initialized`              | `bool`                      | True once the core received a live state                           |
| `intention_revision`          | `int`                       | Revision of the requested state, to compare with the runtime       |
| `monotonic`                   | `float`                     | Observation time on the monotonic clock                            |

### Rules

- The call is a notification only. It never authorizes or refuses anything.
- One call carries one changed attribute. `observed_hvac_mode` and `observed_target_temperature` give the context of that change.
- The hook is called on the configured managers of an `over_climate` thermostat that has at least one underlying climate.
- It is called after the core updated its state cache, and never during initialization nor on a restored state.
- It is always called on `removed` and `availability`, so that a plugin can invalidate its candidates.
- `old_value` and `new_value` carry the value **delivered by the device**, before the core filters it. A setpoint outside the bounds arrives with `observed_target_temperature=None`, but the observation is still emitted.
- `last_sent_temperature` is the reference an echo is compared with. A plugin never writes the core cache.
- `intention_revision` is comparable with the runtime revision: an observation older than the intention the plugin already knows is ignored.
- An unknown `kind` must be ignored, not raised.

---

## External demand and induced commands

**Module**: `vtherm_api.external_demand`

Submit a mode or a setpoint with the semantics of a manual gesture, and report the commands the core derives from it.

### Protocols

| Protocol                             | Member                             | Side   |
| ------------------------------------ | ---------------------------------- | ------ |
| `InterfaceExternalDemandRuntime`     | `async_request_external_demand`    | Core   |
| `InterfaceUnderlyingCommandSentHook` | `async_on_underlying_command_sent` | Plugin |

Both take a single argument and return nothing (`async_request_external_demand` returns an `ExternalDemandResult`).

### `ExternalDemandStatus`

| Value       | Meaning                                        |
| ----------- | ---------------------------------------------- |
| `applied`   | The demand changed the requested state         |
| `unchanged` | The demand matched the state already in place  |
| `refused`   | Lock, unoffered mode, or value out of bounds   |
| `stale`     | `expected_revision` was already superseded     |
| `not_ready` | The thermostat is not ready to accept a demand |

### `ExternalDemand` fields, in order

| Field                  | Type            | Default | Description                                         |
| ---------------------- | --------------- | ------- | --------------------------------------------------- |
| `origin`               | `str`           | —       | Becomes the `command_cause` of the derived commands |
| `hvac_mode`            | `str \| None`   | `None`  | Requested mode                                      |
| `target_temperature`   | `float \| None` | `None`  | Requested setpoint                                  |
| `as_manual_gesture`    | `bool`          | `True`  | Apply the manual-gesture preset semantics           |
| `echo_of_device_state` | `bool`          | `False` | Record the value as an already-sent reference       |
| `expected_revision`    | `int \| None`   | `None`  | Abandon the demand if the revision moved on         |
| `monotonic`            | `float \| None` | `None`  | Demand time on the monotonic clock                  |

### `ExternalDemandResult` fields, in order

| Field                        | Type                   | Description                        |
| ---------------------------- | ---------------------- | ---------------------------------- |
| `status`                     | `ExternalDemandStatus` | Outcome                            |
| `reason`                     | `str`                  | Human-readable justification       |
| `adopted_hvac_mode`          | `str \| None`          | Mode the core adopted              |
| `adopted_target_temperature` | `float \| None`        | Setpoint the core adopted          |
| `intention_revision`         | `int`                  | Revision after the demand          |
| `demand_id`                  | `str \| None`          | Opaque token, reused in the report |

### `UnderlyingCommandReport` fields, in order

| Field                | Type                       | Description                                             |
| -------------------- | -------------------------- | ------------------------------------------------------- |
| `climate_entity_id`  | `str`                      | Target of the derived command                           |
| `kind`               | `UnderlyingCommandKind`    | `hvac_mode` or `target_temperature`                     |
| `hvac_mode`          | `str \| None`              | Mode of the command                                     |
| `target_temperature` | `float \| None`            | Setpoint of the command                                 |
| `origin`             | `str`                      | Origin carried by the demand                            |
| `outcome`            | `UnderlyingCommandOutcome` | `sent`, `already_in_place`, `blocked`, `shed`, `failed` |
| `is_deferred`        | `bool`                     | True for a delayed resend of the core                   |
| `demand_id`          | `str \| None`              | Token of the demand this command comes from             |
| `monotonic`          | `float`                    | Report time on the monotonic clock                      |

### Rules

- `origin` becomes the `command_cause` of the derived commands. The core knows no named value: only "non-null origin = induced command" matters.
- `as_manual_gesture=True` applies the existing manual-gesture semantics: preset override with a return if a duration is configured, otherwise the `none` preset, and cancellation of the timed preset without restoring its former request.
- `echo_of_device_state=True` makes the core record the value in its send reference. This is the contractual substitute for the private `mark_temperature_as_sent`: a plugin never writes that cache.
- `expected_revision` lets a plugin abandon an obsolete adoption; a superseded revision returns `stale` and changes nothing.
- `refused` covers the lock, a mode the thermostat does not offer, and a value out of bounds. `not_ready` is distinct.
- `demand_id` is an opaque token carried into the report, so a plugin correlates its own induced commands.
- The report is called **once per attempt** that carries a non-null `origin`, and for `sent` it arrives **after** the `climate.*` call returns. Counting is therefore post-hoc: the plugin learns the send after it happened.
- The report is also called for the attempts that sent nothing (`blocked`, `shed`, `already_in_place`, `failed`), so a plugin distinguishes an admitted attempt from an absence of send.
- `is_deferred=True` marks the delayed resends of the core, which must not be confused with an immediate send.
- Ordinary thermostat commands (`origin=None`) produce no report: a plugin cap never applies to normal regulation.

---

## External command

**Module**: `vtherm_api.external_command`

Tell a feature manager that a command was received by the thermostat, and where it came from.

### Protocol

| Member                      | Signature                             | Description         |
| --------------------------- | ------------------------------------- | ------------------- |
| `async_on_external_command` | `async (ExternalCommandInfo) -> None` | Receive the command |

### `ExternalCommandKind`

| Value                | Meaning                    |
| -------------------- | -------------------------- |
| `hvac_mode`          | HVAC mode request          |
| `temperature`        | Setpoint request           |
| `preset`             | Preset request             |
| `fan_mode`           | Fan mode request           |
| `humidity`           | Humidity request           |
| `timed_preset`       | Timed-preset request       |
| `preset_temperature` | Preset temperature request |
| `recalibration`      | Recalibration request      |

### `ExternalCommandSource`

| Value      | Meaning                       |
| ---------- | ----------------------------- |
| `user`     | A user gesture                |
| `internal` | An internal write of the core |

### `ExternalCommandInfo` fields, in order

| Field                | Type                    | Description                           |
| -------------------- | ----------------------- | ------------------------------------- |
| `kind`               | `ExternalCommandKind`   | Which command was received            |
| `source`             | `ExternalCommandSource` | `user` or `internal`                  |
| `origin`             | `str \| None`           | Origin of the command, `None` if none |
| `intention_revision` | `int`                   | Revision after the command            |
| `monotonic`          | `float`                 | Command time on the monotonic clock   |

### Rules

- The core calls this hook at each point where it currently runs its internal rearm. A plugin sees a new intention and rearms its candidates and its budget.
- `source` tells `user` from an `internal` write of the core, so that a timed-preset resumption or a recalibration is not mistaken for a user gesture.
- `origin` is `None` for an ordinary command, which lets a plugin ignore the induced commands it already knows about.
- An unknown `kind` must be ignored.

---

## Timed-preset expiration hold

**Module**: `vtherm_api.timed_preset`

Suspend the processing of a timed-preset expiration while a plugin debounces a value.

### Protocol

| Member                            | Signature                                         | Description              |
| --------------------------------- | ------------------------------------------------- | ------------------------ |
| `async_hold_preset_expiration`    | `async (origin: str, max_hold_sec: float) -> str` | Take a hold, get a token |
| `async_release_preset_expiration` | `async (token: str) -> None`                      | Release a hold           |

### Rules

- The hold **does not** move the end date of the preset. It only suspends the processing of its expiration.
- `max_hold_sec` is a request, which the core bounds with its own limit.
- The core releases the hold by itself at the bound at the latest, on a change of intention revision, and when the thermostat unloads.
- Two holds taken on the same `origin` yield two distinct tokens.
- `async_release_preset_expiration` is idempotent and accepts an unknown token without raising.
- Releasing the last hold re-processes an expiration that elapsed during the hold, rather than discarding it.

---

## Constants and EventType

**Module**: `vtherm_api.const`

### Domain constants

| Constant          | Value                    | Description                          |
| ----------------- | ------------------------ | ------------------------------------ |
| `DOMAIN`          | `"versatile_thermostat"` | VTherm service domain                |
| `VTHERM_API_NAME` | `"vtherm_api"`           | Singleton key in `hass.data[DOMAIN]` |

### EventType enum

```python
from vtherm_api.const import EventType

EventType.SAFETY_EVENT
EventType.POWER_EVENT
EventType.TEMPERATURE_EVENT
EventType.HVAC_MODE_EVENT
EventType.CENTRAL_BOILER_EVENT
EventType.PRESET_EVENT
EventType.WINDOW_AUTO_EVENT
EventType.AUTO_START_STOP_EVENT
EventType.TIMED_PRESET_EVENT
EventType.HEATING_FAILURE_EVENT
```

---

## Logging helpers

**Module**: `vtherm_api.log_collector`

#### `get_vtherm_logger(name: str) -> VThermLogger`

Return a `VThermLogger` whose records are also captured by the in-memory ring buffer used by VTherm.

#### `write_event_log(logger: logging.Logger, vtherm: object, message: str) -> None`

Write a highlighted `NEW EVENT` entry for a thermostat into the logs.
This mirrors the historical `write_event_log` helper of the Versatile Thermostat core so that plugins can emit the same recognizable event lines captured by the in-memory collector.

```python
import logging

from vtherm_api.log_collector import get_vtherm_logger, write_event_log

_LOGGER = get_vtherm_logger(__name__)

write_event_log(_LOGGER, thermostat, "auto_fan set to high")
```


### Inhibition (issue #2087)

`VThermAPI` exposes two inhibition operations and one check:

- `await api.set_inhibition(vtherm_entity_id, stop_underlyings)`;
- `await api.unset_inhibition(vtherm_entity_id)`;
- `api.is_inhibition_started(vtherm_entity_id)`: `True` once the VTherm has
  restored its inhibition state at startup. Before that, both operations raise
  `InhibitionNotStartedError` (exported by `vtherm_api`) and change nothing.

The target is a VTherm climate entity implementing the core operations
`async_set_inhibition(bool)` and `async_unset_inhibition()`, and optionally
the boolean property `is_inhibition_started`. The API directly delegates to
those operations; it does not expose a Home Assistant service,
provider, factory, callback, status, policy, or source configuration.

An inhibition plugin owns its sources, delays, bypass, lifecycle, business
persistence, and `ACTIVE` / `INACTIVE` / `UNKNOWN` status. It calls
`set_inhibition` for `ACTIVE` and `UNKNOWN`, then calls `unset_inhibition` only
after it confirms `INACTIVE`. The core owns the effective `OFF` state, command
gate, entry stop, and exit reconciliation.
