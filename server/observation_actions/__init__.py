"""
Observation Actions Registry:
Manages decoupled environmental anomaly detectors and self-healing workaround actions.
"""

from typing import Dict, List, Optional, Any
from .base_action import (
    ObservationContext,
    ActionContext,
    ObservationActionPlugin,
    BaseObservationAction,
    ObservationVerdict,
    WorkaroundResult,
)
from .action_view_to_edit import ViewToEditAction
from .action_light_to_dark import LightToDarkAction
from .action_close_keyboard import CloseKeyboardAction
from .action_dismiss_mini_modal import DismissMiniModalPopupAction
from .action_maximize_editor_window import MaximizeEditorWindowAction
from .action_detect_top_line import DetectTopLineAction
from .action_detect_bottom_line import DetectBottomLineAction
from .action_recover_gutter_range import RecoverGutterRangeAction
from .action_focus_editor import FocusEditorAction
from .action_open_markdown_from_onedrive import (
    OpenMarkdownFromOneDriveAction,
    RecoverMarkdownEditorAction,
)
from .discovery_observer import (
    DynamicIssueDiscoveryObserver,
    DynamicObservationDiscoveryEngine,
)


class ObservationActionRegistry:
    """Registry maintaining active Observation-Workaround Action plugins."""

    def __init__(self):
        self._actions: Dict[str, ObservationActionPlugin] = {}
        # Register standard catalog
        self.register(OpenMarkdownFromOneDriveAction())
        self.register(CloseKeyboardAction())
        self.register(DismissMiniModalPopupAction())
        self.register(MaximizeEditorWindowAction())
        self.register(FocusEditorAction())
        self.register(ViewToEditAction())
        self.register(LightToDarkAction())
        self.register(DetectTopLineAction())
        self.register(DetectBottomLineAction())
        self.register(RecoverGutterRangeAction())

    def register(self, action: ObservationActionPlugin) -> None:
        self._actions[action.id] = action

    def unregister(self, action_id: str) -> None:
        self._actions.pop(action_id, None)

    ACTION_ALIASES = {
        "view_mode_detected_switch_to_edit": "view_mode_to_edit_mode",
        "light_mode_detected_switch_to_dark": "light_mode_to_dark_mode",
        "keyboard_detected_close_keyboard": "keyboard_detected_close",
        "line_number_top_not_detected_detect_top": "top_line_missing_detect",
        "line_number_bottom_not_detected_detect_bottom": "bottom_line_missing_detect",
        "view_mode_to_edit": "view_mode_to_edit_mode",
        "light_mode_to_dark": "light_mode_to_dark_mode",
        "close_keyboard": "keyboard_detected_close",
        "dismiss_mini_modal": "mini_modal_popup_dismiss",
        "modal_overlay": "mini_modal_popup_dismiss",
        "maximize_window": "window_not_maximized_gutter_clipped",
        "window_maximize": "window_not_maximized_gutter_clipped",
        "gutter_clipped_maximize": "window_not_maximized_gutter_clipped",
        "markdown_fullscreen": "window_not_maximized_gutter_clipped",
    }

    def get_action(self, action_id: str) -> Optional[ObservationActionPlugin]:
        canonical_id = self.ACTION_ALIASES.get(action_id, action_id)
        return self._actions.get(canonical_id)

    def list_all_actions(self) -> List[ObservationActionPlugin]:
        # Return sorted by priority
        return sorted(self._actions.values(), key=lambda a: a.priority)

    def get_all_actions(self) -> List[ObservationActionPlugin]:
        return self.list_all_actions()

    def get_catalog(self) -> List[Dict[str, Any]]:
        return [a.to_catalog_dict() for a in self.list_all_actions()]


observation_action_registry = ObservationActionRegistry()

__all__ = [
    # Base Classes & Data Models
    "ObservationContext",
    "ActionContext",
    "ObservationActionPlugin",
    "BaseObservationAction",
    "ObservationVerdict",
    "WorkaroundResult",
    # Registry & Discovery
    "ObservationActionRegistry",
    "observation_action_registry",
    "DynamicIssueDiscoveryObserver",
    "DynamicObservationDiscoveryEngine",
    # Action Plugins
    "ViewToEditAction",
    "LightToDarkAction",
    "CloseKeyboardAction",
    "DismissMiniModalPopupAction",
    "MaximizeEditorWindowAction",
    "FocusEditorAction",
    "DetectTopLineAction",
    "DetectBottomLineAction",
    "RecoverGutterRangeAction",
    "OpenMarkdownFromOneDriveAction",
    "RecoverMarkdownEditorAction",
]
