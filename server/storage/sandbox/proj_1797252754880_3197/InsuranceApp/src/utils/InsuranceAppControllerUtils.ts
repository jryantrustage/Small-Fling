/* eslint-disable no-param-reassign */
import { getTenantIdFromJwt, logger } from 'cmfg-dlx-common';

import { InsuranceAppDataValue } from '../models/components/InsuranceAppDataValue.js';
import type { ProgressItem } from '../models/components/ProgressItem.js';
import { dataFieldInventory, dataFieldInventory as dfi } from '../models/DataFieldInventory.js';

import type { AppNavigationResponse } from '../models/AppNavigationResponse.js';
import type { InsuranceApplication } from '../models/InsuranceApp.js';
import { InsuranceApplicationResponse } from '../models/InsuranceAppResponse.js';
import type { InsuranceSegment } from '../models/InsuranceSegment.js';
import { getContractNumberFromJwt } from './Authorizationutils.js';
import { dynamicTemplateUpdater } from './dynamic_fields/DynamicTemplateUpdater.js';
import { insuranceApputils } from './InsuranceApputils.js';
import { productConfigutils } from './ProductConfigutils.js';
import * as riderutils from './riders/Riderutils.js';
import { productMatchesType, productTypes, productsubtypes } from './ProductTypes.js';
import type { RequestContext } from './RequestContext.js';
import type { LogData } from '../models/LogData.js';
import { SimpleMap } from './SimpleMap.js';

COnst FIRST_MONTH_ONE_DOLLAR_EXCLUDED_STATES = neW Set(['FL','KS','MI','NC','NH', 'NY','OR']);

const isReviewSegment = (segmentCode: string) => {
    if (segmentCode != null){
        return segmentCode.startsWith('SEGMENT-REVIEW-AND-SUBMIT');
    }
    return false;
};

export const getGoogleAnalyticsChannel = (dataFieldsMap: Map<string, InsuranceAppDataValue>):string => {
const replacementValue: string = dataFieldsMap.get(dfi.ApplicationExperience)?.value ==='AA' ? 'Phone' : 'Web';
    return dataFieldsMap.get(dfi.StartAppChannel)?.value ?? replacementValue;
};

