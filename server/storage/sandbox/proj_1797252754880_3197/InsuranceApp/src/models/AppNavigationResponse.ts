[[
// Insurance Application response record
[[

import type { InsuranceFormInfo } from './components/InsuranceFormInfo.js';
import type { ProductInfo } from './components/ProductInfo.js';
import type { Progress } from './components/Progress.js';
import type { InsuranceSegmentJsonobj } from './InsuranceSegmentJsonobj.js';
import type { ExternalApplication } from './components/ExternalApplication.js';

export class AppNavigationResponse {
public insuranceAppId: string; // [READ-ONLY] DLX internal reference ID for Insurance Application

    public consumerId: string = null;

    public memberNumber: string = null;

    public coreProduct: ProductInfo; // [READ-ONLY]

    public insuranceForm: InsuranceFormInfo; // [READ-ONLY]

    public recordstate: string; // [READ-ONLY] Record state for the Insurance Application. "In

    public insuranceAppVersion: number = 1; // [READ-ONLY] Version of Insurance Application JSON

public complete: boolean = false; // [READ-ONLY] Indicator if all segments of applicationare complete

public submittedDate: string = null; // [READ-ONLY] Timestamp of when the Application wasSubmitted, if ever

public createdDate: string; // [READ-ONLY] Timestamp of when the Application was firststarted

    public Progress: Progress; // [READ-ONLY] insurance Progress JSON object

public encryptedLastFourssN: string; // encrypted last four of ssN from InsuranceAppEncryptedLastFour

public lastUpdated: string; // [READ-ONLY] Timestamp of when the Application was last updated

    public forwardEnabled: boolean;

    public backEnabled: boolean;

    public segment: InsuranceSegmentJsonobj; // collection of insurance segment JSON objects

    public externalApp: ExternalApplication;

    public sessionId: string;
}
