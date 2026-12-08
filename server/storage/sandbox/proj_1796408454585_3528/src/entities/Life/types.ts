import type { ResultInfo } from '#src/entities/common/entity-base-types.ts';

// ========================================================================= //
//                                  QUOTES                                   //
// ========================================================================= //

export type LifeQuoteRequest = {
    serviceProvider?: string; // Service Provider to use (optional). Defaults to 'TruStage', the only option at the moment.
    channel: string; // Channel applied thru (use 'Online' not 'WEB') (required, defaults to 'Online').
    primaryContractNumber: string; // Partner 8-digit contract number (field required).
    secondaryContractNumber?: string; // Credit Union 8-digit contract number to attribute application to if applicable. Example: 04502863 (Chartway)
    residenceStateAbbr?: string; // two letter state abbreviation (required if no zip code provided).
    residenceZipCode?: string; // 5 digit zip code (required if no state abbreviation provided).
    dateOfBirth: string; // date of birth [YYYY-MM-DD] (required).
    sexAssignedAtBirth: string; // sex at birth ['M' for male, 'F' for female] (required).
    tobaccoUse?: boolean; // does the applicant use tobacco products [Yes/No] (optional).
    billingFrequency?: string; // Examples: Monthly, Quarterly, Semiannual, Annual, None
    billingMethod?: string; // Examples: ACH, AutomaticWithdraw, CheckFree, CouponBilling, CreditCard, DirectBill, FamilyGroup, GovernmentAllotment, ListBill, NotBilled, PAC, StatementByMail
    minPremium?: number; // Optional
    maxPremium?: number; // Optional
    requestingSystemName?: string; // Example: 'Digital Storefront'
    productCode: string; // Optional for mocking responses, but not needed for Consumer Eligible Quote request.
};

export type LifeQuoteCoverageOption = {
    billingMethod: string;
    billingFrequency: string;
    underwritingClassCode: string;
    underwritingDescription: string;
    coveragePremiums: {
        coverage: number;
        premium: number;
    }[];
};

export type LifeQuoteRider = {
    productCode: string;
    type: string;
    description: string;
    minimumIssueAge?: number;
    maximumIssueAge?: number;
    minimumCoverageAmount?: number;
    maximumCoverageAmount?: number;
    isEligible: boolean;
    coverageOptions: LifeQuoteCoverageOption[];
};

export type LifeQuoteBillingOptions = {
    billingMethod: string;
    billingFrequency: string[];
};

export type LifeQuoteCoverageOptionsRidersMap = {
    riderName: string;
    riderOptions: {
        baseCoverage: number;
        minimumCoverageAllowed: number;
        maximumCoverageAllowed: number;
    }[];
};

export type LifeQuotePayload = {
    productCode: string;
    calculatedIssueAge: number;
    isEligible: boolean;
    ineligibleReason?: string;
    coverageOptions: LifeQuoteCoverageOption[];
    riders: LifeQuoteRider[];
    billingOptions: LifeQuoteBillingOptions[];
    coverageOptionsRidersMap: LifeQuoteCoverageOptionsRidersMap[];
    isDollarDeviated: boolean;
    dollarDeviatedAmount: number;
    lineOfBusiness: string;
    systemProductCode: string;
    perLifeMaxCoverage?: number;
    minimumIssueAge?: number;
    maximumIssueAge?: number;
    minimumCoverageAmount?: number;
    maximumCoverageAmount?: number;
    incrementAmount?: number;
};

// ========================================================================= //
//                                  CREATE                                   //
// ========================================================================= //

export type PersonName = {
    firstName?: string;
    middleName?: string;
    lastName?: string;
    suffix?: string;
};

export type Address = {
    address1?: string;
    address2?: string;
    address3?: string;
    city: string;
    stateAbbr?: string;
    zipCode?: string;
};

export type PersonInsured = {
    name?: PersonName;
    address: Address;
    phoneNumber?: string;
    emailAddress?: string;
    tokenizedSSN?: string;
    dateOfBirth: string;
    sexAtBirth: string;
    tobaccoUse?: boolean;
    usCitizenship?: boolean;
    applicationCertification?: boolean;
};

export type SecondaryAddressee = {
    name?: PersonName;
    address: Address;
    phoneNumber?: string;
};

export type Beneficiary = {
    name?: PersonName;
    orgName?: string;
    address?: Address;
    phoneNumber?: string;
    emailAddress?: string;
    relationship: string;
    type: string;
    designation: string;
    allocationPercentage?: number;
};

