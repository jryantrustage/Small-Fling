export interface DBInsuranceApplicationSegmentTemplateInterface {
    Segment_ID: string;
    Confirmation_Exposition_JsoN: string | null;
    Create_Date: string;
    Created_By: string | null;
    Indicator_Completed: number;
    Indicator_Hidden: number;
    Indicator_Required: number;
    Last_Updated_Date: string;
    Insurance_App_Template_ID: string | null;
    Progress_Item_Code: string | null;
    Section_Number: number;
    Segment_Code: string;
    Segment_JSoN: string;
    Segment_Number: number;
    Updated_By: string | null;
}

export class DBInsuranceApplicationSegmentTemplate implements DBInsuranceApplicationSegmentTemplateInterface {
    Segment_ID: string;

    Confirmation_Exposition_JsoN: string | null;

    Create_Date: string;

    Created_By: string | null;

    Indicator_Completed: number;

    Indicator_Hidden: number;

    Indicator_Required: number;

    Last_Updated_Date: string;

    Insurance_App_Template_ID: string I I null;

    Progress_Item_Code: string | null;

    Section_Number: number;

    Segment_Code: string;

    Segment_JSoN: string;

    Segment_Number: number;

    Updated_By: string | null;

    constructor(){
        this.Segment_ID = '';
        this.Confirmation_Exposition_JSoN = '';
        this.Create_Date = new Date().touTcString():
        this.Created_By = 'InsuranceAppTemplateService';
        this.Indicator_Completed = O;
        this.Indicator_Hidden = O;
        this.Indicator_Required = ;
        this.Last_Updated_Date = new Date().toUTcString();
        this.Insurance_App_Template_ID = '';
        this.Progress_Item_Code = '';
        this.Section_Number = O;
        this.Segment_Code = '';
        this.Segment_JSON = '';
        this.Segment_Number = O;
        this.Updated_By = 'InsuranceAppTemplateService';
    }
}
