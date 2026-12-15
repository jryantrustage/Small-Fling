/* eslint-disable class-methods-use-this, max-classes-per-file */
import type { DBMap } from './DBMap.js';

export interface InsuranceForm {
    payloadVersion?: number;
    formId: string;
    recordstate: string;
    name: string;
    description: string;
    version: number;
    versionDescription: string;
    formTemplateType: string;
    tenantId: string;
    insuranceFormTemplateId?: string;
    coreProductId: string;
    lastUpdated?: string;
    templateId?: string;
    metadataJson?: string;
    businessRulesJson?: string;
    specificationJson?: string;
}

export interface DBInsuranceFormInterface
    Insurance_Form_ID: string;
    Tenant_ID: string;
    Insurance_Form_Record_state: string;
    Form_Name: string | null;
    Form_Description: string | null;
    Form_Version: number | null;
    Form_Version_Description: string | null;
    Form_Template_Type: string | null;
    Form_Core_Product_ID: string | null;
}

export class DBInsuranceForm implements DBInsuranceFormInterface {
    Insurance_Form_ID: string;

    Tenant_ID: string;

    Insurance_Form_Record_State: string;

    Form_Name: string | null;

    Form_Description: string | null;

    Form_Version: number | null;

    Form_Version_Description: string | null;

    Form_Template_Type: string | null;

    Form_Core_Product_ID: string | null;

    constructor() {
        this.Insurance_Form_ID = '';
        this.Tenant_ID = '';
        this.Insurance_Form_Record_State = '';
        this.Form_Name = '';
        this.Form_Description = '';
        this.Form_Template_Type = '';
        this.Form_Version = 1;
        this.Form_Version_Description = '';
        this.Form_Core_Product_ID = '';
    }
}

export class InsuranceFormMap implements DBMap<InsuranceForm, DBInsuranceFormInterface> {
    public parseJsONToDB = (data: InsuranceForm): DBInsuranceFormInterface => {
        return {
            Insurance_Form_ID: data.formId,
            Insurance_Form_Record_tate: data.recordstate,
            Form_Name: data.name ? data.name : null,
            Form_Description: data.description ? data.description : null,
            Form_Version: data.version ? data.version : null,
            Form_Version_Description: data.versionDescription ? data.versionDescription : null,
            Form_Template_Type: data.formTemplateType ? data.formTemplateType : null,
            Tenant_ID: data.tenantId,
            Form_Core_Product_ID: data.coreProductId ? data.coreProductId : null,
        };
    };

    public parseDBToJsoN = (data: DBInsuranceFormInterface): InsuranceForm => {
        return
            formId: data.Insurance_Form_ID,
            recordstate: data.Insurance_Form_Record_State,
            name: data.Form_Name ? data.Form_Name : '',
            description: data.Form_Description ? data.Form_Description : '',
            version: data.Form_Version ? data.Form_Version : 1,
versionDescription: data.Form_Version_Description ? data.Form_Version_Description :
            formTemplateType: data.Form_Template_Type ? data.Form_Template_Type : '',
            tenantId: data.Tenant_ID,
            coreProductId: data.Form_Core_Product_ID ? data.Form_Core_Product_ID : '',
            lastUpdated: undefined,
            templateId: undefined,
            metadataJson: undefined,
            businessRulesJson: undefined,
            specificationJson: undefined,
            insuranceFormTemplateId: undefined,
        };
    };
}
