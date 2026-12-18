from pydantic import BaseModel
from typing import Optional, Dict, Any, List

class ProjectCreateRequest(BaseModel):
    name: str
    description: Optional[str] = ""
    target_total_lines: Optional[int] = 0
    device_model: Optional[str] = None
    device_name: Optional[str] = None
    device_serial: Optional[str] = None
    target_dpi: Optional[int] = None
    display_width: Optional[int] = None
    display_height: Optional[int] = None
    display_id: Optional[int] = None
    lines_per_page: Optional[int] = None
    step_size: Optional[int] = None
    scroll_padding_lines: Optional[int] = 4
    arrow_count_init: Optional[int] = None
    arrow_count_step: Optional[int] = None
    settle_delay_ms: Optional[int] = None
    lock_device: Optional[bool] = False
    hid_config: Optional[Dict[str, Any]] = None
    bundle_id: Optional[str] = None
    bundle_name: Optional[str] = None
    part_number: Optional[int] = None
    total_parts: Optional[int] = None
    part_file_name: Optional[str] = None
    tech_stack_folder: Optional[str] = None
    stack_part_number: Optional[int] = None
    stack_total_parts: Optional[int] = None
    category_folder: Optional[str] = None

class ProjectDeviceSettingsRequest(BaseModel):
    device_model: Optional[str] = None
    device_name: Optional[str] = None
    device_serial: Optional[str] = None
    target_dpi: Optional[int] = None
    display_width: Optional[int] = None
    display_height: Optional[int] = None
    display_id: Optional[int] = None
    lines_per_page: Optional[int] = None
    step_size: Optional[int] = None
    scroll_padding_lines: Optional[int] = None
    arrow_count_init: Optional[int] = None
    arrow_count_step: Optional[int] = None
    settle_delay_ms: Optional[int] = None
    lock_device: Optional[bool] = None
    hid_config: Optional[Dict[str, Any]] = None

class DeviceProfileRequest(BaseModel):
    id: Optional[str] = None
    name: str
    display_name: Optional[str] = None
    model_name: Optional[str] = None
    manufacturer: Optional[str] = None
    serial: Optional[str] = None
    target_dpi: Optional[int] = 220
    display_width: Optional[int] = 1920
    display_height: Optional[int] = 1080
    display_id: Optional[int] = 0
    lines_per_page: Optional[int] = 24
    step_size: Optional[int] = 28
    scroll_padding_lines: Optional[int] = 4
    arrow_count_init: Optional[int] = 56
    arrow_count_step: Optional[int] = 28
    settle_delay_ms: Optional[int] = 50
    hid_config: Optional[Dict[str, Any]] = None
    is_active: Optional[bool] = False

class ApplyCharacteristicsRequest(BaseModel):
    serial: Optional[str] = None
    target_dpi: Optional[int] = None
    display_id: Optional[int] = None
    display_width: Optional[int] = None
    display_height: Optional[int] = None
    device_model: Optional[str] = None
    lines_per_page: Optional[int] = None
    step_size: Optional[int] = None
    scroll_padding_lines: Optional[int] = None
    arrow_count_init: Optional[int] = None
    arrow_count_step: Optional[int] = None
    settle_delay_ms: Optional[int] = None
    hid_config: Optional[Dict[str, Any]] = None

class FramePositionRequest(BaseModel):
    custom_offset_y: float

class ConfigRequest(BaseModel):
    api_key: Optional[str] = None
    gemini_api_key: Optional[str] = None
    auto_enter_pin: Optional[bool] = None
    device_pin: Optional[str] = None
    teams_pin: Optional[str] = None
    phone_unlock_pin: Optional[str] = None

class LineEditRequest(BaseModel):
    text: str
    status: Optional[str] = None
    notes: Optional[str] = None

class FlagRequest(BaseModel):
    notes: str

class RecaptureRequest(BaseModel):
    line_number: int
    reason: str

class TelemetryUpdateRequest(BaseModel):
    device_id: Optional[str] = "Pixel 10 Desktop"
    is_pacing: Optional[bool] = False
    current_page: Optional[int] = 0
    current_top_line: Optional[int] = 0
    current_bottom_line: Optional[int] = 0
    target_total_lines: Optional[int] = 0
    dwell_countdown_ms: Optional[int] = 0
    phase: Optional[str] = "IDLE"
    status_message: Optional[str] = ""
    active_step: Optional[str] = None
    source: Optional[str] = "mobile"
    mobile_tokens: Optional[Dict[str, int]] = None
    pacer_calibration: Optional[Dict[str, Any]] = None

class OrchestrationRequest(BaseModel):
    command: str
    source: Optional[str] = "web"
    active_step: Optional[str] = None
    target_total_lines: Optional[int] = None

class OcrSelectionRequest(BaseModel):
    engine: Optional[str] = None
    model_target: Optional[str] = None

class PipelineModeRequest(BaseModel):
    mode: str

class ReprocessRequest(BaseModel):
    model_target: Optional[str] = None

class DeviceSelectRequest(BaseModel):
    device_model: Optional[str] = None
    serial: Optional[str] = None
    disable_device_fallback: Optional[bool] = None
    disabled_devices: Optional[List[str]] = None

class DeviceFallbackPolicyRequest(BaseModel):
    disable_device_fallback: Optional[bool] = None
    disabled_devices: Optional[List[str]] = None
    toggle_device_disabled: Optional[str] = None
    disabled: Optional[bool] = None

class AdbCommandRequest(BaseModel):
    command: str
    serial: Optional[str] = None

class AdbConnectRequest(BaseModel):
    address: str

class AdbPairRequest(BaseModel):
    address: str
    code: str

class AdvancePageRequest(BaseModel):
    key: Optional[str] = "down"
    custom_arrows: Optional[int] = None
    device_id: Optional[str] = None
    source: Optional[str] = "web"

class GotoLineRequest(BaseModel):
    target_line: int
    current_top_line: Optional[int] = None
    source: Optional[str] = "web"

class ResetStateRequest(BaseModel):
    target_total_lines: Optional[int] = 0
