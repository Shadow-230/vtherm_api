"""Tests for the central boiler decider exposed by VThermAPI."""

from __future__ import annotations

import re
from dataclasses import FrozenInstanceError
from pathlib import Path
from types import SimpleNamespace

import pytest
from homeassistant.exceptions import ConfigEntryError

from src.vtherm_api.central_boiler import (
    CentralBoilerDeciderAlreadyRegisteredError,
    CentralBoilerDeciderNotConfiguredError,
    CentralBoilerDeciderNotSupportedError,
    CentralBoilerDecisionRequest,
)
from src.vtherm_api.const import DOMAIN
from src.vtherm_api.vtherm_api import VThermAPI


class FakeRuntime:
    """The central boiler of a core, counting the decisions requested from it."""

    def __init__(self, is_configured: bool = True) -> None:
        self.is_configured = is_configured
        self.requests = 0
        self.error: Exception | None = None

    def request_decision(self) -> None:
        if self.error is not None:
            raise self.error
        self.requests += 1


class CoreAPI(VThermAPI):
    """The API of a core that consults a central boiler decider."""

    def __init__(self) -> None:
        super().__init__()
        self.runtime = FakeRuntime()

    def _get_central_boiler_runtime(self) -> FakeRuntime:
        return self.runtime


class Decider:
    """A plugin-style decider giving a fixed answer."""

    def __init__(self, answer: bool | None = None) -> None:
        self.answer = answer

    def decide_central_boiler(self, request: CentralBoilerDecisionRequest) -> bool | None:
        return self.answer


class OtherDecider(Decider):
    """A decider of another plugin."""


class AsyncDecider:
    """A decider wrongly written as a coroutine."""

    async def decide_central_boiler(self, request: CentralBoilerDecisionRequest) -> bool | None:
        return True


class NotCallableDecider:
    """An object whose decide_central_boiler is not a function."""

    decide_central_boiler = True


class FakeEntry:
    """A config entry reduced to its unload callbacks, run as Home Assistant does at unload and after a failed setup."""

    def __init__(self) -> None:
        self.runtime_data = None
        self._on_unload: list = []

    def async_on_unload(self, func) -> None:
        self._on_unload.append(func)

    def run_unload_callbacks(self) -> None:
        while self._on_unload:
            self._on_unload.pop()()


class FakeHass(SimpleNamespace):
    """A minimal Home Assistant-like object; ``on_loop_thread`` False plays a call from another thread."""

    def __init__(self) -> None:
        super().__init__(data={DOMAIN: {}}, config=SimpleNamespace(time_zone="UTC"), on_loop_thread=True, thread_checks=[])

    def verify_event_loop_thread(self, what: str) -> None:
        self.thread_checks.append(what)
        if not self.on_loop_thread:
            raise RuntimeError(f"Detected code that calls {what} from a thread other than the event loop")


@pytest.fixture(name="hass")
def hass_fixture():
    """Return a minimal Home Assistant-like object."""
    CoreAPI.reset_vtherm_api()
    VThermAPI.reset_vtherm_api()
    hass = FakeHass()
    yield hass
    CoreAPI.reset_vtherm_api()
    VThermAPI.reset_vtherm_api()


@pytest.fixture(name="api")
def api_fixture() -> CoreAPI:
    """Return the API of a core that consults a decider, with a configured central boiler."""
    return CoreAPI()


def test_the_request_is_immutable() -> None:
    request = CentralBoilerDecisionRequest(threshold_decision=True, is_on=None)

    with pytest.raises(FrozenInstanceError):
        request.is_on = True  # type: ignore[misc]


def test_a_core_without_the_extension_point_refuses_the_decider() -> None:
    api = VThermAPI()

    with pytest.raises(CentralBoilerDeciderNotSupportedError):
        api.register_central_boiler_decider(Decider())

    assert api.get_central_boiler_decider() is None


@pytest.mark.parametrize("not_a_decider", [object(), Decider, AsyncDecider(), NotCallableDecider()], ids=["no method", "a class", "async", "not callable"])
def test_an_object_that_is_not_a_decider_is_refused(api: CoreAPI, not_a_decider) -> None:
    with pytest.raises(TypeError):
        api.register_central_boiler_decider(not_a_decider)

    assert api.get_central_boiler_decider() is None
    assert api.runtime.requests == 0


@pytest.mark.parametrize(("is_configured", "requests"), [(True, 1), (False, 0)])
def test_register_stores_the_decider_and_asks_for_a_decision_when_configured(api: CoreAPI, is_configured: bool, requests: int) -> None:
    api.runtime.is_configured = is_configured
    decider = Decider()

    remove = api.register_central_boiler_decider(decider)

    assert callable(remove)
    assert api.get_central_boiler_decider() is decider
    assert api.runtime.requests == requests


@pytest.mark.parametrize("second", ["another", "the same"])
def test_a_second_registration_is_refused_and_the_first_kept(api: CoreAPI, second: str) -> None:
    first = Decider()
    api.register_central_boiler_decider(first)

    with pytest.raises(CentralBoilerDeciderAlreadyRegisteredError, match=re.escape(f"registered: {__name__}.Decider")):
        api.register_central_boiler_decider(OtherDecider() if second == "another" else first)

    assert api.get_central_boiler_decider() is first
    assert api.runtime.requests == 1


def test_a_failed_registration_leaves_no_decider(api: CoreAPI) -> None:
    api.runtime.error = RuntimeError("called outside the event loop")

    with pytest.raises(RuntimeError):
        api.register_central_boiler_decider(Decider())

    assert api.get_central_boiler_decider() is None
    api.runtime.error = None
    api.register_central_boiler_decider(Decider())
    assert api.get_central_boiler_decider() is not None


