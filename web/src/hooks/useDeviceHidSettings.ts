import { useState, useEffect, useCallback } from 'react';
import type { Dispatch, SetStateAction } from 'react';
import type { DeviceHardwareSpecs, DeviceInfoData, DeviceProfile, ProjectData } from '../types';
import { api } from '../utils/apiClient';
import { useLatestRef } from './useLatestRef';

export interface UseDeviceHidSettingsParams {
  activeProject: ProjectData | null;
  setActiveProject: Dispatch<SetStateAction<ProjectData | null>>;
  deviceInfo: DeviceInfoData | null;
  onRefresh: () => Promise<void>;
}

export function useDeviceHidSettings({
  activeProject,
  setActiveProject,
  deviceInfo,
  onRefresh,
}: UseDeviceHidSettingsParams) {
  const [deviceProfiles, setDeviceProfiles] = useState<DeviceProfile[]>([]);
  const [extractedSpecs, setExtractedSpecs] = useState<DeviceHardwareSpecs | null>(null);
  const [isLoadingSpecs, setIsLoadingSpecs] = useState(false);
  const [selectedProfileId, setSelectedProfileId] = useState<string>('custom');
  const [deviceModelInput, setDeviceModelInput] = useState('pixel_8');
  const [deviceNameInput, setDeviceNameInput] = useState('Pixel 8 Pro');
  const [targetDpiInput, setTargetDpiInput] = useState<number>(220);
  const [displayWidthInput, setDisplayWidthInput] = useState<number>(1920);
  const [displayHeightInput, setDisplayHeightInput] = useState<number>(1080);
  const [displayIdInput, setDisplayIdInput] = useState<number>(8);
  const [linesPerPageInput, setLinesPerPageInput] = useState<number>(49);
  const [stepSizeInput, setStepSizeInput] = useState<number>(48);
  const [settleDelayInput, setSettleDelayInput] = useState<number>(50);
  const [scrollPaddingLinesInput, setScrollPaddingLinesInput] = useState<number>(4);
  const [arrowCountInitInput, setArrowCountInitInput] = useState<number>(56);
  const [arrowCountStepInput, setArrowCountStepInput] = useState<number>(28);
  const [hidDispatchMethod, setHidDispatchMethod] = useState<string>('accelerated_batch');
  const [lockDeviceInput, setLockDeviceInput] = useState<boolean>(false);
  const [hidCtrlKey, setHidCtrlKey] = useState<number>(113);
  const [hidHomeKey, setHidHomeKey] = useState<number>(122);
  const [hidEndKey, setHidEndKey] = useState<number>(123);
  const [hidDownKey, setHidDownKey] = useState<number>(20);
  const [hidRepeatDelay, setHidRepeatDelay] = useState<number>(15);
  const [hidActionSettle, setHidActionSettle] = useState<number>(50);
  const [deviceConfigFeedback, setDeviceConfigFeedback] = useState<{ success: boolean; message: string } | null>(null);
  const [isApplyingCharacteristics, setIsApplyingCharacteristics] = useState(false);
  const [isSavingDeviceProfile, setIsSavingDeviceProfile] = useState(false);

  const activeProjectRef = useLatestRef(activeProject);

  const updateLinesAndPadding = useCallback((lpp: number, pad: number) => {
    setLinesPerPageInput(lpp);
    setScrollPaddingLinesInput(pad);
    const step = Math.max(1, lpp + pad);
    setStepSizeInput(step);
    setArrowCountStepInput(step);
    setArrowCountInitInput(step * 2);
  }, []);

  const applyHidConfigFields = (hc?: Record<string, any>) => {
    if (!hc) return;
    if (hc.ctrl_key) setHidCtrlKey(hc.ctrl_key);
    if (hc.home_key) setHidHomeKey(hc.home_key);
    if (hc.end_key) setHidEndKey(hc.end_key);
    if (hc.down_key) setHidDownKey(hc.down_key);
    if (hc.repeat_delay_ms) setHidRepeatDelay(hc.repeat_delay_ms);
    if (hc.action_settle_ms) setHidActionSettle(hc.action_settle_ms);
    if (hc.dispatch_method) setHidDispatchMethod(hc.dispatch_method);
  };

  const buildHidConfigPayload = () => ({
    ctrl_key: Number(hidCtrlKey),
    home_key: Number(hidHomeKey),
    end_key: Number(hidEndKey),
    down_key: Number(hidDownKey),
    repeat_delay_ms: Number(hidRepeatDelay),
    action_settle_ms: Number(hidActionSettle),
    scroll_padding_lines: Number(scrollPaddingLinesInput),
    arrow_count_init: Number(arrowCountInitInput),
    arrow_count_step: Number(arrowCountStepInput),
    dispatch_method: hidDispatchMethod,
  });

  const buildSharedTimingFields = () => ({
    target_dpi: Number(targetDpiInput),
    display_id: Number(displayIdInput),
    lines_per_page: Number(linesPerPageInput),
    step_size: Number(stepSizeInput),
    scroll_padding_lines: Number(scrollPaddingLinesInput),
    arrow_count_init: Number(arrowCountInitInput),
    arrow_count_step: Number(arrowCountStepInput),
    settle_delay_ms: Number(settleDelayInput),
    hid_config: buildHidConfigPayload(),
  });

  const fetchDeviceProfiles = useCallback(async () => {
    try {
      const res = await api('/api/device/profiles');
      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data)) setDeviceProfiles(data);
      }
    } catch {}
  }, []);

  useEffect(() => {
    fetchDeviceProfiles();
  }, [fetchDeviceProfiles]);

  const activeProjectId = activeProject?.id;
  useEffect(() => {
    const proj = activeProjectRef.current;
    if (!proj) return;
    if (proj.device_model) setDeviceModelInput(proj.device_model);
    if (proj.device_name) setDeviceNameInput(proj.device_name);
    if (proj.target_dpi) setTargetDpiInput(proj.target_dpi);
    if (proj.display_width) setDisplayWidthInput(proj.display_width);
    if (proj.display_height) setDisplayHeightInput(proj.display_height);
    if (proj.display_id !== undefined && proj.display_id !== null) setDisplayIdInput(proj.display_id);
    if (proj.lines_per_page) setLinesPerPageInput(proj.lines_per_page);
    if (proj.step_size) setStepSizeInput(proj.step_size);
    if (proj.scroll_padding_lines !== undefined && proj.scroll_padding_lines !== null) setScrollPaddingLinesInput(proj.scroll_padding_lines);
    if (proj.arrow_count_init !== undefined && proj.arrow_count_init !== null) setArrowCountInitInput(proj.arrow_count_init);
    if (proj.arrow_count_step !== undefined && proj.arrow_count_step !== null) setArrowCountStepInput(proj.arrow_count_step);
    if (proj.settle_delay_ms) setSettleDelayInput(proj.settle_delay_ms);
    setLockDeviceInput(Boolean(proj.lock_device));
    applyHidConfigFields(proj.hid_config);
  }, [activeProjectId, activeProjectRef]);

  const handleExtractDeviceHardwareSpecs = async () => {
    setIsLoadingSpecs(true);
    setDeviceConfigFeedback(null);
    try {
      const ser = deviceInfo?.active_serial || deviceInfo?.target_serial || '';
      const res = await api(`/api/device/extract-specs${ser ? `?serial=${encodeURIComponent(ser)}` : ''}`);
      if (res.ok) {
        const data = await res.json();
        if (data.specs) {
          const sp: DeviceHardwareSpecs = data.specs;
          setExtractedSpecs(sp);
          setDeviceModelInput(sp.model || 'unknown');
          setDeviceNameInput(`${sp.manufacturer || 'Android'} ${sp.model || 'Device'}`.trim());
          setTargetDpiInput(sp.active_dpi || 220);
          setDisplayWidthInput(sp.display_width || 1920);
          setDisplayHeightInput(sp.display_height || 1080);
          setDisplayIdInput(sp.display_id ?? 8);
          setLinesPerPageInput(sp.lines_per_page || 49);
          setStepSizeInput(sp.step_size || 48);
          if (sp.scroll_padding_lines !== undefined) setScrollPaddingLinesInput(sp.scroll_padding_lines);
          if (sp.arrow_count_init !== undefined) setArrowCountInitInput(sp.arrow_count_init);
          if (sp.arrow_count_step !== undefined) setArrowCountStepInput(sp.arrow_count_step);
          setSettleDelayInput(sp.settle_delay_ms || 50);
          applyHidConfigFields(sp.hid_config);
          setDeviceConfigFeedback({
            success: true,
            message: `Hardware specs live-extracted from ${sp.model} (${sp.active_dpi} DPI, ${sp.display_width}x${sp.display_height})`,
          });
        }
      } else {
        const err = await res.json().catch(() => ({ detail: 'Failed to extract specs' }));
        setDeviceConfigFeedback({ success: false, message: err.detail || 'Failed to extract hardware specs' });
      }
    } catch (e: any) {
      setDeviceConfigFeedback({ success: false, message: e.message || 'Error extracting hardware specs' });
    } finally {
      setIsLoadingSpecs(false);
    }
  };

  const handleApplyCharacteristicsToDevice = async () => {
    setIsApplyingCharacteristics(true);
    setDeviceConfigFeedback(null);
    try {
      const res = await api('/api/device/apply-characteristics', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          serial: deviceInfo?.active_serial || deviceInfo?.target_serial || '',
          width: Number(displayWidthInput),
          height: Number(displayHeightInput),
          device_model: deviceModelInput,
          ...buildSharedTimingFields(),
        }),
      });
      if (res.ok) {
        const data = await res.json();
        setDeviceConfigFeedback({
          success: true,
          message: `Characteristics applied: ${data.active_dpi} DPI, ${data.lines_per_page} LPP, factor ${data.dpi_factor}x ✔`,
        });
        await onRefresh();
      } else {
        const err = await res.json().catch(() => ({ detail: 'Failed to apply characteristics' }));
        setDeviceConfigFeedback({ success: false, message: err.detail || 'Failed to apply characteristics' });
      }
    } catch (e: any) {
      setDeviceConfigFeedback({ success: false, message: e.message || 'Error applying characteristics' });
    } finally {
      setIsApplyingCharacteristics(false);
    }
  };

  const handleSaveProjectDeviceSettings = async () => {
    if (!activeProject) {
      setDeviceConfigFeedback({ success: false, message: 'No active project selected' });
      return;
    }
    setDeviceConfigFeedback(null);
    try {
      const res = await api(`/api/projects/${activeProject.id}/device-settings`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          device_model: deviceModelInput,
          device_name: deviceNameInput,
          device_serial: deviceInfo?.active_serial || '',
          display_width: Number(displayWidthInput),
          display_height: Number(displayHeightInput),
          lock_device: Boolean(lockDeviceInput),
          ...buildSharedTimingFields(),
        }),
      });
      if (res.ok) {
        const data = await res.json();
        if (data.project) setActiveProject(data.project);
        setDeviceConfigFeedback({
          success: true,
          message: `Project device settings saved (${lockDeviceInput ? '🔒 LOCKED to ' + (deviceNameInput || deviceModelInput) : '🔓 UNLOCKED / Dynamic'})`,
        });
        await onRefresh();
      } else {
        const err = await res.json().catch(() => ({ detail: 'Failed to save project device settings' }));
        setDeviceConfigFeedback({ success: false, message: err.detail || 'Failed to update settings' });
      }
    } catch (e: any) {
      setDeviceConfigFeedback({ success: false, message: e.message || 'Error saving settings' });
    }
  };

  const handleToggleProjectLock = async () => {
    if (!activeProject) return;
    const nextLocked = !lockDeviceInput;
    setLockDeviceInput(nextLocked);
    try {
      const res = await api(`/api/projects/${activeProject.id}/lock-device`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ lock_device: nextLocked }),
      });
      if (res.ok) {
        const data = await res.json();
        if (data.project) setActiveProject(data.project);
        setDeviceConfigFeedback({
          success: true,
          message: nextLocked
            ? '🔒 Project locked to this device. DAG runs will enforce exact hardware match.'
            : '🔓 Project unlocked. DAG runs will dynamically adapt to any connected device.',
        });
        await onRefresh();
      }
    } catch {}
  };

  const handleSelectProfilePreset = (profId: string) => {
    setSelectedProfileId(profId);
    if (profId === 'custom') return;
    const p = deviceProfiles.find((x) => x.id === profId);
    if (!p) return;
    setDeviceModelInput(p.model_name || p.id);
    setDeviceNameInput(p.display_name || p.name || p.id);
    if (p.target_dpi) setTargetDpiInput(p.target_dpi);
    if (p.display_width) setDisplayWidthInput(p.display_width);
    if (p.display_height) setDisplayHeightInput(p.display_height);
    if (p.display_id !== undefined && p.display_id !== null) setDisplayIdInput(p.display_id);
    if (p.lines_per_page) setLinesPerPageInput(p.lines_per_page);
    if (p.step_size) setStepSizeInput(p.step_size);
    if (p.scroll_padding_lines !== undefined) setScrollPaddingLinesInput(p.scroll_padding_lines);
    if (p.arrow_count_init !== undefined) setArrowCountInitInput(p.arrow_count_init);
    if (p.arrow_count_step !== undefined) setArrowCountStepInput(p.arrow_count_step);
    if (p.settle_delay_ms) setSettleDelayInput(p.settle_delay_ms);
    applyHidConfigFields(p.hid_config);
  };

  const handleSaveNewProfile = async () => {
    const profName = prompt('Enter a name for this device profile preset:', deviceNameInput || deviceModelInput);
    if (!profName) return;
    setIsSavingDeviceProfile(true);
    try {
      const profId = profName.toLowerCase().replace(/[^a-z0-9_-]/g, '_');
      const res = await api('/api/device/profiles', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          id: profId,
          name: profName,
          display_name: profName,
          model_name: deviceModelInput,
          manufacturer: extractedSpecs?.manufacturer || 'Android',
          serial: deviceInfo?.active_serial || '',
          display_width: Number(displayWidthInput),
          display_height: Number(displayHeightInput),
          ...buildSharedTimingFields(),
        }),
      });
      if (res.ok) {
        await fetchDeviceProfiles();
        setSelectedProfileId(profId);
        setDeviceConfigFeedback({ success: true, message: `Profile preset "${profName}" saved successfully!` });
      }
    } catch (e: any) {
      setDeviceConfigFeedback({ success: false, message: e.message || 'Failed to save profile' });
    } finally {
      setIsSavingDeviceProfile(false);
    }
  };

  return {
    deviceProfiles,
    extractedSpecs,
    isLoadingSpecs,
    selectedProfileId,
    deviceModelInput,
    setDeviceModelInput,
    deviceNameInput,
    targetDpiInput,
    setTargetDpiInput,
    displayWidthInput,
    setDisplayWidthInput,
    displayHeightInput,
    setDisplayHeightInput,
    displayIdInput,
    setDisplayIdInput,
    linesPerPageInput,
    stepSizeInput,
    setStepSizeInput,
    settleDelayInput,
    setSettleDelayInput,
    scrollPaddingLinesInput,
    arrowCountInitInput,
    setArrowCountInitInput,
    arrowCountStepInput,
    setArrowCountStepInput,
    hidDispatchMethod,
    setHidDispatchMethod,
    lockDeviceInput,
    hidCtrlKey,
    setHidCtrlKey,
    hidHomeKey,
    setHidHomeKey,
    hidEndKey,
    setHidEndKey,
    hidDownKey,
    setHidDownKey,
    hidRepeatDelay,
    setHidRepeatDelay,
    hidActionSettle,
    setHidActionSettle,
    deviceConfigFeedback,
    isApplyingCharacteristics,
    isSavingDeviceProfile,
    updateLinesAndPadding,
    handleExtractDeviceHardwareSpecs,
    handleApplyCharacteristicsToDevice,
    handleSaveProjectDeviceSettings,
    handleToggleProjectLock,
    handleSelectProfilePreset,
    handleSaveNewProfile,
  };
}

export type DeviceHidSettingsController = ReturnType<typeof useDeviceHidSettings>;
