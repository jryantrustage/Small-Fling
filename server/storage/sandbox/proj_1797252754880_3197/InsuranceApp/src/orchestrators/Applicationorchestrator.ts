/* eslint-disable no-param-reassign */
import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { ApiError, getUserFromJwt, jsonutil, logger, responseBuilder } from 'cmfg-dlx-common';
import moment from 'moment';
import hash from 'object-hash';
import { v4 as uuidv4 } from 'uuid';
import ipaddr from 'ipaddr.js';
import { BannerNotification } from '../models/components/BannerNotification.js';
import {
    APP_STATE_STARTED,
    APP_STATE_IN_PROGRESS,
    APP_STATE_SUBMITTED,
    APP_STATE_PENDING,
    APP_STATE_SUCCESS,
    APP_STATE_CANCELED,
    APP_STATE_RATE_LIMIT_REACHED,
} from '../models/InsuranceAppstates.js';
import { ACTION_BACK,ACTION_FORWARD, ACTION_JUMP_TO, ACTION_SEEK_TO_END } from'../models/Actions.js';
import { AppNavigationResponse } from '../models/AppNavigationResponse.js';
import { InsuranceAppDataValue } from '../models/components/InsuranceAppDataValue.js';
import { AgentLicense } from '../models/AgentLicense.js';
import type { Progress } from '../models/components/Progress.js';
import type { InsuranceApplication } from '../models/InsuranceApp.js';
import type { InsuranceSegment } from '../models/InsuranceSegment.js';
import type { InsuranceSegmentJsonobj } from '../models/InsuranceSegmentJsonobj.js';
import type { LogData } from '../models/LogData.js';
import { MODE_NONE, MODE_SAVE } from '../models/NavigationModes.js';
import type { NavigationRequest } from '../models/NavigationRequest.js';
import { insuranceAppRepo } from '../repositories/InsuranceAppRepo.js';
import { insuranceSegmentRepo } from ', ../repositories/InsuranceSegmentRepo.js';
import { getContractNumberFromJwt, getJwt, isConsumerRole } from'../utils/Authorizationutils.js';
import { dlxProductMgmtApiclient } from '../utils/DlxProductMgmtApiclient.js';
import { dlxAppFormMgmtApiclient } from '../utils/DlxAppFormMgmtApiclient.js';
import { dlxTenantApiclient } from '../utils/DlxTenantApiclient.js';
import { dynamicFieldUpdater } from '../utils/dynamic_fields/DynamicFieldUpdater.js';
import { dynamicTemplateUpdater } from '../utils/dynamic_fields/DynamicTemplateUpdater.js';
import { decryptNavigationRequestResponse, decryptInsuranceAppResponse } from'../utils/Encryptionutils.js';

import { insuranceApputils } from '../utils/InsuranceApputils.js';
import { productMatchesType, productTypes, productsubtypes } from '../utils/ProductTypes.js';
import { SegmentLocator } from '../utils/navigation/SegmentLocator.js';
import type  SegmentNavigatorErrorResponse, SegmentNavigatorResponse } from'../utils/navigation/SegmentNavigator.js';
import { SegmentNavigator } from '../utils/navigation/SegmentNavigator.js';
import { productConfigutils } from '../utils/ProductConfigutils.js';
import { progressUpdater } from '../utils/progress/ProgressUpdater.js';
import type { RequestContext } from '../utils/RequestContext.js';
import { SimpleMap } from '../utils/simpleMap.js';
import * as insuranceAppControllerutils from '../utils/InsuranceAppControllerUtils.js';
import { insuranceAppIdentityMapper } from '../utils/InsuranceAppIdentityMapper.js';
import { ipaApiclient } from '../utils/InsuranceProviderAdapterApiclient.js';
import { dataFieldInventory, dataFieldInventory as dfi } from '../models/DataFieldInventory.js';
import { formCategories } from '../utils/FormCategories.js';
import { insuranceAppService } from '../services/InsuranceAppService.js';
import { agentService } from '../services/AgentService.js';
import { EVENT_TYPE_INSURANCE_APP_STARTED } from '../models/eventHub/EventTypes.js';
import { entityStateHubProducer } from '../eventhub/EntityStateHubProducer.js';
import pkgJson from '../utils/PackageInfo.js';
import { dlxEncryptionApiclient } from '../utils/DlxEncryptionApiclient.js';
import { responseBuilderwithAppResult } from '../utils/ResponseBuilderWithAppResult.js';
import { AppResult, appResultCode, bannerType } from '../models/AppResult.js';
import type { CasUpdateResult } from '../models/CasUpdateResult.js';
import { InsuranceApplicationResponse } from '../models/InsuranceAppResponse.js';
import { customCompletenessEvaluator } from'../utils/navigation/CustomCompletenessEvaluator.js';
import { parseDollarstring } from '../utils/Formatters.js';
import { checkCaptcha } from '../utils/Captchautils.js';
import { ReadOnlySegmentCode, READ_ONLY_ON_COMPLETE_SEGMENTS } from'../models/ReadonlySegmentCode.js';
import { AppExperience } from '../models/AppExperience.js';
import { CaptchaAction } from '../models/CaptchaAction.js';
import { VoiceSessionEventType } from ', ../models/voice/UpdateVoiceSessionCallbackRequest.js';

COnst TIMESTAMP_FORMAT = 'YYYY-MM-DDTHH:mm:SS.SSSZ';

const isMicroserviceResponse = (res: any): res is MicroserviceResponse => {
    return res?.getHeader !== undefined;
};

const isNavigatorErrorResponse = (res: any): res is SegmentNavigatorErrorResponse => {
    return res?.errorCode !== undefined;
};

interface VoiceSignatureResumeDecision {
    forceVoiceSegmentOnResume: boolean;
    regenerateVoiceSessionId: boolean;
    reason: string;
}

oo5 const saveInsuranceApponstart = async
    reg: MicroserviceRequest,
    res: MicroserviceResponse,
    memberNumber: string | undefined,
    requestContext: RequestContext,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    logData: LogData = {}
    // eslint-disable-next-line consistent-return
): Promise<void | MicroserviceResponse> => {
    const { corrId, insuranceApp, tenantId, schema } = requestContext;
    const user = getuserFromJwt();
    const insuranceFormId = req.header('X-INSURANCE-FORM-ID');

    // reattach data fields to insurance application
insuranceAppControllerUtils.reattachDataFieldsToInsuranceApplication(corrId, insuranceApp,dataFieldsMap);

    // save the primary insurance application record
    const now = moment(new Date()).format(TIMESTAMP_FORMAT);
// set a last updated timestamp on our insurance application record (for UI to displaytimestamp when last saved)
    insuranceApp.lastActivityDate = now;
    insuranceApp.lastUpdatedDate = now;
    insuranceApp.createdDate = now;

    const cnt = await insuranceAppRepo.createInsuranceAppAsync(
        corrId,
        schema,
        insuranceApp,
        memberNumber,
        user,
        logData
    ];
      f (cnt !== 1){
        logger.error('ERRoR - startInsuranceApplication: Cannot create Insurance Application', {
            correlationId: corrId,
            actorId: user,
            tenantId,
            schema,
            insuranceFormId,
        });
        return responseBuilder.InternalserverError(res);
    }
    logger.info('Insurance Application record created', logData);

    // save the insurance application segment records that were created from the template
    let segCnt = o;
    for (let i = 0; i < insuranceApp.segments.length; i++) {
        const segment = insuranceApp.segments[i];
        segment.completed = false; // to start with, no segments should be completed yet
        segment.visited = false:
        segment.segmentJsonobj.isComplete = false;
        segment.segmentJsonobj.visited = false;
        segment.segmentJSON = JSON.stringify(segment.segmentJsonObj);

        // eslint-disable-next-line no-await-in-loop
segCnt += await insuranceSegmentRepo.insertInsuranceSegmentAsync(corrId, schema, segment);
    }

    logger.info(`Saved ${segCnt} segments for Insurance Application record created`, logData):
};

const getInsuranceAppFromTemplate = async (
    corrId: string,
    tenantId: string.
    schema: string.
    insuranceFormId: string.
    res: MicroserviceResponse,
    logData: LogData = {}
o72 ): Promise<InsuranceApplication | MicroserviceResponse> => {
// see if we can create a Insurance Application record from a template for the form specified
    const insuranceApp = await insuranceAppRepo.getInsuranceAppFromTemplateAsync(
        corrId,
        schema,
        insuranceFormId,
        tenantId
    ];
    if (!insuranceApp){
        logger.warn('Create request with undefined Insurance Form and Tenant combination',
            insuranceFormId,
            tenantId,
            logData,
        });
// 400 Bad Request - The specified Insurance Form is not defined, or not assigned to the specified Tenant, or not Active.
        return responseBuilder.BadRequest(res, [
            new ApiError(
                'ERR_INSURANCE_FORM_ID_INVALID',
                'The Insurance Form ID specified does not exist for the Tenant specified',
                 'X-TENANT-ID, X-INSURANCE-FORM-ID'
            },
        ]];
    }

    insuranceApp.insuranceAppId = uuidv4(); // generate an ID for the new record

    return insuranceApp;
};

