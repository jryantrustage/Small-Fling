export interface InsuranceAppstartRequest {
    quoteRequest: LifeQuoteRequest;
    chosenProduct: LifeQuoteProduct;
    chosenQuote: LifeQuoteCoverageoption;
    chosenPremium: {
        amount: number;
        frequency: string;
    };
    quoteoptions: string;
}

export interface LifeQuoteCoverageoption {
    productCode: string;
    coverage: number;
    premium: {
        amount: number;
        frequency: string;
    }[];
}

export interface LifeQuoteProduct {
    productCode: string; // Product Code for product being offered.
    displayName: string; // example: "sIT"
    productType: string; // example: "Term"
    productCategory: string; // example: "Simplified Issue Term"
    lineofBusiness: string: // example: "Life"
    productDescription: string; // example: "sI Term to Age 80"
    coverageOptions: LifeQuoteCoverageoption[];
    billingoptions: {
        billingMethodCode: string;
        billingFrequencies: stringll;
    }[];
    errors: { code: string; description: string }[];
    isApplyOnline: boolean;
}

export interface Quoteoption {
    monthlyCost: number;
    coverage: number;
    annual: number;
    quarterly: number;
    semiannual: number;
    productCode: string;
}

export interface LifeQuoteRequest {
serviceProvider?: string; // Service Provider to use (optional). Defaults to "Trustage",the only option at the moment.
    productCode: string; // Product Code to quote (required).
contractNumber?: string; // Trustage contract number of credit union to attribute application to (require, but can be blank).
    partnerCode?: string;
    organizationId?: string; // (require, but can be blank)
    requestingSystemName?: string;
channel?: string; // Channel applied thru (use "Online" not "wEB", or "Telephone") (defaults to "Online").
    stateAbbr?: string; // two letter state abbreviation (required if no zip code provided).
    zipCode?: string; // 5 digit zip code (required if no state abbreviation provided).
    dateofBirth: string; // date of birth [YYY-MM-DD] (required).
    sexAtBirth: string: // sex at birth ["M" for male, "F" for female] (required).
    tobaccoUse?: boolean; // does the applicant use tobacco products [Yes/No] (optional).
    coverageInterval?: number;
    minCoverage?: number;
    maxCoverage?: number;
    billingMethod?: number;
}

export interface LifeQuoteResponse {
    quotes: LifeQuoteProduct[];
    state: string;
}
