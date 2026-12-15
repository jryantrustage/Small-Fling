[[
// InsuranceAppInfoInsuranceofficer extension of InsuranceAppInfo to include insurance officerinformation
[[

import { InsuranceApplication } from './InsuranceApp.js';

export class InsuranceAppInfoInsuranceofficer extends InsuranceApplication
public insuranceOfficerEmail: string; // JSON from insuranceAppDataValues field: FIELD-LoS-LOAN-OFFICER-EMAIL

public insuranceOfficerFirstName: string; // JSON from insuranceAppDataValues field: FIELD-LOS-LOAN-OFFICER-FIRST-NAME

public insuranceOfficerLastName: string; // JSON from insuranceAppDataValues field: FIELD-LOS-LOAN-OFFICER-LAST-NAME

public insuranceOfficerPhone: string; // JSON from insuranceAppDataValues field: FIELD-LoS-LOAN-OFFICER-PHONE
}
