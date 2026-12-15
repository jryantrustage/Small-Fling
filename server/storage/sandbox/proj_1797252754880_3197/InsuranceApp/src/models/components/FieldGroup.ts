import type { DataField } from './DataField.js';
import type { Exposition } from './Exposition.js';

export class FieldGroup {
    public groupCode: string;

    public groupTitle: string;

    public groupSubTitle: string;

    public groupType: string; // "basic", "progress", "core", "receipt", "terms-summary"

    public arialabel: string;

    public helpText: string;

    public isComplete: boolean;

    public presentationorder: number;

    public hidden: boolean;

    public disabled: boolean;

    public required: boolean;

    public dataFields: DataField[];

    public exposition: Exposition[];

    public jsonValueField?: string;
}
