"""Public package for the Versatile Thermostat API."""

from .calibration_modifier import (
    CalibrationOffsetRequest,
    InterfaceCalibrationOffsetModifier,
)
from .central_boiler import (
    CentralBoilerDeciderAlreadyRegisteredError,
    CentralBoilerDeciderError,
    CentralBoilerDeciderNotConfiguredError,
    CentralBoilerDeciderNotSupportedError,
    CentralBoilerDecisionRequest,
    InterfaceCentralBoilerDecider,
    InterfaceCentralBoilerRuntime,
)
from .command_receipt import (
    AppliedCommandReceipt,
    CommandAlteration,
    CommandReceiptCallback,
    CommandReceiptKind,
    InterfaceCommandReceiptScheduler,
)
from .const import UNDERLYING_HOOK_TIMEOUT_SEC
from .external_command import (
    ExternalCommandInfo,
    ExternalCommandKind,
    ExternalCommandSource,
    InterfaceExternalCommandHook,
)
from .external_demand import (
    ExternalDemand,
    ExternalDemandResult,
    ExternalDemandStatus,
    InterfaceExternalDemandRuntime,
    InterfaceUnderlyingCommandSentHook,
    UnderlyingCommandKind,
    UnderlyingCommandOutcome,
    UnderlyingCommandReport,
)
from .inhibition import InhibitionNotStartedError
from .interfaces import (
    InterfaceCycleScheduler,
    InterfaceFeatureManager,
    InterfaceFeatureManagerFactory,
    InterfacePropAlgorithmFactory,
    InterfacePropAlgorithmHandler,
    InterfaceTemperatureTimestampRuntime,
    InterfaceThermostat,
    InterfaceThermostatRuntime,
    InterfaceUnderlyingDiagnosticsRuntime,
    InterfaceVariationRuntime,
    UnderlyingDiagnosticState,
    ValveDiagnosticState,
)
from .log_collector import (
    VThermLogEntry,
    VThermLogger,
    VThermLogHandler,
    async_export_logs,
    get_vtherm_logger,
    write_event_log,
)
from .plugin_climate import PluginClimate
from .setpoint_modifier import InterfaceSetpointModifier
from .timed_preset import InterfacePresetExpirationHold
from .ui_plugin import UiPlugin
from .underlying_hooks import (
    InterfaceUnderlyingHvacModeHook,
    InterfaceUnderlyingPowerHook,
    InterfaceValveCommandHook,
    PowerCommandKind,
    UnderlyingPowerCommand,
    ValveCommand,
    ValveCommandCause,
)
from .underlying_observation import (
    InterfaceUnderlyingObservationHook,
    UnderlyingObservation,
    UnderlyingObservationKind,
)
from .valve_write import InterfaceValveWriteHook, ValveWriteDecision, ValveWriteRequest
from .vtherm_api import VThermAPI

__version__ = "0.15.0"

__all__ = [
    "UNDERLYING_HOOK_TIMEOUT_SEC",
    "AppliedCommandReceipt",
    "CalibrationOffsetRequest",
    "CentralBoilerDeciderAlreadyRegisteredError",
    "CentralBoilerDeciderError",
    "CentralBoilerDeciderNotConfiguredError",
    "CentralBoilerDeciderNotSupportedError",
    "CentralBoilerDecisionRequest",
    "CommandAlteration",
    "CommandReceiptCallback",
    "CommandReceiptKind",
    "ExternalCommandInfo",
    "ExternalCommandKind",
    "ExternalCommandSource",
    "ExternalDemand",
    "ExternalDemandResult",
    "ExternalDemandStatus",
    "InhibitionNotStartedError",
    "InterfaceCalibrationOffsetModifier",
    "InterfaceCentralBoilerDecider",
    "InterfaceCentralBoilerRuntime",
    "InterfaceCommandReceiptScheduler",
    "InterfaceCycleScheduler",
    "InterfaceExternalCommandHook",
    "InterfaceExternalDemandRuntime",
    "InterfaceFeatureManager",
    "InterfaceFeatureManagerFactory",
    "InterfacePresetExpirationHold",
    "InterfacePropAlgorithmFactory",
    "InterfacePropAlgorithmHandler",
    "InterfaceSetpointModifier",
    "InterfaceTemperatureTimestampRuntime",
    "InterfaceThermostat",
    "InterfaceThermostatRuntime",
    "InterfaceUnderlyingCommandSentHook",
    "InterfaceUnderlyingDiagnosticsRuntime",
    "InterfaceUnderlyingHvacModeHook",
    "InterfaceUnderlyingObservationHook",
    "InterfaceUnderlyingPowerHook",
    "InterfaceValveCommandHook",
    "InterfaceValveWriteHook",
    "InterfaceVariationRuntime",
    "PluginClimate",
    "PowerCommandKind",
    "UiPlugin",
    "UnderlyingCommandKind",
    "UnderlyingCommandOutcome",
    "UnderlyingCommandReport",
    "UnderlyingDiagnosticState",
    "UnderlyingObservation",
    "UnderlyingObservationKind",
    "UnderlyingPowerCommand",
    "VThermAPI",
    "VThermLogEntry",
    "VThermLogHandler",
    "VThermLogger",
    "ValveCommand",
    "ValveCommandCause",
    "ValveDiagnosticState",
    "ValveWriteDecision",
    "ValveWriteRequest",
    "__version__",
    "async_export_logs",
    "get_vtherm_logger",
    "write_event_log",
]
