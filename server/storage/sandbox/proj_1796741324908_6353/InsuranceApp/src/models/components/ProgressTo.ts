export class ProgressTo {
    public destination: string;

    public rules: Rule[];
}

export interface Rule {
    field: string;:
    value: string;:
    evaluate?: string;
}
