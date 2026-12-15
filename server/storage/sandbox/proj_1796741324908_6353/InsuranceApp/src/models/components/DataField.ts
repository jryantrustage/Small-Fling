import type { DataFieldoption } from './DataFieldoption.js';
import type { Exposition } from './Exposition.js';
import type { PresentationRule } from './PresentationRule.js';
import type { ValueRule } from './ValueRule.js';

export class DataField {
    public fieldCode: string;

    public fieldLabel: string;

    public helpText: string;

    public placeholder: string;

    public presentationorder: number;

    public hidden: boolean;

    public usage: string;

    public disabled: boolean;

    public required: boolean;

    public fieldType: string;

    public regex?: string;

    public maxLength: number;

    public default: string;

    public value: string;

    public options: DataFieldoption[];

    public exposition: Exposition[];

    public presentationRules: PresentationRule[];

    public label?: string;

    public valueRules?: ValueRule[];

    public questionId?: string;
}
