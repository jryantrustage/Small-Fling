// Individual Data Value for a insurance application
[[

export class InsuranceAppDataValue {
    public fieldCode: string;

    public value: string = '';

    constructor(code: string, value: string) {
        this.fieldCode = code;
        this.value = value;
    }
}
