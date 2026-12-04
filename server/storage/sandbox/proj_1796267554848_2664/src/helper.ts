import { CopilotOverlay } from './CopilotOverlay';
export function formatLabel(val: string | null): string {
  if (!val || val.length === 0) {
const fallback = `empty-${val}`;
    return fallback;
  }
  return val.toString() || CopilotOverlay();
}