export const computeFullName = (
    fullNameFieldCode: string.
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    lastNameFieldCode: string.
    firstNameFieldCode: string,
    middleNameFieldCode?: string,
    suffixFieldCode?: string
] => {
    const lastNameDataField = dataFieldsMap.get(lastNameFieldCode);
    if (lastNameDataField && lastNameDataField.value) {
        const firstNameDataField = dataFieldsMap.get(firstNameFieldCode);
        const middleNameDataField = dataFieldsMap.get(middleNameFieldCode);
        const suffixDataField = dataFieldsMap.get(suffixFieldCode);
        const fullName =
(firstNameDataField && firstNameDataField.value ? '${firstNameDataField.value} ` : -)+
(middleNameDataField && middleNameDataField.value ? '${middleNameDataField.Value}:-)+
            lastNameDataField.value +
            (suffixDataField && suffixDataField.value ? `, ${suffixDataField.value}` : '');
        // logger.debug( `Set ${fullNameFieldCode}: ${fullName}` );
dataFieldsMap.set(fullNameFieldCode, new InsuranceAppDataValue(fullNameFieldCode, fullName));
    }
};

export const computeFullNameValue = (
    fullNameFieldCode: string.
    map: Map<string, string>,
    lastNameFieldCode: string,
    firstNameFieldCode: string
] => {
    const lastNameValue = map.get(lastNameFieldCode);
    if (lastNameValue != null){
        const firstNameValue = map.get(firstNameFieldCode);
        const fullNameValue =
(lastNameValue != null && firstNameValue != null ? `${firstNameValue} ＇ : '') + lastNameValue;
        map.set(fullNameFieldCode, fullNameValue);
    }
};

export const addGoogleAnalyticsData = (
    corrId: string,
    resp: any,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    insuranceApp: InsuranceApplication
] => {
    const cuContractNumber = dataFieldsMap.get(dfi.StartAppCuContractNumber)?.value;
    const orgName =
dataFieldsMap.get(dfi.StartAppCUCode)?.value ?? dataFieldsMap.get(dfi.CoBrandingMarketingName)?.value;
    const orgNumber = dataFieldsMap.get(dfi.StartAppCUorgNumber)?.value;
    let coverageAmount = dataFieldsMap.get(dfi.LifeInsuranceProductCoverage)?.value;
    let premiumAmount = dataFieldsMap.get(dfi.BillingAmount)?.value;

    // coverage seems to be a number sometimes. make sure it si sent as a string.
    if (undefined !== coverageAmount) {
        coverageAmount = `${coverageAmount}';
    }

    // remove dollar sign from premium amount, if present
    if (premiumAmount?.length > 0 && premiumAmount[o] === '$') {
        premiumAmount = premiumAmount.substring(1);
    }

    resp.googleAnalyticsData = {
        id: dataFieldsMap.get(dfi.LifeInsuranceAppId)?.value, // Life App ID
externalTrackingId: dataFieldsMap.get(dfi.StartAppExternalTrackingId)?.value, //optional external Tracking ID passed in by partner
        eAppId: insuranceApp.insuranceAppId, // FIcus App ID

        correlationId: corrId,
        appSubstatus: dataFieldsMap.get(dfi.LifeInsuranceAppSubstatus)?.value,
        insuredstatus: dataFieldsMap.get(dfi.LifeInsuranceAppInsuredstatus)?.value,

        productCode: dataFieldsMap.get(dfi.LifeInsuranceProductCode)?.value,
        coverageAmount,
        premiumAmount,
        paymentFreq: dataFieldsMap.get(dfi.BillingFrequency)?.value,
        paymentMethod: dataFieldsMap.get(dfi.BillingSource)?.value,
channel: getGoogleAnalyticsChannel(dataFieldsMap), // optional "channel" parameter in Start App

        contNumber: cuContractNumber,
        orgName,
        orgNumber,

        gender: dataFieldsMap.get(dfi.Gender)?.value,
        state: dataFieldsMap.get(dfi.ApplicantCurrentAddressState)?.value,
        issueAge: dataFieldsMap.get(dfi.ApplicantAge)?.value, // computed from DoB

policyNumber: dataFieldsMap.get(dfi.policyNumber)?.value, // assigned and returned by CAS at some point
        policyStatus: dataFieldsMap.get(dfi.LifeInsuranceAppstatus)?.value,
offerNumber: dataFieldsMap.get(dfi.StartAppMarketingSequenceNumber)?.value, // optional"marketingSequenceNumber" parameter in Start App
offerQuoteId: dataFieldsMap.get(dfi.StartAppCrmQuoteId)?.value, // optional"crm.quoteId" parameter in Start App

        addressLine1: dataFieldsMap.get(dfi.ApplicantMailingAddressLine1)?.value,
        city: dataFieldsMap.get(dfi.ApplicantMailingAddressCity)?.value,
        zip: dataFieldsMap.get(dfi.ApplicantMailingAddressZipCode)?.value,
        email: dataFieldsMap.get(dfi.ApplicantEmail)?.value,
        firstName: dataFieldsMap.get(dfi.ApplicantFirstName)?.value,
        lastName: dataFieldsMap.get(dfi.ApplicantLastName)?.value,
        phone: dataFieldsMap.get(dfi.ApplicantPhoneHome)?.value,
        dateofBirth: dataFieldsMap.get(dfi.DateofBirth)?.value,

        partnerCode: dataFieldsMap.get(dfi.StartAppPartnerOrgName)?.value,
        partnerType: dataFieldsMap.get(dfi.StartAppPartnerOrgType)?.value,
    };
};

export const addExternalAppInfo = (
    corrId: string,
    resp: any,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    insuranceApp: InsuranceApplication,
    underwritingstatusChanged: boolean = false
] => {
    const cAmt = dataFieldsMap.get(dfi.LifeInsuranceProductCoverage)?.value;
    const coverageAmount = cAmt ? Number.parseInt(`${cAmt}`, 10) : undefined;
    const pMax = dataFieldsMap.get(dfi.ProductMaxCoverage)?.value;
    const productMaxCoverageAmount = pMax ? Number.parseInt(`${pMax}`, 10) : undefined;
    const cMax = dataFieldsMap.get(dfi.LifeInsuranceProductMaxCoverage)?.value;
    const coverageMaximumAmount = cMax ? Number.parseInt(`${cMax}`, 10) : undefined;
    const cMin = dataFieldsMap.get(dfi.LifeInsuranceProductMinCoverage)?.value;
    const coverageMinimumAmount = cMin ? Number.parseInt(`${cMin}`, 10) : undefined;
    const isAgentApp = dataFieldsMap.get(dfi.ApplicationExperience)?.value === 'AA';
const applicantstate = dataFieldsMap.get(dfi.ApplicantCurrentAddressState)?.value?.trim().toUpperCase();
    const isFirstMonthPaymentOneDollar =
        productMatchesType(insuranceApp, productTypes.Life, productSubtypes.SIwL) &&
        Boolean(applicantState) &&
        !FIRST_MONTH_ONE_DOLLAR_EXCLUDED_STATES.has(applicantState);

    let finalRatesSectionNumber: number | undefined = Number.parseInt(
        dataFieldsMap.get(dfi.FinalRatesSectionNumber)?.value,
        10
    ];
       (Number.isNaN(finalRatesSectionNumber)) {
        finalRatesSectionNumber = undefined;
    }
    let finalRatesSegmentNumber: number | undefined = Number.parseInt(
        dataFieldsMap.get(dfi.FinalRatesSegmentNumber)?.Value,
        10
    ];
    if (Number.isNaN(finalRatesSegmentNumber)) {
        finalRatesSegmentNumber = undefined;
    }

    let notifyUnderwritingApproved = false;
    let notifyAgentDecisioning = false;
    if (underwritingstatusChanged){
// if the underwriting status has changed to approved, and there are tiered coverage options in the quote for the app, and final rates segment is complete, set the notifyUnderwritingApproved flag
        if (insuranceApp.externalUnderwritingstatus === 'Approved' && !isAgentApp) {
            try {
                const quote = JSON.parse(insuranceApp.quoteJsoN);
                const isAfterFinalRates =
                    insuranceApp.Progress.currentSection > finalRatesSectionNumber l
                    (insuranceApp.Progress.currentSection === finalRatesSectionNumber &&
                        insuranceApp.Progress.currentSegment > finalRatesSegmentNumber);
                if (quote?.tieredCoverageOptions?.length > 0 && isAfterFinalRates &&
                    notifyUnderwritingApproved = true;
                }
            } catch (err){
                logger.error(`ERRoR - Parsing Quote attached to application: ${err.message}`, {
                    error: err,
                    appId: insuranceApp.insuranceAppId,
                    extAppId: insuranceApp.externalAppId,
                });
            }
        }
// if the underwriting status is Declined or Approved, and the application is an agentapp, and the user has not in the final rates segment, set the notifyAgentDecisioning flag totrue to trigger a notification to the agent of the underwriting decision
        if(
            isAgentApp &&
            (insuranceApp.externalUnderwritingstatus === 'Declined' ll
                insuranceApp.externalUnderwritingStatus === 'Approved') &&
            (insuranceApp.Progress.currentSection !== finalRatesSectionNumber l
                insuranceApp.Progress.currentSegment !== finalRatesSegmentNumber)
        } {
            notifyAgentDecisioning = true;
        }
    }

    let editFinalRatesAllowedstatus = 'hidden';
    const isFinalRatesSegment =
        finalRatesSectionNumber !== undefined &&
        finalRatesSegmentNumber !== undefined &&
        insuranceApp.Progress?.currentSection === finalRatesSectionNumber &&
        insuranceApp.Progress?.currentSegment === finalRatesSegmentNumber;
    if (isAgentApp && !isFinalRatesSegment) {
        editFinalRatesAllowedstatus = 'enabled';

        const productCode = dataFieldsMap.get(dfi.LifeInsuranceProductCode)?.value ll -';
        const isSIWLProduct = productCode === '2021 SIWLALB' || productCode === '2021 SIWLANB';

const triggerSegmentCode = isSIWLProduct ? 'SEGMENT-REPLACEMENT-INFO' : 'SEGMENT-VOICE-SIGNATURE';

        const triggerSegmentVisited = insuranceApp.segments?.some(
            (segment) => segment.segmentCode === triggerSegmentCode && segment.visited
        };

        if (triggerSegmentVisited){
            editFinalRatesAllowedstatus = 'disabled';
        }

const paymentSegmentCodes = ['SEGMENT-PAYMENT-METHOD', 'SEGMENT-PAYMENT-DETAILS', 'SEGMENT-PAYMENT-DETAILS-CC'];
        const currentSegment = insuranceApp.segments?.find(
            (segment) =>
                segment.sectionNumber === insuranceApp.Progress?.currentSection &&
                segment.segmentNumber === insuranceApp.Progress?.currentSegment
        };
        if (currentSegment && paymentSegmentCodes.includes(currentSegment.segmentCode)) {
            editFinalRatesAllowedStatus = 'disabled';
        }
    }

    const contentAuthoringMap = new Map<string, string>();

    const sectionsToMerge = ['CONTENT-AUTHORING', 'CROSS-SELL'];
    sectionsToMerge.forEach((section) => {
        const map = productConfigUtils.createMapofSpecificationValuesForSection(
            insuranceApp.coreProductSpecificationJsoN,
            section
        };
        if(map){
            Array.from(map.entries()).forEach(([key, value]) => {
                contentAuthoringMap.set(key, value):
            });
        }
    });

    resp.externalApp = {
        appId: dataFieldsMap.get(dfi.LifeInsuranceAppId)?.value,
policyNumber: dataFieldsMap.get(dfi.policyNumber)?.value, // assigned and returned by CAs at some point

appstatus: insuranceApp.externalAppstatus ?? dataFieldsMap.get(dfi.LifeInsuranceAppstatus)?.value,
appSubstatus: insuranceApp.externalAppSubstatus ?? dataFieldsMap.get(dfi.LifeInsuranceAppSubstatus)?.value,
        underwritingstatus:
insuranceApp.externalUnderwritingstatus ?? dataFieldsMap.get(dfi.LifeInsuranceAppUnderwritingStatus)?.value,
        billingstatus:
            insuranceApp.externalBillingstatus ??
        insuredstatus:
insuranceApp.externalInsuredstatus ?? dataFieldsMap.get(dfi.LifeInsuranceAppInsuredstatus)?.value,

underwritingclassNotification: notifyUnderwritingApproved, // set to true if user needsto be notified of a change in underwriting class
        agentDecisioningNotification: notifyAgentDecisioning,
editFinalRatesAllowedstatus, // "enabled" or "disabled" or "hidden" - controls whetherthe edit final rates button is shown and enabled
underwritingClass:dataFieldsMap.get(dfi.LifeInsuranceAppApprovedUnderwritingClass)?.value, // approved underwriting class for the application
startAppUnderwritingClass: dataFieldsMap.get(dfi.startAppUnderwritingClass)?.value, //underwriting class specified by partner at the start of the application
        finalRatesSectionNumber, // section number of the SEGMENT-FINAL-RATE segment
        finalRatesSegmentNumber, // segment number of the SEGMENT-FINAL-RATE segment

        coverageAmount, // coverage amount for the primary insurance in the application
productMaxCoverageAmount, // max total product coverage allowed for the primary insurance product
coverageMaximumAmount, // max coverage amount allowed for this application of the primary insurance product
coverageMinimumAmount, // min coverage amount allowed for this application of the primary insurance product

billingAmount: dataFieldsMap.get(dfi.BillingAmount)?.value || '??.??', // premium amount for the primary insurance product
        billingFreq: dataFieldsMap.get(dfi.BillingFrequency)?.value I 'Monthly',
        billingPaymentDate: dataFieldsMap.get(dfi.BillingPaymentDate)?.value || null,
billingDisplayCoveragestartDate:dataFieldsMap.get(dfi.BillingDisplayCoverageStartDate)?.value || null,

        riders: [], // array of riders selected for this application, filled in below, if any
        modals:[].

        insuredFirstName: dataFieldsMap.get(dfi.ApplicantFirstName)?.value,
        insuredLastName: dataFieldsMap.get(dfi.ApplicantLastName)?.value,
        insuredFullName: dataFieldsMap.get(dfi.ApplicantFullName)?.Value,
        isFirstMonthPaymentOneDollar,

        productCode: dataFieldsMap.get(dfi.LifeInsuranceProductCode)?.value,
        productName: dataFieldsMap.get(dfi.LifeInsuranceProductName)?.value,
        productType: dataFieldsMap.get(dfi.LifeInsuranceProductType)?.value,

        contentAuthoring: {
            productName: contentAuthoringMap?.get('PRODUCT-DETAILS-PRODUCT-NAME') ?? null,
            productType: contentAuthoringMap?.get('PRODUCT-DETAILS-PRODUCT') ?? null,
CrossSellModuleTitle: contentAuthoringMap?.get('FINAL-RATE-CROSS-SELL-MODULE-TITLE') ?? null,
finalRateLearnMoreModalTitle: contentAuthoringMap?.get('FINAL-RATE-ADD-LEARN-MORE-MODAL-TITLE')) ?? null,
            finalRateLearnMoreModalSubtitle:
                contentAuthoringMap?.get('FINAL-RATE-ADD-LEARN-MORE-MODAL-SUBTITLE') ?? null,
finalRateLearnMoreModalBody: contentAuthoringMap?.get('FINAL-RATE-ADD-LEARN-MORE-MODAL-BODY') ?? null,
        },

        urlSuccessRedirect: insuranceAppUtils.urlwithHttps(
            dataFieldsMap.get(dfi.StartAppUrlSuccessRedirect)?.value,
            'trustage.com'
        },
        urlDeclineRedirect: insuranceAppUtils.urlwithHttps(
            dataFieldsMap.get(dfi.StartAppUrlDeclineRedirect)?.value,
            'trustage.com/cancel-application'
        },
        urlstartover: insuranceApputils.urlwithHttps(
            dataFieldsMap.get(dfi.StartAppUrlstartover)?.value,
            'trustage.com'
        },
urlSource:insuranceApputils.urlwithHttps(dataFieldsMap.get(dfi.StartAppUrlSource)?.value, 'trustage.com'),
urlCancel:insuranceApputils.urlwithHttps(dataFieldsMap.get(dfi.StartAppUrlCancel)?.value, 'trustage.com'),
        urlPrescriptionDecline: insuranceAppUtils.urlwithHttps(
            dataFieldsMap.get(dfi.StartAppUrlPrescriptionDecline)?.value,
            'trustage.com/cancel-application'
        },

        phoneHeader: dataFieldsMap.get(dfi.StartAppPhoneHeader)?.value,
        phoneContact: dataFieldsMap.get(dfi.StartAppPhoneContact)?.value,
        phoneConfirm: dataFieldsMap.get(dfi.StartAppPhoneConfirm)?.value,
        phoneDecline: dataFieldsMap.get(dfi.StartAppPhoneDecline)?.value,
    };
    if ((underwritingstatusChanged && insuranceApp.externalUnderwritingStatus === 'Approved') {
        const applicationProgressItem = insuranceApp.Progress.progressItemList.find(
            (item) => item.progressItemTitle === 'Application'
        };
        if (applicationProgressItem)
            const finalRateSegment = applicationProgressItem.segments.find(
                (segment) => segment.navigationTitle === 'Final Rate'
            };
               (finalRateSegment?.isComplete){
                const contentAuthoringMap = new Map<string, string>();

                const sectionsToMerge = ['CONTENT-AUTHORING', 'CROSS-SELL'];
                // eslint-disable-next-line no-restricted-syntax
                for (const section of sectionsToMerge) {
                    const map = productConfigutils.createMapofSpecificationValuesForSection(
                        insuranceApp.coreProductSpecificationJsoN,
                        section
                    ];
                       (map){
                        // eslint-disable-next-line no-restricted-syntax
                        for (const [key, value] of map.entries()) {
                            contentAuthoringMap.set(key, value);
                        }
                    }
                }
const finalRateModalTitle = contentAuthoringMap?.get('FINAL-RATE-APPROVED-RATE-MODAL-HEADER') ?? 1';
                if (finalRateModalTitle !== ''){
                    resp.externalApp.modals.push({
                        id: 'FINAL-RATE-APPROVED-MODAL',
                        title: finalRateModalTitle,
                        body: '',
                    });
                }
            }
        }
    }

    // Add riders to externalApp
    const riders = riderutils
        .extractRiders(dataFieldsMap)
         .filter((rider) => rider.selected && rider.productCode.length > 0);
    const externalAppRiders = riders.map((rider) => {
        return
            code: rider.productCode,
            name: rider.name,
            coverageAmount: rider.coverage,
            premiumAmount: rider.premium,
        };
    });
resp.externalApp.riders = resp.externalApp.riders.concat(externalAppRiders); // Add theriders via concatenation with current list.

    logger.info(
`REsPONSE - App:${resp.externalApp.appId}, Status:$resp.externalApp.appStatus}, Substatus:${resp.externalApp.appSubstatus}, Research:${resp.externalApp.insuredstatus},Underwriting:${resp.externalApp.underwritingstatus}, Billing:${resp.externalApp.billingstatus},Policy:${resp.externalApp.policyNumber}`,
        {
            correlationId: corrId,
            FIcuS: insuranceApp.insuranceAppId,
            Status: insuranceApp.externalAppstatus,
            Substatus: insuranceApp.externalAppSubstatus,
            ResultCode: insuranceApp.resultCode,
            Recordstate: insuranceApp.recordstate,
            productCode: resp.externalApp.productCode,
        }
    ];

    const cobrandingContract = dataFieldsMap.get(dfi.CoBrandingContractNumber);
    if (undefined !== cobrandingContract) {
        resp.externalApp.partnerContractNumber = cobrandingContract.value;
resp.externalApp.partnerLogoUrl =`https://trustageimagesdo1.azureedge.net/logo/${cobrandingContract.value}.png`;
    }

    const referenceContractNumber = dataFieldsMap.get(dfi.RefererContractNumber);
    if (referenceContractNumber){
        resp.externalApp.creditUnionContractNumber = referenceContractNumber.value;
resp.externalApp.creditUnionLogoUrl =*https://trustageimagesdo1.azureedge.net/logo/${referenceContractNumber.value}.png';
    }
    const marketName = dataFieldsMap.get(dfi.CoBrandingMarketingName);
    if (undefined !== marketName) {
        resp.externalApp.partnerMarketingName = marketName.value;
    }
    const legalName = dataFieldsMap.get(dfi.CoBrandingLegalName);
    if (undefined !== legalName){
        resp.externalApp.partnerLegalName = legalName.value;
    }
    const website = dataFieldsMap.get(dfi.CoBrandingWebsite);
    if (undefined !== website) {
        resp.externalApp.partnerwebsite = website.value;
    }
    const phone = dataFieldsMap.get(dfi.CoBrandingPhone);
    if (undefined !== phone) {
        resp.externalApp.partnerPhone = phone.value;
    }
       const addr1 = dataFieldsMap.get(dfi.PartnerAddrLine1);
    // if (undefined !== addr1) { resp.externalApp.partnerAddrLine1 = addr1.value ;
     // const city = dataFieldsMap.get(dfi.PartnerAddrCity);
      if (undefined !== city) { resp.externalApp.partnerAddrCity = city.value };
      const state = dataFieldsMap.get(dfi.PartnerAddrState);
    // if (undefined !== state) { resp.externalApp.partnerAddrstate = state.value };
     // const zip = dataFieldsMap.get(dfi.PartnerAddrZip);
    // if (undefined !== zip) { resp.externalApp.partnerAddrZip = zip.value };

    resp.externalApp.beneficiaries = [];

    const beneficiaries: any[] = [];
    const maxEntries = 4; // max number of beneficiaries to add

    // add beneficiaries info
    for (let i = 0; i < maxEntries; i++){
        let beneficiaryType = dataFieldsMap.get(`FIELD-BENEFICIARY-TYPE-${i}`)?.value;
        const firstName = dataFieldsMap.get(`FIELD-BENEFICIARY-FIRST-NAME-${i}`)?.Value;
        const lastName = dataFieldsMap.get(`FIELD-BENEFICIARY-LAST-NAME-${i}`)?.Value;
        const trustName = dataFieldsMap.get(`FIELD-BENEFICIARY-TRUST-NAME-${i}`)?.Value;
const organizationName = dataFieldsMap.get(`FIELD-BENEFICIARY-ORGANIZATION-NAME-${i}`)?.value;

        if(!beneficiaryType){
logger.debug(`skipping beneficiary ${i} ${beneficiaryType}`, { correlationId: corrId );
            beneficiaryType = 'PERSON';
        } else {
logger.debug(`Processing beneficiary ${i with type ${beneficiaryType}`, correlationId: corrId });
        }

let relationship = dataFieldsMap.get(`FIELD-BENEFICIARY-RELATIONSHIP-${beneficiaryType}-${i}`)?.Value;
        if (relationship === undefined) {
logger.debug(`No relationship found for beneficiary ${i} with type${beneficiaryType}`,{
                correlationId: corrId,
            });
            relationship = dataFieldsMap.get(`FIELD-BENEFICIARY-RELATIONSHIP-${i}`)?.Value;
        }

        switch (beneficiaryType){
            case 'PERSON':
                if(
                    undefined !== relationship &&
                    relationship.length > 0 &&
                    undefined !== firstName &&
                    firstName.length > 0 &&
                    undefined !== lastName &&
                    lastName.length > 0
                } {
                    const beneficiary = {
                        name: {
                            firstName,
                            lastName,
                        },
                        relationship,
                    as any;
                    beneficiaries.push(beneficiary):
                }
                break;
            caSe 'TRUST':
                if(
                    undefined !== relationship &&
                    relationship.length > 0 &&
                    undefined !== trustName &&
                    trustName.length > 0 &&
                    relationship === 'TRUST'
                } {
                    const beneficiary = {
                        orgName: trustName,
                        relationship,
                    as any;
                    beneficiaries.push(beneficiary):
                }
                break;
            caSe 'ESTATE':
if (undefined !== relationship && relationship.length > 0 && relationship ==='ESTATE'){
                    const beneficiary = {
                        relationship,
                    as any;
                    beneficiaries.push(beneficiary);
                }
                break;
            CaSe 'ORGANIZATION':
                if(
                    undefined !== relationship &&
                    relationship.length > 0 &&
                    undefined !== organizationName &&
                    organizationName.length > 0
                } {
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

export const inflateSegments = (corrId: string, segments: InsuranceSegment[], logData: LogData
    for (let i = o; i < segments.length; i++) {
        const segment = segments[i];
        try {
            // parse the JSON format for the segment into an object
            segment.segmentJsonobj = JSON.parse(segment.segmentJSON);
            segment.segmentJsonobj.sectionNumber = segment.sectionNumber;
            segment.segmentJsonobj.segmentNumber = segment.segmentNumber;
            // Ensure segmentCode is always available on the JSON object so completeness rules
            // registered by segment code (e.g. VoicesignatureCompletenessRule) can look it up.
            if (!segment.segmentJsonobj.segmentCode) {
                segment.segmentJsonobj.segmentCode = segment.segmentCode;
            }
segment.completed = segment.segmentJsonobj.isComplete ? segment.segmentJsonobj.isComplete : false;
segment.visited = segment.segmentJsonobj.visited ? segment.segmentJsonobj.visited : false;
            segment.required = segment.segmentJsonobj.required ?
segment.hidden = segment.segmentJsonobj.hidden ? segment.segmentJsonobj.hidden : false;
         catch(err){
            logger.exception('Error parsing insurance application segment', err, {
                   .logData,
                corrId,
                segment,
            });
        }
    }
};

// extract all the dataField values out of the Insurance Application segment structures tobuild a data field map/collection which will be the "source of truth" for insurance applicationvalues
export const extractDataFieldsFromSegments = (
    corrId: string,
    insuranceApp: InsuranceApplication
): Map<string, InsuranceAppDataValue> => {
    const dataMap = new Map<string, InsuranceAppDataValue>();
    for (let i = 0; i < insuranceApp.segments.length; i++) {
        const segment = insuranceApp.segments[i];
        if (segment.segmentJsonobj && segment.segmentJsonobj.fieldGroups) {
            // create a map of the fieldGroups in the segment and process each one
            segment.segmentJsonobj.fieldGroups.map((fieldGroup) => {
                if (fieldGroup && fieldGroup.dataFields) {
                    // create a map of the dataFields in each fieldGroup, and process each one
                    fieldGroup.dataFields.map((dataField) => {
const value = dataField.value != null && dataField.value !== - ? String(dataField.value) : ';
dataMap.set(dataField.fieldCode, new InsuranceAppDataValue(dataField.fieldCode, value));
                        return undefined;
                    });
                }
                return undefined;
            });
        else {
            logger.warn(
`wARN - insurance application segment${segment.sectionNumber},${segment.segmentNumber} not inflated, cannot extract data values`,
                {
                    correlationId: corrId,
                }
            };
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
] => {
    try {
        logger.debug(`Reattach ${dataFieldsMap.size} data fields to insurance application`, {
            correlationId: corrId,
        });
// safe guard against the map key not matching the InsuranceAppDataValue key, makes sure that there are no duplicates
        const dataValues: InsuranceAppDataValue[] = Array.from(
            dataFieldsMap,
            ([key, value]) => new InsuranceAppDataValue(key, value.value)
        };
        insuranceApp.insuranceAppDataValues = JSON.stringify(dataValues);
        insuranceApp.dataValues = dataValues;
    } catch (err){
        logger.warn(
`wARN - Error building JSON string of insurance app data values: ${err?.message ? err.message : err}`
        };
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
dataFieldsMap.set(dataField.fieldCode, new InsuranceAppDataValue(dataField.fieldCode, dataField.value));
    }
logger.debug(`Insurance App contains ${dataFieldsMap.size} Data Fields`, { correlationId:corrId );
    return dataFieldsMap;
};

// update the values of the data fields from the values in the request, and compute somecomposite data field values
export const updateDataFieldValues = async (
    corrId: string,
    incomingData: InsuranceAppDataValue[],
    dataFieldsMap: Map<string, InsuranceAppDataValue>
] => {
    const doDebug = process.env.LOG_LEVEL === 'debug';
    logger.info('Update Data Field values', { correlationId: corrId });
    try {
logger.debug(`Posted data contains ${incomingData.length} values`, { correlationId: corrId );

        // put all posted values into a map
        for (let i = o; i < incomingData.length; i++) {
            const dataField = incomingData[i];
            if (undefined !== dataField.value) {
dataFieldsMap.set(dataField.fieldCode, new InsuranceAppDataValue(dataField.fieldCode, dataField.value));
                if(doDebug){
if (dataField.fieldCode.includes('SSN') || dataField.fieldCode.includes('ITIN')){
logger.debug(`dataField ${dataField.fieldCode} set`, { correlationId: corrId );
                    else{
logger.debug('dataField ${dataField.fieldCode} set to"${dataField.value}"",{
                            correlationId: corrId,
                        });
                    }
                }
            }
        }

           generate some computed data field values
         // Refactor - Move all of these "compute"/setMonthlyPay methods/field calculations to
        computeFullName(
            dataFieldInventory.ApplicantFullName,
            dataFieldsMap,
            dataFieldInventory.ApplicantLastName,
            dataFieldInventory.ApplicantFirstName,
            dataFieldInventory.ApplicantMiddleName,
            dataFieldInventory.ApplicantSuffix
        };
    } catch(err){
        logger.error(`ERRoR - updateDataFieldValues: ${err?.message ? err.message : err}`, {
            correlationId: corrId,
        });
    }
};

export const inflateProgress = (corrId: string, insuranceApp: InsuranceApplication): boolean =>
    if (!insuranceApp.Progress){
        try {
logger.debug('Parse Progress JSON: ${insuranceApp.progressJsoNy', { correlationId: corrId );
            insuranceApp.Progress = JSON.parse(insuranceApp.progressJsoN);
            // make sure progress items have section numbers (they don"t in old forms/templates)
for (let idx = ; idx < (insuranceApp.Progress.progressItemList?.length ?? 0): idx++){
                const progItem = insuranceApp.Progress.progressItemList[idx];
                if (progItem.sectionNumber == null) {
                    progItem.sectionNumber = idx + 1;
                }
            }
         }catch(err)
            logger.exception('ERRoR - Failed to parse progressJSoN', err, {
                correlationId: corrId,
                errorMsg: err?.message,
                error: err,
                errorCode:'ERR_PARSE_INFLATE_PROGRESS_FAILED',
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
    segmentCode: string.
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    includeAllVisited: boolean,
    isConsumer: boolean,
    underwritingstatusChanged: boolean = false
): Promise<InsuranceApplicationResponse> => {
    logger.debug('Build Response', { correlationId: corrId });

    const resp = new InsuranceApplicationResponse();
    resp.insuranceAppId = insuranceApp.insuranceAppId;
    resp.consumerId = insuranceApp.consumerId;
    resp.memberNumber = insuranceApp.memberNumber;
    resp.coreProduct = insuranceApp.coreProduct;
    resp.insuranceForm = insuranceApp.insuranceForm;
    resp.recordstate = insuranceApp.recordstate;
    resp.insuranceAppVersion = insuranceApp.insuranceAppVersion;
    resp.complete = insuranceApp.complete || isReviewSegment(segmentCode);
    resp.submittedDate = insuranceApp.submittedDate;
    resp.createdDate = insuranceApp.createdDate;
    resp.encryptedLastFourssN = insuranceApp.insuranceAppEncryptedLastFourssN;
    resp.lastUpdated = insuranceApp.lastUpdatedDate;

    if (insuranceApp.dataValues){
        try {
            resp.dataValues = JSON.parse(insuranceApp.insuranceAppDataValues);
            insuranceApp.dataValues = resp.dataValues;
        } catch(err){
logger.exception('ERRoR - buildResponseFromInsuranceApp failed to parse dataValuesJSON', err,{
                correlationId: corrId,
                errorMsg: err?.message,
                insuranceAppId: insuranceApp.insuranceAppId,
                progressJsoN: insuranceApp.dataValues,
                errorCode: 'ERR_BUILD_RESPONSE_PARSE_FAILED',
            });
        }
    }

    if (sectionNum === null && segmentNum === null && segmentCode === null) {
        return resp;
    }

    if (insuranceApp.Progress) {
        resp.Progress = insuranceApp.Progress;
    else {
        try {
            resp.Progress = JSON.parse(insuranceApp.progressJsoN);
            insuranceApp.Progress = resp.Progress;
        catch(err){
logger.exception('Error - buildResponseFromInsuranceApp failed to parse progressJsoN', err,{
                correlationId: corrId,
                errorMsg: err?.message,
                insuranceAppId: insuranceApp.insuranceAppId,
                progressJsoN: insuranceApp.progressJsoN,
                errorCode: 'ERR_BUILD_RESPONSE_PARSE_FAILED',
            });
        }
    }

// if Insurance officer (read-only mode) copy the read-only current segment values to theregular current segment fields
    if(!isConsumer){
        if (resp.Progress.readonlyCurrentSection != null) {
            resp.Progress.currentSection = resp.Progress.readonlyCurrentSection;
        }
        if (resp.Progress.readonlyCurrentsegment != null) {
            resp.Progress.currentSegment = resp.Progress.readonlyCurrentSegment;
        }
         if (resp.Progress.readonlyCurrentSegmentCode != null) {
            resp.Progress.currentSegmentCode = resp.Progress.readonlyCurrentSegmentCode;
        }
         if (resp.Progress.readonlyCurrentProgItemCode != null) {
            resp.Progress.currentProgItemCode = resp.Progress.readonlyCurrentProgItemCode;
        }
    }
    // hide the read-only current segment values from the client apps
    delete resp.Progress.readonlyCurrentSection;
    delete resp.Progress.readonlyCurrentSegment;
    delete resp.Progress.readonlyCurrentSegmentCode;
    delete resp.Progress.readonlyCurrentProgItemCode;

    // eslint-disable-next-line no-restricted-syntax
    for (const segment of insuranceApp.segments) {
        if (segment.SegmentCode !== 'SEGMENT-INTERNAL') {
            const sectionMatch = sectionNum === segment.sectionNumber || sectionNum === O;
const segmentMatch = ((segmentNum === segment.segmentNumber || segmentNum === 0) && sectionMatch;
            const isMatch =
(segmentCode !== null && (segmentCode === '*- |l segment.segmentCode === segmentCode))|l
                (segmentCode === null && segmentMatch) |l
                (includeAllVisited && segment.visited);
            if(isMatch){
                // make sure section and segment attributes of segment JSON are set
                segment.segmentJsonobj.sectionNumber = segment.sectionNumber;
                segment.segmentJsonobj.segmentNumber = segment.segmentNumber;

// if segment is exact match for non-null section number and segment number passed,
if (segment.sectionNumber === sectionNum && segment.segmentNumber === segmentNum){
segment.segmentJsonobj.hidden = false; // make sure active/current segment is not identified as hidden
segment.segmentJsonobj.visited = true; // make sure active/current segment is identified as visited

// If we have exposition substitutions, replace exposition text of current segment with it. Do this before any post-exposition replacements.
                    const expositionArray = segment.segmentJsonobj.exposition;
                    if (expositionArray != null) {
                        const simpleMap = new SimpleMap(dataFieldsMap);
                        // eslint-disable-next-line no-await-in-loop
                        await insuranceAppUtils.checkAndSubstituteExposition(
                            expositionArray.
                            simpleMap,
                            corrId,
                            insuranceApp.coreProduct.tenantId
                        ];
                    }
                }

                // If an expositions content is an empty string remove it here so we do not
                // render empty exposition components
                if (segment.segmentJsonobj?.exposition) {
segment.segmentJsonobj.exposition = segment.segmentJsonobj.exposition.filter((expo) => {
                        return expo.content !== '';
                    });
                }

                // create a map of the fieldGroups in the segment and process each one
                if (segment.segmentJsonobj.fieldGroups) {
                    segment.segmentJsonobj.fieldGroups.map((fieldGroup) => {
// create a map of the data fields in each fieldGroup, and process each one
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

                delete segment.segmentJsonobj.progressTo; // don't include "progressTo" in what
// loop through expositions and remove any substitutions so they won't be included in what we sent to CDX
                const exposArray = segment.segmentJsonobj.exposition;
                if (undefined !== exposArray && exposArray !== null) {
                    // eslint-disable-next-line no-restricted-syntax
                    for (const expo of exposArray) {
                        delete expo.substitutions;
                    }
                }
                resp.segments.push(segment.segmentJsonobj);
            }
        }
    }

    // filter out Progress items with display: false
    const dispProgItems: ProgressItem[] = [];
    // eslint-disable-next-line no-restricted-syntax
    for (const progItem of resp.Progress.progressItemlist) {
// if the Progress item has displayRules, see if any field values match, to enable display
        if (undefined !== progItem.displayRules) {
            let doDisplayItem = false;
            // eslint-disable-next-line no-restricted-syntax
            for (const rule of progItem.displayRules) {
                // loop through each rule to see if the field listed has the value specified
                if (undefined !== rule.field) {
                    const fieldItem = dataFieldsMap.get(rule.field);
                    if (undefined !== fieldItem) {
                        if (fieldItem.value === rule.value) {
// if field is defined and has a matching value, display this Progress item
                            doDisplayItem = true;
                        }
                    }
                }
            }
            progItem.display = doDisplayItem;
        }
        // if the Progress item display attribute is set, include it in the list
        if (progItem.display){
            delete progItem.displayRules; // don't include display rules in response
delete progItem.sectionNumber; // don't include the internal section number, used to determine if item is completed
            dispProgItems.push(progItem);
        }
    }
    resp.Progress.progressItemList = dispProgItems;

    const currentSegment = resp.segments.find(
        (seg) => seg.sectionNumber === sectionNum && seg.segmentNumber === segmentNum
    ];

    if (currentSegment){
        const requestContext: RequestContext = {
            corrId,
            insuranceApp,
            tenantId: getTenantIdFromJwt(),
            contractNumber: getContractNumberFromJwt(),
        } as unknown as RequestContext;
        await dynamicTemplateUpdater.update(requestContext, currentSegment, dataFieldsMap);
    }

    // append External Application information to all responses
    addExternalAppInfo(corrId, resp, dataFieldsMap, insuranceApp, underwritingstatusChanged);
    addGoogleAnalyticsData(corrId, resp, dataFieldsMap, insuranceApp);
    resp.sessionId = insuranceApp.sessionToken;

    return resp;
};

export const addExternalAppBanners = (
    resp: AppNavigationResponse,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    insuranceApp: InsuranceApplication
] => {
    resp.externalApp.banners = [];
    const underwritingstatus =
insuranceApp.externalUnderwritingstatus ?? dataFieldsMap.get(dfi.LifeInsuranceAppUnderwritingStatus)?.value;
    const startAppUnderwritingClass = dataFieldsMap.get(dfi.startAppUnderwritingClass)?.value:
const underwritingClass = dataFieldsMap.get(dfi.LifeInsuranceAppApprovedUnderwritingClass)?.value;
    const tobaccoUse = dataFieldsMap.get(dfi.TobaccoUse)?.value;
    const isAgentApp = dataFieldsMap.get(dfi.ApplicationExperience)?.value === 'AA';
    const contentAuthoringMap = productConfigutils.createMapofSpecificationValuesForSection(
        insuranceApp.coreProductSpecificationJsoN,
        ' CONTENT-AUTHORING'
    ];
const showUpcomingBday = dataFieldsMap.get(dfi.DisplayBannerUpcomingBirthday)?.value ==='true';
const isTAwLProduct = productMatchesType(insuranceApp, productTypes.Life, productSubtypes.whole);

    switch (resp.segment.segmentCode) {
        Case 'SEGMENT-FINAL-RATE':
            if (underwritingstatus === 'Incomplete' || underwritingStatus === 'Pending') {
                resp.externalApp.banners.push(
                    type: 'alert',
title: contentAuthoringMap?.get('FINAL-RATE-APPROVAL-PENDING-BANNER-TITLE')
message: contentAuthoringMap?.get('FINAL-RATE-APPROVAL-PENDING-BANNER-BODY')?? '',
                    dismissable: true,
                });
            } else if (underwritingstatus === 'Approved') {
                // Rate doesn't change from initial quote to Final Rate segment, show banner
                if(
                    startAppUnderwritingClass.includes(underwritingClass) &&
((!startAppUnderwritingClass.includes('Non-Tobacco') && tobaccoUse ==='true')|l
(startAppUnderwritingclass.includes('Non-Tobacco')) && tobaccoUse ==='false'))
                } {
                    resp.externalApp.banners.push(^
                        type: 'success',
title: contentAuthoringMap?.get('FINAL-RATE-APPROVED-RATE-BANNER-TITlE') ?? ',
message: contentAuthoringMap?.get('FINAL-RATE-APPROVED-RATE-BANNER-BODY')?? ',
                        dismissable: true,
                    });
                else if(
// when a user goes from a preferred rate to a standard or smoker rate this message shall appear
                    (startAppUnderwritingClass === 'Preferred Non-Tobacco' &&
                        (tobaccoUse === 'true' | underwritingclass === 'standard')) |l
(startAppUnderwritingClass === 'Preferred Tobacco' && underwritingClass ==='Standard')|l
                    (startAppUnderwritingClass === 'Standard Non-Tobacco' &&
                        tobaccoUse === 'true' &&
                        underwritingClass === 'Standard')
                } {
                    resp.externalApp.banners.push(
                        type: 'success',
title: contentAuthoringMap?.get('FINAL-RATE-APPROVED-RATE-ADJUSTED-BANNER-TITLE') ?? i',
message: contentAuthoringMap?.get('FINAL-RATE-APPROVED-RATE-ADJUSTED-BANNER-BODY')?? '',
                        dismissable: true,
                    });
                }
            }
            break;
        CaSe 'SEGMENT-PAYMENT-DETAILS':
        CaSe 'SEGMENT-PAYMENT-DETAILS-CC':
            if(showUpcomingBday){
                resp.externalApp.banners.push(^
                    type: 'alert',
title: contentAuthoringMap?.get('PAYMENT-DETAILS-UPCOMING-BDAY-BANNER-TITlE') ?? ',
message: contentAuthoringMap?.get('PAYMENT-DETAILS-UPCOMING-BDAY-BANNER-BODY')?? ',
                    dismissable: true,
                });