def test_the_remove_function_removes_only_its_own_registration(api: CoreAPI) -> None:
    remove_first = api.register_central_boiler_decider(Decider())

    remove_first()
    assert api.get_central_boiler_decider() is None
    assert api.runtime.requests == 2

    remove_first()
    assert api.runtime.requests == 2

    second = Decider()
    api.register_central_boiler_decider(second)
    remove_first()
    assert api.get_central_boiler_decider() is second
    assert api.runtime.requests == 3


def test_an_old_remove_function_does_not_remove_a_new_registration_of_the_same_decider(api: CoreAPI) -> None:
    decider = Decider()
    remove_first = api.register_central_boiler_decider(decider)
    remove_first()
    api.register_central_boiler_decider(decider)

    remove_first()

    assert api.get_central_boiler_decider() is decider


def test_removing_while_unconfigured_asks_for_no_decision(api: CoreAPI) -> None:
    remove = api.register_central_boiler_decider(Decider())
    api.runtime.is_configured = False

    remove()

    assert api.get_central_boiler_decider() is None
    assert api.runtime.requests == 1


def test_request_central_boiler_decision(api: CoreAPI) -> None:
    with pytest.raises(CentralBoilerDeciderNotSupportedError):
        VThermAPI().request_central_boiler_decision()

    api.runtime.is_configured = False
    with pytest.raises(CentralBoilerDeciderNotConfiguredError):
        api.request_central_boiler_decision()
    assert api.runtime.requests == 0

    api.runtime.is_configured = True
    api.request_central_boiler_decision()
    assert api.runtime.requests == 1


def test_a_call_from_another_thread_fails_before_anything_changes(hass) -> None:
    """The thread is checked by the facade, at the plugin's call: Home Assistant's report then names the plugin."""
    api = CoreAPI.get_vtherm_api(hass)
    hass.on_loop_thread = False

    with pytest.raises(RuntimeError):
        api.register_central_boiler_decider(Decider())
    assert api.get_central_boiler_decider() is None and api.runtime.requests == 0

    hass.on_loop_thread = True
    decider = Decider()
    remove = api.register_central_boiler_decider(decider)
    requests = api.runtime.requests
    hass.on_loop_thread = False
    with pytest.raises(RuntimeError):
        api.request_central_boiler_decision()
    with pytest.raises(RuntimeError):
        remove()
    assert api.get_central_boiler_decider() is decider and api.runtime.requests == requests

    hass.on_loop_thread = True
    remove()
    assert api.get_central_boiler_decider() is None
    assert hass.thread_checks[:4] == ["register_central_boiler_decider", "register_central_boiler_decider", "request_central_boiler_decision", "remove_central_boiler_decider"]


def test_reset_clears_the_decider(hass) -> None:
    api = CoreAPI.get_vtherm_api(hass)
    api.register_central_boiler_decider(Decider())

    CoreAPI.reset_vtherm_api()

    assert api.get_central_boiler_decider() is None


def test_an_unused_remove_function_from_before_a_reset_does_not_remove_a_new_decider(api: CoreAPI) -> None:
    """The registration can disappear without its remove function, as on a reset; that function must then not remove the next decider."""
    remove_first = api.register_central_boiler_decider(Decider())
    api._central_boiler_decider = None  # pylint: disable=protected-access  # what reset_vtherm_api does to the instance
    second = OtherDecider()
    api.register_central_boiler_decider(second)

    remove_first()

    assert api.get_central_boiler_decider() is second


# --- Documentation ----------------------------------------------------------------------------------------------------------------------

API_REFERENCE = Path(__file__).resolve().parent.parent / "documentation" / "en" / "api-reference.md"


def _documented_example() -> dict:
    """Run the example of the central boiler decider in the API reference, importing the package under test."""
    text = API_REFERENCE.read_text(encoding="utf-8")
    block = text.split("<!-- example: central-boiler-decider -->", 1)[1].split("```python", 1)[1].split("```", 1)[0]
    namespace: dict = {}
    exec(compile(block.replace("from vtherm_api import", "from src.vtherm_api import"), str(API_REFERENCE), "exec"), namespace)  # pylint: disable=exec-used
    return namespace


@pytest.mark.asyncio
async def test_the_documented_example_runs_and_registers_again_after_an_unload(hass) -> None:
    example = _documented_example()
    api = CoreAPI.get_vtherm_api(hass)
    entry = FakeEntry()

    assert await example["async_setup_entry"](hass, entry) is None
    assert api.get_central_boiler_decider() is entry.runtime_data
    request = CentralBoilerDecisionRequest(threshold_decision=True, is_on=False)
    assert entry.runtime_data.decide_central_boiler(request) is None

    example["async_set_wants_heat"](hass, entry, False)
    assert entry.runtime_data.decide_central_boiler(request) is False
    assert api.runtime.requests == 2

    # A failed setup: Home Assistant runs the unload callbacks, then the retry registers again.
    entry.run_unload_callbacks()
    assert api.get_central_boiler_decider() is None
    assert await example["async_setup_entry"](hass, entry) is None
    assert api.get_central_boiler_decider() is entry.runtime_data

    api.runtime.is_configured = False
    requests = api.runtime.requests
    example["async_set_wants_heat"](hass, entry, True)
    assert entry.runtime_data.wants_heat is True
    assert api.runtime.requests == requests

    entry.run_unload_callbacks()
    assert api.get_central_boiler_decider() is None


@pytest.mark.asyncio
async def test_the_documented_example_on_a_core_without_the_extension_point(hass) -> None:
    example = _documented_example()
    VThermAPI.get_vtherm_api(hass)

    with pytest.raises(ConfigEntryError):
        await example["async_setup_entry"](hass, FakeEntry())
