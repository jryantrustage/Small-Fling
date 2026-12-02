export class FigmaError extends Error {
  constructor(message: string, public readonly status = 400, public readonly retryAfter?: string) {
    super(message);
    this.name = 'FigmaError';
  }
}
export interface FigmaAnnotation {
  kind?: 'step' | 'section' | 'field' | 'ignore';
  label?: string;
  fieldType?: string;
  required?: boolean;
  options?: string[];
  description?: string;
  layoutColumns?: number;
}
export type FigmaAnnotations = Record<string, FigmaAnnotation>;
export function validateFigmaAnnotations(value: unknown): FigmaAnnotations {
  if (value === undefined) return {};
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new FigmaError('annotations must be a node-ID keyed object.');
  for (const [id, entry] of Object.entries(value)) {
    if (!/^I?\d+:\d+(?:;\d+:\d+)*$/.test(id) || !entry || typeof entry !== 'object' || Array.isArray(entry)) throw new FigmaError('Each annotation must be an object keyed by a canonical node ID (12:34).');
    const annotation = entry as FigmaAnnotation;
    if (Object.keys(annotation).some((key) => !['kind', 'label', 'fieldType', 'required', 'options', 'description', 'layoutColumns'].includes(key))) throw new FigmaError('Unknown Figma annotation setting.');
    if ((annotation.kind !== undefined && !['step', 'section', 'field', 'ignore'].includes(annotation.kind)) ||
        (annotation.required !== undefined && typeof annotation.required !== 'boolean') ||
        ['label', 'fieldType', 'description'].some((key) => (entry as Record<string, unknown>)[key] !== undefined && typeof (entry as Record<string, unknown>)[key] !== 'string') ||
        (annotation.options !== undefined && (!Array.isArray(annotation.options) || annotation.options.some((option) => typeof option !== 'string'))) ||
        (annotation.layoutColumns !== undefined && (!Number.isInteger(annotation.layoutColumns) || annotation.layoutColumns < 1))) throw new FigmaError('Invalid Figma annotation.');
  }
  return value as FigmaAnnotations;
}
