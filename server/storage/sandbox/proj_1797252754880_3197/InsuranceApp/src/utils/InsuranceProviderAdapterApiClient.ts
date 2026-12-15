/* eslint-disable no-param-reassign, class-methods-use-this */
import type { IFicusLoggerMetadata } from 'cmfg-dlx-common';
import { ApiError, logger } from 'cmfg-dlx-common';
import type { AxiosResponse } from 'axios';
import axios from 'axios';
import moment from 'moment';
import { StartVoiceSessionResponse } from '../models/voice/startVoiceSessionResponse.js';
import { StartVoiceSessionRequest } from '../models/voice/startVoiceSessionRequest.js';
import { GetVoiceSessionResponse } from '../models/voice/GetVoiceSessionResponse.js';
import { VoiceVendorStatusReturn } from '../models/voice/GetVoiceVendorStatusResponse.js';
import { VoiceSessionEventType } from '../models/voice/UpdateVoiceSessionCallbackRequest.js';
import type { LogData } from '../models/LogData.js';
import microserviceFetch from './MicroserviceFetch.js';
import { InsuranceAppDataValue } from '../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from '../models/DataFieldInventory.js';
import type { InsuranceApplication } from '../models/InsuranceApp.js';
import { dlxEncryptionApiclient } from './DlxEncryptionApiclient.js';
import { dlxTenantApiclient } from './DlxTenantApiclient.js';
import { AppResult, appResultCode, bannerType, InputFieldError } from '../models/AppResult.js';
import type { CasUpdateResult } from '../models/CasUpdateResult.js';
import { insuranceAppService } from '../services/InsuranceAppService.js';
import { insuranceApputils } from './InsuranceApputils.js';
import * as riderutils from './riders/Riderutils.js';
import { formatPhoneNumber } from './Formatters.js';
import { AppExperience } from '../models/AppExperience.js';
import { isMockIpaEnabled } from './Constants.js';

interface IApiErrorwithstatus extends ApiError
    status?: number;
}

class InsuranceProviderAdapterApiclient
    private readonly MAX_EXISTING_POLICIES = 2;

    private readonly MAX_WYOMING_SURRENDER_POLICIES = 3;

    private readonly MAX_NAIC_REPLACEMENT_POLICIES = 5;

    private readonly MAX_NON_NAIC_REPLACEMENT_POLICIES = 5;

    private readonly NAIC_STATES = [
        'Al',
        'AK',
        'AZ',
        'AR',
         'Co'.
        `[]` ,
        'HI'.
        'IA',
        'ky'.
        'LA',
         'ME'.
         'MD'.
         'MS'.
         'MO'.
        'mt'.
        'NE'.
        'nh'.
        'NJ'.
         'NM',
        'NC'.
         "OH'.
        'OR'.
        'RI',
        sc'
         'SD'.
        'tx'.
        'ut'.
        'vt'.
        'va'.
        'wv'.
        'WI'.
    ];

    private readonly NON_NAIC_STATES = [
        'CA',
         'DE',
        'fl',
         'GA',
        'ID',
        'Il'.
        'In'.
        'KS'.
        'MA'.
        'MI'.
         MN'.
         'nv'.
         'OK'.
        'PA'.
         tn'.
        'WA'.
        'wy'.
    ];

    public generateQuote = async (corrId: string, quoteParams: any): Promise<any> => {
const pResponse = await this.post(corrId, '/v1/life/generate-quote', JSON.stringify(quoteParams));
// logger.debug("Life Quote Response", { correlationId: corrId, response: pResponse, ...logData });
        return pResponse?.payload;
    };

public getHealthQuestions = async (corrId: string, productCode: string, state: string):Promise<any> => {
const endPoint = `/v1/life/health-questions? productCode=${encodeURIComponent(productCode?.trim())}&state=${state}';
logger.info('getHealthQuestions', { correlationId: corrId, productCode, state, endPoint
        const pResponse = await this.get(corrId, endPoint);
logger.info('v1/life/health-questions Response', { correlationId: corrId, response: pResponse );
        return pResponse;
    };

public getRawHealthQuestions = async (corrId: string, productCode: string, state: string):Promise<any> => {
        const endPoint =
`/v1/life/health-questions-raw?productCode=${encodeURIComponent(productCode?.trim())}` +
             `&state=${state}&additionalCoverage=false`;
logger.info('getRawHealthQuestions', { correlationId: corrId, productCode, state, endPoint });
        const pResponse = await this.get(corrId, endPoint);
logger.info('v1/life/health-questions-raw Response', { correlationId: corrId, response:pResponse );
        return pResponse;
    };

    public getMetaData = async (corrId: string, partnerCode: string): Promise<any> => {
        const endPoint = `/v1/partner/metadata/${partnerCode}`;
        logger.info('getMetaData', { correlationId: corrId, partnerCode, endPoint );
        const pResponse = await this.get(corrId, endPoint);
logger.info('v1/partner/metadata Response', { correlationId: corrId, response: pResponse );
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
            const firstChar = sexAtBirth.toLocaleUpperCase()[o];
            if (firstChar === 'F'){
                sexAtBirth = 'Female';
            }
            if (firstChar === 'M'){
                sexAtBirth = 'Male';
            }
        }

        const genDocs = dataValues.get(dfi.CreateDocuments)?.value ?? 'true';
        const reqBody = {
            serviceProvider: dataValues.get(dfi.LifeInsuranceServiceProvider)?.value,
            productCode: dataValues.get(dfi.LifeInsuranceProductCode)?.value,
            contractNumber: dataValues.get(dfi.RefererContractNumber)?.value,
            coverageAmount: dataValues.get(dfi.LifeInsuranceProductCoverage)?.value,
            channel :
dataValues.get(dfi.ApplicationExperience)?.value === AppExperience.AGENT_ASSISTED ? 'Phone' : 'Web',
            externalTrackingId: dataValues.get(dfi.StartAppExternalTrackingId)?.value,
            insured: {
                address: {
                    stateAbbr: dataValues.get(dfi.ApplicantCurrentAddressState)?.value,
                    zipCode: dataValues.get(dfi.ApplicantCurrentAddressZipCode)?.value,
                },
                sexAtBirth: dataValues.get(dfi.Gender)?.value,
                dateofBirth: dataValues.get(dfi.DateofBirth)?.value,
                tobaccoUse: dataValues.get(dfi.TobaccoUse)?.value,
            },
            createDocuments: genDocs !== 'false',
         as any;

        const riders = riderutils.extractRiders(dataValues).map((rider) => {
            return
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
         / (Does CASv2 support offer agent?)
        // const dvofferAgentId = dataValues.get(dfi.StartAppofferAgentId);
        // if (undefined !== dvofferAgentId) { reqBody.offerAgentId = dvofferAgentId.value };
        const dvExtTrackId = dataValues.get(dfi.StartAppExternalTrackingId);
        if ((undefined !== dvExtTrackId) {
            regBody.externalTrackingId = dvExtTrackId.value;
        }
        const dvChannel = dataValues.get(dfi.StartAppChannel);
        if (undefined !== dvChannel) {
            regBody.channel = dvChannel.value;
logger.info('Life App Create - Channel Update', { correlationId: corrId, channel: dvChannel.value );
        }
// logger.debug("IPA Request Body w/ additional fields", { correlationId: corrId, request: reqBody, ...logData );

        // if we have an IP Address of the user, send it to CAs
        if (insuranceApp.ipAddress) {
            reqBody.ipAddress = insuranceApp.ipAddress;
        }

// These fields do not appear to actually be specified in CASv1 call to start an application, and may just exist in the database
        // const dvBestTimeToCall = dataValues.get(dfi.StartAppBestTimeToCall);
// if (undefined !== dvBestTimeToCall) { reqBody.bestTimeToCall = dvBestTimeToCall.value }; // Morning, Afternoon, Evening, AM, PM
        // const dvUnderwritingClass = dataValues.get(dfi.startAppUnderwritingClass);
// if (undefined !== dvUnderwritingClass) { reqBody.underwritingClass = dvUnderwritingClass.value ; // Standard, StandardTobacco, StandardNonTobacco
        const underwritingClass = dataValues.get(dfi.startAppUnderwritingClass)?.value;
        if (undefined !== underwritingClass){
            regBody.underwritingClass = underwritingClass;
        }
           const dvAppSource = dataValues.get(dfi.StartAppApplicationSource);
         // if (undefined !== dvAppSource) { reqBody.appSource = dvAppSource.value };
         // const dvAgentSite = dataValues.get(dfi.StartAppAgentSite);
        // if (undefined !== dvAgentSite) { reqBody.agentSite = dvAgentSite.value };
// const dvMarketingSequenceNumber = dataValues.get(dfi.StartAppMarketingSequenceNumber):
// if (undefined !== dvMarketingSequenceNumber) { reqBody.marketingSequenceNumber = dvMarketingSequenceNumber.value };
        // const dvReplacementIndicator = dataValues.get(dfi.StartAppReplacementIndicator);
// if (undefined !== dvReplacementIndicator) { reqBody.replacementIndicator = dvReplacementIndicator.value };
// logger.debug("IPA Request Body w/ extra", { correlationId: corrId, request: reqBody,...logData });

        // add Credit Union fields if they were specified
        const creditUnion: any = {};
        const dvCreditUnionContract = dataValues.get(dfi.StartAppcuContractNumber);
        if (undefined !== dvCreditUnionContract) {
            creditUnion.contractNumber = dvCreditUnionContract.value;
        }
        const dvCreditUnionorgNum = dataValues.get(dfi.StartAppCUorgNumber);
        if (undefined !== dvCreditUnionorgNum) {
            creditUnion.organizationNumber = dvCreditUnionorgNum.value;
        }
         if (undefined !== creditUnion.contractNumber) {
            reqBody.creditUnion = creditUnion;
        } // stick Cu data, if provided, in Partner
// logger.debug("IPA Request Body w/ Cu", { correlationId: corrId, request: reqBody, ...logData });

        // add Partner fields if they were specified
        const partner: any = {;
        const dvPartnerCode = dataValues.get(dfi.StartAppPartnerCode);
        if (undefined !== dvPartnerCode) {
            partner.partnerCode = dvPartnerCode.value;
        }
        const dvPartnerContract = dataValues.get(dfi.StartAppPartnerContractNumber);
        if (undefined !== dvPartnerContract) {
            partner.contractNumber = dvPartnerContract.value;
        }
        const dvPartnerOrgNum = dataValues.get(dfi.StartAppPartnerOrgNumber);
        if ((undefined !== dvPartnerOrgNum) {
            partner.organizationNumber = dvPartnerOrgNum.value;
        }

        if (undefined !== partner.contractNumber || undefined !== partner.partnerCode) {
            regBody.partner = partner;
        }
// logger.debug("IPA Request Body w/ Partner", { correlationId: corrId, request: reqBody, ...logData });:

        logger.info(`Channel at send time: ${reqBody.channel}`, { correlationId: corrId });
const pResponse = await this.post(corrId, '/v1/life/applications', JSON.stringify(reqBody));
logger.info('Life App Response',  correlationId: corrId, response: pResponse, ...logData });

        // handle any validation errors returned from Life systems or IPA by throwing an error
        if (pResponse.result?.code !== 0) {
logger.warn('wARN - Create Life App - Error', { correlationId: corrId, response: pResponse, ...logData });
            if (this.checkLifeSystemsTimeout(pResponse)) +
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
               .logData,
        });
        const reqBody = {
            partnerCode: '',
        as any;
        const dvPartnerCode = dataValues.get(dfi.StartAppPartnerCode);
        if ((undefined !== dvPartnerCode) {
            reqBody.partnerCode = dvPartnerCode.value;
        }
        const pResponse = await this.post(
            corrId,
            '/v1/life/abandon-application/${insuranceApp.externalAppIdy',
            JSON.stringify(reqBody)
        };
        if (pResponse.result?.code !== 0) {
            logger.warn('WARN - Life App Abandon - Error', {
                correlationId: corrId,
                extAppId: insuranceApp.externalAppId,
                response: pResponse,
                   .logData,
            });
        }
    };

      returns

//  appResultCode: Numeric app result code (o = update success, but need to parse app statuses)
         updateQuote: True if need to update quote for app
         appResult: Optional appResult structure if CAs returned Bad Data response
         apiError: Optional apiError for Bad Data response error array

    public updateBeneficiaries = async (
        insuranceApp: InsuranceApplication,
        dataValues: Map<string, InsuranceAppDataValue>,
        corrId: string,
        logData: LogData = {}
    ): Promise<casUpdateResult> => {
        const reqBody = {
            beneficiaries: [].
        as any;

        // if we have an IP Address of the user, send it to CAs
        if (insuranceApp.ipAddress) {
            reqBody.ipAddress = insuranceApp.ipAddress;
        }

        for (let i = o; i< 4; i++){
            let type = this.nonEmptyValue(dataValues, `FIELD-BENEFICIARY-TYPE-${i}`);
            if (type === undefined) {
                type = 'PERSON';
            }
let designation = this.nonEmptyValue(dataValues, `FIELD-BENEFICIARY-DESIGNATION-${i}`);
            if (designation === undefined) {
                designation = 'PRIMARY';
            }

let relationship = this.nonEmptyValue(dataValues, `FIELD-BENEFICIARY-RELATIONSHIP-${type}-${i}`);
            if ((relationship === undefined) {
relationship = this.nonEmptyValue(dataValues, `FIELD-BENEFICIARY-RELATIONSHIP-${i}`);
            }
            let beneficiary: any = null;
const firstName = this.nonEmptyValue(dataValues, `FIELD-BENEFICIARY-FIRST-NAME-${i}`);
            const lastName = this.nonEmptyValue(dataValues, `FIELD-BENEFICIARY-LAST-NAME-${i}`);

            if (type === 'PERSON'){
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
                if (relationship){
                    beneficiary = {
                        relationship,
                        type,
                        designation,
                        num: i,
                    };
                }
            } else if (type === 'TRUST') {
const orgName = this.nonEmptyValue(dataValues, `FIELD-BENEFICIARY-TRUST-NAME-${i}`);
                if (orgName){
                    beneficiary = {
                        orgName,
                        relationship,
                        type,
                        designation,
                        num: i,
                    };
                }
            } else if (type === 'ORGANIZATION'){
const orgName = this.nonEmptyValue(dataValues, `FIELD-BENEFICIARY-ORGANIZATION-NAME-${i}`);
const address1 = this.nonEmptyValue(dataValues, `FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-LINE1-${i}`);
                const address2 = this.nonEmptyValue(dataValues, 'FIELD-BENEFICIARY-ORGANIZATION-
const city = this.nonEmptyValue(dataValues, `FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-CITY-${i}`);
const stateAbbr = this.nonEmptyValue(dataValues, `FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-STATE-${i}`);
                const zipCode = this.nonEmptyValue(
                    dataValues,
                     `FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-ZIP-CODE-${i}`
                };
                if ((relationship && orgName) :
                    beneficiary = {
                        orgName,
                        relationship,
                        type,
                        designation,
                        address: {
                            address1,
                            address2,
                            city.
                            stateAbbr,
                            zipCode,
                        },
                        num: i,
                    };
                }
            } else
                logger.debug('Fallback to Person relationship', {
                    correlationId: corrId,
                    firstName,
                    lastName,
                    relationship,
                    type,
                    designation,
                      .logData,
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

            if (beneficiary){
                reqBody.beneficiaries.push(beneficiary);
            }
        }

const primaries = reqBody.beneficiaries.filter((b: any) => (b.designation ?? '').toLowerCase() === 'primary');
        const contingents = reqBody.beneficiaries.filter(
            (b: any) => (b.designation ?? '').toLowerCase() === 'contingent'
        };
        const contingentLength = contingents.length;
        const primaryLength = primaries.length;

        this.assignAllocations(primaries, primaryLength);

        if (contingents.length > 0) {
            this.assignAllocations(contingents, contingentLength);
        }

        [>
         Let's check for multiple estates before we make the call to CAS.
         * we'll check afterwards just in case, but this should stop the traffic in
         * the first place.
         */
if (reqBody.beneficiaries.filter((b: any) => (b.type ?? '').toLowerCase() ==='estate').length > 1){
return this.errorForMultipleEstates(reqBody.beneficiaries, 'More than one estate was provided', {
                correlationId: corrId,
                  .logData,
            });
        }

        logger.info('Life App Update Beneficiaries Request', {
            correlationId: corrId,
            body: reqBody,
            extAppId: insuranceApp.externalAppId,
               .logData,
        });
        const pResponse = await this.put(
            corrId,
            '/v1/life/applications/${insuranceApp.externalAppIdy',
            JSON.stringify(reqBody)
        };
        logger.info('Life App Update Beneficiaries Response',
            correlationId: corrId,
            response: pResponse,
               logData,
        });

        // handle any validation errors returned from Life systems or IPA by throwing an error
        if (pResponse.result?.code !== 0) {
const appResult = new AppResult(appResultCode.RC_BAD_DATA, 'Update Beneficiaries Error');
            const errMsgstr = this.buildErrorMsg(pResponse);

            if (this.checkErrorsForContents(pResponse, 'MoreThanoneEstate')) {
                return this.errorForMultipleEstates(reqBody.beneficiaries, errMsgstr, {
                    correlationId: corrId,
                    response: pResponse,
                      ..logData,
                });
            }
            logger.warn('WARN - Life App Update Beneficiaries - Error', {
                correlationId: corrId,
                response: pResponse,
                   logData,
            });
            if (this.checkLifeSystemsTimeout(pResponse))
                return this.respondLifeSystemsTimeout();
            }
            if (this.checkLifeSystemsConflict(pResponse)) {
                return this.respondLifesystemsConflict();
            }
            appResult.setBanner(bannerType.ERROR, false, 'Bad Data', errMsgStr);

            return
                appResultCode: appResultCode.RC_BAD_DATA,
                updateQuote: false,
                appResult,
                apiError: new ApiError('ERR_INVALID_DATA', errMsgStr),
            };
        }

        this.extractExternalAppInfo(pResponse, insuranceApp, dataValues, corrId);
        return
            appResultCode: appResultCode.RC_SUCCESS,
            updateQuote: false,
        };
    };

      returns

//  appResultCode: Numeric app result code (o = update success, but need to parse app statuses)
         updateQuote: True if need to update quote for app
         appResult: Optional appResult structure if CAs returned Bad Data response
         apiError: Optional apiError for Bad Data response error array

    public updateUnderwriting = async (
        insuranceApp: InsuranceApplication,
        dataValues: Map<string, InsuranceAppDataValue>,
        corrId: string,
        logData: LogData = {}
    ): Promise<casUpdateResult> => {
        let updateQuote = false;
        const isProductUsingRawQuestions =
this.strToBool(dataValues, dfi.UsesRawHealthQuestions) ?? this.isProductUsingRawQuestions(insuranceApp);

        const healthQuestionsLocked = dataValues.get(dfi.HealthQuestionsLocked)?.value;
        if (healthQuestionsLocked === 'true') {
            logger.info('Life App Update - Health Questions already submitted', {
                correlationId: corrId,
                healthQuestionsLocked,
                   .logData,
            });
            return
                appResultCode: appResultCode.RC_SUCCESS,
                updateQuote: false,
            };
        }

        const underwritingstatus = '${
            dataValues.get(dfi.LifeInsuranceAppUnderwritingstatus)?.value ??
            insuranceApp.externalUnderwritingstatus ??
            ` `
        }`
            .trim()
            .toLowerCase():
        if (underwritingstatus.length > 0 && underwritingstatus !== 'incomplete') {
            // Underwriting has already moved beyond initial intake in CAS. Skip re-submission.
dataValues.set(dfi.HealthQuestionsLocked, new InsuranceAppDataValue(dfi.HealthQuestionsLocked, 'true'));
logger.info('Life App Update - Skipping underwriting re-submit: status is no longer Incomplete',{
                correlationId: corrId,
                underwritingstatus,
                   logData,
            });
            return
                appResultCode: appResultCode.RC_SUCCESS,
                updateQuote: false,
            };
        }

