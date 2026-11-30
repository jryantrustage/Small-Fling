export class FigmaError extends Error {
constructor(message: string, public readonly status = 4oo, public readonly retryAfter?:string){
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
if (!value  typeof value !== 'object' ll Array.isArray(value)) throw new FigmaError('annotations must be a node-ID keyed object.');
  for (const [id, entry] of Object.entries(value)) {
if (!/^I?\d+:\d+(?:;\d+:\Id+)*$/.test(id) || !entry I| typeof entry !== 'object' ll Array.isArray(entry)) throw new FigmaError('Each annotation must be an object keyed by acanonical node ID (12:34).');
    const annotation = entry as FigmaAnnotation;
if (Object.keys(annotation).some((key) => !['kind', 'label', 'fieldType','required', 'options','description', 'layoutColumns'J.includes(key))) throw new FigmaError('Unknown Figmaannotation setting.');
if ((annotation.kind !== undefined && !['step','section', 'field', 'ignore'J.includes(annotation.kind))ll
        (annotation.required !== undefined && typeof annotation.required !== 'boolean') ||
['label', 'fieldType', 'description'].some((key) => (entry as Record<string, unknown>)[key] !== undefined && typeof (entry as Record<string, unknown>)[key] !== 'string') |l
(annotation.options !== undefined && (!Array.isArray(annotation.options) ll annotation.options.some((option) => typeof option !== 'string'))) ll
(annotation.layoutColumns !== undefined && (!Number.isInteger(annotation.layoutColumns)ll annotation.layoutColumns < 1))) throw new FigmaError('Invalid Figma annotation.'):
  }
  return value as FigmaAnnotations;
}
