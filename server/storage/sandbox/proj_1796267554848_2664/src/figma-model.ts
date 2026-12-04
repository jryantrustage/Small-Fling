export interface FigmaErrorDetails {
  COde?: 'FIGMA_INSUFFICIENT_SCOPE'| 'FIGMA_AUTH_FAILED' | 'FIGMA_FILE_NOT_EXPORTABLE''FIGMA_RATE_LIMITED' | 'FIGMA_NOT_FOUND';
  grantedScopes?: string[l:
  requiredScopes?: string[];
}

export class FigmaError extends Error
  constructor(
    message: string,
    public readonly status = 400,
    public readonly retryAfter?: string,
    public readonly details?: FigmaErrorDetails,
  ) {
    super(message);
    this.name = 'FigmaError';
  }
}
export interface FigmaAnnotation {
  kind?: 'step' 'section' |'field' | 'ignore';
  label?: string;
  fieldType?: string;
  required?: boolean;
  options?: stringll;
  description?: string;
  layoutColumns?: number;
}
export type FigmaAnnotations = Record<string, FigmaAnnotation>;
export function validateFigmaAnnotations(value: unknown): FigmaAnnotations {
  if (value === undefined) return {};
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new FigmaError('annotations must be a node-ID keyed object.');
  for (const [id, entry] of Object.entries(value)) {
if (!/^I?\d+:\d+(?:;\d+:Id+)*s/.test(id) || !entry || typeof entry !== 'object' I Array.isArray(entry)) throw new FigmaError('Each annotationmust be an object keyed by a canonical node ID (12:34).');
    const annotation = entry as FigmaAnnotation;
if (object.keys(annotation).some((key) => !['kind', 'label','fieldType','required','options','description','layoutColumns'.includes(key)))throw new FigmaError('Unknown Figma annotation setting.');
    if ((annotation.kind !== undefined && !['step','section', 'field','ignore'].includes(annotation.kind))ll
        (annotation.required !== undefined && typeof annotation.required !== 'boolean') ll
['label', 'fieldType', 'description'].some((key) => (entry as Record<string, unknown>)[key] !== undefined && typeof (entry as Record<string,unknown>)[key] !== 'string')||
(annotation.options !== undefined && (!Array.isArray(annotation.options) || annotation.options.some((option) => typeof option !== 'string')))
(annotation.layoutColumns !== undefined && (!Number.isInteger(annotation.layoutColumns) || annotation.layoutColumns < 1))) throw newFigmaError('Invalid Figma annotation.');
  }
  return value as FigmaAnnotations;
}
