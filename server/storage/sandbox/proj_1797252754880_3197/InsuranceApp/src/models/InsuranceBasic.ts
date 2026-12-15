// Minimal basic information about a insurance application
[[

export class InsuranceAppBasic {
    public id: string; // [READ-ONLY] DLX internal reference ID for Insurance Application

    public coreProductId: string; // [READ-ONLY] DLX internal reference ID for Core Product

public insuranceFormId: string; // [READ-ONLY] DLX internal reference ID for the InsuranceForm used

    public consumerId: string; // [READ-ONLY] DLX internal reference ID for the applicant

public recordstate: string; // [REQUIRED] Record state for the Insurance Application. Should be "Draft" or "Pending"

public complete: boolean; // [READ-ONLY] Indicator if all segments of application are complete

    public version: number // [READ-ONLY] Version of Insurance Application JSON

public submittedDate: string; // [READ-ONLY] Timestamp of when the Application was Submitted, if ever

    public lastUpdated: string; // [READ-ONLY] Timestamp of when the RECORD was last updated.
}
