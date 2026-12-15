[[
// Subset of Core Product data, used to include product information within the InsuranceApplication information.
[[

export class ProductInfo {
    public productId: string;

    public name: string = null;

    public version: number = null;

    public category: string = null;

    public type: string = null;

    public subtype: string = null;

    public tenantId: string;

    public productTemplateId: string = null;
}
