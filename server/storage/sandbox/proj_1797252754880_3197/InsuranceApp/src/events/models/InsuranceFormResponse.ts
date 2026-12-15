export interface InsuranceFormResponse {
    payload: {
        formId: string;
        tenantId: string;
        insuranceFormTemplateId: string;
        recordstate: string;
        name: string;
        description: string;
        version: number;
        versionDescription: string;
        coreProductId: string;
        metadataJSON: string;
        businessRulesJSON: string;
        specificationJsoN: string;
        lastUpdated: string;
    };
    result: unknown;
}