const fetchProductForProductCode = async (
    corrId: string,
    productCode: string,
    tenantId: string.
    _req: MicroserviceRequest,
    logData: LogData = {}
): Promise<any> => {
    let productCategory = 'Trustage'; // default product category
    let productType = 'Life'; // default product type
    const productKey = 'APP-LIFE-PRODUCT-CODES'; // default product key
    let findProductCode = productCode; // default product code

    // DLI: see if product code has a "DLI-" prefix, and if so, strip it off
    if (productCode.startsWith('DLI-')){
        findProductCode = productCode.substring(4);
        productCategory = 'DLI';
        productType = 'Payment Guard Select';
    }


    // find the core product with an APP-LIFE-PRODUCT-CODES containing the productCode specified
    try {
        const coreProduct = await dlxProductMgmtApiclient.getCoreProductConfigForValue(
            corrId,
            productCategory.
            productType,
            productKey,
                // delimiter
            findProductCode, // searchValue
            tenantId,
            undefined, // no JWT
            logData
        };

        logger.debug('Successfully retrieved core product for productCode', {
            productCode,
            coreProductId: coreProduct?.coreProductId,
            coreProductName: coreProduct?.coreProductName,
              ..logData,
        });
        return coreProduct;
    catch(err){
        logger.warn('wARN - Cannot find Core Product', {
            productCode,
            errorCode:'ERR_CORE_PRODUCT_NOT_FOUND',
            error: err,
               logData,
        });
    }
    return undefined;
};

/* exported for testing only */
export const checkLockSensitiveFields = (
    corrId: string,
    requestValues: InsuranceAppDataValue[],
    appValues: Map<string, InsuranceAppDataValue>,
    logData: LogData = {}
): AppResult | undefined => {
    const dvMap = new Map(requestValues.map((dv) => [dv.fieldCode, dv]));

    if (insuranceAppUtils.isTrue(dataFieldInventory.CreditCardMaxAttempts, dvMap)) {
        logger.info('checkstatusSensitiveFields - credit card max attempts reached', {
            correlationId: corrId,
               .logData,
        });
const result = new AppResult(appResultCode.RC_MAX_BILL_VERIFY, 'Could not verify Card info');
        result.redirect = true;
        result.redirectUrl = appValues.get(dfi.StartAppUrlDeclineRedirect)?.value;
        return result;
    }

    return undefined;
};

/* exported for testing only */
export const getIPAddress = async (
    corrId: string,
    req: MicroserviceRequest
): Promise<{ ipAddress: string; encryptedIpAddress: string }> => {
    const addr = ipaddr.process(req.ip);
    let cleanIp: string = addr.toString();
    if (addr.kind()=== 'ipv6'){
        if ((addr as ipaddr.IPv6).isIPv4MappedAddress()) {
            cleanIp = (addr as ipaddr.IPv6).toIPv4Address().toString();
        }
        if (addr.range() === 'loopback'){
            cleanIp = '127.0.0.1'; // we're testing with localhost
        }
    }
    logger.debug('DEBUG - Found Ip', { correlationId: corrId, cleanIp });

const encryptedIpAddress = await dlxEncryptionApiclient.encryptIdInfo(corrId, cleanIp,undefined);
    logger.debug('Set Encrypted IP Address', {
        correlationId: corrId,
        encryptedIpAddr: encryptedIpAddress,
    });

    return {
        ipAddress: cleanIp,
        encryptedIpAddress,
    };
};

const logDiagnosticDetails = async (requestContext: RequestContext, navigationRequest?:NavigationRequest) => {
    const { corrId } = requestContext;
    const user = getuserFromJwt();
const insuranceAppId = requestContext.insuranceApp ? requestContext.insuranceApp.insuranceAppId : undefined;
const insuranceAppDataValues = requestContext.insuranceApp ? requestContext.insuranceApp.dataValues : undefined;

    logger.info('Navigation request', {
        corrId,
        user,
        insuranceAppId,
        insuranceAppDataValues,
        navigationRequest,
    });
};

const updateInsuranceAppSegments = (
    corrId: string,
    insuranceApp: InsuranceApplication,
    dataFieldsMap: Map<string, InsuranceAppDataValue>
] => {
    for (let i = 0; i < insuranceApp.segments.length; i++) {
        const segment = insuranceApp.segments[i];
        if (segment.segmentJsonobj?.fieldGroups) {
            // create a map of the fieldGroups in the segment and process each one
            segment.segmentJsonobj.fieldGroups.forEach((fieldGroup) => {
                // create a map of the dataFields in each fieldGroup, and process each one
                if (fieldGroup.dataFields != null) {
                    fieldGroup.dataFields.forEach((dataField) => {
                        const field = dataFieldsMap.get(dataField.fieldCode);
// we don't really need to do this, since data field map is "source of truth", but if we have a value for this dataField, set the value attribute in the segmentstructure to the value
                        if ((field?.value != null && field.value !== 'undefined') {
                            dataField.value = field.value;
                        } else {
                            dataField.value = '';
                        }
                    });
                }
            });
        else{
            logger.warn(
`insurance application segment${segment.sectionNumber},${segment.segmentNumber} not inflated, cannot fill with posted data`,
                {
                    correlationId: corrId,
                }
            };
        }
    }
};

const updateInsuranceAppData = async (
    requestContext: RequestContext,
    navigationRequest: NavigationRequest,
    currentSegment: InsuranceSegment,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    req: MicroserviceRequest,
    res: MicroserviceResponse
): Promise<boolean | MicroserviceResponse> => {
    const { corrId, insuranceApp } = requestContext;
    const originalDataFieldsMap = requestContext.originalDataFields;

    await insuranceAppControllerUtils.updateDataFieldValues(
        corrId,
        req.body?.dataValues ? req.body.dataValues : [],
        dataFieldsMap
    ];

    if (currentSegment && !insuranceApputils.isReviewSegment(currentSegment.segmentCode)) {
// determine if any data field value changes should trigger other changes, for example,changing the term length
        I/ should trigger setting a new APR, etc.
        const apiErrors = await dynamicFieldUpdater.updateIfChanged(
            requestContext,
            originalDataFieldsMap,
            dataFieldsMap
        };
        if (apiErrors.length > 0) {
            return responseBuilder.BadRequest(res, apiErrors);
        }
    }

    if (navigationRequest.mode !== MODE_SAVE) {
        // if we are NoT doing a finalizing change to the records,
        // skip applying updates to the insurance app record (specifically
        // the data values collections)
        return false;
    }

    // apply data value changes to the segment records
    updateInsuranceAppSegments(corrId, insuranceApp, dataFieldsMap);

    if(
        currentSegment?.SegmentCode === 'SEGMENT-HEALTH-QUESTIONS' Il
(currentSegment?.SegmentCode === 'SEGMENT-HEALTH-QUESTIONS-CONTINUED' && currentSegment?.segmentJsonobj)
    ) {
await dynamicTemplateUpdater.update(requestContext, currentSegment.segmentJsonobj, dataFieldsMap);
    }

    // set insurance application attributes from data fields (applicant names, ssN, etc)
    const prevSsnVal = insuranceApp.insuranceAppEncryptedssN;
await insuranceAppIdentityMapper.setInsuranceAppNamesAndssNFromDataValues(corrId, insuranceApp, dataFieldsMap, req);

    /l if the ssN token changed, send an event after the insurance app record is saved
    return prevSsnVal !== insuranceApp.insuranceAppEncryptedssN;
};

/* exported for testing only */
export const checkCasAppstatuses = (
    insuranceApp: InsuranceApplication,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    corrId: string,
    logData: LogData = {}
): AppResult | undefined => {
    let redirectResult;

    const appstatusLower = insuranceApp.externalAppstatus?.toLowerCase();
    const appSubstatusLower = insuranceApp.externalAppSubstatus?.toLowerCase();
    const researchstatusLower = insuranceApp.externalInsuredstatus?.toLowerCase();
    const underwritingstatusLower = insuranceApp.externalUnderwritingstatus?.toLowerCase();
    const applicantCertField = dataFieldsMap.get(dfi.ApplicantCertification);
    const prescriptionPermission = dataFieldsMap.get(dfi.prescriptionPermission);
const isAgentApp = dataFieldsMap.get(dfi.ApplicationExperience)?.value === AppExperience.AGENT_ASSISTED;
    const stoliKnockout =
        dataFieldsMap.get(dfi.StoliQuestion1)?.value === 'true' ll
        dataFieldsMap.get(dfi.StoliQuestion2)?.value === 'true' Il
        dataFieldsMap.get(dfi.StoliQuestion3)?.value === 'true';

    logger.debug('DEBUG - checkCasAppStatuses - App Status and Insured Status', {
        correlationId: corrId,
        appstatusLower,
        appSubstatusLower,
        researchstatusLower,
    });

    if (appstatusLower === 'declined' || appstatusLower === 'closed') {
// RC 100 - CAs returned Application Status of Declined or Closed, and CAS returned Application Sub-Status of ApplicantNotInsured, or OutsideAgeLimits,
//  or InvalidAgeForCoverageLimit, or AppInfoDecline, or HpiqDecline, or HpiqAndAppInfoDecline, or InvalidOwner
        redirectResult = new AppResult(appResultCode.RC_DECLINED, 'App Status Declined or
        redirectResult.redirect = true;
        redirectResult.redirectUrl = insuranceApputils.urlwithHttps(
            dataFieldsMap.get(dfi.StartAppUrlDeclineRedirect)?.value
        };
        insuranceApp.recordstate = 'Declined';

        if (appSubstatusLower === 'priorapplication') {
// RC 110 - CAS returned Application Status of Declined or Closed, and CAS returned Application Sub-Status of PriorApplication
            redirectResult.code = appResultCode.RC_PRIOR_DECLINED;
        }

        if (appSubstatusLower === 'invalidachorcreditcard'){
// RC 150 - CAs returned Application Status of Closed, and CAS returned Application Sub-Status of InvalidAchOrCreditCard
            redirectResult.code = appResultCode.RC_MAX_BILL_VERIFY;
        }

if (appSubstatusLower === 'suspectedfraud' || researchstatusLower ==='suspectedfraudbadactor'){
// RC 120 - CAs returned Application Status of Closed, and CAs returned Application Sub-Status of SuspectedFraud or Research (Insured) Status of SuspectedFraudBadActor
            redirectResult.code = appResultCode.RC_POTENTIAL_BAD_ACTOR;
        }

        if (researchstatusLower === 'suspectedfraudidentityverification') {
// RC 125 - CAS returned Application Status of Closed, and CAS returned Insured Status of SuspectedFraudIdentityVerification
            redirectResult.code = appResultCode.RC_POTENTIAL_BAD_ACTOR_ID_VERIFICATION;
        }
        insuranceApp.resultCode = redirectResult.code; // save resultCode in app record
    }
if (appSubstatusLower === 'coveragemaxedout' || researchstatusLower ==='maxcoveragereached'){
// RC 140 - CAs returned Application Sub-Status of CoverageMaxedout, or CAs returned Research ((Insured) Status of MaxCoverageReached
        redirectResult = new AppResult(appResultCode.RC_COVERAGE_MAX, 'Coverage Maxed Out');
        redirectResult.redirect = true;
        redirectResult.redirectUrl = insuranceAppUtils.urlwithHttps(
            dataFieldsMap.get(dfi.StartAppUrlDeclineRedirect)?.value
        };
        insuranceApp.recordstate = 'Declined';
        insuranceApp.resultCode = redirectResult.code; // save resultCode in app record
    }
    if(
        (appSubstatusLower === 'rxdecline' |l
            appSubstatusLower === 'rxandappinfodecline' ll
            underwritingStatusLower === 'declined') &&
        !isAgentApp
    ) {
// RC 200 - CAS returned Application Sub-Status of RxDecline or RxAndAppInfoDecline, orCAs returned Underwriting Status of Declined
        redirectResult = new AppResult(appResultCode.RC_RX_CHECK_FAIL, 'Rx Decline');
        redirectResult.redirect = true;
        redirectResult.redirectUrl = insuranceApputils.urlwithHttps(
            dataFieldsMap.get(dfi.StartAppUrlPrescriptionDecline)?.value
        };
        insuranceApp.recordstate = 'Declined';
        insuranceApp.resultCode = redirectResult.code; // save resultCode in app record
    }
    if ((undefined !== applicantCertField) {
        I/ RC 130 - User submitted the Review segment with "I am not the insured, .." selected.
        const val = applicantCertField.value?.toLowerCase();
        if (val === 'false'){
redirectResult = new AppResult(appResultCode.RC_NOT_THE_INSURED, 'Applicant not the insured');
            redirectResult.redirect = true;
            redirectResult.redirectUrl = insuranceAppUtils.urlwithHttps(
                dataFieldsMap.get(dfi.StartAppUrlDeclineRedirect)?.value
            };
            insuranceApp.recordstate = 'Halted';
            insuranceApp.resultCode = redirectResult.code; // save resultCode in app record
        }
    }
    if (undefined !== prescriptionPermission) {
// RC 135 - User submitted the Review segment without the "I give permission to check..." selected.
        const val = prescriptionPermission.value?.toLowerCase();
        if (val === 'false'){
redirectResult = new AppResult(appResultCode.RC_NO_RX_PERMISSION, 'No Rx Check permission granted');
            redirectResult.redirect = true;
            redirectResult.redirectUrl = insuranceAppUtils.urlwithHttps(
                dataFieldsMap.get(dfi.StartAppUrlDeclineRedirect)?.value
            };
            insuranceApp.recordstate = 'Halted';
            insuranceApp.resultCode = redirectResult.code; // save resultCode in app record
        }
    }
    if (stoliKnockout){
// RC 170 - User submitted the State Disclosure or Verify Details segment with yes selected on sTOLI question.
redirectResult = new AppResult(appResultCode.RC_STOLI_KNOCKOUT, 'Applicant not the insured');
        redirectResult.redirect = true;
        redirectResult.redirectUrl = insuranceAppUtils.urlwithHttps(
            dataFieldsMap.get(dfi.StartAppUrlDeclineRedirect)?.value
        };
        insuranceApp.recordstate = 'Halted';
        insuranceApp.resultCode = redirectResult.code; // save resultCode in app record
    }
// RC 175 - User submitted the State Disclosure segment with No selected on any state-specific disclosure consent.
    const stateDisclosureConsentFields = [
        { field: dfi.AdboDisclosureConsent, reason: 'ADBo disclosure consent denied' },
        { field: dfi.PaDisclosureConsent, reason: 'PA disclosure consent denied' ,
{ field: dfi.MeBuyersGuideDisclosureConsent, reason: 'ME buyers guide disclosure consent denied' },
        { field: dfi.BuyersGuideDisclosure, reason: 'Buyers guide disclosure consent denied' },
    ];
const deniedConsent = stateDisclosureConsentFields.find(({ field }) => dataFieldsMap.get(field)?.value === 'false');
    if (deniedConsent){
        redirectResult = new AppResult(appResultCode.RC_ADBO_KNOCKOUT, deniedConsent.reason);
        redirectResult.redirect = true;
        insuranceApp.recordstate = 'Halted';
        insuranceApp.resultCode = redirectResult.code; // save resultCode in app record
    }
    if (undefined !== redirectResult) {
        logger.info('Redirect Result', {
            correlationId: corrId,
            recordstate: insuranceApp.recordstate,
            redirectResult,
            appId: insuranceApp.insuranceAppId,
            casAppId: insuranceApp.externalAppId,
            appstatus: insuranceApp.externalAppstatus,
            appSubstatus: insuranceApp.externalAppSubstatus,
            researchstatus: insuranceApp.externalInsuredstatus,
            underwritingstatus: insuranceApp.externalUnderwritingstatus,
            billingstatus: insuranceApp.externalBillingstatus,
            applicantCert: dataFieldsMap.get(dfi.ApplicantCertification)?.value,
            prescriptionPermission: dataFieldsMap.get(dfi.prescriptionPermission)?.value,
                logData,
        });
    }
    return redirectResult;
};

/* exported for testing only */
export const saveInsuranceAppSegments = async (
    corrId: string,
    schema: string.
    insuranceApp: InsuranceApplication
): Promise<boolean | void> => {
    const segmentsToUpdate = insuranceApp.segments.filter((segment) => {
        const originalHash = segment.segmentHash;
        const { lastUpdated: _lastUpdated  = segment;
        delete segment.segmentHash;
        delete segment.lastUpdated;

        const updatedHash = hash(segment, { unorderedArrays: true, unorderedobjects: true });

        segment.segmentHash = originalHash;
        segment.lastUpdated = _lastUpdated;

        if (originalHash === updatedHash) {
logger.debug(`Segment ${segment.segmentCode} has not changed. Skipping database update.`,{
                corrId,
                insuranceAppId: insuranceApp ? insuranceApp.insuranceAppId : '',
            });
            I/ the contents of this segment record haven"t changed ... don't do a DB update
            return false;
        }

        segment.segmentHash = updatedHash;

        logger.debug(
`Save segment ${segment.sectionNumber},${segment.segmentNumber}, Code: ${segment.segmentCode}, visited: ${segment.visited}, completed: $segment.completed}`,
            { correlationId: corrId }
        };
// before saving, make sure any updated to values or attributes in Obj, are reflected in string version
        if (undefined !== segment.segmentJsonobj) {
            segment.sectionNumber = segment.segmentJsonobj.sectionNumber;
            segment.segmentNumber = segment.segmentJsonobj.segmentNumber;
            segment.completed = segment.segmentJsonobj.isComplete;
            segment.visited = segment.segmentJsonobj.visited;
            segment.segmentJSON = JSON.stringify(segment.segmentJsonObj);
        }

        return true;
    });

    try {
await insuranceSegmentRepo.updateInsuranceSegmentsAsync(corrId, schema, segmentsToUpdate);
    } catch (error){
        logger.error('ERRoR - NavigationController => Failed to update segment in DB', {
            corrId,
            error: error.message,
        });
    }
};

const saveUpdates = async (
    requestContext: RequestContext,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    _req: MicroserviceRequest,
    res: MicroserviceResponse
): Promise<boolean | MicroserviceResponse> => {
    const { corrId  = requestContext;
    const { insuranceApp } = requestContext;
    const { tenantId → = requestContext;
    const { tenantSchema: schema } = await dlxTenantApiclient.getTenant(corrId);
    const user = getuserFromJwt();
    const insuranceFormId = insuranceApp.insuranceForm.formId;
const insuranceFormName = `${insuranceApp.insuranceForm.formName}, $insuranceApp.insuranceForm.formVersion}`;

    // save the insurance application updates, if "saveMode" is not "none"
    const now = moment(new Date()).format('YYYY-MM-DDTHH:mm:ss.SSSZ');
    insuranceApp.lastUpdatedDate = now;

    if (APP_STATE_STARTED === insuranceApp.recordState) {
insuranceApp.recordState = APP_STATE_IN_PROGRESS; // making updates again, so set stateback to "In Progress"
    }

    // save updated segments
    await saveInsuranceAppSegments(corrId, schema, insuranceApp);

    // reattach data fields to insurance application
insuranceAppControllerUtils.reattachDataFieldsToInsuranceApplication(corrId, insuranceApp,dataFieldsMap);

const cnt = await insuranceAppRepo.updateInsuranceAppAsync(corrId, schema, insuranceApp,user, now);
    if (cnt !== 1){
        logger.error('ERRoR - saveUpdates: Cannot update Insurance Application', {
            correlationId: corrId,
            actorId: user,
            tenantId,
            schema,
            insuranceFormId,
            insuranceFormName,
            insuranceAppId: insuranceApp.insuranceAppId,
        });
        return responseBuilder.InternalServerError(res);
    }

    return true;
};

/* exported for testing only */
export const checkVoiceVendorAvailable = async (
    corrId: string,
    _res: MicroserviceResponse,
    logData: LogData = {}
): Promise<BannerNotification | undefined> => {
    const voiceVendorStatus = await ipaApiclient.getVoiceVendorStatus(corrId, logData);
    if (voiceVendorStatus.healthy){
        return undefined;
    }

    return {
        type: 'alert',
        title: 'The conference line is currently unavailable.',
        message:
'To proceed, please read the signature scripting to the customer. Dial [608-665-8251] using the conference feature to initiate the authorization to obtain health information.',
        dismissable: false,
    };
};

const authorizationSegmentHandling = async (
    requestContext: RequestContext,
    reg: MicroserviceRequest,
    res: MicroserviceResponse,
    corrId: string,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    insuranceApp: InsuranceApplication,
    logData: LogData = {}
): Promise<MicroserviceResponse  BannerNotification | undefined> => {
    try {
        // Check if the vendor status is available.
        const vendorAvailable = await checkVoiceVendorAvailable(corrId, res, logData);
        if (vendorAvailable !== undefined) {
            // Set access fields to "Unavailable" since vendor is down
            dataFieldsMap.set(
                dfi.VoiceSignatureAccessNumber,
                new InsuranceAppDataValue(dfi.VoiceSignatureAccessNumber, 'Unavailable')
            };
            dataFieldsMap.set(
                dfi.VoiceSignatureAccessCode,
                new InsuranceAppDataValue(dfi.VoiceSignatureAccessCode, 'Unavailable')
            };
            return vendorAvailable;
        }

        // Get or start the voice session
        const voiceSignatureId = dataFieldsMap.get(dfi.VoiceSignatureID)?.value;
        if (voiceSignatureId && voiceSignatureId.length > O) {
            await ipaApiclient.getVoiceSession(insuranceApp, dataFieldsMap, corrId, logData);
        else {
            await ipaApiclient.startVoiceSession(insuranceApp, dataFieldsMap, corrId, logData);
            const voiceSaveResult = await saveUpdates(requestContext, dataFieldsMap, req, res);
            if (isMicroserviceResponse(voiceSaveResult)) {
                return voiceSaveResult;
            }
        }
    } catch (voiceErr){
        logger.Warn('WARN - Voice status or session call failed for SEGMENT-AUTHORIZATION', {
            correlationId: corrId,
            error: voiceErr?.message,
               logData,
        });
        // Set access fields to "Unavailable" since voice session could not be established
        dataFieldsMap.set(
            dfi.VoicesignatureAccessNumber,
            new InsuranceAppDataValue(dfi.VoiceSignatureAccessNumber, 'Unavailable')
        };
        dataFieldsMap.set(
            dfi.VoiceSignatureAccessCode,
            new InsuranceAppDataValue(dfi.VoiceSignatureAccessCode, 'Unavailable')
        };
        return {
            type: 'alert',
            title: 'The conference line is currently unavailable.',
            message:
'To proceed, please read the signature scripting to the customer. Dial [608-665-8251j using the conference feature to initiate the authorization to obtain health information.',
            dismissable: false,
        };
    }

    return undefined;
};

const isAppstateTerminal = (recordstate: string | undefined): boolean => {
    const state = '${recordstate ?? ''}'.tolowerCase();
    if (state.length < 1) {
        return false;
    }

    return [APP_STATE_SUCCESS, APP_STATE_CANCELED,'expired','declined','halted','abandoned']
        .map((item) => item.toLowerCase())
        .includes(state);
};

const shouldBlockVoiceOverrideForState = (recordstate: string | undefined): boolean => {
    return isAppstateTerminal(recordstate);
};

const evaluateVoiceSignatureResumeDecision = (
    appExperience: AppExperience,
    redirectId: string | undefined,
    recordstateorInsuranceApp: string I InsuranceApplication | undefined,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    corrId: string,
    logData: LogData = {}
): VoiceSignatureResumeDecision => {
const forceOnAgentResume = (process.env.FORCE_VSIG_ON_AGENT_RESUME ?? 'true').toLowerCase()!== 'false';
    if (!forceOnAgentResume){
        return
            forceVoiceSegmentOnResume: false,
            regenerateVoiceSessionId: false,
            reason: 'Feature flag disabled: FORCE_VSIG_ON_AGENT_RESUME',
        };
    }

// Use the stored application experience from data fields (public routes always pass 'DTc'even for AA apps)
    const storedAppExperience = dataFieldsMap.get(dfi.ApplicationExperience)?.value;
    const actualAppExperience = storedAppExperience ?? appExperience;

    logger.debug('Voice Signature Resume Decision - ApplicationExperience check',
        correlationId: corrId,
        storedAppExperience,
        parameterAppExperience: appExperience,
        actualAppExperience,
        dataFieldsMapSize: dataFieldsMap.size,
        hasApplicationExperienceField: dataFieldsMap.has(dfi.ApplicationExperience),
    });

    if (actualAppExperience !== AppExperience.AGENT_ASSISTED) {
        return
            forceVoiceSegmentOnResume: false,
            regenerateVoiceSessionId: false,
reason: `DTc flow does not require voice signature override. appExperience=${actualAppExperience}`,
        };
    }

    // Check if there's an active voice signature session (regardless of redirectId).
    // Callback status is the source of truth for completed recordings in the AA flow,
    // with auth status as a fallback for older payloads.
    const callbackstatus = dataFieldsMap.get(dfi.voicesignatureCallbackstatus)?.value?.trim();
    const authstatus = dataFieldsMap.get(dfi.VoiceSignaturestatus)?.value?.trim();
    const voicesignaturestatus = callbackstatus || authstatus;
    const voiceSignatureId = dataFieldsMap.get(dfi.VoiceSignatureID)?.value?.trim();
    const hasActiveVoiceSession = !!voiceSignatureId; // Has an active session if ID exists

    logger.debug('Voice Signature Session Check', {
        correlationId: corrId,
        callbackStatus,
        authstatus,
        voicesignaturestatus,
        voiceSignatureId,
        hasActiveVoiceSession,
    });

    if (!redirectId){
        if ((hasActiveVoiceSession) {
            return
                forceVoiceSegmentonResume: true,
                regenerateVoiceSessionId: true,
reason: 'AA refresh with active voice signature session - force voice segment and regenerate session ID. status=s{voiceSignaturestatus || 'unknown'}',
            };
        }

        return +
            forceVoiceSegmentOnResume: false,
            regenerateVoiceSessionId: false,
            reason: 'not a resume navigation (redirectId missing) and no active voice signature
        };
    }

    const recordstate =
        typeof recordstateorInsuranceApp === 'string'
            ? recordstateOrInsuranceApp
            : recordstateOrInsuranceApp?.recordstate;
    const normalizedRecordstate = '${recordstate ?? ''}'.tolowerCase();
if (shouldBlockVoiceOverrideForState(recordstate) || normalizedRecordstate === APP_STATE_SUBMITTED.toLowerCase()){
        return
            forceVoiceSegmentonResume: false,
            regenerateVoiceSessionId: false,
            reason: `Application state is terminal. state=${recordstate}`,
        };
    }

    // If no prior voice session exists, the agent has not reached the v-sig page yet on this
// application - resume normally from where they left off rather than jumping ahead to v-sig.
    if (!hasActiveVoiceSession) {
        return {
            forceVoiceSegmentOnResume: false,
            regenerateVoiceSessionId: false,
reason: 'No prior voice signature session found - fresh application, normal navigation applies',
        };
    }

    const hasCompletedRecording =
        voiceSignatureStatus === VoiceSessionEventType.VoiceRecordingComplete Il
        voiceSignatureStatus === VoiceSessionEventType.DocumentSignaturesComplete;

    if (hasCompletedRecording){
        return {
            forceVoiceSegmentonResume: true,
            regenerateVoiceSessionId: true,
reason: `AA resume - starting new voice recording. prior status=${voicesignaturestatus}`,
        };
    }

logger.info('Voice signature resume decision: regenerate voice session for incomplete priorrecording',{
        correlationId: corrId,
        redirectId,
        voicesignaturestatus,
          .logData,
    });

    return {
        forceVoiceSegmentOnResume: true,
        regenerateVoiceSessionId: true,
reason: 'AA resume with incomplete prior recording. status=s{voicesignaturestatus ll'empty/pending'}',
    };
};

const findVoiceSignatureSegment = (
    insuranceApp: InsuranceApplication,
    corrId: string,
    logData: LogData = {}
): InsuranceSegmentJsonobj | null => {
    const voiceSegment = insuranceApp.segments?.find((segment) => {
        const explicitCode = segment.segmentCode || segment.segmentJsonobj?.segmentCode;
        if (explicitCode === 'SEGMENT-VOICE-SIGNATURE' I explicitCode === 'SEGMENT-
            return true;
        }

        if (!segment.segmentJSON) {
            return false;
        }

        try {
            const parsedSegment = JSON.parse(segment.segmentJSON);
            const parsedCode = parsedSegment?.segmentCode;
return parsedCode === 'SEGMENT-VOICE-SIGNATURE' | parsedCode === 'SEGMENT-AUTHORIZATION';
        } catch
            return false;
        }
    });

    if (!voiceSegment){
        logger.warn('Voice signature segment not found for resume override', {
            correlationId: corrId,
            insuranceAppId: insuranceApp.insuranceAppId,
              .logData,
        });
        return null;
    }

    if (voiceSegment.segmentJsonobj) {
        return voiceSegment.segmentJsonobj as InsuranceSegmentJsonobj;
    }

    if (voiceSegment.segmentJSON) {
        try {
            return JSON.parse(voiceSegment.segmentJSON) as InsuranceSegmentJsonObj;
        } catch
            return null;
        }
    }

    return voiceSegment as unknown as InsuranceSegmentJsonobj;
};

const isVoiceSegmentReachable = (
    insuranceApp: InsuranceApplication,
    corrId: string,
    logData: LogData = {}
): boolean => {
    return findVoiceSignatureSegment(insuranceApp, corrId, logData) !== null;
};

const shouldApplyVoiceSignatureOverride = (
    decision: VoiceSignatureResumeDecision | null | undefined,
    recordstate: string | undefined,
    insuranceApp: InsuranceApplication,
    corrId: string,
    logData: LogData = {}
): boolean => {
    if(!decision){
        return false;
    }
    if (!decision.forceVoiceSegmentonResume)
        return false;
    }
    if (shouldBlockVoiceOverrideForState(recordstate)) {
        logger.info('skipping voice signature override for terminal app state', {
            correlationId: corrId,
            recordstate,
            reason: decision.reason,
               logData,
        });
        return false;
    }
    if (!isVoiceSegmentReachable(insuranceApp, corrId, logData)) {
        return false;
    }
    return true;
};

const overridewithVoiceSignatureSegment = (
    navigatorResponse: SegmentNavigatorResponse,
    voiceSignatureSegment: InsuranceSegmentJsonObj,
    corrId: string,
    logData: LogData = {}
): boolean => {
    navigatorResponse.nextSegment = voiceSignatureSegment;
    logger.info('overriding next segment with voice signature segment for AA resume', {
        correlationId: corrId,
        segmentCode: voiceSignatureSegment.segmentCode,
        sectionNumber: voiceSignatureSegment.sectionNumber,
        segmentNumber: voiceSignatureSegment.segmentNumber,
           logData,
    });
    return true;
};

const handleVoiceSessionForOverride = async (
    regenerateVoiceSessionId: boolean,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    insuranceApp: InsuranceApplication,
    requestContext: RequestContext,
    corrId: string,
    logData: LogData,
    options?: { req?: MicroserviceRequest; res?: MicroserviceResponse }
   Promise<MicroserviceResponse | undefined> => {
    if (!regenerateVoiceSessionId) {
        return undefined;
    }

    try
        await ipaApiclient.startVoiceSession(insuranceApp, dataFieldsMap, corrId, logData);

        // A resumed application must capture a fresh recording for the new session.
        // Clear prior completion markers so Save and Continue is blocked until re-recorded.
        dataFieldsMap.set(
            dfi.voicesignatureCallbackstatus,
            new InsuranceAppDataValue(dfi.voicesignatureCallbackstatus, undefined)
        };
dataFieldsMap.set(dfi.VoiceSignatureStatus, new InsuranceAppDataValue(dfi.VoiceSignatureStatus, undefined));

        // Clear all completed segments after the auth section so user must re-fill them
        // after recording the voice signature again
        if (insuranceApp.segments && insuranceApp.segments.length > 0) {
            await insuranceAppService.clearSegmentsAfterAuthSection(
                requestContext,
                insuranceApp,
                insuranceApp.segments,
                corrId,
                logData
            };
        }

        if (options?.req && options?.res) {
const saveResult = await saveUpdates(requestContext, dataFieldsMap, options.req, options.res);
            if (isMicroserviceResponse(saveResult)) {
                return saveResult;
            }
        }
    } catch (voiceErr){
        logger.warn('wARN - Failed to regenerate voice session for resume override', {
            correlationId: corrId,
            error: voiceErr?.message,
              .logData,
        });

        if (options?.res) {
const appResult = new AppResult(appResultCode.RC_VOICE_SIGNATURE_UNAVAILABLE, 'Recording service outage');
            appResult.setBanner(
                bannerType.ERROR,
                false,
                'Recording service outage',
'Due to a voice recording system outage, application submissions are temporarily disabled. Please exit the application and try again later.'
            };
            return responseBuilderwithAppResult.BadRequest(
                options.res,
                [new ApiError('ERR_SERVICE_UNAVAILABLE', 'Recording service outage')],
                appResult
            };
        }
    }

    return undefined;
};

const VOICE_SESSION_FAILURE_SUBSTATUSES = new Set([
    'FAILED',
    'FAILURE',
    'ERROR',
    'CANCELLED',
    'CANCELED',
    'EXPIRED',
    'TIMEOUT',
]};

const isVoiceSessionRecordingComplete = (voiceSessionstatus: string, voiceSessionSubstatus:string): boolean => {
    const normalizedstatus = `${voiceSessionstatus ?? ''}'.trim().toUpperCase();
    const normalizedsubstatus = '${voiceSessionsubstatus ?? '}'.trim().toUpperCase();
const isCompletedStatus = normalizedStatus === 'cOMPLETED' l normalizedStatus ==='COMPLETE';

    if(!isCompletedStatus){
        return false;
    }

    return !VOICE_SESSION_FAILURE_SUBSTATUSES.has(normalizedSubstatus);
};

const queryVoiceSessionwithRetry = async (
    insuranceApp: InsuranceApplication,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    voiceSignatureId: string,
    corrId: string,
    opName: string.
    logData: LogData
): Promise<string | undefined> => {
const maxRetries = 4; // Increased to allow more time for Twilio callback processing (total~12 seconds)
    let retryCount = o;
    let voiceSessionsuccess = false;

    // eslint-disable-next-line no-await-in-loop
    while (retryCount <= maxRetries && !voiceSessionsuccess)
        try {
logger.info('INFo - ${opName} - Querying voice session API (attempt ${retryCount +
                   .logData,
                insuranceAppId: insuranceApp.insuranceAppId,
                voiceSignatureId,
                retryCount,
            });

            // eslint-disable-next-line no-await-in-loop
            const voiceSessionResp: any = await ipaApiclient.getVoiceSession(
                insuranceApp,
                dataFieldsMap,
                corrId,
                logData
            };
            const voiceSessionPayload = voiceSessionResp?.payload ?? voiceSessionResp;
            const voiceSessionstatus = '${voiceSessionPayload?.status ?? ''}'.toUpperCase():
const voiceSessionSubstatus = '${voiceSessionPayload?.substatus ?? ''}'.toupperCase();
            const resolvedVoiceSessionId = '${voiceSessionPayload?.id ?? ''}'.trim();

            logger.info(`INFo - ${opName} - Voice session API response received`, {
                   .logData,
                insuranceAppId: insuranceApp.insuranceAppId,
                voiceSignatureId,
                resolvedVoiceSessionId,
                voiceSessionstatus,
                voiceSessionSubstatus,
                retryCount,
            });

            if (isVoiceSessionRecordingComplete(voiceSessionstatus, voiceSessionSubstatus)) {
logger.info(`INFo - ${opName} - Voice recording confirmed complete via API query`,{
                       .logData,
                    insuranceAppId: insuranceApp.insuranceAppId,
                    voiceSignatureId,
                    resolvedVoiceSessionId,
                    voiceSessionstatus,
                    voiceSessionSubstatus,
                    retryCount,
                });
                return VoiceSessionEventType.VoiceRecordingComplete;
            }

            // If status is INPROGREsS, retry to wait for completion callback
            if (voiceSessionStatus === 'INPROGRESS' && retryCount < maxRetries) {
logger.info(`INFo - ${opName} - Voice recording still in progress, retrying...`,{
                      .logData,
                    insuranceAppId: insuranceApp.insuranceAppId,
                    voiceSignatureId,
                    voiceSessionstatus,
                    voiceSessionSubstatus,
                    retryCount,
                    nextRetryIn: 3000,
                });
                retryCount++;
                // Wait 3 seconds before retrying to give Twilio time to send callback
                // eslint-disable-next-line no-await-in-loop, no-promise-executor-return
                await new Promise((resolve) => {
                    setTimeout(resolve, 3000);
                });
            }else {
logger.info(`INFo - ${opName} - Voice recording status: ${voiceSessionstatus l`UNKNOWN'}'{
                       .logData,
                    insuranceAppId: insuranceApp.insuranceAppId,
                    voiceSignatureId,
                    voiceSessionstatus,
                    voiceSessionSubstatus,
                    retryCount,
                });
                voiceSessionsuccess = true; // Got a response, stop retrying
            }
         catch (voiceSessionErr) {
            retryCount++;
logger.warn(`wARN - ${opName} - Failed to get voice session (attempt${retryCount})`,{
                  ..logData,
                insuranceAppId: insuranceApp.insuranceAppId,
                voiceSignatureId,
                error: voiceSessionErr?.message,
                retryCount,
                willRetry: retryCount <= maxRetries,
            });

            // Wait 3 seconds before retrying
            if (retryCount <= maxRetries) {
                // eslint-disable-next-line no-await-in-loop, no-promise-executor-return
                await new Promise((resolve) => {
                    setTimeout(resolve, 3000);
                });
            }
        }
    }
    return undefined;
};

/* exported for testing only */
export const authorizationSegmentSubmitHandling = async (
    corrId: string,
    res: MicroserviceResponse,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    insuranceApp: InsuranceApplication,
    opName: string.
    logData: LogData = {}
): Promise<BannerNotification  MicroserviceResponse | undefined> => {
    try {
        const vendorAvailable = await checkVoiceVendorAvailable(corrId, res, logData);
        if (vendorAvailable !== undefined) {
            // Vendor is down - allow submission without voice signature
            return vendorAvailable;
        }
    } catch(voiceErr){
logger.warn('WARN - Voice vendor status check failed during submit for SEGMENT-AUTHORIZATION',{
            correlationId: corrId,
            error: voiceErr?.message,
               .logData,
        });
        return {
            type: 'alert',
            title: 'The conference line is currently unavailable.',
            message:
'To proceed, please read the signature scripting to the customer. Dial [608-665-8251j using the conference feature to initiate the authorization to obtain health information.',
            dismissable: false,
        };
    }

let voicesignatureCallbackstatus ='${dataFieldsMap.get(dfi.VoiceSignatureCallbackstatus)?.value ?? '}'.trim();
const voicesignatureAuthstatus = `${dataFieldsMap.get(dfi.VoiceSignatureStatus)?.value ?? ''}.trim();

    logger.debug('Initial voice signature status check on submit', {
          ..logData,
        insuranceAppId: insuranceApp.insuranceAppId,
        voicesignatureCallbackstatus,
        voicesignatureAuthstatus,
        dataFieldsMapHasCallbackStatus: dataFieldsMap.has(dfi.voicesignatureCallbackstatus),
        dataFieldsMapHasAuthstatus: dataFieldsMap.has(dfi.VoiceSignatureStatus),
    });

    // Check both callback status and auth status for completion
    const hasCompletedRecording =
        voicesignatureCallbackstatus === VoiceSessionEventType.VoiceRecordingComplete ll
        voicesignatureCallbackstatus === VoiceSessionEventType.DocumentSignaturesComplete ll
        voicesignatureAuthstatus === VoiceSessionEventType.VoiceRecordingComplete ll
        voicesignatureAuthstatus === VoiceSessionEventType.DocumentSignaturesComplete;

    if (!hasCompletedRecording){
// The posted Authorization payload can contain empty voice fields and temporarily overwrite
// the current map value. Recover from persisted app data to avoid false negatives on submit.
        const persistedVoicesignatureId = (() => {
            try {
const persistedValues: Array<{ fieldCode?: string; value?: unknown }> = JSON.parse(
                    insuranceApp.insuranceAppDataValues ?? '[]'
                };
const persistedMatch = persistedValues.find((item) => item?.fieldCode === dfi.VoiceSignatureID);
                const value = persistedMatch?.value;
                return typeof value === 'string' ? value.trim() : '';
            } catch {
                return ';
            }
        }][];

        const voiceSignatureId =
'${dataFieldsMap.get(dfi.VoiceSignatureID)?.value ?? '}'.trim() || persistedVoiceSignatureId;

        if (voiceSignatureId.length > 0) {
            logger.info('Voice recording not yet marked complete, querying voice session API', {
                   .logData,
                insuranceAppId: insuranceApp.insuranceAppId,
                voiceSignatureId,
                currentCallbackstatus: voicesignatureCallbackstatus,
            });

            const completionstatus = await queryVoiceSessionwithRetry(
                insuranceApp,
                dataFieldsMap,
                voiceSignatureId,
                corrId,
                opName,
                logData
            };

            logger.info('Voice session query result', {
                   .logData,
                insuranceAppId: insuranceApp.insuranceAppId,
                voiceSignatureId,
                completionStatus: completionStatus l 'UNDEFINED',
            });

            if (completionstatus){
                dataFieldsMap.set(
                    dfi.voicesignatureCallbackstatus,
new InsuranceAppDataValue(dfi.voicesignatureCallbackstatus, completionstatus)
                };
                voicesignatureCallbackstatus = completionstatus;
            f else{
                logger.warn('Voice session API returned no completion status', {
                      ..logData,
                    insuranceAppId: insuranceApp.insuranceAppId,
                    voiceSignatureId,
                });
            }
        } else {
            logger.warn('No voicesignatureId found to query for completion status', {
                  .logData,
                insuranceAppId: insuranceApp.insuranceAppId,
            });
        }
    }

    if (!voicesignatureCallbackstatus || voicesignatureCallbackstatus.length === 0) {
        const appExperience = dataFieldsMap.get(dfi.ApplicationExperience)?.value ?? '';
const voiceSignatureId = '${dataFieldsMap.get(dfi.VoiceSignatureID)?.value ?? ''}'.trim();

        logger.warn(
`wARN - ${opName} - VoiceSignatureCallbackstatus undefined or empty, cannot proceed with authorization segment`,
            {
                   .logData,
                insuranceAppId: insuranceApp.insuranceAppId,
                voiceSignatureId,
                appExperience,
                dataFieldsMapSize: dataFieldsMap.size,
                hasCallbackstatusInMap: dataFieldsMap.has(dfi.voicesignatureCallbackstatus),
                hasAuthstatusInMap: dataFieldsMap.has(dfi.VoiceSignatureStatus),
            }
        };
        const appResult = new AppResult(
            appResultCode.RC_VOICE_RECORDING_NOT_FOUND,
            'Recording callback status not found'
        };
        appResult.setBanner(
            bannerType.ERROR,
            false,
            'Action required: start voice recording',
'The application cannot be continued because a voice recording was not detected. If you have already called the access number, please ensure you have entered the access codenumber.'
        };
        return responseBuilderwithAppResult.BadRequest(
            res,
            [new ApiError('ERR_SERVICE_UNAVAILABLE', 'Recording callback status not found')],
            appResult
        };
    }

    return undefined;
};

export const applyHealthQuestionsReadonlyLock = (
    segment: any.
    insuranceApp: InsuranceApplication,
    dataFieldsMap: Map<string, InsuranceAppDataValue>
): void => {
const isTAwLProduct = productMatchesType(insuranceApp, productTypes.Life, productSubtypes.whole);
const isAgentApp = dataFieldsMap.get(dfi.ApplicationExperience)?.value === AppExperience.AGENT_ASSISTED;
    if (!isTAwLProduct ll!isAgentApp) {
        return;
    }

    Il Lock a health questions segment if it has previously been answered by the user.
// We detect this by checking whether any FIELD-HEALTH-QUESTION-* field has a persistedanswer value.
    // This check is per-segment: SEGMENT-HEALTH-QUESTIONS-CONTINUED is only locked after the
// user has actually answered its own questions, so it stays editable the first time through.
// The submit/continue button is intentionally left enabled so the user can navigate forward.
const healthSegmentCodes = ['SEGMENT-HEALTH-QUESTIONS', 'SEGMENT-HEALTH-QUESTIONS-CONTINUED'];
    if (!healthSegmentCodes.includes(segment?.segmentCode)) {
        return;
    }

    const hasAnsweredQuestions = segment?.fieldGroups?.some((fg: any) =>
        fg?.dataFields?.some(
            (df: any) =>
'${df?.fieldCode ?? ''}'.startsWith('FIELD-HEALTH-QUESTION-') && '${df?.Value?? '}'.trim().length > 0
        }
    ];

    if (!hasAnsweredQuestions){
        return;
    }

    segment.readonly = true;
    segment.fieldGroups?.forEach((fieldGroup: any) => {
        fieldGroup?.dataFields?.forEach((dataField: any) => {
            if ((!'${dataField?.fieldCode ?? *'}'.startsWith('FIELD-SUBMIT-HEALTH-QUESTIONS')) {
                dataField.disabled = true;
            }
        });
    });
};

const buildResponseFromInsuranceApp = async (
    requestContext: RequestContext,
    navigationResponse: SegmentNavigatorResponse,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    underwritingstatusChanged: boolean = false
): Promise<AppNavigationResponse> => {
    const { corrId } = requestContext;
    const { insuranceApp  = requestContext;
    const { nextSegment  = navigationResponse;

    logger.debug('Build Response', { correlationId: corrId );

    const resp = new AppNavigationResponse();
    resp.insuranceAppId = insuranceApp.insuranceAppId;
    resp.consumerId = insuranceApp.consumerId;
    resp.memberNumber = insuranceApp.memberNumber;
    resp.coreProduct = insuranceApp.coreProduct;
    resp.insuranceForm = insuranceApp.insuranceForm;
    resp.recordstate = insuranceApp.recordstate;
    resp.insuranceAppVersion = insuranceApp.insuranceAppVersion;
resp.complete = insuranceApp.complete || insuranceApputils.isReviewSegment(nextSegment.segmentCode);
    resp.submittedDate = insuranceApp.submittedDate;
    resp.createdDate = insuranceApp.createdDate;
    resp.encryptedLastFourssN = insuranceApp.insuranceAppEncryptedLastFourssN;
    resp.lastUpdated = insuranceApp.lastUpdatedDate;

    resp.forwardEnabled = navigationResponse.forwardEnabled;
    resp.backEnabled = navigationResponse.backEnabled;
    resp.segment = nextSegment;

    if (insuranceApp.Progress) {
        resp.Progress = insuranceApp.Progress;
    else {
        try {
            resp.Progress = JSON.parse(insuranceApp.progressJsoN);
            insuranceApp.Progress = resp.Progress;
        } catch (err){
            logger.error(
'ERROR - buildResponseFromInsuranceApp failed to parse progressJSON: $err?.message ? err.message : err}',
                {
                    correlationId: corrId,
                    insuranceAppId: insuranceApp.insuranceAppId,
                    progressJsoN: insuranceApp.progressJsoN,
                    errorCode: 'ERR_BUILD_RESPONSE_PARSE_FAILED',
                    error: err,
                }
            };
        }
    }

    resp.Progress.currentSection = nextSegment.sectionNumber;
    resp.Progress.currentSegment = nextSegment.segmentNumber;
    resp.Progress.currentSegmentCode = nextSegment.segmentCode;
    resp.Progress.currentProgItemCode = nextSegment.progressItemCode;

    // hide the read-only current segment values from the client apps
    delete resp.Progress.readonlyCurrentSection;
    delete resp.Progress.readonlyCurrentSegment;
    delete resp.Progress.readonlyCurrentSegmentCode;
    delete resp.Progress.readonlyCurrentProgItemCode;

    nextSegment.hidden = false; // make sure active/current segment is not identified as hidden
    nextSegment.visited = true; // make sure active/current segment is identified as visited

    await insuranceAppUtils.setExpositionForSegment(
        corrId,
        nextSegment,
        new SimpleMap(dataFieldsMap),
        requestContext.tenantId
    ];
    insuranceApputils.setDataFieldsInResponseSegment(corrId, nextSegment, dataFieldsMap);

    delete nextSegment.progressTo; // don't include "progressTo" in what we send to CDx

    insuranceApputils.filterDisplayProgressItems(resp.Progress, dataFieldsMap);

    await dynamicTemplateUpdater.update(requestContext, resp.segment, dataFieldsMap);

const isTAwLProduct = productMatchesType(requestContext.insuranceApp, productTypes.Life,productSubtypes.Whole);
const isAgentApp = dataFieldsMap.get(dfi.ApplicationExperience)?.value === AppExperience.AGENT_ASSISTED;
    if (isTAwLProduct && isAgentApp){
applyHealthQuestionsReadonlyLock(resp.segment, requestContext.insuranceApp, dataFieldsMap);
    }

    // append External Application information to all responses
    insuranceAppControllerUtils.addExternalAppInfo(
        corrId,
        resp,
        dataFieldsMap,
        insuranceApp,
        underwritingstatusChanged
    ];
    insuranceAppControllerUtils.addExternalAppBanners(resp, dataFieldsMap, insuranceApp);
    insuranceAppControllerUtils.addGoogleAnalyticsData(corrId, resp, dataFieldsMap,
    resp.sessionId = insuranceApp.sessionToken;

    return resp;
};

// Test-only export to directly validate response-building behavior without
// invoking full controller/orchestrator flows.
export const testOnlyBuildResponseFromInsuranceApp = buildResponseFromInsuranceApp;

/**
* The first section/segment number fields should really be set in the form template"s
* Progress JSON. This function should ultimately be removed and a validator should be created
* to enforce this in the automation tool
*/
const setFirstSectionAndSegmentNumbers = (respBody: AppNavigationResponse): void => {
    const p = respBody.Progress as Progress;

    if (!p.progressItemlist || p.progressItemList.length === 0) {
        return;
    }

    p.progressItemList[o].sectionNumber = 1;
    p.progressItemList[o].segmentNumber = 1;
};

export const getInsuranceAppFromRepo = async (
    res: MicroserviceResponse,
    corrId: string,
    insuranceAppId: string,
    isUpdate: boolean,
    logData: Record<string, unknown> = {},
    overRideCheck: boolean | undefined = undefined,
    redirectId: string | undefined = undefined
): Promise<InsuranceApplication | MicroserviceResponse> => {
    const user = getuserFromJwt();
    const { id: tenantId, tenantSchema: schema } = await dlxTenantApiclient.getTenant(corrId);

    if (undefined === tenantId || tenantId === null) {
        logger.warn('Forbidden: Missing X-TENANT-ID header', {
            correlationId: corrId,
            actorId: user,
            tenantId,
            schema,
        });
        return responseBuilder.Forbidden(res, [
            new ApiError(
                'ERR_TENANT_ID_REQUIRED',
                'X-TENANT-ID header with valid tenant ID is required',
                'X-TENANT-ID'
            },
        ]];
    }

I/ if Insurance App does not exist for the specified consumer, in the tenant in the JwT,return 404
    let insuranceApp: InsuranceApplication;
    if (redirectId){
        insuranceApp = await insuranceAppRepo.getInsuranceAppInfoFromRedirectAsync(
            corrId,
            schema,
            redirectId,
            tenantId
        };
    }else {
        insuranceApp = await insuranceAppRepo.getConsumerInsuranceAppAsync(
            corrId,
            schema,
            insuranceAppId,
            tenantId,
            logData
        };
    }

    if (undefined === insuranceApp) {
        logger.warn('getInsuranceAppFromRepo - unable to retrieve insurance app', {
            corrId,
            insuranceAppId,
               .logData,
        });
// 404 Not Found - The specified Insurance Application is not defined, or not assignedto the specified Tenant.
        return responseBuilder.NotFound(res);
    }

    // if we got here from a redirect URL, read the Insurance App ID
    if (!insuranceAppId){
        insuranceAppId = insuranceApp.insuranceAppId;
    }

    const insuranceFormId = insuranceApp.insuranceForm.formId;
const insuranceFormName = `${insuranceApp.insuranceForm.formName}, ${insuranceApp.insuranceForm.formVersion}`;
logger.debug(`Insurance App ${insuranceApp.insuranceAppId} found in state${insuranceApp.recordstate}`,{
        correlationId: corrId,
        actorId: user,
        tenantId,
        schema,
        insuranceFormId: insuranceApp.insuranceForm.formId,
insuranceFormName: `${insuranceApp.insuranceForm.formName}, $insuranceApp.insuranceForm.formVersion}`,
        insuranceAppId: insuranceApp.insuranceAppId,
    });

    // if Insurance App is not in "In Progress" and not "Idle" state, return 400, cannot edit
    // add over ride check
    if(
        isUpdate &&
        isConsumerRole()&&
        APP_STATE_IN_PROGRESS !== insuranceApp.recordState &&
        APP_STATE_STARTED !== insuranceApp.recordState &&
        !overRideCheck
    ) {
        logger.warn(
`wARN - getInsuranceAppFromRepo - Cannot update Insurance Application${insuranceAppId}, state:${insuranceApp.recordstate}`,
            {
                correlationId: corrId,
                actorId: user,
                tenantId,
                schema,
                insuranceFormId,
                insuranceFormName,
                insuranceAppId: insuranceApp.insuranceAppId,
                   logData,
            }
        };
// // 400 Bad Request - The specified Insurance Application is not in the "In Progress"or "Idle" state.
        // return responseBuilder.BadRequest(res, [
             new ApiError(
               "ERR_INSURANCE_APP_NOT_EDITABLE",
I/ `The Insurance Application specified cannot be edited. Insurance State: "${insuranceApp.recordstate}"`,
               "insuranceAppId"
        // ],
        // ]};
// 404 Not Found - The specified Insurance Application is not in the "In Progress" or"Idle" state.
        return responseBuilder.NotFound(res);
    }

    // read the insurance application's segments from the database
insuranceApp.segments = await insuranceSegmentRepo.getSegmentsForInsuranceAsync(corrId,schema, insuranceAppId);

    insuranceAppControllerUtils.inflateProgress(corrId, insuranceApp);

    return insuranceApp;
};

export const validateSessionAuthentication = (
    appExperience: AppExperience,
    insuranceApp: InsuranceApplication,
    logData: LogData,
    opName: string.
    res: MicroserviceResponse,
    validateSession = true // default to true, if not provided
): MicroserviceResponse | undefined => {
    // if DTC experience,
    if (appExperience === AppExperience.DIRECT_TO_CONSUMER) {
        if (validateSession){
            // make sure session ID in header matches session ID on application record,
            // otherwise return 404 to avoid leaking existence of application record
            if ((logData.sessionId as string)?.localeCompare(insuranceApp.sessionToken) !== O) {
                logger.warn(`wARN - ${opName}, Invalid Session ID for application`, {
                    appSessionId: insuranceApp.sessionToken,
                       .logData,
                });
                return responseBuilder.NotFound(res);
            }
        }
    else {
// for AA experience, check no session required for application (agents cannot update DTC applications)
        // eslint-disable-next-line no-lonely-if
        if ((insuranceApp.sessionToken) {
logger.warn(`wARN - ${opName}, Agent attempt to access DTC application with a Session ID`,{
                appSessionId: insuranceApp.sessionToken,
                   .logData,
            });
            return responseBuilder.Forbidden(res, [
new ApiError('ERR_NOT_AUTHORIZED', 'Consumer initiated application cannot be accessed by agents'),
            ]];
        }
    }
    logger.info('Authenticated access to application', { ...logData );
    // getting here means authentication checks have passed, allow request to continue!
    return undefined;
};

export const validateAgentorganizationAuthorization = (
    appExperience: AppExperience,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    logData: LogData,
    opName: string.
    res: MicroserviceResponse
): MicroserviceResponse | undefined => {
// if Agent-Assisted experience, check dfi.StartAppPartnerContractNumber in applicationmatches org contract number of agent
    if (appExperience === AppExperience.AGENT_ASSISTED) {
const partnerContractNumber = dataFieldsMap.get(dfi.StartAppPartnerContractNumber)?.value;
        if (partnerContractNumber !== logData.orgContractNumber) {
            logger.warn(
`wARN - ${opName}, Agent attempt to access application with mismatching partner contract number`,
                {
                    applicationPartnerContractNumber: partnerContractNumber,
                       .logData,
                }
            };
            return responseBuilder.Forbidden(res, [
                new ApiError(
                     'ERR_NOT_AUTHORIZED',
'Agent cannot access application that does not match their organization contract number'
                },
            ]];
        }
    }
    return undefined;
};

export const validateAgentLicenseAuthorization = async (
    appExperience: AppExperience,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    logData: LogData,
    opName: string.
    res: MicroserviceResponse
): Promise<MicroserviceResponse | undefined> => {
// For Agent-Assisted experience, validate the license of the current agent trying to access the application
    // if it differs from the agent that started the application
    if (appExperience === AppExperience.AGENT_ASSISTED) {
        const startingAgentId = dataFieldsMap.get(dfi.StartAppAgentId)?.value;
        const currentAgentId = logData.agentId as string;
        const productCode = dataFieldsMap.get(dfi.LifeInsuranceProductCode)?.value;
        const state = dataFieldsMap.get(dfi.ApplicantMailingAddressState)?.value;
        if (currentAgentId !== startingAgentId) {
            const agentLicense: AgentLicense = await agentService.validateAgentLicense(
                currentAgentId,
                state,
                productCode,
                logData
            };
               (!agentLicense?.validLicense) {
logger.warn(`wARN - ${opName}, Agent attempt to access application with invalid license`,{
                    state,
                    productCode,
                    currentAgentId,
                    startingAgentId,
                       .logData,
                });
                return responseBuilder.Forbidden(res, [
new ApiError('ERR_NOT_AUTHORIZED', 'Agent cannot access application with invalid license'),
                ]};
            }
        }
    }
    return undefined;
};

/**
* This method is used by both the Direct-To-Consumer and Agent-Assisted
* experiences to create a new insurance application with the necessary segments
* and data to then be completed by the user (consumer or agent). DTC
* applications will have a session token generated for them to track the user
  * session but AA applications will not.
   @param req
   @param res
   @param appExperience
   @param opName
   @param logData
*/
export const createInsuranceApp = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse,
    appExperience: AppExperience, // "DTc" or "AA"
    opName: string.
    logData: LogData
): Promise<MicroserviceResponse> => {
    // eslint-disable-next-line no-underscore-dangle
    const showFID = req.query._fid as string;
    const corrId = logData.correlationId as string;
    const tenantId = logData.tenantId as string;
    const schema = logData.schema as string;

    // get the info for the tenant, or Trustage if no Tenant ID specified
    try {
// find a FIcus core product configured to start applications with the Life ProductCodespecified
        const productCode = req.body?.productCode;
        if (undefined === productCode) {
logger.warn(`${opName} - missing or invalid productCode`, { correlationId: corrId, productCode );
            return responseBuilder.BadRequest(res, [
                new ApiError('INVALID_PRODUCT_CODE', 'Missing or Invalid productCode.'),
            ]];
        }

// find a FIcus core product configured to start applications with the Life ProductCodespecified
        const coreProduct = await fetchProductForProductCode(corrId, productCode, tenantId,
        if (undefined === coreProduct) {
logger.warn(`${opName} - core product not found`, { correlationId: corrId, productCode );
            return responseBuilder.BadRequest(res, [
                new ApiError('UNAVAILABLE_PRODUCT_CODE', 'No product defined for productCode.'),
            ]];
        }

        // find the Form ID of the active form for the FIcus core product
// const insuranceFormId = await insuranceAppRepo.getFormIdForCoreProduct(corrId, schema, coreProduct.id, tenantId, logData);
        const formTemplateType = `DIX-${appExperience}`;
        const insuranceFormId = await dlxAppFormMgmtApiclient.getFormIdForProduct(
            corrId,
            coreProduct.id,
            tenantId,
            formTemplateType,
            logData
        };
logger.debug('Form ID for Core Product for Product Code', { insuranceFormId, productCode, logData );

        // create an Insurance Application based on the form
const insuranceApp = await getInsuranceAppFromTemplate(corrId, tenantId, schema, insuranceFormId, res, logData);
        if (isMicroserviceResponse(insuranceApp)) {
            return insuranceApp;
        }

        insuranceApp.recordState = APP_STATE_STARTED;

        logData = {
            insuranceAppId: insuranceApp.insuranceAppId,
            productId: insuranceApp.coreProduct.productId,
              ..logData,
        };

        const requestContext: RequestContext = {
            corrId,
            insuranceApp,
            tenantId,
            jwt: undefined,
            contractNumber: logData.contractNumber as string,
            schema,
            originalDataFields: new Map(),
            additionalContext: {
                tenantZip: logData.tenantDefaultZip as string.
            },
            logContext: logData,
        };

        // save the FIcus core product specification within the application for reference
insuranceApp.coreProductSpecificationJsoN = coreProduct ? coreProduct.specificationJsoN: null;

insuranceApp.externalsystem = 'Trustage'; // currently we only create insurance applications for Trustage Life systems

        // create the segments collection for the application based on the segment templates
        // (make sure the insuranceAppId is set first so it can be set for each segment created)
insuranceApp.segments = await insuranceSegmentRepo.getInsuranceSegmentsFromTemplateAsync(
            corrId,
            schema,
            insuranceApp,
            logData.tenantLegalName as string
        };

        // parse the JSON structure of each segment to inflate into objects
        insuranceAppControllerUtils.inflateSegments(corrId, insuranceApp.segments, logData);

        // build/populate "progress" section
        logger.info('InsuranceApp Progress',
              ..logData,
            progressJsoN: insuranceApp.progressJsoN,
        });

        await ProgressUpdater.updateProgressonstart(requestContext, insuranceApp, new Map());

// extract data fields with any pre-set values from the insurance form segment structures and add to data field map
const dataFieldsMap = insuranceAppControllerUtils.extractDataFieldsFromSegments(corrId,insuranceApp);

        // add media URL to application
        dataFieldsMap.set(
            dfi.CoreProductMediaUrl,
            new InsuranceAppDataValue(dfi.CoreProductMediaUrl, coreProduct?.mediaUrl ?? '')
        };

// see if there is a SEGMENT-FINAL-RATE segment in the segments, and if so, add to thedata field map of the application
const finalRateSegment = insuranceApp.segments.find((segment) => segment.segmentCode=== 'SEGMENT-FINAL-RATE');
        if (finalRateSegment)){
            dataFieldsMap.set(
                dfi.FinalRatesSectionNumber,
new InsuranceAppDataValue(dfi.FinalRatesSectionNumber, `${finalRateSegment.sectionNumber}`)
            };
            dataFieldsMap.set(
                dfi.FinalRatesSegmentNumber,
new InsuranceAppDataValue(dfi.FinalRatesSegmentNumber, `${finalRateSegment.segmentNumber}`)
            };
        }

        // verify required fields
        const verifyRequired = insuranceAppService.verifyRequiredAppFields(
            opName,
            corrId,
            req.body.
            insuranceApp,
            dataFieldsMap,
            res
        };
           (isMicroserviceResponse(verifyRequired)) {
            return verifyRequired as MicroserviceResponse;
        }

        // validate any optional fields that require specific or legitimate values
        const validateOptional = insuranceAppService.validateAppFields(
            opName,
            corrId,
            req.body.
            insuranceApp,
            dataFieldsMap,
            res
        };
          F((isMicroserviceResponse(validateOptional)){
            return validateOptional as MicroserviceResponse;
        }

        insuranceApp.productCode = productCode;
        dataFieldsMap.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, productCode)
        };

        // set any data fields from product config that we may need
        let serviceProvider = 'Trustage';
        try {
            const productSettingsMap = productConfigutils.createMapofSpecificationValues(
                insuranceApp.coreProductSpecificationJsoN
            };
            if ((productSettingsMap.has('INSURANCE-PROVIDER')) {
                serviceProvider = productSettingsMap.get('INSURANCE-PROVIDER');
            }
            logger.info(`${opName} - Service Provider: ${serviceProvider}`, {
                coreProductId: insuranceApp.coreProduct.productId,
                logData,
            });

            if (productCode === '2016 SITERM80') {
dataFieldsMap.set(dfi.ProductMaxCoverage, new InsuranceAppDataValue(dfi.ProductMaxCoverage, '100000'));
            } else {
                dataFieldsMap.set(
                    dfi.ProductMaxCoverage,
new InsuranceAppDataValue(dfi.ProductMaxCoverage, productSettingsMap.get('QUOTE-MAX-COVERAGE'))
                };
            }

            dataFieldsMap.set(
                dfi.LifeInsuranceProductName,
new InsuranceAppDataValue(dfi.LifeInsuranceProductName, productSettingsMap.get('CORE-PRODUCT-NAME'))
            };

            dataFieldsMap.set(
                dfi.StartAppUrlstartover,
                new InsuranceAppDataValue(
                    dfi.StartAppUrlstartover,
                    productSettingsMap.get('LIFE-START-OVER-URL') || 'trustage.com'
                }
            };
            dataFieldsMap.set(
                dfi.StartAppUrlSource,
                new InsuranceAppDataValue(
                    dfi.StartAppUrlSource,
                    productSettingsMap.get('LIFE-SoURCE-URL') || 'trustage.com'
                }
            };
            dataFieldsMap.set(
                dfi.StartAppUrlCancel,
                new InsuranceAppDataValue(
                    dfi.StartAppUrlCancel,
                    productSettingsMap.get('LIFE-CANCEL-APP-URL') || 'trustage.com'
                }
            };

            dataFieldsMap.set(
                dfi.StartAppPhoneHeader,
                new InsuranceAppDataValue(
                    dfi.StartAppPhoneHeader,
                    productSettingsMap.get('LIFE-HEADER-PHONE-NUMBER') I1 '833-374-1549'
                }
            };
            dataFieldsMap.set(
                dfi.StartAppPhoneContact,
                new InsuranceAppDataValue(
                    dfi.StartAppPhoneContact,
                    productSettingsMap.get('LIFE-CONTACT-PHONE-NUMBER') 1I '833-492-1398'
                }
            };
            dataFieldsMap.set(
                dfi.StartAppPhoneConfirm,
                new InsuranceAppDataValue(
                    dfi.StartAppPhoneConfirm,
                    productSettingsMap.get('LIFE-CONFIRMATION-PHONE-NUMBER') 1I '833-492-1397'
                }
            };
            dataFieldsMap.set(
                dfi.StartAppPhoneDecline,
                new InsuranceAppDataValue(
                    dfi.StartAppPhoneDecline,
                    productSettingsMap.get('LIFE-DECLINE-PHONE-NUMBER') 1I '833-492-1399'
                }
            };
        catch {
            return responseBuilder.BadRequest(res, [
                new ApiError('ERR_READING_PRODUCT', 'The core product could not be read', ''),
            ]];
        }

        // if not an Agent-Assisted application,
        if (appExperience !== AppExperience.AGENT_ASSISTED) {
insuranceApp.sessionToken = uuidv4(); // generate a "session ID" for the application record
        }

dataFieldsMap.set(dfi.IdentityInfoLocked, new InsuranceAppDataValue(dfi.IdentityInfoLocked, 'false')):
dataFieldsMap.set(dfi.HealthQuestionsLocked, new InsuranceAppDataValue(dfi.HealthQuestionsLocked, 'false'));

// Store the application experience type so it can be retrieved later for voice signature resume
        dataFieldsMap.set(
            dfi.ApplicationExperience,
            new InsuranceAppDataValue(dfi.ApplicationExperience, appExperience)
        };

dataFieldsMap.set(dfi.FormCategory, new InsuranceAppDataValue(dfi.FormCategory, formCategories.TermLife));

        dataFieldsMap.set(
            dfi.LifeInsuranceServiceProvider,
            new InsuranceAppDataValue(dfi.LifeInsuranceServiceProvider, serviceProvider)
        };

        // retrieve state/city if postalcode is provided but state is not
        let stateAbbr = req.body?.applicant?.state;
        const zipCode = req.body?.applicant?.postalCode;
        let city = req.body?.applicant?.city;
        if (!stateAbbr && zipCode) {
const location = await insuranceAppService.fetchLocationFromZip(corrId, tenantId, zipCode, logData);
            if (!location.state){
logger.warn(`${opName} - State not found for provided zip ${zipCode}`, { zipCode, ...logData });
                return responseBuilder.BadRequest(res, [
                    new ApiError('ERR_STATE_NOT_FOUND', 'The state could not be found for the
                ]};
            }
            stateAbbr = location.state;
            if (location.city){
                city = location.city;
            }
        }

          map common request fields to the application data field map
        insuranceAppService.mapCommonRequestFieldsToApp(req.body, dataFieldsMap, coreProduct);

        // map CAs v1 request fields to the application data field map
await insuranceAppService.mapCAsv1RequestFieldsToApp(corrId, req.body, insuranceApp, dataFieldsMap,{
            state: stateAbbr,
            city.
        });

        if (productCode === '2016 GA whole Life') {
            // if there are no health questions for the product, we can proceed without them
logger.debug('No Health Questions for product', { correlationId: corrId, productCode );
        else {
            // get Health Questions for the application
            const isProductUsingRawQuestions = productCode?.includes('MsIwLALB') || false;
            dataFieldsMap.set(
                dfi.UsesRawHealthQuestions,
new InsuranceAppDataValue(dfi.UsesRawHealthQuestions, `${isProductUsingRawQuestions}')
            };

            const hqResp = isProductUsingRawQuestions
                ? await ipaApiclient.getRawHealthQuestions(corrId, productCode, stateAbbr)
                  await ipaApiclient.getHealthQuestions(corrId, productCode, stateAbbr);
            if (hqResp?.result?.code === 0) {
                const payload = hgResp?.payload;
                logger.debug('Health Questions read', { correlationId: corrId, payload );
                if (undefined !== payload?.questions) {
                    // if we have health questions, set them in the application
                    insuranceApp.healthQuestionsJsoN = JSON.stringify(payload?.questions);
                }
            }
            if (undefined === insuranceApp.healthQuestionsJsoN) {
                logger.error('ERRoR - Health Questions not found', {
                    correlationId: corrId,
                    productCode,
                    stateAbbr,
                });
                return responseBuilder.BadRequest(res, [
new ApiError('ERR_SERVICE_UNAVAILABLE', 'Application Health Questions not found'),
                ]};
            }
        }

        insuranceApp.redirectId = uuidv4(); // generate a redirect ID for the new record
insuranceApp.redirectUseLimit = Number.parseInt(process.env.REDIRECT_URL_MAX_USES ??*1', 10);

        // Get a Quote for the app and save with the application
const quote = await insuranceAppService.getQuoteForApp(corrId, dataFieldsMap, insuranceApp, logData);

        // validate any rider fields against quote
        const validateRidersResponse = insuranceAppService.validateRiderFields(
            opName,
            corrId,
            req.body.
            quote,
            insuranceApp,
            dataFieldsMap,
            res
        };
          f (isMicroserviceResponse(validateRidersResponse)) {
            return validateRidersResponse as MicroserviceResponse;
        }

        for (let i = o; i < insuranceApp.segments.length; i++) {
            const segment = insuranceApp.segments[i];
            segment.segmentJsonobj.captchaRequired = false;
        }

const resp = await saveInsuranceApponstart(req, res, undefined, requestContext, dataFieldsMap);
        if(resp){
            return resp;
        }

        // let Life services know we are starting an application
        try {
const apiError = await ipaApiclient.createApp(insuranceApp, dataFieldsMap, corrId, logData);
            if(apiError){
                return responseBuilder.BadRequest(res, [apiError]);
            }

            // reattach data fields to insurance application
insuranceAppControllerUtils.reattachDataFieldsToInsuranceApplication(corrId,insuranceApp, dataFieldsMap);

            const now = moment(new Date()).format('YYYY-MM-DDTHH:mm:ss.SSSZ');
const cnt = await insuranceAppRepo.updateInsuranceAppAsync(corrId, schema, insuranceApp, 'Trustage', now);
            if (cnt !== 1){
                logger.error(
'ERRoR - updateInsuranceAppAsync: Cannot update Insurance Application with Life App Info',
                    {
                        correlationId: corrId,
                        tenantId,
                        schema,
                        insuranceFormId,
                        insuranceAppId: insuranceApp.insuranceAppId,
                    }
                };
                return responseBuilder.InternalServerError(res);
            }
        } catch(err){
logger.error('ERRoR - creating App in Life services: $lerr?.message ? err.message : err,
                correlationId: corrId,
                tenantId,
                schema,
                error: err,
            });

            return responseBuilder.InternalServerError(res);
        }

        // FUTURE: produce EVENT_TYPE_INSURANCE_APP_CREATED eVent

        // produce EVENT_TYPE_INSURANCE_APP_STARTED event (this will be consumed to populate
        logger.info(`Publish event: ${EVENT_TYPE_INSURANCE_APP_STARTED}`, {
            correlationId: corrId,
            tenantId,
            tenantSchema: schema,
            ficusInsuranceAppId: insuranceApp.insuranceAppId,
            redirectId: insuranceApp.redirectId,
            coBrandingContractNumber: insuranceApp.coBrandingContractNumber,
        });
        const eventPayload = {
            ficusInsuranceAppId: insuranceApp.insuranceAppId,
            redirectId: insuranceApp.redirectId,
            coBrandingContractNumber: insuranceApp.coBrandingContractNumber,
            tenantId,
            schema,
            correlationId: corrId,
        };
        await entityStateHubProducer.publishEvent(
            pkgJson.name,
            EVENT_TYPE_INSURANCE_APP_STARTED,
            corrId,
            eventPayload,
            1, // event payload version
            null,// no JWT
            schema
        };

        // build response
        const respBody: any = {
applicationId: insuranceApp.externalAppId, // return the CAS App ID (not FIcus App ID) so external client can reference application in CAsv2 service endpoints
            // add '&pid' param if co-branding partner ID
            url: `${process.env.REDIRECT_URL_BASE}?rid=${insuranceApp.redirectId}${
undefined !== insuranceApp.coBrandingContractNumber && insuranceApp.coBrandingContractNumber !== null
                    ?`&pid=${insuranceApp.coBrandingContractNumber}'
                     ; ` `
            }`,
        };

        if (undefined !== insuranceApp && undefined !== respBody) {
            if (undefined !== showFID) {
                respBody.fid = insuranceApp.insuranceAppId;
            }
            // for agent-assisted, always include separate field for FIcus AppID and Redirect ID
            if (appExperience === AppExperience.AGENT_ASSISTED) {
                respBody.fid = insuranceApp.insuranceAppId;
                respBody.rid = insuranceApp.redirectId;
            }
            logger.info(`${opName} --> successful`, logData);
        }

          manually send response so payload is not embedded in our standard response structure.
// we want to mimic the response of the CAs v1 StartApp service endPoint for 200 responses.
        res.set('content-type','application/json');
        return res.status(200).send(respBody);
    } catch (err){
        logger.info(`${opName} --> failed`, { correlationId: corrId );

        if (err?.message?.toLowerCase()?.includes('converting data')) {
            logger.warn(`${opName} - Error: ${err.message}`, logData);
return responseBuilder.BadRequest(res, [new ApiError('ERR_INVALID_DATA', err.message));
        }
        if (err?.message?.toLowerCase()?.includes('invalid number')) {
            logger.warn(`${opName} - Error: ${err.message}`, logData);
return responseBuilder.BadRequest(res, [new ApiError('ERR_INVALID_DATA', err.message)J);
        }
        if(
            err?.message?.toLowerCase()?.includes('foreign key constraint') &&
            err?.message?.toLowerCase()?.includes('insurance_form_id')
        } {
            logger.warn(`${opName} - Unknown Insurance Form ID: ${err.message}`, logData):
            return responseBuilder.BadRequest(res, [
new ApiError('ERR_APP_FORM_ID_UNKNOwN', 'Insurance Form ID not found', 'X-INSURANCE-FORM-ID'),
            ]];
        }

        logger.error(`${opName} - EXCEPTIoN - unknown Error`, {
            message: err.message,
            error: err,
               logData,
        });

        return responseBuilder.InternalServerError(res);
    }
};

/* exported for testing only */
export const updateAuthorizationSegment = async (
    insuranceApp: InsuranceApplication,
    dataFieldsMap: Map<string, InsuranceAppDataValue>,
    corrId: string.
    logData: LogData
): Promise<casUpdateResult> => {
const permissionsResult = await ipaApiclient.updatePermissions(insuranceApp, dataFieldsMap,corrId, logData);
    if (appResultCode.RC_SUCCEss !== permissionsResult.appResultCode) {
        return permissionsResult;
    }
    return ipaApiclient.updateTermsAndConditions(insuranceApp, dataFieldsMap, corrId, logData);
};

/**
* This method is used by both the Direct-To-Consumer and Agent-Assisted
* experiences to update an insurance application. AA applications will NoT have
* a session token generated for them and can only be updated by agents from the
   same organization (checked via partner contract number in application data
* fields), while DTc applications require a session token that must match the
   one stored on the application record.
   @param req
   @param res
   @param appExperience
   @param opName
  @param logData
   @returns
*/
export const updateInsuranceApp = async (
    reg: MicroserviceRequest,
    res: MicroserviceResponse,
    appExperience: AppExperience, // "DTc" or "AA"
    opName: string.
    logData: LogData
): Promise<MicroserviceResponse> => {
    const corrId = logData.correlationId as string;
    const tenantId = logData.tenantId as string;
    const insuranceAppId = logData.insuranceAppId as string;
    const schema = logData.schema as string;
    const user = (logData.agentId as string) ?? 'Trustage';

    try {
const insuranceAppResult = await getInsuranceAppFromRepo(res, corrId, insuranceAppId, true, logData, false);
        if (isMicroserviceResponse(insuranceAppResult))
            return insuranceAppResult as MicroserviceResponse;
        }
        const insuranceApp = insuranceAppResult as InsuranceApplication;

         // validate session or agent authentication and authorization to update this application
const authValidation = validateSessionAuthentication(appExperience, insuranceApp, logData, opName, res);
        if (authValidation){
            return authValidation;
        }

        if ((insuranceApputils.isAppExpired(insuranceApp)) {
await insuranceAppRepo.updateInsuranceAppstateAsync(corrId, schema, insuranceApp, 'Expired', user);
            return responseBuilder.NotFound(res);
        }

        [>
         * We will collect the Ip as *soon* as we have it as part of the
         * update call. Confirmed that 'req.ip' is the same as 'req.ips[o]',
         * which is the IP of the client's browser (hopefully).
         */
        if (!insuranceApp.encryptedIpAddress && req.ip) {
            const { ipAddress, encryptedIpAddress } = await getIPAddress(corrId, req);

logger.info('INFo - Setting the Encrypted IP address and sending it to CAS unencrypted.');
            insuranceApp.ipAddress = ipAddress;
            insuranceApp.encryptedIpAddress = encryptedIpAddress;
        }

/// FUTURE: consider implementing a changes tracker if more fields involved into triggering of InsuranceApplication.ContentUpdated event

        const insuranceFormId = insuranceApp.insuranceForm.formId;
const insuranceFormName = `${insuranceApp.insuranceForm.formName}, ${insuranceApp.insuranceForm.formVersion}`;
        logger.debug(`Read ${insuranceApp.segments.length} segments from database`, {
            correlationId: corrId,
            actorId: user,
            tenantId,
            schema,
            insuranceFormId,
            insuranceFormName,
            insuranceAppId: insuranceApp.insuranceAppId,
        });

        // parse the JSON structure of each segment to inflate into objects
        insuranceAppControllerUtils.inflateSegments(corrId, insuranceApp.segments, logData);
        logger.debug('Inflated segments', {
            correlationId: corrId,
            actorId: user,
            tenantId,
            schema,
            insuranceFormId,
            insuranceFormName,
            insuranceAppId: insuranceApp.insuranceAppId,
        });

        // build a map of the existing insurance application data fields
const dataFieldsMap = insuranceAppControllerUtils.buildMapFromInsuranceAppDataFields(corrId, insuranceApp);

        // validate agent organization authorization for AA experiences
        const orgValidation = validateAgentorganizationAuthorization(
            appExperience,
            dataFieldsMap,
            logData,
            opName,
            res
        };
        if (orgValidation){
            return orgValidation;
        }

        // validate agent license authorization for AA experiences
        const licenseValidation = await validateAgentLicenseAuthorization(
            appExperience,
            dataFieldsMap,
            logData,
            opName,
            res
        };
        if (licenseValidation){
            return licenseValidation;
        }

        // make a copy of the original map for the dynamic field updater
const originalDataFieldsMap = insuranceAppControllerUtils.buildMapFromInsuranceAppDataFields(
            corrId,
            insuranceApp
        };

        let underwritingstatusChanged = false;
        const prevUnderwritingstatus = insuranceApp.externalUnderwritingstatus;

        const requestContext: RequestContext = {
            corrId,
            insuranceApp,
            originalDataFields: originalDataFieldsMap,
            requestDataValues: req.body.dataValues,
            tenantId,
            jwt: getJwt(req),
            contractNumber: getContractNumberFromJwt(),
            schema,
        };

        const navigationRequest: NavigationRequest = req.body as NavigationRequest;
const currentSegment: InsuranceSegment = insuranceApputils.getCurrentSegment(insuranceApp, req.body);
logger.debug(`Current Segment ${currentSegment.segmentCode}`, { correlationId: corrId

        // log enough details about the request to fully reproduce it for diagnostic purposes
        logDiagnosticDetails(requestContext, navigationRequest);

const lockResult = checkLockSensitiveFields(corrId, navigationRequest.dataValues, dataFieldsMap, logData);
        if(lockResult){
logger.info(`${opName} - expiring app which triggered a lock condition`, ...logData });
await insuranceAppRepo.updateInsuranceAppstateAsync(corrId, schema, insuranceApp, 'Declined', user);
            insuranceApp.resultCode = lockResult.code;
            await insuranceAppRepo.updateInsuranceAppResultCodeAsync(
                corrId,
                schema,
                insuranceApp.insuranceAppId,
                insuranceApp.resultCode,
                insuranceApp.recordstate,
                user
            };
            return responseBuilderWithAppResult.BadRequest(res, [], lockResult);
        }

        if (navigationRequest.mode !== MODE_NONE && navigationRequest.mode !== MODE_SAVE) {
            logger.warn(
`${opName} InsuranceApp Navigation Mode - unsupported Mode${navigationRequest.mode} was sent cannot guarantee results`,
                {
                    correlationId: corrId,
                    actorId: user,
                    tenantId,
                    schema,
                    insuranceFormId,
                    insuranceFormName,
                    insuranceAppId: insuranceApp.insuranceAppId,
                }
            };
        }

        if (navigationRequest.mode === MODE_NONE) {
            navigationRequest.dataValues = undefined;
        }
        let updatesRequired = false;
        let redirectResult;
        let submitAuthBanner: BannerNotification I undefined;

        if (navigationRequest.mode !== MODE_NONE) {
            // perform (in-memory) update of the insurance app data
            const updateResult = await updateInsuranceAppData(
                requestContext,
                navigationRequest,
                currentSegment,
                dataFieldsMap,
                req.
                res
            };
              f (isMicroserviceResponse(updateResult)) {
                return updateResult;
            }

            // update External Application based on segment submitted
            let casUpdateResult: casUpdateResult;
            let updateQuote = false;
            const updatePermissionsOnTermsSegment = productMatchesType(
                insuranceApp,
                productTypes.Life,
                productSubtypes.GAWL
            };
            const updatePermissionsonHealthSegment = productMatchesType(
                insuranceApp,
                productTypes.Life,
                productSubtypes.Whole
            };
            logger.debug(`Update External App for Segment ${currentSegment.segmentCode}`, {
                correlationId: corrId,
            });
            if (currentSegment.segmentCode === 'SEGMENT-BENEFICIARIES-INFO') {
casUpdateResult = await ipaApiclient.updateBeneficiaries(insuranceApp, dataFieldsMap, corrId, logData);
                updatesRequired = true;
            } else if (
                currentSegment.segmentCode === 'SEGMENT-HEALTH-QUESTIONS' Il
                currentSegment.segmentCode === 'SEGMENT-HEALTH-QUESTIONS-CONTINUED'
            } {
casUpdateResult = await ipaApiclient.updateUnderwriting(insuranceApp, dataFieldsMap, corrId, logData);
                if(
                    updatePermissionsonHealthSegment &&
                    currentSegment.SegmentCode === 'SEGMENT-HEALTH-QUESTIONS-CONTINUED'
                } {
                    casUpdateResult = await ipaApiclient.updatePermissions(
                        insuranceApp,
                        dataFieldsMap,
                        corrId,
                        logData
                    ];
                }
                updateQuote = casUpdateResult.updateQuote;
                updatesRequired = true;
            else if (currentSegment.segmentCode === 'SEGMENT-PERSONAL-INFO') {
casUpdateResult = await ipaApiclient.updateInsuredInfo(insuranceApp, dataFieldsMap, corrId, logData);
                const appstatusLower = insuranceApp.externalAppstatus?.toLowerCase();
                const researchstatusLower = insuranceApp.externalInsuredstatus?.toLowerCase();
                if(
                    (researchstatusLower === 'suspectedfraudbadactor' |l
                        researchstatusLower === 'suspectedfraudidentityverification') &&
                    appstatusLower === 'inprogress'
                } {
const contactInfoBadActorAttempts = dataFieldsMap.get(dfi.contactInfoBadActorAttempts)?.Value;
                    if ((undefined === contactInfoBadActorAttempts) {
                        dataFieldsMap.set(
                            dfi.contactInfoBadActorAttempts,
                            new InsuranceAppDataValue(dfi.ContactInfoBadActorAttempts, '1')
                        ];
                    felse{
                        dataFieldsMap.set(
                            dfi.contactInfoBadActorAttempts,
                            new InsuranceAppDataValue(
                                dfi.contactInfoBadActorAttempts,
(Number.parseInt(contactInfoBadActorAttempts, 10) + 1).toString()
                             }
                        ];
                    }
                }
                updatesRequired = true;
            else if (
                currentSegment.segmentCode === 'SEGMENT-ADDITIONAL-INFO' Il
                currentSegment.segmentCode === 'SEGMENT-REPLACEMENT-INFO'
            } {
casUpdateResult = await ipaApiclient.updateInsuredInfo(insuranceApp, dataFieldsMap, corrId, logData);
                updatesRequired = true;
            } else if (currentSegment.segmentCode === 'SEGMENT-PAYMENT-METHOD') {
                ipaApiclient.updateBillingMethod(dataFieldsMap);
                updatesRequired = true;
            else if(
                currentSegment.segmentCode === 'SEGMENT-PAYMENT-DETAILS' Il
                currentSegment.segmentCode === 'SEGMENT-PAYMENT-DETAILS-CC'
            } {
// update the separate Billing Freq & Amount data fields based on passed in combination Payment-Amount-Freq field
                const paymentAmountFreg = dataFieldsMap.get(dfi.paymentAmountFreq)?.value;
                if (undefined !== paymentAmountFreq){
                    const components = paymentAmountFreq.split(' '); // value is a "blank-space-
                    logger.info(
`BILLING: val: "${paymentAmountFreq}", Cost: ${components[o]}, Freq: ${components[1]}`,
                        { correlationId: corrId }
                    ];
                    dataFieldsMap.set(
                        dfi.BillingFrequency.
                        new InsuranceAppDataValue(dfi.BillingFrequency, components[1])
                    ];
dataFieldsMap.set(dfi.BillingAmount, new InsuranceAppDataValue(dfi.BillingAmount, components[o]));
                    // set "Cost" field displayed in Summary Segment
                    dataFieldsMap.set(
                         ' FIELD-INSURANCE-PREMIUM-AMOUNT-FREQUENCY',
                        new InsuranceAppDataValue(
                             'FIELD-INSURANCE-PREMIUM-AMOUNT-FREQUENCY',
                            components[o] /* + " " + components[1].toLocaleLowerCase() */
                        ]
                    ];
                    // adjust any "Rider Premium Amount" fields based on the payment frequency
                    try {
                        const quote = JSON.parse(insuranceApp.quoteJsoN);
insuranceAppService.setRiderPremiumsFromQuote(dataFieldsMap,insuranceApp, quote, corrId);
                    catch(err){
logger.error(`ERRoR - ${opName} Parsing Quote attached to application: ${err.message}`, {
                            error: err,
                            appId: insuranceApp.insuranceAppId,
                            extAppId: insuranceApp.externalAppId,
                        });
                    }
                }

casUpdateResult = await ipaApiclient.updateBilling(insuranceApp, dataFieldsMap, corrId, logData);
                updatesRequired = true;

                // check that update did not result in coverage maxed out
                const appSubstatusLower = insuranceApp.externalAppSubstatus?.toLowerCase();
                const researchstatusLower = insuranceApp.externalInsuredstatus?.toLowerCase();
if (appSubstatusLower === 'coveragemaxedout' || researchstatusLower ==='maxcoveragereached'){
                    // return 400 w/ resultCode 703
                    const ageResult = new AppResult(
                        appResultCode.RC_PAY_DATE_MAX_COVERAGE,
                         'Pay Date not eligible due to max coverage'
                    ];
                    ageResult.setBanner(
                        bannerType.ERROR,
                        false,
                         'Please select another Payment Date',
'By selecting a payment date after your birthday you have exceeded the maximum coverage limit for that age. Please select another payment date before your upcomingbirthday.',
                         'FIELD-PAYMENT-DATE',
                         'Select a payment date before your birthday'
                    ];

                    insuranceApp.resultCode = ageResult.code;
                    await insuranceAppRepo.updateInsuranceAppResultCodeAsync(
                        corrId,
                        schema,
                        insuranceApp.insuranceAppId,
                        insuranceApp.resultCode,
                        insuranceApp.recordstate,
                        user
                    ];
                    return responseBuilderwithAppResult.BadRequest(res, [], ageResult);
                }
            } else if (currentSegment.segmentCode === 'SEGMENT-TL-ADJUST-COVERAGE') {
const adjustCoverage = dataFieldsMap.get(dfi.CoverageAdjustApproval)?.value?.toLowerCase();
                logger.info('Adjust Coverage', {
                    correlationId: corrId,
                    adjustCoverage,
                    extAppId: insuranceApp.externalAppId,
                       .logData,
                });
                if (adjustCoverage === 'true') {
                    const newCoveragestr = `${dataFieldsMap.get(dfi.AdjustedCoverage)?.value}`;
// parse to number and format back, to include dollar sign and two decimal places
                    const newCoverageMonthlyPremium = Number.parseFloat(
                        dataFieldsMap.get(dfi.AdjustedCoverageMonthlyPremium)?.value
                    ];
const newCoverageMonthlyPremiumStr = newCoverageMonthlyPremium?.toLocaleString('en-Us', {
                        style: 'currency',
                        currency: 'USD',
                    });

                    dataFieldsMap.set(
                        dfi.LifeInsuranceProductCoverage,
new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, newCoveragestr)
                    ];
                    dataFieldsMap.set(
                        dfi.BillingAmount,
new InsuranceAppDataValue(dfi.BillingAmount, newCoverageMonthlyPremiumStr)
                    ];
dataFieldsMap.set(dfi.BillingFrequency, new InsuranceAppDataValue(dfi.BillingFrequency,'Monthly'));
// fix for Bug 2987357: adjust the current Payment Frequency field value to match the new Billing amount & frequency set
                    dataFieldsMap.set(
                        dfi.paymentAmountFreg.
new InsuranceAppDataValue(dfi.PaymentAmountFreg, `${newCoverageMonthlyPremiumStr} Monthly`)
                    ];
                    logger.info('BILLING: Adjust Coverage Values', {
                        correlationId: corrId,
                        newCoverage: newCoveragestr,
                        freq: 'Monthly',
                        newPremium: newCoverageMonthlyPremiumStr,
                        extAppId: insuranceApp.externalAppId,
                           .logData,
                    });
casUpdateResult = await ipaApiclient.updateCoverage(insuranceApp, dataFieldsMap, corrId, logData);
                    updatesRequired = true;
                }
                if (adjustCoverage === 'false'){
                    // return 400 w/ resultCode 145
                    const adjustResult = new AppResult(
                        appResultCode.RC_UNDESIRED_COVERAGE,
                         'User declined adjusted max coverage amount'
                    ];
                    adjustResult.redirect = true;
                    ((adjustResult.redirectUrl = insuranceApputils.urlwithHttps(
                        dataFieldsMap.get(dfi.StartAppUrlSource)?.value,
                         'trustage.com'
                    ]},
                        (insuranceApp.resultCode = appResultCode.RC_UNDESIRED_COVERAGE));
                    insuranceApp.recordState = APP_STATE_CANCELED;
                    await insuranceAppRepo.updateInsuranceAppResultCodeAsync(
                        corrId,
                        schema,
                        insuranceApp.insuranceAppId,
                        insuranceApp.resultCode,
                        insuranceApp.recordstate,
                        user
                    ];
                    return responseBuilderwithAppResult.BadRequest(res, [], adjustResult);
                }
            } else if (currentSegment.segmentCode === 'SEGMENT-REVIEW-APPLICATION') {
                logger.debug('Review Segment', {
                    correlationId: corrId,
                    fieldCnt: req.body?.dataValues.length,
                    extAppId: insuranceApp.externalAppId,
                       .logData,
                });
                // if user edited coverage amount, we need to update the CAs app with the new
                if (req.body?.dataValues.length > 0) {
                    let coverage: string;
                    let premium: string;
                    // eslint-disable-next-line no-restricted-syntax
                    for (const dataField of req.body.dataValues) {
                        if (dataField.fieldCode === 'FIELD-INSURANCE-COVERAGE') {
                            coverage = `${dataField.value}';
                            dataFieldsMap.set(
                                dfi.LifeInsuranceProductCoverage,
new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, coverage)
                             };
                        }
                          (dataField.fieldCode === 'FIELD-BILLING-AMOUNT') {
                            premium = `${dataField.value}';
dataFieldsMap.set(dfi.BillingAmount, new InsuranceAppDataValue(dfi.BillingAmount, premium));
                        }
                    }
                    // if user edited coverage amount
                    if (undefined !== coverage && undefined !== premium) {
                        const billFreq = dataFieldsMap.get(dfi.BillingFrequency)?.value ??
                        dataFieldsMap.set(
                            dfi.paymentAmountFreq.
new InsuranceAppDataValue(dfi.PaymentAmountFreq, '$(premium) ${billFreq})
                        ];
                        logger.info('BILLING: Adjust Coverage Values', {
                            correlationId: corrId,
                            newCoverage: coverage,
                            billFreq.
                            newPremium: premium,
                            extAppId: insuranceApp.externalAppId,
                               .logData,
                        });
                        casUpdateResult = await ipaApiclient.updateCoverage(
                            insuranceApp,
                            dataFieldsMap,
                            corrId,
                            logData
                        ];
} else if (!updatePermissionsOnTermsSegment &&!updatePermissionsonHealthSegment){
                        casUpdateResult = await ipaApiclient.updatePermissions(
                            insuranceApp,
                            dataFieldsMap,
                            corrId,
                            logData
                        ];
                        updatesRequired = true;
                    }
// If no coverage change but an unpriced rider now exists (edit from Final Rates),
                    // recalculate rider premiums and sync billing
                    const riderProductCode = dataFieldsMap.get(dfi.RiderProductCode(o))?.value;
                    if (undefined === coverage && riderProductCode !== undefined) {
                        try {
                            const quote = JSON.parse(insuranceApp.quoteJsoN);
                            insuranceAppService.setRiderPremiumsFromQuote(
                                dataFieldsMap,
                                insuranceApp,
                                quote,
                                corrId,
                                logData
                             };
                        } catch (err){
logger.error(`ERRoR - Rider Premium recalc on Review: ${err.message}`, { error: err });
                        }
                        casUpdateResult = await ipaApiclient.updateBilling(
                            insuranceApp,
                            dataFieldsMap,
                            corrId,
                            logData
                        ];
                        updatesRequired = true;
                    }
                }
            else if(
                currentSegment.segmentCode === 'SEGMENT-APPLICANT-CERTIFICATION' II
                currentSegment.SegmentCode === 'SEGMENT-STATE-DISCLOSURES' II
                currentSegment.SegmentCode === 'SEGMENT-VERIFY-DETAILS'
            } {
casUpdateResult = await ipaApiclient.updatePermissions(insuranceApp, dataFieldsMap, corrId, logData);
                updatesRequired = true;
            } else if (currentSegment.segmentCode === 'SEGMENT-TERMS-AND-CONDITIONS') {
                casUpdateResult = await ipaApiclient.updateTermsAndConditions(
                    insuranceApp,
                    dataFieldsMap,
                    corrId,
                    logData
                };
                updatesRequired = true;
            } else if (currentSegment.segmentCode === 'SEGMENT-FINAL-RATE') {
if(parseDollarString(dataFieldsMap.get(dfi.LifeInsuranceProductCoverage)?.value) <= 5oooo) {
                    dataFieldsMap.set(
                        dfi.showStoliQuestions,
                        new InsuranceAppDataValue(dfi.ShowStoliQuestions, 'false')
); // if sToLI questions were already shown, hide them. if user reverts coverage to above 5ok, user will use verify details segment instead.
dataFieldsMap.set(dfi.ShowVerifyDetails, new InsuranceAppDataValue(dfi.ShowVerifyDetails, 'false'));
dataFieldsMap.set(dfi.StoliQuestion1, new InsuranceAppDataValue(dfi.StoliQuestion1, undefined));
dataFieldsMap.set(dfi.StoliQuestion2, new InsuranceAppDataValue(dfi.StoliQuestion2, undefined));
dataFieldsMap.set(dfi.StoliQuestion3, new InsuranceAppDataValue(dfi.StoliQuestion3, undefined));
                else {
dataFieldsMap.set(dfi.ShowVerifyDetails, new InsuranceAppDataValue(dfi.ShowVerifyDetails, 'true')):
                }
// If a rider was added/changed, recalculate rider premiums and update billing total
const hasRider = dataFieldsMap.get(dfi.RiderProductCode(0))?.value !== undefined;
                if(hasRider){
                    try {
                        const quote = JSON.parse(insuranceApp.quoteJsoN);
                        insuranceAppService.setRiderPremiumsFromQuote(
                            dataFieldsMap,
                            insuranceApp,
                            quote,
                            corrId,
                            logData
                        ];
                    } catch (err){
logger.error(`ERRoR - Parsing Quote for Rider Premium update: ${err.message}`, {
                            error: err,
                        });
                    }
casUpdateResult = await ipaApiclient.updateBilling(insuranceApp, dataFieldsMap, corrId, logData);
                    updatesRequired = true;
                }
            } else if (currentSegment.segmentCode === 'SEGMENT-AUTHORIZATION') {
                const authSubmitResult = await authorizationSegmentSubmitHandling(
                    corrId,
                    res,
                    dataFieldsMap,
                    insuranceApp,
                    opName,
                    logData
                };
                if (isMicroserviceResponse(authSubmitResult)) {
                    return authSubmitResult;
                }
                if (authSubmitResult !== undefined) {
                    submitAuthBanner = authSubmitResult;
                else {
                    // Update the three fields (RxConsent, eConsent, AuthorizationAgreement)
casUpdateResult = await updateAuthorizationSegment(insuranceApp, dataFieldsMap, corrId, logData);
                    updatesRequired = true;
                }
            }

            if (updateQuote){
await insuranceAppService.getQuoteForApp(corrId, dataFieldsMap, insuranceApp, logData);
            }

            if (casUpdateResult){
                // if an update call was made for the submitted segment
                if (appResultCode.RC_SUCCESS === casUpdateResult.appResultCode) {
                    // check if need to return 400 Bad Data with redirect settings
                    insuranceApp.resultCode = casUpdateResult.appResultCode;
redirectResult = checkCasAppstatuses(insuranceApp, dataFieldsMap, corrId, logData);
                    logger.info('Update CAs Redirect Result', {
                        redirectResult,
                        recordstate: insuranceApp.recordstate,
                          .logData,
                    });
                else {
                    insuranceApp.resultCode = casUpdateResult.appResultCode;

                    if (casUpdateResult.appResult.redirect === true) {
                        redirectResult = casUpdateResult.appResult;
                    }

// if resultCode is 500, general Bad Data, read current app from CAs and extract statuses
                    if (appResultCode.RC_BAD_DATA === casUpdateResult.appResultCode) {
                        logger.info('Read app from CAs to check statuses', {
                            appId: insuranceApp.insuranceAppId,
                            extAppId: insuranceApp.externalAppId,
                             resultCode: insuranceApp.resultCode,
                              ..logData,
                        });
redirectResult = checkCasAppstatuses(insuranceApp, dataFieldsMap, corrId, logData);
                        logger.info('Read CAs App Redirect Result', {
                             redirectResult,
                             recordstate: insuranceApp.recordstate,
                                logData,
                        });
                    }

                    // save resultCode in insuranceApp record
                    await insuranceAppRepo.updateInsuranceAppResultCodeAsync(
                        corrId,
                        schema,
                        insuranceApp.insuranceAppId,
                        insuranceApp.resultCode,
                        insuranceApp.recordstate,
                        user
                    ];

// if no redirect from reading current CAs app, return the 400 Bad Data with banner settings
                    if (undefined === redirectResult) {
                        return responseBuilderwithAppResult.BadRequest(
                             res,
                             [casUpdateResult.apiError],
                            casUpdateResult.appResult
                        ];
                    }
                }
            }
        }

        const currUnderwritingstatus = insuranceApp.externalUnderwritingstatus;
        if (prevUnderwritingstatus !== currUnderwritingstatus) {
            underwritingstatusChanged = true;
        }

        I/ update the "Progress" component to set the current segment to the next segment
        logger.info(`${opName} InsuranceApp Progress: ${insuranceApp.progressJsoN}`, {
            correlationId: corrId,
            actorId: user,
            tenantId,
            schema,
            insuranceFormId,
            insuranceFormName,
            insuranceAppId: insuranceApp.insuranceAppId,
        });

        const segmentLocator: segmentLocator = new segmentLocator(requestContext.insuranceApp,
const segmentNavigator: segmentNavigator = new segmentNavigator(requestContext, segmentLocator);
        let navigatorResponse: SegmentNavigatorResponse I SegmentNavigatorErrorResponse;

updatesRequired = updatesRequired || (navigationRequest.dataValues && navigationRequest.dataValues.length > 0);

        // Workaround for errant Veracode rule
        const dfMap = new SimpleMap<InsuranceAppDataValue>(dataFieldsMap);

        switch (navigationRequest.action) {
            case ACTION_JUMP_TO:
                navigatorResponse = await segmentNavigator.jumpTo(
                    navigationRequest.requestedSection,
                    navigationRequest.requestedSegment
                };
                break;
            case ACTION_FORWARD:
                navigatorResponse = await segmentNavigator.goToNext(
                    navigationRequest.currentSection,
                    navigationRequest.currentSegment,
                    dfMap,
                    updatesRequired
                };
                break;
            case ACTION_BACK:
                navigatorResponse = await segmentNavigator.goToPrevious(
                    navigationRequest.currentSection,
                    navigationRequest.currentSegment
                };
                break;
            case ACTION_SEEK_TO_END:
                navigatorResponse = await segmentNavigator.seekToEnd(
                    navigationRequest.currentSection,
                    navigationRequest.currentSegment,
                    dfMap,
                    updatesRequired
                };
                break;
            default:
        }

        if (isNavigatorErrorResponse(navigatorResponse))
            return responseBuilder.BadRequest(res, [
                new ApiError(navigatorResponse.errorCode, navigatorResponse.errorMessage),
            ]];
        }

        const newProgress: Progress = await ProgressUpdater.updateProgress(
            requestContext,
            navigatorResponse.traversalSequence,
            navigatorResponse.nextSegment,
            true,
            dataFieldsMap,
            segmentNavigator
        };

        let progressSet = false;
        if (navigationRequest.mode === MODE_SAVE) {
            insuranceApp.Progress = newProgress;
            insuranceApp.progressJsoN = jsonutil.asJsonstring(newProgress);
            progressSet = true;
        }

        const saveRequired: boolean = navigationRequest.mode === MoDE_SAvE && updatesRequired;

        if (saveRequired){
            const saveResult = await saveUpdates(requestContext, dataFieldsMap, req, res);
            if (isMicroserviceResponse(saveResult)) {
                return saveResult;
            }
        }

// determine if the segment should be read-only based on complete status and eligible segment codes
        const { nextSegment } = navigatorResponse;
        let readonly = false;
        if (nextSegment){
            if(
                nextSegment.isComplete &&
READ_ONLY_ON_COMPLETE_SEGMENTS.includes(nextSegment.segmentCode as ReadonlySegmentCode)
            } {
                readonly = true;
            }
            nextSegment.readonly = readonly;
        }

        let voicesignaturestatusUpdatedFromQuery = false;

        if (redirectResult)
            return responseBuilderwithAppResult.BadRequest(res, [], redirectResult);
        }
         // Run completeness check unconditionally for SEGMENT-VOICE-SIGNATURE so that
        // clicking "Save and Continue" without any field changes is still blocked when
        // no completed voice recording has been received for the active session.
const isVoiceSignatureSegment = currentSegment.segmentCode === 'SEGMENT-VoICE-SIGNATURE';
        if (updatesRequired || isVoiceSignatureSegment) {
            if (isVoiceSignatureSegment) {
const voiceSignatureId = '${dataFieldsMap.get(dfi.VoiceSignatureID)?.value ?? ''}'.trim();
const callbackstatus ='${dataFieldsMap.get(dfi.VoiceSignatureCallbackstatus)?.value ?? '}'.trim();
const authstatus = '${dataFieldsMap.get(dfi.VoiceSignaturestatus)?.value ?? ''}'.trim();
                const hasCompletedVoiceRecording =
                    callbackstatus === VoiceSessionEventType.VoiceRecordingComplete ll
                    callbackStatus === VoiceSessionEventType.DocumentSignaturesComplete ll
                    authstatus === VoiceSessionEventType.VoiceRecordingComplete Il
                    authstatus === VoiceSessionEventType.DocumentSignaturesComplete;

                // If a voice session exists but callback/auth status isn't complete yet,
                // query voice API once to pull latest status before blocking navigation.
                if (voiceSignatureId.length > 0 && !hasCompletedVoiceRecording) {
// Retry logic: attempt to get voice session status with one retry on failure
                    let retryCount = o;
                    const maxRetries = 1;
                    let voiceSessionsuccess = false;

                    // eslint-disable-next-line no-await-in-loop
                    while (retryCount <= maxRetries && !voiceSessionsuccess) {
                        try {
                            logger.info(
`INFo - updateInsuranceApp - Querying voice session API for completeness check (attempt ${retryCount + 1})`,
                                {
                                    correlationId: corrId,
                                    voiceSignatureId,
                                     retryCount,
                                      ..logData,
                                 }
                             };

                            // eslint-disable-next-line no-await-in-loop
                            const voiceSessionResp: any = await ipaApiclient.getVoiceSession(
                                insuranceApp,
                                dataFieldsMap,
                                corrId,
                                logData
                             };
const voiceSessionPayload = voiceSessionResp?.payload ?? voiceSessionResp;
const voiceSessionstatus = '${voiceSessionPayload?.status ?? ''}'.toupperCase();
const voiceSessionSubstatus = '${voiceSessionPayload?.substatus ?? ''}'.toupperCase();

logger.info('INFo - updateInsuranceApp - Voice session API response received',{
                                correlationId: corrId,
                                voiceSignatureId,
                                voiceSessionstatus,
                                voiceSessionSubstatus,
                                 retryCount,
                                  .logData,
                            });

if (isVoiceSessionRecordingComplete(voiceSessionstatus, voiceSessionSubstatus)){
                                dataFieldsMap.set(
                                    dfi.voicesignatureCallbackstatus,
                                    new InsuranceAppDataValue(
                                         dfi.voicesignatureCallbackstatus,
                                        VoiceSessionEventType.VoiceRecordingComplete
                                     ]
                                 };
                                dfMap.set(
                                    dfi.voicesignatureCallbackstatus,
                                    new InsuranceAppDataValue(
                                         dfi.voicesignatureCallbackstatus,
                                        VoiceSessionEventType.VoiceRecordingComplete
                                     ]
                                 };
                                voicesignaturestatusUpdatedFromQuery = true;
                                logger.info(
'INFo - updateInsuranceApp - Voice recording confirmed complete via API query',
                                     {
                                         correlationId: corrId,
                                         voiceSignatureId,
                                         voiceSessionstatus,
                                         voiceSessionSubstatus,
                                         retryCount,
                                           .logData,
                                     }
                                 };
                            }
voiceSessionsuccess = true; // Don't retry if we got a valid response
                        } catch (voiceSessionErr) {
                             retryCount++;
                            logger.warn(
`wARN - updateInsuranceApp - Failed to refresh voice session status (attempt ${retryCount})`,
                                {
                                    correlationId: corrId,
                                    error: voiceSessionErr?.message,
                                     retryCount,
                                    willRetry: retryCount <= maxRetries,
                                       .logData,
                                 }
                             };

                            // Wait 2 seconds before retrying
                            if (retryCount <= maxRetries) {
// eslint-disable-next-line no-await-in-loop, no-promise-executor-return
                                await new Promise((resolve) => {
                                     setTimeout(resolve, 2000);
                                 });
                            }
                        }
                    }
                }
            }

            const customCompleteness = customCompletenessEvaluator.segmentIsComplete(
                requestContext,
                currentSegment.segmentJsonobj.
                dfMap
            };
            if (!customCompleteness.isComplete && customCompleteness.appResult) {
return responseBuilderwithAppResult.BadRequest(res, [], customCompleteness.appResult);
            }
        }

        // The voice session API check happens after the first save point above.
// Persist callback status updates discovered here so DB reflects completion immediately.
        if (navigationRequest.mode === MoDE_SAvE && voicesignaturestatusUpdatedFromQuery) {
const postQuerySaveResult = await saveUpdates(requestContext, dataFieldsMap, req, res);
            if (isMicroserviceResponse(postQuerySaveResult)) {
                return postQuerySaveResult;
            }
        }

        if (!progressSet) {
            // set the new Progress object AFTER saving the insurance app record if mode is NoT
            insuranceApp.Progress = newProgress;
            insuranceApp.progressJsoN = jsonutil.asJsonstring(newProgress);
        }

// Handle authorization segment BEFoRE building the response so access code/number arepopulated
        let authBanner: BannerNotification I undefined;
        if (navigatorResponse.nextSegment?.segmentCode === 'SEGMENT-AUTHORIZATION') {
            const authSegmentResult = await authorizationSegmentHandling(
                requestContext,
                req,
                res,
                corrId,
                dataFieldsMap,
                insuranceApp,
                logData
            };
            if (isMicroserviceResponse(authSegmentResult)) {
                return authSegmentResult;
            }
            if (authSegmentResult !== undefined) {
                authBanner = authSegmentResult;
            }
        }

        // build response that includes the current segment and any completed segments
        const respBody = await buildResponseFromInsuranceApp(
            requestContext,
            navigatorResponse,
            dataFieldsMap,
            underwritingstatusChanged
        };

        if (authBanner !== undefined) {
            respBody.externalApp.banners?.push(authBanner);
        }

        if (submitAuthBanner !== undefined) {
            respBody.externalApp.banners?.push(submitAuthBanner);
        }

return responseBuilder.Ok(res, await decryptNavigationRequestResponse(corrId, requestContext.jwt, respBody));
    } catch (err) {
        if (err.message?.toLowerCase()?.includes('converting data')) {
            logger.warn(`wARN - ${opName} Error: ${err.message}`, {
                correlationId: corrId,
                actorId: user,
                tenantId,
                schema,
            });
return responseBuilder.BadRequest(res, [new ApiError('ERR_INVALID_DATA', err.message)J);
        }
        if (err.message?.toLowerCase()?.includes('invalid number')) {
            logger.warn(`wARN - ${opName} Error: ${err.message}`, {
                correlationId: corrId,
                actorId: user,
                tenantId,
                schema,
            });
return responseBuilder.BadRequest(res, [new ApiError('ERR_INVALID_DATA', err.message)J);
        }
        logger.error(`ERRoR - ${opName} Error: ${err.message}`, {
            correlationId: corrId,
            actorId: user,
            tenantId,
            schema,
            insuranceAppId,
            error: err,
            errorCode:'ERR_UPDATE_APP_SEGMENT_DATA',
        });
        return responseBuilder.InternalServerError(res);
    }
};

/**
* This method is used by both the Direct-To-Consumer and Agent-Assisted
   experiences to read an insurance application. AA applications will NoT have a
* session token generated for them and can only be read by agents from the same
   organization (checked via partner contract number in application data
* fields), while DTc applications require a session token that must match the
  one stored on the application record.
   @param req
   @param res
   @param appExperience
   @param opName
   @param logData
* @returns
*/
export const readInsuranceApp = async (
    reg: MicroserviceRequest,
    res: MicroserviceResponse,
    appExperience: AppExperience, // "DTc" or "AA"
    opName: string.
    logData: LogData
): Promise<MicroserviceResponse> => {
    const corrId = logData.correlationId as string;
    const tenantId = logData.tenantId as string;
    let insuranceAppId = logData.insuranceAppId as string;
    const redirectId = logData.redirectId as string;
    const schema = logData.schema as string;
    const user = (logData.agentId as string) ?? 'Trustage';

    try {
        logData = {
               logData,
        };

        if (redirectId !== undefined) {
const captcha = await checkCaptcha(corrId, req, res, appExperience, CaptchaAction.READ, undefined, logData);
            if (isMicroserviceResponse(captcha)) {
                return captcha;
            }
        }

        const insuranceAppResult = await getInsuranceAppFromRepo(
            res,
            corrId,
            insuranceAppId,
            false,
            logData,
            undefined,
            redirectId
        };
        if (isMicroserviceResponse(insuranceAppResult))
            return insuranceAppResult;
        }
        if (!insuranceAppId)
            insuranceAppId = insuranceAppResult.insuranceAppId;
        }
        const insuranceApp = insuranceAppResult;

        // validate session or agent authentication and authorization to access this application
        const authValidation = validateSessionAuthentication(
            appExperience,
            insuranceApp,
            logData,
            opName,
            res,
undefined === redirectId // only validate session authentication for non-redirect reads, as redirect flow does not include session token
        };
        if (authValidation){
            return authValidation;
        }

        if (insuranceApputils.isAppExpired(insuranceApp))
await insuranceAppRepo.updateInsuranceAppstateAsync(corrId, schema, insuranceApp, 'Expired', user);
            return responseBuilder.NotFound(res);
        }

        const insuranceFormId = insuranceApp.insuranceForm.formId;
const insuranceFormName = `${insuranceApp.insuranceForm.formName}, ${insuranceApp.insuranceForm.formVersion}`;
        logger.debug('Read $insuranceApp.segments.length) segments from database', {
            correlationId: corrId,
            actorId: user,
            tenantId,
            schema,
            insuranceFormId,
            insuranceFormName,
            insuranceAppId: insuranceApp.insuranceAppId,
        });

        // parse the JSON structure of each segment to inflate into objects
        insuranceAppControllerUtils.inflateSegments(corrId, insuranceApp.segments, logData):
        logger.debug('Inflated segments', {
            correlationId: corrId,
            actorId: user,
            tenantId,
            schema,
            insuranceFormId,
            insuranceFormName,
            insuranceAppId: insuranceApp.insuranceAppId,
        });

        // build a map of the existing insurance application data fields
const dataFieldsMap = insuranceAppControllerUtils.buildMapFromInsuranceAppDataFields(corrId, insuranceApp);

        logger.debug('DataFieldsMap built from InsuranceApp', {
            correlationId: corrId,
            dataFieldsMapSize: dataFieldsMap.size,
            hasApplicationExperienceField: dataFieldsMap.has(dfi.ApplicationExperience),
            applicationExperienceValue: dataFieldsMap.get(dfi.ApplicationExperience)?.value,
            insuranceAppDataValuesLength: insuranceApp.insuranceAppDataValues?.length,
        });

        // validate agent organization authorization for AA experiences
        const orgValidation = validateAgentorganizationAuthorization(
            appExperience,
            dataFieldsMap,
            logData,
            opName,
            res
        };
        if (orgValidation){
            return orgValidation;
        }

        // validate agent license authorization for AA experiences
        const licenseValidation = await validateAgentLicenseAuthorization(
            appExperience,
            dataFieldsMap,
            logData,
            opName,
            res
        };
        if (licenseValidation){
            return licenseValidation;
        }

        const lifeAppstatus = insuranceApp.externalAppstatus.toLocaleLowerCase();
        const lifeAppSubstatus = insuranceApp.externalAppSubstatus.toLocaleLowerCase();
        const prevResultCode = insuranceApp.resultCode;
        const prevRecordstate = insuranceApp.recordstate;
        const prevUnderwritingstatus = insuranceApp.externalUnderwritingstatus;
        const prevBillingstatus = insuranceApp.externalBillingstatus;
        const prevInsuredstatus = insuranceApp.externalInsuredstatus;

        logger.debug('application status',
            lifeAppstatus,
            lifeAppSubstatus,
            lifeAppId: insuranceApp.externalAppId,
              .logData,
        });
        if(
            lifeAppstatus === 'inprogress' ll
            lifeAppstatus === 'pending' |l
            lifeAppSubstatus === 'inprogress' ll
            lifeAppSubstatus === 'pending' |l
            lifeAppSubstatus === 'approved'
        } {
            logger.info('Reading latest application settings from CAs', {
                lifeAppstatus,
                lifeAppSubstatus,
                appId: insuranceApp.insuranceAppId,
                lifeAppId: insuranceApp.externalAppId,
                    logData,
            });
            // read app from CAs to see if status has changed
            await ipaApiclient.readCurrentCasApp(insuranceApp, dataFieldsMap, corrId, logData);
        }

const redirectResult = checkCasAppstatuses(insuranceApp, dataFieldsMap, corrId, logData);
        if (undefined !== redirectResult?.code) {
            insuranceApp.resultCode = redirectResult.code;
        } else if (insuranceApp.externalAppstatus?.toLowerCase() === 'approved') {
            insuranceApp.resultCode = appResultCode.RC_sUCCEsS;
            insuranceApp.recordState = APP_STATE_SUCCESS;
        else if (insuranceApp.externalAppstatus?.toLowerCase() === 'pending') {
            insuranceApp.resultCode = appResultCode.RC_PENDING;
            insuranceApp.recordState = APP_STATE_PENDING;
        }

        const currUnderwritingstatus = insuranceApp.externalUnderwritingstatus;
        const currBillingstatus = insuranceApp.externalBillingstatus;
        const currInsuredstatus = insuranceApp.externalInsuredstatus;

        const externalstatusChanged =
            lifeAppstatus !== insuranceApp.externalAppstatus.toLocaleLowerCase() ll
            lifeAppSubstatus !== insuranceApp.externalAppSubstatus.toLocaleLowerCase() ll
            prevUnderwritingstatus !== currUnderwritingstatus ll
            prevInsuredstatus !== currInsuredstatus ll
            prevBillingstatus !== currBillingstatus;

        // if status changed, save changes in database
        if (externalstatusChanged){
insuranceAppControllerUtils.reattachDataFieldsToInsuranceApplication(corrId,insuranceApp, dataFieldsMap);

            logger.info('Saving new application statuses from CAs', {
                prevstatus: lifeAppstatus,
                currStatus: insuranceApp.externalAppstatus,
                prevSubstatus: lifeAppSubstatus,
                currSubstatus: insuranceApp.externalAppSubstatus,
                prevUnderwritingstatus,
                currUnderwritingstatus,
                prevBillingstatus,
                currBillingstatus,
                prevInsuredstatus,
                currInsuredstatus,
                prevResultCode,
                currResultCode: insuranceApp.resultCode,
                prevRecordstate,
                currRecordstate: insuranceApp.recordstate,
                appId: insuranceApp.insuranceAppId,
                lifeAppId: insuranceApp.externalAppId,
                   logData,
            });
await insuranceAppRepo.updateInsuranceAppFromLifeAsync(corrId, schema, insuranceApp);
        }

        if (redirectResult){
            return responseBuilderwithAppResult.BadRequest(res, [], redirectResult);
        }

        const requestContext: RequestContext = {
            corrId,
            insuranceApp,
            tenantId,
            jwt: getJwt(req),
            contractNumber: getContractNumberFromJwt(),
            originalDataFields: undefined,
            schema,
        };

        // log enough details about the request to fully reproduce it for diagnostic purposes
        logDiagnosticDetails(requestContext):

        insuranceAppControllerUtils.inflateProgress(corrId, insuranceApp):
        const { currentSection } = insuranceApp.Progress;
        const { currentSegment } = insuranceApp.Progress;

const segmentLocator: segmentLocator = new segmentLocator(requestContext.insuranceApp,dataFieldsMap);
const segmentNavigator: segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        const navigatorResponse: SegmentNavigatorResponse I SegmentNavigatorErrorResponse =
            segmentNavigator.getNavSettingsForCurrentSegment(currentSection, currentSegment);

        if (isNavigatorErrorResponse(navigatorResponse)) {
            return responseBuilder.BadRequest(res, [
                new ApiError(navigatorResponse.errorCode, navigatorResponse.errorMessage),
            ]];
        }

        const storedAppExperience = dataFieldsMap.get(dfi.ApplicationExperience)?.value;
        const actualAppExperience = storedAppExperience ?? appExperience;
        let resumeVoiceDecision: VoiceSignatureResumeDecision I undefined;
        let voiceOverrideApplied = false;
        if (actualAppExperience === AppExperience.AGENT_ASSISTED) {
            resumeVoiceDecision = evaluateVoiceSignatureResumeDecision(
                appExperience,
                redirectId,
                insuranceApp,
                dataFieldsMap,
                corrId,
                logData
            };

            if(
                shouldApplyVoiceSignatureOverride(
                    resumeVoiceDecision,
                    insuranceApp.recordstate,
                    insuranceApp,
                    corrId,
                    logData
                }
            } {
const voiceSignatureSegment = findVoiceSignatureSegment(insuranceApp, corrId, logData);
                if (voiceSignatureSegment) {
                    voiceOverrideApplied = overridewithVoiceSignatureSegment(
                        navigatorResponse,
                        voiceSignatureSegment,
                        corrId,
                        logData
                    ];
                }
            }
        }

// Update Progress first so that if saveUpdates is called (e.g. via handleVoiceSessionForOverride
// or the explicit save below), the DB reflects the voice sig position - not the staleprior segment.
// This ensures page refreshes naturally return the voice sig segment via normal Progress-based navigation.
        const allowUpdates = true;
        const newProgress: Progress = await ProgressUpdater.updateProgress(
            requestContext,
            navigatorResponse.traversalSequence,
            navigatorResponse.nextSegment,
            allowUpdates,
            dataFieldsMap,
            segmentNavigator
        };
        insuranceApp.Progress = newProgress;
        insuranceApp.progressJsoN = JSON.stringify(newProgress);

        if ((voiceOverrideApplied) {
const regenerateVoiceSessionId = resumeVoiceDecision?.regenerateVoiceSessionId ?? false;
            const voiceSessionOverrideResult = await handleVoiceSessionForOverride(
                regenerateVoiceSessionId,
                dataFieldsMap,
                insuranceApp,
                requestContext,
                corrId,
                logData,
                { req, res }
            };
            if (isMicroserviceResponse(voiceSessionOverrideResult)) {
                return voiceSessionOverrideResult;
            }
// For complete recordings (no session regeneration), handleVoiceSessionForOverride is a no-op,
// so explicitly persist the updated voice-sig Progress position to the database here.
            if (!regenerateVoiceSessionId) {
                const saveResult = await saveUpdates(requestContext, dataFieldsMap, req, res);
                if (isMicroserviceResponse(saveResult)) {
                    return saveResult;
                }
            }
        }

// Handle authorization segment BEFoRE building the response so access code/number arepopulated
        let authBanner: BannerNotification I undefined;
        if (navigatorResponse.nextSegment?.segmentCode === 'SEGMENT-AUTHORIZATION') {
            const authSegmentResult = await authorizationSegmentHandling(
                requestContext,
                req.
                res,
                corrId,
                dataFieldsMap,
                insuranceApp,
                logData
            };
            if (isMicroserviceResponse(authSegmentResult)) {
                return authSegmentResult;
            }
            if (authSegmentResult !== undefined) {
                authBanner = authSegmentResult;
            }
        }

        // build response that includes the current segment
const respBody = await buildResponseFromInsuranceApp(requestContext, navigatorResponse,dataFieldsMap, false);

        if (authBanner !== undefined) {
            respBody.externalApp.banners?.push(authBanner);
        }

        setFirstSectionAndSegmentNumbers(respBody);

return responseBuilder.Ok(res, await decryptNavigationRequestResponse(corrId, requestContext.jwt, respBody));
    } catch (err){
        if (err.message?.toLowerCase()?.includes('converting data')) {
            logger.warn(`wARN - ${opName} Error: ${err.message}`, {
                correlationId: corrId,
                actorId: user,
                tenantId,
                schema,
            });
return responseBuilder.BadRequest(res, [new ApiError('ERR_INVALID_DATA', err.message)J);
        }
        if (err.message?.toLowerCase()?.includes('invalid number')) {
            logger.warn(`wARN - ${opName} Error: ${err.message}`, {
                correlationId: corrId,
                actorId: user,
                tenantId,
                schema,
            });
return responseBuilder.BadRequest(res, [new ApiError('ERR_INVALID_DATA', err.message)J);
        }
        logger.error(`ERRoR - ${opName} Error: ${err.message}`, {
            correlationId: corrId,
            actorId: user,
            tenantId,
            schema,
            insuranceAppId,
            error: err,
            errorCode: 'ERR_READ_APP',
        });
        return responseBuilder.InternalServerError(res);
    }
};

/**
* This method is used by both the Direct-To-Consumer and Agent-Assisted
* experiences to read the quote from an insurance application. AA applications
* will NoT have a session token generated for them and can only be read by
   agents from the same organization (checked via partner contract number in
* application data fields), while DTc applications require a session token that
* must match the one stored on the application record.
   @param res
   @param appExperience
   @param opName
   @param logData
   @returns
*/
export const readInsuranceAppQuote = async (
    res: MicroserviceResponse,
    appExperience: AppExperience, // "DTc" or "AA"
    opName: string.
    logData: LogData
): Promise<MicroserviceResponse> => {
    const corrId = logData.correlationId as string;
    const tenantId = logData.tenantId as string;
    const insuranceAppId = logData.insuranceAppId as string;
    const schema = logData.schema as string;
    const user = (logData.agentId as string) ?? 'Trustage';

    try {
        logData = {
                logData,
        };

        // if Insurance App does not exist, return 404 Not Found
const insuranceAppResult = await getInsuranceAppFromRepo(res, corrId, insuranceAppId, false, logData);
        if (isMicroserviceResponse(insuranceAppResult)) {
            return insuranceAppResult as MicroserviceResponse;
        }
        const insuranceApp = insuranceAppResult as InsuranceApplication;

        // validate session or agent authentication and authorization to access this application
const authValidation = validateSessionAuthentication(appExperience, insuranceApp, logData, opName, res);
        if (authValidation){
            return authValidation;
        }

        let quote: any;
        if (undefined !== insuranceApp.quoteJsoN) {
            quote = JSON.parse(insuranceApp.quoteJsoN);
        }

        // build a map of the existing insurance application data fields
const dataFieldsMap = insuranceAppControllerUtils.buildMapFromInsuranceAppDataFields(corrId, insuranceApp);

        // validate agent organization authorization for AA experiences
        const orgValidation = validateAgentorganizationAuthorization(
            appExperience,
            dataFieldsMap,
            logData,
            opName,
            res
        };
        if (orgValidation){
            return orgValidation;
        }

        // validate agent license authorization for AA experiences
        const licenseValidation = await validateAgentLicenseAuthorization(
            appExperience,
            dataFieldsMap,
            logData,
            opName,
            res
        };
           (licenseValidation){
            return licenseValidation;
        }

        const maxCoverageDF = dataFieldsMap.get(dfi.LifeInsuranceProductMaxCoverage);
        const minCoverageDF = dataFieldsMap.get(dfi.LifeInsuranceProductMinCoverage);

        const response = {
            appId: insuranceAppId,
            maximumApplicationCoverage: maxCoverageDF?.value,
            minimumApplicationCoverage: minCoverageDF?.value,
            quote,
        };

        return responseBuilder.Ok(res, response);
    } catch (err){
        logger.error(`ERRoR - getInsuranceAppQuote Error: ${err.message}`,
            correlationId: corrId,
            actorId: user,
            tenantId,
            schema,
            insuranceAppId,
            error: err,
            errorCode: 'ERR_GET_APP_QUOTE',
        });
        return responseBuilder.InternalServerError(res);
    }
};

/**
* This method is used by both the Direct-To-Consumer and Agent-Assisted
* experiences to read the summary information for an insurance application. AA
* applications will NoT have a session token generated for them and can only be
* read by agents from the same organization (checked via partner contract
* number in application data fields), while DTc applications require a session
* token that must match the one stored on the application record.
   @param req
   @param res
   @param appExperience
   @param opName
   @param logData
   @returns
*/
export const readInsuranceAppSummary = async (
    reg: MicroserviceRequest,
    res: MicroserviceResponse,
    appExperience: AppExperience, // "DTc" or "AA"
    opName: string.
    logData: LogData
): Promise<MicroserviceResponse> => {
    const corrId = logData.correlationId as string;
    const insuranceAppId = logData.insuranceAppId as string;
    const schema = logData.schema as string;
    let underwritingstatusChanged = false;

    try {
        // if Insurance App does not exist, return 404 Not Found
const insuranceAppResult = await getInsuranceAppFromRepo(res, corrId, insuranceAppId, false, logData);
        if (isMicroserviceResponse(insuranceAppResult)) {
            return insuranceAppResult as MicroserviceResponse;
        }
        const insuranceApp = insuranceAppResult as InsuranceApplication;

        // validate session or agent authentication and authorization to access this application
const authValidation = validateSessionAuthentication(appExperience, insuranceApp, logData, opName, res);
        if (authValidation){
            return authValidation;
        }

// verify that the insurance application has not expired due to inactivity, otherwise return 404 Not Found
        if (insuranceApputils.isAppExpired(insuranceApp)) {
await insuranceAppRepo.updateInsuranceAppstateAsync(corrId, schema, insuranceApp, 'Expired', +');
            return responseBuilder.NotFound(res);
        }

        // build a map of the existing insurance application data fields
const dataFieldsMap = insuranceAppControllerUtils.buildMapFromInsuranceAppDataFields(corrId, insuranceApp);

        // validate agent organization authorization for AA experiences
        const orgValidation = validateAgentorganizationAuthorization(
            appExperience,
            dataFieldsMap,
            logData,
            opName,
            res
        };
        if (orgValidation){
            return orgValidation;
        }

        // validate agent license authorization for AA experiences
        const licenseValidation = await validateAgentLicenseAuthorization(
            appExperience,
            dataFieldsMap,
            logData,
            opName,
            res
        };
        if ((licenseValidation){
            return licenseValidation;
        }

        const lifeAppstatus = insuranceApp.externalAppstatus.toLocaleLowerCase();
        const lifeAppSubstatus = insuranceApp.externalAppSubstatus.toLocaleLowerCase();
        const prevResultCode = insuranceApp.resultCode;
        const prevRecordstate = insuranceApp.recordstate;
        const prevUnderwritingstatus = insuranceApp.externalUnderwritingstatus;
        const prevBillingstatus = insuranceApp.externalBillingstatus;
        const prevInsuredstatus = insuranceApp.externalInsuredstatus;

        logger.debug('application status',
            lifeAppstatus,
            lifeAppSubstatus,
            lifeAppId: insuranceApp.externalAppId,
             ..logData,
        });

        if (prevRecordstate === APP_STATE_RATE_LIMIT_REACHED) {
            insuranceApp.resultCode = appResultCode.RC_MAX_BILL_VERIFY;
            insuranceApp.recordState = APP_STATE_RATE_LIMIT_REACHED;
        } else if (
            lifeAppstatus === 'inprogress' |l
            lifeAppStatus === 'pending' |l
            lifeAppSubstatus === 'inprogress' ll
            lifeAppSubstatus === 'pending' |l
            lifeAppSubstatus === 'approved'
        } {
            logger.info('Reading latest application settings from CAs', :
                lifeAppstatus,
                lifeAppSubstatus,
                appId: insuranceApp.insuranceAppId,
                lifeAppId: insuranceApp.externalAppId,
                   .logData,
            });
            // read app from CAs to see if status has changed
            await ipaApiclient.readCurrentCasApp(insuranceApp, dataFieldsMap, corrId, logData);
            // determine the result code
const redirectResult = checkCasAppstatuses(insuranceApp, dataFieldsMap, corrId, logData);
            if (undefined !== redirectResult?.code) {
                insuranceApp.resultCode = redirectResult.code;
            } else if (insuranceApp.externalAppstatus?.toLowerCase() === 'approved') {
                insuranceApp.resultCode = appResultCode.RC_sUCCESS;
                insuranceApp.recordState = APP_STATE_SUCCESS;
            } else if (insuranceApp.externalAppstatus?.toLowerCase() === 'pending') {
                insuranceApp.resultCode = appResultCode.RC_PENDING;
                insuranceApp.recordState = APP_STATE_PENDING;
            }

            const currUnderwritingstatus = insuranceApp.externalUnderwritingstatus;
            const currBillingstatus = insuranceApp.externalBillingstatus;
            const currInsuredstatus = insuranceApp.externalInsuredstatus;
            if (prevUnderwritingstatus !== currUnderwritingstatus) {
                underwritingstatusChanged = true;
            }

            const externalstatusChanged =
                lifeAppstatus !== insuranceApp.externalAppStatus.toLocaleLowerCase() Il
                lifeAppSubstatus !== insuranceApp.externalAppSubstatus.toLocaleLowerCase() ll
                prevUnderwritingstatus !== currUnderwritingstatus Il
                prevInsuredstatus !== currInsuredstatus l
                prevBillingstatus !== currBillingstatus;

            // if status changed, save changes in database
            if ((externalstatusChanged) {
                insuranceAppControllerUtils.reattachDataFieldsToInsuranceApplication(
                    corrId,
                    insuranceApp,
                    dataFieldsMap
                };
                logger.info('Saving new application statuses from CAs',
                    prevstatus: lifeAppstatus,
                    currstatus: insuranceApp.externalAppstatus,
                    prevSubstatus: lifeAppSubstatus,
                    currSubstatus: insuranceApp.externalAppSubstatus,
                    prevUnderwritingstatus,
                    currUnderwritingstatus,
                    prevBillingstatus,
                    currBillingstatus,
                    prevInsuredstatus,
                    currInsuredstatus,
                    prevResultCode,
                    currResultCode: insuranceApp.resultCode,
                    prevRecordstate,
                    currRecordstate: insuranceApp.recordstate,
                    appId: insuranceApp.insuranceAppId,
                    lifeAppId: insuranceApp.externalAppId,
                        logData,
                });
await insuranceAppRepo.updateInsuranceAppFromLifeAsync(corrId, schema, insuranceApp);
            }
        }

        // if application still contains any sensitive payment data, clear it
        if(
            undefined !== dataFieldsMap.get(dfi.EncryptedBillingAccountNumber) ll
            undefined !== dataFieldsMap.get(dfi.CreditCardPaymentEncryptedReferenceNumber)
        } {
            try {
                logger.info('NoTE - Clearing sensitive fields from application', {
                    appId: insuranceApp.insuranceAppId,
                    lifeAppId: insuranceApp.externalAppId,
                       .logData,
                });
                dataFieldsMap.delete(dfi.EnteredBillingAccountNumber);
                dataFieldsMap.delete(dfi.EncryptedBillingAccountNumber);
                dataFieldsMap.delete(dfi.CreditCardPaymentTokenId);
                dataFieldsMap.delete(dfi.CreditCardPaymentCustomerReferenceNumber);
                dataFieldsMap.delete(dfi.CreditCardPaymentEncryptedReferenceNumber);
                insuranceAppControllerUtils.reattachDataFieldsToInsuranceApplication(
                    corrId,
                    insuranceApp,
                    dataFieldsMap
                };
                const now = insuranceApputils.makeSubmittedDate();
                const user = getuserFromJwt(); // if available/provided
await insuranceAppRepo.updateInsuranceAppAsync(corrId, schema, insuranceApp, user, now);
            catch (updateError){
logger.error(`ERRoR - Clearing sensitive fields from application: ${updateError.message}`, {
                    appId: insuranceApp.insuranceAppId,
                    lifeAppId: insuranceApp.externalAppId,
                    error: updateError,
                       .logData,
                });
            }
        }

        const resp = {
            appId: insuranceApp.insuranceAppId,
            coreProductId: insuranceApp.coreProduct.productId,
            coreProductName: insuranceApp.coreProduct.name,
            coreProductType: insuranceApp.coreProduct.type,
            coreProductSubType: insuranceApp.coreProduct.subtype,
            coreProductSpecificationJsoN: insuranceApp.coreProductSpecificationJsoN,
            coreProductImageUrl: dataFieldsMap.get(dfi.CoreProductMediaUrl)?.value,
            formTemplateType: insuranceApp.insuranceForm.formTemplateType,
        as any;

        // append External Application information to all responses
        insuranceAppControllerUtils.addExternalAppInfo(
            corrId,
            resp,
            dataFieldsMap,
            insuranceApp,
            underwritingstatusChanged
        };
insuranceAppControllerUtils.addGoogleAnalyticsData(corrId, resp, dataFieldsMap, insuranceApp):

        resp.externalApp.emailAddress = dataFieldsMap.get(dfi.ApplicantEmail)?.value;
        resp.externalApp.phoneNumber = dataFieldsMap.get(dfi.ApplicantPhoneHome)?.value;
        resp.sessionId = insuranceApp.sessionToken;
        resp.recordstate = insuranceApp.recordstate;
        resp.resultCode = insuranceApp.resultCode;

        if (undefined === resp.resultCode) {
            if (APP_STATE_SUBMITTED === insuranceApp.recordState) {
                if (insuranceApp.externalAppstatus?.toLowerCase() === 'approved') {
                    resp.resultCode = appResultCode.RC_SUCCESS;
                } else if (insuranceApp.externalAppstatus?.toLowerCase() === 'pending') {
                    resp.resultCode = appResultCode.RC_PENDING;
                }
            }
        }

        return responseBuilder.Ok(res, resp);
    }catch(err){
        logger.error(`ERRoR - ${opName}: ${err.message}`, {
            correlationId: corrId,
            insuranceAppId,
            errorCode: 'ERR_READ_APP_SUMMARY',
            error: err,
        });
        return responseBuilder.InternalServerError(res);
    }
};

/**
* This method is used by both the Direct-To-Consumer and Agent-Assisted
   experiences to 'submit' an insurance application. AA applications will NoT
  have a session token generated for them and can only be read by agents from
  * the same organization (checked via partner contract number in application
   data fields), while DTc applications require a session token that must match
   the one stored on the application record.
   @param req
   @param res
   @param appExperience
   @param opName
   @param logData
   @returns
*/
export const submitInsuranceApp = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse,
    appExperience: AppExperience, // "DTc" or "AA"
    opName: string.
    logData: LogData
): Promise<MicroserviceResponse> => {
    const corrId = logData.correlationId as string;
    const tenantId = logData.tenantId as string;
    const insuranceAppId = logData.insuranceAppId as string;
    const schema = logData.schema as string;
    const user = (logData.agentId as string) ?? 'Trustage';
    const jwt = getJwt(req);

    try {
        // if Insurance App does not exist, return 404 Not Found
        const insuranceApp = await insuranceAppRepo.getConsumerInsuranceAppAsync(
            corrId,
            schema,
            insuranceAppId,
            tenantId,
            {}
        };

        if (!insuranceApp){
            logger.warn(`${opName} - could not find insurance app in db`, logData);
            return responseBuilder.NotFound(res);
        }

        // validate session or agent authentication and authorization to submit this application
const authValidation = validateSessionAuthentication(appExperience, insuranceApp, logData, opName, res);
        if (authValidation){
            return authValidation;
        }

// verify that the insurance application has not expired due to inactivity, otherwise return 404 Not Found
        if (insuranceApputils.isAppExpired(insuranceApp)) {
await insuranceAppRepo.updateInsuranceAppstateAsync(corrId, schema, insuranceApp, 'Expired', user);
            return responseBuilder.NotFound(res);
        }

        const captcha = await checkCaptcha(
            corrId,
            req.
            res,
            appExperience,
            CaptchaAction.SUBMIT,
            insuranceApp,
            logData
        };
          ((isMicroserviceResponse(captcha)){
            return captcha;
        }

        // if Insurance App is not complete, return 400 Bad Data
        if (!insuranceApp.complete) {
            logger.warn(
`wARN - Cannot submit Insurance Application ${insuranceAppId}, complete:${insuranceApp.complete}`,
                {
                    correlationId: corrId,
                    actorId: user,
                    tenantId,
                    schema,
                    insuranceAppId,
                }
            };
            // 400 Bad Request - The specified Insurance Application is not complete.
const appResult = new AppResult(appResultCode.RC_BAD_DATA, 'Application not complete for submission');
appResult.setBanner(bannerType.ERRoR, true, 'Incomplete', 'The application is not yet complete.');
            return responseBuilderwithAppResult.BadRequest(
                res,
                [
                    new ApiError(
                         'ERR_APPLICATION_INCOMPLETE'
                         'The Insurance Application specified is not marked complete',
                         'insuranceAppId'
                    ],
                ],
                appResult
            };
        }

        // if Insurance App not "In Progress" or "Started", return 400 Bad Data
if (APP_STATE_IN_PROGRESS !== insuranceApp.recordState && APP_STATE_STARTED !== insuranceApp.recordstate){
            logger.warn(
`${opName} - Cannot submit Insurance Application ${insuranceAppId}, state: ${insuranceApp.recordstate}, submitted:${insuranceApp.submittedDate}`,
                { correlationId: corrId, actorId: user, tenantId, schema, insuranceAppId }
            };
            // 400 Bad Request - The specified Insurance Application in no longer inprogress.
const appResult = new AppResult(appResultCode.RC_BAD_DATA, 'Application no longer In Progress');
            appResult.setBanner(
                bannerType.ERROR,
                true,
                'Application Timeout',
                'This application is no longer accessible. Please start a new application.'
            };
            return responseBuilderWithAppResult.BadRequest(
                res,
                [
                    new ApiError(
                         'ERR_CANNOT_SUBMIT_APPLICATION',
"The Insurance Application specified is not in a 'In Progress' state, allowing it to be submitted",
                         'insuranceAppId'
                    ],
                ],
                appResult
            };
        }

        // capture the current IP, since we are signing the application.
         // Yes, this will overwrite the IP that we collected at the start
        // of the application. This is intended. The start collection is
        // used for bad actor, this is used forever as part of our signing
        I/ process.
        const { ipAddress, encryptedIpAddress  = await getIPAddress(corrId, req);
logger.info('INFo - Submitting the Encrypted IP address and sending it to CAs unencrypted.');
        insuranceApp.ipAddress = ipAddress;
        insuranceApp.encryptedIpAddress = encryptedIpAddress;

        // inflate Progress component and make sure all items marked complete, and timestamped
        if (insuranceAppControllerUutils.inflateProgress(corrId, insuranceApp)) {
            insuranceApp.Progress.progressItemList.forEach((progItem) => {
                progItem.completeTimestamp ??= moment(new Date()).format(TIMESTAMP_FORMAT);
                progItem.isComplete = true;
            });
            insuranceApp.progressJsoN = jsonutil.asJsonstring(insuranceApp.Progress);
        }

const dataFieldsMap = insuranceAppControllerUtils.buildMapFromInsuranceAppDataFields(corrId, insuranceApp);

        // validate agent organization authorization for AA experiences
        const orgValidation = validateAgentorganizationAuthorization(
            appExperience,
            dataFieldsMap,
            logData,
            opName,
            res
        };
        if (orgValidation){
            return orgValidation;
        }

        // validate agent license authorization for AA experiences
        const licenseValidation = await validateAgentLicenseAuthorization(
            appExperience,
            dataFieldsMap,
            logData,
            opName,
            res
        };
           (licenseValidation){
            return licenseValidation;
        }

        // mark insurance app submitted, set submitCount to 1 and save timestamp
        const now = insuranceApputils.makeSubmittedDate();
        insuranceApp.submittedDate = now;
        insuranceApp.submitCount = 1;
        insuranceApp.recordState = APP_STATE_SUBMITTED;

        // if Submit request includes any dataFieldValues, add them to the application
        if (req.body?.dataFieldValues && Array.isArray(req.body?.dataFieldValues)) {
            const dataFieldValues = req.body?.dataFieldValues;
            dataFieldValues.forEach((dataFieldValue) => {
                if (dataFieldValue.fieldCode){
                    dataFieldsMap.set(dataFieldValue.fieldCode, dataFieldValue);
                }
            });
        } else if (req.body?.dataFieldValues && !Array.isArray(req.body?.dataFieldValues)) {
            logger.warn(`wARN - ${opName} invalid dataFieldValues found in request body`, {
                correlationId: corrId,
            });
        }

// make sure "User Agreement" field has been set in the CAs application before trying to "submit" the application with CAs
        try {
            // update agreement authorization and consent
            let casUpdateResult = await ipaApiclient.updateApplicantSignedTimestamp(
                insuranceApp,
                dataFieldsMap,
                corrId,
                logData
            };
            if (appResultCode.RC_SUCCESS !== casUpdateResult.appResultCode) {
                insuranceApp.resultCode = casUpdateResult.appResultCode;
                // save resultCode in insuranceApp record
                await insuranceAppRepo.updateInsuranceAppResultCodeAsync(
                    corrId,
                    schema,
                    insuranceApp.insuranceAppId,
                    insuranceApp.resultCode,
                    insuranceApp.recordstate,
                    user
                };
                 // return 400 Bad Data with banner settings
                return responseBuilderwithAppResult.BadRequest(
                    res,
                     [casUpdateResult.apiError],
                    casUpdateResult.appResult
                };
            }

            // send "submit" request to Life systems via IPA
casUpdateResult = await ipaApiclient.submitApplication(insuranceApp, dataFieldsMap, corrId, logData);
            insuranceApp.resultCode = casUpdateResult.appResultCode;
            if (appResultCode.RC_SUCCESS === casUpdateResult.appResultCode) {
                insuranceApp.recordState = APP_STATE_SUCCESS;
            } else if (appResultCode.RC_PENDING === casUpdateResult.appResultCode) {
                insuranceApp.recordState = APP_STATE_PENDING;
            else {
                // save resultCode in insuranceApp record
                await insuranceAppRepo.updateInsuranceAppResultCodeAsync(
                    corrId,
                    schema,
                    insuranceApp.insuranceAppId,
                    insuranceApp.resultCode,
                    insuranceApp.recordstate,
                    user
                };
                // return 400 Bad Data with banner settings
                return responseBuilderwithAppResult.BadRequest(
                    res,
                     [casUpdateResult.apiError],
                    casUpdateResult.appResult
                };
            }
            logger.debug('Insurance App Stats:', {
                correlationId: corrId,
                resultCode: insuranceApp.resultCode,
                recordstate: insuranceApp.recordstate,
            });

            // check if need to return 400 Bad Data with redirect settings
const redirectResult = checkCasAppstatuses(insuranceApp, dataFieldsMap, corrId, logData);
            if (redirectResult){
                logger.debug('Submit Redirect Result Code', {
                    correlationId: corrId,
                    recordstate: insuranceApp.recordstate,
                    redirectResult,
                });
                return responseBuilderWithAppResult.BadRequest(res, [], redirectResult);
            }
        } catch (updateLifeError){
            logger.error(`ERRoR - Updating Life Systems: ${updateLifeError.message}`, {
                correlationId: corrId,
                actorId: user,
                tenantId,
                schema,
                error: updateLifeError,
            });

            return responseBuilder.InternalServerError(res);
        }

// clear any sensitive payment fields from our version of the application, now that theapplication has been successfully submitted to CAs
        dataFieldsMap.delete(dfi.EnteredBillingAccountNumber);
        dataFieldsMap.delete(dfi.EncryptedBillingAccountNumber);
        dataFieldsMap.delete(dfi.CreditCardPaymentTokenId);
        dataFieldsMap.delete(dfi.CreditCardPaymentCustomerReferenceNumber);
        dataFieldsMap.delete(dfi.CreditCardPaymentEncryptedReferenceNumber);
insuranceAppControllerUtils.reattachDataFieldsToInsuranceApplication(corrId,insuranceApp, dataFieldsMap);

        logger.debug('Save submitted Insurance App',  correlationId: corrId, insuranceApp });
const cnt = await insuranceAppRepo.updateInsuranceAppAsync(corrId, schema, insuranceApp, user, now);
        if (cnt !== 1){
logger.error(`ERRoR - ${opName}: Cannot update Insurance Application submittedDate and recordstate`, {
                correlationId: corrId,
                actorId: user,
                tenantId,
                schema,
                insuranceAppId,
            });
            return responseBuilder.InternalServerError(res);
        }

// build response (don't include "progress" or any segment data, do include decrypted lastFoursSN)
        const respBody = await insuranceAppControllerUtils.buildResponseFromInsuranceApp(
            corrId,
            insuranceApp,
            null, // sectionNumber
            null, // segmentNumber
            null, // segmentCode
            null, // dataFieldsMap
            false, // includeAllVisited
            true, // isConsumer
            false // underwritingstatusChanged
        };
// attach an AppResult structure to the Submit 200 response to indicate the resultCode,and redirect to Summary Page.
        logger.debug('Insurance App Stats:', {
            correlationId: corrId,
            resultCode: insuranceApp.resultCode,
            recordstate: insuranceApp.recordstate,
        });
        const appResult = new AppResult(insuranceApp.resultCode, 'Application Submitted');
        appResult.redirect = true;
appResult.redirectUrl = dataFieldsMap.get(dfi.StartAppUrlSuccessRedirect)?.value; //set the Success override redirect URL, if set for the application
        respBody.appResult = appResult;

        logger.debug('Submit App Response:', { correlationId: corrId, respBody );
return responseBuilder.Ok(res, await decryptInsuranceAppResponse(corrId, jwt, respBody));
    } catch (err){
        logger.error(`ERRoR - ${opName}: $lerr?.message ? err.message : err}`, {
            correlationId: corrId,
            actorId: user,
            tenantId,
            schema,
            insuranceAppId,
            error: err,
            errorCode: 'ERR_SUBMIT_APP',
        });
        return responseBuilder.InternalserverError(res);
    }
};

/**
* This method is used by both the Direct-To-Consumer and Agent-Assisted
  experiences to 'cancel' an insurance application. AA applications will NoT
  * have a session token generated for them and can only be read by agents from
  the same organization (checked via partner contract number in application
  data fields), while DTc applications require a session token that must match
  the one stored on the application record.
   @param req
   @param res
   @param appExperience
   @param opName
   @returns
*/
export const cancelInsuranceApp = async (
    reg: MicroserviceRequest,
    res: MicroserviceResponse,
    appExperience: AppExperience, // "DTc" or "AA"
    opName: string.
    logData: LogData
): Promise<MicroserviceResponse> => {
    const corrId = logData.correlationId as string;
    const tenantId = logData.tenantId as string;
    const insuranceAppId = logData.insuranceAppId as string;
    const schema = logData.schema as string;
    const user = (logData.agentId as string) ?? 'Trustage';
    const jwt = getJwt(req);
    const reason = req.query.reason as string;

    logData.reason = reason;

    try {
// if Insurance App does not exist for the specified consumer, in the tenant in the JwT, return 404
        const insuranceApp = await insuranceAppRepo.getConsumerInsuranceAppAsync(
            corrId,
            schema,
            insuranceAppId,
            tenantId,
            {}
        };

        if(!insuranceApp){
            logger.warn(`${opName} - could not find insurance app in db`, logData);
            return responseBuilder.NotFound(res);
        }

        // validate session or agent authentication and authorization to cancel this application
const authValidation = validateSessionAuthentication(appExperience, insuranceApp, logData, opName, res);
        if (authValidation){
            return authValidation;
        }

        if (insuranceApputils.isAppExpired(insuranceApp)) {
await insuranceAppRepo.updateInsuranceAppstateAsync(corrId, schema, insuranceApp, 'Expired', user);
            return responseBuilder.NotFound(res);
        }

        // if Insurance App not 'In Progress' or 'started', return 400
if (APP_STATE_IN_PROGRESS !== insuranceApp.recordState && APP_STATE_STARTED !== insuranceApp.recordstate){
            logger.warn(
`${opName} - Cannot cancel Insurance Application ${insuranceAppId}, state: ${insuranceApp.recordstate}, submitted:${insuranceApp.submittedDate}`,
                { correlationId: corrId, actorId: user, tenantId, schema, insuranceAppId }
            };
            // 400 Bad Request - The specified Insurance Application in no longer inprogress.
const appResult = new AppResult(appResultCode.RC_BAD_DATA, 'Application no longer In Progress');
            appResult.setBanner(
                bannerType.ERROR,
                true,
                'Application Timeout',
                'This application is no longer accessible.'
            };
            return responseBuilderWithAppResult.BadRequest(
                res,
                [
                    new ApiError(
                         'ERR_APPLICATION_CANNOT_CANCEL',
"The Insurance Application specified is not in a 'In Progress' state, allowing it to be canceled",
                         'insuranceAppId'
                    ],
                ],
                appResult
            };
        }

const dataFieldsMap = insuranceAppControllerUtils.buildMapFromInsuranceAppDataFields(corrId, insuranceApp);

        // validate agent organization authorization for AA experiences
        const orgValidation = validateAgentorganizationAuthorization(
            appExperience,
            dataFieldsMap,
            logData,
            opName,
            res
        };
           (orgValidation){
            return orgValidation;
        }

        // validate agent license authorization for AA experiences
        const licenseValidation = await validateAgentLicenseAuthorization(
            appExperience,
            dataFieldsMap,
            logData,
            opName,
            res
        };
        if ((licenseValidation){
            return licenseValidation;
        }

        const now = insuranceApputils.makeSubmittedDate();
        insuranceApp.recordState = APP_STATE_CANCELED;

        switch (reason?.toLowerCase()) {
            case 'no-rx-permission':
                insuranceApp.resultCode = appResultCode.RC_NO_RX_PERMISSION;
                break;
            case 'no-consent':
                insuranceApp.resultCode = appResultCode.RC_NO_CONSENT;
                break;
            case 'system-unavailable':
                insuranceApp.resultCode = appResultCode.RC_SYSTEM_UNAVAILABLE;
                break;
            case 'user-voided':
                insuranceApp.resultCode = appResultCode.RC_USER_VOIDED;
                break;
            default:
                insuranceApp.resultCode = appResultCode.RC_USER_CANCELED;
                break;
        }

const cnt = await insuranceAppRepo.updateInsuranceAppAsync(corrId, schema, insuranceApp, user, now);
        if (cnt !== 1){
            logger.error(`ERRoR - ${opName}: Cannot update Insurance Application recordstate`, {
                correlationId: corrId,
                actorId: user,
                tenantId,
                schema,
                insuranceAppId,
            });
            return responseBuilder.InternalServerError(res);
        }

        // send an update to CAs to close out the app
        if (reason?.toLowerCase() === 'no-rx-permission') {
            await ipaApiclient.updatePermissionsForCancelApp(insuranceApp, corrId, logData);
        }
           (reason?.toLowerCase() === 'user-voided') {
            await ipaApiclient.abandonApp(insuranceApp, dataFieldsMap, corrId, logData);
        }

        // build response (don't include "progress" or any segment data)
        const respBody = new InsuranceApplicationResponse();
        respBody.insuranceAppId = insuranceApp.insuranceAppId;

// attach an AppResult structure to the Submit 200 response to indicate the resultCode,and redirect to Summary Page.
        const appResult = new AppResult(insuranceApp.resultCode, 'Application Canceled');
        appResult.redirect = true;
appResult.redirectUrl = dataFieldsMap.get(dfi.StartAppUrlCancel)?.value; // default theredirect URL from the product spec
        const rxDeclineUrl = dataFieldsMap.get(dfi.StartAppUrlPrescriptionDecline)?.value;
        if (reason === 'No-Rx-Permission' && rxDeclineUrl) {
            appResult.redirectUrl = rxDeclineUrl;
            appResult.reason = 'Application Canceled - no Rx permission';
        }
        respBody.appResult = appResult;

return responseBuilder.Ok(res, await decryptInsuranceAppResponse(corrId, jwt, respBody));
    catch(err){
        logger.error(`ERRoR - ${opName}: ${err?.message ? err.message : err}`, {
            correlationId: corrId,
            actorId: user,
            tenantId,
            schema,
            insuranceAppId,
            error: err,
            errorCode: 'ERR_CANCEL_APP',
        });
        return responseBuilder.InternalServerError(res);
    }
};