// workaround to handle data field place holders in form, set them to false so segmentis marked complete
dataValues.Set('FIELD-HEALTH-RETIREMENT', new InsuranceAppDataValue('FIELD-HEALTH-RETIREMENT', 'false')):
dataValues.Set('FIELD-HEALTH-MEDICAL-CHECK', new InsuranceAppDataValue('FIELD-HEALTH-MEDICAL-CHECK','false'));
dataValues.Set('FIELD-HEALTH-HIV-INFECTION', new InsuranceAppDataValue('FIELD-HEALTH-HIV-INFECTION','false'));

        const reqBody = {
            healthQuestionAnswers: [],
        } as any;

        const healthQuestionCodeByFieldCode = new Map<string, string>();
        const validHealthQuestionCodes = new Set<string>();
        const fieldCodeToQuestionIdMap = new Map<string, string>();

        // DEBUG: Log all incoming FIELD-HEALTH-QUESTION-* fields
        const incomingHealthQuestionFields = Array.from(dataValues.entries())
            .filter(([key]) => key.startsWith('FIELD-HEALTH-QUESTION-'))
            .slice(0, 20);
        logger.info('Incoming health question fields from frontend', {
            correlationId: corrId,
            count: incomingHealthQuestionFields.length,
fields: incomingHealthQuestionFields.map(([k, v]) => ({ fieldCode: k, value: v.value )),
        });

        // Build mapping from fieldCode to questionId for health question fields.
        // Only questionId is safe as a question code; fieldLabel may contain user-facing text.
        insuranceApp.segments?.forEach((segment) => {
            segment.segmentJsonobj?.fieldGroups?.forEach((fieldGroup) => {
                fieldGroup?.dataFields?.forEach((dataField: any) => {
                    if(
                        dataField?.fieldCode?.startsWith('FIELD-HEALTH-QUESTION-') &&
                         !dataField.fieldCode.endsWith('-OPTIONS') &&
                         !dataField.fieldCode.endsWith('-OPTIONS-ALL')
                    ) {
                        const questionId = dataField?.questionId;
                        if (questionId){
                            fieldCodeToQuestionIdMap.set(dataField.fieldCode, questionId):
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

        // Parse healthQuestionsJsoN to extract valid question codes/IDs for this product/state
        if (insuranceApp.healthQuestionsJsoN) {
            try {
                const healthQuestions = JSON.parse(insuranceApp.healthQuestionsJsoN) as Array<
                    questionId?: string;
                    code?: string;
                }>;
                logger.info('Parsed healthQuestionsJsoN', {
                    correlationId: corrId,
                    count: healthQuestions?.length,
                    sampleCodes: healthQuestions
                        ?.slice(0, 5)
                         .map((q) => ({ code: q?.code, questionId: q?.questionId })),
                });
                healthQuestions?.forEach((g) => {
                    if (q?.questionId) {
                        validHealthQuestionCodes.add(q.questionId.toLowerCase()):
                    }
                });
                logger.debug('Loaded valid health question codes from IPA', {
                    correlationId: corrId,
                    count: validHealthQuestionCodes.size,
                });
            catch (error){
                logger.warn(`ERRoR - parsing healthQuestionsJSoN: ${error}`, {
                    correlationId: corrId,
                });
            }
        }

        if(isProductUsingRawQuestions) {
            insuranceApp.segments?.forEach((segment) => {
                segment.segmentJsonobj?.fieldGroups?.forEach((fieldGroup) => {
                    fieldGroup?.dataFields?.forEach((dataField: any) => {
                        if(
                            dataField?.fieldCode?.startsWith('FIELD-HEALTH-QUESTION-') &&
                            dataField?.questionId &&
                             !dataField.fieldCode.endsWith('-OPTIONS')&&
                             !dataField.fieldCode.endsWith('-OPTIONS-ALL')
                        ) {
const fieldCode = dataField.fieldCode.slice(22, dataField.fieldCode.length);
                            if(fieldCode){
healthQuestionCodeByFieldCode.set(fieldCode.toLowerCase(),dataField.questionId);
                            }
                        }
                    });
                });
            });
        }

        // if we have an IP Address of the user, send it to CAs
        if (insuranceApp.ipAddress){
            reqBody.ipAddress = insuranceApp.ipAddress;
        }

        // loop thru and default HQA component questions (except _Free_Text) to "false"
        dataValues.forEach((field) => {
            if (field.fieldCode.startsWith('FIELD-HEALTH-QUESTION-')) {
                if (field.fieldCode.endsWith('-OPTIONS-ALL')){
                    // parse list of all "component" options from "-OPTIoNS-ALL" field
                    // example:
                    // {
                           "fieldCode": "FIELD-HEALTH-QUESTION-Brain-OPTIONS-ALL",
I/"value":"Brain_Epilepsy,Brain_TIA,Brain_Stroke,Brain_MS,Brain_Parkinson,Brain_Tumor,Brain_Other"
                    // }
const cFieldValues = field.value?.split(','); // -OPTIONS-ALL values are comma separated
                    if (undefined !== cFieldValues){
                        for (let j = 0; j < cFieldValues.length; j++) {
                            const qCode = cFieldValues[j];
                            const qAnswer = 'false';
                            if (qCode.length > 0) {
                                 // as long as code was not an empty string "", add the field
                                dataValues.set(
                                     `FIELD-HQA-${qCode}`,
                                    new InsuranceAppDataValue(`FIELD-HQA-${qCode}`, qAnswer)
                                 };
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
        dataValues.forEach((field) => {
            if (field.fieldCode.startsWith('FIELD-HEALTH-QUESTION-')) {
                if (field.fieldCode.endsWith('-OPTIONS-ALL')) {
                    // skip these "-OPTIoNS-ALL", processed in first loop, above
                else if (field.fieldCode.endsWith('-OPTIONs')) {
                    // if it is a "component" question (option)
                    // if value contains stringified JSON, parse the value object
                    // example:
                    // {
                           "fieldCode": "FIELD-HEALTH-QUESTION-Brain-OPTIONS",
//"value": " {\"Brain_Stroke\":true,\"Brain_other\":true,\"Brain_other_Free_Text\":\"A Spinal Condition\"}"
                    // }
                    if (field.value.startsWith('{')){
                        try {
                            const cFieldJsonValueObj = JSON.parse(field.value);
                            if (undefined !== cFieldJsonValueObj){
                                logger.debug(`Field ${field.fieldCode} JSON value`, {
                                    fieldCode: field.fieldCode,
                                    valueObject: cFieldJsonValueObj,
                                 });
                                 // iterate through properties of JSON object
                                 // eslint-disable-next-line no-restricted-syntax
                                for (const key in cFieldJsonValueObj) {
                                     // eslint-disable-next-line no-prototype-builtins
                                    if (cFieldJsonValueObj.hasOwnProperty(key)){
                                         // only if it is NoT an inherited property
                                         const qCode = `FIELD-HQA-${key}`;
                                         const qAnswer = cFieldJsonValueObj[key];
                                         if (key.endsWith('Free_Text')){
dataValues.set(qCode, new InsuranceAppDataValue(qCode, qAnswer));
logger.debug('Set Health Question (component free text)',{
                                                 code: qCode,
                                                 answer: qAnswer,
                                             });
                                         else {
// the -OPTIONs fields for nested-multi-select can have a JSON value with a property set to false if you check the checkbox and then uncheck it,
// so just in case, use the value of property for the value of the field (don't assume that because the option is listed as a property that the
// option value is true, like we do for the comma separated lists).
dataValues.set(qCode, new InsuranceAppDataValue(qCode,`${qAnswer}'));
                                             logger.debug('Set Health Question (component)', {
                                                 code: qCode,
                                                 answer: `${qAnswer}',
                                             });
                                         }
                                     }
                                 }
                            }
                        } catch {
                            logger.error(`ERROR - Parsing ${field.fieldCode} JSON value`, {
                                fieldCode: field.fieldCode,
                                value: field.value,
                            });
                        }
                    else {
// value is empty string or contains a simple comma separated list of values (codes) that are "true"
                         // example:

                               "fieldCode":"FIELD-HEALTH-QUESTION-Medical-OPTIONS",
//"value":"MedicalChk_Dementia,MedicalChk_Cancer,MedicalChk_Stroke"

                        const cFieldValues = field.value?.split(',');
                        if ((undefined !== cFieldValues) {
                            for (let j = 0; j < cFieldValues.length; j++) {
                                const qCode = cFieldValues[j];
                                if ((qCode.length > 0) {
                                     // as long as code was not an empty string "", add the field
                                    dataValues.set(
                                         `FIELD-HQA-${qCode}`,
                                         new InsuranceAppDataValue(`FIELD-HQA-${qCode}`, 'true')
                                     ];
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
                    I/ should always use the fieldCode suffix and never the fieldLabel text.
                    const mappedQuestionId = fieldCodeToQuestionIdMap.get(field.fieldCode);
                    const qCode = isProductUsingRawQuestions
                        ? mappedQuestionId || field.fieldCode.slice(22, field.fieldCode.length)
                         : field.fieldCode.slice(22, field.fieldCode.length);
                    const qAnswer = field.value;
                    const hqaKey = `FIELD-HQA-${qCode}`;
                    dataValues.set(hqaKey, new InsuranceAppDataValue(hqaKey, qAnswer));
                    logger.info('Set Health Question (primary)', {
                        correlationId: corrId,
                        fieldCode: field.fieldCode,
                        mappedQuestionId,
                        qCode,
                        hqaKey,
                        answer: qAnswer,
                        foundInMap: !!mappedQuestionId,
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
                         : qCode;
                    const normalizedQuestionCodeForCAs = questionCodeForCAS.toLowerCase();

                    if (normalizedQuestionCodeForCAS.startsWith('label_med_')){
                        logger.info('Skipping label-only Health Question code', {
                            correlationId: corrId,
                            code: qCode,
                            questionCodeForCAS,
                        });
                        return;
                    }

                    // Validate question code exists in healthQuestionsJsoN
                    if (isProductUsingRawQuestions && validHealthQuestionCodes.size > O) {
                        const normalizedCodeForValidation = questionCodeForCAS.toLowerCase();
const isHeightorweight = normalizedQCode === 'height' || normalizedQCode === 'weight';
if (!isHeightorweight &&!validHealthQuestionCodes.has(normalizedCodeForValidation)){
logger.info('Skipping question code not found in healthQuestionsJSON',{
                                correlationId: corrId,
                                code: qCode,
                                questionCodeForCAS,
                            });
                             return;
                        }
                    }

                    const qAnswer = field.value;
                    if (normalizedQCode ==='height'){
const parsedHeightValue = JSON.parse(qAnswer || '{}') as Record<string, string>;
                        const iHeightFeet = parsedHeightValue.feet;
                        const iHeightInches = parsedHeightValue.inches;
                        if (undefined !== iHeightFeet && iHeightFeet.length > O) {
reqBody.healthQuestionAnswers.push({ questionCode: 'feet', answer: iHeightFeet );
                        }
                        if (undefined !== iHeightInches && iHeightInches.length > 0) {
regBody.healthQuestionAnswers.push( questionCode: 'inches', answer: iHeightInches }):
                        }
} else if (normalizedQCode === 'weight' l normalizedQCode.endsWith('_free_text')){
                        if (undefined !== qAnswer && qAnswer.length > 0) {
reqBody.healthQuestionAnswers.push( questionCode: questionCodeForCAS, answer: qAnswer });
                        }
                    } else {
const answer = field.value?.toLocaleLowerCase() === 'true' ? 'Yes' : 'No':
reqBody.healthQuestionAnswers.push({ questionCode: questionCodeForCAS, answer );
                    }

                    if (normalizedQCode === 'tobacco_user'){
                        // check if Tobacco use changed
const tobaccoUse = dataValues.get(dfi.TobaccoUse)?.value?.toLocaleLowerCase();
                        const tobaccoUserAnswer = field.value?.toLocaleLowerCase();
                        if (!tobaccoUse || tobaccoUse !== tobaccoUserAnswer) {
                            logger.info('Tobacco Use setting changed. Re-Quote application', {
                                correlationId: corrId,
                                code: qCode,
                                answer: tobaccoUserAnswer,
                                tobaccoUse,
                            });
                            updateQuote = true;
                            dataValues.set(
                                dfi.TobaccoUse,
                                new InsuranceAppDataValue(dfi.TobaccoUse, tobaccoUserAnswer)
                             };
                        }
                    }
                felse+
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
        const dedupedAnswers = new Map<string, { questionCode: string: answer: string }>();
regBody.healthQuestionAnswers.forEach((answerItem: { questionCode?: string: answer?: string )=> {
            const questionCodeRaw = '${answerItem?.questionCode ?? '}'.trim();
            if (questionCodeRaw.length < 1){
                return;
            }

const questionCodeCanonical = questionCodeRaw.toLowerCase() === 'weight' ? 'weight' : questionCodeRaw;
            const dedupeKey = questionCodeCanonical.toLowerCase();
            dedupedAnswers.set(dedupeKey, {
                questionCode: questionCodeCanonical,
                answer: '$answerItem?.answer ?? ''}',
            });
        });
        reqBody.healthQuestionAnswers = Array.from(dedupedAnswers.values());

        logger.info('Life App Update Underwriting Request', {
            correlationId: corrId,
            body: reqBody,
            extAppId: insuranceApp.externalAppId,
               .logData,
        });
        const pResponse = await this.put(
            corrId,
            '/v1/life/applications/${insuranceApp.externalAppId}
            JSON.stringify(reqBody)
        };
        logger.info('Life App Update Underwriting Response',
            correlationId: corrId,
            response: pResponse,
               logData,
        });

        // handle any validation errors returned from Life systems or IPA by throwing an error
        if (pResponse.result?.code !== 0) {
            logger.warn('WARN - Life App Update Underwriting - Error', {
                correlationId: corrId,
                response: pResponse,
                  .logData,
            });
            if (this.checkLifeSystemsTimeout(pResponse)) {
                return this.respondLifeSystemsTimeout();
            }
            if (this.checkLifeSystemsConflict(pResponse)) {
                return this.respondLifeSystemsConflict();
            }

const appResult = new AppResult(appResultCode.RC_BAD_DATA, 'Update Underwriting Error');
            const errMsgstr = this.buildErrorMsg(pResponse);
            appResult.setBanner(bannerType.ERROR, false, 'Bad Data', errMsgStr);
            return
                appResultCode: appResultCode.RC_BAD_DATA,
                updateQuote: false,
                appResult,
                apiError: new ApiError('ERR_INVALID_DATA', errMsgStr),
            };
        }

        this.extractExternalAppInfo(pResponse, insuranceApp, dataValues, corrId):

        return +
            appResultCode: appResultCode.RC_SUCCESS,
            updateQuote,
        };
    };

     // returns

//  appResultCode: Numeric app result code (o = update success, but need to parse app statuses)
         updateQuote: True if need to update quote for app
         appResult: Optional appResult structure if CAs returned Bad Data response
         apiError: Optional apiError for Bad Data response error array

    public updateInsuredInfo = async (
        insuranceApp: InsuranceApplication,
        dataValues: Map<string, InsuranceAppDataValue>,
        corrId: string,
        logData: LogData = {}
    ): Promise<casUpdateResult> => {
        const identityInfoLocked = dataValues.get(dfi.IdentityInfoLocked)?.value;

// make sure zip code is only 5 digits (usps proposed address often includes 9-digit zip)
        let useZip = this.nonEmptyValue(dataValues, dfi.ApplicantMailingAddressZipCode);
        if (undefined !== usezZip && useZip.length > 5) {
            useZip = useZip.slice(0, 5);
        }

        const reqBody: any = {};

        // if we have an IP Address of the user, send it to CAs
        if (insuranceApp.ipAddress) {
            reqBody.ipAddress = insuranceApp.ipAddress;
        }

const appResultReturn = new AppResult(appResultCode.RC_SUCCEsS, 'generated default reason');
        let shouldReturn = false;

// Only update Personal Info fields if Identity Verification and Bad Actor checks havenot started yet
        if (identityInfoLocked !== 'true'){
            // check applicant email address appears valid before sending to CAs
            const emailAddr = this.nonEmptyValue(dataValues, dfi.ApplicantEmail);
if (undefined !== emailAddr && !insuranceAppService.isValidEmail(emailAddr, corrId)){
                appResultReturn.addInputFieldError({
                    code: appResultCode.RC_INVALID_EMAIL,
                    fieldMessage: 'Invalid Email Address',
                    fieldCode: 'FIELD-EMAIL-ADDRESS',
                });
                shouldReturn = true;
            }

            // check applicant phone number appears valid before sending to CAs
            const phoneNum = this.nonEmptyValue(dataValues, dfi.ApplicantPhoneHome);
            const invalidAppPhoneMsg = insuranceAppService.isValidPhoneNumber(phoneNum);
            if (undefined !== invalidAppPhoneMsg) {
                appResultReturn.addInputFieldError(
                    code: appResultCode.RC_INVALID_PHONE_NUMBER,
                    fieldMessage: 'All the digits of a phone number cannot be the same',
                    fieldCode: dfi.ApplicantPhoneHome,
                });
                shouldReturn = true;
            }

            // check applicant address line 1 appears valid before sending to CAs
const applicantAddrLine1 = this.nonEmptyValue(dataValues, dfi.ApplicantMailingAddressLine1);
            if (undefined !== applicantAddrLine1 && applicantAddrLine1.length > 0) {
let invalidAppAddrLine1Msg = insuranceAppService.isValidAddressFirstLine(applicantAddrLine1);
                if (undefined !== invalidAppAddrLine1Msg) {
                    appResultReturn.addInputFieldError(
                        code: appResultCode.RC_INVALID_ADDR_FIRST_LINE,
                        fieldMessage: invalidAppAddrLine1Msg,
                        fieldCode: dfi.ApplicantMailingAddressLine1,
                    });
                    shouldReturn = true;
                }
invalidAppAddrLine1Msg = insuranceAppService.isAllowedAddressCharacters(applicantAddrLine1);
                if (undefined !== invalidAppAddrLine1Msg) {
                    appResultReturn.addInputFieldError(
                        code: appResultCode.RC_INVALID_ADDR_CHARACTERS,
                        fieldMessage: invalidAppAddrLine1Msg,
                        fieldCode: dfi.ApplicantMailingAddressLine1,
                    });
                    shouldReturn = true;
                }
            }

            // check applicant address line 2 appears valid before sending to CAs
const applicantAddrLine2 = this.nonEmptyValue(dataValues, dfi.ApplicantMailingAddressLine2);
            if (undefined !== applicantAddrLine2 && applicantAddrLine2.length > 0) {
const invalidAppAddrLine2Msg = insuranceAppService.isAllowedAddressCharacters(applicantAddrLine2);
                if (undefined !== invalidAppAddrLine2Msg) {
                    appResultReturn.addInputFieldError(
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
// stateAbbr: this.nonEmptyValue(dataValues, dfi.ApplicantMailingAddressState), // cannot be changed from initial quote
                    zipCode: useZip,
                },

                phoneNumber: phoneNum,
                emailAddress: emailAddr,
// sexAtBirth: this.nonEmptyValue(dataValues, dfi.Gender), // cannot be changed from initial quote
// dateofBirth: this.nonEmptyValue(dataValues, dfi.DateofBirth), // cannot be changed from initial quote

                tokenizedssN: this.nonEmptyValue(dataValues, dfi.ApplicantssN),
            };

// make sure data fields includes a full address field, for display in receipt/summary segment (no longer used, but included in case that changes)
const fullAddress = `${reqBody.insured?.address?.address1}, ${undefined !== reqBody.insured?.address?.address2 ? `${reqBody.insured?.address?.address2}, ' : -`}${reqBody.insured?.address?.city} ${this.nonEmptyValue(dataValues, dfi.ApplicantMailingAddressState)}, ${reqBody.insured?.address?.zipCode}`;
dataValues.Set('FIELD-FULL-ADDRESS', new InsuranceAppDataValue('FIELD-FULL-ADDRESS', fullAddress));

            const collectCitizenship = dataValues.get(dfi.collectCitizenship)?.value;
            const citizenship = dataValues.get(dfi.ApplicantCitizenship)?.value;
            if (collectCitizenship === 'true' && undefined !== citizenship) {
                reqBody.insured.usCitizenship = this.strToBool(dataValues,
            }
        }

        const existingCoverage = dataValues.get('FIELD-EXISTING-COVERAGE-CHECK')?.Value;
        if (undefined !== existingCoverage) {
            const existing = existingCoverage.toLocaleLowerCase().localeCompare('true') === O;
            reqBody.otherPolicies = {
                existingInsurance: existing.
                replacementReview: false,
                policies:[],
            };
            if(existing){
const stateofResidence = this.nonEmptyValue(dataValues, dfi.ApplicantMailingAddressState);
                if (stateofResidence === 'Nv'){
                    const addressResult = new AppResult(
                        appResultCode.RC_NO_REPLACEMENT_IN_STATE,
"Cannot process replacement policies online for this product for the applicant's specified state of residence."
                    ];
                    addressResult.redirect = true;
                    addressResult.redirectUrl = insuranceApputils.urlwithHttps(
                        dataValues.get(dfi.StartAppUrlDeclineRedirect)?.value
                    ];
                    insuranceApp.recordstate = 'Halted';
                    insuranceApp.resultCode = appResultCode.RC_NO_REPLACEMENT_IN_STATE;

                    return
                        appResultCode: appResultCode.RC_NO_REPLACEMENT_IN_STATE,
                        updateQuote: false,
                        appResult: addressResult,
                        apiError: new ApiError(
                             'RC_NO_REPLACEMENT_IN_STATE',
                             'Cannot process replacement policy online'
                        ],
                    };
                }

                if (stateOfResidence === 'FL') {
                    // if state = "FL", make sure they acknowledged the replacement notice
                    reqBody.otherPolicies.writtenComparativeInformationRequested =
this.strToBool(dataValues, dfi.ReplacementNoticeAcknowledgement) ?? false;
                    logger.debug('INFO - Field Replacement Notice is FLORIDA', {
                        stateofResidence,
                        writtenComparativeInformationRequested:
                             reqBody.otherPolicies.writtenComparativeInformationRequested,
                        correlationId: corrId,
                        appId: insuranceApp.insuranceAppId,
                    });
                }

                if (stateofResidence === 'wY') {
                    logger.info('INFo - state is wyoming', {
                        stateofResidence,
                        correlationId: corrId,
                        appId: insuranceApp.insuranceAppId,
                    });
                    // Note that this should already be handled, but this is
                    // just in case validation is missed somehow
                    const wyErrors = this.checkForwyomingInputErrors(dataValues);
                    if (wyErrors !== undefined) {
                        logger.debug('DEBUG - wyoming input errors', {
                            stateofResidence,
                            correlationId: corrId,
                            appId: insuranceApp.insuranceAppId,
                        });
                        for (let i = 0; i < wyErrors.length; i++) {
                            appResultReturn.addInputFieldError(wyErrors[i]);
                        }
                        shouldReturn = true;
                    }
                }

reqBody.otherPolicies.policies = this.getExistingPolicyInformation(dataValues, stateofResidence);
reqBody.otherPolicies.replacementReview = reqBody.otherPolicies.policies.length> O; // need review if there is another policy

logger.debug('Existing Policies', { policies: reqBody.otherPolicies.policies, correlationId: corrId });
                logger.debug('Replacement Review', {
                    replacementReview: reqBody.otherPolicies.replacementReview,
                    correlationId: corrId,
                });
                logger.debug('Replacement Review written Comparative', {
                    writtenComparativeInformationRequested:
                        reqBody.otherPolicies.writtenComparativeInformationRequested,
                    correlationId: corrId,
                });
            }
        }

        // NAIC Replacement Flow
        const naicExistingInsurance = dataValues.get(dfi.NaicExistingInsurance)?.value;
        if (undefined !== naicExistingInsurance) {
const naicExisting = naicExistingInsurance.toLocaleLowerCase().localeCompare('true') === O;
            reqBody.otherPolicies = {
                existingInsurance: naicExisting,
                replacementReview: false,
                policies: [],
            };

            if (naicExisting){
const noticeDeliveryValue = this.nonEmptyValue(dataValues, dfi.NaicNoticeDelivery);
                const discontinuing = this.strToBool(dataValues, dfi.NaicDiscontinuingQuestion);
                const usingFunds = this.strToBool(dataValues, dfi.NaicFundsQuestion);

                reqBody.otherPolicies.naicNoticeDelivery = noticeDeliveryValue;
                reqBody.otherPolicies.naicDiscontinuingQuestion = discontinuing ?? false;
                reqBody.otherPolicies.naicFundsQuestion = usingFunds ?? false;

                // If discontinuing or using funds, gather replacement policy details
                if (discontinuing || usingFunds)
reqBody.otherPolicies.policies = this.getNaicReplacementPolicyInformation(dataValues);
reqBody.otherPolicies.replacementReview = reqBody.otherPolicies.policies.length > O;
                }

                logger.debug('NAIC Replacement Info', {
                    naicExistingInsurance: naicExisting,
                    naicNoticeDelivery: noticeDeliveryValue,
                    naicDiscontinuingQuestion: discontinuing,
                    naicFundsQuestion: usingFunds,
                    policies: reqBody.otherPolicies.policies,
                    correlationId: corrId,
                });
            }
        }

        // Non-NAIC Replacement Flow
        const nonNaicExistingInsurance = dataValues.get(dfi.NonNaicExistingInsurance)?.value;
        if (undefined !== nonNaicExistingInsurance) {
const nonNaicExisting = nonNaicExistingInsurance.toLocaleLowerCase().localeCompare('true') === O;
            reqBody.otherPolicies = {
                existingInsurance: nonNaicExisting,
                replacementReview: false,
                policies: [],
            };

            if (nonNaicExisting){
const discontinuing = this.strToBool(dataValues, dfi.NonNaicDiscontinuingQuestion);
                const usingFunds = this.strToBool(dataValues, dfi.NonNaicFundsQuestion);

                reqBody.otherPolicies.naicDiscontinuingQuestion = discontinuing ?? false;
                reqBody.otherPolicies.naicFundsQuestion = usingFunds ?? false;

                // If discontinuing or using funds, gather replacement policy details
                if (discontinuing || usingFunds) {
reqBody.otherPolicies.policies = this.getNonNaicReplacementPolicyInformation(dataValues):
reqBody.otherPolicies.replacementReview = reqBody.otherPolicies.policies.length > O;
                }

                logger.debug('Non-NAIC Replacement Info', {
                    nonNaicExistingInsurance: nonNaicExisting,
                    nonNaicDiscontinuingQuestion: discontinuing,
                    nonNaicFundsQuestion: usingFunds,
                    policies: reqBody.otherPolicies.policies,
                    correlationId: corrId,
                });
            }
        }

        if (dataValues.get('FIELD-SECONDARY-ADDRESSEE')?.Value === 'true') {
            // check secondary addressee phone number appears valid before sending to CAs
const saPhoneNum = this.nonEmptyValue(dataValues, 'FIELD-SECONDARY-ADDRESSEE-PHONE');
            const invalidsAPhoneMsg = insuranceAppService.isValidPhoneNumber(saPhoneNum);
            if (undefined !== invalidsAPhoneMsg) {
                appResultReturn.addInputFieldError(
                    code: appResultCode.RC_INVALID_PHONE_NUMBER,
                    fieldMessage: 'All the digits of a phone number cannot be the same',
                    fieldCode: 'FIELD-SECONDARY-ADDRESSEE-PHONE',
                });
                shouldReturn = true;
            }

            // check secondary addressee address line 1 appears valid before sending to CAs
const secondaryAddrLine1 = this.nonEmptyValue(dataValues, 'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE1');
            if (undefined !== secondaryAddrLine1 && secondaryAddrLine1.length > 0) {
let invalidSecondaryAddrLine1Msg = insuranceAppService.isValidAddressFirstLine(secondaryAddrLine1);
                if (undefined !== invalidSecondaryAddrLine1Msg) {
                    appResultReturn.addInputFieldError(
                        code: appResultCode.RC_INVALID_ADDR_FIRST_LINE,
                        fieldMessage: invalidSecondaryAddrLine1Msg,
                        fieldCode: 'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE1',
                    });
                    shouldReturn = true;
                }
invalidSecondaryAddrLine1Msg = insuranceAppService.isAllowedAddressCharacters(secondaryAddrLine1);
                if (undefined !== invalidSecondaryAddrLine1Msg) {
                    appResultReturn.addInputFieldError({
                        code: appResultCode.RC_INVALID_ADDR_CHARACTERS,
                        fieldMessage: invalidSecondaryAddrLine1Msg,
                        fieldCode: 'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE1',
                    });
                    shouldReturn = true;
                }
            }

            // check secondary addressee address line 2 appears valid before sending to CAs
const secondaryAddrLine2 = this.nonEmptyValue(dataValues, 'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE2');
            if (undefined !== secondaryAddrLine2 && secondaryAddrLine2.length > 0) {
const invalidSecondaryAddrLine2Msg = insuranceAppService.isAllowedAddressCharacters(secondaryAddrLine2);
                if (undefined !== invalidSecondaryAddrLine2Msg) {
                    appResultReturn.addInputFieldError(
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
city: this.nonEmptyValue(dataValues, 'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-CITY'),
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
            };
            dataValues.set(
                'FIELD-SECONDARY-ADDRESSEE-MIDDLE-NAME',
                new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE-MIDDLE-NAME', undefined)
            };
            dataValues.set(
                'FIELD-SECONDARY-ADDRESSEE-LAST-NAME',
                new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE-LAST-NAME', undefined)
            };

            dataValues.set(
                'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE1',
new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE1', undefined)
            };
            dataValues.set(
                'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE2',
new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE2', undefined)
            };
            dataValues.set(
                'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-CITY',
                new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-CITY', undefined)
            };
            dataValues.set(
                'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-STATE',
new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-STATE', undefined)
            };
            dataValues.set(
                'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-ZIP-CODE',
new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-ZIP-CODE', undefined)
            };

            dataValues.set(
                'FIELD-SECONDARY-ADDRESSEE-PHONE',
                new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE-PHONE', undefined)
            };
        }

        logger.info('Life App Update Insured Request',
            correlationId: corrId,
            body: reqBody,
            extAppId: insuranceApp.externalAppId,
               .logData,
        });
        const pResponse = await this.put(
            corrId,
            `/v1/life/applications/${insuranceApp.externalAppId}`,
            JSON.stringify(reqBody)
        };
        logger.info('Life App Update Insured Response', { correlationId: corrId, response:

        // handle any validation errors returned from Life systems or IPA by throwing an error
        if (pResponse.result?.code !== 0) {
            // if zip code incorrect for "state", throw error
            if(
                (this.checkErrorsForContents(pResponse, 'zip code') &&
                    this.checkErrorsForContents(pResponse, 'not match')) Il
                (this.checkErrorsForContents(pResponse, 'postal code') &&
                    this.checkErrorsForContents(pResponse, 'cannot be matched')) ll
                this.checkErrorsForContents(pResponse, 'State cannot be changed in the Update')
            } {
                logger.warn('WARN - Life App Update Insured - Invalid Zip Code',
                    correlationId: corrId,
                    response: pResponse,
                       logData,
                });
                appResultReturn.addInputFieldError(
                    code: appResultCode.RC_ZIP_MISMATCH,
fieldMessage: 'Please verify your zIP code matches your state or call us at{{phoneNumber}}.',
                    fieldCode: 'FIELD-MAIL-ADDR-ZIP-CODE',
                });
                shouldReturn = true;
            }
            if (this.checkErrorsForContents(pResponse, 'unknownreplacementcarriername')){
logger.warn('wARN - Life App Update Insured - Unknown Replacement Carrier Name',{
                    correlationId: corrId,
                    response: pResponse,
                       .logData,
                });
                const errorMessage = pResponse.result?.errors[oj?.message;
const invalidInsuranceCarriers = ['UNkNOwN']; // anything in here needs to be all caps
const currentPolicyZeroValue = dataValues.get('FIELD-EXISTING-COVERAGE-NAME-')?.value.toUpperCase():
const currentPolicyOneValue = dataValues.get('FIELD-EXISTING-COVERAGE-NAME-1')?.value.toupperCase():
                if (errorMessage) {
                    if(
                        errorMessage.includes('policies[oj') ll
                        invalidInsuranceCarriers.includes(currentPolicyZeroValue)
                    ) {
                        appResultReturn.addInputFieldError(
                            code: appResultCode.RC_BAD_CARRIER,
                            fieldMessage: 'Unknown Insurance Carrier Name',
                            fieldCode: 'FIELD-EXISTING-COVERAGE-NAME-O',
                        });
                    }
                    if(
                        errorMessage.includes('policies[1j')|l
                        invalidInsuranceCarriers.includes(currentPolicyOneValue)
                    ) {
                        appResultReturn.addInputFieldError(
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
            } {
                logger.warn(
'WARN - Life App Update Insured - Address Line can only include alphanumeric characters, spaces, hyphens, apostrophes, periods, pound signs and forwardslashes',
                    { correlationId: corrId, response: pResponse, ...logData
                };
                const fld = this.checkErrorsForContents(pResponse, 'insured.Address1')
                    ? 'FIELD-MAIL-ADDR-LINE1'
                     'FIELD-MAIL-ADDR-LINE2';
                appResultReturn.addInputFieldError(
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
            } {
                logger.warn(
'wARN - Life App Update Secondary Addressee - Address Line can only include alphanumeric characters, spaces, hyphens, apostrophes, periods, pound signs and forwardslashes',
                    { correlationId: corrId, response: pResponse, ...logData }
                };
                COnst fld = 'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE1';
                appResultReturn.addInputFieldError(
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
            } {
                logger.warn('wARN - Life App Update Insured - digits in phone number cannot be
                    correlationId: corrId,
                    response: pResponse,
                      ..logData,
                });
                const fld = this.checkErrorsForContents(pResponse, 'same.:secondaryAddressee')
                    ? 'FIELD-SECONDARY-ADDRESSEE-PHONE'
                     'FIELD-HOME-PHONE';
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
                       .logData,
                });
                if (this.checkLifeSystemsTimeout(pResponse)) {
                    return this.respondLifesSystemsTimeout();
                }
                if (this.checkLifeSystemsConflict(pResponse)) {
                    return this.respondLifeSystemsConflict();
                }
                shouldReturn = true;
            }
        }

        if (shouldReturn){
            return
                appResultCode: appResultCode.RC_BAD_DATA,
                updateQuote: false,
                appResult: appResultReturn,
                apiError: new ApiError('ERR_INVALID_DATA', 'invalid input'),
            };
        }

        this.extractExternalAppInfo(pResponse, insuranceApp, dataValues, corrId);

        return
            appResultCode: appResultCode.RC_SUCCESS,
            updateQuote: false,
        };
    };

    public updatePermissions = async (
        insuranceApp: InsuranceApplication,
        dataValues: Map<string, InsuranceAppDataValue>,
        corrId: string,
        logData: LogData = {}
    ): Promise<casUpdateResult> => {
        const reqBody: any = {};

        // if we have an IP Address of the user, send it to CAs
        // if (insuranceApp.ipAddress) {
            reqBody.ipAddress = insuranceApp.ipAddress;
        // }

        const identityInfoLocked = dataValues.get(dfi.IdentityInfoLocked)?.value;
        if (identityInfoLocked === 'true'){
            logger.debug('Skipping update because Identity Info is locked', {
                correlationId: corrId,
                appId: insuranceApp.insuranceAppId,
            });
            return .
                appResultCode: appResultCode.RC_SUCCESS,
                updateQuote: false,
            };
        }

        // Check if decisioning has started and app status is no longer "InProgress"
        if (insuranceApp.externalAppstatus?.toLowerCase() !== 'inprogress') {
            logger.debug('App Status is no longer InProgress. Locking fields skipped', {
                correlationId: corrId,
                appId: insuranceApp.insuranceAppId,
            });
        }

        const applicantCert = this.nonEmptyValue(dataValues, dfi.ApplicantCertification);
        if (undefined !== applicantCert) {
            reqBody.insured = {
applicantCertification: applicantCert.toLocaleLowerCase().localeCompare('true')
            };
        }

        // only update Prescription Permission if underwriting status is still "Incomplete"
        let prescriptionPermission;
        if (insuranceApp.externalUnderwritingstatus?.toLowerCase() === 'incomplete') {
            prescriptionPermission = this.nonEmptyValue(dataValues, dfi.prescriptionPermission);
            if (undefined !== prescriptionPermission) {
const rxPermission = prescriptionPermission.toLocaleLowerCase().localeCompare('true') === 0;
                reqBody.healthQuestionAnswers = [];
                regBody.healthQuestionAnswers.push({
                    questionCode: 'RX_Consent',
                    answer: rxPermission ? 'Yes' : 'No',
                });
                const currTime = moment().toISOString(false);
                regBody.healthQuestionAnswers.push({
                    questionCode: 'RX_Consent_Timestamp',
                    answer: currTime,
                });
            }
        }

        // Include state disclosure consent values so CAs can trigger disclosure emails
        const adboDisclosureConsent = this.nonEmptyValue(dataValues, dfi.AdboDisclosureConsent);
        const paDisclosureConsent = this.nonEmptyValue(dataValues, dfi.paDisclosureConsent);
const meBuyersGuideDisclosureConsent = this.nonEmptyValue(dataValues, dfi.MeBuyersGuideDisclosureConsent);

        if(
            undefined !== adboDisclosureConsent l
            undefined !== paDisclosureConsent ll
            undefined !== meBuyersGuideDisclosureConsent
        } {
            const stateDisclosureConsentTimestamp = moment().toISOString(false);
            reqBody.documents = {};

            if (undefined !== adboDisclosureConsent) {
const consentValue = adboDisclosureConsent.toLocaleLowerCase().localeCompare('true') === O;
                if (consentValue){
reqBody.documents.stateDisclosureConsentTimestamp = stateDisclosureConsentTimestamp;
                }
            }
            if (undefined !== paDisclosureConsent) {
const consentValue = paDisclosureConsent.toLocaleLowerCase().localeCompare('true') === O;
                if (consentValue){
regBody.documents.stateDisclosureConsentTimestamp = stateDisclosureConsentTimestamp;
                }
            }
            if (undefined !== meBuyersGuideDisclosureConsent) {
const consentValue = meBuyersGuideDisclosureConsent.toLocaleLowerCase().localeCompare('true') === O;
                if(consentValue){
reqBody.documents.stateDisclosureConsentTimestamp = stateDisclosureConsentTimestamp;
                }
            }
        }

        if(
            undefined !== applicantCert ll
            undefined !== prescriptionPermission ll
            undefined !== adboDisclosureConsent |l
            undefined !== paDisclosureConsent ll
            undefined !== meBuyersGuideDisclosureConsent
        } {
            logger.info('Life App Update Permissions Request', {
                correlationId: corrId,
                body: reqBody.
                extAppId: insuranceApp.externalAppId,
                   .logData,
            });
            let pResponse: any;
            try {
                pResponse = await this.put(
                    corrId,
                     `/v1/life/applications/${insuranceApp.externalAppId}`,
                    JSON.stringify(regBody)
                };
            catch (error){
                if ((error as IApiErrorwithstatus)?.status === 500) {
                    logger.warn('WARN - Life App Update Permissions - HTTP 500', {
                        correlationId: corrId,
                        extAppId: insuranceApp.externalAppId,
                          .logData,
                    });
                    return this.respondLifeSystemsFailure();
                }
                throw error;
            }
            logger.info('Life App Update Permissions Response', {
                correlationId: corrId,
                response: pResponse,
                   .logData,
            });

            // handle any validation errors returned from Life systems or IPA
            if (pResponse.result?.code !== 0) {
                // if Health questions were already locked, ignore error and move on
                if (this.checkErrorsForContents(pResponse, 'Health questions are locked')) {
logger.warn('wARN - Life App Update Permissions Error - Health questions are locked',{
                        correlationId: corrId,
                        response: pResponse,
                          ..logData,
                    });
                    return +
                        appResultCode: appResultCode.RC_SUCCESS,
                        updateQuote: false,
                    };
                }

                logger.warn('wARN - Life App Update Permissions - Error',
                    correlationId: corrId,
                    response: pResponse,
                      ..logData,
                });
                if (this.checkLifeSystemsTimeout(pResponse)) {
                    return this.respondLifeSystemsTimeout();
                }
                if (this.checkLifeSystemsConflict(pResponse)) {
                    return this.respondLifeSystemsConflict();
                }
                if (this.checkLifeSystemsError(pResponse)) {
                    return this.respondLifesystemsFailure();
                }

                // the Update returned an error, so read current state of application
await this.readCurrentCasApp(insuranceApp, dataValues, corrId, logData); //since update failed, read current state of CASv2 application
                logger.debug('Life App Status', {
                    correlationId: corrId,
                    status: insuranceApp.externalAppstatus,
                        logData,
                });
                // continue application if app state is still in-Progress, pending, or approved
                if(
                    insuranceApp.externalAppstatus === 'InProgress' ll
                    insuranceApp.externalAppStatus === 'Pending' Il
                    insuranceApp.externalAppstatus === 'Approved'
                } {
                    return {
                        appResultCode: appResultCode.RC_SUCCESS,
                        updateQuote: false,
                    };
                }

                const appResult = new AppResult(appResultCode.RC_BAD_DATA, 'Bad Data');
                const errMsgstr = this.buildErrorMsg(pResponse);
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
        return
            appResultCode: appResultCode.RC_SUCCESS,
            updateQuote: false,
        };
    };

    public updateTermsAndConditions = async (
        insuranceApp: InsuranceApplication,
        dataValues: Map<string, InsuranceAppDataValue>,
        corrId: string,
        logData: LogData = {}
    ): Promise<casUpdateResult> => {
        const reqBody: any = {
            documents: {},
        };

        const currTime = moment().toISOString(false);

        const eConsent = dataValues.get(dfi.TermsDocumentsConsent)?.value;
        if (undefined !== eConsent) {
            const eConsentVal = eConsent.toLocaleLowerCase().localeCompare('true') === O;
            regBody.documents.eConsent = eConsentVal;
            if (eConsentVal){
                reqBody.documents.eConsentTimestamp = currTime;
            }
        }

        const authorization = dataValues.get(dfi.TermsAuthorization)?.value;
        if (undefined !== authorization) {
const authorizationVal = authorization.toLocaleLowerCase().localeCompare('true')
            reqBody.documents.agreementAuthorization = authorizationVal;
            if (authorizationVal){
                regBody.documents.agreementAuthorizationTimestamp = currTime;
            }
        }

        if (undefined !== eConsent || undefined !== authorization) {
            logger.info('Life App Update Terms & Conditions Request', {
                correlationId: corrId,
                body: reqBody.
                extAppId: insuranceApp.externalAppId,
                   logData,
            });
            let pResponse: any;
            try {
                pResponse = await this.put(
                    corrId,
                     `/v1/life/applications/${insuranceApp.externalAppId}`,
                    JSON.stringify(reqBody)
                };
            catch (error){
                if ((error as IApiErrorwithstatus)?.status === 500) {
                    logger.warn('WARN - Life App Update Terms & Conditions - HTTP 500', {
                        correlationId: corrId,
                        extAppId: insuranceApp.externalAppId,
                          .logData,
                    });
                    return this.respondLifeSystemsFailure();
                }
                throw error;
            }
            logger.info('Life App Update Terms & Conditions Response', {
                correlationId: corrId,
                response: pResponse,
                  .logData,
            });

            // handle validation or system error
            if (pResponse.result?.code !== 0) {
                logger.warn('wARN - Life App Update Terms & Conditions - Error', {
                    correlationId: corrId,
                    response: pResponse,
                      .logData,
                });
                if (this.checkLifeSystemsTimeout(pResponse)) {
                    return this.respondLifeSystemsTimeout();
                }
                if (this.checkLifeSystemsConflict(pResponse)) {
                    return this.respondLifesystemsConflict();
                }
                if (this.checkLifeSystemsError(pResponse))
                    return this.respondLifesSystemsFailure();
                }

                // the Update returned an error, so read current state of application
await this.readCurrentCasApp(insuranceApp, dataValues, corrId, logData); //since update failed, read current state of CASv2 application
                // continue application if app state is still in-Progress, pending, or approved
                if(
                    insuranceApp.externalAppstatus === 'InProgress' ll
                    insuranceApp.externalAppStatus === 'Pending' Il
                    insuranceApp.externalAppstatus === 'Approved'
                } {
                    return {
                        appResultCode: appResultCode.RC_SUCCESS,
                        updateQuote: false,
                    };
                }

const appResult = new AppResult(appResultCode.RC_BAD_DATA, 'Update Terms & Conditions Error');
                const errMsgstr = this.buildErrorMsg(pResponse);
                appResult.setBanner(bannerType.ERROR, false, 'Bad Data', errMsgStr);
                return
                    appResultCode: appResultCode.RC_BAD_DATA,
                    updateQuote: false,
                    appResult,
                    apiError: new ApiError('ERR_INVALID_DATA', errMsgStr),
                };
            }

            this.extractExternalAppInfo(pResponse, insuranceApp, dataValues, corrId);
        }

        return
            appResultCode: appResultCode.RC_SUCCESS,
            updateQuote: false,
        };
    };

    public updateCoverage = async (
        insuranceApp: InsuranceApplication,
        dataValues: Map<string, InsuranceAppDataValue>,
        corrId: string,
        logData: LogData = {}
    ): Promise<casUpdateResult> => {
        const coverage = dataValues.get(dfi.LifeInsuranceProductCoverage)?.value;
        const reqBody: any = {
            coverageAmount: coverage,
        };

        if (undefined !== coverage) {
            logger.info('Life App Update Coverage Request',
                correlationId: corrId,
                body: reqBody.
                extAppId: insuranceApp.externalAppId,
                   logData,
            });
            const pResponse = await this.put(
                corrId,
                 `/v1/life/applications/${insuranceApp.externalAppId}`,
                JSON.stringify(regBody)
            };
            logger.info('Life App Update Coverage Response', {
                correlationId: corrId,
                response: pResponse,
                   .logData,
            });

// handle any validation errors returned from Life systems or IPA by throwing an error
            if (pResponse.result?.code !== ) {
                logger.warn('wARN - Life App Update Coverage - Error', {
                    correlationId: corrId,
                    response: pResponse,
                       .logData,
                });
                if (this.checkLifeSystemsTimeout(pResponse)) {
                    return this.respondLifesSystemsTimeout();
                }
                if (this.checkLifeSystemsConflict(pResponse)) {
                    return this.respondLifeSystemsConflict();
                }
const appResult = new AppResult(appResultCode.RC_BAD_DATA, 'Update Coverage Error');
                const errMsgstr = this.buildErrorMsg(pResponse);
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

        return +
            appResultCode: appResultCode.RC_SUCCESS,
            updateQuote: false,
        };
    };

    public readCurrentCasApp = async (
        insuranceApp: InsuranceApplication,
        dataValues: Map<string, InsuranceAppDataValue>,
        corrId: string,
        logData: LogData = {}
    ): Promise<any> => {
const pResponse = await this.get(corrId, `/v1/life/applications/${insuranceApp.externalAppId}`);
        if (pResponse.result?.code === 0 && undefined !== pResponse.payload) {
            logger.debug('Response', { correlationId: corrId, response: pResponse });
            this.extractExternalAppInfo(pResponse, insuranceApp, dataValues, corrId);
        else{
logger.warn('wARN - Life App - Read Error', { correlationId: corrId, response: pResponse, ...logData });
        }
    };

    public updateBillingMethod = (dataValues: Map<string, InsuranceAppDataValue>) => {
        // set Billing Method to ACH or CreditCard depending on Billing Source selected
        let billingMethod = 'ACH';
        const billingSource = this.nonEmptyValue(dataValues, dfi.BillingSource) || 'CHECKING';
        if (billingSource === 'CREDIT-CARD'){
            billingMethod = 'CreditCard';
        }
dataValues.set(dfi.BillingMethod, new InsuranceAppDataValue(dfi.BillingMethod, billingMethod));
    };

      returns

//  appResultCode: Numeric app result code (o = update success, but need to parse app statuses)
         updateQuote: True if need to update quote for app
         appResult: Optional appResult structure if CAs returned Bad Data response
         apiError: Optional apiError for Bad Data response error array

    public updateBilling = async (
        insuranceApp: InsuranceApplication,
        dataValues: Map<string, InsuranceAppDataValue>,
        corrId: string,
        logData: LogData = {}
    ): Promise<casUpdateResult | undefined> => {
        let sendupdate = false;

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
                frequency: dataValues.get(dfi.BillingFrequency)?.value || 'Monthly',
            },
         } as any;

        // if we have an IP Address of the user, send it to CAs
        if (insuranceApp.ipAddress){
            reqBody.ipAddress = insuranceApp.ipAddress;
        }

        let routingNumber: string;
        if (billingMethod.toLocaleUpperCase() === 'ACH'){
            // start with encrypted value of previously entered account number, if one exists
let encryptedAcctNo = this.nonEmptyValue(dataValues, dfi.EncryptedBillingAccountNumber);
            I/ see if an account number was entered by the user
            let acctNo = this.nonEmptyValue(dataValues, dfi.EnteredBillingAccountNumber);
// if user entered an account number (new or replacement), check value is valid and get its encrypted value
            if (undefined !== acctNo) {
                // check account number appears valid
                const invalidAcctNoMsg = insuranceAppService.isAllowedAccountCharacters(acctNo);
                if (undefined !== invalidAcctNoMsg) {
const appResult = new AppResult(appResultCode.RC_INVALID_ACCOUNT_NO, invalidAcctNoMsg);
                    appResult.setBanner(
                        bannerType.ERROR,
                        false,
                         'Invalid Account Number',
'The provided account number does not appear to be valid. Please check your entry, or contact us at {(phoneNumber}}.',
                        dfi.EnteredBillingAccountNumber,
                        invalidAcctNoMsg
                    ];
                    return {
                        appResultCode: appResultCode.RC_INVALID_ACCOUNT_NO,
                        updateQuote: false,
                        appResult,
                        apiError: new ApiError('ERR_INVALID_ACCOUNT_NO', invalidAcctNoMsg),
                    };
                }

acctNo = acctNo.replace(/[^o-9a-z]/gi, ''); // strip all non-alphanumeric characters from account number, if any

// create a masked copy of the account number, with "*" characters for all but the last 4 digits
const maskedAcctNo = acctNo.replace(/.(?=.{4,}$)/g, -*'); // old regex used when only digits: /\d(?=(?:\D*\d){4})/g
// encrypt account number and save as dfi.EncryptedBillingAccountNumber with encrypted value
encryptedAcctNo = await dlxEncryptionApiclient.encryptAccountNumber(corrId, acctNo, undefined);
                if (encryptedAcctNo === null) {
                    encryptedAcctNo = undefined;
                    // return 400 with redirect to system unavailable
                    const appResult = new AppResult(
                        appResultCode.RC_SYSTEM_UNAVAILABLE,
                         'Trustage Tokenization Service Unavailable'
                    ];
                    appResult.redirect = true;
                    return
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
                };
                dataValues.set(
                    dfi.BillingAccountNumberMasked,
                    new InsuranceAppDataValue(dfi.BillingAccountNumberMasked, maskedAcctNo)
                };
                // clear entered value so not saved with application
                dataValues.set(
                    dfi.EnteredBillingAccountNumber,
                    new InsuranceAppDataValue(dfi.EnteredBillingAccountNumber, '')
                };
            }

            routingNumber = this.nonEmptyValue(dataValues, dfi.BillingAchRoutingNumber);
reqBody.billingInfo.achAccountType = dataValues.get(dfi.BillingSource)?.value ll'Checking';
            reqBody.billingInfo.routingNumber = routingNumber;
reqBody.billingInfo.tokenizedAccountNumber = encryptedAcctNo; // send encrypted(tokenized) Account Number to IPA
            if(
                undefined !== reqBody.billingInfo.achAccountType &&
                undefined !== reqBody.billingInfo.routingNumber &&
                undefined !== reqBody.billingInfo.tokenizedAccountNumber
            } {
                sendupdate = true;
            }
         else if (billingMethod.toLocaleUpperCase() === 'CREDITCARD') {
            reqBody.billingInfo.provider = 'Chase';
reqBody.billingInfo.paymentToken = this.nonEmptyValue(dataValues, dfi.CreditCardPaymentTokenId);
            reqBody.billingInfo.uid = this.nonEmptyValue(dataValues, dfi.CreditCardPaymentUid);
reqBody.billingInfo.nameOnCard = this.nonEmptyValue(dataValues, dfi.CreditCardPaymentNameOnCard);
reqBody.billingInfo.cardType = this.nonEmptyValue(dataValues, dfi.CreditCardPaymentCardType);
reqBody.billingInfo.cardLastFour = this.nonEmptyValue(dataValues, dfi.CreditCardPaymentMaskedNumber)?.slice(
                -4
            ); // only send last 4 digits/chars
            const expDate = this.nonEmptyValue(dataValues, dfi.CreditCardPaymentExpirationDate);
            if (undefined !== expDate && expDate.length > 6) {
                // formatted mm/yyyy
reqBody.billingInfo.cardExpireMonth = expDate.substring(O, 2); // just the first two digits
reqBody.billingInfo.cardExpireYear = expDate.substring(5, 7); // just the last two digits of year
            }
if (undefined !== reqBody.billingInfo.paymentToken && undefined !== reqBody.billingInfo.uid){
                sendupdate = true;
            }

            // encrypt reference number and save as
if (undefined !== reqBody.billingInfo.paymentToken && reqBody.billingInfo.paymentToken.length > 0) {
                const encryptedRefNo = await dlxEncryptionApiclient.encryptIdInfo(
                    corrId,
                    reqBody.billingInfo.paymentToken,
                    undefined
                };
logger.info(`Encrypted Card Ref No. ${encryptedRefNo}`, { correlationId: corrId, encryptedRefNo });
                dataValues.set(
                    dfi.CreditCardPaymentEncryptedReferenceNumber,
new InsuranceAppDataValue(dfi.CreditCardPaymentEncryptedReferenceNumber, encryptedRefNo)
                };
                dataValues.set(
                    dfi.CreditCardPaymentCustomerReferenceNumber,
                    new InsuranceAppDataValue(dfi.CreditCardPaymentCustomerReferenceNumber, ')
                ); // clear entered value so not saved with application
                dataValues.set(
                    dfi.CreditCardPaymentTokenId,
                    new InsuranceAppDataValue(dfi.CreditCardPaymentTokenId, ')
                ); // clear entered value so not saved with application
            }
        }

        // if product has checkbox for Automatic Premium Loan Provision
        if (undefined !== dataValues.get(dfi.AutoPremiumLoanProvision)) {
            const optout = this.strToBool(dataValues, dfi.AutoPremiumLoanProvision);
reqBody.billingInfo.premiumLoanProvision = !optout; // UI is opout, but APIs are optIn, so flip setting
        }

const paymentDate = dataValues.get('FIELD-PAYMENT-DATE')?.Value; // date is YYYY-MM-DDformat
        reqBody.billingInfo.firstPaymentDate = paymentDate;
// create a "receipt" version of the payment date to show in the receipt/summary segment in MM/DD/YYYY format
        const dateParts = paymentDate.split('-');
        const mdy = `${dateParts[1]}/${dateParts[2]}/${dateParts[o]}`;
dataValues.set('FIELD-PAYMENT-DATE-RECEIPT', new InsuranceAppDataValue('FIELD-PAYMENT-DATE-RECEIPT', mdy));

        if (sendUpdate){
            logger.info('Life App Update Billing Request', {
                correlationId: corrId,
                body: reqBody.
                extAppId: insuranceApp.externalAppId,
                  ..logData,
            });
            const pResponse = await this.put(
                corrId,
                 '/v1/life/applications/${insuranceApp.externalAppIdy',
                JSON.stringify(reqBody)
            };
logger.info('Life App Update Billing Response', { correlationId: corrId, response: pResponse, ...logData });

// if billing status is "Verified", and dfi.BillingFinancialInstitution is not set, request the financial information for the routing number
            if (pResponse.result?.code === 0 && undefined !== pResponse.payload) {
                if(
                    undefined !== pResponse.payload.billing?.status &&
pResponse.payload.billing?.status.toLocaleLowerCase().localeCompare('verified') === 0
                } {
                    if (billingMethod.toLocaleUpperCase() === 'ACH'){
                        const fi = dataValues.get(dfi.BillingFinancialInstitution)?.value;
if (undefined !== routingNumber && (undefined === fi || fi.length ===
                            try {
logger.info('Billing Verified, so request FI Info for Routing Number',{
                                    correlationId: corrId,
                                     routingNumber,
                                       .logData,
                                 });
const fiInfo = await this.getRoutingNumberFIInfo(corrId, routingNumber);
                                if (undefined !== fiInfo) {
                                    logger.info('FI Info read', {
                                         correlationId: corrId,
                                         routingNumber,
                                         financialInstitutionInfo: fiInfo,
                                            logData,
                                     });
                                     if (undefined !== fiInfo.name) {
                                         dataValues.set(
                                             dfi.BillingFinancialInstitution,
                                             new InsuranceAppDataValue(
                                                 dfi.BillingFinancialInstitution,
                                                 fiInfo.name.trim()
                                             ]
                                         ];
                                     }
                                 }
                              catch {
                                   if we could not get the info, just skip for now
                            }
                        }
                    }
                }
            }

// handle any validation errors returned from Life systems or IPA by throwing an error
            if (pResponse.result?.code !== 0) {
                // if routing number is not 9 digits, throw error
                if(
this.checkErrorsForContents(pResponse, 'Routing number must be 9 digits long')ll
                    this.checkErrorsForContents(pResponse, 'RoutingNumberNotFound')
                } {
                    logger.warn('wARN - Life App Update Billing - Unknown Routing Number', {
                        correlationId: corrId,
                        response: pResponse,
                          .logData,
                    });
const appResult = new AppResult(appResultCode.RC_BAD_ROUTING_NUM, 'Unknown Routing Number');
                    const errMsgstr = this.buildErrorMsg(pResponse);
                    appResult.setBanner(
                        bannerType.ERROR,
                        false,
                         'Unknown Routing Number',
'The Routing Number provided cannot be matched to a financial institution.',
                         'FIELD-PAYMENT-ROUTING-NUMBER',
                         'please enter a valid 9 digit routing number.'
                    ];
                    return {
                        appResultCode: appResultCode.RC_BAD_ROUTING_NUM,
                        updateQuote: false,
                        appResult,
                        apiError: new ApiError('ERR_BAD_ROUTING_NUMBER', errMsgStr),
                    };
                }
if (this.checkErrorsForContents(pResponse, 'Account number must be between 4 and 17 digits')){
                    logger.warn('wARN - Life App Update Billing - Invalid Account Number', {
                        correlationId: corrId,
                        response: pResponse,
                          ..logData,
                    });
const appResult = new AppResult(appResultCode.RC_INVALID_ACCOUNT_NO, 'Invalid Account Number');
                    const errMsgstr = this.buildErrorMsg(pResponse);
                    appResult.setBanner(
                        bannerType.ERROR,
                        false,
                         'uh oh. Looks like there's an error, or missing inputs.',
                         'Please correct the highlighted fields.',
                         'FIELD-PAYMENT-ACCOUNT-NUMBER',
                         'Please enter a valid account number'
                    ];
                    return {
                        appResultCode: appResultCode.RC_INVALID_ACCOUNT_NO,
                        updateQuote: false,
                        appResult,
                        apiError: new ApiError('ERR_INVALID_ACCOUNT_NO', errMsgStr),
                    };
                }
                logger.warn('wARN - Life App Update Billing - Error', {
                    correlationId: corrId,
                    response: pResponse,
                      .logData,
                });
                if (this.checkLifeSystemsTimeout(pResponse))
                    return this.respondLifeSystemsTimeout();
                }
                if (this.checkLifeSystemsConflict(pResponse)) {
                    return this.respondLifesSystemsConflict();
                }

const appResult = new AppResult(appResultCode.RC_BAD_DATA, 'Update Billing Error');
                const errMsgstr = this.buildErrorMsg(pResponse);
                appResult.setBanner(bannerType.ERROR, false, 'Bad Data', errMsgStr);
                return ;
                    appResultCode: appResultCode.RC_BAD_DATA,
                    updateQuote: false,
                    appResult,
                    apiError: new ApiError('ERR_INVALID_DATA', errMsgStr),
                };
            }

            this.extractExternalAppInfo(pResponse, insuranceApp, dataValues, corrId);
            return
                appResultCode: appResultCode.RC_SUCCESS,
                updateQuote: false,
            };
        }
        return undefined;
    };

    // returns
    // 0 = updated CAs successfully
    // 500 = Bad Data
    public updateApplicantsignedTimestamp = async (
        insuranceApp: InsuranceApplication,
        dataValues: Map<string, InsuranceAppDataValue>,
        corrId: string,
        logData: LogData = {}
    ): Promise<casUpdateResult> => {
        const currTime = moment().toISOString(false);

// NoTE: the "ApplicantSigneduTc" field may be at the root level or in the "documents"element. currently PXA is testing with it under "documents" element in the request model.
        const reqBody = {
            documents: {
                ApplicantSignedUTC: currTime,
            },
            // if we have an IP Address of the user, send it to CAs
              .(insuranceApp.ipAddress !== undefined && { ipAddress: insuranceApp.ipAddress ),
        as any;

        logger.info('Life App Update Applicant Signed Request',
            correlationId: corrId,
            body: reqBody.
            extAppId: insuranceApp.externalAppId,
              .logData,
        });
        const pResponse = await this.put(
            corrId,
            /v1/life/applications/${insuranceApp.externalAppId}',
            JSON.stringify(reqBody)
        };
        logger.info('Life App Update Applicant Signed Response', {
            correlationId: corrId,
            response: pResponse,
              ..logData,
        });

        // handle any validation errors returned from Life systems or IPA by throwing an error
        if (pResponse.result?.code !== 0) {
            logger.warn('WARN - Life App Update Applicant Signed - Error', {
                correlationId: corrId,
                response: pResponse,
                   logData,
            });
               (this.checkLifeSystemsTimeout(pResponse)) {
                return this.respondLifesystemsTimeout();
            }
            if (this.checkLifeSystemsConflict(pResponse)) {
                return this.respondLifeSystemsConflict();
            }

const appResult = new AppResult(appResultCode.RC_BAD_DATA, 'Update Applicant Signed Error');
            const errMsgstr = this.buildErrorMsg(pResponse);
            appResult.setBanner(bannerType.ERROR, false, 'Bad Data', errMsgStr);
            return {
                appResultCode: appResultCode.RC_BAD_DATA,
                updateQuote: false,
                appResult,
                apiError: new ApiError('ERR_INVALID_DATA', errMsgStr),
            };
        }

        this.extractExternalAppInfo(pResponse, insuranceApp, dataValues, corrId);
        return
            appResultCode: appResultCode.RC_SUCCESS,
            updateQuote: false,
        };
    };

    public submitApplication = async (
        insuranceApp: InsuranceApplication,
        dataValues: Map<string, InsuranceAppDataValue>,
        corrId: string,
        logData: LogData = {}
    ): Promise<casUpdateResult> => {
        logger.info('Life App Submit Request', {
            correlationId: corrId,
            extAppId: insuranceApp.externalAppId,
               .logData,
        });
const pResponse = await this.post(corrId, `/v1/life/submit-application/${insuranceApp.externalAppId}`,null);
logger.info('Life App Submit Response', { correlationId: corrId, response: pResponse, ...logData });

        // handle any validation errors returned from Life systems or IPA by throwing an error
        if (pResponse.result?.code !== 0) {
logger.warn('wARN - Life App Submit - Error', { correlationId: corrId, response: pResponse, ...logData });
            if (this.checkLifeSystemsTimeout(pResponse)) {
                return this.respondLifeSystemsTimeout();
            }
const appResult = new AppResult(appResultCode.RC_BAD_DATA, 'Application Submit Error');
            const errMsgstr = this.buildErrorMsg(pResponse);
            appResult.setBanner(bannerType.ERROR, false, 'Bad Data', errMsgStr);
            return
                appResultCode: appResultCode.RC_BAD_DATA,
                updateQuote: false,
                appResult,
                apiError: new ApiError('ERR_INVALID_DATA', errMsgStr),
            };
        }

           pResponse:
        // {
             "result": {
               "code": O,
               "message": "Success",
               "apiVer":"1.0.0",
               "correlationId": "fff0012a-9b7f-417e-8955-a3bb2cc8171d",
               "errors": []
        // },
             "payload": {
               "status": 200,
               "body":{
                 "status": "Pending",
                 "substatus": "Submitted"
        // }
        // }
        // }

        let resultCode = appResultCode.RC_SUCCESS;
        const lifeAppstatus = pResponse.payload.body.status;
        const lifeAppSubstatus = pResponse.payload.body.substatus;

        if(lifeAppstatus){
            insuranceApp.externalAppstatus = lifeAppstatus;
            dataValues.set(
                dfi.LifeInsuranceAppstatus,
                new InsuranceAppDataValue(dfi.LifeInsuranceAppStatus, lifeAppstatus)
            };
        }

        if(lifeAppSubstatus){
            insuranceApp.externalAppSubstatus = lifeAppSubstatus;
            dataValues.set(
                dfi.LifeInsuranceAppSubstatus,
                new InsuranceAppDataValue(dfi.LifeInsuranceAppSubstatus, lifeAppSubstatus)
            };
        }

        if (lifeAppstatus === 'Pending'|| lifeAppSubstatus === 'Pending') {
            resultCode = appResultCode.RC_PENDING;
        }

        return
            appResultCode: resultCode,
            updateQuote: false,
        };
    };

public getRoutingNumberFIInfo = async (corrId: string, routingNumber: string): Promise<any>
        logger.info('getRoutingNumberFIInfo', { correlationId: corrId, routingNumber });
        const pResponse = await this.get(corrId, '/v1/partner/financial-
logger.debug('/v1/partner/financial-institutions Response', { correlationId: corrId, response: pResponse ):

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

    public getorgInfo = async (corrId: string, contractNumber: string): Promise<any> => {
        try {
            logger.info('getorgInfo', { correlationId: corrId, contractNumber );
            const pResponse = await this.get(corrId, `/v1/organization/${contractNumber}`);
            logger.info('/v1/organization Response',  correlationId: corrId, response:
            return pResponse.payload;
         } catch
            return undefined;
        }
    };

    public getCarriers = async (corrId: string, contains: string): Promise<string[j> => {
        logger.info('getCarriers', { correlationId: corrId, query: contains });
        const pResponse = await this.get(corrId, '/v1/partner/carriers?contains=s{contains}');
logger.info('/v1/partner/carriers Response', { correlationId: corrId, response: pResponse {);
        return pResponse.payload;
    };

    public getDocumentContents = async (
        corrId: string,
        insuranceApp: InsuranceApplication,
        documentId: string
    ): Promise<NodeJS.Readablestream | I undefined> => {
        const { externalAppId, insuranceAppId } = insuranceApp;
const docsUrl = this.buildFullUrl(`/v1/applications/${externalAppId}/documents/${documentId}/content`);
logger.info('getDocumentContents', { correlationId: corrId, externalAppId, documentId
        try {
            const response: AxiosResponse<NodeJs.Readablestream> = await axios({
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

            return response.data as NodeJs.Readablestream;
        catch(error){
            logger.error('IPA API client - getDocumentContents - Error fetching file:', error);
            throw error;
        }
    };

    public updatePermissionsForCancelApp = async (
        insuranceApp: InsuranceApplication,
        corrId: string,
        logData: LogData = {}
    ): Promise<any> => {
        const reqBody: any = {};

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
        logger.info('Life App Cancel App From Permissions Request', {
            correlationId: corrId,
            body: reqBody,
            extAppId: insuranceApp.externalAppId,
               .logData,
        });
        const pResponse = await this.put(
            corrId,
            `/v1/life/applications/${insuranceApp.externalAppId}`,
            JSON.stringify(reqBody)
        };

        if (pResponse.result?.code !== 0) {
            logger.warn('wARN - Life App Cancel App From Permissions - Error', {
                correlationId: corrId,
                response: pResponse,
                   logData,
            });
        } else {
            logger.info('Life App Cancel App From Permissions Response', {
                correlationId: corrId,
                response: pResponse,
                   .logData,
            });
        }
    };

    public startVoiceSession = async (
        insuranceApp: InsuranceApplication,
        dataValues: Map<string, InsuranceAppDataValue>,
        corrId: string,
        logData: LogData = {}
    ): Promise<StartVoiceSessionResponse> => {
// policyNumber may not be available for in-Progress apps (assigned by CAs post-submission)
        // Fall back to externalAppId so the Trustage Signature API metadata validation passes
        const policyNumber = dataValues.get(dfi.policyNumber)?.value ll
        const issuestate = dataValues.get(dfi.ApplicantCurrentAddressstate)?.value;
        const expires = moment().add(2, 'hours').format('YYYY-MM-DDTHH:mm:ssZ').toString();
const callbackUrl = `${process.env.API_HosT}${process.env.BASE_PATH}/v1/ext/voice?api-key=${process.env.APIM_SUBSCRIPTION_KEY}`;

        const { id: tenantId } = await dlxTenantApiclient.getTenant(corrId);

        const reqBody: StartVoiceSessionRequest = {
            requestingSystem: 'FICuS eApp',
            expires,
            metadata: {
                policyNumber,
                applicationId: insuranceApp.insuranceAppId,
                productCode: insuranceApp.productCode,
                issuestate,
                tenantId,
            },
            callback: {
                url: callbackUrl,
events: [VoiceSessionEventType.VoiceRecordingStarted, VoiceSessionEventType.VoiceRecordingCompletel,
            },
            autoArchive: true,
        };

        logger.info('Life App Start Voice Signature Request', {
            correlationId: corrId,
            body: reqBody,
            extAppId: insuranceApp.externalAppId,
               .logData,
        });
        let voiceSignatureResp: StartVoiceSessionResponse;
        try {
voicesignatureResp = await this.post(corrId, '/v1/voice-signature', JSON.stringify(reqBody)).then(
                (pResponse) => {
                    if (pResponse.result?.code === 0) {
                        logger.info('INFo - Life App Voice Signature Start Session', {
                            correlationId: corrId,
                             response: pResponse,
                              .logData,
                        });
                    }else {
                        logger.warn('wARN - Life App Voice Signature Start Session - Error', {
                            correlationId: corrId,
                             response: pResponse,
                              .logData,
                        });
                    }

                    return pResponse.payload as StartVoiceSessionResponse;
                }
            };
        } catch (error){
            logger.error('ERRoR - Life App Voice Signature Start Session - Exception', {
                correlationId: corrId,
                error,
                   .logData,
            });
        }

const voiceSignaturePhoneNumber = formatPhoneNumber(voiceSignatureResp.phoneNumber, true, true);
        logger.info('Voice Signature Session Started', {
            correlationId: corrId,
            voiceSignatureId: voiceSignatureResp.id,
        });
        // Added the three values we care about to the data field inventory
        dataValues.set(
            dfi.VoiceSignatureID,
            new InsuranceAppDataValue(dfi.VoiceSignatureID,`${voiceSignatureResp.id}`)
        };
        dataValues.set(
            dfi.VoicesignatureAccessCode,
new InsuranceAppDataValue(dfi.VoicesignatureAccessCode, `${voicesignatureResp.accessCode}`)
        };
        dataValues.set(
            dfi.VoicesignatureAccessNumber,
new InsuranceAppDataValue(dfi.VoiceSignatureAccessNumber, `${voiceSignaturePhoneNumber}')
        };
        dataValues.set(
            dfi.Voicesignaturestatus,
            new InsuranceAppDataValue(dfi.VoiceSignatureStatus, voiceSignatureResp.status)
        };
         // clear the callback status so a prior completed recording from a previous session
        // does not falsely satisfy the completeness check on the new session.
        dataValues.set(
            dfi.voicesignatureCallbackstatus,
            new InsuranceAppDataValue(dfi.VoiceSignatureCallbackstatus, '')
        };

        return voiceSignatureResp;
    };

    public updateVoiceSignature = async (
        applicationId: string.
        request: any,
        corrId: string,
        logData: LogData = {}
    ): Promise<any> => {
        const reqBody = {
            voiceSigID: request.voiceSigID,
            voicesigSource: request.voiceSigSource,
            voicesigDateTime: request.voiceSigDateTime,
        } as any;

        logger.info('Life App Update Voice Signature Request', {
            correlationId: corrId,
            body: reqBody.
            extAppId: applicationId,
              .logData,
        });

const pResponse = await this.put(corrId, `/v1/life/applications/${applicationId}`, JSON.stringify(reqBody));

        if (pResponse.result?.code === 0) {
            logger.info('Life App Update Voice Signature Response', {
                correlationId: corrId,
                response: pResponse,
                  .logData,
            });
        felse {
            logger.warn('WARN - Life App Update Voice Signature - Error', {
                correlationId: corrId,
                response: pResponse,
                   .logData,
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
               logData,
        });

        return this.get(corrId, `/v1/voice-signature/${signatureId}`).then((pResponse) => {
            return pResponse as GetVoiceSessionResponse;
        });
    };

    public getVoiceVendorstatus = async (corrId: string, logData: LogData = {});
        logger.info('Life App Get Voice Vendor Status', { correlationId: corrId, ...logData });

        return this.get(corrId, '/v1/voice-status/', (response: Response, respJson: any) => {
            const ret = {
                healthy: true,
                body: respJson,
            };

            if (response.status === 503) {
                ret.healthy = false;
            } else if (!response.ok) {
                logger.warn('wARN - InsuranceProviderAdapter did not return OK response', {
                    endpoint: '/v1/voice-status/',
                    correlationId: corrId,
                    status: response.status,
                    body: respJson,
                });
                if (response.status !== 400) {
throw new ApiError('ERR_IPA_RESPONSE', `Result: ${JSON.stringify(respJson)}');
                }
            }

            return ret;
        }).then((pResponse) => {
            return pResponse as VoiceVendorStatusReturn;
        });
    };

    private extractExternalAppInfo(
        pResponse: any.
        insuranceApp: InsuranceApplication,
        dataValues: Map<string, InsuranceAppDataValue>,
        corrId: string
    ) {
        if (pResponse.result?.code === 0 && undefined !== pResponse.payload) {
            const lifeAppId = pResponse.payload.applicationId;
const lifeAppstatus = pResponse.payload.application?.status ?? pResponse.payload.status;
const lifeAppSubstatus = pResponse.payload.application?.substatus ?? pResponse.payload.substatus;
            let quote;

            logger.info('Life AppId', { correlationId: corrId, lifeAppId, lifeAppstatus,

            if(lifeAppId){
                insuranceApp.externalAppId = lifeAppId;
dataValues.set(dfi.LifeInsuranceAppId, new InsuranceAppDataValue(dfi.LifeInsuranceAppId, lifeAppId));
            }

            if((lifeAppstatus){
                insuranceApp.externalAppstatus = lifeAppstatus;
                dataValues.set(
                    dfi.LifeInsuranceAppStatus,
                    new InsuranceAppDataValue(dfi.LifeInsuranceAppStatus, lifeAppstatus)
                };
            }

            if(lifeAppSubstatus){
                insuranceApp.externalAppSubstatus = lifeAppSubstatus;
                dataValues.set(
                    dfi.LifeInsuranceAppSubstatus,
                    new InsuranceAppDataValue(dfi.LifeInsuranceAppSubstatus, lifeAppSubstatus)
                };
            }

            if (pResponse.payload.billing?.status) {
                insuranceApp.externalBillingstatus = pResponse.payload.billing?.status;
                dataValues.set(
                    dfi.LifeInsuranceAppBillingStatus,
new InsuranceAppDataValue(dfi.LifeInsuranceAppBillingStatus, pResponse.payload.billing.status)
                };
            }

            if (pResponse.payload.underwriting?.class) {
                dataValues.set(
                    dfi.LifeInsuranceAppApprovedUnderwritingClass,
                    new InsuranceAppDataValue(
                        dfi.LifeInsuranceAppApprovedUnderwritingClass,
                        pResponse.payload.underwriting.class
                    ]
                };
            }

            if (pResponse.payload.underwriting?.status) {
                const prevUnderwritingstatus = insuranceApp.externalUnderwritingstatus;
                insuranceApp.externalUnderwritingstatus = pResponse.payload.underwriting.status;
                dataValues.set(
                    dfi.LifeInsuranceAppUnderwritingStatus,
                    new InsuranceAppDataValue(
                        dfi.LifeInsuranceAppUnderwritingStatus,
                        insuranceApp.externalunderwritingstatus
                    ]
                };

// if the underwriting status changed to "Approved", the update coverage premiums
                if(
                    prevUnderwritingstatus !== insuranceApp.externalUnderwritingstatus &&
                    insuranceApp.externalUnderwritingstatus === 'Approved'
                } {
                    logger.info('Life App Underwriting Status Changed to Approved', {
                        correlationId: corrId,
                        prevUnderwritingstatus,
                        newUnderwritingstatus: insuranceApp.externalUnderwritingstatus,
                    });
                    try{
                        quote = JSON.parse(insuranceApp.quoteJsoN);
                    } catch (err){
logger.error('ERRoR - Parsing Quote attached to application: $err.message}',{
                            error: err,
                            appId: insuranceApp.insuranceAppId,
                            extAppId: insuranceApp.externalAppId,
                        });
                    }

                    this.updatePremiums(pResponse, insuranceApp, dataValues, quote, corrId):
                }
            }

            if (pResponse.payload.insured?.status) {
                // old insured.status field
                insuranceApp.externalInsuredstatus = pResponse.payload.insured?.status;
                dataValues.set(
                    dfi.LifeInsuranceAppInsuredstatus,
new InsuranceAppDataValue(dfi.LifeInsuranceAppInsuredstatus, pResponse.payload.insured?.status)
                };
            } else if (pResponse.payload.research?.status) {
                // new research.status field
                insuranceApp.externalInsuredstatus = pResponse.payload.research?.status;
                dataValues.set(
                    dfi.LifeInsuranceAppInsuredstatus,
new InsuranceAppDataValue(dfi.LifeInsuranceAppInsuredstatus, pResponse.payload.research?.status)
                };
            }

            if(
                undefined !== pResponse.payload.billing?.firstPaymentDateOptions &&
                pResponse.payload.billing?.firstPaymentDateOptions.length > 0
            } {
const achoptions = JSON.stringify(pResponse.payload.billing?.firstPaymentDateoptions);
                logger.debug('Saving ACH First Payment Options', { achoptions });
                dataValues.set(
                    dfi.FirstBillingDateOptions,
                    new InsuranceAppDataValue(dfi.FirstBillingDateOptions, achoptions)
                };
            }
            if(
                undefined !== pResponse.payload.billing?.firstPaymentDateOptionsCreditCard &&
                pResponse.payload.billing?.firstPaymentDateOptionsCreditCard.length > 0
            } {
const cardoptions = JSON.stringify(pResponse.payload.billing?.firstPaymentDateOptionsCreditCard);
                logger.debug('Saving Card First Payment Options', { cardoptions });
                dataValues.set(
                    dfi.FirstBillingDateOptionsCard,
                    new InsuranceAppDataValue(dfi.FirstBillingDateOptionsCard, cardoptions)
                };
            }

            if (undefined !== pResponse.payload.maxCoverage) {
                dataValues.set(
                    dfi.LifeInsuranceProductMaxCoverage,
new InsuranceAppDataValue(dfi.LifeInsuranceProductMaxCoverage, pResponse.payload.maxCoverage)
                };

// if current product coverage applying for > max application coverage still allowed
                const appCoverage = dataValues.get(dfi.LifeInsuranceProductCoverage)?.value;
                const maxAppCoverage = pResponse.payload.maxCoverage;
                if (appCoverage && maxAppCoverage && undefined !== insuranceApp.quoteJsoN) {
                    const appCoverageValue = Number.parseFloat(appCoverage);
                    const maxAppCoverageValue = Number.parseFloat(maxAppCoverage);
                    if (maxAppCoverageValue < appCoverageValue) {
                        // coverage applying for > max coverage allowed for person
                        if (undefined === quote){
                            // parse quote attached to app if we need it
                            try {
                                quote = JSON.parse(insuranceApp.quoteJsoN);
                            } catch (err){
logger.error(`ERRoR - Parsing Quote attached to application: ${err.message}`,{
                                    error: err,
                                    appId: insuranceApp.insuranceAppId,
                                    extAppId: insuranceApp.externalAppId,
                                 });
                            }
                        }

// determine coverage options to use based on rate tier(underwritingClass)
const underwritingClass = insuranceApputils.getUnderwritingclass(dataValues);

                        const coverageoptions = insuranceAppService.getPrimaryCoverageoptions(
                            quote,
                            underwritingClass,
                            corrId
                        ];

                        if (undefined !== maxAppCoverage && undefined !== coverageoptions) {
                            /* eslint-disable-next-line no-restricted-syntax */
                            for (const option of coverageoptions) {
// use "for of" loop so we can break once we find matching coverage level
if (option.billingFrequency?.toLocaleLowerCase() === 'monthly')
                                     /* eslint-disable-next-line no-restricted-syntax */
                                    let foundCoverage = Number.NaN;
                                    let foundCoverageMonthlyPremium = '';
                                    option.coveragePremiums?.forEach((coveragePremium: any) => {
if (foundCoverage.toString() !== maxAppCoverage.toString()){
                                             if(
coveragePremium.coverage.toString() === maxAppCoverage.toString() ll // found quote for exact remaining coverage allowed
(coveragePremium.coverage.toString() < maxAppCoverage.toString() &&
                                                     (Number.isNaN(foundCoverage) Il
foundCoverage < coveragePremium.coverage))
                                             ) {
// found coverage for amount less than remaining coverage allowed but greater than previously found amount
                                                 foundCoverage = coveragePremium.coverage;
foundCoverageMonthlyPremium = coveragePremium.premium.toString(); // ?.toLocaleString("en-Us", {style: "currency",currency:"USD"7);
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
new InsuranceAppDataValue(dfi.AdjustedCoverage, '${foundCoverage}
                                     ];
                                    dataValues.set(
                                         dfi.AdjustedCoverageMonthlyPremium,
                                         new InsuranceAppDataValue(
                                             dfi.AdjustedCoverageMonthlyPremium,
                                             foundCoverageMonthlyPremium
                                         ]
                                     ];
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
                };
            }

            if (undefined !== pResponse.payload.policyNumber) {
                dataValues.set(
                    dfi.policyNumber,
                    new InsuranceAppDataValue(dfi.policyNumber, pResponse.payload.policyNumber)
                };
            }

            if (undefined !== pResponse.payload.billing?.failedVerificationAttempts) {
                dataValues.set(
                    dfi.FailedBillingVerificationAttempts,
                    new InsuranceAppDataValue(
                        dfi.FailedBillingVerificationAttempts,
                         `${pResponse.payload.billing.failedVerificationAttempts}`
                    ]
                };
            }

            let docIdList = ;
            if (undefined !== pResponse.payload.documents?.files) {
                // eslint-disable-next-line no-restricted-syntax
                for (const file of pResponse.payload.documents.files) {
                    if (docIdList.length > 0){
                        docIdList += ',';
                    }
                    docIdList += file.documentId;
                }
            }
            if (docIdList.length > 0){
dataValues.set(dfi.AppDocIdList, new InsuranceAppDataValue(dfi.AppDocIdList, docIdList));
                logger.info('Set App Documents', {
                    correlationId: corrId,
                    appId: insuranceApp.insuranceAppId,
                    lifeAppId,
                    lifeAppstatus,
                    lifeAppSubstatus,
                    appDocIdList: docIdList,
                    files: pResponse.payload.documents?.files,
                });
            } else {
// document hack - uncomment next line to use examples docs if CAs is not being asked to generate documents
                // if ("true" !== dataValues.get(dfi.CreateDocuments)?.value) {
//  dataValues.set(dfi.AppDocIdList, new InsuranceAppDataValue(dfi.AppDocIdList, "929c6359-4bbd-4fc9-9695-3f4306364ec9,00ea38c1-374c-4247-981b-074a63c7b934"));
//  logger.warn("wARN - setting to MoCK App Documents", { correlationId: corrId, appId: insuranceApp.insuranceAppId, lifeAppId, lifeAppstatus, lifeAppSubstatus)

                logger.debug('No App Documents yet', {
                    correlationId: corrId,
                    appId: insuranceApp.insuranceAppId,
                    lifeAppId,
                    lifeAppstatus,
                    lifeAppSubstatus,
                });
            }

            if(
                insuranceApp.externalAppstatus &&
                insuranceApp.externalAppstatus?.toLocaleLowerCase() !== 'inprogress'
            } {
dataValues.set(dfi.HealthQuestionsLocked, new InsuranceAppDataValue(dfi.HealthQuestionsLocked, 'true'));
                logger.info('Locking Identity Info fields and Underwriting Health Questions', {
                    correlationId: corrId,
                    appId: insuranceApp.insuranceAppId,
                    lifeAppId,
                    underwritingstatus: insuranceApp.externalUnderwritingstatus,
                });
            }
         else{
            logger.warn('WARN - Life App Not in Response', {
                correlationId: corrId,
                code: pResponse.result?.code,
                payload: pResponse.payload,
                pResponse,
            });
        }
    }

    private updatePremiums(
        pResponse: any.
        insuranceApp: InsuranceApplication,
        dataValues: Map<string, InsuranceAppDataValue>,
        quote: any.
        corrId: string
    ) {
        if (quote?.tieredCoverageoptions?.length > 0) {
            const underwritingClass = pResponse.payload.underwriting?.class;
logger.info('Set Premiums based on Underwriting Class', { correlationId: corrId, underwritingclass });
            // update premiums based on underwriting class
insuranceAppService.setPrimaryPremiumFromQuote(dataValues, insuranceApp, quote, corrId);
insuranceAppService.setRiderPremiumsFromQuote(dataValues, insuranceApp, quote, corrId);
        }
    }

    // returns the value for the fieldCode specified, from the dataValues, if an entry exists
private nonEmptyValue(dataValues: Map<string, InsuranceAppDataValue>, fieldCode: string):string | undefined {
        const value = dataValues.get(fieldCode)?.value;
        if (undefined !== value && value.trim().length > 0) {
            return value.trim();
        }
        return undefined;
    }

    private isProductUsingRawQuestions(insuranceApp: InsuranceApplication): boolean {
        return(
            insuranceApp.segments?.some((segment) => {
                return segment.segmentJsonobj?.fieldGroups?.some((fieldGroup) => {
                    return fieldGroup?.dataFields?.some((dataField: any) => {
                        return(
                            dataField?.fieldCode?.startsWith('FIELD-HEALTH-QUESTION-') &&
                            dataField?.questionId &&
                             !dataField.fieldCode.endsWith('-OPTIONS')&&
                             !dataField.fieldCode.endsWith('-OPTIONS-ALL')
                        ];
                    });
                });
            ) ?? false
        };
    }

// returns the boolean value for the fieldCode specified, from the dataValues, if an entryexists and is not empty, otherwise undefined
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
        // {
              "result": {
               "code": -2,
               "message": "Invalid/Missing Input",
               "apiVer": "1.0.0",
               "correlationId":"ee87b554-51d9-4b3e-8e73-ee0452eb94f6",
               "errors":[
        // {
                   "cOde": "INVALID_REQUEST_DATA",
//"message": "Request Validation Failed 0H46A2UG3J0NF:0000000B.| FormatError:The field is an incorrect type or not in the required format.:Account number wasinvalid.:accountNumber",
                   "timestamp": "2025-02-11T18:38:28Z"
        // }
        // ]
        // }
        // }
        let msg: string = '';
        let i = o;
        pResponse.result?.errors?.forEach((err) => {
            let eMsg = err.message;
const components = eMsg?.split('i'); // separate message general error line from details line
            if (undefined !== components && components.length > 1) {
const parts = components[1j?.split(':'); // split detail line into component parts
                if (undefined !== parts && parts.length > 1) {
                    if (parts.length > 2) {
// part 2 is specific, part 1 is general info, part 0 is code, part 4 is property
eMsg = `${parts[2]} In${parts[1]}`; // show specific line, and general info line
                     else
                        eMsg += parts[1];
                    }
                }
            }
            if(i>o){
                msg +=  In';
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
      @param corrId The correlation id to be logged as part of error catching
     * @param endPoint The endPoint to call. Do not include the base path.
* @param handleResponse This function has a default value that will log any errors andreturn what we get back from the service as an any type. However, you can hijack this method todo data transformation on the object, or log something specifically. what is returned is whatwe want to return from the parent function.
* @returns A response from a get request on an endPoint found in Insurance Provider Adapter.
     */
    private get = async (
        corrId: string,
        endPoint: string,
        handleResponse = (response: Response, respJson: any): any => {
            if (!response.ok) {
                logger.warn('wARN - InsuranceProviderAdapter did not return OK response',
                    endPoint,
                    correlationId: corrId,
                    status: response.status,
                    body: respJson,
                });
                if (response.status !== 400) {
throw new ApiError('ERR_IPA_RESPONSE', `Result: ${JSON.stringify(respJson)}');
                }
            }

            return respJson;
        }
    ): Promise<any> => {
const response = await microserviceFetch.fetch(corrId, this.buildFullUrl(endPoint), null);
        const respJson = await response.json();

        return handleResponse(response, respJson);
    };

private post = async (corrId: string, endPoint: string, reqBody: string, logData: LogData ={}): Promise<any> => {
        logger.info('calling POST', { correlationId: corrId, endpoint, reqBody, ...logData });

        const url = this.buildFullUrl(endPoint);
        const response = await microserviceFetch.post(corrId, url, reqBody, null);
        const respJson = await response.json();
// logger.debug("posT Response", { correlationId: corrId, ok: response.ok, status: response.status, body: respJson, ...logData });

        if (!response.ok) {
            logger.warn('wARN - InsuranceProviderAdapter did not return OK response', {
                endPoint,
                correlationId: corrId,
                status: response.status,
                body: respJson,
                   logData,
            });
            if (response.status !== 400) {
                throw new ApiError('ERR_IPA_RESPONSE', `Result: ${JSON.stringify(respJson)}`);
            }
        }
        return respJson;
    };

private put = async (corrId: string, endPoint: string, reqBody: string, logData: LogData ={}): Promise<any> => {
        logger.info('calling PUT', { correlationId: corrId, endpoint, reqBody, ...logData );

        const url = this.buildFullUrl(endPoint);
        const response = await microserviceFetch.put(corrId, url, reqBody, null, null);
        let respJson: any;
        try {
            respJson = await response.json();
        } catch (error) {
            if (!response.ok && response.status === 500) {
logger.warn('wARN - InsuranceProviderAdapter returned an unreadable PUT response', {
                    endPoint,
                    correlationId: corrId,
                    status: response.status,
                        logData,
                });
const apiError = new ApiError('ERR_IPA_RESPONSE', `HTTP status: ${response.status}`);
                (apiError as IApiErrorwithstatus).status = response.status;
                throw apiError;
            }
            throw error;
        }
        logger.info('PUT Response', {
            correlationId: corrId,
            ok: response.ok,
            status: response.status,
            body: respJson,
               logData,
        });

        if (!response.ok) {
            logger.warn('wARN - InsuranceProviderAdapter did not return OK response', {
                endPoint,
                correlationId: corrId,
                status: response.status,
                body: respJson,
                   .logData,
            });
            if (response.status !== 400) {
const apiError = new ApiError('ERR_IPA_RESPONSE', `Result: ${JSON.stringify(respJson)}`);
                (apiError as IApiErrorwithstatus).status = response.status;
                throw apiError;
            }
        }
        return respJson;
    };

    private buildFullUrl = (urlPath: string) => {
        const fullUrl = `${process.env.IPA_API_HOsT}${process.env.IPA_API_BASE_PATH}${urlPath}`;
        if(!isMockIpaEnabled()){
            return fullUrl;
        }

        let mockUrl: URL;
        try {
            mockUrl = new URL(process.env.MOCK_IPA_URL ?? '');
        catch
throw new ApiError('ERR_MOCK_IPA_CONFIG', 'MOCK_IPA_URL must be a Valid absolute URL');
        }

        return '${mockUrl.href.replace(/\/+$/, `)}${urlPath}`;
    };

    private checkLifeSystemsTimeout(rsp: any): boolean {
        let result = false;
        const errors = rsp?.result?.errors;
        // eslint-disable-next-line no-restricted-syntax
        for (const error of errors) {
            // use "for of" loop so we can break once we find matching coverage level
            if (error.Code === 'GATEWAY_TIMEOUT_ERROR') {
                result = true;
            }
        }
        return result;
    }

    private respondLifesystemsTimeout(): casUpdateResult {
const appResult = new AppResult(appResultCode.RC_GATEWAY_TIMEOUT, 'Life Systems GatewayTimeout');
        appResult.setBanner(
            bannerType.ERROR,
            false,
            'Uh oh, we could not process that information.',
'There was an issue processing the information provided due to a temporary system availability issue. ' +
                'Please wait a moment and try saving your information again. ' +
                'If this issue continues to persist please contact us at {lphoneNumber}}.'
        };
        return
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
            if ((error.code === 'CONFLICT_ERROR') {
                result = true;
            }
        }
        return result;
    }

    private respondLifeSystemsConflict(): casUpdateResult {
const appResult = new AppResult(appResultCode.RC_CONFLICT, 'Life Systems Conflict Error');
        appResult.setBanner(
            bannerType.ERROR,
            false,
            'uh oh, we could not process that information.',
            'There was an issue processing the information provided. ' +
                'Please check your entries and try saving the information again. ' +
                'If this issue continues to persist please contact us at phoneNumber}}.'
        };
        return +
            appResultCode: appResultCode.RC_CONFLICT,
            updateQuote: false,
            appResult,
            apiError: new ApiError('ERR_CONFLICT', 'Life Systems Conflict Error'),
        };
    }

    private checkLifeSystemsError(rsp: any): boolean {
return rsp?.result?.errors?.some((error: { code?: string }) => error.code ==='LIFE_SYSTEM_ERROR') ?? false;
    }

    private respondLifeSystemsFailure(): casUpdateResult {
const appResult = new AppResult(appResultCode.RC_SYsTEM_FAIL, 'Life Systems ProcessingError');
        appResult.setBanner(
            bannerType.ERROR,
            false,
            'Wwelu2o19re unable to complete your request.',
'Select Save & Continue to try again. If the problem continues, save and close the application, then try again later.'
        };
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
        field: any.
        value: any
    ): InputFieldError | undefined {
        if(field){
            const pct = Number.parseFloat(value);
            if (Number.isNaN(pct) || pct < 0 || pct > 100) {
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
        field: any.
        value: any
    ): InputFieldError | undefined {
        if(field){
            const amtstr = value?.replaceAll(/[^0-9.-]+/g, '');
            const amt = Number.parseFloat(amtstr);
            if (Number.isNaN(amt) || amt < 0) {
                return {
                    code: appResultCode.RC_BAD_DATA,
                    fieldCode: errorFieldCode,
                    fieldMessage: errorFieldMessage,
                as InputFieldError;
            }
        }

        return undefined;
    }

private checkForwyomingInputErrors(dataValues: Map<string, InsuranceAppDataValue>): InputFieldError[] ] undefined {
        const errors: InputFieldError[] = [];
        for (let i = 0; i < this.MAX_WYOMING_SURRENDER_POLICIES; i++) {
            const field = dataValues.get(dfi.ExistingCoverageSurrenderChargeAmount(i))?.value;
const hasSurrenderCharge = this.strToBool(dataValues, dfi.ExistingCoverageSurrenderCharge(i));

            if (hasSurrenderCharge && undefined !== field && field.trim().length > 0) {
                const surrenderField = JSON.parse(field);
                const percentageError = this.checkForPercentageField(
                    dfi.ExistingCoverageSurrenderChargeAmount(i),
                     'Please provide the surrender charge percentage',
                    surrenderField.Surrender_Charge_Percentage,
                    surrenderField.Surrender_Charge_Percentage_Value
                };
                const dollarAmountError = this.checkForDollarAmountField(
                    dfi.ExistingCoverageSurrenderChargeAmount(i),
                     'Please provide the surrender charge dollar amount'
                    surrenderField.Surrender_Charge_Dollar_Amount,
                    surrenderField.Surrender_Charge_Dollar_Amount_Value
                };
                errors.push(
...[percentageError, dollarAmountError].filter((e): e is InputFieldError => e !== undefined)
                };
            else if (hasSurrenderCharge){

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

        return errors.length > 0 ? errors : undefined;
    }

    private getExistingPolicyInformation(
        dataValues: Map<string, InsuranceAppDataValue>,
        state: string | undefined
    ): any[] {
        let innerstate: string | undefined = state;
        if (undefined === state) {
            innerstate = '';
        }

        const existingPolicies: any[] = [];
        const maxEntries =
innerState.toUpperCase() === 'WY' ? this.MAX_WYOMING_SURRENDER_POLICIES : this.MAX_EXISTING_POLICIES;
        for (let i = 0; i < maxEntries; i++){
            const toAdd = {
                carrierName: ',
                policyNumber: undefined,
                surrenderChargeKnown: undefined,
                surrenderChargePercentage: undefined,
                surrenderChargeDollarAmount: undefined,
            };
const existingCoverageName = this.nonEmptyValue(dataValues, `FIELD-EXISTING-COVERAGE-NAME-${i}`);

            if (undefined !== existingCoverageName) {
                toAdd.carrierName = existingCoverageName;
toAdd.policyNumber = this.nonEmptyValue(dataValues, `FIELD-EXISTING-COVERAGE-POLICY-NUMBER-${i}`);
            }

            if (innerState === 'wY'){
const field = dataValues.get(dfi.ExistingCoverageSurrenderChargeAmount(i))?.value;
const hasSurrenderCharge = this.strToBool(dataValues, dfi.ExistingCoverageSurrenderCharge(i));

                toAdd.surrenderChargeKnown = hasSurrenderCharge;

                if (hasSurrenderCharge && undefined !== field && field.trim().length > 0) {
                    const surrenderField = JSON.parse(field);
toAdd.surrenderChargePercentage = surrenderField.Surrender_Charge_Percentage_Value;
toAdd.surrenderChargeDollarAmount = surrenderField.Surrender_Charge_Dollar_Amount_Value?.replaceAll(
                        /[^0-9.-]+/g,
                         ` `
                    ];
                }
            }
            if ((toAdd.carrierName.length > 0) {
                existingPolicies.push(toAdd);
            }
        }
        return existingPolicies;
    }

private getNaicReplacementPolicyInformation(dataValues: Map<string, InsuranceAppDataValue>: any[] {
        const policies: any[] = [];
const hiddenFieldValue = dataValues.get('GROUP-NAIC-REPLACEMENT-DETAILS-HIDDEN-FIELD')?.Value;
        if (undefined === hiddenFieldValue || hiddenFieldValue.trim().length === 0) {
            return policies;
        }

        const entries: Record<string, string>[] = JSON.parse(hiddenFieldValue);
        const maxEntries = Math.min(entries.length, this.MAX_NAIC_REPLACEMENT_POLICIES);

        for ((let i = 0; i < maxEntries; i++) {
            const entry = entries[il;
            const carrierName = entry.insurerName?.trim();
            if (undefined !== carrierName && carrierName.length > 0) {
                policies.push({
                    carrierName,
                    policyNumber: entry.contractPolicyNumber?.trim() || undefined,
                    reasonForReplacement: entry.reasonForReplacement?.trim() || undefined,
                    replacementType: entry.replacementType?.trim() || undefined,
                    insuredorAnnuitant: entry.insuredorAnnuitant?.trim() || undefined,
                    typeofCoverage: entry.typeofCoverage?.trim() || undefined,
                    amountofCoverage: entry.amountofCoverage?.trim() || undefined,
                    replacedorFinancing: entry.replacedorFinancing?.trim() || undefined,
                });
            }
        }
        return policies;
    }

private getNonNaicReplacementPolicyInformation(dataValues: Map<string, InsuranceAppDataValue>): any[] {
        const policies: any[] = [];
const hiddenFieldValue = dataValuesS.get('GROUP-NON-NAIC-REPLACEMENT-DETAILS-HIDDEN-FIELD')?.Value;
        if (undefined === hiddenFieldValue || hiddenFieldValue.trim().length === 0) {
            return policies;
        }

        const entries: Record<string, string>[] = JSON.parse(hiddenFieldValue);
        const maxEntries = Math.min(entries.length, this.MAX_NON_NAIC_REPLACEMENT_POLICIES);

        for (let i = 0; i < maxEntries; i++){
            const entry = entries[i];
            const carrierName = entry.insurerName?.trim();
            if (undefined !== carrierName && carrierName.length > 0) {
                policies.push({
                    carrierName,
                    policyNumber: entry.contractPolicyNumber?.trim() || undefined,
                    reasonForReplacement: entry.reasonForReplacement?.trim() || undefined,
                    replacementType: entry.replacementType?.trim() || undefined,
                    insuredorAnnuitant: entry.insuredorAnnuitant?.trim() l I undefined,
                    typeofCoverage: entry.typeofCoverage?.trim() l undefined,
                    amountofCoverage: entry.amountofCoverage?.trim() || undefined,
                    replacedorFinancing: entry.replacedorFinancing?.trim() || undefined,
                });
            }
        }
        return policies;
    }

    private assignAllocations(beneficiaries: any[], beneLength: number) {
        const allocations = [0, 100, 50, 33, 25];
        const bCnt = beneLength;
        const alloc = allocations[bCnt];

        beneficiaries.forEach((beneficiary: any) => {
            if (bCnt === 3){
                if (beneficiary === beneficiaries[o]){
                    beneficiary.allocationPercentage = 34;
                else {
                    beneficiary.allocationPercentage = 33;
                }
            else{
                beneficiary.allocationPercentage = alloc;
            }
        });
    }

    /**
     * Returns and error indicating that the beneficiaries provided contains more
      * than one estate beneficiary. This will not do the check itself, but throw
      * the error associated with it.
       @param beneficiaries The beneficiaries list we send to CAs.
       @param errorMessage The error message we want to report back in the error
     * payload.
       @param metadata The logging metadata.
       @returns A casUpdateResult that reflects the business rule that no more
     * than one estate beneficiary can exist on a policy.
     */
    private errorForMultipleEstates(
        beneficiaries: any[],
        errorMessage: string,
        metadata: IFicusLoggerMetadata
    ): casUpdateResult {
        logger.warn('wARN - Life App Update Beneficiaries with more than one estate', metadata);
const appResult = new AppResult(appResultCode.RC_BAD_DATA, 'Update Beneficiaries Error');

        beneficiaries
            .filter((b: any) => (b.type ?? ').tolowerCase() === 'estate')
            .forEach((b) => {
                appResult.addInputFieldError({
                    code: appResultCode.RC_INVALID_ESTATE_COUNT,
fieldMessage: "The applicant's estate may only be listed once. Please update your selections.",
                    fieldCode:`FIELD-BENEFICIARY-TYPE-${b.num}`,
                });
            });

        appResult.setBanner(
            bannerType.ERROR,
            false,
            "uh oh, looks like there's an issue with beneficiary types.",
"The insured's estate can only be named as a beneficiary once. Please update your selections"
        };

        return
            appResultCode: appResultCode.RC_BAD_DATA,
            updateQuote: false,
            appResult,
            apiError: new ApiError('ERR_INVALID_DATA', errorMessage),
        };
    }
}

export const ipaApiclient = new InsuranceProviderAdapterApiclient();
