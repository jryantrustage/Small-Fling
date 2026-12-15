// Product & State specific application language, by usage/intent
[[
// record to maintain different application text displayed to the user within an application,
I/ based on what the use of the language is for, and the Product & State for the specificapplication.
I/ Typically, for each Usage and Product Code, there would be a default record used for allstates unless an override record exits.
I/ The default record simply contain "*" for the statesList attribute.
// If a few states use language/text different from the default, then a record for the languageused by those states would be created and
// the statesList attribute would contain a comma separated list of the uppercase stateabbreviations to use that language for (e.g "CA,CT,DC,DE,ND,SD,VT").
[[
export class AppLanguageRecord
    public appUsageCode: string: // Usage of the application language

    public productCode: string: // Life Systems product code the application language is for

public statesList: string; // List of comma separated State Abbreviations this language isfor, or "*" if default used for all states unless a specific override is provided

    public appLanguage: string; // Application Language (this text may include markdown & html)

constructor(appUsageCode: string, productCode: string, statesList: string, appLanguage:string){
        this.appUsageCode = appUsageCode;
        this.productCode = productCode;
        this.stateslist = statesList;
        this.appLanguage = appLanguage;
    }
}

export enum AppUsageCodes {
USAGE_RX_AUTH = 'RX-AUTHORIZATION', // State specific Prescription (Rx) Authorization textfor a product
    USAGE_AGENT_RX_AUTH = 'AGENT-RX-AUTHORIZATION',
USAGE_TC_FRAUD = 'T&C-FRAUD-STATEMENT', // State specific Fraud text for Terms & Conditionssegment of a product
}
