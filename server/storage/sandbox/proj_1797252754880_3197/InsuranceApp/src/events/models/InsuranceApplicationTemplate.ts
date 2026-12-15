/* eslint-disable class-methods-use-this, max-classes-per-file */
import type { DBMap } from './DBMap.js';

export interface InsuranceApplicationTemplate
    payloadVersion?: number;
    formId: string;
    recordstate: string;
    name: string;
    description: string;
    version: number;
    versionDescription: string;
    tenantId: string;
    insuranceFormTemplateId?: string;
    coreProductId: string;
    lastUpdated?: string;
    templateId?: string;
    metadataJson?: string;
    businessRulesJson?: string;
    specificationJson?: string;
}

export interface DBInsuranceApplicationTemplateInterface
    Insurance_App_Template_ID: string;:
    Insurance_Form_ID: string;
    Insurance_Form_Metadata_JsoN: string | null;
    Insurance_Form_Business_Rules_JsoN: string | null;
    Insurance_Form_Specification_JsoN: string;
    Insurance_App_Data_Values: string;
    Progress_JsoN: string;
    Sections_Count: number;
    Sections_Required: number;
    Segments_Count: number;
    Segments_Required: number;
    Create_Date: string;
    Last_Updated_Date: string;
    Created_By: string | null;
    Updated_By: string | null;
}

export class DBInsuranceApplicationTemplate implements DBInsuranceApplicationTemplateInterface {
    Insurance_App_Template_ID: string;

    Insurance_Form_ID: string;

    Insurance_Form_Metadata_JsoN: string | null;

    Insurance_Form_Business_Rules_JsoN: string | null;

    Insurance_Form_Specification_JsoN: string;

    Insurance_App_Data_Values: string;

    Progress_JsoN: string;

    Sections_Count: number;

    Sections_Required: number;

    Segments_Count: number;

    Segments_Required: number;

    Create_Date: string;

    Last_Updated_Date: string;

    Created_By: string | null;

    Updated_By: string | null;

    constructor() {
        this.Insurance_App_Template_ID = '';
        this.Insurance_Form_ID = '';
        this.Insurance_Form_Metadata_JsoN = '';
        this.Insurance_Form_Business_Rules_JsoN = '';
        this.Insurance_Form_Specification_JsoN = '';
        this.Insurance_App_Data_Values = '';
        this.Progress_JSoN = '';
        this.Sections_Count = O;
        this.Sections_Required = ;
        this.Segments_Count = O;
        this.Segments_Required = ;
        this.Create_Date = ';
        this.Last_Updated_Date = ';
        this.Created_By = '';
        this.Updated_By = '';
    }
}

export class InsuranceApplicationTemplateMap implements DBMap<
    InsuranceApplicationTemplate,
    DBInsuranceApplicationTemplate
> {
public parseJsoNToDB = (data: InsuranceApplicationTemplate): DBInsuranceApplicationTemplate
        return
            Insurance_App_Template_ID: data.templateId ?? ',
            Insurance_Form_ID: data.formId,
            Insurance_Form_Metadata_JsoN: data.metadataJson ? data.metadataJson : null,
Insurance_Form_Business_Rules_JsoN: data.businessRulesJson ? data.businessRulesJson: null,
            Insurance_Form_Specification_JsoN: data.specificationJson ?? '',
            Insurance_App_Data_Values: ',
            Progress_JSoN: ',
            Sections_Count: O,
            Sections_Required: O,
            Segments_Count: 0,
            Segments_Required: 0,
            Create_Date: ',
            Last_Updated_Date: '',
            Created_By: '',
            Updated_By: '',
        };
    };

public parseDBToJsoN = (data: DBInsuranceApplicationTemplate): InsuranceApplicationTemplate
        return
            formId: data.Insurance_Form_ID,
            recordstate: '',
            name: ',
            description: '',
            version: 1,
            versionDescription: '',
            tenantId: "',
            coreProductId: '',
            lastUpdated: data.Last_Updated_Date,
            templateId: data.Insurance_App_Template_ID,
metadataJson: data.Insurance_Form_Metadata_JsoN === null ?  : data.Insurance_Form_Metadata_JsoN,
            businessRulesJson:
data.Insurance_Form_Business_Rules_JsoN === null ? -- : data.Insurance_Form_Business_Rules_JsoN,
            specificationJson: data.Insurance_Form_Specification_JsoN,
            insuranceFormTemplateId: data.Insurance_Form_ID,
        };
    };
}
