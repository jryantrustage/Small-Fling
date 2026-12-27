### 1. `InsuranceApp/src/utils/FieldFinder.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/FieldFinder.ts" type=".ts" size="2197" lines="56" chars="2197" startLine="3" endLine="62" -->
```ts
/* eslint-disable class-methods-use-this */
import { logger } from 'cmfg-dlx-common';
import type { DataField } from '../models/components/DataField.js';
import type { InsuranceApplication } from '../models/InsuranceApp.js';
import type { InsuranceSegmentJsonObj } from '../models/InsuranceSegmentJsonObj.js';

class FieldFinder {
    public createFieldMapFromSegments = (segments: InsuranceSegmentJsonObj[]): Map<string, DataField[]> =>{
        const map = new Map<string, DataField[]>();

        for (let i = 0; i < segments.length; i++) {
            const segment = segments[i];
            if (segment.fieldGroups !== null && segment.fieldGroups !== undefined && segment.fieldGroups.length !== 0) {
                for (let j = 0; j < segment.fieldGroups.length; j++) {
                    const { dataFields } = segment.fieldGroups[j];

                    if (dataFields !== null && dataFields !== undefined && dataFields.length — )
                        dataFields.forEach((df) => {
                            let matchingDataFields: DataField[] = map.has(df.fieldCode) ?map.get(df.fieldCode) : [];
                            matchingDataFields = matchingDataFields.concat(df);
                            map.set(df.fieldCode, matchingDataFields);
                        });
                    }
                }
            }
        }

        return map;
    };

    public findFieldInDataValues = (corrId: string, insuranceApp: InsuranceApplication, fieldCode: string): any => {
        let dataValues;
        try {
            dataValues = JSON.parse(insuranceApp.insuranceAppDataValues);
        } catch {
            logger.warn(
                'WARN - FieldFinder => could not parse insurance app data values => $(insuranceApp.insuranceApDatavalues)',
                {
                    correlationId: corrId,
                }
            );
            return null;
        }

        const targetField = datavalues.find((entry) => entry.fieldcode === fieldcode);

        if (targetField === null || targetField === undefined) {
            return null;
        }

        return targetField.value;
    };
}

export const fieldFinder = new FieldFinder();

```
<!-- CODESCAN_FILE_END -->

---

### 2. `InsuranceApp/src/utils/Formatters.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/Formatters.ts" type=".ts" size="1768" lines="53" chars="1768" startLine="68" endLine="124" -->
```ts
/**
 * Adds commas for numbers over 1000 appropriately and rounds decimals
 * @param amount
 * @param showDecimals
 */
export const formatCurrency = (amount: number, showDecimals = false): string =>
    showDecimals
        ? amount
              .toFixed(2)
              .toString()
              .replace(/( !d)(?=(\d{3})+(?!\d))/g, '$1,')
        : Math.round(amount)
              .toString()
              .replace(/(\d)(?=( !d(3))+(?!\d)/g, '$1,');

export const parseDollarString = (v: string | number | undefined): number | undefined => {
    if ( !v) {
        return undefined;
    }
    if (typeof v === 'number') {
        return Number.isFinite(v) ? v : undefined;
    }
    const numericString = v.replace(/[Ald.]/g, '');
    const parsedValue = parseFloat(numericString);
    return Number.isFinite(parsedValue) ? parsedValue : undefined;
};

export const reformatDollarString = (dollarString: string | number | undefined): string | undefined => {
    const dollarNum = parseDollarString(dollarString);
    if ( !dollarNum) {
        return undefined;
    }
    return formatCurrency(dollarNum, true);
};

export const formatPhoneNumber = (
    rawPhoneNumber: string,
    showIntlCode: boolean = true,
    useHyphen = false,
    hideSymbol = false
"
    if ( !rawPhoneNumber) return ';
    const cleaned = rawPhoneNumber.replace(/\D/g, '');
    const match = cleaned.match(/^(1|)?( !d{3})( !d{3})(\d{4})$/);
    if (match) {
        const symbolToUse = useHyphen ? *-' : '.';
        const symbol = hideSymbol ? ** : symbolToUse;
        const intlCode = showIntlCode ? `1${symbol}` : '';
        return [intlCode, '', match[2], symbol, match[3], symbol, match[4]].join('');
    }
    return '';
);

```
<!-- CODESCAN_FILE_END -->

---

### 3. `InsuranceApp/src/utils/FormCategories.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/FormCategories.ts" type=".ts" size="659" lines="18" chars="659" startLine="130" endLine="151" -->
```ts
import type { InsuranceAppDataValue } from '../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory } from '../models/DataFieldInventory.js';
import { insuranceAppUtils } from './InsuranceAppUtils.js';

class FormCategories {
    public readonly TermLife = 'Term-Life';

    public allCategories = (): string[] => {
        return [this.TermLife];
    };
}

export const isFormCategory = (dataValues: Map<string, InsuranceAppDataValue>, formCategory: string): boolean => {
    return insuranceAppUtils.getDataFieldValue(dataFieldInventory.FormCategory, dataValues) ===formCategory;
};

export const formCategories = new FormCategories();

```
<!-- CODESCAN_FILE_END -->

---

### 4. `InsuranceApp/src/utils/InsuranceAppControllerUtils.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/InsuranceAppControllerUtils.ts" type=".ts" size="49126" lines="998" chars="49126" startLine="157" endLine="1158" -->
```ts
/* eslint-disable no-param-reassign */
import { getTenantIdFromJwt, logger } from 'cmfg-dlx-common';

import { InsuranceAppDataValue } from '../models/components/InsuranceAppDataValue.js';
import type { ProgressItem } from '../models/components/ProgressItem.js';
import { dataFieldInventory, dataFieldInventory as dfi } from '../models/DataFieldInventory.js';

import type { AppNavigationResponse } from '../models/AppNavigationResponse.js';
import type { InsuranceApplication } from '../models/InsuranceApp.js';
import { InsuranceApplicationResponse } from '../models/InsuranceAppResponse.js';
import type { InsuranceSegment } from '../models/InsuranceSegment.js';
import { getContractNumberFromJwt } from './AuthorizationUtils.js';
import { dynamicTemplateUpdater } from './dynamic_fields/DynamicTemplateUpdater.js';
import { insuranceAppUtils } from './InsuranceAppUtils.js';
import { productConfigUtils } from './ProductConfigUtils.js';
import * as riderUtils from './riders/RiderUtils.js';
import { productMatchesType, productTypes, productSubtypes } from './ProductTypes.js';
import type { RequestContext } from './RequestContext.js';
import type { LogData } from '../models/LogData.js';
import { SimpleMap } from './SimpleMap.js';

const FIRST_MONTH_ONE_DOLLAR_EXCLUDED_STATES = new Set(['FL', 'KS', 'MI', 'NC', 'NH', 'NY', 'OR']);

const isReviewSegment = (segmentCode: string) => {
    if (segmentCode != null) {
        return segmentCode.startsWith('SEGMENT-REVIEW-AND-SUBMIT');
    }
    return false;
};

export const getGoogleAnalyticsChannel = (dataFieldsMap: Map<string, InsuranceAppDataValue>): string => {
    const replacementValue: string = dataFieldsMap.get(dfi.ApplicationExperience)?.value ==='AA' ? 'Phone' : 'Web';
    return dataFieldsMap.get(dfi.StartAppChannel)?.value ?? replacementValue;
};

export const computeFullName = (
    fullNameFieldCode: string,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    lastNameFieldCode: string,
    firstNameFieldCode: string,
    middleNameFieldCode?: string,
    suffixFieldCode?: string
"
    const lastNameDataField = dataFieldsMap.get(lastNameFieldCode);
    if (lastNameDataField && lastNameDataField.value) {
        const firstNameDataField = dataFieldsMap.get(firstNameFieldCode);
        const middleNameDataField = dataFieldsMap.get(middleNameFieldCode);
        const suffixDataField = dataFieldsMap.get(suffixFieldCode);
        const fullName =
            (firstNameDataField && firstNameDataField.value ? `${firstNameDataField.value} ~ : `) +
            (middleNameDataField && middleNameDataField.value ? '${middleNameDataField.value} ~:)+
            lastNameDataField.value +
            (suffixDataField && suffixDataField.value ? `, ${suffixDataField.value}` : '');
        // logger.debug( `Set ${fullNameFieldCode}: ${fullName}` );
        dataFieldsMap.set(fullNameFieldCode, new InsuranceAppDataValue(fullNameFieldCode, ful1Name));
    )
};

export const computeFulINameValue = (
    fulINameFieldCode: string,
    map: Map<string, string>,
    lastNameFieldCode: string,
    firstNameFieldCode: string
"
    const lastNameValue = map.get(lastNameFieldCode);
    if (lastNameValue I= null) {
        const firstNameValue = map.get(firstNameFieldCode);
        const fullNameValue =
            (lastNameValue != null && firstNameValue != null ? `${firstNameValue} ` : '') + lastNameValue;
        map.set(fullNameFieldCode, fullNameValue);
    }
);

export const addGoogleAnalyticsData = (
    corrId: string,
    resp: any,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    insuranceApp: InsuranceApplication
"
    const cuContractNumber = dataFieldsMap.get(dfi.StartAppCUContractNumber)?.value;
    const orgName =
        dataFieldsMap.get(dfi.StartAppCUCode)?.value ??
    const orgNumber = dataFieldsMap.get(dfi.StartAppCUOrgNumber)?.value;
    let coverageAmount = dataFieldsMap.get(dfi.LifeInsuranceProductCoverage)?.value;
    let premiumAmount = dataFieldsMap.get(dfi.BillingAmount)?.value;

    // coverage seems to be a number sometimes.  make sure it si sent as a string.
    if (undefined !== coverageAmount) {
        coverageAmount = `${coverageAmount}`;
    }

    // remove dollar sign from premium amount, if present
    if (premiumAmount?.length > 0 && premiumAmount[0] === '$') {
        premiumAmount = premiumAmount.substring(1);
    }

    resp.googleAnalyticsData = {
        id: dataFieldsMap.get(dfi.LifeInsuranceAppId)?.value, // Life App ID
        externalTrackingId: dataFieldsMap.get(dfi.StartAppExternalTrackingId)?.value, //optional external Tracking ID passed in by partner
        eAppId: insuranceApp.insuranceAppId, // FICUS App ID

        correlationId: corrId,
        appSubStatus: dataFieldsMap.get(dfi.LifeInsuranceAppSubStatus)?.value,
        insuredStatus: dataFieldsMap.get(dfi.LifeInsuranceAppInsuredStatus)?.value,

        productCode: dataFieldsMap.get(dfi.LifeInsuranceProductCode)?.value,
        coverageAmount,
        premiumAmount,
        paymentFreq: dataFieldsMap.get(dfi.BillingFrequency)?.value,
        paymentMethod: dataFieldsMap.get(dfi.BillingSource)?.value,
        channel: getGoogleAnalyticsChannel(dataFieldsMap), // optional "channel" parameter in Start App

        contNumber: cuContractNumber,
        orgName,
        orgNumber,

        gender: dataFieldsMap.get(dfi.Gender)?.value.
        state: dataFieldsMap.get(dfi.ApplicantCurrentAddressState)?.value,
        issueAge: dataFieldsMap.get(dfi.ApplicantAge)?.value, // computed from DOB

        policyNumber: dataFieldsMap.get(dfi.PolicyNumber)?.value, // assigned and returned by CAS at some point
        policyStatus: dataFieldsMap.get(dfi.LifeInsuranceAppStatus)?.value.
        offerNumber: dataFieldsMap.get(dfi.StartAppMarketingSequenceNumber)?.value, // optional"marketingSequenceNumber" parameter in Start App
        offerQuoteId: dataFieldsMap.get(dfi.StartAppCrmQuoteId)?.value, // optional "crm.quoteId" parameter in Start App

        addressLine1: dataFieldsMap.get(dfi.ApplicantMailingAddressLine1)?.value,
        city: dataFieldsMap.get(dfi.ApplicantMailingAddressCity)?.value,
        zip: dataFieldsMap.get(dfi.ApplicantMailingAddressZipCode)?.value,
        email: dataFieldsMap.get(dfi.ApplicantEmail)?.value,
        firstName: dataFieldsMap.get(dfi.ApplicantFirstName)?.value,
        lastName: dataFieldsMap.get(dfi.ApplicantLastName)?.value,
        phone: dataFieldsMap.get(dfi.ApplicantPhoneHome)?.value,
        dateOfBirth: dataFieldsMap.get(dfi.DateOfBirth)?.value,

        partnerCode: dataFieldsMap.get(dfi.StartAppPartnerOrgName)?.value,
        partnerType: dataFieldsMap.get(dfi.StartAppPartnerOrgType)?.value,
    };
);

export const addExternalAppInfo = (
    corrId: string,
    resp: any,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    insuranceApp: InsuranceApplication,
    underwritingStatusChanged: boolean = false
"
    const cAmt = dataFieldsMap.get(dfi.LifeInsuranceProductCoverage)?.value;
    const coverageAmount = cAmt ? Number.parseInt(`${cAmt}`, 10) : undefined;
    const pMax = dataFieldsMap.get(dfi.ProductMaxCoverage)?.value;
    const productMaxCoverageAmount = pMax ? Number.parseInt(`${pMax}`, 10) : undefined;
    const cMax = dataFieldsMap.get(dfi.LifeInsuranceProductMaxCoverage)?.value;
    const coverageMaximumAmount = cMax ? Number.parseInt(`${cMax}`, 10) : undefined;
    const cMin = dataFieldsMap.get(dfi.LifeInsuranceProductMinCoverage)?.value;
    const coverageMinimumAmount = cMin ? Number.parseInt(`${cMin}`, 10) : undefined;
    const isAgentApp = dataFieldsMap.get(dfi.ApplicationExperience)?.value === 'AA';
    const applicantState =dataFieldsMap.get(dfi.ApplicantCurrentAddressState)?.value?.trim().toUpperCase();
    const isFirstMonthPaymentOneDollar =
        productMatchesType(insuranceApp, productTypes.Life, productSubtypes.SIWL) &&
        Boolean(applicantState) &&
        IFIRST_MONTH_ONE_DOLLAR_EXCLUDED_STATES.has(applicantState);

    let finalRatesSectionNumber: number | undefined = Number.parseInt(
        dataFieldsMap.get(dfi.FinalRatesSectionNumber)?.value,
        10
    );
    if (Number.isNaN(finalRatesSectionNumber)) {
        finalRatesSectionNumber = undefined;
    }
    let finalRatesSegmentNumber: number | undefined = Number.parseInt(
        dataFieldsMap.get(dfi.FinalRatesSegmentNumber)?.value,
        10
    ];
    if (Number.isNaN(finalRatesSegmentNumber)) {
        finalRatesSegmentNumber = undefined;
    }

    let notifyUnderwritingApproved = false;
    let notifyAgentDecisioning = false;
    if (underwritingStatusChanged) {
        // if the underwriting status has changed to approved, and there are tiered coverage options in the quote for the app, and final rates segment is complete, set the notifyUnderwritingApproved flag
        if (insuranceApp.externalUnderwritingStatus === 'Approved' && !isAgentApp) {
            try {
                const quote = JSON.parse(insuranceApp.quoteJSON);
                const isAfterFinalRates =
                    insuranceApp.progress.currentSection > finalRatesSectionNumber ||
                    (insuranceApp.progress.currentSection === finalRatesSectionNumber &&
                        insuranceApp.progress.currentSegment > finalRatesSegmentNumber);
                if (quote?.tieredCoverageOptions?.length > 0 && isAfterFinalRates &&!insuranceApp.complete) {
                    notifyUnderwritingApproved = true;
                }
            } catch (err) {
                logger.error(`ERROR - Parsing Quote attached to application: ${err.message}`, {
                    error: err,
                    appId: insuranceApp.insuranceAppId,
                    extAppId: insuranceApp.externalAppId,
                });
            }
        }
        // if the underwriting status is Declined or Approved, and the application is an agent app, and the user has not in the final rates segment, set the notifyAgentDecisioning flag to true to trigger a notification to the agent of the underwriting decision
        if(
            isAgentApp &&
            (insuranceApp.externalUnderwritingStatus === 'Declined' ||
                insuranceApp.externalUnderwritingStatus === 'Approved') &&
            (insuranceApp.progress.currentSection !== finalRatesSectionNumber ||
                insuranceApp.progress.currentSegment !== finalRatesSegmentNumber)
        ) {
            notifyAgentDecisioning = true;
        }
    }

    let editFinalRatesAllowedStatus = 'hidden';
    const isFinalRatesSegment =
        finalRatesSectionNumber !== undefined &&
        finalRatesSegmentNumber !== undefined &&
        insuranceApp.progress?.currentSection === finalRatesSectionNumber &&
        insuranceApp.progress?.currentSegment === finalRatesSegmentNumber;
    if (isAgentApp & !isFinalRatesSegment) {
        editFinalRatesAllowedStatus = 'enabled';

        const productCode = dataFieldsMap.get(dfi.LifeInsuranceProductCode)?.value || '";
        const isSIWLProduct = productCode === '2021 SIWLALB' || productCode === '2021 SIWLANB';

        const triggerSegmentCode = isSIWLProduct ? 'SEGMENT-REPLACEMENT-INFO' : 'SEGMENT-VOICE-SIGNATURE';

        const triggerSegmentVisited = insuranceApp.segments?.some(
            (segment) => segment.segmentCode === triggerSegmentCode && segment.visited
        );

        if (triggerSegmentVisited) {
            editFinalRatesAllowedStatus = 'disabled';
        }

        const paymentSegmentCodes = ['SEGMENT-PAYMENT-METHOD', 'SEGMENT-PAYMENT-DETAILS', 'SEGMENT-PAYMENT-DETAILS-CC'];
        const currentSegment = insuranceApp.segments?.find(
            (segment) =>
                segment.sectionNumber === insuranceApp.progress?.currentSection &&
                segment.segmentNumber === insuranceApp.progress?.currentSegment
        );
        if (currentsegment && paymentsegmentCodes.includes(currentsegment.segmentCode) {
            editFinalRatesAllowedStatus = 'disabled';
        }
    }

    const contentAuthoringMap = new Map<string, string>();

    const sectionsToMerge = ['CONTENT-AUTHORING', 'CROSS-SELL'];
    sectionsToMerge.forEach((section) => {
        const map = productConfigUtils.createMapOfSpecificationValuesForSection(
            insuranceApp.coreProductSpecificationJSON,
            section
        );
        if (map) {
            Array.from(map.entries()).forEach(([key, valuel) => {
                contentAuthoringMap.set(key, value);
            });
        }
    });

    resp.externalApp = {
        appId: dataFieldsMap.get(dfi.LifeInsuranceAppId)?.value.
        policyNumber: dataFieldsMap.get(dfi.PolicyNumber)?.value, // assigned and returned by CAS at some point

        appStatus: insuranceApp.externalAppStatus ??dataFieldsMap.get(dfi.LifeInsuranceAppStatus)?.value,
        appSubStatus: insuranceApp.externalAppSubStatus ??dataFieldsMap.get(dfi.LifeInsuranceAppSubStatus)?.value,
        underwritingStatus:
            insuranceApp.externalUnderwritingStatus ??dataFieldsMap.get(dfi.LifeInsuranceAppUnderwritingStatus)?.value,
        billingStatus:
            insuranceApp.externalBillingStatus ??dataFieldsMap.get(dfi.LifeInsuranceAppBillingStatus)?.value,
        insuredStatus:
            insuranceApp.externalInsuredStatus ??dataFieldsMap.get(dfi.LifeInsuranceAppInsuredStatus)?.value,

        underwritingClassNotification: notifyUnderwritingApproved, // set to true if user needsto be notified of a change in underwriting class
        agentDecisioningNotification: notifyAgentDecisioning,
        editFinalRatesAllowedStatus, // "enabled" or "disabled" or "hidden" - controls whether the edit final rates button is shown and enabled
        underwritingClass: dataFieldsMap.get(dfi.LifeInsuranceAppApprovedUnderwritingClass)?.value, // approved underwriting class for the application
        startAppUnderwritingClass: dataFieldsMap.get(dfi.StartAppUnderwritingClass)?.value, I/underwriting class specified by partner at the start of the application
        finalRatesSectionNumber, // section number of the SEGMENT-FINAL-RATE segment
        finalRatesSegmentNumber, // segment number of the SEGMENT-FINAL-RATE segment

        coverageAmount, // coverage amount for the primary insurance in the application
        productMaxCoverageAmount, // max total product coverage allowed for the primary insurance product
        coverageMaximumAmount, // max coverage amount allowed for this application of the primary insurance product
        coverageMinimumAmount, // min coverage amount allowed for this application of the primary insurance product

        billingAmount: dataFieldsMap.get(dfi.BillingAmount)?.value || '??.??', // premium amount for the primary insurance product
        billingFreq: dataFieldsMap.get(dfi.BillingFrequency)?.value || 'Monthly',
        billingPaymentDate: dataFieldsMap.get(dfi.BillingPaymentDate)?.value || null,
        billingDisplayCoverageStartDate: dataFieldsMap.get(dfi.BillingDisplaycCoveragestartDate)?.value || null,

        riders: [], // array of riders selected for this application, filled in below, if any
        modals: [],

        insuredFirstName: dataFieldsMap.get(dfi.ApplicantFirstName)?.value.
        insuredLastName: dataFieldsMap.get(dfi.ApplicantLastName)?.value,
        insuredFullName: dataFieldsMap.get(dfi.ApplicantFullName)?.value,
        isFirstMonthPaymentOneDollar,

        productCode: dataFieldsMap.get(dfi.LifeInsuranceProductCode)?.value,
        productName: dataFieldsMap.get(dfi.LifeInsuranceProductName)?.value,
        productType: dataFieldsMap.get(dfi.LifeInsuranceProductType)?.value,

        contentAuthoring: {
            productName: contentAuthoringMap?.get('PRODUCT-DETAILS-PRODUCT-NAME') ?? null,
            productType: contentAuthoringMap?.get('PRODUCT-DETAILS-PRODUCT') ?? null,
            crossSellModuleTitle: contentAuthoringMap?.get('FINAL-RATE-CROSS-SELL-MODULE-TITLE')?? null,
            finalRateLearnMoreModalTitle: contentAuthoringMap?.get('FINAL-RATE-ADD-LEARN-MORE-MODAL-TITLE') ?? null,
            finalRateLearnMoreModalSubtitle:
                contentAuthoringMap? get('FINAL-RATE-ADD-LEARN-MORE-MODAL-SUBTITLE') ?? null,
            finalRateLearnMoreModalBody: contentAuthoringMap? get('FINAL-RATE-ADD-LEARN-MORE-MODAL-BODY')?? null,
        },

        urlSuccessRedirect: insuranceAppUtils.urlWithHttps(
            dataFieldsMap.get(dfi.StartAppUr1SuccessRedirect)?.value,
            'trustage.com'
        ),
        urlDeclineRedirect: insuranceAppUtils.urlWithHttps(
            dataFieldsMap.get(dfi.StartAppUr1DeclineRedirect)?.value,
            'trustage.com/cancel-application'
        ),
        urlStartOver: insuranceAppUtils.urlWithHttps(
            dataFieldsMap.get(dfi.StartAppUr1StartOver)?.value,
            `trustage.com*
        ),
        urlSource: insuranceAppUtils.urlWithHttps(dataFieldsMap.get(dfi.StartAppUrlSource)?.value, 'trustage.com'),
        urlCancel: insuranceAppUtils.urlWithHttps(dataFieldsMap.get(dfi.StartAppUrlCancel)?.value, 'trustage.com'),
        urlPrescriptionDecline: insuranceAppUtils.urlWithHttps(
            dataFieldsMap.get(dfi.StartAppUrlPrescriptionDecline)?.value,
            'trustage.com/cancel-application'
        ),

        phoneHeader: dataFieldsMap.get(dfi.StartAppPhoneHeader)?.value.
        phoneContact: dataFieldsMap.get(dfi.StartAppPhoneContact)?.value,
        phoneConfirm: dataFieldsMap.get(dfi.StartAppPhoneConfirm)?.value,
        phoneDecline: dataFieldsMap.get(dfi.StartAppPhoneDecline)?.value,
    };
    if (underwritingStatusChanged && insuranceApp.externalUnderwritingStatus === 'Approved') {
        const applicationProgressItem = insuranceApp.progress.progressItemList.find(
            (item) => item.progressItemTitle === 'Application'
        );
        if (applicationProgressItem) {
            const finalRateSegment = applicationProgressItem.segments.find(
                (segment) => segment.navigationTitle === Fina | Rate'
            );
            if (finalRateSegment?.isComplete) {
                const contentAuthoringMap = new Map<string, string>();

                const sectionsSTOMerge = ['CONTENT-AUTHORING', 'CROSS-SELL'];
                // eslint-disable-next-line no-restricted-syntax
                for (const section of sectionsToMerge) {
                    const map = productConfigUtils.createMapOfSpecificationValuesForSection(
                        insuranceApp.coreProductSpecificationJSON,
                        section
                    );
                    if (map) {
                        // eslint-disable-next-line no-restricted-syntax
                        for (const [key, valuel of map.entries()) {
                            contentAuthoringMap.set(key, value);
                        }
                    }
                }
                const finalRateModalTitle = contentAuthoringMap?.get('FINAL-RATE-APPROVED-RATE-MODAL-HEADER')??"";
                if (finalRateModalTitle !== '') {
                    resp.externalApp.modals.push({
                        id: 'FINAL-RATE-APPROVED-MODAL',
                        title: finalRateModalTitle,
                        body:'"、
                    });
                }
            }
        }
    }

    // Add riders to externalApp
    const riders = riderUtils
        .extractRiders(dataFieldsMap)
        .filter((rider) => rider.selected && rider.productCode.length > 0);
    const externalAppRiders = riders.map((rider) => {
        return {
            code: rider.productCode,
            name: rider.name,
            coverageAmount: rider.coverage,
            premiumAmount: rider.premium,
        };
    });
    resp.externalApp.riders = resp.externalApp.riders.concat(externalAppRiders); // Add the riders via concatenation with current list.

    logger.info(
        `RESPONSE - App:${resp.externalApp.appId}, Status:${resp.externalApp.appStatus}, SubStatus:${resp.externalApp.appSubStatus}, Research:${resp.externalApp.insuredStatus}, Underwriting:${resp.externalApp.underwritingStatus}, Billing:${resp.externalApp.billingStatus}, Policy:${resp.externalApp.policyNumber}`,
        {
            correlationId: corrId,
            FICUS: insuranceApp.insuranceAppId,
            Status: insuranceApp.externalAppStatus,
            SubStatus: insuranceApp.externalAppSubStatus,
            ResultCode: insuranceApp.resultCode,
            RecordState: insuranceApp.recordState,
            productCode: resp.externalApp.productCode,
        }
    ];

    const cobrandingContract = dataFieldsMap.get(dfi.CoBrandingContractNumber);
    if (undefined !== cobrandingContract) {
        resp.externalApp.partnerContractNumber = cobrandingContract.value;
        resp.externalApp.partnerLogoUrl =`https;//trustageimagesdO1.azureedge.net/logo/${cobrandingContract.value}.png`;
    }

    const referenceContractNumber = dataFieldsMap.get(dfi.RefererContractNumber);
    if (referenceContractNumber) {
        resp.externalApp.creditUnionContractNumber = referenceContractNumber.value;
        resp.externalApp.creditUnionLogoUrl =`https;//trustageimagesdO1.azureedge.net/logo/${referenceContractNumber.value}.png`;
    }
    const marketName = dataFieldsMap.get(dfi.CoBrandingMarketingName);
    if (undefined !== marketName) {
        resp.externalApp.partnerMarketingName = marketName.value;
    }
    const legalName = dataFieldsMap.get(dfi.CoBrandingLegalName);
    if (undefined !== legalName) {
        resp.externalApp.partnerLegalName = legalName.value;
    }
    const webSite = dataFieldsMap.get(dfi.CoBrandingWebSite);
    if (undefined !== webSite) {
        resp.externalApp.partnerWebSite = webSite.value;
    }
    const phone = dataFieldsMap.get(dfi.CoBrandingPhone);
    if (undefined !== phone) {
        resp.externalApp.partnerPhone = phone.value;
    }
    // const addr1 = dataFieldsMap.get(dfi.PartnerAddrLine1):
    // if (undefined !== addr1) { resp.externalApp.partnerAddrLine1 = addr1.value };
    // const city = dataFieldsMap.get(dfi.PartnerAddrCity);
    // if (undefined !== city) { resp.externalApp.partnerAddrCity = city.value }:
    // const state = dataFieldsMap.get(dfi.PartnerAddrState):
    // if (undefined !== state) { resp.externalApp.partnerAddrState = state.value };
    // const zip = dataFieldsMap.get(dfi.PartnerAddrZip):
    // if (undefined !== zip) { resp.externalApp.partnerAddrZip = zip.value };

    resp.externalApp.beneficiaries = [];

    const beneficiaries: any[] = [];
    const maxEntries = 4; I// max number of beneficiaries to add

    // add beneficiaries info
    for (let i = 0; i<maxEntries; i++) {
        let beneficiaryType = dataFieldsMap.get(`FIELD-BENEFICIARY-TYPE-${i}`)?.value;
        const firstName = dataFieldsMap.get(`FIELD-BENEFICIARY-FIRST-NAME-${i}`)?.value;
        const lastName = dataFieldsMap.get(`FIELD-BENEFICIARY-LAST-NAME-${i}`)?.value;
        const trustName = dataFieldsMap.get(`FIELD-BENEFICIARY-TRUST-NAME-${i}`)?.value;
        const organizationName = dataFieldsMap.get(`FIELD-BENEFICIARY-ORGANIZATION-NAME-${i}`)?.value;

        if ( !beneficiaryType) {
            logger.debug(`Skipping beneficiary ${i} ${beneficiaryType}`, { correlationId: corrId });
            beneficiaryType = 'PERSON';
        else(
            logger.debug(`Processing beneficiary ${i} with type ${beneficiaryType}`, {correlationId: corrId });
        }

        let relationship = dataFieldsMap.get(`FIELD-BENEFICIARY-RELATIONSHIP-${beneficiaryType}-${i} )?.value;
        if (relationship === undefined) {
            logger.debug(`No relationship found for beneficiary ${i} with type ${beneficiaryType}`, {
                correlationId: corrId,
            });
            relationship = dataFieldsMap.get(`FIELD-BENEFICIARY-RELATIONSHIP-${i}`)?.value;
        }

        switch (beneficiaryType) {
            case 'PERSON':
                if(
                    undefined !== relationship &&
                    relationship.length > 0 &&
                    undefined !== firstName &&
                    firstName.length > 0 &&
                    undefined !== lastName &&
                    lastName.length > 0
                ) {
                    const beneficiary = {
                        name: {
                            firstName,
                            lastName,
                        },
                        relationship,
                    } as any;
                    beneficiaries.push(beneficiary);
                }
                break;
            case 'TRUST':
                if(
                    undefined !== relationship &&
                    relationship.length > 0 &&
                    undefined !== trustName &&
                    trustName.length > 0 &&
                    relationship === 'TRUST'
                ) {
                    const beneficiary = {
                        orgName: trustName,
                        relationship,
                    } as any;
                    beneficiaries.push(beneficiary);
                }
                break;
            case 'ESTATE':
                if (undefined !== relationship && relationship.length > 0 && relationship ==='ESTATE') {
                    const beneficiary = {
                        relationship,
                    } as any;
                    beneficiaries.push(beneficiary);
                }
                break;
            case 'ORGANIZATION':
                if(
                    undefined !== relationship &&
                    relationship.length > 0 &&
                    undefined !== organizationName &&
                    organizationName.length > 0
                ) {
                    const beneficiary = {
                        orgName: organizationName,
                        relationship,
                    } as any;
                    beneficiaries.push(beneficiary);
                }
                break;
            default:
                logger.debug('default break', { correlationId: corrId });
                break;
        }
    }
    resp.externalApp.beneficiaries = beneficiaries;
};

export const inflateSegments = (corrId: string, segments: InsuranceSegment[], logData: LogData = ()=
    for (let i = 0; i < segments.length; i++) {
        const segment = segments[i];
        try↑
            // parse the JSON format for the segment into an object
            segment.segmentJsonObj = JSON.parse(segment.segmentJSON);
            segment.segmentJsonObj.sectionNumber = segment.sectionNumber;
            segment.segmentJsonObj.segmentNumber = segment.segmentNumber;
            // Ensure segmentCode is always available on the JSON object so completeness rules
            // registered by segment code (e.g. VoiceSignatureCompletenessRule) can look it up.
            if (!segment.segmentJsonObj.segmentCode) {
                segment.segmentJsonObj.segmentCode = segment.segmentCode;
            }
            segment.completed = segment.segmentJsonObj.isComplete ?segment.segmentJsonObj.isComplete : false;
            segment.visited = segment.segmentJsonObj.visited ? segment.segmentJsonObj.visited : false;
            segment.required = segment.segmentJsonObj.required ?segment.segmentJsonObj.required : false;
            segment.hidden = segment.segmentJsonObj.hidden ? segment.segmentJsonObj.hidden : false;
        } catch (err) {
            logger.exception('Error parsing insurance application segment', err, {
                ...logData,
                corrId,
                segment,
            });
        }
    }
};

// extract all the dataField values out of the Insurance Application segment structures to build a data field map/collection which will be the "source of truth" for insurance applicationvalues values
export const extractDataFieldsFromSegments = (
    corrId: string,
    insuranceApp: InsuranceApplication
): Map<string, InsuranceAppDataValue> => {
    const dataMap = new Map<string, InsuranceAppDataValue>();
    for (let i = ; i < insuranceApp.segments.length; i++) {
        const segment = insuranceApp.segments[i];
        if (segment.segmentJsonObj && segment.segmentJsonObj.fieldGroups) {
            // create a map of the fieldGroups in the segment and process each one
            segment.segmentJsonObj.fieldGroups.map((fieldGroup) => {
                if (fieldGroup && fieldGroup.dataFields) {
                    // create a map of the dataFields in each fieldGroup, and process each one
                    fieldGroup.dataFields.map((dataField) => {
                        const value = dataField.value I= null && dataField.value I=- *' ?String(dataField.value) : '';
                        dataMap.set(dataField.fieldCode, new InsuranceAppDatavalue(dataField.fieldcode, value);
                        return undefined;
                    });
                }
                return undefined;
            });
                } else {
            logger.warn(
                `WARN - insurance application segment ${segment.sectionNumber},${segment.segmentNumber} not inflated, cannot extract data values`,
                {
                    correlationId: corrId,
                }
            );
        }
    }
    logger.debug(`Extracted ${dataMap.size} data fields from insurance application segments`, {
        correlationId: corrId,
    });
    return dataMap;
};

export const reattachDataFieldsToInsuranceApplication = (
    corrId: string,
    insuranceApp: InsuranceApplication,
    dataFieldsMap: Map<string, InsuranceAppDataValue>
"
    try {
        logger.debug(`Reattach ${dataFieldsMap.size} data fields to insurance application`, {
            correlationId: corrId,
        });
        // safe guard against the map key not matching the InsuranceAppDataValue key, makes sure that there are no duplicates
        const dataValues: InsuranceAppDataValue[] = Array.from(
            dataFieldsMap.
            ([key, value]) => new InsuranceAppDataValue(key, value.value)
        );
        insuranceApp.insuranceAppDataValues = JSON.stringify(dataValues);
        insuranceApp.dataValues = dataValues;
    } catch (err) {
        logger.warn(
            `WARN - Error building JSON string of insurance app data values: ${err?.message ?err.message : erry`
        );
    }
};

export const buildMapFromInsuranceAppDataFields = (
    corrId: string,
    insuranceApp: InsuranceApplication
): Map<string, InsuranceAppDataValue> => {
    const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
    const currDataFields: InsuranceAppDataValue[] = insuranceApp.insuranceAppDataValues
        ? JSON.parse(insuranceApp.insuranceAppDataValues)
        ; [];
    for (let i = 0; i < currDataFields.length; i++) {
        const dataField = currDataFields[i];
        dataFieldsMap.set(dataField.fieldCode, new InsuranceAppDataValue(dataField.fieldCode.dataField.value);
    }
    logger.debug(`Insurance App contains ${dataFieldsMap.size} Data Fields`, { correlationId: corrId });
    return dataFieldsMap;
};

// update the values of the data fields from the values in the request, and compute some composite data field values
export const updateDataFieldValues = async (
    corrId: string,
    incomingData: InsuranceAppDataValue[],
    dataFieldsMap: Map<string, InsuranceAppDataValue>
"
    const doDebug = process.env.LOG_LEVEL === 'debug';
    logger.info('Update Data Field values', { correlationId: corrId });
    try {
        logger.debug(`Posted data contains ${incomingData.length} values`, { correlationId: corrId });

        // put all posted values into a map
        for (let i = 0; i < incomingData.length; i++) ↑
            const dataField = incomingData[i];
            if (undefined !== dataField.value) {
                dataFieldsMap.set(dataField.fieldCode, new InsuranceAppDataValue(dataField.fieldCode, dataField.value);
                if (doDebug) {
                    if (dataField.fieldCode.includes('SSN') || dataField.fieldCode.includes('ITIN')) {
                        logger.debug(`dataField ${dataField.fieldCode} set`, { correlationId: corrId });
                    } else {
                        logger.debug(`dataField ${dataField.fieldCode} set to `$(dataField.value"", {
                            correlationId: corrId,
                        });
                    }
                }
            }
        }

        // generate some computed data field values
        // Refactor - Move all of these "compute"/setMonthlyPay methods/field calculations to be DynamicFieldHandlers
        computeFul1Name(
            dataFieldInventory.ApplicantFullName,
            dataFieldsMap,
            dataFieldInventory.ApplicantLastName,
            dataFieldInventory.ApplicantFirstName,
            dataFieldInventory.ApplicantMiddleName,
            dataFieldInventory.ApplicantSuffix
        );
    } catch (err) {
        logger.error(`ERROR - updateDataFieldValues: ${err?.message ? err.message : err}`, {
            correlationId: corrId,
        });
    }
};

export const inflateProgress = (corrId: string, insuranceApp: InsuranceApplication): boolean =>{
    if (!insuranceApp.progress) {
        try {
            logger.debug(`Parse Progress JSON: ${insuranceApp.progressJSON}`, { correlationId: corrId });
            insuranceApp.progress = JSON.parse(insuranceApp.progressJSON);
            // make sure progress items have section numbers (they don"t in old forms/templates)
            for (let idx = 0; idx < (insuranceApp.progress.progressItemList?.length ?? 0): idx++) {
                const progItem = insuranceApp.progress.progressItemList[idx];
                if (progItem.sectionNumber == null) {
                    progItem.sectionNumber = idx + 1;
                }
            }
        } catch (err) {
            logger.exception('ERROR - Failed to parse progressJSON', err, {
                correlationId: corrId,
                errorMsg: err?.message,
                error: err,
                errorCode: 'ERR_PARSE_INFLATE_PROGRESS_FAILED',
            });
            return false;
        }
    }
    return true;
};

export const buildResponseFromInsuranceApp = async (
    corrId: string,
    insuranceApp: InsuranceApplication,
    sectionNum: number,
    segmentNum: number,
    segmentCode: string,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    includeAllVisited: boolean,
    isConsumer: boolean,
    underwritingStatusChanged: boolean = false
): Promise<InsuranceApplicationResponse> => {
    logger.debug('Build Response', { correlationId: corrId });

    const resp = new InsuranceApplicationResponse();
    resp.insuranceAppId = insuranceApp.insuranceAppId;
    resp.consumerId = insuranceApp.consumerId;
    resp.memberNumber = insuranceApp.memberNumber;
    resp.coreProduct = insuranceApp.coreProduct;
    resp.insuranceForm = insuranceApp.insuranceForm;
    resp.recordState = insuranceApp.recordState;
    resp.insuranceAppVersion = insuranceApp.insuranceAppVersion;
    resp.complete = insuranceApp.complete || isReviewSegment(segmentCode);
    resp.submittedDate = insuranceApp.submittedDate;
    resp.createdDate = insuranceApp.createdDate;
    resp.encryptedLastFourSSN = insuranceApp.insuranceAppEncryptedLastFourSSN;
    resp.lastUpdated = insuranceApp.lastUpdatedDate;

    if (insuranceApp.dataValues) {
        try {
            resp.dataValues = JSON.parse(insuranceApp.insuranceAppDataValues);
            insuranceApp.dataValues = resp.dataValues;
        }catch(err) {
            logger.exception('ERROR - buildResponseFromInsuranceApp failed to parse dataValuesJSON', err, {
                correlationId: corrId,
                errorMsg: err?.message,
                insuranceAppId: insuranceApp.insuranceAppId,
                progressJSON: insuranceApp.dataValues,
                errorCode: 'ERR_BUILD_RESPONSE_PARSE_FAILED',
            });
        }
    }

    if (sectionNum === null & segmentNum === null && segmentcode == null) {
        return resp;
    }

    if (insuranceApp.progress) {
        resp.progress = insuranceApp.progress;
    } else {
        try {
            resp.progress = JSON.parse(insuranceApp.progressJSON);
            insuranceApp.progress = resp.progress;
        } catch (err) {
            logger.exception('Error - buildResponseFromInsuranceApp failed to parse progressJSon', err,{
                correlationId: corrId,
                errorMsg: err?.message,
                insuranceAppId: insuranceApp.insuranceAppId,
                progressJSON: insuranceApp.progressJSON,
                errorCode: 'ERR_BUILD_RESPONSE_PARSE_FAILED',
            });
        }
    }

    // if Insurance Officer (read-only mode) copy the read-only current segment values to the regular current segment fields
    if (lisConsumer) {
        if (resp.progress.readOnlyCurrentSection != null) {
            resp.progress.currentSection = resp.progress.readOnlyCurrentSection;
        }
        if (resp.progress.readOnlyCurrentSegment != null) {
            resp.progress.currentSegment = resp.progress.readOnlyCurrentSegment;
        }
        if (resp.progress.readOnlyCurrentSegmentCode != null) {
            resp.progress.currentSegmentCode = resp.progress.readOnlyCurrentSegmentCode;
        }
        if (resp.progress.readOnlyCurrentProgItemCode != null) {
            resp.progress.currentProgItemCode = resp.progress.readOnlyCurrentProgItemCode;
        }
    }
    // hide the read-only current segment values from the client apps
    delete resp.progress.readOnlyCurrentSection;
    delete resp.progress.readOnlyCurrentSegment;
    delete resp.progress.readOnlyCurrentSegmentCode;
    delete resp.progress.readOnlyCurrentProgItemCode;

    // eslint-disable-next-line no-restricted-syntax
    for (const segment of insuranceApp.segments) {
        if (segment.segmentCode !== 'SEGMENT-INTERNAL') {
            const sectionMatch = sectionNum === segment.sectionNumber || sectionNum === O;
            const segmentMatch = (segmentNum == segment.segmentNumber || segmentNum === 0) && sectionMatch;
            const isMatch =
                (segmentCode !== null && (segmentCode === +*· Il segment.segmentCode ==-segmentCode)) ||
                (segmentCode === null && segmentMatch) ||
                (includeAllVisited && segment.visited);
            if (isMatch) {
                // make sure section and segment attributes of segment JSON are set
                segment.segmentJsonObj.sectionNumber = segment.sectionNumber;
                segment.segmentJsonObj.segmentNumber = segment.segmentNumber;

                // if segment is exact match for non-null section number and segment number passed,
                if (segment.sectionNumber === sectionNum & segment.segmentNumber ==-segmentNum) {
                    segment.segmentJsonObj.hidden = false; // make sure active/current segment is not identified as hidden
                    segment.segmentJsonObj.visited = true; // make sure active/current segment is identified as visited

                    // If we have exposition substitutions, replace exposition text of current segment with it.  Do this before any post-exposition replacements.
                    const expositionArray = segment.segmentJsonObj.exposition;
                    if (expositionArray != null) {
                        const simpleMap = new SimpleMap(dataFieldsMap);
                        // eslint-disable-next-line no-await-in-loop
                        await insuranceAppUtils.checkAndSubstituteExposition(
                            expositionArray,
                            simpleMap,
                            corrId,
                            insuranceApp.coreProduct.tenantId
                        ];
                    }
                }

                // If an expositions content is an empty string remove it here so we do not
                // render empty exposition components
                if (segment.segmentJsonObj?.exposition) {
                    segment.segmentJsonObj.exposition =segment.segmentJsonObj.exposition.filter((expo) => {
                        return expo.content !== '';
                    });
                }

                // create a map of the fieldGroups in the segment and process each one
                if (segment.segmentJsonObj.fieldGroups) {
                    segment.segmentJsonObj.fieldGroups.map((fieldGroup) => {
                        // create a map of the data fields in each fieldGroup, and process each one one
                        if (fieldGroup.dataFields != null) {
                            fieldGroup.dataFields.map((dataField) => {
                                const df = dataFieldsMap.get(dataField.fieldCode);
                                if (undefined !== df) {
                                    dataField.value = df.value;
                                }
                                return undefined;
                            });
                        }
                        return undefined;
                    });
                }

                delete segment.segmentJsonObj.progressTo; // don't include "progressTo" in what we send to CDX
                // loop through expositions and remove any substitutions so they won't be included in what we sent to CDX
                const exposArray = segment.segmentJsonObj.exposition;
                if (undefined !== exposArray && exposArray !== null) {
                    // eslint-disable-next-line no-restricted-syntax
                    for (const expo of exposArray) {
                        delete expo.substitutions;
                    }
                }
                resp.segments.push(segment.segmentJsonObj);
            }
        }
    }

    // filter out progress items with display: false
    const dispProgItems: ProgressItem[] = [];
    // eslint-disable-next-line no-restricted-syntax
    for (const progItem of resp.progress.progressItemList) {
        // if the progress item has displayRules, see if any field values match, to enable display
        if (undefined !== progItem.displayRules) {
            let doDisplayItem = false;
            // eslint-disable-next-line no-restricted-syntax
            for (const rule of progItem.displayRules) {
                // loop through each rule to see if the field listed has the value specified
                if (undefined !== rule.field) {
                    const fieldItem = dataFieldsMap.get(rule.field);
                    if (undefined I=- fieldItem) {
                        if (fieldItem.value =-- rule.value) {
                            // if field is defined and has a matching value, display this progress item
                            doDisplayItem = true;
                        }
                    }
                }
            }
            progItem.display = doDisplayItem;
        }
        // if the progress item display attribute is set, include it in the list
        if (progItem.display) {
            delete progItem.displayRules; // don't include display rules in response
            delete progItem.sectionNumber; // don't include the internal section number, used to determine if item is completed
            dispProgItems.push(progItem);
        }
    }
    resp.progress.progressItemList = dispProgItems;

    const currentSegment = resp.segments.find(
        (seg) => seg.sectionNumber === sectionNum && seg.segmentNumber === segmentNum
    ];

    if (currentSegment) {
        const requestContext: RequestContext = {
            corrId,
            insuranceApp,
            tenantId: getTenantIdFromJwt(),
            contractNumber: getContractNumberFromJwt(),
        } as unknown as RequestContext;
        await dynamicTemplateUpdater.update(requestContext, currentSegment, dataFieldsMap);
    }

    // append Externa | Application information to all responses
    addExternalAppInfo(corrId, resp, dataFieldsMap, insuranceApp, underwritingStatusChanged);
    addGoogleAnalyticsData(corrId, resp, dataFieldsMap, insuranceApp);
    resp.sessionId = insuranceApp.sessionToken;

    return resp;
};

export const addExternalAppBanners = (
    resp: AppNavigationResponse,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    insuranceApp: InsuranceApplication
"
    resp.externalApp.banners = [];
    const underwritingStatus =
        insuranceApp.externalUnderwritingStatus ??dataFieldsMap.get(dfi.LifeInsuranceAppUnderwritingStatus)?.value;
    const startAppUnderwritingClass = dataFieldsMap.get(dfi.StartAppUnderwritingClass)?.value;
    const underwritingClass =dataFieldsMap.get(dfi.LifeInsuranceAppApprovedUnderwritingClass)?.value;
    const tobaccoUse = dataFieldsMap.get(dfi.TobaccoUse)?.value;
    const isAgentApp = dataFieldsMap.get(dfi.ApplicationExperience)?.value === 'AA';
    const contentAuthoringMap = productConfigUtils.createMapOfSpecificationValuesForSection(
        insuranceApp.coreProductSpecificationJSON,
        'CONTENT-AUTHORING'
    ];
    const showUpcomingBday = dataFieldsMap.get(dfi.DisplayBannerUpcomingBirthday)?.value ==='true';
    const isTAWLProduct = productMatchesType(insuranceApp, productTypes.Life, productSubtypes.Whole);

    switch (resp.segment.segmentCode) {
        case 'SEGMENT-FINAL-RATE':
            if (underwritingStatus === 'Incomplete' || underwritingStatus === 'Pending') {
                resp.externalApp.banners.push({
                    type: 'alert',
                    title: contentAuthoringMap?.get('FINAL-RATE-APPROVAL-PENDING-BANNER-TITLE') ·'、
                    message: contentAuthoringMap?.get('FINAL-RATE-APPROVAL-PENDING-BANNER-BODY')?? *",
                    dismissable: true,
                });
            } else if (underwritingStatus === 'Approved') {
                // Rate doesn't change from initial quote to Fina | Rate segment, show banner
                if(
                    startAppUnderwritingClass.includes(underwritingClass) &&
                    ((!startAppUnderwritingClass.includes('Non-Tobacco') && tobaccoUse ==='true')Il
                        (startAppUnderwritingClass.includes('Non-Tobacco') && tobaccoUse ===`false')) `false'))
                ) {
                    resp.externalApp.banners.push({
                        type: 'success',
                        title: contentAuthoringMap?.get('FINAL-RATE-APPROVED-RATE-BANNER-TITLE') ?? **,
                        message: contentAuthoringMap?.get('FINAL-RATE-APPROVED-RATE-BANNER-BODY')??'",
                        dismissable: true,
                    });
                else if(
                    // When a user goes from a preferred rate to a standard or smoker rate thismessage shall appear
                    (startAppUnderwritingClass === 'Preferred Non-Tobacco' &&
                        (tobaccoUse === 'true' || underwritingClass === 'Standard')) ||
                    (startAppUnderwritingClass === 'Preferred Tobacco' && underwritingClass ==-'Standard')Il
                    (startAppUnderwritingClass === 'Standard Non-Tobacco' &&
                        tobaccoUse =-- 'true' &&
                        underwritingClass === 'Standard')
                ) {
                    resp.externalApp.banners.push({
                        type: 'success',
                        title: contentAuthoringMap? .get('FINAL-RATE-APPROVED-RATE-ADJUSTED-BANNER-TItLE') ?? *",
                        message: contentAuthoringMap?.get('FINAL-RATE-APPROVED-RATE-ADJUSTED-BANNER-BODY') ?? '',
                        dismissable: true,
                    });
                }
            }
            break;
        case 'SEGMENT-PAYMENT-DETAILS':
        case 'SEGMENT-PAYMENT-DETAILS-CC':
            if (showUpcomingBday) {
                resp.externalApp.banners.push({
                    type: 'alert',
                    title: contentAuthoringMap?.get('PAYMENT-DETAILS-UPCOMING-BDAY-BANNER-TITLE')??'",
                    message: contentAuthoringMap?.get('PAYMENT-DETAILS-UPCOMING-BDAY-BANNER-BODY')??'",
                    dismissable: true,
                });
            }
            if (isTAWLProduct && (underwritingStatus === 'Incomplete' || underwritingStatus ==='Pending')) {
                const title = isAgentApp
                    ? 'This policy is not yet approved'
                    : contentAuthoringMap?.get('PAYMENT-DETAILS-APPROVAL-PENDING-BANNER-TITLE');
                const message = isAgentApp
                    ? 'Payment will be drafted when the policy is approved.'
                    : contentAuthoringMap?.get('PAYMENT-DETAILS-APPROVAL-PENDING-BANNER-BODY');
                resp.externalApp.banners.push({
                    type: 'alert',
                    title: title ?? '',
                    message: message ?? '",
                    dismissable: true,
                });
            }
            break;
        default:
            break;
    }
};

```
<!-- CODESCAN_FILE_END -->

---

### 5. `InsuranceApp/src/utils/InsuranceAppIdentityMapper.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/InsuranceAppIdentityMapper.ts" type=".ts" size="3112" lines="72" chars="3112" startLine="1164" endLine="1239" -->
```ts
/* eslint-disable class-methods-use-this */
import type { ApiError, MicroserviceRequest } from 'cmfg-dlx-common';
import { logger } from 'cmfg-dlx-common';
import type { InsuranceAppDataValue } from '../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory } from '../models/DataFieldInventory.js';
import type { InsuranceApplication } from '../models/InsuranceApp.js';
import type { RequestContext } from './RequestContext.js';

class InsuranceAppIdentityMapper {
    public handleRequest = async (
        requestContext: RequestContext,
        req: MicroserviceRequest,
        dataFieldsMap: Map<string, InsuranceAppDataValue>
    ): Promise<void | ApiError[]> => {
        const { corrId, insuranceApp, additionalContext } = requestContext;
        const { tokenizedConsumerTaxId } = additionalContext ?? {};

        if (dataFieldsMap.get(dataFieldInventory.ApplicantFirstName) !== undefined) {
            insuranceApp.insuranceAppFirstName =dataFieldsMap.get(dataFieldInventory.ApplicantFirstName).value;
        }

        if (dataFieldsMap.get(dataFieldInventory.ApplicantLastName) !== undefined) {
            insuranceApp.insuranceAppLastName =dataFieldsMap.get(dataFieldInventory.ApplicantLastName).value;
        }

        const ssnDataField = dataFieldsMap.get(dataFieldInventory.ApplicantSSN);
        if (undefined === ssnDataField?.value || ssnDataField.value === null) {
            logger.debug('No SSN found', { correlationId: corrId });
        }

        if(
            req.query.hashedLastFourSSN !== null &&
            req.query.hashedLastFourSSN !== undefined &&
            insuranceApp.insuranceAppHashLastFourSSN !== req.query.hashedLastFourSSN
        ) {
            insuranceApp.insuranceAppHashLastFourSSN = req.query.hashedLastFourSSN as string;
        }

        if(
            req.query.encryptedLastFourSSN !== null &&
            req.query.encryptedLastFourSSN !== undefined &&
            insuranceApp.insuranceAppEncryptedLastFourSSN !== req.query.encryptedLastFourSSN
        ) {
            insuranceApp.insuranceAppEncryptedLastFourSSN = req.query.encryptedLastFourSSN as string;
        }

        const getEncryptedSsn = (): string | null => {
            if (tokenizedConsumerTaxId) {
                return tokenizedConsumerTaxId;
            }
            return (req.query.encryptedSSN as string | undefined) ?? null;
        };

        const encryptedSSN = getEncryptedSsn();
        if (encryptedSSN && insuranceApp.insuranceAppEncryptedSSN !== encryptedSSN) {
            insuranceApp.insuranceAppEncryptedSSN = encryptedSSN;
        }
    };

    // update the insurance application attributes from the data field map values
    public async setInsuranceAppNamesAndSSNFromDataValues(
        corrId: string,
        insuranceApp: InsuranceApplication,
        dataFieldsMap: Map<string, InsuranceAppDataValue>,
        req: MicroserviceRequest
    ) {
        this.handleRequest({ corrId, insuranceApp } as RequestContext, req, dataFieldsMap);
    }
}

export const insuranceAppIdentityMapper = new InsuranceAppIdentityMapper();

```
<!-- CODESCAN_FILE_END -->

---

### 6. `InsuranceApp/src/utils/InsuranceAppUtils.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/InsuranceAppUtils.ts" type=".ts" size="24978" lines="614" chars="24978" startLine="1245" endLine="1862" -->
```ts
/* eslint-disable class-methods-use-this, no-param-reassign */
import { logger } from 'cmfg-dlx-common';
import { Base64 } from 'js-base64';
import moment from 'moment';
import type { InsuranceAppDataValue } from '../models/components/InsuranceAppDataValue.js';
import type { Exposition } from '../models/components/Exposition.js';
import type { Progress } from '../models/components/Progress.js';
import type { ProgressItem } from '../models/components/ProgressItem.js';
import type { InsuranceApplication } from '../models/InsuranceApp.js';
import type { InsuranceSegment } from '../models/InsuranceSegment.js';
import type { InsuranceSegmentJsonObj } from '../models/InsuranceSegmentJsonObj.js';
import { dlxTenantApiClient } from './DIxTenantApiClient.js';
import { findInMap } from './MapUtils.js';
import type { CustomProgressRuleResult } from './progress/CustomProgressRuleResult.js';
import type { RequestContext } from './RequestContext.js';
import { SimpleMap } from './SimpleMap.js';
import {
    APP_STATE_STARTED,
    APP_STATE_IN_PROGRESS,
    APP_STATE_EXPIRED,
    APP_STATE_RATE_LIMIT_REACHED,
} from '../models/InsuranceAppStates.js';
import { dateUtils } from './DateUtils.js';
import { dataFieldInventory as dfi } from '../models/DataFieldInventory.js';

const configExpireTime = process.env.APP_EXPIRE_TIME_MINUTES;
export const APP_EXPIRE_TIME_MINUTES = configExpireTime ? +configExpireTime : 5;

// TODO: Transform this class into a list of constants instead of a class itself.
export class InsuranceAppUtils {
    /**
     * Runs through the 'ProgressItem[]' and updates the display value based on the "DisplayRule[]`
     * @param progressItems The `ProgressItem[]' to update
     * @param dataFieldsMap The map of current InsuranceAppDataValues
     */
    public static runDisplayRulesOnProgressItems = (
        progressItems: ProgressItem[],
        dataFieldsMap: Map<string, InsuranceAppDataValue>
    ): void =>{
        progressItems?.forEach((progItem) => {
            // No displayRules, leave display as is
            if ( !progItem.displayRules || progItem.displayRules.length === 0) {
                return;
            }

            // if at least 1 rule passes, display it
            progItem.display = progItem.displayRules.some((rule) => {
                // no field or data fields to lookup yet, then don't display
                if ( !rule.field || IdataFieldsMap) {
                    return false;
                }

                const fieldItem = dataFieldsMap.get(rule.field);
                return fieldItem ? fieldItem.value =-- rule.value : false;
            });
        });
    };

    public dataFieldIsSet = (fieldCode: string, dataFieldsMap: Map<string, InsuranceAppDataValue>): boolean => {
        if ( !dataFieldsMap.has(fieldCode)) {
            return false;
        }

        const dataValue = findInMap(dataFieldsMap, fieldCode);

        if (dataValue === null || dataValue === undefined) {
            return false;
        }

        if (dataValue.value =-- null || dataValue.value === undefined) {
            return false;
        }

        return `${dataValue.value}".trim() !== *`;
    };

    public getDataFieldValue = (fieldCode: string, dataFieldsMap: Map<string.InsuranceAppDataValue>): string => {
        if ( !dataFieldsMap?.has(fieldCode)) {
            return null;
        }

        const dataValue = dataFieldsMap.get(fieldCode);

        if (dataValue === null || dataValue === undefined) {
            return null;
        }

        return dataValue.value;
    };

    public setDataFieldValue = (
        dataFieldsMap: Map<string, InsuranceAppDataValue>,
        fieldCode: string,
        value: string
    ): void => {
        const df = dataFieldsMap.get(fieldCode);
        if (df) {
            df.value = value;
            return;
        }
        dataFieldsMap.set(fieldCode, {
            fieldCode,
            value,
        });
    };

    public getDataFieldValues = (
        dataFieldsMap: Map<string, InsuranceAppDataValue>,
        ...fieldCodes: string[]
    ): (string | undefined)[] => {
        return fieldcodes.map((fc) => this.getDataFieldValue(fc, dataFieldsMap));
    };

    public checkDatafieldChanged = (
        fieldCode: string,
        originalDataValues: Map<string, InsuranceAppDataValue>,
        dataValues: Map<string, InsuranceAppDataValue>
    ): boolean => {
        if (originalDataValues.has(fieldCode) && !dataValues.has(fieldCode)) {
            return true;
        }

        if ( !originalDataValues.has(fieldCode) && dataValues.has(fieldCode)) {
            return true;
        }

        const originalValue = originalDataValues.get(fieldCode);
        const newValue = dataValues.get(fieldCode);

        const originalValueSet: boolean = originalValue !== null && originalValue !== undefined;
        const newValueSet: boolean = newValue I=- null && newWalue !== undefined;

        return (originalValueSet ? originalValue.value : null) !== (neWValueSet ?newValue.value : null);
    };

    public isTrue = (fieldCode: string, dataValues: Map<string, InsuranceAppDataValue>): boolean =>{
        return this.checkSetValue(fieldCode, dataValues, 'true');
    };

    public isFalse = (fieldCode: string, dataValues: Map<string, InsuranceAppDataValue>): boolean =>{
        return this.checkSetValue(fieldCode, dataValues, 'false');
    };

    public getFirstSetDataValue = (fieldCodes: string[], dataValues: Map<string.InsuranceAppDataValue>): string => {
        const setField =- fieldcodes.find((fieldcode) => this.dataFieldIsSet(fieldcode, datavalues);

        if ( !setField) {
            return null;
        }

        return findInMap(dataValues, setField).value;
    );

    /**
     * This method assumes at most one of the provided fields was updated
     * and returns the field code associated with that updated field.
     * @param fieldCodes
     * @param latestDataValues
     * @param originalDataValues
     */
    public getLastUpdatedDataValue = (
        fieldCodes: string[],
        latestDataValues: Map<string, InsuranceAppDataValue>,
        originalDataValues: Map<string, InsuranceAppDataValue>
    ): string => {
        let updatedDataValue: string;
        // eslint-disable-next-line no-restricted-syntax
        for (const fieldCode of fieldCodes) {
            const [originalFieldValue] = this.getDataFieldValues(originalDataValues, fieldCode);
            const [latestFieldValue] = this.getDataFieldValues(latestDataValues, fieldCode);
            if (latestFieldValue !== originalFieldValue) {
                updatedDataValue = latestFieldValue;
                break;
            }
        }
        return updatedDataValue;
    };

    /**
     * This method sets the exposition for the segment and the fieldGroups
     * within the segment (exposition substitution)
     * @param corrId
     * @param segment
     * @param postExpoJson
     * @param dfMap
     * @param tenantId
     */
    public async setExpositionForSegment(
        corrId: string,
        segment: InsuranceSegmentJsonObj,
        dfMap: Map<string, InsuranceAppDataValue>,
        tenantId: string
    ) {
        const dataFieldsMap = new SimpleMap(dfMap);

        // If we have exposition substitutions, replace exposition text of current segment withit.  Do this before any post-exposition replacements.
        await this.checkAndSubstituteExposition(segment.exposition, dataFieldsMap, corrId, tenantId);

        // If an expositions content is an empty string remove it here so we do not
        // render empty exposition components
        if (segment.exposition) {
            segment.exposition = segment.exposition.filter((expo) => {
                return expo.content !== '';
            });
        }

        delete segment.progressTo; // don't include "progressTo" in what we send to CDX
        // loop through expositions and remove any substitutions so they won't be included in what we sent to CDX
        const exposArray = segment.exposition;
        if (undefined !== exposArray && exposArray !== null) {
            // eslint-disable-next-line no-restricted-syntax
            for (const expo of exposArray) {
                delete expo.substitutions;
            }
        }

        if (IArray.isArray(segment.fieldGroups)) {
            return;
        }

        // substitute exposition for fieldGroups within the segment
        await Promise.all(
            segment.fieldGroups.map(async (fieldGroup) => {
                await this.checkAndSubstituteExposition(fieldGroup.exposition, dataFieldsMap.corrId, tenantId);

                // If an expositions content is an empty string remove it here so we do not
                // render empty exposition components
                if (fieldGroup.exposition) {
                    fieldGroup.exposition = fieldGroup.exposition.filter(expo) => {
                        return expo.content !-- *';
                    });
                }

                // loop through expositions and remove any substitutions so they won't be included in what we send back
                const exposArray = fieldGroup.exposition;
                if (undefined !== exposArray && exposArray !== null) {
                    // eslint-disable-next-line no-restricted-syntax
                    for (const expo of exposArray) {
                        delete expo.substitutions;
                    }
                }
            })
        );
    }

    public setDataFieldsInResponseSegment(
        corrId: string,
        segment: InsuranceSegmentJsonObj,
        dfMap: Map<string, InsuranceAppDataValue>
    ) {
        const dataFieldsMap = new SimpleMap(dfMap);

        if (!segment.fieldGroups) {
            return;
        }

        segment.fieldGroups.map((fieldGroup) => {
            // create a map of the datafields in each fieldGroup, and process each one
            if (fieldGroup.dataFields I= null) {
                fieldGroup.dataFields.forEach((dataField) => {
                    if(
                        dataField === null ||
                        dataField === undefined ||
                        dataField.fieldCode === null ||
                        dataField.fieldCode =-- undefined
                    ) {
                        return;
                    }
                    const df = dataFieldsMap.find(dataField.fieldCode);
                    if (undefined !== df) {
                        dataField.value = df.value;
                    }
                });
            }
            return undefined; // used for linting
        ));
    }

    public filterDisplayProgressItems(responseProgress: Progress, dataFieldsMap: Map<string, InsuranceAppDataValue>) {
        if ( !responseProgress?.progressItemList) {
            return;
        }

        // rule the DisplayRules to update the display value
        InsuranceAppUtils.runDisplayRulesOnProgressItems(responseProgress.progressItemList, dataFieldsMap);

        // now filter out only the ones we are displaying
        responseprogress.progressItemList = responseProgress.progressItemList.filter(progItem) "
            if (progItem.display) {
                delete progItem.displayRules; // don't include display rules in response
                return true;
            }

            return false;
        });
    }

    public customRuleResultsToString = (map: Map<string, CustomProgressRuleResult> | undefined): string => {
        if ( !map) {
            return Base64.encode('[1');
        }

        const entries = Array.from(map.entries());
        const entriesFormatted = entries.map((entry) => {
            return [
                entry[0],
                {
                    resultkey: entry[1].resultkey.
                    matched: entry[1].matched,
                    associatedDataValues: Array.from(entry[1].associatedDataValues.entries()),
                },
            ];
        });

        return Base64.encode(JSON.stringify(entriesFormatted);
    };

    public customRuleResultsFromString = (base64: string): Map<string, CustomProgressRuleResult> => {
        if ( !base64) {
            return new Map<string, CustomProgressRuleResult>();
        }

        const entries = JSON.parse(Base64.decode(base64);
        const entriesFormatted = entries.map((entry) => {
            const key: string = entry[0];
            const unpackedResult = entry[1];

            const result = {
                resultkey: unpackedResult.resultKkey,
                matched: unpackedResult.matched,
                associatedDataValues: new Map<string, string> (unpackedResult.associatedDataValues),
            } as CustomProgressRuleResult;

            return [key, result];
        });

        return new Map<string, CustomProgressRuleResult>(entriesFormatted);
    };

    public isReviewSegment(segmentCode: string) {
        const submitSegments: string[] = ['SEGMENT-REVIEW-AND-SUBMIT', 'SEGMENT-VOICE-SIGNATURE'];
        if (segmentCode I= null) {
            return submitSegments.some((submitSegment) => segmentcode.startsWith(submitsegment);
        }
        return false;
    }

    public getCurrentSegment = (insuranceApp: InsuranceApplication, requestBody: any): InsuranceSegment => {
        if (insuranceApp.segments === null || insuranceApp.segments === undefined) {
            return null;
        }

        if (requestBody === null || requestBody === undefined) {
            return null;
        }

        const sectionNumber: number = requestBody.currentSection;
        const segmentNumber: number = requestBody.currentSegment;

        if(
            sectionNumber === null ||
            sectionNumber === undefined ||
            segmentNumber === null ||
            segmentNumber === undefined
        ) {
            return null;
        }

        return insuranceApp.segments.find(
            (segment) => segment.sectionNumber === sectionNumber && segment.segmentNumber ==-segmentNumber
        );
    };

    public logContext = (requestContext: RequestContext): any => {
        if ( !requestContext) {
            return {};
        }
        const insuranceAppId = requestContext.insuranceApp ?requestContext.insuranceApp.insuranceAppId : '';
        return {
            corrId: requestContext.corrId,
            insuranceAppId,
        };
    };

    public evaluateInsuranceFormRule = async (
        rule: any,
        fieldValue: string,
        corrId: string,
        dataFieldsMap: Map<string, InsuranceAppDataValue>,
        tenantId?: string
    "
        switch (rule.evaluate) {
            case 'isTextMessagingEnabled':
                return this.isTextMessagingEnabled(corrId, tenantId);
            default:
                logger.error('ERROR - Unexpected "evaluate" attribute on rule', {
                    correlationId: corrId,
                    rule: JSON.stringify(rule),
                    fieldValue,
                });
                return undefined;
        }
    };

    public async isTextMessagingEnabled(corrId: string, tenantId: string): Promise<string> {
        const tenant = await dlxTenantApiClient.getTenant(corrId, tenantId);
        return tenant.isTextMessagingEnabled ? 'true' : 'false';
    }

    public getUniqueStateTransitionCode(startState: string, finalState: string): string {
        return `${startstate.toupperCase())-->${finalstate.touppercase(}`;
    }

    public makeSubmittedDate = (): string => {
        return moment(new Date().format('YYY-MM-DD HH:mm:ss');
    };

    private checksetValue =(
        fieldCode: string,
        dataValues: Map<string, InsuranceAppDataValue>,
        result: string
    ): boolean =>{
        const currentlySet: boolean =
            dataValues.has(fieldCode) && dataValues.get(fieldCode) !== null && dataValues.get(fieldCode) !== undefined;

        if ( !currentlySet) {
            return result === null || result === undefined;
        }

        return dataValues.get(fieldCode).value === result;
    };

    public async checkAndSubstituteExposition(
        expositionArray: Exposition[],
        dataFieldsMap: SimpleMap<InsuranceAppDataValue>,
        corrId: string,
        tenantId: string
    ): Promise<void> {
        if (undefined !== expositionArray & expositionArray != null) {
            // eslint-disable-next-line no-restricted-syntax
            for (const expo of expositionArray) {
                if (undefined !== expo.substitutions) {
                    // Use the first substitution that passes all its rules
                    // eslint-disable-next-line no-restricted-syntax
                    for (const subst of expo.substitutions) {
                        // loop through rules, if any fail, skip this substitution
                        if (undefined I=- subst.rules) {
                            let passed = true;
                            // eslint-disable-next-line no-restricted-syntax
                            for (const rule of subst.rules) {
                                if (rule === undefined || rule === null) ({
                                    // eslint-disable-next-line no-continue
                                    continue;
                                }
                                if (rule.field !== null && undefined !== rule.field && dataFieldsMap !== null) {
                                    // if data field value != rule.value, skip expo
                                    const item = dataFieldsMap.find(rule.field);
                                    if (rule.evaluate && item.value !== undefined && item !=-undefined) {
                                        // eslint-disable-next-line no-await-in-loop
                                        const result = await this.evaluateInsuranceFormRule(
                                            rule,
                                            item.value.
                                            corrId,
                                            dataFieldsMap,
                                            tenantId
                                        );
                                        if (result === undefined) {
                                            passed = false;
                                            break;
                                        }
                                        if (result !== rule.value) {
                                            passed = false;
                                            logger.debug(
                                                `insurance app ${rule.field}, evaluate ${rule.evaluate} != ${rule.value}, set to ${item.value}, skip substitution: ${expo.content}`,
                                                { correlationId: corrId }
                                            );
                                            break;
                                        }
                                    } else if (undefined === item) {
                                        // value not set in insurance app, so rule fails
                                        passed = false;
                                        logger.debug(
                                            `insurance app ${rule.field} not set, skip substitution: ${expo.content}`,
                                            {
                                                correlationId: corrId,
                                            }
                                        );
                                        break;
                                    } else if (item.value I=- rule.value) {
                                        // value set in insurance app != rule value, so fail
                                        passed = false;
                                        logger.debug(
                                            `insurance app ${rule.field} != ${rule.value}, set to ${item.value}, skip postExpo: ${expo.content}`,
                                            {
                                                correlationId: corrId,
                                            }
                                        );
                                        break;
                                    }
                                else{
                                    logger.error(
                                        'ERROR - dataFieldsMap is null or substitution rule missing "field" attribute',
                                        {
                                            correlationId: corrId,
                                            substitutionRule: subst,
                                        }
                                    );
                                }
                            }
                            // if all rules passed, make the substitution and we"re done with this exposition.
                            if (passed) {
                                expo.content = subst.substitution;
                                logger.debug(`we passed all the rules, so make the substitution: ${expo.content}`, {
                                    correlationId: corrId,
                                });
                                break;
                            }
                        else(
                            // no rules, so something is wrong.  Substitutions must have rules.
                            logger.debug(
                                `no rules, so something is wrong and we do not make the substitution: ${expo.content}`,
                                {
                                    correlationId: corrId,
                                }
                            );
                        }
                    }
                else {
                    logger.debug(`no content substitutions, using unaltered content: ${expo.content}`, {
                        correlationId: corrId,
                    });
                }
            }
        }
    }

    public isAppExpired = (insuranceApp: InsuranceApplication): boolean => {
        const { recordState: rs } = insuranceApp;
        if (rs === APP_STATE_EXPIRED) {
            return true;
        }
        return(
            (rs === APP_STATE_STARTED || rs === APP_STATE_IN_PROGRESS || rs ===APP_STATE_RATE_LIMIT_REACHED) &&
            dateUtils.isAppUpdateExpired(insuranceApp, APP_EXPIRE_TIME_MINUTES)
        );
    };

    public urlWithHttps(url: string | undefined, defaultUrl: string | undefined = undefined): string | undefined {
        let uriStr = url || defaultUrl;
        if (undefined !== urlStr && urlStr !== null && urlStr.length >= 0) {
            if (!uriStr?.startsWith('http')) {
                ur1Str = `https;//${ur1Str}`;
            }
            return ur1Str;
        }
        return undefined;
    }

    public getUnderwritingClass(dataValues: Map<string, InsuranceAppDataValue>): string {
        let underwritingClass =
            dataValues.get(dfi.LifeInsuranceAppApprovedUnderwritingClass)?.value ??
            dataValues.get(dfi.StartAppUnderwritingClass)?.value ??
            undefined;
        if ( !underwritingclass) {
            underwritingClass = this.determineDefaultUnderwritingClass(
                dataValues.get(dfi.LifeInsuranceProductCode)?.value ?? '',
                dataValues.get(dfi.TobaccoUse)?.value ?? *.
            );
        }
        return underwritingClass;
    }

    public determineDefaultUnderwritingClass(productCode: string, tobaccoUse: string): string {
        let normalizedTobaccoUse: boolean;
        let underwritingClass: string;
        switch (tobaccoUse?.toString()) {
            case 'true':
                normalizedTobaccoUse = true;
                break;
            case 'false':
                normalizedTobaccoUse = false;
                break;
            default:
                normalizedTobaccoUse = false;
        }
        if (normalizedTobaccoUse) {
            switch (productCode?.toString()) {
                case '2024 MSIWLALB':
                    underwritingClass = 'Preferred Tobacco';
                    break;
                case '2017 SITERM80 B2':
                    underwritingClass = 'Standard Tobacco';
                    break;
                default:
                    underwritingClass = 'Standard';
            }
        else(
            switch (productCode?.toString()) {
                case '2024 MSIWLALB':
                    underwritingClass = 'Preferred Non-Tobacco';
                    break;
                case '2017 SITERM80 B2':
                    underwritingClass = 'Standard Non-Tobacco';
                    break;
                default:
                    underwritingClass = 'Standard';
            }
        }
        return underwritingClass;
    }
}

export const insuranceAppUtils = new InsuranceAppUtils();

```
<!-- CODESCAN_FILE_END -->

---

### 7. `InsuranceApp/src/utils/InsuranceProviderAdapterApiClient.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/InsuranceProviderAdapterApiClient.ts" type=".ts" size="168772" lines="3523" chars="168772" startLine="1868" endLine="5394" -->
```ts
/* eslint-disable no-param-reassign, class-methods-use-this */
import type { IFicusLoggerMetadata } from 'cmfg-dlx-common';
import { ApiError, logger } from 'cmfg-dlx-common';
import type { AxiosResponse } from 'axios';
import axios from 'axios';
import moment from 'moment';
import { StartVoiceSessionResponse } from '../models/voice/StartVoiceSessionResponse.js';
import { StartVoiceSessionRequest } from '../models/voice/StartVoiceSessionRequest.js';
import { GetVoiceSessionResponse } from '../models/voice/GetVoiceSessionResponse.js';
import { VoiceVendorstatusReturn } from '../models/voice/GetVoicevendorsStatusResponse.js';
import { VoiceSessionEventType } from '../models/voice/UpdateVoiceSessionCallbackRequest.js';
import type { LogData } from '../models/LogData.js';
import microserviceFetch from './MicroserviceFetch.js';
import { InsuranceAppDataValue } from '../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from '../models/DataFieldInventory.js';
import type { InsuranceApplication } from '../models/InsuranceApp.js';
import { dlxEncryptionApiClient } from './DlxEncryptionApiClient.js';
import { dlxTenantApiClient } from './DIxTenantApiClient.js';
import { AppResult, appResultCode, bannerType, InputFieldError } from '../models/AppResult.js';
import type { CasUpdateResult } from '../models/CasUpdateResult.js';
import { insuranceAppService } from '../services/InsuranceAppService.js';
import { insuranceAppUtils } from './InsuranceAppUtils.js';
import * as riderUtils from './riders/RiderUtils.js';
import { formatPhoneNumber } from './Formatters.js';
import { AppExperience } from '../models/AppExperience.js';
import { isMockIpaEnabled } from './Constants.js';
import { isTermLifeAaRawQuestions } from './TermLifeAAHealthQuestions.js';

interface IApiErrorWithStatus extends ApiError {
    status?: number;
}

class InsuranceProviderAdapterApiClient {
    private readonly MAX_EXISTING_POLICIES = 2;

    private readonly MAX_WYOMING_SURRENDER_POLICIES = 3;

    private readonly MAX_NAIC_REPLACEMENT_POLICIES = 5;

    private readonly MAX_NON_NAIC_REPLACEMENT_POLICIES = 5;

    private readonly NAIC_STATES = [
        `)(` ,
        `)[` ,
        'AZ'.
        `)(` ,
        -co'、
        `()` ,
        'HI',
        'IA'.
        *KY",
        'LA',
        'ME',
        'MD',
        'MS',
        'MO',
        'MT',
        'NE'.
        *NH'、
        'Z'、
        *NM'.
        'NC',
        'OH',
        'OR'.
        `([` ,
        -sc'、
        'SD',
        'tx',
        'UT',
        'Vt'.
        *VA'.
        "ww",
        `([` ,
    ];

    private readonly NON_NAIC_STATES = [
        'CA'.
        `)}` ,
        `((` ,
        'GA',
        'ID'.
        `[(` ,
        'IN'.
        `[(` ,
        'MA',
        'MI',
        'MN',
        -z<'、
        'OK',
        'PA',
        'tn',
        'WA',
        "w"、
    ];

    public generateQuote = async (corrId: string, quoteParams: any): Promise<any> => {
        const pResponse = await this.post(corrId, '/v1/life/generate-quote', JSON.stringify(quoteParams));
        // logger.debug("Life Quote Response", { correlationId: corrId, response: pResponse,...logData }):
        return pResponse?.payload;
    };

    public getHealthQuestions = async (corrId: string, productCode: string, state: string): Promise<any> => {
        const endPoint = `/v1/life/health-questions?productCode=${encodeURIComponent(productCode?.trim()}&state=${state}`;
        logger.info('getHealthQuestions', { correlationId: corrId, productCode, state, endPoint});});
        const pResponse = await this.get(corrId, endPoint);
        logger.info('v1/life/health-questions Response', { correlationId: corrId, response: pResponse });
        return pResponse;
    };

    public getRawHealthQuestions = async (corrId: string, productCode: string, state: string): Promise<any> => {
        const endPoint =
            /v1/life/health-questions-raw?productCode=${encodeURIComponent(productCode?.trim())' +
            &state=$(state)&additionalcoverage=false'';
        logger.info('getRawHealthquestions', { correlationId: corrId, productCode, state, endPoint });
        const pResponse = await this.get(corrId, endPoint);
        logger.info('v1/life/health-questions-raw Response', { correlationId: corrId, response: pResponse });
        return pResponse;
    };

    public getMetaData = async (corrId: string, partnerCode: string): Promise<any> => {
        const endPoint = `/v1/partner/metadata/${partnerCode}`;
        logger.info('getMetaData', { correlationId: corrId, partnerCode, endPoint });
        const pResponse = await this.get(corrId, endPoint);
        logger.info('v1/partner/metadata Response', { correlationId: corrId, response: pResponse });
        return pResponse;
    };

    public createApp = async (
        insuranceApp: InsuranceApplication,
        dataValues: Map<string, InsuranceAppDataValue>,
        corrId: string,
        logData: LogData = {}
    ): Promise<ApiError | undefined> => {
        let sexAtBirth = dataValues.get(dfi.Gender).value;
        if (undefined !== sexAtBirth && sexAtBirth.length > 0) {
            const firstchar = sexAtBirth.toLocaleuppercCase()[0];
            if (firstChar === 'F") {
                sexAtBirth = 'Female';
            )
            if (firstChar =-- 'M') {
                sexAtBirth = 'Male';
            }
        }

        const genDocs = dataValues.get(dfi.CreateDocuments)?.value ?? 'true';
        const reqBody = {
            serviceProvider: dataValues.get(dfi.LifeInsuranceServiceProvider)?.value,
            productCode: dataValues.get(dfi.LifeInsuranceProductCode)?.value,
            contractNumber: dataValues.get(dfi.ReferercContractNumber)?.value,
            coverageAmount: dataValues.get(dfi.LifeInsuranceProductCoverage)?.value.
            channel:
                dataValues.get(dfi.ApplicationExperience)?.value ==-AppExperience.AGENT_ASSISTED ? 'Phone' : 'Web',
            externalTrackingId: dataValues.get(dfi.StartAppExternalTrackingId)?.value,
            insured: {
                address: {
                    stateAbbr: dataValues.get(dfi.ApplicantCurrentAddressState)?.value,
                    zipCode: dataValues.get(dfi.ApplicantCurrentAddressZipCode)?.value,
                },
                sexAtBirth: dataValues.get(dfi.Gender)?.value.
                dateOfBirth: dataValues.get(dfi.DateOfBirth)?.value,
                tobaccoUse: dataValues.get(dfi.TobaccoUse)?.value,
            },
            createDocuments: genDocs !== 'false',
        } as any;

        const riders = riderUtils.extractRiders(dataValues).map((rider) => {
            return {
                name: rider.name,
                productCode: rider.productCode,
                coverage: rider.coverage,
                selected: rider.selected,
            };
        });
        if (riders.length > 0) {
            reqBody.riders = riders;
        }

        // include any other info already in application data fields
        const dvAgentId = dataValues.get(dfi.StartAppAgentId);
        const appExperience = dataValues.get(dfi.ApplicationExperience)?.value;
        if (appExperience === AppExperience.AGENT_ASSISTED && undefined !== dvAgentId) {
            reqBody.agent = { agentId: dvAgentId.value };
        }
        // (Does CASv2 support offer agent?)
        // const dvOfferAgentId = dataValues.get(dfi.StartAppOfferAgentId);
        // if (undefined !== dvOfferAgentId) { reqBody.offerAgentId = dvOfferAgentId.value };
        const dvExtTrackId = dataValues.get(dfi.StartAppExternalTrackingId);
        if (undefined !== dvExtTrackId) {
            reqBody.externalTrackingId = dvExtTrackId.value;
        }
        const dvChannel = dataValues.get(dfi.StartAppChannel);
        if (undefined !== dvChannel) {
            reqBody.channel = dvChannel.value;
            logger.info('Life App Create - Channe | Update', { correlationId: corrId, channel: dvChannel.value });
        }
        // logger.debug("IPA Request Body w/ additional fields", { correlationId: corrId, request: reqBody, ...logData });

        // if we have an IP Address of the user, send it to CAS
        if (insuranceApp.ipAddress) {
            reqBody.ipAddress = insuranceApp.ipAddress;
        }

        // These fields do not appear to actually be specified in CASv1 call to start an application, and may just exist in the database
        // const dvBestTimeToCall = dataValues.get(dfi.StartAppBestTimeToCall);
        // if (undefined !== dvBestTimeToCall) { reqBody.bestTimeToCall =dvBestTimeToCall.value }: I/ Morning, Afternoon, Evening, AM, PM
        // const dvUnderwritingClass = dataValues.get(dfi.StartAppUnderwritingClass);
        I if (undefined !== dvUnderwritingclass) { reqBody.underwritingclass =dvUnderwritingClass.value }; // Standard, StandardTobacco, StandardNonTobacco
        const underwritingClass = dataValues.get(dfi.StartAppUnderwritingClass)?.value;
        if (undefined !== underwritingClass) {
            reqBody.underwritingClass = underwritingClass;
        }
        // const dvAppSource = dataValues.get(dfi.StartAppApplicationSource);
        // if (undefined I=- dvAppSource) { reqBody.appSource = dvAppSource.value };
        // const dvAgentSite = dataValues.get(dfi.StartAppAgentSite);
        // if (undefined I=- dvAgentSite) { reqBody.agentSite = dvAgentSite.value };
        // const dvMarketingSequenceNumber =dataValues.get(dfi.StartAppMarketingSequenceNumber):
        // if (undefined != dvMarketingsequenceNumber) ( reqBody.marketingsSequenceNumber =dvMarketingsequenceNumber.value :
        // const dvReplacementIndicator = dataValues.get(dfi.StartAppReplacementIndicator);
        // if (undefined !== dvReplacementIndicator) { reqBody.replacementIndicator =dvReplacementIndicator.value };
        // logger.debug("IPA Request Body w/ extra", { correlationId: corrId, request: reqBody....logData ):

        // add Credit Union fields if they were specified
        const creditUnion: any = {};
        const dvCreditUnionContract = dataValues.get(dfi.StartAppCUContractNumber);
        if (undefined I=- dvCreditUnionContract) {
            creditunion.contractNumber = dvcreditunioncContract.value;
        }
        const dvCreditUnionOrgNum = dataValues.get(dfi.StartAppCUOrgNumber);
        if (undefined !== dvCreditUnionOrgNum) {
            creditUnion.organizationNumber = dvCreditUnionOrgNum.value;
        }
        if (undefined !== creditUnion.contractNumber) {
            reqBody.creditUnion = creditUnion;
        } 1/ stick CU data, if provided, in Partner
        // logger.debug("IPA Request Body w/ CU", { correlationId: corrId, request: reqBody,...logData ):

        // add Partner fields if they were specified
        const partner: any = {};
        const dvPartnerCode = dataValues.get(dfi.StartAppPartnerCode);
        if (undefined !== dvPartnerCode) {
            partner.partnerCode = dvPartnerCode.value;
        }
        const dvPartnerContract = dataValues.get(dfi.StartAppPartnerContractNumber);
        if (undefined !== dvPartnerContract) {
            partner.contractNumber = dvPartnerContract.value;
        }
        const dvPartnerOrgNum = dataValues.get(dfi.StartAppPartnerOrgNumber);
        if (undefined !== dvPartnerOrgNum) {
            partner.organizationNumber = dvPartnerOrgNum.value;
        }

        if (undefined !== partner.contractNumber || undefined !== partner.partnerCode) {
            reqBody.partner = partner;
        }
        // logger.debug("IPA Request Body w/ Partner", { correlationId: corrId, request: reqBody, ...logData }):

        logger.info(`Channel at send time: ${reqBody.channel}`, { correlationId: corrId });
        const pResponse = await this.post(corrId, '/v1/life/applications', JSON.stringify(reqBody);
        logger.info('Life App Response', { correlationId: corrId, response: pResponse, ...logData });

        // handle any validation errors returned from Life systems or IPA by throwing an error
        if (pResponse.result?.code !== 0) {
            logger.warn('WARN - Create Life App - Error', { correlationId: corrId, response: pResponse, ...logData });
            if (this.checkLifeSystemsTimeout(pResponse)) {
                return this.respondLifeSystemsTimeout().apiError;
            }
            if (this.checkLifeSystemsConflict(pResponse)) {
                return this.respondLifeSystemsConflict().apiError;
            }
            return new ApiError('ERR_INVALID_DATA', this.buildErrorMsg(pResponse));
        }

        this.extractExternalAppInfo(pResponse, insuranceApp, dataValues, corrId);

        return undefined;
    };

    public abandonApp = async (
        insuranceApp: InsuranceApplication,
        dataValues: Map<string, InsuranceAppDataValue>,
        corrId: string,
        logData: LogData = {}
    ): Promise<void> => {
        logger.info('Life App Abandon Request', {
            correlationId: corrId,
            extAppId: insuranceApp.externalAppId,
            ...logData,
        });
        const reqBody = {
            partnerCode: '',
        } as any;
        const dvPartnerCode = dataValues.get(dfi.StartAppPartnerCode);
        if (undefined !== dvPartnerCode) {
            reqBody.partnerCode = dvPartnerCode.value;
        }
        const pResponse = await this.post(
            corrId,
            `/v1/life/abandon-application/${insuranceApp.externalAppId}`,
            JSON.stringify(reqBody)
        );
        if (pResponse.result?.code !== 0) {
            logger.warn('WARN - Life App Abandon - Error', {
                correlationId: corrId,
                extAppId: insuranceApp.externalAppId,
                response: pResponse,
                ...logData,
            });
        }
    };

    // returns

    //   appResultCode: Numeric app result code (0 = update success, but need to parse app statuses)
    //   updateQuote: True if need to update quote for app
    //   appResult: Optional appResult structure if CAS returned Bad Data response
    //   apiError: Optional apiError for Bad Data response error array

    public updateBeneficiaries = async (
        insuranceApp: InsuranceApplication,
        dataValues: Map<string, InsuranceAppDataValue>,
        corrId: string,
        logData: LogData = {}
    ): Promise<CasUpdateResult> => {
        const reqBody = {
            beneficiaries: [],
        } as any;

        // if we have an IP Address of the user, send it to CAS
        if (insuranceApp.ipAddress) {
            reqBody.ipAddress = insuranceApp.ipAddress;
        }

        for (let i=0; i<4; i++) {
            let type = this.nonEmptyValue(dataValues, `FIELD-BENEFICIARY-TYPE-${i}`);
            if (type === undefined) {
                type = 'PERSON';
            }
            let designation = this.nonEmptyValue(dataValues, `FIELD-BENEFICIARY-DESIGNATION-${i}`);
            if (designation === undefined) {
                designation = 'PRIMARY';
            }

            let relationship = this.nonEmptyValue(dataValues, `FIELD-BENEFICIARY-RELATIONSHIP-${type}-${i}`);
            if (relationship === undefined) {
                relationship = this.nonEmptyValue(dataValues, `FIELD-BENEFICIARY-RELATIONSHIP-${i}`);
            }
            let beneficiary: any = null;
            const firstName = this.nonEmptyValue(dataValues, `FIELD-BENEFICIARY-FIRST-NAME-${i}`);
            const lastName = this.nonEmptyValue(dataValues, `FIELD-BENEFICIARY-LAST-NAME-${i}`);

            if (type === 'PERSON') {
                if (relationship && firstName && lastName) {
                    beneficiary = {
                        name: {
                            firstName,
                            middleName: this.nonEmptyValue(dataValues, `FIELD-BENEFICIARY-MIDDLE-NAME-${i}`),
                            lastName,
                            suffix: this.nonEmptyValue(dataValues, `FIELD-BENEFICIARY-SUFFIX-${i}`),
                        },
                        relationship,
                        type,
                        designation,
                        num: i,
                    };
                }
            } else if (type === 'ESTATE') {
                if (relationship) {
                    beneficiary = {
                        relationship,
                        type,
                        designation,
                        num: i,
                    };
                }
            } else if (type === 'TRUST') {
                const orgName = this.nonEmptyValue(dataValues, `FIELD-BENEFICIARY-TRUST-NAME-${i}`);
                if (orgName) {
                    beneficiary = {
                        orgName,
                        relationship,
                        type,
                        designation,
                        num: i,
                    };
                }
            } else if (type === 'ORGANIZATION') {
                const orgName = this.nonEmptyValue(dataValues, `FIELD-BENEFICIARY-ORGANIZATION-NAME-${i}`);
                const address1 = this.nonEmptyValue(dataValues, `FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-LINE1-${i}`);
                const address2 = this.nonEmptyValue(dataValues, `FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-LINE2-${i}`);
                const city = this.nonEmptyvValue(dataValues, `FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-CITY-${i}`);
                const stateAbbr = this.nonEmptyValue(dataValues, `FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-STATE-${i}`);
                const zipCode = this.nonEmptyValue(
                    dataValues,
                    `FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-ZIP-CODE-${i}`
                );
                if (relationship && orgName) {
                    beneficiary = {
                        orgName,
                        relationship,
                        type,
                        designation,
                        address: {
                            address1,
                            address2,
                            city,
                            stateAbbr,
                            zipCode,
                        },
                        num: i,
                    };
                }
            else{
                logger.debug('Fallback to Person relationship', {
                    correlationId: corrId,
                    firstName,
                    lastName,
                    relationship,
                    type,
                    designation,
                    ...logData,
                });
                if (relationship && firstName && lastName) {
                    beneficiary = {
                        name: {
                            firstName,
                            middleName: this.nonEmptyValue(dataValues, `FIELD-BENEFICIARY-MIDDLE-NAME-${i}`),
                            lastName,
                            suffix: this.nonEmptyValue(dataValues, `FIELD-BENEFICIARY-SUFFIX-${i}`),
                        },
                        relationship,
                        type,
                        designation,
                        num: i,
                    };
                }
            }

            if (beneficiary) {
                reqBody.beneficiaries.push(beneficiary);
            }
        }

        const primaries = reqBody.beneficiaries.filter((b: any) => (b.designation ??*").toLowerCase() === 'primary');
        const contingents = reqBody.beneficiaries.filter(
            (b: any) => (b.designation ?? *").toLowerCase() === 'contingent'
        );
        const contingentLength = contingents.length;
        const primaryLength = primaries.length;

        this.assignAllocations(primaries, primaryLength);

        if (contingents.length > 0) {
            this.assignAllocations(contingents, contingentLength);
        }

        ^*
         * Let's check for multiple estates before we make the call to CAS.
         * We'll check afterwards just in case, but this should stop the traffic in
         * the first place.
         */
        if (reqBody.beneficiaries.filter((b: any) => (b.type ?? ').toLowercase() ==='estate').length > 1) {
            return this.errorForMultipleEstates(reqBody.beneficiaries, 'More than one estate was provided', {
                correlationId: corrId,
                ...logData,
            });
        }

        logger.info('Life App Update Beneficiaries Request', {
            correlationId: corrId,
            body: reqBody,
            extAppId: insuranceApp.externalAppId,
            ...logData,
        });
        const pResponse = await this.put(
            corrId,
            `/v1/life/applications/${insuranceApp.externalAppId}`,
            JSON.stringify(reqBody)
        );
        logger.info('Life App Update Beneficiaries Response', {
            correlationId: corrId,
            response: pResponse,
            ...logData,
        });

        // handle any validation errors returned from Life systems or IPA by throwing an error
        if (pResponse.result?.code !== 0) {
            const appResult = new AppResult(appResultCode.RC_BAD_DATA, 'Update Beneficiaries Error');
            const errMsgStr = this.buildErrorMsg(pResponse);

            if (this.checkErrorsForContents(pResponse, 'MoreThanOneEstate')) {
                return this.errorForMultipleEstates(reqBody.beneficiaries, errMsgStr, {
                    correlationId: corrId,
                    response: pResponse,
                    ...logData,
                });
            }
            logger.warn('WARN - Life App Update Beneficiaries - Error', {
                correlationId: corrId,
                response: pResponse,
                ...logData,
            });
            if (this.checkLifeSystemsTimeout(pResponse)) {
                return this.respondLifeSystemsTimeout();
            }
            if (this.checkLifeSystemsConflict(pResponse)) {
                return this.respondLifeSystemsConflict();
            }
            appResult.setBanner(bannerType.ERROR, false, 'Bad Data', errMsgStr);

            return {
                appResultCode: appResultCode.RC_BAD_DATA,
                updateQuote: false,
                appResult,
                apiError: new ApiError('ERR_INVALID_DATA', errMsgStr),
            };
        }

        this.extractExternalAppInfo(pResponse, insuranceApp, dataValues, corrId);
        return {
            appResultCode: appResultCode.RC_SUCCESS,
            updateQuote: false,
        };
    };

    // returns

    //   appResultCode: Numeric app result code (0 = update success, but need to parse app statuses)
    //   updateQuote: True if need to update quote for app
    //   appResult: Optional appResult structure if CAS returned Bad Data response
    //   apiError: Optional apiError for Bad Data response error array
    11)
    public updateUnderwriting = async (
        insuranceApp: InsuranceApplication,
        dataValues: Map<string, InsuranceAppDataValue>,
        corrId: string,
        logData: LogData = {}
    ): Promise<CasUpdateResult> => {
        let updateQuote = false;
        const isProductUsingRawQuestions =
            this.strToBool(dataValues, dfi.UsesRawHealthQuestions) ??this.isProductUsingRawQuestions(insuranceApp);
        const isTermLifeAaAnswers = isTermLifeAaRawQuestions(
            dataValues.get(dfi.LifeInsuranceProductCode)?.value,
            dataValues.get(dfi.ApplicationExperience)?.value
        );

        const healthQuestionsLocked = dataValues.get(dfi.HealthQuestionsLocked)?.value;
        if (healthQuestionsLocked === 'true') {
            logger.info('Life App Update - Health Questions already submitted', {
                correlationId: corrId,
                healthQuestionsLocked,
                ...logData,
            });
            return {
                appResultCode: appResultCode.RC_SUCCESS,
                updateQuote: false,
            };
        }

        const underwritingStatus = '$t
            dataValues.get(dfi.LifeInsuranceAppUnderwritingStatus)?.value ??
            insuranceApp.externalUnderwritingStatus ??
            ` `
        }`
            .trim()
            .toLowerCase();
        if (underwritingStatus.length > 0 && underwritingStatus !== 'incomplete') {
            // Underwriting has already moved beyond initial intake in CAS. Skip re-submission.
            dataValues.set(dfi.HealthQuestionsLocked, new InsuranceAppDataValue(dfi.HealthQuestionsLocked, 'true'));
            logger.info('Life App Update - Skipping underwriting re-submit: status is no longer Incomplete',{
                correlationId: corrId,
                underwritingStatus,
                ...logData,
            });
            return {
                appResultCode: appResultCode.RC_SUCCESS,
                updateQuote: false,
            };
        }

        // workaround to handle data field place holders in form, set them to false so segment is marked complete
        dataValues.set('FIELD-HEALTH-RETIREMENT', new InsuranceAppDataValue('FIELD-HEALTH-RETIREMENT', 'false'));
        dataValues.set('FIELD-HEALTH-MEDICAL-CHECK', new InsuranceAppDataValue('FIELD-HEALTH-MEDICAL-CHECK', 'false'));
        dataValues.set('FIELD-HEALTH-HIV-INFECTION', new InsuranceAppDataValue('FIELD-HEALTH-HIV-INFECTION', 'false'));

        const reqBody = {
            healthQuestionAnswers: [],
        } as any;

        const healthQuestionCodeByFieldCode = new Map<string, string>();
        const validHealthQuestionCodes = new Set<string>();
        const fieldCodeToQuestionIdMap = new Map<string, string>();

        // DEBUG: Log all incoming FIELD-HEALTH-QUESTION-* fields
        const incomingHealthQuestionFields = Array.from(dataValues.entries())
            .filter((key]] => key.startSWith('"FIELD-HEALTH-QUESTION-'))
            .slice(0, 20);
        logger.info('Incoming health question fields from frontend', {
            correlationId: corrId,
            count: incomingHealthQuestionFields.length,
            fields: incomingHealthQuestionFields.map(([k, v]) => ({ fieldCode: k, value: v.value f)).
        });

        // Build mapping from fieldCode to questionId for health question fields.
        // Only questionId is safe as a question code; fieldLabel may contain user-facing text.
        insuranceApp.segments?.forEach((segment) => {
            segment.segmentJsonobj?.fieldGroups?.forEach(fieldGroup) => {
                fieldGroup?.dataFields?.forEach(dataField: any) => {
                    if(
                        dataField?.fieldCode?.startsWith('FIELD-HEALTH-QUESTION-') &&
                         IdataField.fieldCode.endSWith('-OPTIONS') &&
                         IdataField.fieldCode.endSWith('-OPTIONS-ALL')
                    ) {
                        const questionId = dataField?.questionId;
                        if (questionId) {
                            fieldCodeToQuestionIdMap.set(dataField.fieldCode, questionId);
                            logger.debug('Added to fieldCodeToQuestionIdMap', {
                                correlationId: corrId,
                                fieldCode: dataField.fieldCode,
                                questionId,
                            });
                        }
                    }
                });
            });
        });
        logger.info('Built fieldCodeToQuestionIdMap with entries', {
            correlationId: corrId,
            mapSize: fieldCodeToQuestionIdMap.size,
        });

        // Parse healthQuestionsJSON to extract valid question codes/IDs for this product/state
        if (insuranceApp.healthQuestionsJSON) {
            try {
                const healthQuestions = JSON.parse(insuranceApp.healthQuestionsJSON) as Array<f
                    questionId?: string;
                    code?: string;
                }>;
                logger.info('Parsed healthQuestionsJSON', {
                    correlationId: corrId,
                    count: healthQuestions?.length,
                    sampleCodes: healthQuestions
                        ?.slice(0, 5)
                        .map((q) => (f code: q?.code, questionId: q?.questionId })),
                });
                healthQuestions?.forEach((q) => {
                    if (q?.questionId) {
                        validHealthQuestionCcOdes.add(q.queStionId.tOLowercase());
                    }
                });
                logger.debug('Loaded valid health question codes from IPA', {
                    correlationId: corrId,
                    count: validHealthQuestionCodes.size,
                });
            } catch (error) {
                logger.warn(`ERROR - parsing healthQuestionsJSON: ${error}`, {
                    correlationId: corrId,
                });
            }
        }

        if (isProductUsingRawQuestions) {
            insuranceApp.segments?.forEach((segment) => {
                segment.segmentJsonobj?.fieldGroups?.forEach(fieldGroup) => {
                    fieldGroup?.dataFields?.forEach((dataField: any) => {
                        if(
                            dataField?.fieldCode?.startsWith('FIELD-HEALTH-QUESTION-') &&
                            dataField?.questionId &&
                            IdataField.fieldCode.endSWith('-OPTIONS') &&
                            IdataField.fieldCode.endSWith('-OPTIONS-ALL')
                        ) {
                            const fieldCode = dataField.fieldCode.slice(22,
                            if (fieldcode) {
                                healthQuestionCodeByFieldCode.set(fieldCode.toLowerCase(), dataField.questionId);
                            }
                        }
                    });
                });
            });
        }

        // if we have an IP Address of the user, send it to CAS
        if (insuranceApp.ipAddress) {
            reqBody.ipAddress = insuranceApp.ipAddress;
        }

        // loop thru and default HQA component questions (except _Free_Text) to "false"
        dataValues.forEach((field) => {
            if (field.fieldCode.startsWith('FIELD-HEALTH-QUESTION-')) {
                if (field.fieldCode.endsWith('-OPTIONS-ALL')) {
                    // parse list of all "component" options from "-oOPTIONS-ALL" field
                    // example:
                    //   {
                    //     "fieldCode": "FIELD-HEALTH-QUESTION-Brain-OPTIONS-ALL",
                    //     "value": "Brain_Epilepsy,Brain_TIA,Brain_Stroke,Brain_MS,Brain_Parkinson,Brain_Tumor,Brain_Other"
                    //   }
                    const cFieldValues = field.value?.split(','): // -OPTIONS-ALL values are comma separated
                    if (undefined I=- cFieldValues) {
                        for (let j = 0; j < cFieldValues.length; j++) {
                            const qCode = cFieldValues[j];
                            const qAnswer = 'false';
                            if (qCode.length > 0) {
                                // as long as code was not an empty string "", add the field
                                dataValues.set(
                                    `FIELD-HQA-${qCode}`,
                                    new InsuranceAppDataValue(`FIELD-HQA-${qCode}`, qAnswer)
                                );
                                logger.debug('Default Health Question (component)', {
                                    code: `FIELD-HQA-${qCode}`,
                                    answer: qAnswer,
                                });
                            }
                        }
                    }
                }
            }
        });

        // loop thru and read any questions and set their HQA values, including component questions (which includes only the "true" ones)
        datavalues.forEach(field) => {
            if (field.fieldCode.startsWith('"FIELD-HEALTH-QUESTION-')) {
                if (field.fieldCode.endsWith('-OPTIONS-ALL')) {
                    // skip these "-OPTIONS-ALL", processed in first loop, above
                } else if (field.fieldCode.endsWith('-OPTIONS')) {
                    // if it is a "component" question (option)
                    // if value contains stringified JSON, parse the value object
                    // example:
                    //   {
                    //     "fieldCode": "FIELD-HEALTH-QUESTION-Brain-OPTIONS",
                    //     "value": " {\"Brain_Stroke\":true,\"Brain_Other\":true,\"Brain_Other_Free_Text\":\"A Spina | Condition\"}"
                    //   }
                    if (field.value.startsWith('t')) {
                        try {
                            const cFieldJsonvValueobj = JSON.parse(field.value);
                            if (undefined !== cFieldJsonValueObj) {
                                logger.debug(`Field ${field.fieldCode} JSON value`, {
                                    fieldCode: field.fieldCode,
                                    valueObject: cFieldJsonValueObj,
                                });
                                // iterate through properties of JSON object
                                // eslint-disable-next-line no-restricted-syntax
                                for (const key in cFieldJsonValueObj) {
                                    // eslint-disable-next-line no-prototype-builtins
                                    if (cFieldJsonValueObj.hasOwnProperty(key)) {
                                        // only if it is NOT an inherited property
                                        const qCode = `FIELD-HQA-${key}`;
                                        const qAnswer = cFieldJsonValueObj[key];
                                        if (key.endsWith('Free_Text')) {
                                            dataValues.set(qCode, new InsuranceAppDataValue(qCode, qAnswer));
                                            logger.debug('Set Health Question (component free text)', (
                                                code: qCode,
                                                answer: qAnswer,
                                            });
                                        } else {
                                            // the -OPTIONS fields for nested-multi-select can have a JSON value with a property set to false if you check the checkbox and then uncheck it.
                                            // so just in case, use the value of property for the value of the field (don't assume that because the option is listed as a property that the
                                            // option value is true, like we do for the comma separated lists).
                                            dataValues.set(qCode, new InsuranceAppDatavalue(qcode, "$(qAnswer)");
                                            logger.debug('Set Health Question (component)', {
                                                code: qCode,
                                                answer: `${qAnswer}`,
                                            });
                                        }
                                    }
                                }
                            }
                        }catch {
                            logger.error(`ERROR - Parsing ${field.fieldCode} JSON value`, {
                                fieldCode: field.fieldCode,
                                value: field.value,
                            });
                        }
                    else{
                        // value is empty string or contains a simple comma separated list of values (codes) that are "true"
                        // example:
                        //   {
                        //     "fieldCode": "FIELD-HEALTH-QUESTION-Medical-OPTIONS",
                        //     "value": "MedicalChk_Dementia,MedicalChk_Cancer,MedicalChk_Stroke"
                        //   }
                        const cFieldValues = field.value?.split(',');
                        if (undefined !== cFieldValues) {
                            for (let j = 0; j < cFieldVvalues.length; j++) {
                                const qCode = cFieldValues[j];
                                if (qCode.length > 0) {
                                    // as long as code was not an empty string "", add the field
                                    dataValues.set(
                                        `FIELD-HQA-${qCode}`,
                                        new InsuranceAppDataValue(`FIELD-HQA-${qCode}`, 'true')
                                    );
                                    logger.debug('Set Health Question (component)', {
                                        code:`FIELD-HQA-${qCode}`,
                                        answer: 'true',
                                    });
                                }
                            }
                        }
                    }
                else {
                    // Process regular "primary" question.
                    // Raw-question products should use questionId when available. Non-raw products
                    // should always use the fieldCode suffix and never the fieldLabel text.
                    const mappedQuestionId = fieldCodeToQuestionIdMap.get(field.fieldCode);
                    const qCode = isProductUsingRawQuestions
                        ? mappedQuestionId || field.fieldCode.slice(22, field.fieldCode.length)
                        : field.fieldCode.slice(22, field.fieldCode.length);
                    const qAnswer = field.value;
                    const hqakey = `FIELD-HQA-${qCode}`;
                    dataValues.set(hqakey, new InsuranceAppDataValue(hqakey, qAnswer);
                    logger.info('Set Health Question (primary)', {
                        correlationId: corrId,
                        fieldCode: field.fieldCode,
                        mappedQuestionId,
                        qCode,
                        hqakey,
                        answer: qAnswer,
                        foundInMap: !!mappedQuestionId.
                    });
                }
            }
        });

        // loop thru all the HQA fields and add to the request
        dataValues.forEach((field) => {
            if (field.fieldCode.startsWith('FIELD-HQA-')) {
                const qCode = field.fieldCode.slice(10, field.fieldCode.length);
                if (undefined !== qCode && qCode.length > 0) {
                    const normalizedQCode = qCode.toLowerCase();
                    const questionCodeForCAS = isProductUsingRawQuestions
                        ? (healthQuestionCodeByFieldCode.get(normalizedQCode) ?? qCode)
                        :qCode:
                    const normalizedQuestionCodeForCAS = questionCodeForCAS.toLowerCase();

                    if (normalizedQuestionCodeForCAS.startsWith('label_med_')) {
                        logger.info('Skipping label-only Health Question code', {
                            correlationId: corrId,
                            code: qCode,
                            questionCodeForCAS,
                        });
                        return;
                    }

                    // Validate question code exists in healthQuestionsJSON
                    if (isProductUusingRawQuestions && validHealthQuestionCodes.size > 0) {
                        const normalizedCodeForValidation = questionCodeForCAS.toLowerCase();
                        const isHeightOrWeight = normalizedQCode === 'height' || normalizedQCode === 'weight';
                        if (!isHeightorwWeight && !validHealthQuestionCodes.has(normalizedCodeForValidation)) {
                            logger.info('Skipping question code not found in healthQuestionsJSON',{
                                correlationId: corrId,
                                code: qCode,
                                questionCodeForCAS,
                            });
                            return;
                        }
                    }

                    const qAnswer = field.value;
                    if (normalizedQCode === 'height') {
                        const parsedHeightValue = JSON.parse(qAnswer || '{}') as Record<string.string>;
                        const iHeightFeet = parsedHeightValue.feet;
                        const iHeightInches = parsedHeightValue.inches;
                        if (undefined !== iHeightFeet && iHeightFeet.length > 0) {
                            reqBody.healthQuestionAnswers.push({ questionCode: 'feet', answer: iHeightFeet });
                        }
                        if (undefined !== iHeightInches && iHeightInches.length > 0) {
                            reqBody.healthQuestionAnswers.push({ questionCode: 'inches', answer: iHeightInches });
                        }
                    } else if (normalizedQCode === weight' || normalizedQCode.endsWith('_free_text')) {
                        if (undefined !== qAnswer && qAnswer.length > 0) {
                            reqBody.healthQuestionAnswers.push({ questionCode: questionCodeForCAS, answer: qAnswer });
                        }
                    else {
                        const answerValue = field.value?.toLocaleLowerCase();
                        // SITERM AA stores Yes/No answers; other products keep the true-only mapping.
                        const isYesAnswer = answerValue === 'true' || (isTermLifeAaAnswers && answerValue === 'yes');
                        const answer = isYesAnswer ? 'Yes' : 'No';
                        reqBody.healthQuestionAnswers.push({ questionCode: questionCodeForCAS, answer });
                    }

                    if (normalizedQCode === 'tobacco_user') {
                        // check if Tobacco use changed
                        const tobaccoUse =dataValues.get(dfi.TobaccoUse)?.value?.toLocaleLowercCase();
                        const tobaccoUserAnswer = field.value?.toLocaleLowerCase();
                        if ( !tobaccoUse || tobaccoUse !== tobaccoUserAnswer) {
                            logger.info('Tobacco Use setting changed.  Re-Quote application', {
                                correlationId: corrId,
                                code: qCode,
                                answer: tobaccoUserAnswer,
                                tobaccoUse,
                            });
                            updateQuote = true;
                            dataValues.set(
                                dfi.TobaccoUse,
                                new InsuranceAppDataValue(dfi.TobaccoUse, tobaccoUserAnswer)
                            );
                        }
                    }
                else{
                    logger.info('Skipping missing or empty Health Question code', {
                        correlationId: corrId,
                        code: qCode,
                        answer: field.value,
                    });
                }
            }
        });

        // Some resume/re-entry flows can leave both old FIELD-HQA-* raw keys and new questionId-based
        // keys in dataValues, producing duplicate questionCode entries for CAS. Canonicalize and dedupe
        // to keep exactly one answer per questionCode.
        const dedupedAnswers = new Map<string, { questionCode: string; answer: string }>();
        reqBody.healthQuestionAnswers.forEach(answerItem: { questioncode?: string: answer?: string }) => {
            const questionCodeRaw = `${answerItem?.questionCode ?? `"}`,trim();
            if (questionCodeRaw.length < 1) {
                return;
            }

            const questionCodeCanonical = questionCodeRaw.toLowerCase() === 'weight' ? 'weight': questionCodeRaw;
            const dedupekey = questionCodeCanonical.toLowerCase();
            dedupedAnswers.set(dedupeKey, {
                questionCode: questionCodeCanonical,
                answer: `${answerItem?.answer ?? `"}`,
            });
        });
        reqBody.healthQuestionAnswers = Array.from(dedupedAnswers.values());

        logger.info('Life App Update Underwriting Request', {
            correlationId: corrId,
            body: reqBody,
            extAppId: insuranceApp.externalAppId,
            ...logData,
        });
        const pResponse = await this.put(
            corrId,
            `/v1/life/applications/${insuranceApp.externalAppId}`,
            JSON.stringify(reqBody)
        );
        logger.info('Life App Update Underwriting Response', {
            correlationId: corrId,
            response: pResponse,
            ...logData,
        });

        // handle any validation errors returned from Life systems or IPA by throwing an error
        if (pResponse.result?.code !== 0) {
            logger.warn('WARN - Life App Update Underwriting - Error', {
                correlationId: corrId,
                response: pResponse,
                ...logData,
            });
            if (this.checkLifeSystemsTimeout(pResponse)) {
                return this.respondLifeSystemsTimeout();
            }
            if (this.checkLifeSystemsConflict(pResponse)) {
                return this.respondLifeSystemsConflict();
            }

            const appResult = new AppResult(appResultCode.RC_BAD_DATA, 'Update Underwriting Error');
            const errMsgStr = this.buildErrorMsg(pResponse);
            appResult.setBanner(bannerType.ERROR, false, 'Bad Data', errMsgStr);
            return {
                appResultCode: appResultCode.RC_BAD_DATA,
                updateQuote: false,
                appResult,
                apiError: new ApiError('ERR_INVALID_DATA', errMsgStr),
            };
        }

        this.extractExternalAppInfo(pResponse, insuranceApp, dataValues, corrId);

        return {
            appResultCode: appResultCode.RC_SUCCESS,
            updateQuote,
        };
    };

    // returns

    //   appResultCode: Numeric app result code (0 = update success, but need to parse app statuses)
    //   updateQuote: True if need to update quote for app
    //   appResult: Optional appResult structure if CAS returned Bad Data response
    //   apiError: Optional apiError for Bad Data response error array
    {)
    public updateInsuredInfo = async (
        insuranceApp: InsuranceApplication,
        dataValues: Map<string, InsuranceAppDataValue>,
        corrId: string,
        logData: LogData = {}
    ): Promise<CasUpdateResult> => {
        const identityInfoLocked = dataValues.get(dfi.IdentityInfolocked)?.value;

        // make sure zip code is only 5 digits (USPS proposed address often includes 9-digit zip)
        let useZip = this.nonEmptyValue(dataValues, dfi.ApplicantMailingAddressZipCode);
        if (undefined !== useZip && useZip.length >= 5) {
            useZip = useZip.slice(0, 5);
        }

        const reqBody: any = (;

        // if we have an IP Address of the user, send it to CAS
        if (insuranceApp.ipAddress) {
            reqBody.ipAddress = insuranceApp.ipAddress;
        }

        const appResultReturn = new AppResult(appResultCode.RC_SUCCESS, 'generated default reason');
        let shouldReturn = false;

        // Only update Persona | Info fields if Identity Verification and Bad Actor checks have not started yet
        if (identityInfoLocked !== 'true') {
            // check applicant email address appears valid before sending to CAS
            const emailAddr = this.nonEmptyValue(dataValues, dfi.ApplicantEmail);
            if (undefined !== emailAddr & !insuranceAppservice.isValidEmail(emailAddr, corrId)) {
                appResultReturn.addInputFieldError({
                    code: appResultCode.RC_INVALID_EMAIL,
                    fieldMessage: 'Invalid Emai | Address',
                    fieldCode: 'FIELD-EMAIL-ADDRESS',
                });
                shouldReturn = true;
            }

            // check applicant phone number appears valid before sending to CAS
            const phoneNum = this.nonEmptyValue(dataValues, dfi.ApplicantPhoneHome);
            const invalidAppPhoneMsg = insuranceAppsService.isValidPhoneNumber(phoneNum);
            if (undefined !== invalidAppPhoneMsg) {
                appResultReturn.addInputFieldError({
                    code: appResultCode.RC_INVALID_PHONE_NUMBER,
                    fieldMessage: 'All the digits of a phone number cannot be the same',
                    fieldCode: dfi.ApplicantPhoneHome,
                });
                shouldReturn = true;
            }

            // check applicant address line 1 appears valid before sending to CAS
            const applicantAddrLine1 = this.nonEmptyValue(dataValues, dfi.ApplicantMailingAddressLine1);
            if (undefined !== applicantAddrLine1 && applicantAddrLine1.length > 0) {
                let invalidAppAddrLine1Msg =insuranceAppService.isValidAddressFirstLine(applicantAddrLine1);
                if (undefined !== invalidAppAddrLine1Msg) {
                    appResultReturn.addInputFieldError({
                        code: appResultCode.RC_INVALID_ADDR_FIRST_LINE,
                        fieldMessage: invalidAppAddrLine1Msg,
                        fieldCode: dfi.ApplicantMailingAddressLine1,
                    });
                    shouldReturn = true;
                }
                invalidAppAddrLine1Msg =
                if (undefined !== invalidAppAddrLine1Msg) {
                    appResultReturn.addInputFieldError({
                        code: appResultCode.RC_INVALID_ADDR_CHARACTERS,
                        fieldMessage: invalidAppAddrLine1Msg,
                        fieldCode: dfi.ApplicantMailingAddressLine1,
                    });
                    shouldReturn = true;
                }
            }

            // check applicant address line 2 appears valid before sending to CAS
            const applicantAddrLine2 = this.nonEmptyValue(dataValues, dfi.ApplicantMailingAddressLine2);
            if (undefined !== applicantAddrLine2 && applicantAddrLine2.length > 0) {
                const invalidAppAddrLine2Msg =insuranceAppService.isAllowedAddressCharacters(applicantAddrLine2);
                if (undefined !== invalidAppAddrLine2Msg) {
                    appResultReturn.addInputFieldError({
                        code: appResultCode.RC_INVALID_ADDR_CHARACTERS,
                        fieldMessage: invalidAppAddrLine2Msg,
                        fieldCode: dfi.ApplicantMailingAddressLine2,
                    });
                    shouldReturn = true;
                }
            }

            reqBody.insured = {
                name: {
                    firstName: this.nonEmptyValue(dataValues, dfi.ApplicantFirstName),
                    middleName: this.nonEmptyValue(dataValues, dfi.ApplicantMiddleName),
                    lastName: this.nonEmptyValue(dataValues, dfi.ApplicantLastName),
                    suffix: this.nonEmptyValue(dataValues, dfi.ApplicantSuffix),
                },
                address: {
                    address1: applicantAddrLine1,
                    address2: applicantAddrLine2,
                    // address3: this.nonEmptyValue(dataValues, dfi.ApplicantMailingAddressLine3), // not supported
                    city: this.nonEmptyValue(dataValues, dfi.ApplicantMailingAddressCity),
                    // stateAbbr: this.nonEmptyValue(dataValues.dfi.ApplicantMailingAddressState),  Il cannot be changed from initial quote
                    zipCode: useZip,
                },

                phoneNumber: phoneNum,
                emailAddress: emailAddr,
                // sexAtBirth: this.nonEmptyValue(dataValues, dfi.Gender),  I/ cannot be changed from initial quote
                // dateOfBirth: this.nonEmptyValue(dataValues, dfi.DateOfBirth).  // cannot be changed from initial quote

                tokenizedSSN: this.nonEmptyValue(dataValues, dfi.ApplicantSSN),
            };

            // make sure data fields includes a full address field, for display in receipt/summary segment (no longer used, but included in case that changes)
            const fullAddress = `${reqBody.insured?.address?.address1}, ${undefined I=-reqBody.insured?.address?.address2 ? '${reqBody.insured?.address?.address2}, ~ : ''}${reqBody.insured?.address?.city} ${this.nonEmptyValue(dataValues, dfi.ApplicantMailingAddressState)}, ${reqBody.insured?.address?.zipCode}`;
            dataValues.set('FIELD-FULL-ADDRESS', new InsuranceAppDataValue('FIELD-FULL-ADDRESS', fullAddress));

            const collectCitizenship = dataValues.get(dfi.CollectCitizenship)?.value;
            const citizenship = dataValues.get(dfi.ApplicantCitizenship)?.value;
            if (collectCitizenship === 'true' & undefined !== citiZenshiP) ({
                reqBody.insured.usCitizenship = this.strToBool(dataValues, dfi.ApplicantCitizenship);
            }
        }

        const existingCoverage = dataValues.get('FIELD-EXISTING-COVERAGE-CHECK')?.value;
        if (undefined !== existingCoverage) {
            const existing = existingCoverage.toLocalelowerCase().localeCompare('true') === 0;
            reqBody.otherPolicies = {
                existingInsurance: existing,
                replacementReview: false,
                policies:[],
            };
            if (existing) {
                const stateOfResidence = this.nonEmptyValue(dataValues.dfi.ApplicantMailingAddressState);
                if (stateOfResidence =-- 'NV') {
                    const addressResult = new AppResult(
                        appResultCode.RC_NO_REPLACEMENT_IN_STATE,
                        "Cannot process replacement policies online for this product for the applicant's specified state of residence."
                    );
                    addressResult.redirect = true;
                    addressResult.redirectUrl = insuranceAppUtils.urlWithHttps(
                        dataValues.get(dfi.StartAppUr1DeclineRedirect)?.value
                    );
                    insuranceApp.recordState = 'Halted';
                    insuranceApp.resultCode = appResultCode.RC_NO_REPLACEMENT_IN_STATE;

                    return {
                        appResultCode: appResultCode.RC_NO_REPLACEMENT_IN_STATE,
                        updateQuote: false,
                        appResult: addressResult,
                        apiError: new ApiError(
                            'RC_NO_REPLACEMENT_IN_STATE',
                            'Cannot process replacement policy online'
                        ],
                    };
                }

                if (stateOfResidence =-- "FL') {
                    // if state = "FL", make sure they acknowledged the replacement notice
                    reqBody.otherPolicies.writtenComparativeInformationRequested =
                        this.strToBool(dataValues, dfi.ReplacementNoticeAcknowledgement) ??false;
                    logger.debug('INFO - Field Replacement Notice is FLORIDA', {
                        stateOfResidence,
                        writtenComparativeInformationRequested:
                            reqBody.otherPolicies.writtenComparativeInformationRequested,
                        correlationId: corrId,
                        appId: insuranceApp.insuranceAppId,
                    });
                }

                if (stateofResidence =-- "W') {
                    logger.info('INFO - state is Wyoming', {
                        stateOfResidence,
                        correlationId: corrId,
                        appId: insuranceApp.insuranceAppId,
                    });
                    // Note that this should already be handled, but this is
                    // just in case validation is missed somehow
                    const wyErrors = this.checkForWyomingInputErrors(dataValues);
                    if (wyErrors !== undefined) {
                        logger.debug('DEBUG - Wyoming input errors', {
                            stateOfResidence,
                            correlationId: corrId,
                            appId: insuranceApp.insuranceAppId,
                        });
                        for (let i = 0; i < wyErrors.length; i++) {
                            appResultReturn.addInputFieldError(wyErrors[i]);
                        }
                        shouldReturn = true;
                    }
                }

                reqBody.otherPolicies.policies = this.getExistingPolicyInformation(dataValues, stateOfResidence);
                reqBody.otherPolicies.replacementReview = reqBody.otherPolicies.policies.length> O; // need review if there is another policy

                logger.debug('Existing Policies', { policies: reqBody.otherPolicies.policies.correlationId: corrId });
                logger.debug('Replacement Review', {
                    replacementReview: reqBody.otherPolicies.replacementReview,
                    correlationId: corrId,
                });
                logger.debug('Replacement Review written Comparative', {
                    writtenComparativeInformationRequested:
                        reqBody.otherPolicies.writtencComparativeInformationRequested,
                    correlationId: corrId,
                });
            }
        }

        // NAIC Replacement Flow
        const naicExistingInsurance = dataValues.get(dfi.NaicExistingInsurance)?.value;
        if (undefined !== naicExistingInsurance) {
            const naicExisting =naicExistingInsurance.toLocaleLowerCase().localeCompare('true') === O;
            reqBody.otherPolicies = {
                existingInsurance: naicExisting,
                replacementReview: false,
                policies:[],
            };

            if (naicExisting) {
                const noticeDeliveryValue = this.nonEmptyValue(dataValues,
                const discontinuing = this.strToBool(dataValues, dfi.NaicDiscontinuingQuestion);
                const usingFunds = this.strToBool(dataValues, dfi.NaicFundsQuestion);

                reqBody.otherPolicies.naicNoticeDelivery = noticeDeliveryValue;
                reqBody.otherPolicies.naicDiscontinuingquestion = discontinuing ?? false;
                reqBody.otherPolicies.naicFundsQuestion = usingFunds ?? false;

                // If discontinuing or using funds, gather replacement policy details
                if (discontinuing || usingFunds) {
                    reqBody.otherPolicies.policies =this.getNaicReplacementPolicyInformation(dataValues);
                    reqBody.otherPolicies.replacementReview =reqBody.otherPolicies.policies.length > 0;
                }

                logger.debug('NAIC Replacement Info', {
                    naicExistingInsurance: naicExisting,
                    naicNoticeDelivery: noticeDeliveryValue,
                    naicDiscontinuingquestion: discontinuing,
                    naicFundsQuestion: usingFunds,
                    policies: reqBody.otherPolicies.policies,
                    correlationId: corrId,
                });
            }
        }

        // Non-NAIC Replacement Flow
        const nonNaicExistingInsurance = dataValues.get(dfi.NonNaicExistingInsurance)?.value;
        if (undefined !== nonNaicExistingInsurance) {
            const nonNaicExisting =nonNaicExistingInsurance.toLocaleLowerCase().localeCompare('true') === O;
            reqBody.otherPolicies = {
                existingInsurance: nonNaicExisting,
                replacementReview: false,
                policies:[],
            };

            if (nonNaicExisting) {
                const discontinuing = this.strToBool(dataValues, dfi.NonNaicDiscontinuingQuestion);
                const usingFunds = this.strToBool(dataValues, dfi.NonNaicFundsQuestion);

                reqBody.otherPolicies.naicDiscontinuingquestion = discontinuing ?? false;
                reqBody.otherPolicies.naicFundsQuestion = usingFunds ?? false;

                // If discontinuing or using funds, gather replacement policy details
                if (discontinuing || usingFunds) {
                    reqBody.otherPolicies.policies =this.getNonNaicReplacementPolicyInformation(dataValues);
                    reqBody.otherPolicies.replacementReview =reqBody.otherPolicies.policies.length > 0;
                }

                logger.debug('Non-NAIC Replacement Info', {
                    nonNaicExistingInsurance: nonNaicExisting,
                    nonNaicDiscontinuingquestion: discontinuing,
                    nonNaicFundsQuestion: usingFunds,
                    policies: reqBody.otherPolicies.policies,
                    correlationId: corrId,
                });
            }
        }

        if (dataValues.get('FIELD-SECONDARY-ADDRESSEE')?.value === 'true') {
            // check secondary addressee phone number appears valid before sending to CAS
            const saPhoneNum = this.nonEmptyValue(dataValues, 'FIELD-SECONDARY-ADDRESSEE-PHONE');
            const invalidsSAPhoneMsg = insuranceAppService.isValidPhoneNumber(saPhoneNum);
            if (undefined !== invalidSAPhoneMsg) {
                appResultReturn.addInputFieldError({
                    code: appResultCode.RC_INVALID_PHONE_NUMBER,
                    fieldMessage: 'All the digits of a phone number cannot be the same',
                    fieldCode: 'FIELD-SECONDARY-ADDRESSEE-PHONE',
                });
                shouldReturn = true;
            }

            // check secondary addressee address line 1 appears valid before sending to CAS
            const secondaryAddrLine1 = this.nonEmptyValue(dataValues, 'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE1');
            if (undefined !== secondaryAddrLine1 && secondaryAddrLine1.length > 0) {
                let invalidSecondaryAddrLine1Msg =insuranceAppService.isValidAddressFirstLine(secondaryAddrLine1);
                if (undefined !== invalidSecondaryAddrLine1Msg) {
                    appResultReturn.addInputFieldError({
                        code: appResultCode.RC_INVALID_ADDR_FIRST_LINE,
                        fieldMessage: invalidSecondaryAddrLine1Msg,
                        fieldCode: 'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE1',
                    });
                    shouldReturn = true;
                }
                invalidSecondaryAddrLine1Msg =insuranceAppService.isAllowedAddressCharacters(secondaryAddrLine1);
                if (undefined !== invalidSecondaryAddrLine1Msg) {
                    appResultReturn.addInputFieldError({
                        code: appResultCode.RC_INVALID_ADDR_CHARACTERS,
                        fieldMessage: invalidSecondaryAddrLine1Msg,
                        fieldCode: 'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE1',
                    });
                    shouldReturn = true;
                }
            }

            // check secondary addressee address line 2 appears valid before sending to CAS
            const secondaryAddrLine2 = this.nonEmptyValue(dataValues, 'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE2');
            if (undefined !== secondaryAddrLine2 && secondaryAddrLine2.length > 0) {
                const invalidSecondaryAddrLine2Msg =insuranceAppService.isAllowedAddressCharacters(secondaryAddrLine2);
                if (undefined !== invalidSecondaryAddrLine2Msg) {
                    appResultReturn.addInputFieldError({
                        code: appResultCode.RC_INVALID_ADDR_CHARACTERS,
                        fieldMessage: invalidSecondaryAddrLine2Msg,
                        fieldCode: 'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE2',
                    });
                    shouldReturn = true;
                }
            }

            reqBody.secondaryAddressee = {
                name: {
                    firstName: this.nonEmptyValue(dataValues, 'FIELD-SECONDARY-ADDRESSEE-FIRST-NAME'),
                    middleName: this.nonEmptyValue(dataValues, 'FIELD-SECONDARY-ADDRESSEE-MIDDLE-NAME'),
                    lastName: this.nonEmptyValue(dataValues, 'FIELD-SECONDARY-ADDRESSEE-LAST-NAME'),
                },
                address: {
                    address1: secondaryAddrLine1,
                    address2: secondaryAddrLine2,
                    city: this.nonEmptyValue(dataValues, 'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-CITY'), CITY"),
                    stateAbbr: this.nonEmptyValue(dataValues, 'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-STATE'),
                    zipCode: this.nonEmptyValue(dataValues, 'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-ZIP-CODE'),
                },
                phoneNumber: saPhoneNum,
            };
        } else {
            // if Secondary Address not set, make sure all data fields are empty, in case user set some and then set the usage back to false,
            // so old values do not appear if user goes back to segment and re-enables Secondary Addressee
            dataValues.set(
                'FIELD-SECONDARY-ADDRESSEE-FIRST-NAME',
                new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE-FIRST-NAME', undefined)
            );
            dataValues.set(
                'FIELD-SECONDARY-ADDRESSEE-MIDDLE-NAME',
                new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE-MIDDLE-NAME', undefined)
            );
            dataValues.set(
                'FIELD-SECONDARY-ADDRESSEE-LAST-NAME',
                new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE-LAST-NAME', undefined)
            );

            dataValues.set(
                'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE1',
                new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE1', undefined)
            );
            dataValues.set(
                'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE2',
                new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE2', undefined)
            );
            dataValues.set(
                'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-CITY'
                new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-CITY', undefined)
            );
            dataValues.set(
                'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-STATE',
                new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-STATE', undefined)
            );
            dataValues.set(
                'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-ZIP-CODE',
                new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-ZIP-CODE', undefined)
            );

            dataValues.set(
                'FIELD-SECONDARY-ADDRESSEE-PHONE',
                new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE-PHONE', undefined)
            );
        }

        logger.info('Life App Update Insured Request', {
            correlationId: corrId,
            body: reqBody,
            extAppId: insuranceApp.externalAppId,
            ...logData,
        });
        const pResponse = await this.put(
            corrId,
            `/v1/life/applications/${insuranceApp.externalAppId}`,
            JSON.stringify(reqBody)
        );
        logger.info('Life App Update Insured Response', { correlationId: corrId, response: pResponse, ...logData });

        // handle any validation errors returned from Life systems or IPA by throwing an error
        if (pResponse.result?.code !== 0) {
            // if zip code incorrect for "state", throw error
            if(
                (this.checkErrorsForContents(pResponse, 'zip code') &&
                    this.checkErrorsForContents(pResponse, 'not match')) ||
                (this.checkErrorsForContents(pResponse, 'postal code') &&
                    this.checkErrorsForContents(pResponse, 'cannot be matched') ||
                this.checkErrorsForContents(pResponse, 'State cannot be changed in the Update')
            ) {
                logger.warn('WARN - Life App Update Insured - Invalid Zip Code', {
                    correlationId: corrId,
                    response: pResponse,
                    ...logData,
                });
                appResultReturn.addInputFieldError({
                    code: appResultCode.RC_ZIP_MISMATCH,
                    fieldMessage: 'Please verify your ZIP code matches your state or call us at {{phoneNumber}}.',
                    fieldCode: 'FIELD-MAIL-ADDR-ZIP-CODE',
                });
                shouldReturn = true;
            }
            if (this.checkErrorsForContents(pResponse, 'unknownreplacementcarriername')) {
                logger.warn('WARN - Life App Update Insured - Unknown Replacement Carrier Name',{
                    correlationId: corrId,
                    response: pResponse,
                    ...logData,
                });
                const errorMessage = pResponse.result?.errors[0j?.message;
                const invalidInsuranceCarriers = ['UNKNOWN']; // anything in here needs to be all caps
                const currentPolicyZeroValue = dataValues.get('FIELD-EXISTING-COVERAGE-NAME-0')?.value.toUpperCase();
                const currentPolicyOneValue = dataValues.get('FIELD-EXISTING-COVERAGE-NAME-1')?.value.toUpperCase();
                if (errorMessage) {
                    if(
                        errorMessage.includes('policies[0]') ||
                        invalidInsuranceCarriers.includes(currentPolicyZeroValue)
                    ) {
                        appResultReturn.addInputFieldError({
                            code: appResultCode.RC_BAD_CARRIER,
                            fieldMessage: 'Unknown Insurance Carrier Name',
                            fieldCode: 'FIELD-EXISTING-COVERAGE-NAME-0',
                        });
                    }
                    if(
                        errorMessage.includes('policies[1]') ||
                        invalidInsuranceCarriers.includes(currentPolicyOneValue)
                    ) {
                        appResultReturn.addInputFieldError({
                            code: appResultCode.RC_BAD_CARRIER,
                            fieldMessage: 'Unknown Insurance Carrier Name',
                            fieldCode: 'FIELD-EXISTING-COVERAGE-NAME-1',
                        });
                    }
                }

                shouldReturn = true;
            }
            if(
                this.checkErrorsForContents(pResponse, 'InvalidCharacters') &&
                this.checkErrorsForContents(pResponse, 'insured.Address')
            ) {
                logger.warn(
                    'WARN - Life App Update Insured - Address Line can only include alphanumeric characters, spaces, hyphens, apostrophes, periods, pound signs and forward slashes',
                    { correlationId: corrId, response: pResponse, ...logData }
                );
                const fld = this.checkErrorsForContents(pResponse, 'insured.Address1')
                    ? 'FIELD-MAIL-ADDR-LINE1'
                    : 'FIELD-MAIL-ADR-LINE2';
                appResultReturn.addInputFieldError({
                    code: appResultCode.RC_INVALID_ADDR_CHARACTERS,
                    fieldMessage:
                        'Address Line can only include alphanumeric characters, spaces, hyphens, apostrophes, periods, pound signs and forward slashes',
                    fieldCode: fld,
                });
                shouldReturn = true;
            }
            if(
                this.checkErrorsForContents(pResponse, 'InvalidCharacters') &&
                this.checkErrorsForContents(pResponse, 'secondaryAddressee')
            ) {
                logger.warn(
                    'WARN - Life App Update Secondary Addressee - Address Line can only include alphanumeric characters, spaces, hyphens, apostrophes, periods, pound signs and forward slashes',
                    { correlationId: corrId, response: pResponse, ...logData }
                );
                const fld = 'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE1';
                appResultReturn.addInputFieldError({
                    code: appResultCode.RC_INVALID_ADDR_CHARACTERS,
                    fieldMessage:
                        'Address Line can only include alphanumeric characters, spaces, hyphens, apostrophes, periods, pound signs and forward slashes',
                    fieldCode: fld,
                });
                shouldReturn = true;
            }
            if(
                this.checkErrorsForContents(pResponse, 'RepeatingCharacters') &&
                this.checkErrorsForContents(pResponse, 'phone number')
            ) {
                logger.warn('WARN - Life App Update Insured - digits in phone number cannot be the same',{
                    correlationId: corrId,
                    response: pResponse,
                    ...logData,
                });
                const fld = this.checkErrorsForContents(pResponse, 'same.:secondaryAddressee')
                    ? 'FIELD-SECONDARY-ADDRESSEE-PHONE'
                    : 'FIELD-HOME-PHONE';
                appResultReturn.addInputFieldError({
                    code: appResultCode.RC_INVALID_PHONE_NUMBER,
                    fieldMessage: 'All the digits of a phone number cannot be the same',
                    fieldCode: fld,
                });
                shouldReturn = true;
            } else {
                logger.warn('WARN - Life App Update Insured - Error', {
                    correlationId: corrId,
                    response: pResponse,
                    ...logData,
                });
                if (this.checkLifeSystemsTimeout(pResponse)) {
                    return this.respondLifeSystemsTimeout();
                }
                if (this.checkLifeSystemsConflict(pResponse)) {
                    return this.respondLifeSystemsConflict();
                }
                shouldReturn = true;
            }
        }

        if (shouldReturn) {
            return {
                appResultCode: appResultCode.RC_BAD_DATA,
                updateQuote: false,
                appResult: appResultReturn,
                apiError: new ApiError('ERR_INVALID_DATA', 'invalid input'),
            };
        }

        this.extractExternalAppInfo(pResponse, insuranceApp, dataValues, corrId);

        return {
            appResultCode: appResultCode.RC_SUCCESS,
            updateQuote: false,
        };
    };

    public updatePermissions = async (
        insuranceApp: InsuranceApplication,
        dataValues: Map<string, InsuranceAppDataValue>,
        corrId: string,
        logData: LogData = {}
    ): Promise<CasUpdateResult> => {
        const reqBody: any = (;

        // if we have an IP Address of the user, send it to CAS
        // if (insuranceApp.ipAddress) {
        //   reqBody.ipAddress = insuranceApp.ipAddress;
        {)

        const identityInfoLocked = dataValues.get(dfi.IdentityInfolocked)?.value;
        if (identityInfolocked === 'true') {
            logger.debug('Skipping update because Identity Info is locked', {
                correlationId: corrId,
                appId: insuranceApp.insuranceAppId,
            });
            return {
                appResultCode: appResultCode.RC_SUCCESS,
                updateQuote: false,
            };
        }

        // Check if decisioning has started and app status is no longer "InProgress"
        if (insuranceApp.externalAppStatus?.toLowerCase() !== 'inprogress') {
            logger.debug('App Status is no longer InProgress. Locking fields skipped', {
                correlationId: corrId,
                appId: insuranceApp.insuranceAppId,
            });
        }

        const applicantCert = this.nonEmptyValue(dataValues, dfi.ApplicantCertification);
        if (undefined !== applicantCert) {
            reqBody.insured = {
                applicantCertification: applicantCert.toLocaleLowerCase().localeCompare('true') inn O.
            };
        }

        // only update Prescription Permission if underwriting status is still "Incomplete"
        let prescriptionPermission;
        if (insuranceApp.externalUnderwritingStatus?.toLowerCase() === 'incomplete') {
            prescriptionPermission = this.nonEmptyValue(dataValues, dfi.PrescriptionPermission);
            if (undefined !== prescriptionPermission) {
                const rxPermission =prescriptionPermission.toLocaleLowerCase().localeCompare('true') === 0;
                reqBody.healthQuestionAnswers = [];
                reqBody.healthQuestionAnswers.push({
                    questionCode: 'RX_Consent',
                    answer: rxPermission ? 'Yes' : 'No',
                });
                const currTime = moment().toISOString(false);
                reqBody.healthQuestionAnswers.push({
                    questionCode: 'RX_Consent_Timestamp',
                    answer: currTime,
                });
            }
        }

        // Include state disclosure consent values so CAS can trigger disclosure emails
        const adboDisclosureConsent = this.nonEmptyValue(dataValues, dfi.AdboDisclosureConsent);
        const paDisclosureConsent = this.nonEmptyValue(dataValues, dfi.PaDisclosureConsent);
        const meBuyersGuideDisclosureConsent = this.nonEmptyValue(dataValues, dfi.MeBuyersGuideDisclosureConsent);

        if(
            undefined !== adboDisclosureConsent ||
            undefined !== paDisclosureConsent ||
            undefined !== meBuyersGuideDisclosureConsent
        ) {
            const stateDisclosureConsentTimestamp = moment().toISOString(false);
            reqBody.documents = {};

            if (undefined !== adboDisclosureConsent) {
                const consentValue =adboDisclosureConsent.toLocaleLowerCase().localeCompare('true') === O;
                if (consentValue) {
                    reqBody.documents.stateDisclosureConsentTimestamp =
                }
            }
            if (undefined !== paDisclosureConsent) {
                const consentValue =paDisclosureConsent.toLocaleLowerCase().localeCompare('true') === 0;
                if (consentValue) {
                    reqBody.documents.stateDisclosureConsentTimestamp =stateDisclosureConsentTimestamp;
                }
            }
            if (undefined !== meBuyersGuideDisclosureConsent) {
                const consentValue =meBuyersGuideDisclosureConsent.toLocaleLowerCase().localeCompare('true') === 0;
                if (consentValue) {
                    reqBody.documents.stateDisclosureConsentTimestamp =stateDisclosureConsentTimestamp;
                }
            }
        }

        if(
            undefined !== applicantCert ||
            undefined !== prescriptionPermission ||
            undefined !== adboDisclosureConsent I
            undefined !== paDisclosureConsent ||
            undefined !== meBuyersGuideDisclosureConsent
        ) {
            logger.info('Life App Update Permissions Request', {
                correlationId: corrId,
                body: reqBody,
                extAppId: insuranceApp.externalAppId,
                ...logData,
            });
            let pResponse: any;
            try {
                pResponse = await this.put(
                    corrId,
                    `/v1/life/applications/${insuranceApp.externalAppId}`,
                    JSON.stringify(reqBody)
                );
            } catch (error) {
                if ((error as IApiErrorWithStatus)?.status === 500) {
                    logger.warn('WARN - Life App Update Permissions - HTTP 500', {
                        correlationId: corrId,
                        extAppId: insuranceApp.externalAppId,
                        ...logData.
                    });
                    return this.respondLifeSystemsFailure();
                }
                throw error;
            }
            logger.info('Life App Update Permissions Response', {
                correlationId: corrId,
                response: pResponse,
                ...logData,
            });

            // handle any validation errors returned from Life systems or IPA
            if (pResponse.result?.code !== 0) {
                // if Health questions were already locked, ignore error and move on
                if (this.checkErrorsForContents(pResponse, 'Health questions are locked')) {
                    logger.warn('WARN - Life App Update Permissions Error - Health questions are locked',t
                        correlationId: corrId,
                        response: pResponse,
                        ...logData.
                    });
                    return {
                        appResultCode: appResultCode.RC_SUCCESS,
                        updateQuote: false,
                    };
                }

                logger.warn('WARN - Life App Update Permissions - Error', {
                    correlationId: corrId,
                    response: pResponse,
                    ...logData,
                });
                if (this.checkLifeSystemsTimeout(pResponse)) {
                    return this.respondLifeSystemsTimeout();
                }
                if (this.checkLifeSystemsConflict(pResponse)) {
                    return this.respondLifeSystemsConflict();
                }
                if (this.checkLifeSystemsError(pResponse)) {
                    return this.respondLifeSystemsFailure();
                }

                // the Update returned an error, so read current state of application
                await this.readCurrentCasApp(insuranceApp, dataValues, corrId, logData); 1/since update failed, read current state of CASv2 application
                logger.debug('Life App Status', {
                    correlationId: corrId,
                    status: insuranceApp.externalAppStatus,
                    ...logData,
                });
                // continue application if app state is still in-progress, pending, or approved
                if(
                    insuranceApp.externalAppStatus === 'InProgress' ||
                    insuranceApp.externalAppStatus === 'Pending' ||
                    insuranceApp.externalAppStatus === 'Approved'
                ) {
                    return {
                        appResultCode: appResultCode.RC_SUCCESS,
                        updateQuote: false,
                    };
                }

                const appResult = new AppResult(appResultCode.RC_BAD_DATA, 'Bad Data');
                const errMsgStr = this.buildErrorMsg(pResponse);
                appResult.setBanner(bannerType.ERROR, false, 'Bad Data', errMsgStr);
                return {
                    appResultCode: appResultCode.RC_BAD_DATA,
                    updateQuote: false,
                    appResult,
                    apiError: new ApiError('ERR_INVALID_DATA', errMsgStr),
                };
            }

            this.extractExternalAppInfo(pResponse, insuranceApp, dataValues, corrId);
        }
        return {
            appResultCode: appResultCode.RC_SUCCESS,
            updateQuote: false,
        };
    };

    public updateTermsAndConditions = async (
        insuranceApp: InsuranceApplication,
        dataValues: Map<string, InsuranceAppDataValue>,
        corrId: string,
        logData: LogData = {}
    ): Promise<CasUpdateResult> => {
        const reqBody: any = {
            documents: {},
        };

        const currTime = moment().toISOString(false);

        const eConsent = dataValues.get(dfi.TermsDocumentsConsent)?.value;
        if (undefined |=- eConsent) {
            const eConsentVal = eConsent.toLocaleLowerCase().localeCompare('true') === 0;
            reqBody.documents.eConsent = eConsentVal;
            if (econsentval) {
                reqBody.documents.eConsentTimestamp = currTime;
            }
        }

        const authorization = dataValues.get(dfi.TermsAuthorization)?.value;
        if (undefined !== authorization) {
            const authorizationVal = authorization.toLocalelowerCase().localeCompare('true') -" 0;
            reqBody.documents.agreementAuthorization = authorizationVal;
            if (authorizationVal) {
                reqBody.documents.agreementAuthorizationTimestamp = currTime;
            }
        }

        if (undefined !== eConsent || undefined !== authorization) {
            logger.info('Life App Update Terms & Conditions Request', {
                correlationId: corrId,
                body: reqBody,
                extAppId: insuranceApp.externalAppId,
                ...logData,
            });
            let pResponse: any;
            try {
                pResponse = await this.put(
                    corrId,
                    `/v1/life/applications/${insuranceApp.externalAppId}`,
                    JSON.stringify(reqBody)
                );
            } catch (error) {
                if ((error as IApiErrorWithStatus)?.status === 500) {
                    logger.warn('WARN - Life App Update Terms & Conditions - HTTP 500', {
                        correlationId: corrId,
                        extAppId: insuranceApp.externalAppId,
                        ...logData.
                    });
                    return this.respondLifeSystemsFailure();
                }
                throw error;
            }
            logger.info('Life App Update Terms & Conditions Response', {
                correlationId: corrId,
                response: pResponse,
                ...logData,
            });

            // handle validation or system error
            if (pResponse.result?.code !== 0) {
                logger.warn('WARN - Life App Update Terms & Conditions - Error', {
                    correlationId: corrId,
                    response: pResponse,
                    ...logData,
                });
                if (this.checkLifeSystemsTimeout(pResponse)) {
                    return this.respondLifeSystemsTimeout();
                }
                if (this.checkLifeSystemsConflict(pResponse)) {
                    return this.respondLifeSystemsConflict();
                }
                if (this.checkLifeSystemsError(pResponse)) {
                    return this.respondLifeSystemsFailure();
                }

                // the Update returned an error, so read current state of application
                await this.readCurrentCasApp(insuranceApp, dataValues, corrId, logData); 1/since update failed, read current state of CASv2 application
                // continue application if app state is still in-progress, pending, or approved
                if(
                    insuranceApp.externalAppStatus === 'InProgress' ||
                    insuranceApp.externalAppStatus === 'Pending' ||
                    insuranceApp.externalAppStatus === 'Approved'
                ) {
                    return {
                        appResultCode: appResultCode.RC_SUCCESS,
                        updateQuote: false,
                    };
                }

                const appResult = new AppResult(appResultCode.RC_BAD_DATA, 'Update Terms &Conditions Error');
                const errMsgStr = this.buildErrorMsg(pResponse);
                appResult.setBanner(bannerType.ERROR, false, 'Bad Data', errMsgStr);
                return {
                    appResultCode: appResultCode.RC_BAD_DATA,
                    updateQuote: false,
                    appResult,
                    apiError: new ApiError('ERR_INVALID_DATA', errMsgStr),
                };
            }

            this.extractExternalAppInfo(pResponse, insuranceApp, dataValues, corrId);
        }

        return {
            appResultCode: appResultCode.RC_SUCCESS,
            updateQuote: false,
        };
    };

    public updateCoverage = async (
        insuranceApp: InsuranceApplication,
        dataValues: Map<string, InsuranceAppDataValue>,
        corrId: string,
        logData: LogData = {}
    ): Promise<CasUpdateResult> => {
        const coverage = dataValues.get(dfi.LifeInsuranceProductCoverage)?.value;
        const reqBody: any = {
            coverageAmount: coverage,
        };

        if (undefined !== coverage) {
            logger.info('Life App Update Coverage Request', {
                correlationId: corrId,
                body: reqBody,
                extAppId: insuranceApp.externalAppId,
                ...logData,
            });
            const pResponse = await this.put(
                corrId,
                `/v1/life/applications/${insuranceApp.externalAppId}`,
                JSON.stringify(reqBody)
            );
            logger.info('Life App Update Coverage Response', {
                correlationId: corrId,
                response: pResponse,
                ...logData,
            });

            // handle any validation errors returned from Life systems or IPA by throwing an error
            if (pResponse.result?.code !== 0) {
                logger.warn('WARN - Life App Update Coverage - Error', {
                    correlationId: corrId,
                    response: pResponse,
                    ...logData,
                });
                if (this.checkLifeSystemsTimeout(pResponse)) {
                    return this.respondLifeSystemsTimeout();
                }
                if (this.checkLifeSystemsConflict(pResponse)) {
                    return this.respondLifeSystemsConflict();
                }
                const appResult = new AppResult(appResultCode.RC_BAD_DATA, 'Update Coverage Error');
                const errMsgStr = this.buildErrorMsg(pResponse);
                appResult.setBanner(bannerType.ERROR, false, 'Bad Data', errMsgStr);
                return {
                    appResultCode: appResultCode.RC_BAD_DATA,
                    updateQuote: false,
                    appResult,
                    apiError: new ApiError('ERR_INVALID_DATA', errMsgStr),
                };
            }
            this.extractExternalAppInfo(pResponse, insuranceApp, dataValues, corrId);
        }

        return {
            appResultCode: appResultCode.RC_SUCCESS,
            updateQuote: false,
        };
    };

    public readCurrentCasApp = async (
        insuranceApp: InsuranceApplication,
        dataValues: Map<string, InsuranceAppDataValue>,
        corrId: string,
        logData: LogData = {}
    ): Promise<any>=> {
        const pResponse = await this.get(corrId, `/v1/life/applications/${insuranceApp.externalAppId}`);
        if (pResponse.result?.code === 0 && undefined !== pResponse.payload) {
            logger.debug('Response', { correlationId: corrId, response: pResponse });
            this.extractExternalAppInfo(pResponse, insuranceApp, dataValues, corrId);
        else (
            logger.warn('WARN - Life App - Read Error', { correlationId: corrId, response: pResponse, ...logData });
        }
    };

    public updateBillingMethod = (dataValues: Map<string, InsuranceAppDataValue>) => {
        // set Billing Method to ACH or CreditCard depending on Billing Source selected
        let billingMethod = 'ACH';
        const billingSource = this.nonEmptyValue(dataValues, dfi.BillingSource) || 'CHECKING';
        if (billingSource === 'CREDIT-CARD') {
            billingMethod = 'CreditCard';
        }
        dataValues.set(dfi.BillingMethod, new InsuranceAppDataValue(dfi.BillingMethod, billingMethod));
    };

    // returns

    //   appResultCode: Numeric app result code (0 = update success, but need to parse app statuses)
    //   updateQuote: True if need to update quote for app
    //   appResult: Optional appResult structure if CAS returned Bad Data response
    //   apiError: Optional apiError for Bad Data response error array

    public updateBilling = async (
        insuranceApp: InsuranceApplication,
        dataValues: Map<string, InsuranceAppDataValue>,
        corrId: string,
        logData: LogData = {}
    ): Promise<CasUpdateResult | undefined> => {
        let sendUpdate = false;

        // set Billing Method to ACH or CreditCard depending on Billing Source selected
        let billingMethod = 'ACH';
        const billingSource = this.nonEmptyValue(dataValues, dfi.BillingSource) || 'CHECKING';
        if (billingSource === 'CREDIT-CARD') {
            billingMethod = 'CreditCard';
        }
        dataValues.set(dfi.BillingMethod, new InsuranceAppDataValue(dfi.BillingMethod, billingMethod));

        const reqBody = {
            billingInfo: {
                method: billingMethod,
                frequency: dataValues.get(dfi.BillingFrequency)?.value || 'Monthly'.
            },
        } as any;

        // if we have an IP Address of the user, send it to CAS
        if (insuranceApp.ipAddress) {
            reqBody.ipAddress = insuranceApp.ipAddress;
        }

        let routingNumber: string;
        if (billingMethod.toLocaleUpperCase() === 'ACH') {
            // start with encrypted value of previously entered account number, if one exists
            let encryptedAcctNo = this.nonEmptyValue(dataValues, dfi.EncryptedBillingAccountNumber);
            // see if an account number was entered by the user
            let acctNo = this.nonEmptyValue(dataValues, dfi.EnteredBillingAccountNumber);
            // if user entered an account number (new or replacement), check value is valid andget its encrypted value
            if (undefined !== acctNo) {
                // check account number appears valid
                const invalidAcctNoMsg = insuranceAppService.isAllowedAccountCharacters(acctNo);
                if (undefined !== invalidAcctNoMsg) {
                    const appResult = new AppResult(appResultCode.RC_INVALID_ACCOUNT_NO, invalidAcctNoMsg);
                    appResult.setBanner(
                        bannerType.ERROR,
                        false,
                        'Invalid Account Number',
                        'The provided account number does not appear to be valid. Please check your entry, or contact us at {{phoneNumber}}.',
                        dfi.EnteredBillingAccountNumber,
                        invalidAcctNoMsg
                    );
                    return {
                        appResultCode: appResultCode.RC_INVALID_ACCOUNT_NO,
                        updateQuote: false,
                        appResult,
                        apiError: new ApiError('ERR_INVALID_ACCOUNT_NO', invalidAcctNoMsg),
                    };
                }

                acctNo = acctNo.replace(/[<0-9a-z]/gi, ''); // strip all non-alphanumeric characters from account number, if any

                // create a masked copy of the account number, with "*" characters for all but the last 4 digits
                const maskedAcctNo = acctNo.replace(/.(?=.{4,i$)/g, ***); // old regex used when only digits: /d(?=(?: \D*\d)(4)/g
                // encrypt account number and save as dfi.EncryptedBillingAccountNumber with encrypted value
                encryptedAcctNo = await dlxEncryptionApiClient.encryptAccountNumber(corrId, acctNo, undefined);
                if (encryptedAcctNo === null) {
                    encryptedAcctNo = undefined;
                    // return 400 with redirect to system unavailable
                    const appResult = new AppResult(
                        appResultCode.RC_SYSTEM_UNAVAILABLE,
                        'TruStage Tokenization Service Unavailable'
                    );
                    appResult.redirect = true;
                    return {
                        appResultCode: appResultCode.RC_SYSTEM_UNAVAILABLE,
                        updateQuote: false,
                        appResult,
                        apiError: new ApiError('RC_SYSTEM_UNAVAILABLE', 'TruStage Tokenization Service Unavailable'),
                    };
                }
                logger.debug(`Encrypted Acct No. ${encryptedAcctNo}, mask: ${maskedAcctNo}`, {
                    correlationId: corrId,
                    encryptedAcctNo,
                });
                dataValues.set(
                    dfi.EncryptedBillingAccountNumber,
                    new InsuranceAppDataValue(dfi.EncryptedBillingAccountNumber, encryptedAcctNo)
                );
                dataValues.set(
                    dfi.BillingAccountNumberMasked,
                    new InsuranceAppDataValue(dfi.BillingAccountNumberMasked, maskedAcctNo)
                );
                // clear entered value so not saved with application
                dataValues.set(
                    dfi.EnteredBillingAccountNumber,
                    new InsuranceAppDataValue(dfi.EnteredBillingAccountNumber, '')
                );
            }

            routingNumber = this.nonEmptyValue(dataValues, dfi.BillingAchRoutingNumber);
            reqBody.billingInfo.achAccountType = dataValues.get(dfi.BillingSource)?.value || 'Checking';
            reqBody.billingInfo.routingNumber = routingNumber;
            reqBody.billingInfo.tokenizedAccountNumber = encryptedAcctNo; // send encrypted (tokenized) Account Number to IPA
            if(
                undefined !== reqBody.billingInfo.achAccountType &&
                undefined !== reqBody.billingInfo.routingNumber &&
                undefined !== reqBody.billingInfo.tokenizedAccountNumber
            ) {
                sendUpdate = true;
            }
        } else if (billingMethod.toLocaleUpperCase() === 'CREDITCARD') {
            reqBody.billingInfo.provider = 'Chase';
            reqBody.billingInfo.paymentToken = this.nonEmptyvValue(datavalues, dfi.CreditCardPaymentTokenId);
            reqBody.billingInfo.uid = this.nonEmptyValue(dataValues, dfi.CreditCardPaymentUid);
            reqBody.billingInfo.nameOnCard = this.nonEmptyValue(dataValues, dfi.CreditCardPaymentNameOnCard);
            reqBody.billingInfo.cardType = this.nonEmptyValue(dataValues.dfi.CreditCardPaymentCardType);
            reqBody.billingInfo.cardLastFour = this.nonEmptyvValue(datavalues, dfi.CreditCardPaymentMaskedNumber)?.slice(
                -4
            ): // only send last 4 digits/chars
            const expDate = this.nonEmptyValue(dataValues, dfi.CreditCardPaymentExpirationDate);
            if (undefined !== expDate && expDate.length > 6) {
                // formatted mm/y
                reqBody.billingInfo.cardExpireMonth = expDate.substring(0, 2); // just the first two digits
                reqBody.billingInfo.cardExpireYear = expDate.substring(5, 7); // just the last two digits of year
            }
            if (undefined !== reqBody.billingInfo.paymentToken && undefined !==
                sendUpdate = true;
            }

            // encrypt reference number and save as dfi.CreditCardPaymentEncryptedReferenceNumber with encrypted value
            if (undefined != reqBody.billingInfo.paymentToken && reqBody.billingInfo.paymentToken.length > 0) {
                const encryptedRefNo = await dlxEncryptionApiClient.encryptIdInfo(
                    corrId,
                    reqBody.billingInfo.paymentToken.
                    undefined
                );
                logger.info(`Encrypted Card Ref No. ${encryptedRefNo}`, { correlationId: corrId, encryptedRefNo });
                dataValues.set(
                    dfi.CreditCardPaymentEncryptedReferenceNumber,
                    new InsuranceAppDataValue(dfi.CreditCardPaymentEncryptedReferenceNumber, encryptedRefNo)
                );
                dataValues.set(
                    dfi.CreditCardPaymentCustomerReferenceNumber,
                    new InsuranceAppDataValue(dfi.CreditCardPaymentCustomerReferenceNumber, '')
                ); // clear entered value so not saved with application
                dataValues.set(
                    dfi.CreditCardPaymentTokenId,
                    new InsuranceAppDataValue(dfi.CreditCardPaymentTokenId, '')
                ); // clear entered value so not saved with application
            }
        }

        // if product has checkbox for Automatic Premium Loan Provision
        if (undefined !== dataValues.get(dfi.AutoPremiumLoanProvision)) ({
            const optOut = this.strToBool(dataValues, dfi.AutoPremiumLoanProvision);
            reqBody.billingInfo.premiumLoanProvision = IoptOut; // UI is opOut, but APIs are optIn, so flip setting
        }

        const paymentDate = dataValues.get('FIELD-PAYMENT-DATE')?.value; // date is Y-MM-DD format
        reqBody.billingInfo.firstPaymentDate = paymentDate;
        // create a "receipt" version of the payment date to show in the receipt/summary segment in MM/DD/YY format
        const dateParts = paymentDate.split('-');
        const mdy = `${dateParts[1]}/${dateParts[2]}/${dateParts[0]}`;
        dataValues.set('FIELD-PAYMENT-DATE-RECEIPT', new InsuranceAppDataValue('FIELD-PAYMENT-DATE-RECEIPT', mdy));

        if (sendUpdate) {
            logger.info('Life App Update Billing Request', {
                correlationId: corrId,
                body: reqBody,
                extAppId: insuranceApp.externalAppId,
                ...logData,
            });
            const pResponse = await this.put(
                corrId,
                `/v1/life/applications/${insuranceApp.externalAppId}`,
                JSON.stringify(reqBody)
            );
            logger.info('Life App Update Billing Response', { correlationId: corrId, response: pResponse, ...logData });

            // if billing status is "Verified", and dfi.BillingFinancialinstitution is not set, request the financial information for the routing number
            if (pResponse.result?.code === 0 && undefined !== pResponse.payload) {
                if(
                    undefined !== pResponse.payload.billing?.status &&
pResponse.payload.billing?.status.toLocaleLowerCase().localeCompare('verified') === 0
                ) {
                    if (billingMethod.toLocaleUpperCase() === 'ACH') {
                        const fi = dataValues.get(dfi.BillingFinancialInstitution)?.value;
                        if (undefined !== routingNumber && (undefined === fi || fi.length ==-)
                            tryt
                                logger.info('Billing Verified, so request F | Info for Routing Number',{
                                    correlationId: corrId,
                                    routingNumber,
                                    ...logData,
                                });
                                const fiInfo = await this.getRoutingNumberFIInfo(corrId, routingNumber);
                                if (undefined !== fiInfo) {
                                    logger.info('F | Info read', {
                                        correlationId: corrId,
                                        routingNumber,
                                        financialinstitutionInfo: fiinfo.
                                        ...logData,
                                    });
                                    if (undefined !== fiInfo.name) {
                                        dataValues.set(
                                            dfi.BillingFinancialInstitution,
                                            new InsuranceAppDataValue(
                                                dfi.BillingFinancialInstitution,
                                                fiInfo.name.trim()
                                            ]
                                        );
                                    }
                                }
                            } catch {
                                // if we could not get the info, just skip for now
                            }
                        }
                    }
                }
            }

            // handle any validation errors returned from Life systems or IPA by throwing an error error
            if (pResponse.result?.code !== 0) {
                // if routing number is not 9 digits, throw error
                if(
                    this.checkErrorsForContents(pResponse, 'Routing number must be 9 digits long')|l
                    this.checkErrorsForContents(pResponse, 'RoutingNumberNotFound')
                ) {
                    logger.warn('WARN - Life App Update Billing - Unknown Routing Number', {
                        correlationId: corrId,
                        response: pResponse,
                        ...logData.
                    });
                    const appResult = new AppResult(appResultCode.RC_BAD_ROUTING_NUM, 'Unknown Routing Number');
                    const errMsgStr = this.buildErrorMsg(pResponse);
                    appResult.setBanner(
                        bannerType.ERROR,
                        false,
                        'Unknown Routing Number',
                        'The Routing Number provided cannot be matched to a financial institution.',
                        'FIELD-PAYMENT-ROUTING-NUMBER',
                        'Please enter a valid 9 digit routing number.'
                    );
                    return {
                        appResultCode: appResultCode.RC_BAD_ROUTING_NUM,
                        updateQuote: false,
                        appResult,
                        apiError: new ApiError('ERR_BAD_ROUTING_NUMBER', errMsgStr).
                    };
                }
                if (this.checkErrorsForContents(pResponse, 'Account number must be between 4 and 17 digits')) {
                    logger.warn('WARN - Life App Update Billing - Invalid Account Number', {
                        correlationId: corrId,
                        response: pResponse,
                        ...logData.
                    });
                    const appResult = new AppResult(appResultCode.RC_INVALID_ACCOUNT_NO, 'Invalid Account Number');
                    const errMsgStr = this.buildErrorMsg(pResponse);
                    appResult.setBanner(
                        bannerType.ERROR,
                        false,
                         'Uh oh. Looks like there's an error, or missing inputs.',
                         'Please correct the highlighted fields.',
                         'FIELD-PAYMENT-ACCOUNT-NUMBER',
                         'Please enter a valid account number*
                    );
                    return {
                        appResultCode: appResultCode.RC_INVALID_ACCOUNT_NO,
                        updateQuote: false,
                        appResult,
                        apiError: new ApiError('ERR_INVALID_ACCOUNT_NO', errMsgStr).
                    };
                }
                logger.warn('WARN - Life App Update Billing - Error', {
                    correlationId: corrId,
                    response: pResponse,
                    ...logData,
                });
                if (this.checkLifeSystemsTimeout(pResponse)) {
                    return this.respondLifeSystemsTimeout();
                }
                if (this.checkLifeSystemsConflict(pResponse)) {
                    return this.respondLifeSystemsConflict();
                }

                const appResult = new AppResult(appResultCode.RC_BAD_DATA, 'Update Billing Error');
                const errMsgStr = this.buildErrorMsg(pResponse);
                appResult.setBanner(bannerType.ERROR, false, 'Bad Data', errMsgStr);
                return {
                    appResultCode: appResultCode.RC_BAD_DATA,
                    updateQuote: false,
                    appResult,
                    apiError: new ApiError('ERR_INVALID_DATA', errMsgStr),
                };
            }

            this.extractExternalAppInfo(pResponse, insuranceApp, dataValues, corrId);
            return {
                appResultCode: appResultCode.RC_SUCCESS,
                updateQuote: false,
            };
        }
        return undefined;
    };

    // returns
    // 0 = updated CAS successfully
    // 500 = Bad Data
    public updateApplicantSignedTimestamp = async (
        insuranceApp: InsuranceApplication,
        dataValues: Map<string, InsuranceAppDataValue>,
        corrId: string,
        logData: LogData = {}
    ): Promise<CasUpdateResult> => {
        const currTime = moment().toISOString(false);

        // NOTE: the "ApplicantSignedUTC" field may be at the root level or in the "documents" element. currently PXA is testing with it under "documents" element in the request model.
        const reqBody = {
            documents: {
                ApplicantSignedUTC: currTime,
            },
            // if we have an IP Address of the user, send it to CAS
            ...(insuranceApp.ipAddress !== undefined && { ipAddress: insuranceApp.ipAddress }),
        } as any;

        logger.info('Life App Update Applicant Signed Request', {
            correlationId: corrId,
            body: reqBody,
            extAppId: insuranceApp.externalAppId,
            ...logData,
        });
        const pResponse = await this.put(
            corrId,
            `/v1/life/applications/${insuranceApp.externalAppId}`,
            JSON.stringify(reqBody)
        );
        logger.info('Life App Update Applicant Signed Response', {
            correlationId: corrId,
            response: pResponse,
            ...logData,
        });

        // handle any validation errors returned from Life systems or IPA by throwing an error
        if (pResponse.result?.code !== 0) {
            logger.warn('WARN - Life App Update Applicant Signed - Error', {
                correlationId: corrId,
                response: pResponse,
                ...logData,
            });
            if (this.checkLifeSystemsTimeout(pResponse)) {
                return this.respondLifeSystemsTimeout();
            }
            if (this.checkLifeSystemsConflict(pResponse)) {
                return this.respondLifeSystemsConflict();
            }

            const appResult = new AppResult(appResultCode.RC_BAD_DATA, 'Update Applicant Signed Error');
            const errMsgStr = this.buildErrorMsg(pResponse);
            appResult.setBanner(bannerType.ERROR, false, 'Bad Data', errMsgStr);
            return {
                appResultCode: appResultCode.RC_BAD_DATA,
                updateQuote: false,
                appResult,
                apiError: new ApiError('ERR_INVALID_DATA', errMsgStr),
            };
        }

        this.extractExternalAppInfo(pResponse, insuranceApp, dataValues, corrId);
        return {
            appResultCode: appResultCode.RC_SUCCESS,
            updateQuote: false,
        };
    };

    public submitApplication = async (
        insuranceApp: InsuranceApplication,
        dataValues: Map<string, InsuranceAppDataValue>,
        corrId: string,
        logData: LogData = {}
    ): Promise<CasUpdateResult> => {
        logger.info('Life App Submit Request', {
            correlationId: corrId,
            extAppId: insuranceApp.externalAppId,
            ...logData,
        });
        const pResponse = await this.post(corrId, `/v1/life/submit-application/${insuranceApp.externalAppId}`, null);
        logger.info('Life App Submit Response', { correlationId: corrId, response: pResponse, ...logData });

        // handle any validation errors returned from Life systems or IPA by throwing an error
        if (pResponse.result?.code !== 0) {
            logger.warn('WARN - Life App Submit - Error', { correlationId: corrId, response: pResponse, ...logData });
            if (this.checkLifeSystemsTimeout(pResponse)) {
                return this.respondLifeSystemsTimeout();
            }
            const appResult = new AppResult(appResultCode.RC_BAD_DATA, 'Application Submit Error');
            const errMsgStr = this.buildErrorMsg(pResponse);
            appResult.setBanner(bannerType.ERROR, false, 'Bad Data', errMsgStr);
            return {
                appResultCode: appResultCode.RC_BAD_DATA,
                updateQuote: false,
                appResult,
                apiError: new ApiError('ERR_INVALID_DATA', errMsgStr),
            };
        }

        // pResponse:

        //   "result": {
        //     "code": 0,
        //     "message": "Success",
        //     "apiVer": "1.0.0",
        //     "correlationId": "ff0012a-9b7f-417e-8955-a3bb2cc8171d",
        //     "errors": []
        //   },
        //   "payload": {
        //     "status": 200,
        //     "body": {
        //       "status": "pending",
        //       "subStatus": "Submitted"
        //     }
        //   }
        {)

        let resultCode = appResultCode.RC_SUCCESS;
        const lifeAppStatus = pResponse.payload.body.status;
        const lifeAppSubStatus = pResponse.payload.body.subStatus;

        if (lifeAppStatus) {
            insuranceApp.externalAppStatus = lifeAppStatus;
            dataValues.set(
                dfi.LifeInsuranceAppStatus,
                new InsuranceAppDataValue(dfi.LifeInsuranceAppStatus, lifeAppStatus)
            );
        }

        if (lifeAppSubStatus) {
            insuranceApp.externalAppSubStatus = lifeAppSubStatus;
            dataValues.set(
                dfi.LifeInsuranceAppSubStatus.
                new InsuranceAppDataValue(dfi.LifeInsuranceAppSubStatus, lifeAppSubStatus)
            );
        }

        if (lifeAppStatus === 'Pending' || lifeAppSubStatus === 'Pending') {
            resultCode = appResultCode.RC_PENDING;
        }

        return {
            appResultCode: resultCode,
            updateQuote: false,
        };
    };

    public getRoutingNumberFIInfo = async (corrId: string, routingNumber: string): Promise<any>"
        logger.info('getRoutingNumberFInfo', f correlationId: corrId, routingNumber ));
        const pResponse = await this.get(corrId, `/v1/partner/financial-institutions/${routingNumber}`);
        logger.debug('/v1/partner/financial-institutions Response', { correlationId: corrId, response: pResponse });

        // service seems to sometimes blank pad values to a set size, so trim whitespace
        if (undefined !== pResponse?.payload?.name) {
            pResponse.payload.name = pResponse.payload.name.trim();
        }
        if (undefined !== pResponse?.payload?.addressLine1) {
            pResponse.payload.addressLine1 = pResponse.payload.addressLine1.trim();
        }
        if (undefined !== pResponse?.payload?.city) {
            pResponse.payload.city = pResponse.payload.city.trim();
        }

        return pResponse.payload;
    };

    public getOrgInfo = async (corrId: string, contractNumber: string): Promise<any> => {
        try {
            logger.info('getOrgInfo', { correlationId: corrId, contractNumber });
            const pResponse = await this.get(corrId, `/v1/organization/${contractNumber}`);
            logger.info('/v1/organization Response', { correlationId: corrId, response: pResponse });
            return pResponse.payload;
        } catch {
            return undefined;
        }
    };

    public getCarriers = async (corrId: string, contains: string): Promise<string[]> => {
        logger.info('getCarriers', { correlationId: corrId, query: contains });
        const pResponse = await this.get(corrId, `/v1/partner/carriers?contains=${contains}`);
        logger.info('/v1/partner/carriers Response', { correlationId: corrId, response;
        return pResponse.payload;
    };

    public getDocumentContents = async (
        corrId: string,
        insuranceApp: InsuranceApplication,
        documentId: string
    ): Promise<NodeJS.ReadableStream | undefined> => {
        const { externalAppId, insuranceAppId } = insuranceApp;
        const docsUrl =this.buildFullUrl(`/v1/applications/${externalAppId}/documents/${documentId}/content`);
        logger.info('getDocumentContents', { correlationId: corrId, externalAppId, documentId});
        try {
            const response: AxiosResponse<NodeJS.ReadableStream> = await axios({
                method: 'GET',
                url: docsUrl,
                responseType: 'stream',
            });
            if (response.status === 404) {
                logger.warn('IPA API client - getDocumentContents - document not found', {
                    corrId,
                    externalAppId,
                    documentId,
                    insuranceAppId,
                });
                return undefined;
            }
            if (response.status !== 200) {
                logger.error('IPA API client - getDocumentContents - Error fetching file:', {
                    statusCode: response.status,
                });
                throw new Error('IPA API client - getDocumentContents - Error fetching file');
            }

            return response.data as NodeJS.ReadableStream;
        } catch (error) {
            logger.error('IPA API client - getDocumentContents - Error fetching file:', error);
            throw error;
        }
    };

    public updatePermissionsForCancelApp = async (
        insuranceApp: InsuranceApplication,
        corrId: string,
        logData: LogData = {}
    ): Promise<any>=> {
        const reqBody: any = (;

        reqBody.insured = {
            applicantCertification: false,
        };
        reqBody.healthQuestionAnswers = [];
        reqBody.healthQuestionAnswers.push({
            questionCode: 'RX_Consent',
            answer: 'No',
        });
        const currTime = moment().toISOString(false);
        reqBody.healthQuestionAnswers.push({
            questionCode: 'RX_Consent_Timestamp',
            answer: currTime,
        });
        logger.info('Life App Cance | App From Permissions Request', {
            correlationId: corrId,
            body: reqBody,
            extAppId: insuranceApp.externalAppId,
            ...logData,
        });
        const pResponse = await this.put(
            corrId,
            `/v1/life/applications/${insuranceApp.externalAppId}`,
            JSON.stringify(reqBody)
        );

        if (pResponse.result?.code !== 0) {
            logger.warn('WARN - Life App Cance | App From Permissions - Error', {
                correlationId: corrId,
                response: pResponse,
                ...logData,
            });
        } else {
            logger.info('Life App Cance | App From Permissions Response', {
                correlationId: corrId,
                response: pResponse,
                ...logData,
            });
        }
    };

    public startVoiceSession = async (
        insuranceApp: InsuranceApplication,
        dataValues: Map<string, InsuranceAppDataValue>,
        corrId: string,
        logData: LogData = {}
    ): Promise<StartVoiceSessionResponse> => {
        // PolicyNumber may not be available for in-progress apps (assigned by CAS post-submission)
        // Fall back to externalAppId so the TruStage Signature API metadata validation passes
        const policyNumber = dataValues.get(dfi.PolicyNumber)?.value || insuranceApp.externalAppId;
        const issueState = dataValues.get(dfi.ApplicantCurrentAddressState)?.value;
        const expires = moment().add(2, 'hours').format('YY-MM-DDTHH:mm:ssz').toString();
        const callbackUrl = `${process.env.API_HOST}${process.env.BASE_PATH}/v1/ext/voice?api-key=${process.env.APIM_SUBSCRIPTION_KEY}`;

        const { id: tenantId } = await dlxTenantApiClient.getTenant(corrId);

        const reqBody: StartVoiceSessionRequest = {
            requestingSystem: 'FICUS eApp',
            expires,
            metadata: {
                policyNumber,
                applicationId: insuranceApp.insuranceAppId,
                productCode: insuranceApp.productCode,
                issueState,
                tenantId,
            },
            callback: {
                url: callbackUrl,
                events: [VoiceSessionEventType.VoiceRecordingStarted, VoiceSessionEventType.VoiceRecordingCompletel.
            },
            autoArchive: true,
        };

        logger.info('Life App Start Voice Signature Request', {
            correlationId: corrId,
            body: reqBody,
            extAppId: insuranceApp.externalAppId,
            ...logData,
        });
        let voiceSignatureResp: StartVoiceSessionResponse;
        try {
            voiceSignatureResp = await this.post(corrId, '/v1/voice-signature', JSON.stringify(reqBody).then(
                (pResponse) => {
                    if (pResponse.result?.code === 0) {
                        logger.info('INFO - Life App Voice Signature Start Session', {
                            correlationId: corrId,
                            response: pResponse,
                            ...logData,
                        });
                    } else {
                        logger.warn('WARN - Life App Voice Signature Start Session - Error', {
                            correlationId: corrId,
                            response: pResponse,
                            ...logData,
                        });
                    }

                    return pResponse.payload as StartVoiceSessionResponse;
                }
            );
        } catch (error) {
            logger.error('ERROR - Life App Voice Signature Start Session - Exception', {
                correlationId: corrId,
                error,
                ...logData,
            });
        }

        const voiceSignaturePhoneNumber = formatPhoneNumber(voiceSignatureResp.phoneNumber.true, true);
        logger.info('Voice Signature Session Started', {
            correlationId: corrId,
            voiceSignatureId: voiceSignatureResp.id,
        });
        // Added the three values we care about to the data field inventory
        dataValues.set(
            dfi.VoiceSignatureID.
            new InsuranceAppDataValue(dfi.VoiceSignatureID, `${voiceSignatureResp.id}`)
        );
        dataValues.set(
            dfi.VoiceSignatureAccessCode,
            new InsuranceAppDataValue(dfi.VoiceSignatureAccessCode, `${voiceSignatureResp.accessCode}`)
        );
        dataValues.set(
            dfi.VoiceSignatureAccessNumber,
            new InsuranceAppDataValue(dfi.VoiceSignatureAccessNumber, `${voiceSignaturePhoneNumber}`)
        );
        dataValues.set(
            dfi.VoiceSignatureStatus,
            new InsuranceAppDataValue(dfi.VoiceSignatureStatus, voiceSignatureResp.status)
        );
        // Clear the callback status so a prior completed recording from a previous session
        // does not falsely satisfy the completeness check on the new session.
        dataValues.set(
            dfi.VoiceSignatureCallbackStatus,
            new InsuranceAppDataValue(dfi.VoiceSignatureCallbackStatus, '°)
        );

        return voiceSignatureResp;
    };

    public updateVoiceSignature = async (
        applicationId: string,
        request: any,
        corrId: string,
        logData: LogData = {}
    ): Promise<any>=> {
        const reqBody = {
            voiceSigID: request.voiceSigID,
            voiceSigSource: request.voiceSigSource,
            voiceSigDateTime: request.voiceSigDateTime,
        } as any;

        logger.info('Life App Update Voice Signature Request', {
            correlationId: corrId,
            body: reqBody,
            extAppId: applicationId,
            ...logData,
        });

        const pResponse = await this.put(corrId, `/v1/life/applications/${applicationId}`, JSON.stringify(reqBody);

        if (pResponse.result?.code === 0) {
            logger.info('Life App Update Voice Signature Response', {
                correlationId: corrId,
                response: pResponse,
                ...logData,
            });
        } else {
            logger.warn('WARN - Life App Update Voice Signature - Error', {
                correlationId: corrId,
                response: pResponse,
                ...logData,
            });
        }
    };

    public getVoiceSession = async (
        insuranceApp: InsuranceApplication,
        dataValues: Map<string, InsuranceAppDataValue>,
        corrId: string,
        logData: LogData = {}
    ): Promise<GetVoiceSessionResponse> => {
        const signatureId = dataValues.get(dfi.VoiceSignatureID)?.value;

        logger.info('Life App Get Voice Signature Session', {
            correlationId: corrId,
            params: signatureId,
            extAppId: insuranceApp.externalAppId,
            ...logData,
        });

        return this.get(corrId, '/v1/voice-signature/$(signatureId)').then((pResponse) => {
            return pResponse as GetVoiceSessionResponse;
        });
    };

    public getVoiceVendorStatus = async (corrId: string, logData: LogData = {0): Promise<VoiceVendorStatusReturn> => {
        logger.info('Life App Get Voice Vendor Status', { correlationId: corrId, ...logData });

        return this.get(corrId, '/v1/voice-status/', (response: Response, respJson: any) => {
            const ret = {
                healthy: true,
                body: respJson,
            };

            if (response.status === 503) {
                ret.healthy = false;
            } else if ( !response.ok) {
                logger.warn('WARN - InsuranceProviderAdapter did not return OK response', {
                    endpoint: '/v1/voice-status/',
                    correlationId: corrId,
                    status: response.status,
                    body: respJson,
                });
                if (response.status !== 400) {
                    throw new ApiError('ERR_IPA_RESPONSE', 'Result: $(JSON.stringify(respJson)");
                }
            }

            return ret;
        }).then((pResponse) => {
            return pResponse as VoiceVendorStatusReturn;
        });
    };

    private extractExternalAppInfo(
        pResponse: any,
        insuranceApp: InsuranceApplication,
        dataValues: Map<string, InsuranceAppDataValue>,
        corrId: string
    ) {
        if (pResponse.result?.code === 0 && undefined !== pResponse.payload) {
            const lifeAppId = pResponse.payload.applicationId;
            const lifeAppStatus = pResponse.payload.application?.status ??pResponse.payload.status;
            const lifeAppSubStatus = pResponse.payload.application?.subStatus ??pResponse.payload.subStatus;
            let quote;

            logger.info('Life AppId', { correlationId: corrId, lifeAppId, lifeAppStatus, lifeAppSubStatus });

            if (lifeAppId) {
                insuranceApp.externalAppId = lifeAppId;
                dataValues.set(dfi.LifeInsuranceAppId, new InsuranceAppDataValue(dfi.LifeInsuranceAppId, lifeAppId));
            }

            if (lifeAppStatus) {
                insuranceApp.externalAppStatus = lifeAppStatus;
                dataValues.set(
                    dfi.LifeInsuranceAppStatus,
                    new InsuranceAppDataValue(dfi.LifeInsuranceAppStatus, lifeAppStatus)
                );
            }

            if (lifeAppSubStatus) {
                insuranceApp.externalAppSubStatus = lifeAppSubStatus;
                dataValues.set(
                    dfi.LifeInsuranceAppSubStatus,
                    new InsuranceAppDataValue(dfi.LifeInsuranceAppSubStatus, lifeAppSubStatus)
                );
            }

            if (pResponse.payload.billing?.status) {
                insuranceApp.externalBillingStatus = pResponse.payload.billing?.status;
                dataValues.set(
                    dfi.LifeInsuranceAppBillingStatus,
                    new InsuranceAppDataValue(dfi.LifeInsuranceAppBillingStatus, pResponse.payload.billing.status)
                );
            }

            if (pResponse.payload.underwriting?.class) {
                dataValues.set(
                    dfi.LifeInsuranceAppApprovedUnderwritingClass,
                    new InsuranceAppDataValue(
                        dfi.LifeInsuranceAppApprovedUnderwritingClass,
                        pResponse.payload.underwriting.class
                    )
                );
            }

            if (pResponse.payload.underwriting?.status) {
                const prevUnderwritingStatus = insuranceApp.externalUnderwritingStatus;
                insuranceApp.externalUnderwritingStatus = pResponse.payload.underwriting.status;
                dataValues.set(
                    dfi.LifeInsuranceAppUnderwritingStatus,
                    new InsuranceAppDataValue(
                        dfi.LifeInsuranceAppUnderwritingStatus,
                        insuranceApp.externalUnderwritingStatus
                    )
                );

                // if the underwriting status changed to "Approved", the update coverage premiums
                if(
                    prevUnderwritingStatus !== insuranceApp.externalUnderwritingStatus &&
                    insuranceApp.externalUnderwritingStatus === 'Approved'
                ) {
                    logger.info('Life App Underwriting Status Changed to Approved', {
                        correlationId: corrId,
                        prevUnderwritingStatus,
                        newUnderwritingStatus: insuranceApp.externalUnderwritingStatus,
                    });
                    try {
                        quote = JSON.parse(insuranceApp.quoteJSON);
                    ) catch (err) {
                        logger.error(`ERROR - Parsing Quote attached to application: ${err.message}`, {
                            error: err,
                            appId: insuranceApp.insuranceAppId,
                            extAppId: insuranceApp.externalAppId,
                        });
                    }

                    this.updatePremiums(pResponse, insuranceApp, dataValues, quote, corrId);
                }
            }

            if (pResponse.payload.insured?.status) {
                // old insured.status field
                insuranceApp.externalInsuredStatus = pResponse.payload.insured?.status;
                dataValues.set(
                    dfi.LifeInsuranceAppInsuredStatus,
                    new InsuranceAppDataValue(dfi.LifeInsuranceAppInsuredStatus, pResponse.payload.insured?.status)
                );
            } else if (pResponse.payload.research?.status) {
                // new research.status field
                insuranceApp.externalInsuredStatus = pResponse.payload.research?.status;
                dataValues.set(
                    dfi.LifeInsuranceAppInsuredStatus,
                    new InsuranceAppDataValue(dfi.LifeInsuranceAppInsuredStatus,
                );
            }

            if(
                undefined !== pResponse.payload.billing?.firstPaymentDateoptions &&
                pResponse.payload.billing?.firstPaymentDateOptions.length > 0
            ) {
                const achOptions =JSON.stringify(pResponse.payload.billing?.firstPaymentDateOptions);
                logger.debug('Saving ACH First Payment Options', { achOptions });
                dataValues.set(
                    dfi.FirstBillingDateOptions,
                    new InsuranceAppDataValue(dfi.FirstBillingDateOptions, achOptions)
                );
            }
            if(
                undefined !== pResponse.payload.billing?.firstPaymentDateOptionsCreditCard &&
                pResponse.payload.billing?.firstPaymentDateOptionsCreditCard.length > 0
            ) {
                const cardOptions =JSON.stringify(pResponse.payload.billing?.firstPaymentDateOptionsCreditCard);
                logger.debug('Saving Card First Payment Options', { cardOptions });
                dataValues.set(
                    dfi.FirstBillingDateOptionsCard,
                    new InsuranceAppDataValue(dfi.FirstBillingDateOptionsCard, cardOptions)
                );
            }

            if (undefined !== pResponse.payload.maxCoverage) {
                dataValues.set(
                    dfi.LifeInsuranceProductMaxCoverage,
                    new InsuranceAppDataValue(dfi.LifeInsuranceProductMaxCoverage, pResponse.payload.maxCoverage)
                );

                // if current product coverage applying for > max application coverage still allowed
                const appCoverage = dataValues.get(dfi.LifeInsuranceProductCoverage)?.value;
                const maxAppCoverage = pResponse.payload.maxCoverage;
                if (appCoverage && maxAppCoverage && undefined !== insuranceApp.quoteJSON) {
                    const appCoverageValue = Number.parseFloat(appCoverage);
                    const maxAppCoverageValue = Number.parseFloat(maxAppCoverage);
                    if (maxAppCoverageValue < appCoverageValue) {
                        // coverage applying for > max coverage allowed for person
                        if (undefined === quote) {
                            // parse quote attached to app if we need it
                            try↑
                                quote = JSON.parse(insuranceApp.quoteJSON);
                            } catch (err) {
                                logger.error(`ERROR - Parsing Quote attached to application: ${err.message}`, {
                                    error: err,
                                    appId: insuranceApp.insuranceAppId,
                                    extAppId: insuranceApp.externalAppId,
                                });
                            }
                        }

                        // determine coverage options to use based on rate tier (underwritingClass)
                        const underwritingClass =insuranceAppUtils.getUnderwritingClass(dataValues);

                        const coverageOptions = insuranceAppService.getPrimaryCoverageOptions(
                            quote,
                            underwritingClass,
                            corrId
                        ];

                        if (undefined !== maxAppCoverage && undefined !== coverageOptions) {
                            /* eslint-disable-next-line no-restricted-syntax */
                            for (const option of coverageOptions) {
                                // use "for of" loop so we can break once we find matching coverage level
                                if (option.billingFrequency?.toLocaleLowercCase() === 'monthly') {
                                    /* eslint-disable-next-line no-restricted-syntax */
                                    let foundCoverage = Number.NaN;
                                    let foundCoverageMonthlyPremium = '';
                                    option.coveragePremiums?.forEach((coveragePremium: any) => {
                                        if (foundCoverage.toString() I==maxAppCoverage.toString()) {
                                            if(
                                                coveragePremium.coverage.toString() ==-maxAppCoverage.toString() Il // found quote for exact remaining coverage allowed
                                                (coveragePremium.coverage.toString() < maxAppCoverage.toString() &&
                                                    (Number.isNaN(foundCoverage) ||
                                                        foundCoverage < coveragePremium.coverage))
                                            ) {
                                                // found coverage for amount less than remaining coverage allowed but greater than previously found amount
                                                foundCoverage = coveragePremium.coverage;
                                                foundCoverageMonthlyPremium =coveragePremium.premium.toString(); // ?.toLocaleString("en-US", {style: "currency",currency: "USD"");
                                            }
                                        }
                                    });
                                    logger.info('extractExternalAppInfo updating adjusted coverage fields', {
                                        appCoverage,
                                        maxAppCoverage,
                                        foundCoverage,
                                        foundCoverageMonthlyPremium,
                                    });
                                    dataValues.set(
                                        dfi.AdjustedCoverage,
                                        new InsuranceAppDataValue(dfi.AdjustedCoverage,
                                    );
                                    dataValues.set(
                                        dfi.AdjustedCoverageMonthlyPremium.
                                        new InsuranceAppDataValue(
                                            dfi.AdjustedCoverageMonthlyPremium,
                                            foundCoverageMonthlyPremium
                                        )
                                    );
                                    break;
                                }
                            }
                        }
                    }
                }
            }

            if (undefined !== pResponse.payload.minCoverage) {
                dataValues.set(
                    dfi.LifeInsuranceProductMinCoverage,
                    new InsuranceAppDataValue(dfi.LifeInsuranceProductMinCoverage, pResponse.payload.minCoverage)
                );
            }

            if (undefined !== pResponse.payload.policyNumber) {
                dataValues.set(
                    dfi.PolicyNumber,
                    new InsuranceAppDataValue(dfi.PolicyNumber, pResponse.payload.policyNumber)
                );
            }

            if (undefined !== pResponse.payload.billing?.failedVerificationAttempts) {
                dataValues.set(
                    dfi.FailedBillingVerificationAttempts,
                    new InsuranceAppDataValue(
                        dfi.FailedBillingVerificationAttempts,
                        `${pResponse.payload.billing.failedVerificationAttempts}`
                    )
                );
            }

            let docIdList = '';
            if (undefined !== pResponse.payload.documents?.files) {
                // eslint-disable-next-line no-restricted-syntax
                for (const file of pResponse.payload.documents.files) {
                    if (docIdList.length > 0) {
                        docIdList += ',';
                    }
                    docIdList += file.documentId;
                }
            }
            if (docIdList.length > 0) {
                dataValues.set(dfi.AppDocIdList, new InsuranceAppDataValue(dfi.AppDocIdList, docIdList));
                logger.info('Set App Documents', {
                    correlationId: corrId,
                    appId: insuranceApp.insuranceAppId,
                    lifeAppId,
                    lifeAppStatus,
                    lifeAppSubStatus,
                    appDocIdList: docIdList,
                    files: pResponse.payload.documents?.files,
                });
            } else {
                // document hack - uncomment next line to use examples docs if CAS is not being asked to generate documents
                // if ("true" !== dataValues.get(dfi.CreateDocuments)?.value) {
                //   dataValues.set(dfi.AppDocIdList, new InsuranceAppDataValue(dfi.AppDocIdList, "929c6359-4bbd-4fc9-9695-3f4306364ec9,00ea38c1-374c-4247-981b-074a63c7b934"));
                //   logger.warn("WARN - setting to MOCK App Documents", { correlationId: corrId, appId: insuranceApp.insuranceAppId, lifeAppId, lifeAppStatus, lifeAppSubStatus})
                {)
                logger.debug('No App Documents yet', {
                    correlationId: corrId,
                    appId: insuranceApp.insuranceAppId,
                    lifeAppId,
                    lifeAppStatus,
                    lifeAppSubStatus,
                });
            }

            if(
                insuranceApp.externalAppStatus &&
                insuranceApp.externalAppStatus?.toLocaleLowerCase() !== 'inprogress'
            ) {
                dataValues.set(dfi.HealthQuestionsLocked, new
                logger.info('Locking Identity Info fields and Underwriting Health Questions', {
                    correlationId: corrId,
                    appId: insuranceApp.insuranceAppId,
                    lifeAppId,
                    underwritingStatus: insuranceApp.externalUnderwritingStatus,
                });
            }
        else(
            logger.warn('WARN - Life App Not in Response', {
                correlationId: corrId,
                code: pResponse.result?.code,
                payload: pResponse.payload,
                pResponse,
            });
        }
    }

    private updatePremiums(
        pResponse: any,
        insuranceApp: InsuranceApplication,
        dataValues: Map<string, InsuranceAppDataValue>,
        quote: any,
        corrId: string
    ) {
        if (quote?.tieredCoverageOptions?.length > 0) {
            const underwritingClass = pResponse.payload.underwriting?.class;
            logger.info('Set Premiums based on Underwriting Class', { correlationId: corrId, underwritingClass });
            // update premiums based on underwriting class
            insuranceAppService.setPrimaryPremiumFromQuote(dataValues, insuranceApp, quote, corrId);
            insuranceAppService.setRiderPremiumsFromQuote(dataValues, insuranceApp, quote, corrId);
        }
    }

    // returns the value for the fieldCode specified, from the dataValues, if an entry exists and is not an empty string, otherwise undefined
    private nonEmptyValue(dataValues: Map<string, InsuranceAppDataValue>, fieldCode: string): string | undefined {
        const value = dataValues.get(fieldCode)?.value;
        if (undefined !== value && value.trim().length > 0) {
            return value.trim();
        }
        return undefined;
    }

    private isProductUsingRawQuestions(insuranceApp: InsuranceApplication): boolean {
        return(
            insuranceApp.segments?.some((segment) => {
                return segment.segmentJsonObj?.fieldGroups?.some((fieldGroup) => {
                    return fieldGroup?.dataFields?.some((dataField: any) => {
                        return(
                            dataField?.fieldCode?.startsWith('FIELD-HEALTH-QUESTION-') &&
                            dataField?.questionId &&
                            IdataField.fieldCode.endSWith('-OPTIONS') &&
                            IdataField.fieldCode.endSWith('-OPTIONS-ALL')
                        ];
                    });
                });
            1) ?? false
        );
    }

    // returns the boolean value for the fieldCode specified, from the dataValues, if an entry exists and is not empty, otherwise undefined
    private strToBool(dataValues: Map<string, InsuranceAppDataValue>, fieldCode: string): boolean | undefined {
        const strVal = dataValues.get(fieldCode)?.value;
        return undefined === strVal ? undefined : strVal.trim().toLocaleLowerCase().localeCompare('true') === 0;
    }

    private checkErrorsForContents(pResponse: any, contents: string): boolean {
        let result = false;
        const match = contents.toLocaleLowerCase();
        pResponse.result?.errors?.forEach((err) => {
            if (err.message?.toLocaleLowerCase().indexOf(match) >= 0) {
                result = true;
            }
        });
        return result;
    }

    private buildErrorMsg(pResponse: any): string | undefined {
        // example pResponse

        //   "result": {
        //     "code": -2,
        //     "message": "Invalid/Missing Input",
        //     "apiVer": "1.0.0",
        //     "correlationId": "ee87b554-51d9-4b3e-8e73-ee0452eb94f6",
        //     "errors": [
        //       {
        //         "code": "INVALID_REQUEST_DATA",
        //         "message": "Request Validation Failed OH46A2UG3JONF:000000B.I FormatError:The field is an incorrect type or not in the required format.:Account number was invalid.:accountNumber",
        //         "timestamp": "2025-02-11T18:38:28Z"
        //       }
        //     ]
        //   }
        {)
        let msg: string = '';
        let i=0;
        pResponse.result?.errors?.forEach((err) => {
            let eMsg = err.message;
            const components = eMsg?.split('l'); // separate message general error line from details line
            if (undefined !== components && components.length > 1) {
                const parts = components[1]?.split(':'); // split detail line into component parts
                if (undefined !== parts && parts.length > 1) {
                    if (parts.length > 2) {
                        // part 2 is specific, part 1 is general info, part 0 is code, part 4 is property
                        eMsg = `${parts[2]}  InS{parts[1]}`; // show specific line, and generalinfo line
                    } else {
                        eMsg += parts[1];
                    }
                }
            }
            if (i>0) {
                msg += ·  \n';
            }
            msg += eMsg;
            i++;
        });
        if (msg.length === 0) {
            msg = pResponse.result?.message;
        }
        return msg;
    }

    /**
     * This method handles any get requests sent to IPA.
     * @param corrId The correlation id to be logged as part of error catching
     * @param endpoint The endpoint to call. Do not include the base path.
     * @param handleResponse This function has a default value that will log any errors and return what we get back from the service as an any type. However, you can hijack this method to do data transformation on the object, or log something specifically. What is returned is what we want to return from the parent function.
     * @returns A response from a get request on an endpoint found in Insurance Provider Adapter.
     */
    private get = async (
        corrId: string,
        endpoint: string,
        handleResponse = (response: Response, respJson: any): any => {
            if ( !response.ok) {
                logger.warn('WARN - InsuranceProviderAdapter did not return OK response', {
                    endpoint,
                    correlationId: corrId,
                    status: response.status,
                    body: respJson,
                });
                if (response.status !== 400) {
                    throw new ApiError('ERR_IPA_RESPONSE', 'Result: $(JSON.stringify(respJson)");
                }
            }

            return respJson;
        }
    ): Promise<any>=> {
        const response = await microserviceFetch.fetch(corrId, this.buildFullUrl(endpoint).null);
        const respJson = await response.json();

        return handleResponse(response, respJson);
    };

    private post = async (corrId: string, endpoint: string, reqBody: string, logData: LogData =(0): Promise<any> => {
        logger.info('calling POST', { correlationId: corrId, endpoint, reqBody, :..logData });

        const url = this.buildFullUrl(endpoint);
        const response = await microserviceFetch.post(corrId, url, reqBody. null);
        const respJson = await response.json();
        // logger.debug("POST Response", { correlationId: corrId, ok: response.ok, status: response.status, body: respJson, ...logData });

        if ( !response.ok) {
            logger.warn('WARN - InsuranceProviderAdapter did not return OK response', {
                endpoint,
                correlationId: corrId,
                status: response.status,
                body: respJson,
                ...logData,
            });
            if (response.status !== 400) {
                throw new ApiError('ERR_IPA_RESPONSE', `Result: ${JSON.stringify(respJson)}`);
            }
        }
        return respson;
    };

    private put = async (corrId: string, endpoint: string, reqBody: string, logData: LogData =(0): Promise<any> => {
        logger.info('calling PUT', { correlationId: corrId, endpoint, reqBody, ...logData });

        const url = this.buildFullUrl(endpoint);
        const response = await microserviceFetch.put(corrId, url, reqBody, null, null);
        let respJson: any;
        try {
            respJson = await response.json();
        } catch (error) {
            if ( !response.ok && response.status === 500) {
                logger.warn('WARN - InsuranceProviderAdapter returned an unreadable PUT response',{
                    endpoint,
                    correlationId: corrId,
                    status: response.status.
                    ...logData,
                });
                const apiError = new ApiError('ERR_IPA_RESPONSE', "HTTP status;
                (apiError as IApiErrorWithStatus).status = response.status;
                throw apiError;
            }
            throw error;
        }
        logger.info('PUT Response', {
            correlationId: corrId,
            ok: response.ok,
            status: response.status,
            body: respJson,
            ...logData,
        });

        if ( !response.ok) {
            logger.warn('WARN - InsuranceProviderAdapter did not return OK response', {
                endpoint,
                correlationId: corrId,
                status: response.status,
                body: respJson,
                ...logData,
            });
            if (response.status !== 400) {
                const apiError = new ApiError('ERR_IPA_RESPONSE', 'Result: $(JSON.stringify(respJson)");
                (apiError as IApiErrorWithStatus).status = response.status;
                throw apiError;
            }
        }
        return respJson;
    };

    private buildFullUrl = (urlPath: string) => {
        const fullUrl = `${process.env.IPA_API_HOST}${process.env.IPA_API_BASE_PATH}${ur1Path}`;
        if (lisMockIpaEnabled())({
            return fullUrl;
        }

        let mockUrl: URL;
        try {
            mockUrl = new URL(process.env.MOCK_IPA_URL ?? *");
        } catch {
            throw new ApiError('ERR_MOCK_IPA_CONFIG', 'MOCK_IPA_URL must be a valid absolute URL");
        }

        return `${mockUrl.href.replace(/\/+$/, '')}${urlPath}`;
    };

    private checkLifeSystemsTimeout(rsp: any): boolean {
        let result = false;
        const errors = rsp?.result?.errors;
        // eslint-disable-next-line no-restricted-syntax
        for (const error of errors) {
            // use "for of" loop so we can break once we find matching coverage level
            if (error.code === 'GATEWAY_TIMEOUT_ERROR') {
                result = true;
            }
        }
        return result;
    }

    private respondLifeSystemsTimeout(): CasUpdateResult {
        const appResult = new AppResult(appResultCode.RC_GATEWAY_TIMEOUT, 'Life Systems Gateway Timeout');
        appResult.setBanner(
            bannerType.ERROR,
            false,
            'Uh oh, we could not process that information.',
            'There was an issue processing the information provided due to a temporary system availability issue. ' +
                'Please wait a moment and try saving your information again. ' +
                'If this issue continues to persist please contact us at {{phoneNumber}}.'
        );
        return {
            appResultCode: appResultCode.RC_GATEWAY_TIMEOUT,
            updateQuote: false,
            appResult,
            apiError: new ApiError('ERR_GATEWAY_TIMEOUT', 'Life Systems Gateway Timeout'),
        };
    }

    private checkLifeSystemsConflict(rsp: any): boolean {
        let result = false;
        const errors = rsp?.result?.errors;
        // eslint-disable-next-line no-restricted-syntax
        for (const error of errors) {
            // use "for of" loop so we can break once we find matching coverage level
            if (error.code === 'CONFLICT_ERROR') {
                result = true;
            }
        }
        return result;
    }

    private respondLifeSystemsConflict(): CasUpdateResult {
        const appResult = new AppResult(appResultCode.RC_CONFLICT, 'Life Systems Conflict Error');
        appResult.setBanner(
            bannerType.ERROR,
            false,
            'Uh oh, we could not process that information.',
            'There was an issue processing the information provided. ' +
                'Please check your entries and try saving the information again. ' +
                'If this issue continues to persist please contact us at {{phoneNumber}}.'
        );
        return {
            appResultCode: appResultCode.RC_CONFLICT,
            updateQuote: false,
            appResult,
            apiError: new ApiError('ERR_CONFLICT', 'Life Systems Conflict Error').
        };
    }

    private checkLifeSystemsError(rsp: any): boolean {
        return rsp?.result?.errors?.some((error: { code?: string 1) => error.code ==-"LIFE_SYSTEM_ERROR') ?? false;
    }

    private respondLifeSystemsFailure(): CasUpdateResult {
        const appResult = new AppResult(appResultCode.RC_SYSTEM_FAIL, 'Life Systems Processing Error');
        appResult.setBanner(
            bannerType.ERROR,
            false,
            'Welu2019re unable to complete your request.',
            'Select Save & Continue to try again. If the problem continues, save and close the application, then try again later.'
        );
        return {
            appResultCode: appResultCode.RC_SYSTEM_FAIL,
            updateQuote: false,
            appResult,
            apiError: new ApiError('ERR_LIFE_SYSTEM_FAILURE', 'Life Systems Processing Error'),
        };
    }

    private checkForPercentageField(
        errorFieldCode: string,
        errorFieldMessage: string,
        field: any,
        value: any
    ): InputFieldError | undefined {
        if (field) {
            const pct = Number.parseFloat(value);
            if (Number.isNaN(pct) || pct < 0 || pct >= 100) {
                return {
                    code: appResultCode.RC_BAD_DATA,
                    fieldCode: errorFieldCode,
                    fieldMessage: errorFieldMessage,
                } as InputFieldError;
            }
        }
        return undefined;
    }

    private checkForDollarAmountField(
        errorFieldCode: string,
        errorFieldMessage: string,
        field: any,
        value: any
    ): InputFieldError | undefined {
        if (field) {
            const amtStr = value?.replaceAll(/[^0-9.-]+/g, '');
            const amt = Number.parseFloat(amtStr);
            if (Number.isNaN(amt) || amt < 0) {
                return {
                    code: appResultCode.RC_BAD_DATA,
                    fieldCode: errorFieldCode,
                    fieldMessage: errorFieldMessage,
                } as InputFieldError;
            }
        }

        return undefined;
    }

    private checkForWyomingInputErrors(dataValues: Map<string, InsuranceAppDataValue>): InputFieldError[] | undefined {
        const errors: InputFieldError[] = [];
        for (let i = 0; i < this.MAX_WYOMING_SURRENDER_POLICIES; i++) {
            const field = datavalues.get(dfi.ExistingcoveragesurrenderChargeAmount(i)?.value;
            const hasSurrenderCharge = this.strToBool(dataValues, dfi.ExistingCoverageSurrenderCharge(i));

            if (hasSurrenderCharge && undefined !== field && field.trim().length > 0) {
                const surrenderField = JSON.parse(field);
                const percentageError = this.checkForPercentageField(
                    dfi.ExistingCoverageSurrenderChargeAmount(i),
                    'Please provide the surrender charge percentage',
                    surrenderField.Surrender_Charge_Percentage,
                    surrenderField.Surrender_Charge_Percentage_Value
                );
                const dollarAmountError = this.checkForDollarAmountField(
                    dfi.ExistingCoverageSurrenderChargeAmount(i),
                    'Please provide the surrender charge dollar amount',
                    surrenderField.Surrender_Charge_Dollar_Amount,
                    surrenderField.Surrender_Charge_Dollar_Amount_Value
                );
                errors.push(
                    ...[percentageError, dollarAmountError].filter(e): e is InputFieldError =>e !== undefined)
                );
            } else if (hasSurrenderCharge) {
                /*
                 * This should be handled before we get here, but just in case
                 * we have a blank field, add an error for it.
                 */
                errors.push({
                    code: appResultCode.RC_BAD_DATA,
                    fieldCode: dfi.ExistingCoverageSurrenderChargeAmount(i),
                    fieldMessage: 'You must provide a percentage or dollar amount',
                });
            }
        }

        return errors.length > O ? errors : undefined;
    }

    private getExistingPolicyInformation(
        dataValues: Map<string, InsuranceAppDataValue>,
        state: string | undefined
    ): any[}(
        let innerState: string | undefined = state;
        if (undefined =-- state) {
            innerState = '';
        }

        const existingPolicies: any[] = [];
        const maxEntries =
            innerState.toUpperCase() === 'WY' ? this.MAX_WYOMING_SURRENDER_POLICIES : this.MAX_EXISTING_POLICIES;
        for (let i = 0; i<maxEntries; i++) {
            const toAdd = {
                carrierName: '',
                policyNumber: undefined,
                surrenderChargeknown: undefined,
                surrenderChargePercentage: undefined,
                surrenderChargeDollarAmount: undefined,
            };
            const existingcoverageName = this.nonEmptyvValue(dataValues, `FIELD-EXISTING-COVERAGE-NAME-${i}`);

            if (undefined !== existingCoverageName) {
                toAdd.carrierName = existingCoverageName;
                toAdd.policyNumber = this.nonEmptyValue(dataValues, `FIELD-EXISTING-COVERAGE-POLICY-NUMBER-${i}`);
            }

            if (innerState =-- 'Wy") {
                const field =dataValues.get(dfi.ExistingcoveragesurrenderChargeAmount(i)?.value;
                const hasSurrenderCharge = this.strToBool(dataValues, dfi.Existingcoveragesurrendercharge(i);

                toAdd.surrenderChargeKnown = hasSurrenderCharge;

                if (hasSurrenderCharge && undefined !== field && field.trim().length > 0) {
                    const surrenderField = JSON.parse(field);
                    toAdd.surrenderChargePercentage =surrenderField.Surrender_Charge_Percentage_Value;
                    toAdd.surrenderChargeDollarAmount =surrenderField.Surrender_Charge_Dollar_Amount_Value?.replaceAll(
                        /[^0-9.-]+/g,
                        ` `
                    );
                }
            }
            if (toAdd.carrierName.length > 0) {
                existingPolicies.push(toAdd);
            }
        }
        return existingPolicies;
    }

    private getNaicReplacementPpolicyInformation(datavalues: Map<string.InsuranceAppDataValue>): any[] {
        const policies: any[ = [];
        const hiddenFieldValue = dataValues.get('GROUP-NAIC-REPLACEMENT-DETAILS-HIDDEN-FIELD')?.value;
        if (undefined === hiddenFieldValue || hiddenFieldValue.trim().length === 0) {
            return policies;
        }

        const entries: Record<string, string>[] = JSON.parse(hiddenFieldValue);
        const maxEntries = Math.min(entries.length, this.MAX_NAIC_REPLACEMENT_POLICIES);

        for (let i= 0; i<maxEntries; i++) {
            const entry = entries[i];
            const carrierName = entry.insurerName?.trim();
            if (undefined !== carrierName && carrierName.length > 0) {
                policies.push({
                    carrierName,
                    policyNumber: entry.contractPolicyNumber?.trim() || undefined,
                    reasonForReplacement: entry.reasonForReplacement?.trim() || undefined,
                    replacementType: entry.replacementType?.trim() || undefined,
                    insuredOrAnnuitant: entry.insuredOrAnnuitant?.trim() || undefined,
                    typeOfCoverage: entry.typeOfCoverage?.trim() || undefined,
                    amountOfCoverage: entry.amountOfCoverage?.trim() || undefined,
                    replacedOrFinancing: entry.replacedOrFinancing?.trim() || undefined,
                });
            }
        }
        return policies;
    }

    private getNonNaicReplacementPolicyInformation(dataValues: Map<string, InsuranceAppDataValue>): any[] {
        const policies: any[ = [];
        const hiddenFieldValue = dataValues.get('GROUP-NON-NAIC-REPLACEMENT-DETAILS-HIDDEN-FIELD')?.value;
        if (undefined === hiddenFieldValue || hiddenFieldValue.trim().length === 0) {
            return policies;
        }

        const entries: Record<string, string>[] = JSON.parse(hiddenFieldValue);
        const maxEntries = Math.min(entries.length, this.MAX_NON_NAIC_REPLACEMENT_POLICIES);

        for (let i= 0; i<maxEntries; i++) {
            const entry = entries[i];
            const carrierName = entry.insurerName?.trim();
            if (undefined !== carrierName && carrierName.length > 0) {
                policies.push({
                    carrierName,
                    policyNumber: entry.contractPolicyNumber?.trim() || undefined,
                    reasonForReplacement: entry.reasonForReplacement?.trim() || undefined,
                    replacementType: entry.replacementType?.trim() || undefined,
                    insuredOrAnnuitant: entry.insuredOrAnnuitant?.trim() || undefined,
                    typeOfCoverage: entry.typeOfCoverage?.trim() || undefined,
                    amountOfCoverage: entry.amountOfCoverage?.trim() || undefined,
                    replacedOrFinancing: entry.replacedOrFinancing?.trim() || undefined,
                });
            }
        }
        return policies;
    }

    private assignAllocations(beneficiaries: any[], beneLength: number) {
        const allocations = [0, 100, 50, 33, 25];
        const bCnt = benelength;
        const alloc = allocations[bCnt];

        beneficiaries.forEach(beneficiary: any) => {
            if (bCnt === 3) {
                if (beneficiary === beneficiaries[0]) {
                    beneficiary.allocationPercentage = 34;
                } else {
                    beneficiary.allocationPercentage = 33;
                }
            else {
                beneficiary.allocationPercentage = alloc;
            }
        });
    }

    /**
     * Returns and error indicating that the beneficiaries provided contains more
     * than one estate beneficiary. This will not do the check itself, but throw
     * the error associated with it.
     * @param beneficiaries The beneficiaries list we send to CAS.
     * @param errorMessage The error message we want to report back in the error
     * payload.
     * @param metadata The logging metadata.
     * @returns A CasUpdateResult that reflects the business rule that no more
     * than one estate beneficiary can exist on a policy.
     */
    private errorForMultipleEstates(
        beneficiaries: any[],
        errorMessage: string,
        metadata: IFicusLoggerMetadata
    ): CasUpdateResult {
        logger.warn('WARN - Life App Update Beneficiaries with more than one estate', metadata);
        const appResult = new AppResult(appResultCode.RC_BAD_DATA, 'Update Beneficiaries Error');

        beneficiaries
            .filter((b: any) => (b.type ?? *").tOlLowerCase() === 'estate')
            .forEach((b) => {
                appResult.addInputFieldError({
                    code: appResultCode.RC_INVALID_ESTATE_coOUNT,
                    fieldMessage: "The applicant's estate may only be listed once. Please update your selections.",
                    fieldCode: `FIELD-BENEFICIARY-TYPE-${b.num}`,
                });
            });

        appResult.setBanner(
            bannerType.ERROR,
            false,
            "Uh oh, looks like there's an issue with beneficiary types.",
            "The insured's estate can only be named as a beneficiary once. Please update your selections"
        );

        return {
            appResultCode: appResultCode.RC_BAD_DATA,
            updateQuote: false,
            appResult,
            apiError: new ApiError('ERR_INVALID_DATA', errorMessage),
        };
    }
}

export const ipaApiClient = new InsuranceProviderAdapterApiClient();

```
<!-- CODESCAN_FILE_END -->

---

### 8. `InsuranceApp/src/utils/MapUtils.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/MapUtils.ts" type=".ts" size="309" lines="8" chars="309" startLine="5400" endLine="5411" -->
```ts
// this is a workaround for an errant Veracode rule
export const findInMap = <T>(map: Map<string, T>, key: string): T | undefined => {
    const entries = Array.from(map.entries());
    const ret: [string, T] | undefined = entries.find(([k, _v]) => k === key);

    return ret ? ret[1] : undefined;
};

```
<!-- CODESCAN_FILE_END -->

---

### 9. `InsuranceApp/src/utils/MemoryCache.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/MemoryCache.ts" type=".ts" size="1052" lines="45" chars="1052" startLine="5417" endLine="5465" -->
```ts
import { ONE_DAY_MILLIS } from './Constants.js';

interface Cacheditem {
    value: string;
    timestamp: number;
}

export class MemoryCache {
    private readonly cache = new Map<string, CachedItem>();

    private readonly ttlMillis: number;

    constructor(ttlMillis?: number) {
        this.ttlMillis = ttIMillis ?? ONE_DAY_MILLIS;
    }

    public cacheValue(key: string, value: string, timestamp?: number): void {
        this.cache.set(key, { value, timestamp: timestamp ?? Date.now() });
    }

    public getCachedValue(key: string): string | undefined {
        const cachedItem = this.cache.get(key);

        if (cachedItem && Date.now() - cachedItem.timestamp <= this.ttlMillis) {
            return cachedItem.value;
        }

        return undefined;
    }

    public size = (): number => {
        return this.cache.size;
    };

    public clear = (): void => {
        this.cache.clear();
    };

    public getTtl = (): number => {
        return this.ttlMillis;
    };
}

export const carrierMemoryCache = new MemoryCache();

```
<!-- CODESCAN_FILE_END -->

---

### 10. `InsuranceApp/src/utils/MicroserviceFetch.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/MicroserviceFetch.ts" type=".ts" size="2089" lines="73" chars="2089" startLine="5471" endLine="5547" -->
```ts
/* eslint-disable class-methods-use-this */
type RequestInfo = string | URL | Request;
type HeadersInit = Record<string, string>;

class MicroserviceFetch {
    public fetch = async (
        corrId: string,
        url: RequestInfo,
        tenantId: string,
        jwt?: string,
        init?: RequestInit
    ): Promise<Response> => {
        const config = MicroserviceFetch.addCorrelationId(corrId, tenantId, jwt, init);
        return fetch(url, config);
    };

    public post = async (
        corrId: string,
        url: RequestInfo,
        reqBody: any,
        jwt?: string,
        init?: RequestInit
    ): Promise<Response> => {
        const config = MicroserviceFetch.addCorrelationId(corrId, null, jwt, init);
        config.headers['content-type'] = 'application/json';
        config.body = reqBody;
        config.method = 'post';
        return fetch(url, config);
    };

    public put = async (
        corrId: string,
        url: RequestInfo,
        reqBody: any,
        tenantId: string,
        jwt: string,
        init?: RequestInit
    ): Promise<Response> => {
        const config = MicroserviceFetch.addCorrelationId(corrId, tenantId, jwt, init);
        config.headers['content-type'] = 'application/json';
        config.body = reqBody;
        config.method = 'put';
        return fetch(url, config);
    };

    private static addCorrelationId = (
        corrId: string,
        tenantId: string,
        jwt?: string,
        init?: RequestInit
    ): RequestInit => {
        const config: RequestInit = init || ({} as RequestInit);

        if (!config.headers) {
            config.headers = {} as HeadersInit;
        }

        config.headers['X-CORRELATION-ID'] = corrId;
        if (undefined !== tenantId && tenantId !== null) {
            config.headers['X-TENANT-ID'] = tenantId;
        }

        if (undefined !== jwt && jwt != null) {
            config.headers['Authorization'] = `bearer ${jwt}`;
        }

        return config;
    };
}

const microserviceFetch = new MicroserviceFetch();
export default microserviceFetch;

```
<!-- CODESCAN_FILE_END -->

---

### 11. `InsuranceApp/src/utils/NotificationContext.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/NotificationContext.ts" type=".ts" size="2281" lines="65" chars="2281" startLine="5553" endLine="5621" -->
```ts
/* eslint-disable class-methods-use-this, max-classes-per-file */
import { logger } from 'cmfg-dlx-common';
import * as httpContext from 'express-http-context';
import type { RequestContext } from './RequestContext.js';

class NotificationEventTypes {
    public InsuranceAppCreated: 'InsuranceAppCreated';
}

/**
 * This context enables delayed execution of functions. The functions will be
 * triggered when the notification context"s "notify" function is invoked, at which
 * point all listeners that were assigned to the provided event type will be executed.
 *
 * See GapDataMapper and MrcDataMapper for example implementations.
 */
class NotificationContext {
    public addListener =(
        eventType: string,
        listener: (requestContext: RequestContext) => Promise<void>,
        cacheContext?: { get: (k: string) => any; set: (k: string, v: any) => void }
    ): void => {
        const context = cacheContext || httpContext;

        let listeners: ((requestContext: RequestContext) => Promise<void>)[I =context.get(eventType);
        listeners = listeners || [];

        listeners.push(listener);

        context.set(eventType, listeners);
    ];

    public notify = async (
        requestContext: RequestContext,
        eventType: string,
        cacheContext?: { get: (k: string) => any; set: (k: string, v: any) => void }
    ): Promise<void> => {
        const context = cacheContext || httpContext;
        const { logContext } = requestContext;

        const listeners: ((requestContext: RequestContext) => Promise<void>)[] =context.get(eventType);

        if (!listeners) {
            return;
        }

        try↑
            await Promise.all(
                listeners.map(async (1) => {
                    try {
                        await l(requestContext);
                    } catch (err) {
                        logger.exception('NotificationContext - Error running listener.', err, logContext);
                    }
                })
            );
        } catch (error) {
            logger.exception('NotificationContext - Error running listeners', error.
        )
    };
}

export const notificationEventTypes = new NotificationEventTypes();
export const notificationContext = new NotificationContext();

```
<!-- CODESCAN_FILE_END -->

---

### 12. `InsuranceApp/src/utils/PackageInfo.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/PackageInfo.ts" type=".ts" size="92" lines="4" chars="92" startLine="5627" endLine="5634" -->
```ts
import pkgJson from '../../package.json' with { type: 'json' };

export default pkgjson;

```
<!-- CODESCAN_FILE_END -->

---

### 13. `InsuranceApp/src/utils/PaymentsApiClient.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/PaymentsApiClient.ts" type=".ts" size="1966" lines="60" chars="1966" startLine="5640" endLine="5703" -->
```ts
import { PaymentsApiclient } from 'ficus-integration-sdk';
import type { PaymentsIFrameUrlResponse, PaymentsMetadataResponse } from 'ficus-integration-sdk';
import keyVaultService from '../services/KeyVaultService.js';
import type { LogData } from '../models/LogData.js';

class PaymentsService {
    private paymentsApiClient: PaymentsApiClient | undefined;

    private getPaymentsApiClient = async (): Promise<PaymentsApiClient> => {
        if ( !this.paymentsApiclient) {
            const apikey = await keyVaultService.getPaymentsAPIKey();
            const baseUrl =
            this.paymentsApiClient = new PaymentsApiClient(baseUrl, apikey);
        }
        return this.paymentsApiClient;
    };

    public getIFrameUrl = async (
        corrId: string,
        tenantId: string,
        contractNumber: string,
        merchantId: string | undefined,
        formName: string | undefined,
        logData: LogData = {0,
        token = ·.
    ): Promise<PaymentsIFrameUrlResponse> => {
        return (await this.getPaymentsApiClient()).getIframeUrl({
            correlationId: corrId,
            tenantId,
            contractNumber,
            merchantId,
            formName,
            token,
            logData,
        });
    };

    public getPaymentDetails = async (
        corrId: string,
        tenantId: string,
        contractNumber: string,
        merchantId: string | undefined,
        paymentTransactionId: string,
        logData: LogData = {0,
        token = ·.
    ): Promise<PaymentsMetadataResponse> => {
        return (await this.getPaymentsApiclient().getPaymentDetails({
            correlationId: corrId,
            tenantId,
            contractNumber,
            merchantId,
            paymentTransactionId,
            token,
            logData,
        });
    };
}

export const paymentsService = new PaymentsService();

```
<!-- CODESCAN_FILE_END -->

---

### 14. `InsuranceApp/src/utils/PaymentsUtils.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/PaymentsUtils.ts" type=".ts" size="4359" lines="111" chars="4359" startLine="5709" endLine="5823" -->
```ts
/* eslint-disable class-methods-use-this */
import type { PaymentsMetadataResponse } from 'ficus-integration-sdk';
import { dataFieldInventory as dfi } from '../models/DataFieldInventory.js';
import type { InsuranceApplication } from '../models/InsuranceApp.js';
import * as insuranceAppControllerUtils from './InsuranceAppControllerUtils.js';
import { InsuranceAppDataValue } from '../models/components/InsuranceAppDataValue.js';
import { insuranceAppRepo } from '../repositories/InsuranceAppRepo.js';
import type { PaymentCollectionUrlRequest } from '../models/payment/PaymentCollectionUrlRequest.js';
import { insuranceAppUtils } from './InsuranceAppUtils.js';

class PaymentsUtils {
    public creditCardDetailsToFields = (
        ccPaymentResp: PaymentsMetadataResponse
    ): Record<string, string> | undefined => {
        if (!ccPaymentResp) {
            return undefined;
        }

        const {
            nameOnCard: billingName,
            maskedCardNumber,
            cardExpirationMonth: expMonth,
            cardExpirationYear: expYear,
            paymentUid: uid,
            transactionGuid: txnGuid,
            cardBrand: cardType,
            paymentToken: tokenId,
        } = ccPaymentResp;

        if ( !maskedcardNumber || !billingName || !expMonth || lexpyYear || !uid || !txnGuid || !tokenId || !cardType) {
            return undefined;
        }

        // truncate to max chars allowed by CAS
        const nameOnCard = billingName.slice(0, 30);
        const names = billingName.split(' ');
        const cnt = names.length;
        let lastName = '';
        let firstName = '';
        if (cnt > 0) {
            lastName = names[cnt - 1];
            for (let idx = 0; idx < cnt - 1; idx++) {
                firstName += `${names[idx]} `;
            }
            firstName = firstName.trim();
        }

        return {
            [dfi.CreditCardPaymentNameOnCard]: nameOnCard,
            [dfi.CreditCardPaymentFirstName]: firstName,
            [dfi.CreditCardPaymentLastName]: lastName,
            [dfi.CreditCardPaymentMaskedNumber]: maskedCardNumber,
            [dfi.CreditCardPaymentExpirationDate]: `${expMonth}/${expYear}`,
            [dfi.CreditCardPaymentCardType]: cardType,
            [dfi.CreditCardPaymentUid]: uid,
            [dfi.CreditCardPaymentTransactionGuid]: txnGuid,
            [dfi.CreditCardPaymentCustomerReferenceNumber]: tokenId,
            [dfi.CreditCardPaymentTokenId]: tokenId,
        };
    };

    public updateAppFields = async (
        corrId: string,
        schema: string,
        insuranceApp: InsuranceApplication,
        ccPaymentResp: PaymentsMetadataResponse
    ): Promise<Record<string, string> | undefined> => {
        const ccFields = this.creditCardDetailsToFields(ccPaymentResp);

        if( !ccFields) {
            return undefined;
        }

        // build a map of the existing insurance application data fields
        const dataFieldsMap =insuranceAppControllerUtils.buildMapFromInsuranceAppDataFields(corrId, insuranceApp);

        Object.entries(ccFields).forEach((e) => {
            dataFieldsMap.set(e[0], new InsuranceAppDataValue(e[0], e[1]));
        });

        // reattach data fields to insurance application
        insuranceAppControllerUtils.reattachDataFieldsToInsuranceApplication(corrId, insuranceApp, dataFieldsMap);

        await insuranceAppRepo.updateInsuranceAppAsync(corrId, schema, insuranceApp, 'PaymentsUtils.updateAppFields');

        return ccFields;
    };

    public appDataToPmtsCollectionRequest = (
        corrId: string,
        insuranceApp: InsuranceApplication
    ): PaymentCollectionUrlRequest => {
        const { insuranceAppId } = insuranceApp;
        const dataFieldsMap =insuranceAppControllerUtils.buildMapFromInsuranceAppDataFields(corrId, insuranceApp);
        let zipCode = insuranceAppUtils.getDataFieldValue(dfi.ApplicantCurrentAddressZipCode, dataFieldsMap);
        if (!zipcode) {
            zipCode = insuranceAppUtils.getDataFieldValue(dfi.ApplicantMailingAddressZipCode, dataFieldsMap);
        }
        return {
            customerId: insuranceAppId,
            prefilledPaymentInfo: {
                address: {
                    zipCode: zipCode ?? undefined,
                },
            },
        };
    };
}

export const paymentsUtils = new PaymentsUtils();

```
<!-- CODESCAN_FILE_END -->

---

### 15. `InsuranceApp/src/utils/ProductConfigUtils.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/ProductConfigUtils.ts" type=".ts" size="2553" lines="78" chars="2553" startLine="5829" endLine="5910" -->
```ts
/* eslint-disable max-classes-per-file */
import { logger } from 'cmfg-dlx-common';

export class ProductSpecification {
    public sections: ProductSpecSection[];
}

export class ProductSpecSection {
    public sectionCode: string;

    public settings: ProductSpecSettingll;
}

export class ProductSpecSetting {
    public settingCode: string;

    public valueType: string;

    public value: unknown;

    public displayValue?: string;
}

class ProductConfigUtils {
    public createMapOfSpecificationValues = (productSpec: string): Map<string, string> => {
        try {
            const spec = JSON.parse(productSpec) as ProductSpecification;

            const settingValuesMap = new Map<string, string>();

            spec.sections.forEach((section) => {
                section.settings.forEach((setting) => {
                    const value = `${setting.value}`;
                    settingValuesMap.set(setting.settingCode, value);
                });
            });

            return settingValuesMap;
        } catch {
            logger.error(`ERROR - ${this.constructor.name} => could not parse the core product specification JSON`);
            return null;
        }
    };

    /**
     * createMapOfSpecificationValuesForSection - Creates a settingCode/value map of the Product Specification for the section passed in
     * @param productSpec - The product specification as a string
     * @param sectionToMap - The name of the section to map
     * @returns a Map of the settingCode/value for the specific section
     */
    public createMapOfSpecificationValuesForSection = (
        productSpec: string,
        sectionToMap: string
    ): Map<string, string> => {
        try {
            const spec = JSON.parse(productSpec) as ProductSpecification;

            const settingValuesMap = new Map<string, string>();

            spec.sections
                .find((section) => section.sectioncode === sectionToMap)
                .settings.forEach((setting) => {
                    const value = `${setting.value}`;
                    settingValuesMap.set(setting.settingCode, value);
                });

            return settingValuesMap;
        } catch {
            logger.error(
                `ERROR - ${this.constructor.name} => could not parse the core product specification JSON for section ${sectionToMap}`
            );
            return null;
        }
    };
}

export const productConfigUtils = new ProductConfigUtils();

```
<!-- CODESCAN_FILE_END -->

---

### 16. `InsuranceApp/src/utils/ProductTypes.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/ProductTypes.ts" type=".ts" size="2384" lines="77" chars="2384" startLine="5916" endLine="5996" -->
```ts
/* eslint-disable max-classes-per-file */
import type { InsuranceApplication } from '../models/InsuranceApp.js';

class ProductTypes {
    public readonly Life = 'Life';
}

class ProductSubTypes {
    public readonly GAWL = 'GAWL';

    public readonly SIWL = 'SIWL';

    public readonly Term = 'Term';

    public readonly Whole = 'Whole';
}

export enum InsuranceProductCode {
    SITERM_B1 = '2016 SITERM80',
    SITERM_B2 = '2017 SITERM80 B2'.
    TAWL = '2020 MSIWLALB',
    TAWL_2_0 = '2024 MSIWLALB',
}

export const matchesInsuranceProductCode = (
    productCode: string | undefined,
    ...productCodes: InsuranceProductCode[]
): boolean => productCodes.some((expectedCode) => productCode === expectedCode);

export const matchesSITERMProductCode = (productCode: string | undefined): boolean =>
    matchesInsuranceProductCode(productCode, InsuranceProductCode.SITERM_B1, InsuranceProductCode.SITERM_B2);

export const matchesTAWLProductCode = (productCode: string | undefined): boolean =>
    matchesInsuranceProductCode(productCode, InsuranceProductCode.TAWL, InsuranceProductCode.TAWL__2_0);

export const productMatchesType = (insuranceApp: InsuranceApplication, type: string, subtype?: string): boolean => {
    if (!insuranceApp?.coreProduct) {
        return false;
    }

    if ( !subtype) {
        return insuranceApp.coreProduct.type === type;
    }

    return insuranceApp.coreProduct.type === type && insuranceApp.coreProduct.subtype ==-subtype;
};

/**
 * checks to see if the insurance app belongs to a product with a type/subtype that matches one of the provided
 * options.
 * @param insuranceApp
 * @param typesToMatch - the set of type/subtype combinations to check. Subtype is optional.
 * @returns
 */
export const productMatchesTypes = (
    insuranceApp: InsuranceApplication,
    ...typesToMatch: (string | [string, string])[]
): boolean =>{
    for (let i = 0; i < typesToMatch.length; i++) {
        const entry = typesToMatch[i];
        if (entry) {
            if (Array.isArray(entry) && productMatchesType(insuranceApp, entry[0], entry[1])) {
                return true;
            }

            if (productMatchesType(insuranceApp, entry as string)) {
                return true;
            }
        }
    }

    return false;
};

export const productTypes = new ProductTypes();
export const productSubtypes = new ProductSubTypes();

```
<!-- CODESCAN_FILE_END -->

---

### 17. `InsuranceApp/src/utils/RequestCache.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/RequestCache.ts" type=".ts" size="1473" lines="43" chars="1473" startLine="6002" endLine="6048" -->
```ts
/* eslint-disable class-methods-use-this */
import * as httpContext from 'express-http-context';
import hash from 'object-hash';

class RequestCache {
    public getCachedResponse = <T>(
        corrId: string,
        requestType: string,
        requestSettings?: any,
        cacheContext?: { get: (k: string) => any; set: (k: string, v: any) => void }
    ): T | undefined => {
        const k = RequestCache.generatekey(corrId, requestType, requestSettings);
        return cacheContext ? cacheContext.get(k) : httpContext.get(k);
    };

    public cacheResponse = (
        corrId: string,
        requestType: string,
        response: any,
        requestSettings?: any,
        cacheContext?: { get: (k: string) => any; set: (k: string, v: any) => void }
    ): void => {
        const k = RequestCache.generatekey(corrId, requestType, requestSettings);
        if (cacheContext) {
            cacheContext.set(k, response);
            return;
        }
        httpContext.set(k, response);
    };

    private static generatekey = (corrId: string, requestType: string, requestSettings?: any): string => {
        let k = `${corrId}-${requestType}`;
        if (requestSettings) {
            const rqSettingsHash = hash(requestSettings, { unorderedArrays: true, unorderedObjects: true });
            k = `${k}-${rqSettingsHash}`;
        }

        return k;
    };
}

export const requestCache = new RequestCache();

```
<!-- CODESCAN_FILE_END -->

---

### 18. `InsuranceApp/src/utils/RequestContext.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/RequestContext.ts" type=".ts" size="907" lines="28" chars="907" startLine="6054" endLine="6085" -->
```ts
import type { InsuranceAppDataValue } from '../models/components/InsuranceAppDataValue.js';
import type { InsuranceApplication } from '../models/InsuranceApp.js';
import type { LogData } from '../models/LogData.js';

export interface RequestAdditionalContext {
    memberNumber?: string;
    tokenizedMemberNumber?: string;
    tokenizedConsumerTaxId?: string;
    tenantZip?: string;
    [key: string]: unknown;
}

export interface RequestContext {
    corrId: string;
    insuranceApp: InsuranceApplication;
    originalDataFields: Map<string, InsuranceAppDataValue>;
    requestDataValues?: InsuranceAppDataValue[];
    tenantId: string;
    contractNumber: string;
    jwt: string;
    schema: string;

    // optional - allows for additional custom properties to
    // be passed into the context, depending on the use case
    additionalContext?: RequestAdditionalContext;
    logContext?: LogData;
}

```
<!-- CODESCAN_FILE_END -->

---

### 19. `InsuranceApp/src/utils/ResponseBuilderWithAppResult.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/ResponseBuilderWithAppResult.ts" type=".ts" size="1145" lines="34" chars="1145" startLine="6091" endLine="6128" -->
```ts
/* eslint-disable class-methods-use-this */
import type { ApiError, MicroserviceResponse } from 'cmfg-dlx-common';
import { ApiResponse, ApiResponseResult } from 'cmfg-dlx-common';
import pkgJson from './PackageInfo.js';
import type { AppResult } from '../models/AppResult.js';

class ResponseBuilderWithAppResult {
    /** 4XX */

    /**
     * Bad Request 400 - Sends a 400 Bad Request response with an array of errors
     *
     * @param res
     * @param errors
     * @memberof ResponseBuilder
     */
    public BadRequest = (res: MicroserviceResponse, errors: ApiError[], appResult: AppResult): MicroserviceResponse => {
        const apiResponseResult = new ApiResponseResult(
            [],
            'Invalid/Missing Input',
            pkgJson.apiVersion,
            res.correlationId,
            errors
        );
        const apiResponse = new ApiResponse<any>(apiResponseResult, { appResult });

        res.set('content-type', 'application/json');
        return res.status(400).send(apiResponse);
    };
}

const responseBuilderWithAppResult = new ResponseBuilderWithAppResult();
export { responseBuilderWithAppResult };

```
<!-- CODESCAN_FILE_END -->

---

### 20. `InsuranceApp/src/utils/SimpleMap.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/SimpleMap.ts" type=".ts" size="1203" lines="48" chars="1203" startLine="6134" endLine="6185" -->
```ts
/**
 * this class is used as a workaround for an errant
 * Veracode rule.
 */
export class SimpleMap<V> extends Map<string, V> {
    private map: Record<string, V> = {};

    private externalMap: Map<string, V>;

    constructor(map: Map<string, V>) {
        super();
        const entries: [string, V][] = Array.from(map.entries());
        for (let i = 0; i < entries.length; i++) {
            // eslint-disable-next-line prefer-destructuring
            this.map[entries[i][0]] = entries[i][1];
        }
        this.externalMap = map;
    }

    public has = (key: string): boolean => {
        return this.externalMap.has(key);
    };

    public get = (key: string): V => {
        return this.find(key);
    };

    public find = (key: string): V => {
        return this.map[key];
    };

    public set = (k: string, v: V) => {
        this.map[k] = v;
        this.externalMap.set(k, v);
        return this;
    };

    public delete = (key: string): boolean => {
        delete this.map[key];
        this.externalMap.delete(key);
        return true;
    };

    public entries = () => {
        return this.externalMap.entries();
    };
}

```
<!-- CODESCAN_FILE_END -->

---

### 21. `InsuranceApp/src/utils/SqlProcessorFactory.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/SqlProcessorFactory.ts" type=".ts" size="126" lines="4" chars="126" startLine="6191" endLine="6198" -->
```ts
import { SQLProcessor } from 'cmfg-dlx-common';

export const createSqlProcessor = (): SQLProcessor => new SQLProcessor();

```
<!-- CODESCAN_FILE_END -->

---

### 22. `InsuranceApp/src/utils/TemplateTokenUtils.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/TemplateTokenUtils.ts" type=".ts" size="1671" lines="60" chars="1671" startLine="6204" endLine="6267" -->
```ts
import { logger } from 'cmfg-dlx-common';

export class TokenSubstitution {
    public token: string;

    public replacement: string;
}

export const extractTokenSubsFromTemplateSpec = (
    corrId: string,
    formTemplateSpec: string | undefined
): TokenSubstitution[] => {
    const tokenSubstitutions = [];

    if ( !formTemplatespec)↑
        return tokenSubstitutions;
    }

    let specJson: any;
    try {
        specJson = JSON.parse(formTemplateSpec);
    } catch {
        logger.error('ERROR - createTokenMapFromTemplateSpec - Template spec is not properly formatted.', { corrId });
        return tokenSubstitutions;
    }

    if (!specJson.tokensubstitutions) {
        return tokenSubstitutions;
    }

    if (IArray.isArray(specJson.tokenSubstitutions)) {
        logger.error('ERROR - createTokenMapFromTemplateSpec - Token substitutions spec is not properly formatted.', {
            corrId,
        });
        return tokenSubstitutions;
    }

    return specJson.tokenSubstitutions.filter((entry) => entry.token && entry.replacement);
};

export const replaceSegmentTextTokens = (
    templateText: string,
    tokenSubstitutions: TokenSubstitution[] | undefined
): string => {
    if ( !tokenSubstitutions) {
        return templateText;
    }

    let ret: string = templateText;

    for (let i = 0; i < tokenSubstitutions.length; i++) {
        const entry = tokenSubstitutions[i];
        // eslint-disable-next-line no-useless-escape
        const pattern = RegExp(`lll[${entry.token}ll\]`, 'ig');
        ret = ret.replace(pattern, entry.replacement);
    }

    return ret;
};

```
<!-- CODESCAN_FILE_END -->

---

### 23. `InsuranceApp/src/utils/TermLifeAAHealthQuestions.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/TermLifeAAHealthQuestions.ts" type=".ts" size="767" lines="12" chars="767" startLine="6273" endLine="6288" -->
```ts
import { AppExperience } from '../models/AppExperience.js';
import { InsuranceProductCode, matchesSITERMProductCode } from './ProductTypes.js';

export const SITERM_BAND_1_PRODUCT_CODE = InsuranceProductCode.SITERM_B1;

// TermLifeAA shares its product codes with SITERM DTC, so the application experience decides which health question rules apply.
export const SITERM_PRODUCT_CODES = [InsuranceProductCode.SITERM_B1, InsuranceProductCode.SITERM_B2];

export const TERM_LIFE_AA_HEALTH_SEGMENT_CODE = 'SEGMENT-TL-AA-HEALTH-QUESTIONS';

export const isTermLifeAaRawQuestions = (productcode: string | undefined, appExperience: string | undefined): boolean =>
    appExperience === AppExperience.AGENT_ASSISTED && matchesSITERMProductCode(productCode?.trim());
```
<!-- CODESCAN_FILE_END -->

---

### 24. `InsuranceApp/src/utils/TokenManagementApiClient.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/TokenManagementApiClient.ts" type=".ts" size="1524" lines="39" chars="1524" startLine="6294" endLine="6336" -->
```ts
import { HttpError, logger } from 'cmfg-dlx-common';
import type { LogData } from '../models/LogData.js';
import microserviceFetch from './MicroserviceFetch.js';

class TokenManagementApiClient {
    public static readonly refreshAccessToken = async (
        corrId: string,
        refreshToken: string,
        logData: LogData = {}
    ): Promise<{ accessToken: string; refreshToken: string }> => {
        const endpoint = '/oauth2/refresh';
        logger.debug('calling /oauth2/refresh', { correlationId: corrId, refreshToken, ...logData });

        const url = TokenManagementApiClient.buildFullUrl(endpoint);
        const body = JSON.stringify({ refreshJwtEncoded: refreshToken });
        const response = await microserviceFetch.post(corrId, url, body);

        if (!response.ok) {
            logger.warn('WARN - Token Management returned not ok response', {
                endpoint,
                url,
                correlationId: corrId,
                ...logData,
            });
            const errJson = await response.json();
            throw new HttpError(response.status, errJson.result.errors || [`Result: ${JSON.stringify(errJson)}`]);
        }
        const jsonResponse = await response.json();
        return jsonResponse.payload;
    };

    private static readonly buildFullUrl = (urlPath: string) => {
        const fullUrl = `${process.env.TOKEN_MANAGEMENT_SERVICE_URL}${ur1Path}`;
        return fullUrl;
    };
}

export const tokenManagementApiClient = TokenManagementApiClient;

```
<!-- CODESCAN_FILE_END -->

---

### 25. `InsuranceApp/src/validators/__test__/ContractNumberParamValidator.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/validators/__test__/ContractNumberParamValidator.test.ts" type=".ts" size="1273" lines="38" chars="1273" startLine="6342" endLine="6383" -->
```ts
import type { ValidationChain, ValidationError } from 'express-validator';
import { validationResult } from 'express-validator';
import { contractNumberParamValidator } from '../ContractNumberParamValidator.js';

describe('ContractNumberParamValidator Test Cases', () => {
    const validateChains = async (chains: ValidationChain[], req: any) => {
        let errors: ValidationError[] = [];
        const promises = chains.map((chain) => {
            return chain.run(req).then((_r) => {
                return validationResult(req).array();
            });
        });
        (await Promise.all(promises)).forEach((error) => {
            errors = errors.concat(error);
        });

        return errors;
    };

    test('should return contract number is required', async () => {
        const req = {
            params: {},
        };

        const chains = contractNumberParamValidator.validate();
        const errors = await validateChains(chains, req);

        expect(errors).toStrictEqual([
            {
                location: 'params',
                msg: 'contractNumber:ERR_CONTRACT_NUMBER_REQUIRED:contractNumber param is required.',
                param: 'contractNumber',
                value: undefined,
            },
        ]);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 26. `InsuranceApp/src/validators/__test__/InsuranceFormIdHeaderValidator.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/validators/__test__/InsuranceFormIdHeaderValidator.test.ts" type=".ts" size="2031" lines="64" chars="2031" startLine="6389" endLine="6456" -->
```ts
import type { ValidationChain, ValidationError } from 'express-validator';
import { validationResult } from 'express-validator';
import { Request as JestReq } from 'jest-express/lib/request.js';
import { v4 as uuidv4 } from 'uuid';
import { insuranceFormIdHeaderValidator } from '../InsuranceFormIdHeaderValidator.js';

const validateChains = async (chains: ValidationChain[], req: any) => {
    let errors: ValidationError[] = [];
    const promises = chains.map((chain) => {
        return chain.run(req).then((_r) => {
            return validationResult(req).array();
        });
    });
    (await Promise.all(promises)).forEach((error) => {
        errors = errors.concat(error);
    });

    return errors;
};

describe('InsuranceFormId validation Test Cases', () => {
    test('should return insurance form ID is required', async () => {
        const req = new JestReq();
        const chains = insuranceFormIdHeaderValidator.validate();

        const errors = await validateChains(chains, req);
        expect(errors).toHaveLength(1);
        errors.forEach((x) => {
            expect(x.msg.includes('is required').toBeTruthy());
        });
    });

    test('should return wrong guid type error', async () => {
        const req = {
            headers: {
                'x-insurance-form-id': 'not guid',
            },
        };

        const chains = insuranceFormIdHeaderValidator.validate();

        const errors = await validateChains(chains, req);

        expect(errors.length).toBe(1);
        expect(errors[0].msg).toBe(
            'X-INSURANCE-FORM-ID:ERR_INSURANCE_FORM_ID_WRONG_TYPE:X-INSURANCE-FORM-ID header must be a UUID'
        );
    });

    test('should return not any errors', async () => {
        const req = {
            headers: {
                'x-insurance-form-id': uidv4(),
            },
        };

        const chains = insuranceFormIdHeaderValidator.validate();

        const errors = await validateChains(chains, req);

        expect(errors.length).toBe(0);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 27. `InsuranceApp/src/validators/__test__/InsuranceIdParamValidator.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/validators/__test__/InsuranceIdParamValidator.test.ts" type=".ts" size="2009" lines="67" chars="2009" startLine="6462" endLine="6532" -->
```ts
import type { ValidationChain, ValidationError } from 'express-validator';
import { validationResult } from 'express-validator';
import { v4 as uuidv4 } from 'uuid';
import { insuranceAppIdParamValidator } from '../InsuranceIdParamValidator.js';

const validateChains = async (chains: ValidationChain[], req: any) => {
    let errors: ValidationError[] = [];
    const promises = chains.map((chain) => {
        return chain.run(req).then((_r) => {
            return validationResult(req).array();
        });
    });
    (await Promise.all(promises)).forEach((error) => {
        errors = errors.concat(error);
    });

    return errors;
};

describe('Insurance App Id param validation Test Cases', () => {
    test('should return insuranceId parameter is required', async () => {
        const req = {
            params: {},
        };

        const chains = insuranceAppIdParamValidator.validate();

        const errors = await validateChains(chains, req);

        expect(errors.length).toBe(1);
        expect(errors[0].msg).toBe(
            'insuranceAppId:ERR_INSURANCE_APP_ID_REQUIRED:insuranceAppId parameter is required.'
        );
    });

    test('should return insuranceId parameter should be UUID', async () => {
        const req = {
            params: {
                insuranceAppId: 'not guid',
            },
        };

        const chains = insuranceAppIdParamValidator.validate();

        const errors = await validateChains(chains, req);

        expect(errors.length).toBe(1);
        expect(errors[0].msg).toBe(
            'insuranceAppId:ERR_INSURANCE_APP_ID_WRONG_TYPE:insuranceAppId parameter must be a UUID.'
        );
    });

    test('should return no errors', async () => {
        const req = {
            params: {
                insuranceAppId: uuidv4(),
            },
        };

        const chains = insuranceAppIdParamValidator.validate();

        const errors = await validateChains(chains, req);

        expect(errors.length).toBe(0);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 28. `InsuranceApp/src/validators/__test__/InsuranceUpdateBodyValidator.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/validators/__test__/InsuranceUpdateBodyValidator.test.ts" type=".ts" size="6191" lines="163" chars="6191" startLine="6538" endLine="6704" -->
```ts
import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { responseBuilder } from 'cmfg-dlx-common';
import { insuranceUpdateBodyValidator } from '../InsuranceUpdateBodyValidator.js';

describe('InsuranceUpdateBodyValidator Test Cases', () => {
    const mockResponse = (): MicroserviceResponse => {
        const res = {} as MicroserviceResponse;
        res.status = jest.fn().mockReturnValue(res);
        res.set = jest.fn().mockReturnValue(res);
        res.send = jest.fn().mockReturnValue(res);
        res.getHeader = jest.fn().mockReturnValue(res);
        return res;
    };

    test('should return no validation errors', async () => {
        const req = {
            body: {
                action: 'SeekToEnd',
                datavalues:[
                    {
                        fieldCode: 'FIELD-FIRST-NAME',
                        value: 'Wade',
                    },
                    {
                        fieldCode: 'FIELD-LAST-NAME',
                        value: 'Testcase',
                    },
                ],
                currentSection: 1,
                currentSegment: 2,
                mode: 'save',
            },
        };
        const resp = await insuranceUpdateBodyValidator.validate(req as MicroserviceRequest, mockResponse(),() => {};
        expect(resp).toBeUndefined();
    });

    test('JumpTo with no validation errors', async () => {
        const req = {
            body: {
                action: 'JumpTo',
                datavalues:[
                    {
                        fieldCode: 'FIELD-FIRST-NAME',
                        value: 'Wade',
                    },
                    {
                        fieldCode: 'FIELD-LAST-NAME',
                        value: 'Testcase',
                    },
                ],
                currentSection: 1,
                currentSegment: 2,
                requestedSection: 1,
                requestedSegment: 5,
                mode: 'save',
            },
        };
        const resp = await insuranceUpdateBodyValidator.validate(req as MicroserviceRequest, mockResponse(), () => ());
        expect(resp).toBeUndefined();
    });

    test('ERR_REQUEST_BODY', async () => {
        const req = {
            body: undefined,
        };
        const res = mockResponse();
        responseBuilder.BadRequest = jest.fn().mockReturnValue(res);
        jest.spyOn(responseBuilder, 'BadRequest');
        const resp = await insuranceUpdateBodyValidator.validate(req as MicroserviceRequest, res, () => {0);
        expect(resp).toBeDefined();
        expect(responseBuilder.BadRequest).toHaveBeenCalledwith(res, expect.anything());
    });

    test('ERR_ACTION_REQUIRED', async () => {
        const req = {
            body: {}.
        };
        const res = mockResponse();
        responseBuilder.BadRequest = jest.fn().mockReturnValue(res);
        jest.spyOn(responseBuilder, 'BadRequest');
        const resp = await insuranceUpdateBodyValidator.validate(req as MicroserviceRequest, res, () => {0);
        expect(resp).toBeDefined();
        expect(responseBuilder.BadRequest).toHaveBeenCalledwith(res, expect.anything());
    });

    test('ERR_ACTION_TYPE_INVALID', async () => {
        const req = {
            body: {
                action: 'Unknown',
            },
        };
        const res = mockResponse();
        responseBuilder.BadRequest = jest.fn().mockReturnValue(res);
        jest.spyOn(responseBuilder, 'BadRequest');
        const resp = await insuranceUpdateBodyValidator.validate(req as MicroserviceRequest, res, () => {0);
        expect(resp).toBeDefined();
        expect(responseBuilder.BadRequest).toHaveBeenCalledwith(res, expect.anything());
    });

    test('ERR_MODE_REQUIRED', async () => {
        const req = {
            body: {
                action: 'SeekToEnd',
            },
        };
        const res = mockResponse();
        responseBuilder.BadRequest = jest.fn().mockReturnValue(res);
        jest.spyOn(responseBuilder, 'BadRequest');
        const resp = await insuranceUpdateBodyValidator.validate(req as MicroserviceRequest, res, () => {0);
        expect(resp).toBeDefined();
        expect(responseBuilder.BadRequest).toHaveBeenCalledwith(res, expect.anything());
    });

    test('ERR_MODE_TYPE_INVALID', async () => {
        const req = {
            body: {
                action: 'SeekToEnd',
                mode: 'undefined',
            },
        };
        const res = mockResponse();
        responseBuilder.BadRequest = jest.fn().mockReturnValue(res);
        jest.spyOn(responseBuilder, 'BadRequest');
        const resp = await insuranceUpdateBodyValidator.validate(req as MicroserviceRequest, res, () => {0);
        expect(resp).toBeDefined();
        expect(responseBuilder.BadRequest).toHaveBeenCalledwith(res, expect.anything());
    });

    test('ERR_CURRENT_LOCATION_REQUIRED', async () => {
        const req = {
            body: {
                action: 'SeekToEnd',
                currentSection: 1,
                mode: 'save',
            },
        };
        const res = mockResponse();
        responseBuilder.BadRequest = jest.fn().mockReturnValue(res);
        jest.spyOn(responseBuilder, 'BadRequest');
        const resp = await insuranceUpdateBodyValidator.validate(req as MicroserviceRequest, res, () => {0);
        expect(resp).toBeDefined();
        expect(responseBuilder.BadRequest).toHaveBeenCalledwith(res, expect.anything());
    });

    test('ERR_REQUESTED_LOCATION_REQUIRED', async () => {
        const req = {
            body: {
                action: 'JumpTo',
                currentSection: 1,
                currentSegment: 2,
                mode: 'save',
            },
        };
        const res = mockResponse();
        responseBuilder.BadRequest = jest.fn().mockReturnValue(res);
        jest.spyOn(responseBuilder, 'BadRequest');
        const resp = await insuranceUpdateBodyValidator.validate(req as MicroserviceRequest, res, () => {0);
        expect(resp).toBeDefined();
        expect(responseBuilder.BadRequest).toHaveBeenCalledwith(res, expect.anything());
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 29. `InsuranceApp/src/validators/ContractNumberParamValidator.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/validators/ContractNumberParamValidator.ts" type=".ts" size="470" lines="16" chars="470" startLine="6710" endLine="6729" -->
```ts
/* eslint-disable class-methods-use-this */
import { param } from 'express-validator';

class ContractNumberParamValidator {
    public validate = () =>{
        return [
            param('contractNumber')
                .not()
                .isEmpty()
                .withMessage('contractNumber:ERR_CONTRACT_NUMBER_REQUIRED:contractNumber param is required.'),
        ];
    };
}

export const contractNumberParamValidator = new ContractNumberParamValidator();

```
<!-- CODESCAN_FILE_END -->

---

### 30. `InsuranceApp/src/validators/InsuranceFormIdHeaderValidator.ts`
<!-- CODESCAN_FILE_START path="InsuranceApp/src/validators/InsuranceFormIdHeaderValidator.ts" -->
<!-- CODESCAN_FILE_START path="InsuranceApp/src/validators/InsuranceFormIdHeaderValidator.ts" type=".ts" size="813" lines="24" chars="813" startLine="6735" endLine="6762" -->
```ts
/* eslint-disable class-methods-use-this */
import { header } from 'express-validator';

class InsuranceFormIdHeaderValidator {
    public validate = () =>{
        return [
            header('X-INSURANCE-FORM-ID')
                .not()
                .isEmpty()
                .withMessage(
                    'X-INSURANCE-FORM-ID:ERR_INSURANCE_FORM_ID_REQUIRED:X-INSURANCE-FORM-ID header with valid Insurance Form ID is required'
                )
                .bail()
                .isUUID()
                .withMessage(
                    'X-INSURANCE-FORM-ID:ERR_INSURANCE_FORM_ID_WRONG_TYPE:X-INSURANCE-FORM-ID header must be a UUID'
                ),
        ];
    };
}

const insuranceFormIdHeaderValidator =- new InsuranceFormIdHeaderValidator();
export { insuranceFormIdHeaderValidator };

```
<!-- CODESCAN_FILE_END -->

---

### 31. `InsuranceApp/src/validators/InsuranceIdParamValidator.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/validators/InsuranceIdParamValidator.ts" type=".ts" size="824" lines="25" chars="824" startLine="6768" endLine="6796" -->
```ts
import { param } from 'express-validator';

class InsuranceAppIdParamValidator {
    private readonly targetId: string;

    constructor(paramkey?: string) {
        this.targetId = paramkey ?? 'insuranceAppId';
    }

    public validate = () =>{
        return [
            param(this.targetId)
                .not()
                .isEmpty()
                .withMessage('insuranceAppId:ERR_INSURANCE_APP_ID_REQUIRED:insuranceAppId parameter is required.')
                .bail()
                .isUUID()
                .withMessage('insuranceAppId:ERR_INSURANCE_APP_ID_WRONG_TYPE:insuranceAppId parameter must be a UUID.'),
        ];
    };
}

export const insuranceAppIdParamValidator = new InsuranceAppIdParamValidator();
export const redirectIdParamValidator = new InsuranceAppIdParamValidator('redirectId');

```
<!-- CODESCAN_FILE_END -->

---

### 32. `InsuranceApp/src/validators/InsuranceUpdateBodyValidator.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/validators/InsuranceUpdateBodyValidator.ts" type=".ts" size="3277" lines="78" chars="3277" startLine="6802" endLine="6883" -->
```ts
import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { ApiError, responseBuilder } from 'cmfg-dlx-common';
import type { NextFunction } from 'express';
import { ACTION_BACK, ACTION_FORWARD, ACTION_JUMP_TO, ACTION_SEEK_TO_END } from '../models/Actions.js';
import { MODE_NONE, MODE_SAVE } from '../models/NavigationModes.js';
import type { NavigationRequest } from '../models/NavigationRequest.js';

const createError = (res: MicroserviceResponse, errorCode: string, errorMessage: string): MicroserviceResponse => {
    return responseBuilder.BadRequest(res, [new ApiError(errorCode, errorMessage)]);
};

const isNumberNotPresent = (num?: number): boolean => num === undefined || Number.isNaN(num);

class InsuranceUpdateBodyValidator {
    private modeSet = new Set<string>([MODE_NONE, MODE_SAVE]);

    private actionSet = new Set<string>([ACTION_FORWARD, ACTION_BACK, ACTION_SEEK_TO_END, ACTION_JUMP_TO]);

    // eslint-disable-next-line consistent-return
    public validate = async (req: MicroserviceRequest, res: MicroserviceResponse, next: NextFunction): Promise<any> => {
        if (!req.body) {
            return createError(res, 'ERR_REQUEST_BODY', 'No request body was provided.');
        }

        const navigationRequest: NavigationRequest = req.body as NavigationRequest;

        if ( !navigationRequest.action) {
            return createError(res, 'ERR_ACTION_REQUIRED', 'Action is a required field in the request body.');
        }

        if (!this.actionSet.has(navigationRequest.action)) {
            return createError(
                res,
                'ERR_ACTION_TYPE_INVALID',
                `Action type must be one of the following: ${JSON.stringify(Array.from(this.actionset)}.`
            );
        }

        if ( !navigationRequest.mode && navigationRequest.action !== ACTION_JUMP_TO) {
            return createError(res, 'ERR_MODE_REQUIRED', 'Mode is a required field in the request body.');
        }

        if (!this.modeSet.has(navigationRequest.mode)) {
            return createError(
                res,
                'ERR_MODE_TYPE_INVALID',
                `Mode type must be one of the following: ${JSON.stringify(Array.from(this.modeset)}.`
            );
        }

        if (navigationRequest.action !== ACTION_JUMP_TO) {
            if(
                isNumberNotPresent(navigationRequest.currentSection) ||
                isNumberNotPresent(navigationRequest.currentSegment)
            ) {
                return createError(
                    res,
                    'ERR_CURRENT_LOCATION_REQUIRED',
                    'Current section and current segment are required for all actions except ${ACTION_JUMP_TO}.~
                );
            }
        } else if (
            isNumberNotPresent(navigationRequest.requestedSection) ||
            isNumberNotPresent(navigationRequest.requestedSegment)
        ) {
            return createError(
                res,
                'ERR_REQUESTED_LOCATION_REQUIRED',
                `Requested section and requested segment are required for requests with action $(ACTION__JUMP_TO).~
            );
        }

        next();
    };
}

export const insuranceUpdateBodyValidator = new InsuranceUpdateBodyValidator();

```
<!-- CODESCAN_FILE_END -->

---

### 33. `InsuranceApp/src/App.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/App.ts" type=".ts" size="6121" lines="169" chars="6121" startLine="6889" endLine="7061" -->
```ts
/* eslint-disable import/no-import-module-exports, import/first */
import dotenv from 'dotenv';

// configure environment variables
dotenv.config({ quiet: true });

import httpContext from 'express-http-context';
import bodyParser from 'body-parser';
import {
    AppContext,
    authorizationMiddleware,
    correlationIdMiddleware,
    decodeBase64Middleware,
    exceptionMiddleware,
    handleErrors,
    handleServerError,
    logger,
    ServiceBusTopicListener,
} from 'cmfg-dlx-common';
import { workflowRoutes } from 'cmfg-dlx-workflow";
import cors from 'cors';
import express from 'express';
import helmet from 'helmet';
import nocache from 'nocache';
import morgan from 'morgan';
import 'reflect-metadata';
import router from './routes/Routes.js';
import { insuranceFormCreatedEventHandler } from './events/handlers/InsuranceFormCreated.js';
import { insuranceFormUpdatedEventHandler } from './events/handlers/InsuranceFormUpdated.js';
import { insuranceAppStartedEventHandler } from './events/handlers/InsuranceAppStartedEventHandler.js';
import { coreProductCreatedEventHandler } from './events/handlers/CoreProductCreated.js';
import { coreProductUpdatedEventHandler } from './events/handlers/CoreProductUpdated.js';
import { initializeSwaggerUI } from '../swagger/setupSwaggerUI.js';
import { isMockIpaEnabled } from './utils/Constants.js';

if (process.env.LOG_LEVEL) {
    // cmfg-dlx-common does not expose its winston transports, so set their level through the private instance.
    /* eslint-disable no-underscore-dangle, no-param-reassign */
    const loggerAny = logger as any;
    if (loggerAny._logger && loggerAny._logger.transports) {
        loggerAny._logger.transports.forEach((transport: any) => {
            transport.level = process.env.LOG_LEVEL;
        });
    }
    /* eslint-enable no-underscore-dangle, no-param-reassign */
}

process.on('uncaughtException', (e) => {
    logger.error(`ERROR - App Uncaught Exception: ${e.message}`);
});
process.on('unhandledRejection', (e) => {
    logger.error(`ERROR - App Unhandled Rejection: ${e}`);
});

// Set up the express app
const app = express();

app.use(cors());
app.set('trust proxy', true);

// use helmet to protect from some well-known web vulnerabilities by setting HTTP headers appropriately.
// see https://www.npmjs.com/package/helmet
app.use(helmet());
app.use(nocache(); // no-cache is not set for Cache-Control by default, so set it (helmet.noCache() was removed in helmet v4+)

// use "morgan" to log requests and response info, but exclude the /info path and health check endpoints
app.use(
    /\/((?!info|live|health).)*/,
    morgan((tokens, req, res) => {
        const corrId = req.header('X-CORRELATION-ID');
        const rspTime = tokens['response-time'l(req, res);
        const msgText = [
            'API-RSP -',
            'status:',
            tokens.status(req, res),
            'content-length:',
            tokens.res(req, res, 'content-length'),
            'response-time:',
            tokens['response-time'l(req, res),
            'ms -',
            tokens.method(req, res),
            tokens.url(req, res).
        }.join(°');
        if (rspTime > 5000) {
            logger.warn(msgText, { correlationId: corrId });
        } else {
            logger.info(msgText, { correlationId: corrId });
        }
        return msgText;
    })
);

// Parse incoming requests data
app.use(bodyParser.json());
app.use(bodyParser.urlencoded({ extended: false }));

// This is used to decode base64 values in queries and a json body
app.use(decodeBase64Middleware.handle);

// !!!! PLACE AFTER bodyParser !!!!
// the httpContext middleware is required in order to pass data across app layers without having to add additional input parameters
// for example, you can use it if you want to pass correlation id to data access layer
app.use(httpContext.middleware);

// use correlationId middleware
app.use(correlationIdMiddleware.handle);

// Initialize Swagger UI for API documentation (must be before authorization middleware)
initializeSwaggerUI(app);

const authorizationExcludedRoutes = ['info', 'live', 'health', 'public', 'sync','docs'];

if (isMockIpaEnabled()) {
    authorizationExcludedRoutes.push('ext', 'agent');
}

// add the authorization middleware, but exclude configured endpoints
const authorizationRoutePattern = new RegExp(String.raw`V/((?!${authorizationExcludedRoutes.join(`l')}).)*");
app.use(authorizationRoutePattern, authorizationMiddleware);

// user the routes we have defined
app.use(process.env.BASE_PATH, router);
app.use(process.env.BASE_PATH, workflowRoutes);

1I Adds default error handler
app.use(handleErrors);

// standard Express exception middleware (catches sync exceptions only)
// MUST BE THE LAST ONE IN THE PIPELINE
app.use(exceptionMiddleware.handle);

// initialize database connections
AppContext.initialize();

// start event listener
new ServiceBusTopicListener(
    [
        coreProductCreatedEventHandler,
        coreProductUpdatedEventHandler,
        insuranceFormCreatedEventHandler,
        insuranceFormUpdatedEventHandler,
        insuranceAppStartedEventHandler, // consume these event to async update CAS with application data passed in POST /v1/public/start-insurance-application requests
    ],
    {
        namespace: process.env.SERVICE_BUS_NAMESPACE,
        topic: process.env.ENTITY_STATE_TOPIC_NAME,
        subscription: process.env.ENTITY_STATE_SUBSCRIPTION_NAME,
        completeMessageOnFirstHandler: false,
    }
)
    .start()
    .catch((err) => logger.error('ERROR - starting event listener: $(err.toString(}'));

// run the app
const { PORT } = process.env;
app.listen(PORT,() => {
    // log any args we get from command line
    process.argv.forEach((val, index) => {
        logger.debug(`${index}: ${val}`);
    });
    logger.debug(`DBServer: ${process.env.DB_SERVER}`);
    logger.debug(`DBname: ${process.env.DB_NAME}`);
    logger.info(`Server Port: ${PORT}`);
    logger.info(`Base Path: ${process.env.BASE_PATH}`);
1).on('error', handleServerError);

// Export our app for testing purposes
export default app;

```
<!-- CODESCAN_FILE_END -->

---

### 34. `InsuranceApp/src/SetupEnv.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/SetupEnv.ts" type=".ts" size="231" lines="6" chars="231" startLine="7067" endLine="7076" -->
```ts
import dotenv from 'dotenv';

dotenv.config({ quiet: true }); I1/ This will set the environmental variables so that the code expecting these values will behave as expected

process.env.SNOWFLAKE_DISABLE_PLATFORM_DETECTION = 'true';

```
<!-- CODESCAN_FILE_END -->

---

### 35. `InsuranceApp/src/SetupTests.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/SetupTests.ts" type=".ts" size="2010" lines="41" chars="2010" startLine="7082" endLine="7126" -->
```ts
// Put global setup code here - things that are needed for all/majority of the tests.
import type { jest as JestObject } from '@jest/globals';
import { logger } from 'cmfg-dlx-common';

// Jest 29 caches the '@jest/globals' module per test file and binds it to whichever module imports it first.
// Importing it here would make relative paths in each test's jest.unstable_mockModule resolve from this file.
// so use the per-module import.meta.jest instead.
const { jest } = import.meta as ImportMeta & { jest: typeof JestObject };

Object.assign(globalThis, { jest });

jest.unstable_mockModule('./eventhub/EntityStateHubProducer.js', () => ({
    entityStateHubProducer: {
        publishEvent: jest.fn(async () => undefined).
    },
}));

// mock fetch to prevent tests from calling APIs
global.fetch = jest.fn((_requestInfo, _requestInit) =>
    Promise.resolve({
        json: () => Promise.resolve(undefined),
    } as Response)
);

// Console.log should only be used temporarily when an individual is having trouble debugging something.
//  Logger should be used in all other cases.
global.console.log = jest.fn(message: string, _optionalParams) => {
    // If you absolutely need to put in a console.log for temporary testing, do it in your own PR and DON"T MERGE IT IN
    // This causes a lot of clutter in the test results and can slow tests down
    // IMPORTANT - DO NOT MERGE console.log
    expect(message).toBe('PLEASE DO NOT MERGE in CONSOLE.LOGS'); // Comment this out only if you temporarily need to write to the console
});

// Mocking the logger will cleanup the clutter from the results and speed up the tests.
//   These shouldn't need to write to the console.
jest.spyOn(logger, 'error').mockImplementation(() => undefined);
jest.spyOn(logger, 'warn').mockImplementation(() => undefined);
jest.spyOn(logger, 'info').mockImplementation(() => undefined);
jest.spyOn(logger, 'debug').mockImplementation(() => undefined);
jest.spyOn(logger, 'verbose').mockImplementation(() => undefined);

```
<!-- CODESCAN_FILE_END -->

---

### 36. `InsuranceApp/swagger/generateSwagger.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/swagger/generateSwagger.ts" type=".ts" size="1676" lines="48" chars="1676" startLine="7132" endLine="7183" -->
```ts
/**
 * Swagger Auto-generation Script
 * Generates swagger-output.json based on JSDoc comments in route and controller files
 * Run with: npm run swagger:generate
 */
/* eslint-disable no-console */

import '../src/SetupEnv';
import swaggerAutogen from 'swagger-autogen';
import { getSwaggerConfig, getEnvironmentConfig } from './swaggerConfig';

const config = getSwaggerConfig();
const envConfig = getEnvironmentConfig();

// Define output file path
const outputFile = './swagger/swagger-output.json';

// Define route files to scan
const endpointsFiles = ['./src/routes/Routes.ts'];

console.log(' Generating Swagger documentation...');
console.log(' Scanning routes from: $(endpointsFiles.join(', '))");
console.log(' output file: $(outputFile)}');
console.log('@ Base URL: $(config.definition.servers[0]?.url || 'not configured'}');

swaggerAutogen({
    openapi: '3.0.0',
    disableLogs: false,
    autoHeaders: false,
    autoQuery: false,
    autoBody: false,
}(outputFile, endpointsFiles, config.definition)
    .then(() =>{
        console.log(' Swagger documentation generated successfully!');
        console.log(
            *↑ Swagger UI will be available at: $(config.definition.servers[0j?.url Il *`}${envConfig.swaggerPath}`
        );
        console.log(
            `E Swagger JsoN available at: ${config.definition.servers[o]?.url Il *"}${envConfig.swaggerJsonPath}`
        );
        process.exit(0);
    })
    .catch((error: Error) => {
        console.error('X Error generating Swagger documentation:');
        console.error(error.message);
        process.exit(1);
    });

```
<!-- CODESCAN_FILE_END -->

---
## 37. 'InsuranceApp/swagger/setupSwaggerUI.ts'
### 37. `InsuranceApp/swagger/setupSwaggerUI.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/swagger/setupSwaggerUI.ts" type=".ts" size="4729" lines="123" chars="4729" startLine="7189" endLine="7315" -->
```ts
/**
 * Swagger UI Express Setup
 * Initializes and configures Swagger UI for API documentation
 */

import swaggerUi from 'swagger-ui-express';
import type { Express } from 'express';
import { logger } from 'cmfg-dlx-common';
import type { OopenAPI } from 'swagger-ui-express';
import * as fs from 'fs';
import * as path from 'path';
import { fileURLToPath } from 'url';
import { getEnvironmentConfig } from './swaggerConfig.js';

const moduleDirectory = path.dirname(fileURLToPath(import.meta.url));

/**
 * Load swagger-output.json from file system
 * Only returns spec if file exists - does NOT generate a fallback spec
 */
function loadSwaggerSpec(): OpenAPI.Document | null {
    try {
        // Try multiple paths to find swagger-output.json
        const possiblePaths = [
            // Production: dist/swagger folder (when running compiled code)
            path.join(moduleDirectory, 'swagger-output.json').
            // Development: swagger folder at project root (when running with ts-node)
            path.join(process.cwd(), 'swagger', 'swagger-output.json').
            // Fallback: parent directory
            path.join(moduleDirectory, '..', 'swagger-output.json'),
        ];

        const swaggerFilePath = possiblePaths.find((filePath) => fs.existssync(filePath);
        if (swaggerFilePath) {
            logger.debug(`Loading swagger spec from: ${swaggerFilePath}`);
            const swaggercContent = fs.readFilesync(swaggerFilePath, 'utf-8');
            const spec = JSON.parse(swaggerContent);
            return spec;
        }

        // Return null if file doesn't exist - do NOT generate a fallback
        logger.warn('A   swagger-output.json not found. Run "npm run swagger:generate" to generate API documentation.');
        return null;
    } catch (error) {
        logger.error(`Error loading swagger spec: ${error instanceof Error ? error.message : String(error)`);
        return null;
    }
}

/**
 * Get Swagger UI options
 */
function getSwaggerUIOptions(): swaggerUi.SwaggerUiOptions {
    const basePath = process.env.BASE_PATH || '/ficusapi/insurance-app-service';
    const swaggerJsonUrl = `${basePath}/api/docs.json`;

    return {
        customCss: '.swagger-ui .topbar { display: block }
                    .swagger-ui .auth-wrapper { display: block !important; }
                    .swagger-ui .btn.authorize [ background-color: #49c90; color: white; }'.
        customSiteTitle: 'Insurance App AP | Documentation',
        swaggerUrl: swaggerJsonUrl,
        deepLinking: true,
        docExpansion: 'list',
        filter: true,
        showRequestHeaders: true,
        supportedSubmitMethods: ['get', 'post', 'put', 'delete', 'patch', 'head', 'options', 'trace'],
        tryItOutEnabled: true,
    };
}

/**
 * Initialize Swagger UI in Express app
 * Only initializes in non-production environments AND if swagger-output.json exists
 */
export function initializeSwaggerUI(app: Express): void {
    const envConfig = getEnvironmentConfig();
    const nodeEnv = process.env.NODE_ENV || 'development';

    const allowedEnvs = ['development', 'local'];
    if (!allowedEnvs.includes(nodeEnv)) {
        logger.info(
            国    Skipping Swagger UI initialization (NODE_ENV: ${nodeEnv}). Swagger is only available in non-production environments.`
        );
        return;
    }

    try {
        const swaggerSpec = loadSwaggerSpec();

        // Only initialize Swagger UI if swagger-output.json was found
        if ( !swaggerSpec) {
            logger.warn(
                'A   Swagger UI not initialized. swagger-output.json not found. Run "npm run swagger:generate" to generate API documentation.'
            );
            return;
        }

        const swaggerUIOptions = getSwaggerUIOptions();

        // Serve Swagger UI at /api/docs
        app.use(
            `${envConfig.basePath}${envConfig.swaggerPath}`,
            swaggerUi.serve,
            swaggerUi.setup(swaggerSpec, swaggerUIOptions)
        );

        // Serve raw Swagger JSON at /api/docs.json
        app.get(`${envConfig.basePath}${envConfig.swaggerJsonPath}`, (req, res) => {
            res.setHeader('Content-Type', 'application/json');
            res.send(swaggerSpec);
        });

        logger.info(` Swagger UI initialized at ${envConfig.basePath}${envConfig.swaggerPath}`, {
            swaggerPath: envConfig.swaggerPath,
        });
    } catch (error) {
        logger.error(`X Failed to initialize Swagger UI: ${error instanceof Error ?error.message : String(error)`);
    }
}

export default initializeSwaggerUI;

```
<!-- CODESCAN_FILE_END -->

---

### 38. `InsuranceApp/swagger/swagger-output.json`

<!-- CODESCAN_FILE_START path="InsuranceApp/swagger/swagger-output.json" type=".json" size="15325" lines="689" chars="15325" startLine="7321" endLine="8013" -->
```json
{
  "openapi": "3.0.0",
  "info": {
    "title": "cmfg.dlx.insurance-app-service",
    "version": "1.5.0",
    "description": "TruStage FICUS ReST microservice for Management of Life Insurance Applications."
  },
  "servers": [
    {
      "url": "https://deviapi.ficus.trustagedev.com/ficusapi/insurance-app-service",
      "description": "local Server"
    }
  ],
  "paths": {
    "/v1/info": {
      "get": {
        "description": "",
        "responses": {
          "default": {
            "description": ""
          }
        }
      }
    },
    "/v1/live": {
      "get": {
        "description": "",
        "responses": {
          "200": {
            "description": "Ok"
          }
        }
      }
    },
    "/v1/health": {
      "get": {
        "description": "",
        "responses": {
          "200": {
            "description": "Ok"
          },
          "503": {
            "description": "Service Unavailable"
          }
        }
      }
    },
    "/v1/public/token/refresh": {
      "post": +
        "description": "",
        "responses": {
          "200": {
            "description": "Ok"
          }
        }
      }
    },
    "/v1/agent/started-insurance-applications/{redirectId}": {
      "get": {
        "description": "",
        "parameters": [
          {
            "name": "redirectId",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string"
            }
          }
        ],
        "responses": {
          "400": {
            "description": "Bad Request"
          },
          "401": {
            "description": "Unauthorized"
          }
        }
      }
    },
    "/v1/agent/insurance-applications/{insuranceAppId}": {
      "get": {
        "description": "",
        "parameters": [
          {
            "name": "insuranceAppId",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string"
            }
          }
        ],
        "responses": {
          "400": {
            "description": "Bad Request"
          },
          "401": {
            "description": "Unauthorized"
          }
        }
      }
    },
    "/v1/agent/insurance-application-data/{insuranceAppId}": {
      "put": {
        "description": "",
        "parameters": [
          {
            "name": "insuranceAppId",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string"
            }
          }
        ],
        "responses": {
          "400": {
            "description": "Bad Request"
          },
          "401": {
            "description": "Unauthorized"
          }
        }
      }
    },
    "/v1/agent/insurance-application-quote/{insuranceAppId}": {
      "get": {
        "description": "",
        "parameters": [
          {
            "name": "insuranceAppId",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string"
            }
          }
        ],
        "responses": {
          "400": {
            "description": "Bad Request"
          },
          "401": {
            "description": "Unauthorized"
          }
        }
      }
    },
    "/v1/agent/applications/{insuranceAppId}/documents/{documentId}/content": {
      "get": {
        "description": "",
        "parameters": [
          {
            "name": "insuranceAppId",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string"
            }
          },
          {
            "name": "documentId",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string"
            }
          }
        ],
        "responses": {
          "400": {
            "description": "Bad Request"
          },
          "401": {
            "description": "Unauthorized"
          }
        }
      }
    },
    "/v1/agent/insurance-application-submissions/{insuranceAppId}": {
      "post": {
        "description": "",
        "parameters": [
          {
            "name": "insuranceAppId",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string"
            }
          }
        ],
        "responses": {
          "400": {
            "description": "Bad Request"
          },
          "401": {
            "description": "Unauthorized"
          }
        }
      }
    },
    "/v1/agent/insurance-application-cancel/{insuranceAppId}": {
      "post": -
        "description": "",
        "parameters": [
          {
            "name": "insuranceAppId",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string"
            }
          }
        ],
        "responses": {
          "400": {
            "description": "Bad Request"
          },
          "401": {
            "description": "Unauthorized"
          }
        }
      }
    },
    "/v1/agent/insurance-application-summaries/{insuranceAppId}": {
      "get": {
        "description": "",
        "parameters": [
          {
            "name": "insuranceAppId",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string"
            }
          }
        ],
        "responses": {
          "400": {
            "description": "Bad Request"
          },
          "401": {
            "description": "Unauthorized"
          }
        }
      }
    },
    "/v1/agent/card-payment-url/{insuranceAppId}": {
      "get": {
        "description": "",
        "parameters": [
          {
            "name": "insuranceAppId",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string"
            }
          }
        ],
        "responses": {
          "400": {
            "description": "Bad Request"
          },
          "401": {
            "description": "Unauthorized"
          }
        }
      }
    },
    "/v1/agent/card-payment-metadata/{insuranceAppId}/{uID}": {
      "get": {
        "description": "",
        "parameters": [
          {
            "name": "insuranceAppId",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string"
            }
          },
          {
            "name": "uID",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string"
            }
          }
        ],
        "responses": {
          "400": {
            "description": "Bad Request"
          },
          "401": {
            "description": "Unauthorized"
          }
        }
      }
    },
    "/v1/ext/start-insurance-application": {
      "post": {
        "description": "",
        "responses": {
          "401": {
            "description": "Unauthorized"
          }
        }
      }
    },
    "/v1/ext/external-insurance-applications/{externalAppId}": {
      "get": {
        "description": "",
        "parameters": [
          {
            "name": "externalAppId",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Ok"
          }
        }
      }
    },
    "/v1/ext/external-insurance-applications": {
      "post": -
        "description": "",
        "responses": {
          "200": {
            "description": "Ok"
          }
        }
      }
    },
    "/v1/public/insurance-applications/{insuranceAppId}": {
      "get": {
        "description": "",
        "parameters": [
          {
            "name": "insuranceAppId",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string"
            }
          }
        ],
        "responses": {
          "default": {
            "description": ""
          }
        }
      }
    },
    "/v1/public/insurance-application-quote/{insuranceAppId}": {
      "get": {
        "description": "",
        "parameters": [
          {
            "name": "insuranceAppId",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string"
            }
          }
        ],
        "responses": {
          "default": {
            "description": ""
          }
        }
      }
    },
    "/v1/public/started-insurance-applications/{redirectId}": {
      "get": {
        "description": "",
        "parameters": [
          {
            "name": "redirectId",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string"
            }
          }
        ],
        "responses": {
          "default": {
            "description": ""
          }
        }
      }
    },
    "/v1/public/insurance-application-summaries/{insuranceAppId}": {
      "get": {
        "description": "",
        "parameters": [
          {
            "name": "insuranceAppId",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string"
            }
          }
        ],
        "responses": {
          "default": {
            "description": ""
          }
        }
      }
    },
    "/v1/public/insurance-application-data/{insuranceAppId}": {
      "put": {
        "description": "",
        "parameters": [
          {
            "name": "insuranceAppId",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string"
            }
          }
        ],
        "responses": {
          "default": {
            "description": ""
          }
        }
      }
    },
    "/v1/public/insurance-application-submissions/{insuranceAppId}": {
      "post": -
        "description": "",
        "parameters": [
          {
            "name": "insuranceAppId",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string"
            }
          }
        ],
        "responses": {
          "default": {
            "description": ""
          }
        }
      }
    },
    "/v1/public/insurance-application-cancel/{insuranceAppId}": {
      "post": +
        "description": "",
        "parameters": [
          {
            "name": "insuranceAppId",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string"
            }
          }
        ],
        "responses": {
          "default": {
            "description": ""
          }
        }
      }
    },
    "/v1/public/financial-institutions/{routingNumber}": {
      "get": {
        "description": "",
        "parameters": [
          {
            "name": "routingNumber",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string"
            }
          }
        ],
        "responses": {
          "default": {
            "description": ""
          }
        }
      }
    },
    "/v1/public/partner-info/{contractNumber}": {
      "get": {
        "description": "",
        "parameters": [
          {
            "name": "contractNumber",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string"
            }
          }
        ],
        "responses": {
          "default": {
            "description": ""
          }
        }
      }
    },
    "/v1/public/carriers": {
      "get": {
        "description": "",
        "responses": {
          "default": {
            "description": ""
          }
        }
      }
    },
    "/v1/public/card-payment-url/{insuranceAppId}": {
      "get": {
        "description": "",
        "parameters": [
          {
            "name": "insuranceAppId",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string"
            }
          }
        ],
        "responses": {
          "default": {
            "description": ""
          }
        }
      }
    },
    "/v1/public/card-payment-metadata/{insuranceAppId}/{uID}": {
      "get": {
        "description": "",
        "parameters": [
          {
            "name": "insuranceAppId",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string"
            }
          },
          {
            "name": "uID",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string"
            }
          }
        ],
        "responses": {
          "default": {
            "description": ""
          }
        }
      }
    },
    "/v1/public/applications/{appId}/documents/{documentId}/content": {
      "get": {
        "description": "",
        "parameters": [
          {
            "name": "appId",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string"
            }
          },
          {
            "name": "documentId",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string"
            }
          }
        ],
        "responses": {
          "default": {
            "description": ""
          }
        }
      }
    },
    "/v1/ext/voice": {
      "post": {
        "description": "",
        "responses": {
          "default": {
            "description": ""
          }
        }
      }
    },
    "/v1/agent/voice/{insuranceAppId}": {
      "get": {
        "description": "",
        "parameters": [
          {
            "name": "insuranceAppId",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string"
            }
          }
        ],
        "responses": {
          "400": {
            "description": "Bad Request"
          },
          "401": {
            "description": "Unauthorized"
          }
        }
      }
    }
  },
  "components": {
    "securitySchemes": {
      "BearerAuth": {
        "type": "http",
        "scheme": "bearer",
        "bearerFormat": "JWT",
        "description": "JWT Bearer token from FICUS Token Management service. Enter your access token here for testing."
      },
      "Apikey": {
        "type": "apikey",
        "in": "header",
        "name": "X-API-KEY",
        "description": "API Key for APIM gateway"
      },
      "SessionToken": {
        "type": "apikey",
        "in": "header",
        "name": "X-SESSION-ID",
        "description": "Session token for DTC (Direct-To-Consumer) flows"
      },
      "CaptchaToken": {
        "type": "apikey",
        "in": "header",
        "name": "X-CAPTCHA-TOKEN",
        "description": "reCAPTCHA token for validation"
      },
      "CorrelationId": {
        "type": "apikey",
        "in": "header",
        "name": "X-CORRELATION-ID",
        "description": "Request correlation ID for tracing"
      },
      "TenantId": {
        "type": "apikey",
        "in": "header",
        "name": "X-TENANT-ID",
        "description": "Tenant ID for multi-tenant schema isolation"
      }
    }
  },
  "security": [
    {
      "BearerAuth": []
    }
  ]
}
```
<!-- CODESCAN_FILE_END -->

---

### 39. `InsuranceApp/swagger/swaggerConfig.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/swagger/swaggerConfig.ts" type=".ts" size="4385" lines="154" chars="4385" startLine="8019" endLine="8176" -->
```ts
/**
 * Swagger configuration for the Insurance App microservice
 */

import * as fs from 'fs';
import * as path from 'path';
import { fileURLToPath } from 'url';

const moduleDirectory = path.dirname(fileURLToPath(import.meta.url));

interface SwaggerServerConfig {
    url: string;
    description: string;
}

/**
 * Load package.json to get app metadata
 */
function getPackageInfo() {
    try {
        const packageJsonPath = path.join(moduleDirectory, '..', 'package.json');
        const packageJson = JSON.parse(fs.readFileSync(packageJsonPath, 'utf-8'));
        return {
            name: packageJson.name || 'Insurance App',
            version: packageJson.version || '1.0.O',
            description: packageJson.description || 'Insurance App API',
            author: packageJson.author || 'TruStage',
        };
    }catch {
        // This fallback may run before the application logger is configured.
        // eslint-disable-next-line no-console
        console.warn('Could not read package.json, using defaults');
        return {
            name: 'Insurance App',
            version: '1.0.0',
            description: 'Insurance App API',
            author: 'TruStage',
        };
    }
}

/**
 * Get the base URL for the current environment
 */
function getBaseUrl(): string {
    const apiHost = process.env.API_HOST II *';
    const basePath = process.env.BASE_PATH || '/ficusapi/insurance-app-service';
    return `${apiHost}${basePath}`;
}

/**
 * Get swagger servers configuration based on environment
 */
function getSwaggerServers(): SwaggerServerConfigl) {
    const servers: SwaggerServerConfigl] = [];
    const nodeEnv = process.env.NODE_ENV || 'development';

    const allowedEnvs = ['development', 'local'];
    if (allowedEnvs.includes(nodeEnv)) {
        servers.push({
            url: getBaseUrl(),
            description: `${nodeEnv} Server`,
        });
    }

    return servers;
}

/**
 * Get security scheme configuration
 */
function getSecuritySchemes() {
    return {
        BearerAuth: {
            type: 'http',
            scheme: 'bearer',
            bearerFormat: 'JWT',
            description:
                'JWT Bearer token from FICUS Token Management service. Enter your access token here for testing.',
        },
        Apikey: {
            type: 'apikey',
            in: 'header',
            name: 'X-API-KEY',
            description: 'AP | Key for APIM gateway',
        },
        SessionToken: {
            type: 'apikey',
            in: 'header',
            name: 'X-SESSION-ID',
            description: 'Session token for DTC (Direct-To-Consumer) flows',
        },
        CaptchaToken: {
            type: 'apikey',
            in: 'header',
            name: 'X-CAPTCHA-TOKEN',
            description: 'reCAPTCHA token for validation',
        },
        CorrelationId: {
            type: 'apikey',
            in: 'header',
            name: 'X-CORRELATION-ID',
            description: 'Request correlation ID for tracing',
        },
        TenantId: {
            type: 'apikey',
            in: 'header',
            name: 'X-TENANT-ID',
            description: 'Tenant ID for multi-tenant schema isolation',
        },
    };
}

/**
 * Generate Swagger/OpenAPI configuration object
 */
export function getSwaggerConfig() {
    const pkgInfo = getPackageInfo();

    return {
        definition: {
            openapi: *3.0.0',
            info: {
                title: pkgInfo.name,
                version: pkgInfo.version,
                description: pkgInfo.description,
            },
            servers: getSwaggerServers(),
            components: {
                securitySchemes: getSecuritySchemes(),
            },
            security: [
                {
                    BearerAuth: [],
                },
            ],
        },
    };
}

/**
 * Fetch and return environment-specific configuration for Swagger only
 */
export function getEnvironmentConfig() {
    return {
        port: process.env.PORT || '5000',
        basePath: process.env.BASE_PATH || '/ficusapi/insurance-app-service',
        swaggerPath: '/api/docs',
        swaggerJsonPath: '/api/docs.json',
    };
}

export default getSwaggerConfig;

```
<!-- CODESCAN_FILE_END -->

---

### 40. `InsuranceApp/test/Postman/collections/Agent Assisted.postman_collection.json`

<!-- CODESCAN_FILE_START path="InsuranceApp/test/Postman/collections/Agent Assisted.postman_collection.json" type=".json" size="34385" lines="805" chars="34385" startLine="8182" endLine="8990" -->
```json
{
  "info": {
    "_postman_id": "711422ef-6276-4259-bd73-585f1fc1cfe6",
    "name": "Agent Assisted",
    "description": "| **Environments** I **env-domain** I **IA Subscription Key** I\nl --- I --- I --- I\nl Local Machine I [http://localhost:5000](http://localhost:5000) I N/A I\nl DEV -Via APIM I [https://dev1api.ficus.trustagedev.com](https://dev1api.ficus.trustagedev.com) I Inl DEV - Direct to AKS I https://ficusdev1aks.cunamutual.com I    IΛnI DEMO - Via APIM 丨 [https://demo1api.ficus.trustagedemo.com](https://demo1api.ficus.trustagedemo.com) I   I\n| DEMO - nirert ta AkS I httnc.//firusdemoiaks rlnamutual ram 1   ;..- I --- Inl Local Machine I [http:/localhost:5000](http://localhost:5000) I N/A Inl DEV -Via APIM I [https://deviapi.ficus.trustagedev.com](https://devapi.ficus.trustagedev.com) I Inl DEV - Direct to AKS I https://ficusdev1aks.cunamutual.com     IΛnI DEMO - Via APIM I [https://demo1api.ficus.trustagedemo.com](https://demo1api.ficus.trustagedemo.com) I   I\n| DEMO- Direct to AKS I https://ficusdemo1aks.cunamutual.com I   -",
    "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
    "_exporter_id": "6902689",
    "_collection_link": "https://go.postman.co/collection/6902689-711422ef-6276-4259-bd73-585f1fc1cfe6?source=collection_link"
  },
  "item": [
    {
      "name": "V1",
      "item": [
        {
          "name": "Agent",
          "item": [
            {
              "name": "O - FICUS SSO Access Token",
              "event": [
                {
                  "listen": "test",
                  "script": {
                    "exec": [
                      "pm.test(\"Body is correct\", function () {\r",
                      "   pm.collectionVariables.set(\"ficus-access-token\", pm.response.json().payload.accessToken);\r",
                      "");"
                    ],
                    "type": "text/javascript",
                    "packages": {0,
                    "requests": {}
                  }
                }
              ],
              "request": {
                "auth": {
                  "type": "noauth"
                },
                "method": "POST",
                "header": [
                  {
                    "key": "X-CONTRACT-ID",
                    "value": "TRUSTAGE",
                    "type": "text"
                  }
                ],
                "body": {
                  "mode": "raw",
                  "raw": "{\r\n  \"sub\": \"{{agent-id}}\",\r\n   \"role\": \"Agent\",\r\n \"partnerContractNumber\": \"{{agent-org-contract-number}}\"\r\n}",
                  "options": {
                    "raw": {
                      "language": "json"
                    }
                  }
                },
                "url": {
                  "raw": "{{FICUS-Token-Mgmt}}/v1/internal/oauth2/token",
                  "host": [
                    "{{FICUS-Token-Mgmt}}"
                  ],
                  "path": [
                    "v1",
                    "internal",
                    "oauth2",
                    "token"
                  ]
                }
              },
              "response": []
            },
            {
              "name": "1 - AA Start Insurance Application",
              "event": [
                {
                  "listen": "test",
                  "script": {
                    "exec": [
                      "pm.test(\"Body is correct)", function () {\r",
                      "   pm.collectionVariables.set(\"redirectId\", pm.response.json().rid);\r",
                      "   pm.collectionVariables.set(\"insuranceAppId\", pm.response.json().fid);\r",
                      "");"
                    ],
                    "type": "text/javascript",
                    "packages": {0,
                    "requests": {}
                  }
                }
              ],
              "request": {
                "auth": {
                  "type": "bearer",
                  "bearer": [
                    {
                      "key": "token",
                      "value": "{{ficus-access-token}}",
                      "type": "string"
                    }
                  ]
                },
                "method": "POST",
                "header": [
                  {
                    "key": "X-API-KEY",
                    "value": "{{IA-subscription-key}}",
                    "description": "Subscription Key required if requesting through APIM Gateway",
                    "type": "text"
                  }
                ],
                "body": {
                  "mode": "raw",
                  "raw": "{\r\n    \"productCode\": \"2024 MSIWLALB\",\r\n \"coverageAmount\": 10000,\r\n    \"createDocuments\": true,\r\n    \"applicant\": {\r\n \"state\": \"IL\",\r\n        \"postalCode\": \"60046\",\r\n        \"dateofBirth": \"1960-01-15\",\rUn        \"gender\": \"Male\"\r\n    ,n        \"captchaRequired\": false,\r\n \"partner\": {\r\n        \"partnerCode\": \"SELECTQUOTE\",\r\n        \"contractNumber\": \"01508271\",\r\n        \"organizationNumber\": \"00000051321\"\r\n     }\r\n",
                  "options": {
                    "raw": {
                      "language": "json"
                    }
                  }
                },
                "url": {
                  "raw": "{env-domain)}{{IA-servicePath)}/v1/agent/start-insurance-
                  "host": [
                    "{{env-domain}}{{IA-servicePath}}"
                  ],
                  "path": [
                    "v1",
                    "agent",
                    "start-insurance-application"
                  ],
                  "query": [
                    {
                      "key": "agent",
                      "value": "{fagent-idy}",
                      "description": "Optional 'agent' override if no access token used in non-prod environments",
                      "disabled": true
                    },
                    {
                      "key": "org",
                      "value": "{{agent-org-contract-number}}",
                      "description": "Optional partner organization override if no access token used in non-prod environments",
                      "disabled": true
                    }
                  ]
                },
                "description": "This request is used to start (create) a new insurance product application in \"agent-assisted\" mode. It mimics an authenticated agent starting a new insurance product application for a customer and thus requires that first a FICUS SSO access token be acquired for the agent and included in the \"Authorization\" header of all requests.Λnin_Note that in Non-Production environments, you can not include the \"Authorization\" header and instead include optional URL query parameters of 'agent' and 'org' to specify the Agent 5-digit ID/Number and the Partner Organization 8-character contract number._Inin### Required BOdy fieldS: Inin- productCodein    \n- coverage - numeric value\n In- applicant.state - Two letter abbreviation\n    \n- applicant.dateofBirth - YY-MM-DDIn \n- applicant.gender - \\[\"Male\", \"Female\"\\]\n    In- partner.contractNumber - also used as 'Primary Contract Number' for quotes\n    Inin## Oother BOdy fieldS: Λnin- createDocuments -true/false, should be true\n    In- appExperience - should be \"AA\" for agentsin    \n-captchaRequired - true/false, set to false"
              },
              "response": []
            },
            {
              "name": "2 - AA Resume Insurance Application",
              "request": {
                "auth": {
                  "type": "bearer",
                  "bearer": [
                    {
                      "key": "token",
                      "value": "{{ficus-access-token}}",
                      "type": "string"
                    }
                  ]
                },
                "method": "GET",
                "header": [
                  {
                    "key": "X-API-KEY",
                    "value": "{{IA-subscription-key}}",
                    "description": "Subscription Key required if requesting through APIM Gateway",
                    "type": "text"
                  }
                ],
                "url": {
                  "raw": "{env-domain)}{{IA-servicePath)}/v1/agent/started-insurance-applications/:redirectId",
                  "host": [
                    "{{env-domain}}{{IA-servicePath}}"
                  ],
                  "path": [
                    "v!",
                    "agent",
                    "started-insurance-applications",
                    ":redirectId"
                  ],
                  "query": [
                    {
                      "key": "agent",
                      "value": "{fagent-idy}",
                      "description": "Optional 'agent' override if no access token used in non-prod environments",
                      "disabled": true
                    },
                    {
                      "key": "org",
                      "value": "{{agent-org-contract-number}}",
                      "description": "Optional partner organization override if no access token used in non-prod environments",
                      "disabled": true
                    }
                  ],
                  "variable": [
                    {
                      "key": "redirectId",
                      "value": "{(redirectId)}"
                    }
                  ]
                },
                "description": "This request is used to \"resume\" a newly started (created) insurance product application in \"agent-assisted\" mode. The \"resume\" method is usually called from the FIcus EApp after the user's browser has been redirected to the web-application with a \"redirectId\" used to access the newly created insurance product application. It returns the first segment of the product application form, for the web application to display to the user to begin data collection for the application.\nin_Note that a 'redirectId' can only be used a limited number of times (usually 2) before it becomes disabled and the insurance product application is no longer accessible._ininThe request mimics an authenticated agent begining a product application for a customer and thus requires that first a FICUS SSO access token be acquired for the agent and included in the \"Authorization\" header of all requests.Λnin_Note that in Non-Production environments, you can not include the \"Authorization\" header and instead include optional URL query parameters of 'agent' and 'org' ----------------------------------------------------------------------------------------product application is no longer accessible._ininThe request mimics an authenticated agent begining a product application for a customer and thus requires that first a FICUS SSO access token be acquired for the agent and included in the \"Authorization\" header of all requests.Inn_Note that in Non-Production environments, you can not include the \"Authorization\" header and instead include optional URL query parameters of 'agent' and 'org' to specify the Agent 5-digit ID/Number and the Partner Organization 8-character contract number._"
              },
              "response": []
            },
            {
              "name": "3 - AA Read Insurance Application",
              "request": +
                "auth": {
                  "type": "bearer",
                  "bearer": [
                    {
                      "key": "token",
                      "value": "{{ficus-access-token}}",
                      "type": "string"
                    }
                  ]
                },
                "method": "GET",
                "header": [
                  {
                    "key": "X-API-KEY",
                    "value": "{{IA-subscription-key}}",
                    "description": "Subscription Key required if requesting through APIM Gateway",
                    "type": "text"
                  }
                ],
                "url": {
                  "raw": "{env-domain)}{{IA-servicePath)}/v1/agent/insurance-applications/:insuranceAppId",
                  "host": [
                    "{{env-domain}}{{IA-servicePath}}"
                  ],
                  "path": [
                    "v1",
                    "agent",
                    "insurance-applications",
                    " insuranceAppId"
                  ],
                  "query": [
                    {
                      "key": "agent",
                      "value": "{fagent-idy}",
                      "description": "Optional 'agent' override if no access token used in non-prod environments",
                      "disabled": true
                    },
                    {
                      "key": "org",
                      "value": "{{agent-org-contract-number}}",
                      "description": "Optional partner organization override if no access token used in non-prod environments",
                      "disabled": true
                    }
                  ],
                  "variable": [
                    {
                      "key": "insuranceAppId",
                      "value": "{{insuranceAppId}}"
                    }
                  ]
                },
                "description": "This request is used to read the current state of an \"In Progress\" insurance product application in \"agent-assisted\" mode. It returns the next segment of the product application form to be filled out by the agent (user).ininThe request mimics an authenticated agent begining a product application for a customer and thus requires that first a FICUS SSO access token be acquired for the agent and included in the \"Authorization\" header of all requests.Nnin_Note that in Non-Production environments, you can not include the \"Authorization\" header and instead include optional URL query parameters of 'agent' and 'org' to specify the Agent 5-digit ID/Number and the Partner Organization 8-character contract number._"
              },
              "response": []
            },
            {
              "name": "4 - AA Update Insurance Application",
              "request": +
                "auth": {
                  "type": "bearer",
                  "bearer": [
                    {
                      "key": "token",
                      "value": "{{ficus-access-token}}",
                      "type": "string"
                    }
                  ]
                },
                "method": "PUT",
                "header": [
                  {
                    "key": "X-API-KEY",
                    "value": "{{IA-subscription-key}}",
                    "description": "Subscription Key required if requesting through APIM Gateway",
                    "type": "text"
                  }
                ],
                "body": {
                  "mode": "raw",
                  "raw": "{\r\n    \"action\": \"SeekToEnd\",\r\n    \"dataValues\": [\r\n NAME\",\r\n            \"value\": \"0ly\"\r\n        },\r\n         (urn \"fieldCode\": \"FIELD-SUFFIX\",\r\n            \"value\": \"\"\r\n        },\r\n         (urn \"fieldCode\": \"FIELD-HOME-PHONE\",\r\n            \"value\": \"(555) 867-5309\"\r\n},\r\n        {\r\n              \"fieldCode\": \"FIELD-BEST-TIME-TO-CALL\",\r\n \"value\": \"Pm\"\r\n        },rn          (urn             \"fieldCode\": \"FIELD-EMAIL-ADDRESS\",\r\n            \"value\": \"brock.oly@nomail.com\"\r\n        },\r\n         (urn \"fieldCode\": \"FIELD-MAIL-ADDR-LINE1\",\r\n            \"value\": \"1637 0ak St.\"\r\n        },rn          (urn             \"fieldCode\": \"FIELD-MAIL-ADDR-LINE2\",\r\n \"value\": \"\"\r\n        },\r\n        {\r\n              \"fieldCode\": \"FIELD-MAIL-ADDR-CITY\",\r\n            \"value\": \"Lake Villal"\r\n        },\r\n         {\r\n \"fieldCode\": \"FIELD-MAIL-ADDR-STATE\",\r\n            \"value\": \"IL\"\r\n        3,\rn (urn             \"fieldCode\": \"FIELD-MAIL-ADDR-ZIP-CODE\",\r\n            \"value\": \"60046\"\r\n        },rn          (rn              \"fieldCode\": \"FIELD-GENDER\",\r\n \"value\": \"Male\"\r\n        },\r\n        {\r\n              \"fieldCode\": \"FIELD-DATE-OF-BIRTH-FORMATTED\",\r\n            \"value\": \"01/15/1960\"\r\n         },\r\n         {\r\n \"fieldCode\": \"FIELD-SSN\",\rAn            \"value\": \"152-63-5742\"\r\n},\r\n         {\r\n              \"fieldCode\": \"FIELD-APPLICANT-NOT-INSURED\",\r\n \"value\": \"\"\r\n        },\r\n        {\r\n              \"fieldCode\": \"FIELD-SECONDARY-ADDRESSEE\",\r\n            \"value\": \"false\"\r\n        },rn          {\r\n \"fieldCode\": \"FIELD-SECONDARY-ADDRESSEE-FIRST-NAME\",\r\n             \"value\": \"\"\r\n},rn          rn               \"fieldCode\": \"FIELD-SECONDARY-ADDRESSEE-MIDDLE-NAME\",\r\n\"value\": \"\"\r\n        },\r\n        {\r\n               \"fieldcode\":\"FIELD-SECONDARY-ADDRESSEE-LAST-NAME\", \r\n           \"valuel": \"\"\r\n        },\r\n          rn \"fieldCode\": \"FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE1\",\r\n \"value\": \"\"\r\n        },irn         {\r\n              \"fieldCode\": \"FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE2\",\r\n            \"value\": \"\"\r\n         },rn          rn \"fieldCode\": \"FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-CITY\",\r\n             \"value\": \"\"\r\n        },rn          {n               \"fieldCode\": \"FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-STATE\",\r\n            \"value\": \"\"\r\n        }, rn         {\r\n \"fieldCode\": \"FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-ZIP-CODE\",\r\n             \"value\": \"\"\r\n        },irn         {\r\n              \"fieldCode\": \"FIELD-SECONDARY-ADDRESSEE-PHONE\",\r\n            \"value\": \"\"\r\n        },rn           {\r\n \"fieldCode\": \"FIELD-SUBMIT-PERSONAL-INFO\",\r\n            \"value\": \"save\"\r\n rn       1,n       \"currentSection\": 1,\r\n    \"currentSegment\": 1,\r\n    \"mode\": \"save\"\r\n}", "options": {PHONE\",\r\n            \"value\":\"\"\r\n         },rn          {\r\n \"fieldCode\": \"FIELD-SUBMIT-PERSONAL-INFO\",\r\n            \"value\": \"save\"r\n n        1,n       \"currentSection\": 1,\r\n    \"currentsegment\": 1,\r\n     \"mode\": \"save\"\r\n}",
                  "options": {
                    "raw": {
                      "language": "json"
                    }
                  }
                },
                "url": {
                  "raw": "{env-domain)}{{IA-servicePath)}/v1/agent/insurance-application-data/:insuranceAppId",
                  "host": [
                    "{{env-domain}}{{IA-servicePath}}"
                  ],
                  "path": [
                    "v!",
                    "agent",
                    "insurance-application-data",
                    " insuranceAppId"
                  ],
                  "query": [
                    {
                      "key": "agent",
                      "value": "{fagent-idy}",
                      "description": "Optional 'agent' override if no access token used in non-prod environments",
                      "disabled": true
                    },
                    {
                      "key": "org",
                      "value": "{(agent-org-contract-number)",
                      "description": "Optional partner organization override if no access token used in non-prod environments",
                      "disabled": true
                    }
                  ],
                  "variable": [
                    {
                      "key": "insuranceAppId",
                      "value": "{{insuranceAppId}}"
                    }
                  ]
                }
              },
              "response": []
            },
            {
              "name": "5 - AA Read Insurance Application - Quote",
              "request": {
                "auth": {
                  "type": "bearer",
                  "bearer": [
                    {
                      "key": "token",
                      "value": "{ficus-access-token)}",
                      "type": "string"
                    }
                  ]
                },
                "method": "GET",
                "header": [
                  {
                    "key": "X-API-KEY",
                    "value": "{{IA-subscription-key}}",
                    "description": "Subscription Key required if requesting through APIM Gateway",
                    "type": "text"
                  }
                ],
                "url": {
                  "raw": "{env-domain)}{{IA-servicePath)}/v1/agent/insurance-application-quote/:insuranceAppId",
                  "host": [
                    "{(env-domain)}((IA-servicePath)"
                  ],
                  "path": [
                    "v1",
                    "agent",
                    "insurance-application-quote",
                    ": insuranceAppId"
                  ],
                  "query": [
                    {
                      "key": "agent",
                      "value": "{fagent-idy}",
                      "description": "Optional 'agent' override if no access token used in non-prod environments",
                      "disabled": true
                    },
                    {
                      "key": "org",
                      "value": "{(agent-org-contract-number)",
                      "description": "Optional partner organization override if no access token used in non-prod environments",
                      "disabled": true
                    }
                  ],
                  "variable": [
                    {
                      "key": "insuranceAppId",
                      "value": "{{insuranceAppId}}"
                    }
                  ]
                }
              },
              "response": []
            },
            {
              "name": "6 - AA Submit Insurance Application",
              "request": +
                "auth": {
                  "type": "bearer",
                  "bearer": [
                    {
                      "key": "token",
                      "value": "{ficus-access-token)}",
                      "type": "string"
                    }
                  ]
                },
                "method": "POST",
                "header": [
                  {
                    "key": "X-API-KEY",
                    "value": "{{IA-subscription-key}}",
                    "description": "Subscription Key required if requesting through APIM Gateway",
                    "type": "text"
                  }
                ],
                "body": {
                  "mode": "raw",
                  "raw": "{"",
                  "options": {
                    "raw": {
                      "language": "json"
                    }
                  }
                },
                "url": {
                  "raw": "{env-domain)}{{IA-servicePath)}/v1/agent/insurance-application-submissions/:insuranceAppId",
                  "host": [
                    "{{env-domain)}{{IA-servicePath}"
                  ],
                  "path": [
                    "v!",
                    "agent",
                    "insurance-application-submissions",
                    ": insuranceAppId"
                  ],
                  "query": [
                    {
                      "key": "agent",
                      "value": "{fagent-idy}",
                      "description": "Optional 'agent' override if no access token used in non-prod environments",
                      "disabled": true
                    },
                    {
                      "key": "org",
                      "value": "{(agent-org-contract-number)",
                      "description": "Optional partner organization override if no access token used in non-prod environments",
                      "disabled": true
                    }
                  ],
                  "variable": [
                    {
                      "key": "insuranceAppId",
                      "value": "{{insuranceAppId}}"
                    }
                  ]
                }
              },
              "response": []
            },
            {
              "name": "7 - AA Read Insurance Application - Docs",
              "request": +
                "auth": {
                  "type": "bearer",
                  "bearer": [
                    {
                      "key": "token",
                      "value": "{{ficus-access-token}}",
                      "type": "string"
                    }
                  ]
                },
                "method": "GET",
                "header": [
                  {
                    "key": "X-API-KEY",
                    "value": "{{IA-subscription-key}}",
                    "description": "Subscription Key required if requesting through APIM Gateway",
                    "type": "text"
                  }
                ],
                "url": {
                  "raw": "{fenv-domain}}f{IA-servicePath}}/v1/agent/applications/:insuranceAppId/documents/:documentId/content",
                  "host": [
                    "{(env-domain)}((IA-servicePath)"
                  ],
                  "path": [
                    "v1",
                    "agent",
                    "applications",
                    ": insuranceAppId",
                    "documents",
                    ";documentId",
                    "content"
                  ],
                  "query": [
                    {
                      "key": "agent",
                      "value": "{fagent-idy}",
                      "description": "Optional 'agent' override if no access token used in non-prod environments",
                      "disabled": true
                    },
                    {
                      "key": "org",
                      "value": "{(agent-org-contract-number)",
                      "description": "Optional partner organization override if no access token used in non-prod environments",
                      "disabled": true
                    }
                  ],
                  "variable": [
                    {
                      "key": "insuranceAppId",
                      "value": "{{insuranceAppId}}"
                    },
                    {
                      "key": "documentId",
                      "value": "{{documentId}}"
                    }
                  ]
                }
              },
              "response": []
            },
            {
              "name": "8 - AA Read Insurance Application - Summary",
              "request": {
                "auth": {
                  "type": "bearer",
                  "bearer": [
                    {
                      "key": "token",
                      "value": "{{ficus-access-token}}",
                      "type": "string"
                    }
                  ]
                },
                "method": "GET",
                "header": [
                  {
                    "key": "X-API-KEY",
                    "value": "{{IA-subscription-key}}",
                    "description": "Subscription Key required if requesting through APIM Gateway",
                    "type": "text"
                  }
                ],
                "url": {
                  "raw": "{env-domain)}{{IA-servicePath)}/v1/agent/insurance-application-summaries/:insuranceAppId",
                  "host": [
                    "{{env-domain)}{{IA-servicePath}"
                  ],
                  "path": [
                    "v1",
                    "agent",
                    "insurance-application-summaries",
                    ": insuranceAppId"
                  ],
                  "query": [
                    {
                      "key": "agent",
                      "value": "{fagent-id}}",
                      "description": "Optional 'agent' override if no access token used in non-prod environments",
                      "disabled": true
                    },
                    {
                      "key": "org",
                      "value": "{(agent-org-contract-number)",
                      "description": "Optional partner organization override if no access token used in non-prod environments",
                      "disabled": true
                    }
                  ],
                  "variable": [
                    {
                      "key": "insuranceAppId",
                      "value": "{{insuranceAppId}}"
                    }
                  ]
                }
              },
              "response": []
            },
            {
              "name": "g - AA Cancel Insurance Application",
              "request": +
                "auth": {
                  "type": "bearer",
                  "bearer": [
                    {
                      "key": "token",
                      "value": "{{ficus-access-token}}",
                      "type": "string"
                    }
                  ]
                },
                "method": "POST",
                "header": [
                  {
                    "key": "X-API-KEY",
                    "value": "{{IA-subscription-key}}",
                    "description": "Subscription Key required if requesting through APIM Gateway",
                    "type": "text"
                  }
                ],
                "body": {
                  "mode": "raw",
                  "raw": "{",
                  "options": {
                    "raw": {
                      "language": "json"
                    }
                  }
                },
                "url": {
                  "raw": "{env-domain)}{{IA-servicePath)}/v1/agent/insurance-application-cancel/:insuranceAppId",
                  "host": [
                    "{{env-domain)}{{IA-servicePath}"
                  ],
                  "path": [
                    "v1",
                    "agent",
                    "insurance-application-cancel",
                    ": insuranceAppId"
                  ],
                  "query": [
                    {
                      "key": "agent",
                      "value": "{fagent-idy}",
                      "description": "Optional 'agent' override if no access token used in non-prod environments",
                      "disabled": true
                    },
                    {
                      "key": "org",
                      "value": "{(agent-org-contract-number)",
                      "description": "Optional partner organization override if no access token used in non-prod environments",
                      "disabled": true
                    }
                  ],
                  "variable": [
                    {
                      "key": "insuranceAppId",
                      "value": "{{insuranceAppId}}"
                    }
                  ]
                }
              },
              "response": []
            }
          ]
        }
      ]
    },
    {
      "name": "FICUS SSO Access Token",
      "event": [
        {
          "listen": "test",
          "script": {
            "exec": [
              "pm.test(\"Body is correct)", function () {\r",
              "   pm.collectionVariables.set(\"ficus-access-token\", pm.response.json().payload.accessToken);\r",
              "});"
            ],
            "type": "text/javascript",
            "packages": {},
            "requests": {}
          }
        }
      ],
      "request": {
        "method": "POST",
        "header": [
          {
            "key": "X-CONTRACT-ID",
            "value": "TRUSTAGE",
            "type": "text"
          }
        ],
        "body": {
          "mode": "raw",
          "raw": "{\r\n   \"sub\": \"{(agent-id)\",\r\n   \"role\": \"Agent\",\r\n \"partnerContractNumber\": \"{{agent-org-contract-number}}\"\r\n}",
          "options": {
            "raw": {
              "language": "json"
            }
          }
        },
        "url": {
          "raw": "{{FICUS-Token-Mgmt}}/v1/internal/oauth2/token",
          "host": [
            "{{FICUS-Token-Mgmt}}"
          ],
          "path": [
            "v1",
            "internal",
            "oauth2",
            "token"
          ]
        }
      },
      "response": []
    },
    {
      "name": "FICUS Token Management Public Key",
      "request": {
        "auth": {
          "type": "noauth"
        },
        "method": "GET",
        "header": [],
        "url": {
          "raw": "{{FICUS-Token-Mgmt}}/v1/publickey",
          "host": [
            "{{FICUS-Token-Mgmt}}"
          ],
          "path": [
            "v1",
            "publicKey"
          ]
        }
      },
      "response": []
    },
    {
      "name": "FICUS Token Management SSO Public Key",
      "request": {
        "auth": {
          "type": "noauth"
        },
        "method": "GET",
        "header": [.
        "url": {
          "raw": "{{FICUS-Token-Mgmt}}/v1/oauth2/publickey",
          "host": [
            "{{FICUS-Token-Mgmt}}"
          ],
          "path": [
            "v!",
            "oauth2",
            "publicKey"
          ]
        }
      },
      "response": []
    }
  ],
  "event": [
    {
      "listen": "prerequest",
      "script": {
        "type": "text/javascript",
        "packages": {},
        "requests": {},
        "exec": [
          ""
        ]
      }
    },
    {
      "listen": "test",
      "script": {
        "type": "text/javascript",
        "packages": {},
        "requests": {},
        "exec": [
          ""
        ]
      }
    }
  ],
  "variable": [
    {
      "key": "IA-servicePath",
      "value": "",
      "description": "Insurance App base URL service path"
    },
    {
      "key": "IA-subscription-key",
      "value": "",
      "description": "Subscription Key for Product with Insurance App API on APIM gateway"
    },
    {
      "key": "ficus-access-token",
      "value": "",
      "description": "FICUS SSO Access Token, set using 'POST FICUS SSO Access Token' request"
    },
    {
      "key": "env-domain",
      "value": "",
      "description": "Environment Domain (See Overview for options)"
    },
    {
      "key": "FICUS-Token-Mgmt",
      "value": "",
      "description": "FICUS Token Management micro-service Domain and service path (may differ from env-domain in use)"
    },
    {
      "key": "redirectId",
      "value": ""
    },
    {
      "key": "insuranceAppId",
      "value": ""
    },
    {
      "key": "agent-id",
      "value": "",
      "description": "Agent's 5-digit ID/Number"
    },
    {
      "key": "agent-org-contract-number",
      "value": "",
      "description": "Contract Number for partner organization Agent represents (01508271=SelectQuote)"
    }
  ]
}
```
<!-- CODESCAN_FILE_END -->

---

### 41. `InsuranceApp/test/Postman/collections/Consumer Application Service.postman_collection.json`

<!-- CODESCAN_FILE_START path="InsuranceApp/test/Postman/collections/Consumer Application Service.postman_collection.json" type=".json" size="2912" lines="134" chars="2912" startLine="8996" endLine="9133" -->
```json
{
	"info": {
		"_postman_id": "46fd4c3d-c5c7-405a-a26b-6f36cadc83fd",
		"name": "Consumer Application Service",
		"schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
		"_exporter_id": "31279195"
	},
	"item": [
		{
			"name": "V1",
			"item": [
				{
					"name": "Create App",
					"request": {
						"method": "POST",
						"header": [
							{
								"key": "Ocp-Apim-Subscription-Key",
								"value": "{{gatewaysubscriptionkey}}",
								"type": "text"
							}
						],
						"body": {
							"mode": "raw",
							"raw": "{\r\n     \"productCode\": \"2016 SITERM80\",\r\n \"coverageAmount\": \"15000\",\r\n    \"channel\": \"Web\",\r\n    \"externalTrackingId\": \"\",\r\n    \"billingMethod\": \"ACH\",\r\n    \"billingFrequency\": \"Monthly\",\r\n \"applicant\": {\r\n        \"state\": \"IA\",\r\n        \"postalCode\": \"50008\",\r\n \"gender\": \"Male\",\r\n        \"dateOfBirth\": \"1982-12-29\"\r\n    },\r\n      \"partner\": rn           \"contractNumber\": \"04814564\"\r\n    },\r\n    \"creditUnion\": {U\r\n \"contractNumber\": \"04502863\"\r\n    }r\n)",
							"options": {
								"raw": {
									"language": "json"
								}
							}
						},
						"url": {
							"raw": "{{baseUrlLAH}}{{servicePath}}/v1/applications",
							"host": [
								"{{baseUrlLAH}}{{servicePath}}"
							],
							"path": [
								"v1",
								"applications"
							]
						}
					},
					"response": []
				}
			]
		}
	],
	"auth": {
		"type": "oauth2",
		"oauth2": [
			{
				"key": "tokenRequestParams",
				"value": [
					{
						"key": "{{gatewaySubscriptionHeader}}",
						"value": "{{gatewaySubscriptionkey}}",
						"enabled": true,
						"send_as": "request_body"
					}
				],
				"type": "any"
			},
			{
				"key": "client_authentication",
				"value": "body",
				"type": "string"
			},
			{
				"key": "scope",
				"value": "openid profile address email",
				"type": "string"
			},
			{
				"key": "password",
				"value": "{{vault:cmg_password}}",
				"type": "string"
			},
			{
				"key": "username",
				"value": "{{vault:cmg_username}}",
				"type": "string"
			},
			{
				"key": "accessTokenUrl",
				"value": "{{oauthBearerTokenUrl}}",
				"type": "string"
			},
			{
				"key": "grant_type",
				"value": "password_credentials",
				"type": "string"
			},
			{
				"key": "tokenName",
				"value": "FICUS Token",
				"type": "string"
			},
			{
				"key": "addTokenTo",
				"value": "header",
				"type": "string"
			}
		]
	},
	"event": [
		{
			"listen": "prerequest",
			"script": {
				"type": "text/javascript",
				"packages": {},
				"exec": [
					""
				]
			}
		},
		{
			"listen": "test",
			"script": {
				"type": "text/javascript",
				"packages": {},
				"exec": [
					""
				]
			}
		}
	],
	"variable": [
		{
			"key": "servicePath",
			"value": "/consumerapplicationservice-demo",
			"type": "default"
		}
	]
}
```
<!-- CODESCAN_FILE_END -->

---

### 42. `InsuranceApp/test/Postman/collections/Insurance Application.postman_collection.json`

<!-- CODESCAN_FILE_START path="InsuranceApp/test/Postman/collections/Insurance Application.postman_collection.json" type=".json" size="446357" lines="2615" chars="446357" startLine="9139" endLine="11757" -->
```json
{
  "info": {
    "_postman_id": "8238d897-8ecb-42fa-b821-16e220f903cf",
    "name": "Insurance Application",
    "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
    "_exporter_id": "39773747"
  },
  "item":[
    {
      "name": "V1",
      "item":「
        {
          "name":"Public",
          "item":[
            {
              "name": "Service",
              "item":[
                {
                  "name":"Carriers",
                  "request": {
                    "method":"GET",
                    "header": [
                      {
                        "key": "{{gatewayAPIHeader}}",
                        "value": "{fgatewayAPIKey}",
                        "type": "text"
                      }
                    ],
                    "url": {
                      "raw": "{{baseUrl}}{{servicePath}}/v1/public/carriers?contains={{searchString}}",
                      "host":[
                        "{{baseUrl}}{{servicePath}}"
                      ],
                      "path":[
                        "v\",
                        "public",
                        "carriers"
                      ],
                      "query":[
                        {
                          "key": "contains",
                          "value": "{{searchstring}"
                        }
                      ]
                    }
                  },
                  "response":[
                    {
                      "name": "Search with Casualty",
                      "originalRequest": {
                        "method":"GET",
                        "header": [
                          {
                            "key": "{{gatewayAPIHeader}}",
                            "value": "{fgatewayAPIKey}",
                            "type": "text"
                          }
                        ],
                        "url": {
                          "raw": "{{baseUrl}}{{servicePath}}/v1/public/carriers?contains=casualty",
                          "host":[
                            "{{baseUrl}}{{servicePath}}"
                          ],
                          "path":[
                            "v!",
                            "public",
                            "carriers"
                          ],
                          "query": [
                            {
                              "key":"contains",
                              "value": "casualty"
                            }
                          ]
                        }
                      },
                      "status": "Ok",
                      "code": 200,
                      "_postman_previewlanguage":"json",
                      "header":[
                        {
                          "key": "Content-Type",
                          "value":"application/json",
                          "description": "",
                          "type": "text"
                        }
                      ],
                      "cookie":[
                        {
                          "expires": "Invalid Date",
                          "domain":"",
                          "path": ""
                        }
                      ],
                      "body":"{\r\n     \"result\": {\r\n        \"code\": O,\rin \"message\": \"Success\",\r\n        \"apiVer\": \"1.0.0\",\r\n        \"correlationId\": \" (($guid))\",\rn         \"errors\": []\r\n    },rin     \"payload\": [\r\n        \"American Life & Casualty Insurance Company\",\rin        \"Bankers Life & Casualty Company\",\rΛn \"California Casualty and Life Ins Co\",\r\n        \"Equitable Life and Casualty Insurance Company\",\r\n        \"Industrial Casualty Insurance Companyl",\rΛn        \"Life & Casualty Insurance of Tennessee\",Vrin        \"Lincoln Life & Casualty Company\",\r\n        \"Lincoln Mutual Life & Casualty Company\",\rin        \"Ohio Casualty\",\r\n        \"Standard Life and Casualty Insurance Company\",\r\n        \"United Casualty Insurance Company of America\"\rin rn)"
                    },
                    {
                      "name": "Missing Parameter Contains",
                      "originalRequest": {
                        "method":"GET",
                        "header": [
                          {
                            "key": "{{gatewayAPIHeader}}",
                            "value": "{fgatewayAPIKey}",
                            "type": "text"
                          }
                        ],
                        "url": {
                          "raw": "{{baseUrl}}{{servicePath}}/v1/public/carriers",
                          "host": [
                            "{{baseUrl}}{{servicePath}}"
                          ],
                          "path":[
                            "v\",
                            "public",
                            "carriers"
                          ]
                        }
                      },
                      "status": "Bad Request",
                      "code": 400,
                      "_postman_previewlanguage":"json",
                      "header":[
                        {
                          "key": "Content-Type",
                          "value":"application/json",
                          "description": "",
                          "type": "text"
                        }
                      ],
                      "cookie": [],
                      "body":"{\n     \"result\": {\n        \"code\": -2,\n \"message\": \"Invalid/Missing Input\", n        \"apiVer\": \"1.0.0\", n \"correlationId\": \"{{$guid}}\",\n        \"errors\": [\n            {n \"code\": \"ERR_MISSING_CONTAINS_QUERY_PARAM\",n                 \"message\": \""contains' is a required query parameter\",In                \"timestamp\": \"{{$timestamp}}\"\n            n n      }\n}"
                    }
                  ]
                },
                {
                  "name": "Partner Info",
                  "request": {
                    "method":"GET",
                    "header":[
                      {
                        "key": "{{gatewayAPIHeader}}",
                        "value": "{(gatewayAPIKey}",
                        "type": "text"
                      }
                    ],
                    "url": {
                      "raw": "{{baseUrl}}{{servicePath}}/v1/public/partner-info/:contractNumber",
                      "host":[
                        "{{baseUrl}}{{servicePath}}"
                      ],
                      "path":[
                        "v!",
                        "public",
                        "partner-info",
                        ":contractNumber"
                      ],
                      "variable": [
                        {
                          "key": "contractNumber",
                          "value": "{{contractNumber}}"
                        }
                      ]
                    }
                  },
                  "response": [
                    {
                      "name": "Contract Code 04502863",
                      "originalRequest": {
                        "method": "GET",
                        "header":[
                          {
                            "key": "{{gatewayAPIHeader}}",
                            "value": "{(gatewayAPIKey}",
                            "type": "text"
                          }
                        ],
                        "url":(
                          "raw": "{{baseUrl}}{{servicePath}}/v1/public/partner-info/:contractNumber",
                          "host":[
                            "{(baseurl)}((servicePath)"
                          ],
                          "path":[
                            "v1",
                            "public",
                            "partner-info",
                            ":contractNumber"
                          ],
                          "variable": [
                            {
                              "key": "contractNumber",
                              "value":"04502863"
                            }
                          ]
                        }
                      },
                      "status": "Ok",
                      "code": 200,
                      "_postman_previewlanguage":"json",
                      "header":[
                        {
                          "key": "Content-Type",
                          "value":"application/json",
                          "description": "",
                          "type": "text"
                        }
                      ],
                      "cookie": [],
                      "body":"{\n     \"result\": {\n        \"code\": O,In        \"message\": \"Success\",\n        \"apiVer\": \"1.0.0\", n        \"correlationId\": \"{{$guid}}\",\n \"errors\": []\n    },n     \"payload\": {\n        \"name\": \"Chartway Federal Credit Union\",\n        \"displayName\": \"Chartway Credit Union\",\n        \"websiteUrl\": \"http://www.chartway.com\", n        \"1ogoUrl\": \"https://trustageimages.azureedge.net/logo/04502863.png\",\n        \"phoneNumbers\": {\n \"header\": \"7575521000\",\n            \"contact\": \"7575521000\"\n        n      \n)"
                    },
                    {
                      "name": "Invalid Contract Code",
                      "originalRequest": {
                        "method": "GET",
                        "header": [
                          {
                            "key": "{{gatewayAPIHeader}}",
                            "value": "{fgatewayAPIKey}",
                            "type": "text"
                          }
                        ],
                        "url":(
                          "raw": "{{baseUrl}}{{servicePath}}/v1/public/partner-info/:contractNumber",
                          "host":[
                            "{(baseurl)}((servicePath)"
                          ],
                          "path":[
                            "v!",
                            "public",
                            "partner-info",
                            ":contractNumber"
                          ],
                          "variable":[
                            {
                              "key": "contractNumber",
                              "value":"123"
                            }
                          ]
                        }
                      },
                      "status": "Bad Request",
                      "code": 400,
                      "_postman_previewlanguage":"json",
                      "header":[
                        {
                          "key": "Content-Type",
                          "value":"application/json",
                          "description": "",
                          "type": "text"
                        }
                      ],
                      "cookie":[
                        {
                          "expires": "Invalid Date",
                          "domain":"",
                          "path": ""
                        }
                      ],
                      "body":"{\n     \"result\": {\n        \"code\":-2, n \"message\": \"Invalid/Missing Input\", n        \"apiVer\": \"1.0.0\", n \"correlationId\": \"{{$guid}}\",\n        \"errors\": [\n            {n \"code\": \"ERR_MISSING_CONTRACT_NUMBER\",\n                \"message\": \"'contractNumber' is a required parameter\", n                \"timestamp\": \"{{$timestamp}}\"\n            n Jn     }\n}"
                    }
                  ]
                },
                {
                  "name": "Financial Institutions",
                  "request": {
                    "method":"GET",
                    "header": [
                      {
                        "key": "{{gatewayAPIHeader}}",
                        "value": "{(gatewayAPIKey}",
                        "type": "text"
                      }
                    ],
                    "url": {
                      "raw": "{{baseUrl}}{{servicePath}}/v1/public/financial-institutions/:routingNumber",
                      "host": [
                        "{{baseUrl}}{{servicePath}}"
                      ],
                      "path":[
                        "v!",
                        "public",
                        "financial-institutions",
                        ":routingNumber"
                      ],
                      "variable":[
                        {
                          "key": "routingNumber",
                          "value": "{{routingNumber}}"
                        }
                      ]
                    }
                  },
                  "response":[
                    {
                      "name": "Valid Routing Number",
                      "originalRequest": {
                        "method":"GET",
                        "header":[
                          {
                            "key": "{{gatewayAPIHeader}}",
                            "value": "{(gatewayAPIKey}",
                            "type": "text"
                          }
                        ],
                        "url": {
                          "raw": "{{baseUrl}}{{servicePath}}/v1/public/financial-institutions/:routingNumber",
                          "host": [
                            "{{baseUrl}}{{servicePath}}"
                          ],
                          "path":[
                            "v\",
                            "public",
                            "financial-institutions",
                            ": routingNumber"
                          ],
                          "variable":[
                            {
                              "key": "routingNumber",
                              "value": "026009593"
                            }
                          ]
                        }
                      },
                      "status": "Ok",
                      "code": 200,
                      "_postman_previewlanguage":"json",
                      "header":[
                        {
                          "key": "Content-Type",
                          "value":"application/json",
                          "description": "",
                          "type": "text"
                        }
                      ],
                      "cookie":[
                        {
                          "expires": "Invalid Date",
                          "domain":"",
                          "path": ""
                        }
                      ],
                      "body":"{\n     \"result\": {\n        \"code\": O,In        \"message\": \"Success\",\n        \"apiVer\": \"1.0.0\", n        \"correlationId\": \"{{$guid}}\",\n \"errors\": []\n    },n     \"payload\": {\n        \"routingNumber\": \"026009593\",\n \"name\": \"BANK OF AMERICA N.A.\",\n        \"addressLine1\": \"P.0. BOX 27025\", n \"city\": \"RICHMOND\",\n        \"state\": \"VA\",\n        \"postalCode\": \"232617025\",\n \"phoneNumber\": \"8004460135\"\n    }\n}"
                    },
                    {
                      "name": "Unknown Routing Number",
                      "originalRequest": {
                        "method": "GET",
                        "header":[
                          {
                            "key": "{{gatewayAPIHeader}}",
                            "value": "{fgatewayAPIKey}",
                            "type": "text"
                          }
                        ],
                        "url": {
                          "raw": "{{baseUrl}}{{servicePath}}/v1/public/financial-institutions/:routingNumber",
                          "host": [
                            "{{baseUrl}}{{servicePath}}"
                          ],
                          "path":[
                            "v1",
                            "public",
                            "financial-institutions",
                            ": routingNumber"
                          ],
                          "variable":[
                            {
                              "key": "routingNumber",
                              "value":"026009591"
                            }
                          ]
                        }
                      },
                      "status": "Ok",
                      "code": 200,
                      "_postman_previewlanguage":"json",
                      "header":[
                        {
                          "key": "Content-Type",
                          "value":"application/json",
                          "description": "",
                          "type": "text"
                        }
                      ],
                      "cookie": [],
                      "body":"{\n     \"result\": {\n        \"code\": O,In        \"message\": \"Success\",\n        \"apiVer\": \"1.0.0\", n        \"correlationId\": \"{{$guid}}\",\n \"errors\": []\n    },n     \"payload\": {\n        \"type\": \"https://api.trustage.com/docs/errors/types#RoutingNumberNotFound\",\n        \"title\": \"The supplied routing number is not associated with a banking institution.\",in        \"status\": 404, n        \"detail\": \"Routing number '026009591' was not found.\", n        \"instance\": \"urn:cmfg:partnerapi: OHNCVAM0746BB: 0000001\"\n   }\n}"
                    },
                    {
                      "name": "Invalid Routing Number",
                      "originalRequest": {
                        "method": "GET",
                        "header": [
                          {
                            "key": "{{gatewayAPIHeader}}",
                            "value": "{fgatewayAPIKey}",
                            "type": "text"
                          }
                        ],
                        "url": {
                          "raw": "{{baseUrl}}{{servicePath}}/v1/public/financial-institutions/:routingNumber",
                          "host":[
                            "{{baseUrl}}{{servicePath}}"
                          ],
                          "path":[
                            "v!",
                            "public",
                            "financial-institutions",
                            ": routingNumber"
                          ],
                          "variable":[
                            {
                              "key": "routingNumber",
                              "value":"02600959"
                            }
                          ]
                        }
                      },
                      "status": "Ok",
                      "code": 200,
                      "_postman_previewlanguage":"json",
                      "header": [
                        {
                          "key": "Content-Type",
                          "value":"application/json",
                          "description": "",
                          "type": "text"
                        }
                      ],
                      "cookie": [],
                      "body":"{\n     \"result\": {\n        \"code\": O,In        \"message\": \"Success\",\n        \"apiVer\": \"1.0.0\", n        \"correlationId\": \"{{$guid}}\",\n I"arrarel". rlin    n       I"navloadi". Sin.       I"+vnal", \"Success\",\n        \"apiVer\": \"1.0.0\", n        \"correlationId\": \"{{$guid}}\",\n \"errors\": []\n    },n     \"payload\": {\n        \"type\": \"https://api.trustage.com/docs/errors/types#ValidationError\",\n        \"title\": \"Request validation failed\", n        \"status\": 400,\n        \"instancel": \"urn:cmfg:partnerapi: 0HNCVBT7QTVB6: 0000001\",In       \"validationErrors\": [Λn {n                 \"type\": \"https://api.trustage.com/docs/errors/validation-types#FormatError\", n                \"title\": \"The field is an incorrect type or not in the required format.\", n                \"detail\": \"Routing number must be 9 digits.\", n \"propertyName\": \"routingNumber\"\n            n          n      in)"
                    }
                  ]
                }
              ]
            },
            {
              "name": "Insurance App",
              "item":[
                {
                  "name": "Start Insurance Application",
                  "request": {
                    "method":"POST",
                    "header":[
                      {
                        "key": "{{gatewayAPIHeader}}",
                        "value": "{fgatewayAPIKey}",
                        "type": "text"
                      }
                    ],
                    "body": {
                      "mode": "raw",
                      "raw": "{rin     \"productCode\": \"2021 SIWLANB\",\r\n \"coverageAmount\": 10000,\rin    \"createDocuments\": true,\r\n    \"appExperience\": \"DTC\", //switch to \"AA\" for agent assisted experience.\r\n    \"applicant\": {r\n         \"state\": \"w\",\rn          \"postalCode\": \"82001\",\r\n        \"dateOfBirth\": \"1960-01-151\",r\n \"gender\": \"Male\"\r\n    },rn      \"captchaRequired\": false,\r\n    \"partner\": rn           \"partnerCode\": \"TruStagel"\r\n    }\rn)",
                      "options": {
                        "raw": {
                          "language":"json"
                        }
                      }
                    },
                    "url": {
                      "raw": "{{baseUrl}}{{servicePath}}/v1/public/start-insurance-application",
                      "host": [
                        "{{baseUrl}}{{servicePath}}"
                      ],
                      "path":[
                        "v!",
                        "public",
                        "start-insurance-application"
                      ]
                    }
                  },
                  "response": [
                    {
                      "name": "Good Call SI Term 1",
                      "originalRequest": {
                        "method": "POST",
                        "header":[
                          {
                            "key": "{{gatewayAPIHeader}}",
                            "value": "{fgatewayAPIKey}",
                            "type": "text"
                          }
                        ],
                        "body": {
                          "mode":"raw",
                          "raw":"{\r\n     \"productCode\": \"2016 SITERM80\",\r\n \"coverageAmount\": 10000,\rin    \"createDocuments\": true,\r\n    \"appExperience\": \"DTC\",\r\n    \"applicant\": {\r\n        \"state\": \"IL\",\r\n        \"postalCode\": \"60644\",\r\n        \"date0fBirth\": \"1960-01-15\",\rin        \"gender\": \"Male\"\r\n},r\n     \"captchaRequired\": true, r\n    \"partner\": {irin        \"partnerCode\": \"TruStage\"\r\n    }\r\n}",
                          "options": {
                            "raw": {
                              "language":"json"
                            }
                          }
                        },
                        "ur!": {
                          "raw": "{{baseUrl}}{{servicePath}}/v1/public/start-insurance-application",
                          "host":[
                            "{{baseUrl}}{{servicePath}}"
                          ],
                          "path":[
                            "v!",
                            "public",
                            "start-insurance-application"
                          ]
                        }
                      },
                      "status": "0k",
                      "code": 200,
                      "_postman_previewlanguage":"json",
                      "header":[
                        {
                          "key": "Content-Type",
                          "value":"application/json",
                          "description": "",
                          "type": "text"
                        }
                      ],
                      "cookie": [],
                      "body":"{\n     \"applicationId\": \"{$guid)}\",\n     \"ur}\":\" ((baseUurl)/application?rid={($guid)\"\n)"
                    },
                    {
                      "name": "Good Call SI Term 1 Branded",
                      "originalRequest": {
                        "method": "POSt",
                        "header":[
                          {
                            "key": "{{gatewayAPIHeader}}",
                            "value": "{(gatewayAPIKey}",
                            "type": "text"
                          }
                        ],
                        "body": {
                          "mode": "raw",
                          "raw":"{\r\n   \"productCode\": \"2016 SITERM80\",\r\n \"coverageAmount\": 28000, r\n  \"tobaccoUse\": \"O\",\r\n  \"billingMethod\": \"ACH\",\r\n \"billingFrequency\": \"Monthly\",\r\n  \"agentId\": \"90081\",\rin  \"externalTrackingId\": \"DSF\",\r\n  \"applicant\": {\r\n    \"state\": \"CA\",\r\n    \"postalCode\": \"92134\",\r\n \"date0fBirth\": \"1965-06-20\",\rin    \"gender\": \"Male\",\r\n    \"age\": \"59\"\r\n,n      \"creditUnion\": {\r\n    \"contractNumber\": \"04811978\" //CUNA Mutual Group\r\n,n      \"partner\": {\r\n    \"partnerCode\": \"digital storefront\"\r\n  ,n      \"urls\": \"aHROcHM6Ly93d3cudHJ1c3RhZ2UuY29t\",\r\n    \"prescriptionDeclineRedirectUrl\": \"aHROcHM6Ly93d3cudHJ1c3RhZ2UuY29tL2NhbmN1bC1hcHBsaWNhdG1vbg==\"\r\n  },rn    \"phoneNumbers\": rn       \"headerPhoneNumber\": \"8333741549\",\r\n    \"contactPhoneNumber\": \"8334921398\",\r\n    \"confirmationPhoneNumber\": \"8334921397\",\r\n \"declinePhoneNumber\": \"8334921399\"\r\n  },\rn   \"channel\": \"web\"\rn)",
                          "options": {
                            "raw": {
                              "language":"json"
                            }
                          }
                        },
                        "ur!": {
                          "raw": "{{baseUrl}}{{servicePath}}/v1/public/start-insurance-application",
                          "host":[
                            "{(baseurl)}((servicePath)"
                          ],
                          "path":[
                            "v!",
                            "public",
                            "start-insurance-application"
                          ]
                        }
                      },
                      "status": "0k",
                      "code": 200,
                      "_postman_previewlanguage":"json",
                      "header":[
                        {
                          "key": "Content-Type",
                          "value":"application/json",
                          "description": "",
                          "type": "text"
                        }
                      ],
                      "cookie":[
                        {
                          "expires": "Invalid Date",
                          "domain":"",
                          "path": ""
                        }
                      ],
                      "body":"{\n     \"applicationId\": \"a83b3ff5-a105-41cd-8ab1-8d9f1fe9e3b9\",\n    \"url\": \"https://dev2dix.cmgdlx.com/application?rid=70309d94-f7b8-46a7-b673-7651f80498a3&pid=04811978\"\n}"
                    },
                    {
                      "name": "Good Call SI Term 1 Branded Ethos",
                      "originalRequest": {
                        "method": "POST",
                        "header": [
                          {
                            "key": "{{gatewayAPIHeader}}",
                            "value": "{fgatewayAPIKey}",
                            "type": "text"
                          }
                        ],
                        "body": {
                          "mode": "raw",
                          "raw": "{rin   \"productCode\": \"2016 SITERM80\",\r\n \"coverageAmount\": 28000,\rin  \"tobaccouse\": \"o",\rin   \"billingMethod\": \"ACH\",\r\n \"billingFrequency\": \"Monthly\",\r\n  \"agentId\": \"90081\",\rin  \"externalTrackingId\": \"DSF\",\r\n  \"applicant\": {\r\n    \"state\": \"CA\",\r\n    \"postalCode\": \"92134\",\rin \"date0fBirth\": \"1965-06-20\",\r\n    \"gender\": \"Male\",\r\n    \"age\": \"59\"\r\n},rn    \"creditUnion\": {\r\n    \"contractNumber\": \"10447336\" //Ethos\r\n  },r\n \"partner\": {\r\n    \"partnerCodel": \"digital storefront\"\r\n  },r\n   \"uris\": {\r\n \"successRedirectUrl\": \"aHROcHM6Ly93d3cudHJ1c3RhZ2UuY29t\",\r\n    \"declineRedirectUrl\": {"\" Irin    1"ctart0verlr11". 1"ahrnchM61 V3d3cldh11r3Rh72llV29t1" 1rin    {"cnrrellrll", ↑"\",\r\n    \"startOverUr1\": \"aHROcHM6Ly93d3cudHJ1c3RhZ2UuY29t\",\r\n     \"sourceUrl\": \"aHROcHM6Ly93d3cudHJ1c3RhZ2UuY29t\",\r\n    \"prescriptionDeclineRedirectUrl\": \"aHROcHM6Ly93d3cudHJ1c3RhZ2UuY29tL2NhbmN1bC1hcHBsaWNhdG1vbg==\"\r\n   },rn    \"phoneNumbers\": rn       \"headerPhoneNumber\": \"8333741549\",\r\n    \"contactPhoneNumber\": \"8334921398\",\r\n    \"confirmationPhoneNumber\": \"8334921397\",\r\n \"declinePhoneNumber\": \"8334921399\"\r\n  },rn    \"channel\": \"web\"\rn)",
                          "options": {
                            "raw": {
                              "language":"json"
                            }
                          }
                        },
                        "url": {
                          "raw": "{{baseUrl}}{{servicePath}}/v1/public/start-insurance-application",
                          "host":[
                            "{(baseurl)}f(servicePath)"
                          ],
                          "path":[
                            "v1",
                            "public",
                            "start-insurance-application"
                          ]
                        }
                      },
                      "status": "Ok",
                      "code": 200,
                      "_postman_previewlanguage":"json",
                      "header":[
                        {
                          "key": "Content-Type",
                          "value":"application/json",
                          "description": "",
                          "type": "text"
                        }
                      ],
                      "cookie":[
                        {
                          "expires": "Invalid Date",
                          "domain":"",
                          "path": ""
                        }
                      ],
                      "body":"{\n     \"applicationId\": \"a83b3ff5-a105-41cd-8ab1-
8d9f1fe9e3b9\",\n    \"url\": \"https://dev2dix.cmgdlx.com/application?rid=70309d94-f7b8-46a7-
h673-7651f80498a38nid=048119781"in1"