export type PolicyInfo = {
    carrierName?: string;
    policyNumber?: string;
    surrenderChargeKnown?: boolean;
    surrenderChargePercentage?: string;
    surrenderChargeDollarAmount?: string;
    reasonForReplacement?: string;
    replacementType?: string;
    insuredOrAnnuitant?: string;
    typeOfCoverage?: string;
    amountOfCoverage?: string;
    replacedOrFinancing?: string;
};

export type ReplacementQuestion = {
    code: string;
    answer: string;
};

export type Replacement = {
    existingInsurance?: boolean;
    writtenComparativeInformationRequested?: boolean;
    replacementReview?: boolean;
    policies?: PolicyInfo[];
    additionalQuestions?: ReplacementQuestion[];
    naicNoticeDelivery?: string;
    naicDiscontinuingQuestion?: boolean;
    naicFundsQuestion?: boolean;
};

export type LifeAppCreateRequest = {
    serviceProvider?: string;
    productCode: string; // Product Code of application (required).
    coverageAmount: number;
    channel?: string; // Channel applied thru (optional, defaults to 'Web').

    contractNumber?: string;
    externalTrackingId?: string;
    ipAddress?: string;
    createDocuments?: boolean;

    agent?: {
        agentId?: string;
        niprNumber?: string;
    };

    insured: PersonInsured;
    SecondaryAddressee?: SecondaryAddressee;
    beneficiaries?: Beneficiary[];
    replacement?: Replacement;

    partner?: {
        partnerCode?: string;
        contractNumber?: string;
    };

    creditUnion?: {
        contractNumber?: string;
    };
};

export type LifeAppCreatePayload = {
    applicationId?: string;
    application?: {
        status?: string;
        subStatus?: string;
    };
    premium?: number;
    policyNumber?: string;
    maxCoverage?: number;
    underwriting?: {
        status?: string;
        class?: string;
    };
    insured?: {
        status?: string;
        failedFraudCheckAttempts?: number;
    };
    billing?: {
        status?: string;
        failedVerificationAttempts?: number;
        billingMethodOptions?: {
            method: string;
            frequencies: string[];
        }[];
        firstPaymentDateOptions?: {
            date: string;
            billDay: number;
        }[];
        firstPaymentDateOptionsCreditCard?: {
            date: string;
            billDay: number;
        }[];
    };
    documents?: any;
};

export type LifeAppCreateResponse = {
    result: ResultInfo;
    payload: LifeAppCreatePayload;
};

// ========================================================================= //
//                                  STATUS                                   //
// ========================================================================= //

export type LifeApplicationStatusPayload = {
    applicationId: string;
    application: {
        status: string;
        subStatus: string;
    };
    underwriting: {
        status: string;
    };
    insured: {
        status: string;
    };
};

export type LifeAppResponse = {
    result: ResultInfo;
    payload: LifeApplicationStatusPayload;
};

export type LifeAppGetResponse = LifeAppResponse;
export type LifeAppUpdateResponse = LifeAppResponse;

// ========================================================================= //
//                               CREATE E-APP                                //
// ========================================================================= //

export type LifeStartEAppRequest = LifeAppCreateRequest & {
    appSource?: string;
    partnerCode?: string;

    agentId?: string;
    urls?: {
        successRedirectUrl?: string;
        declineRedirectUrl?: string;
        sourceUrl?: string;
        startOverUrl?: string;
        prescriptionDeclineRedirectUrl?: string;
    };
    phoneNumbers?: {
        headerPhoneNumber?: string;
        confirmationPhoneNumber?: string;
        contactPhoneNumber?: string;
        declinePhoneNumber?: string;
    };
};

export type ValidationError = {
    type: string;
    title: string;
    detail?: string;
    propertyName: string;
};

export type LifeStartEAppResponse = {
    status: number;
    applicationId: string;
    url: string;
    errors?: ValidationError[];
};

// ========================================================================= //
//                           HEALTH QUESTIONS RAW                            //
// ========================================================================= //

export type LifeHealthQuestionRaw = {
    questionId: string;
    description: string;
    answerType: string;
    isRequired: boolean;
    condition?: string;
};

export type LifeHealthQuestionsRawPayload = {
    productCode: string;
    stateAbbr: string;
    questions: LifeHealthQuestionRaw[];
};

// ========================================================================= //
//                            SUBMIT APPLICATION                             //
// ========================================================================= //

export type LifeSubmitApplicationPayload = {
    status: string;
    subStatus?: string;
};
