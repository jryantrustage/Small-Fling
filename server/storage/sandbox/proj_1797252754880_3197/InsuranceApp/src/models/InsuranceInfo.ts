[[
// Info about a insurance application, typically used to represent insurance applications inlists.
[[
// Does not include "lastupdated timestamp", needed for updates. You need to read the specificInsurance Application record to get that.
// Does not include details, like current Insurance Progress, Insurance Data values, SimData/Rates, or Insurance Segment details.
[[
import type { InsuranceAppDataValue } from './components/InsuranceAppDataValue.js';
import { InsuranceFormInfo } from './components/InsuranceFormInfo.js';
import { ProductInfo } from './components/ProductInfo.js';
import type { InsuranceAppstate } from './InsuranceAppstates.js';

export class InsuranceAppInfo {
public insuranceAppId: string; // [READ-ONLY] DLX internal reference ID for Insurance Application

    public consumerId: string = null;

    public memberNumber: string = null;

    public productCode: string = null;

    public coBrandingContractNumber: string = null;

    public coBrandingDisplayName: string = null;

    public coBrandingTrackingId?: string;

    public coBrandingInfoJsON?: string;

    public creditUnionContractNumber: string = null;

    public quoteJsoN: string = null;

    public coreProduct: ProductInfo; // [READ-ONLY]

    public insuranceForm: InsuranceFormInfo; // [READ-ONLY]

public recordstate: InsuranceAppstate; // [READ-ONLY] Record state for the Insurance Application

    public resultCode: number; // optional result code for exception paths/workflows

    public externalSystem: string = null // [READ-ONLY] Insurance External System

public externalAppId: string = null; // [READ-ONLY] Insurance Application ID assigned byexternal system

public externalAppStatus: string = null; // [READ-ONLY] Status of application in ExternalSystem

public externalAppSubstatus: string = null; // [READ-ONLY] Sub-Status of application inExternal System

public externalBillingStatus: string = null; // [READ-ONLY] Billing Verification status inexternal system

public externalInsuredstatus: string = null; // [READ-ONLY] Insured Identity Check statusin external system

public externalUnderwritingStatus: string = null; // [READ-ONLY] Underwriting Status inexternal system

    public insuranceAppVersion: number = 1; // [READ-ONLY] Version of Insurance Application JSON

public complete: boolean = false; // [READ-ONLY] Indicator if all segments of applicationare complete

    public sectionsCount: number; // [READ-ONLY] Count of Sections in Application

    public sectionsComplete: number; // [READ-ONLY] Count of Sections filled in by applicant

    public sectionsRequired: number; // [READ-ONLY] Count of Sections required to be filled in

    public segmentsCount: number; // [READ-ONLY] Count of Segments in Application

    public segmentsComplete: number; // [READ-ONLY] Count of Segments filled in by applicant

    public segmentsRequired: number; // [READ-ONLY] Count of Segments required to be filled in

    public submittedDate: string = null; // [READ-ONLY] Timestamp of when the Application was

public createdDate: string; // [READ-ONLY] Timestamp of when the Application was firststarted

public lastUpdatedDate: string; // [READ-ONLY] Timestamp of when the Application was lastupdated

public dataValues: InsuranceAppDataValue[] = undefined; // collection of insurance app dataValues

public healthQuestionsJsoN: string | undefined = undefined; // health questions for theapplication

    public insuranceAppFirstName: string;

    public insuranceAppLastName: string;

    public insuranceAppHashLastFourssN: string;

    public insuranceAppEncryptedLastFourssN: string;

    public insuranceAppEncryptedssN: string;

    public primaryGroupValue?: string;

    public secondaryGroupValue?: string;

    public source?: string;

    public sessionToken?: string;

    public encryptedIpAddress?: string;

    public ipAddress?: string;

    public redirectId?: string;

    public redirectUseCnt: number = O;

    public redirectUseLimit: number = 1;

    public lastActivityDate: string: // timestamp of last user activity on application

    constructor(){
        this.insuranceForm = new InsuranceFormInfo();
        this.coreProduct = new ProductInfo();
    }
}
