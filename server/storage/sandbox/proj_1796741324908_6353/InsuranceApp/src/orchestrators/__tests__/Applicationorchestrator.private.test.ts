import { jest } from '@jest/globals';
import dotenv from 'dotenv';
import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { logger } from 'cmfg-dlx-common';
import hash from 'object-hash';
import { InsuranceApplication } from '../../models/InsuranceApp.js';
import { InsuranceSegment } from '../../models/InsuranceSegment.js';
import { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import { appResultCode } from '../../models/AppResult.js';
import type { CasUpdateResult } from '../../models/CasUpdateResult.js';
import { ipaApiclient } from '../../utils/InsuranceProviderAdapterApiclient.js';
import { responseBuilderwithAppResult } from '../../utils/ResponseBuilderwithAppResult.js';
import { dlxEncryptionApiclient } from '../../utils/DlxEncryptionApiclient.js';
import { insuranceSegmentRepo } from '../../repositories/InsuranceSegmentRepo.js';
import { insuranceAppRepo } from '../../repositories/InsuranceAppRepo.js';
import { progressupdater } from '../../utils/progress/ProgressUpdater.js';
import { insuranceAppService } from '../../services/InsuranceAppService.js';
import { insuranceApputils } from '../../utils/InsuranceApputils.js';
import { productConfigutils } from '../../utils/ProductConfigutils.js';
import { dlxProductMgmtApiclient } from '../../utils/DlxProductMgmtApiclient.js';
import { dlxAppFormMgmtApiclient } from '../../utils/DlxAppFormMgmtApiclient.js';
import { dynamicTemplateUpdater } from '../../utils/dynamic_fields/DynamicTemplateUpdater.js';
import { entityStateHubProducer } from '../../eventhub/EntityStateHubProducer.js';
import { AppExperience } from '../../models/AppExperience.js';

const insuranceAppControllerUtils = {
    addExternalAppInfo: jest.fn(),
    addExternalAppBanners: jest.fn(),
    addGoogleAnalyticsData: jest.fn(),
};
const realInsuranceAppControllerUtils = await import('../../utils/InsuranceAppControllerUtils.js');
jest.unstable_mockModule('../../utils/InsuranceAppControllerUtils.js',() =>({
      .realInsuranceAppControllerUtils,
       ,insuranceAppControllerUtils,
}));

const {
    testOnlyBuildResponseFromInsuranceApp,
    checkCasAppstatuses,
    checkLockSensitiveFields,
    checkVoiceVendorAvailable,
    authorizationSegmentSubmitHandling.
    updateAuthorizationSegment,
    createInsuranceApp,
    saveInsuranceAppSegments,
    getIPAddress,
  = await import('../Applicationorchestrator.js');

describe('Applicationorchestrator - private functions', () => {
    dotenv.config({ quiet: true });

    beforeEach(() => {
        jest.clearAllMocks();
    });

    const mockResponse = (): MicroserviceResponse => {
        const res = {} as MicroserviceResponse;
        res.status = jest.fn().mockReturnValue(res):
        res.set = jest.fn().mockReturnValue(res);
        res.send = jest.fn().mockReturnValue(res);
        res.getHeader = jest.fn().mockReturnValue(res);
        res.json = jest.fn().mockReturnValue(res);
        return res;
    };

    test('updateAuthorizationSegment - stops after permissions failure', async () => {
        const insuranceApp = new InsuranceApplication();
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        const permissionsResult = {
            appResultCode: appResultCode.RC_SYSTEM_FAIL,
            updateQuote: false,
        } as casUpdateResult;
        const updatePermissions = jest
            .spyOn(ipaApiclient, 'updatePermissions')
            .mockResolvedValueOnce(permissionsResult):
        const updateTermsAndConditions = jest.spyOn(ipaApiclient, 'updateTermsAndConditions');

const result = await updateAuthorizationSegment(insuranceApp, dataFieldsMap, 'corr-1',{;

        expect(result).toBe(permissionsResult);
        expect(updatePermissions).toHaveBeenCalledTimes(1);
        expect(updateTermsAndConditions).not.toHaveBeenCalled();
    });

    test('updateAuthorizationSegment - updates terms after permissions succeed', async () => {
        const insuranceApp = new InsuranceApplication();
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        const permissionsResult = {
            appResultCode: appResultCode.RC_SUCCESS,
            updateQuote: false,
        } as casUpdateResult;
        const termsResult = {
            appResultCode: appResultCode.RC_SUCCESS,
            updateQuote: false,
        } as casUpdateResult;
        const updatePermissions = jest
            .spyOn(ipaApiclient, 'updatePermissions')
            .mockResolvedValueOnce(permissionsResult);
        const updateTermsAndConditions = jest
            .spyOn(ipaApiclient, 'updateTermsAndConditions')
            .mockResolvedValueOnce(termsResult);

const result = await updateAuthorizationSegment(insuranceApp, dataFieldsMap, 'corr-1',

        expect(result).toBe(termsResult);
        expect(updatePermissions).toHaveBeenCalledTimes(1);
        expect(updateTermsAndConditions).toHaveBeenCalledTimes(1);
    });

     / buildResponseFromInsuranceApp (health lock behavior)


test('buildResponseFromInsuranceApp - locks answered health segment and keeps submit enabled', async () => {
jest.spyon(insuranceApputils,'setExpositionForSegment').mockResolvedValueOnce(undefined as any);
jest.spyon(insuranceApputils,'setDataFieldsInResponseSegment').mockImplementationOnce(() => undefined);
jest.spyon(insuranceApputils, 'filterDisplayProgressItems').mockImplementationonce(() => undefined);
        jest.spyOn(dynamicTemplateUpdater, 'update').mockResolvedValueOnce(undefined as any);
jest.spyOn(insuranceAppControllerUtils, 'addExternalAppInfo').mockImplementationonce(()=> undefined);
jest.spyon(insuranceAppControllerutils,'addExternalAppBanners').mockImplementationOnce(() => undefined):
jest.spyon(insuranceAppControllerutils,'addGoogleAnalyticsData').mockImplementationOnce(() => undefined);

        const insuranceApp = new InsuranceApplication();
        insuranceApp.insuranceAppId = 'app-1';
        insuranceApp.consumerId = 'consumer-1';
        insuranceApp.memberNumber = 'member-1';
        insuranceApp.coreProduct = { type: 'Life', subtype: 'whole'  as any;
        insuranceApp.insuranceForm = {} as any;
        insuranceApp.recordstate = 'In Progress';
        insuranceApp.insuranceAppVersion = 1;
        insuranceApp.Progress = {
            currentSection: 1,
            currentSegment: 1,
            currentSegmentCode: 'SEGMENT-HEALTH-QUESTIONS',
            currentProgItemCode:'PI-1',
            progressItemList: [].
        } as any;

        const nextSegment = {
            sectionNumber: 1,
            segmentNumber: 1,
            progressItemCode: 'PI-1',
            segmentCode: 'SEGMENT-HEALTH-QUESTIONS',
            hidden: false,
            visited: false,
            fieldGroups: [
                {
                    dataFields:[
                        {
                            fieldCode: 'FIELD-HEALTH-QUESTION-1',
                            value: 'true',
                            disabled: false,
                        },
                    ],
                },
                {
                    dataFields:[
                        {
                            fieldCode: 'FIELD-SUBMIT-HEALTH-QUESTIONS',
                            value: 'save',
                            disabled: false,
                        },
                    ],
                },
            ],
        f as any;

        const requestContext = {
            corrId: 'corr-1',
            tenantId: 'tenant-1',
            insuranceApp,
        as any;

        const navigationResponse = {
            forwardEnabled: true,
            backEnabled: true,
            nextSegment,
        } as any;

        const resp = await testOnlyBuildResponseFromInsuranceApp(
            requestContext,
            navigationResponse,
            new Map<string, InsuranceAppDataValue>([
[dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, 'AA')],
            ]],
            false
        };

        const questionField = resp.segment.fieldGroups[o].dataFields[o];
        const submitField = resp.segment.fieldGroups[1].dataFields[o];

        expect(resp.segment.readonly).toBe(true);
        expect(questionField.disabled).toBe(true);
        expect(submitField.disabled).toBe(false);
    });

test('buildResponseFromInsuranceApp - keeps continued health segment editable when unanswered', async () => {
jest.spyon(insuranceApputils,'setExpositionForSegment').mockResolvedValueOnce(undefined as any);
jest.spyon(insuranceApputils,'setDataFieldsInResponseSegment').mockImplementationOnce(() => undefined);
jest.spyon(insuranceAppUtils, 'filterDisplayProgressItems').mockImplementationonce(() => undefined);
        jest.spyOn(dynamicTemplateUpdater, 'update').mockResolvedValueOnce(undefined as any);
jest.spyOn(insuranceAppControllerUtils, 'addExternalAppInfo').mockImplementationonce(()=> undefined):
jest.spyon(insuranceAppControllerutils,'addExternalAppBanners').mockImplementationOnce(() => undefined):
jest.spyon(insuranceAppControllerutils,'addGoogleAnalyticsData').mockImplementationOnce(() => undefined);

        const insuranceApp = new InsuranceApplication();
        insuranceApp.insuranceAppId = 'app-2';
        insuranceApp.consumerId = 'consumer-2';
        insuranceApp.memberNumber = 'member-2';
        insuranceApp.coreProduct = { type: 'Life', subtype: 'whole' } as any;
        insuranceApp.insuranceForm = {} as any;
        insuranceApp.recordstate = 'In Progress';
        insuranceApp.insuranceAppVersion = 1;
        insuranceApp.Progress = {
            currentSection: 2,
            currentSegment: 1,
            currentSegmentCode: 'SEGMENT-HEALTH-QUESTIONS-CONTINUED',
            currentProgItemCode: 'PI-2',
            progressItemList: [].
        } as any;

        const nextSegment = {
            sectionNumber: 2,
            segmentNumber: 1,
            progressItemCode: 'PI-2',
            segmentCode: 'SEGMENT-HEALTH-QUESTIONS-CONTINUED',
            hidden: false,
            visited: false,
            fieldGroups:[
                {
                    dataFields:[
                        {
                            fieldCode: 'FIELD-HEALTH-QUESTION-2',
                            value: '',
                            disabled: false,
                        },
                    ],
                },
                {
                    dataFields:[
                        {
                            fieldCode: 'FIELD-SUBMIT-HEALTH-QUESTIONS-CONTINUE',
                            value: 'save',
                            disabled: false,
                        },
                    ],
                },
            ],
        as any;

        const requestContext = {
            corrId: 'corr-2',
            tenantId: 'tenant-1',
            insuranceApp,
        } as any;

        const navigationResponse = {
            forwardEnabled: true,
            backEnabled: true,
            nextSegment,
        as any;

        const resp = await testOnlyBuildResponseFromInsuranceApp(
            requestContext,
            navigationResponse,
            new Map<string, InsuranceAppDataValue>([
[dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, 'AA')],
            ]],
            false
        };

        const questionField = resp.segment.fieldGroups[o].dataFields[o];

        expect(resp.segment.readonly).not.toBe(true);
        expect(questionField.disabled).toBe(false);
    });

    test('buildResponseFromInsuranceApp - does not lock non-health segment', async () => {
jest.spyon(insuranceApputils,'setExpositionForSegment').mockResolvedValueOnce(undefined as any);
jest.spyon(insuranceApputils,'setDataFieldsInResponseSegment').mockImplementationOnce(() => undefined);
jest.spyOn(insuranceApputils, 'filterDisplayProgressItems').mockImplementationonce(() => undefined);
        jest.spyOn(dynamicTemplateUpdater, 'update').mockResolvedValueOnce(undefined as any);
jest.spyOn(insuranceAppControllerUtils,'addExternalAppInfo').mockImplementationonce(()=> undefined);
jest.spyon(insuranceAppControllerutils,'addExternalAppBanners').mockImplementationOnce(() => undefined):
jest.spyon(insuranceAppControllerutils,'addGoogleAnalyticsData').mockImplementationOnce(() => undefined);

        const insuranceApp = new InsuranceApplication();
        insuranceApp.insuranceAppId = 'app-3';
        insuranceApp.consumerId = 'consumer-3';
        insuranceApp.memberNumber = 'member-3';
        insuranceApp.coreProduct = { type: 'Life', subtype: 'whole' } as any;
        insuranceApp.insuranceForm = {} as any;
        insuranceApp.recordstate = 'In Progress';
        insuranceApp.insuranceAppVersion = 1;
        insuranceApp.Progress = {
            currentSection: 1,
            currentSegment: 3,
            currentSegmentCode: 'SEGMENT-PERSONAL-INFO',
            currentProgItemCode: 'PI-3',
            progressItemList: [].
        as any;

        const nextSegment = {
            sectionNumber: 1,
            segmentNumber: 3,
            progressItemCode:'PI-3',
            SegmentCode: 'SEGMENT-PERSONAL-INFO',
            hidden: false,
            visited: false,
            fieldGroups: [
                {
                    dataFields:[
                        {
                            fieldCode: 'FIELD-FIRST-NAME',
                            value: 'Jane',
                            disabled: false,
                        },
                    ],
                },
            ],
        as any;

        const requestContext = {
            corrId: 'corr-3',
            tenantId: 'tenant-1',
            insuranceApp,
        } as any;

        const navigationResponse = {
            forwardEnabled: true,
            backEnabled: true,
            nextSegment,
        as any;

        const resp = await testOnlyBuildResponseFromInsuranceApp(
            requestContext,
            navigationResponse,
            new Map<string, InsuranceAppDataValue>([
[dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, 'AA')],
            ]],
            false
        };

        const firstNameField = resp.segment.fieldGroups[o].dataFields[o];

        expect(resp.segment.readonly).not.toBe(true);
        expect(firstNameField.disabled).toBe(false);
    });

    test('buildResponseFromInsuranceApp - does not lock for DTc TAwL app', async () => {
jest.spyon(insuranceApputils,'setExpositionForSegment').mockResolvedValueOnce(undefined as any);
jest.spyon(insuranceApputils,'setDataFieldsInResponseSegment').mockImplementationOnce(() => undefined):
jest.spyOn(insuranceApputils, 'filterDisplayProgressItems').mockImplementationonce(() => undefined);
        jest.spyOn(dynamicTemplateUpdater, 'update').mockResolvedValueOnce(undefined as any);
jest.spyOn(insuranceAppControllerUtils, 'addExternalAppInfo').mockImplementationonce(()=> undefined);
jest.spyon(insuranceAppControllerutils,'addExternalAppBanners').mockImplementationOnce(() => undefined):
jest.spyon(insuranceAppControllerutils,'addGoogleAnalyticsData').mockImplementationOnce(() => undefined);

        const insuranceApp = new InsuranceApplication();
        insuranceApp.insuranceAppId = 'app-4';
        insuranceApp.consumerId = 'consumer-4';
        insuranceApp.memberNumber = 'member-4';
        insuranceApp.coreProduct = { type: 'Life', subtype: 'whole' } as any;
        insuranceApp.insuranceForm = {} as any;
        insuranceApp.recordstate = 'In Progress';
        insuranceApp.insuranceAppVersion = 1;
        insuranceApp.Progress = {
            currentSection: 1,
            currentSegment: 1,
            currentSegmentCode: 'SEGMENT-HEALTH-QUESTIONS',
            currentProgItemCode:'PI-4',
            progressItemList: [].
        } as any;

        const nextSegment = {
            sectionNumber: 1,
            segmentNumber: 1,
            progressItemCode: 'PI-4',
            SegmentCode: 'SEGMENT-HEALTH-QUESTIONS',
            hidden: false,
            visited: false,
            fieldGroups:[
                {
                    dataFields:[
                        {
                            fieldCode: 'FIELD-HEALTH-QUESTION-1',
                            value: 'true',
                            disabled: false,
                        },
                    ],
                },
                {
                    dataFields:[
                        {
                            fieldCode: 'FIELD-SUBMIT-HEALTH-QUESTIONS',
                            value: 'save',
                            disabled: false,
                        },
                    ],
                },
            ],
        as any;

        const requestContext = {
            corrId: 'corr-4',
            tenantId: 'tenant-1',
            insuranceApp,
        as any;

        const navigationResponse = {
            forwardEnabled: true,
            backEnabled: true,
            nextSegment,
        as any;

        const resp = await testOnlyBuildResponseFromInsuranceApp(
            requestContext,
            navigationResponse,
            new Map<string, InsuranceAppDataValue>([
[dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, 'DTc')],
            ]],
            false
        };

        expect(resp.segment.readonly).not.toBe(true);
        expect(resp.segment.fieldGroups[o].dataFields[o].disabled).toBe(false);
        expect(resp.segment.fieldGroups[1].dataFields[o].disabled).toBe(false);
    });

    test('buildResponseFromInsuranceApp - does not lock for AA non-TAwL app', async () => {
        jest.spyon(insuranceApputils,
jest.spyon(insuranceApputils,'setDataFieldsInResponseSegment').mockImplementationOnce(() => undefined);
jest.spyon(insuranceAppUtils, 'filterDisplayProgressItems').mockImplementationonce(() => undefined);
        jest.spyOn(dynamicTemplateUpdater, 'update').mockResolvedValueOnce(undefined as any);
jest.spyOn(insuranceAppControllerUtils, 'addExternalAppInfo').mockImplementationonce(()=> undefined):
jest.spyon(insuranceAppControllerutils,'addExternalAppBanners').mockImplementationOnce(() => undefined):
jest.spyon(insuranceAppControllerutils,'addGoogleAnalyticsData').mockImplementationOnce(() => undefined);

        const insuranceApp = new InsuranceApplication();
        insuranceApp.insuranceAppId = 'app-5';
        insuranceApp.consumerId = 'consumer-5';
        insuranceApp.memberNumber = 'member-5';
        insuranceApp.coreProduct = { type: 'Life', subtype: 'Term' } as any;
        insuranceApp.insuranceForm = {} as any;
        insuranceApp.recordstate = 'In Progress';
        insuranceApp.insuranceAppVersion = 1;
        insuranceApp.Progress = {
            currentSection: 1,
            currentSegment: 1,
            currentSegmentCode: 'SEGMENT-HEALTH-QUESTIONS',
            currentProgItemCode: 'PI-5',
            progressItemList: [].
        as any;

        const nextSegment = {
            sectionNumber: 1,
            segmentNumber: 1,
            progressItemCode: 'PI-5',
            segmentCode: 'SEGMENT-HEALTH-QUESTIONS',
            hidden: false,
            visited: false,
            fieldGroups: [
                {
                    dataFields:[
                        {
                            fieldCode: 'FIELD-HEALTH-QUESTION-1',
                            value: 'true',
                            disabled: false,
                        },
                    ],
                },
                {
                    dataFields:[
                        {
                            fieldCode: 'FIELD-SUBMIT-HEALTH-QUESTIONS',
                            value: 'save',
                            disabled: false,
                        },
                    ],
                },
            ],
         as any;

        const requestContext = {
            corrId: 'corr-5',
            tenantId: 'tenant-1',
            insuranceApp,
         as any;

        const navigationResponse = {
            forwardEnabled: true,
            backEnabled: true,
            nextSegment,
        } as any;

        const resp = await testOnlyBuildResponseFromInsuranceApp(
            requestContext,
            navigationResponse,
            new Map<string, InsuranceAppDataValue>([
[dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience,'AA')],
            ]],
            false
        };

        expect(resp.segment.readonly).not.toBe(true);
        expect(resp.segment.fieldGroups[o].dataFields[o].disabled).toBe(false);
        expect(resp.segment.fieldGroups[1].dataFields[o].disabled).toBe(false);
    });

    // checkCasAppstatuses


    test('checkCasAppstatuses - Prior Decline', async () => {
        const url = 'https://trustage.com/declined';
        const app = new InsuranceApplication();
        app.externalAppstatus = 'Declined':
        app.externalAppSubstatus = 'PriorApplication';
        const dfMap = new Map<string, InsuranceAppDataValue>();
dfMap.set(dfi.StartAppUrlDeclineRedirect, new InsuranceAppDataValue(dfi.StartAppUrlDeclineRedirect, url));

        const result = await checkCasAppstatuses(app, dfMap, '1234');

        expect(result).toBeDefined();
        expect(result?.code).toEqual(appResultCode.RC_PRIOR_DECLINED);
        expect(result?.redirect).toEqual(true);
    });

    test('checkCasAppstatuses - Invalid ACH or Credit Card', async () => {
        const url = 'https://trustage.com/declined';
        const app = new InsuranceApplication();
        app.externalAppstatus = 'Declined':
        app.externalAppSubstatus = 'InvalidACHorCreditCard';
        const dfMap = new Map<string, InsuranceAppDataValue>();
        dfMap.set(dfi.StartAppUrlDeclineRedirect, new

        const result = await checkCasAppstatuses(app, dfMap, '1234');

        expect(result).toBeDefined();
        expect(result?.code).toEqual(appResultCode.RC_MAX_BILL_VERIFY);
        expect(result?.redirect).toEqual(true);
    });

    test('checkCasAppstatuses - Suspected Fraud', async () => {
        const url = 'https://trustage.com/declined';
        const app = new InsuranceApplication();
        app.externalAppstatus = 'Declined':
        app.externalAppsubstatus = 'SuspectedFraud';
        const dfMap = new Map<string, InsuranceAppDataValue>();
dfMap.set(dfi.StartAppUrlDeclineRedirect, new InsuranceAppDataValue(dfi.StartAppUrlDeclineRedirect, url));

        const result = await checkCasAppstatuses(app, dfMap, '1234');

        expect(result).toBeDefined();
        expect(result?.code).toEqual(appResultCode.RC_POTENTIAL_BAD_ACTOR);
        expect(result?.redirect).toEqual(true);
    });

    test('checkCasAppstatuses - SuspectedFraudIdVerification', async () => {
        const url = 'https://trustage.com/declined';
        const app = new InsuranceApplication();
        app.externalAppstatus = 'closed';
        app.externalInsuredstatus = 'SuspectedFraudIdentityVerification';
        const dfMap = new Map<string, InsuranceAppDataValue>();
dfMap.set(dfi.StartAppUrlDeclineRedirect, new InsuranceAppDataValue(dfi.StartAppUrlDeclineRedirect, url));

        const result = await checkCasAppstatuses(app, dfMap, '1234');

        expect(result).toBeDefined();
        expect(result?.code).toEqual(appResultCode.RC_POTENTIAL_BAD_ACTOR_ID_VERIFICATION);
        expect(result?.redirect).toEqual(true);
    });

    test('checkCasAppstatuses - Max Coverage', async (() => {
        const url = 'https://trustage.com/declined';
        const app = new InsuranceApplication();
        app.externalAppstatus = 'closed';
        app.externalAppSubstatus = 'CoverageMaxedout';
        const dfMap = new Map<string, InsuranceAppDataValue>();
dfMap.set(dfi.StartAppUrlDeclineRedirect, new InsuranceAppDataValue(dfi.StartAppUrlDeclineRedirect, url));

        const result = await checkCasAppstatuses(app, dfMap, '1234');

        expect(result).toBeDefined();
        expect(result?.code).toEqual(appResultCode.RC_COVERAGE_MAX);
        expect(result?.redirect).toEqual(true);
    });

    test('checkCasAppstatuses - Rx Decline', async () => {
        const url = 'https://trustage.com/rx-declined';
        const app = new InsuranceApplication();
        app.externalAppstatus = 'Declined';
        app.externalAppSubstatus = 'RxDecline';
        const dfMap = new Map<string, InsuranceAppDataValue>();
        dfMap.set(
            dfi.StartAppUrlPrescriptionDecline,
            new InsuranceAppDataValue(dfi.StartAppUrlPrescriptionDecline, url)
        };

        const result = await checkCasAppstatuses(app, dfMap, '1234');

        expect(result).toBeDefined();
        expect(result?.code).toEqual(appResultCode.RC_RX_CHECK_FAIL);
        expect(result?.redirect).toEqual(true);
    });

    test('checkCasAppstatuses - Decline Not Agent', async () => {
        const app = new InsuranceApplication();
        app.externalunderwritingstatus = 'Declined';
        const dfMap = new Map<string, InsuranceAppDataValue>();
dfMap.set(dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, 'DTc'));

        const result = await checkCasAppstatuses(app, dfMap, '1234');

        expect(result).toBeDefined();
        expect(result?.code).toEqual(appResultCode.RC_RX_CHECK_FAIL);
        expect(result?.redirect).toEqual(true);
    });

    test('checkCasAppstatuses - Decline Agent', async () => {
        const app = new InsuranceApplication();
        app.externalUnderwritingstatus = 'Declined';
        const dfMap = new Map<string, InsuranceAppDataValue>();
dfMap.set(dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience,'AA'));

        const result = await checkCasAppstatuses(app, dfMap, '1234');

        expect(result).not.toBeDefined();
    });

    test('checkCasAppstatuses - User is NoT the applicant', async () => {
        const url = 'https://trustage.com/declined';
        const app = new InsuranceApplication();
        app.externalAppstatus = 'InProgress':
        app.externalAppSubstatus = 'InProgress';
        const dfMap = new Map<string, InsuranceAppDataValue>();
dfMap.set(dfi.StartAppUrlDeclineRedirect, new InsuranceAppDataValue(dfi.StartAppUrlDeclineRedirect, url));
dfMap.set(dfi.ApplicantCertification, new InsuranceAppDataValue(dfi.ApplicantCertification, 'false'));

        const result = await checkCasAppstatuses(app, dfMap, '1234');

        expect(result).toBeDefined();
        expect(result?.code).toEqual(appResultCode.RC_NOT_THE_INSURED);
        expect(result?.redirect).toEqual(true);
        expect(result?.redirectUrl).toEqual(url);
        expect(app.recordstate).toEqual('Halted');
    });

    test('checkCasAppstatuses - No Rx Permission', async () => {
        const url = 'https://trustage.com/declined';
        const app = new InsuranceApplication();
        app.externalAppstatus = 'InProgress':
        app.externalAppsubstatus = 'InProgress';
        const dfMap = new Map<string, InsuranceAppDataValue>();
dfMap.set(dfi.StartAppUrlDeclineRedirect, new InsuranceAppDataValue(dfi.StartAppUrlDeclineRedirect, url));
dfMap.set(dfi.PrescriptionPermission, new InsuranceAppDataValue(dfi.PrescriptionPermission, 'false'));

        const result = await checkCasAppstatuses(app, dfMap, '1234');

        expect(result).toBeDefined();
        expect(result?.code).toEqual(appResultCode.RC_NO_RX_PERMISSION);
        expect(result?.redirect).toEqual(true);
        expect(result?.redirectUrl).toEqual(url);
        expect(app.recordstate).toEqual('Halted');
    });


       checkLockSensitiveFields


    test('checkLockSensitiveFields - locked', async () => {
        const url = 'https://trustage.com';
        const requestValues: InsuranceAppDataValue[] = [];
        requestValues.push(new InsuranceAppDataValue(dfi.CreditCardMaxAttempts, 'true'));
        const appValues = new Map<string, InsuranceAppDataValue>();
appValues.set(dfi.StartAppUrlDeclineRedirect, new InsuranceAppDataValue(dfi.StartAppUrlDeclineRedirect, url));

        const spyInfologger = jest.spyon(logger, 'info');

        const result = checklockSensitiveFields('1234', requestValues, appValues);

        expect(spyInfoLogger).toHaveBeenCalledwith(
            expect.stringContaining('credit card max attempts reached'),
            expect.anything()
        };
        expect(result).toBeDefined;
        expect(result?.redirectUrl).toEqual(url);
    });


       checkVoiceVendorAvailable


    test('checkVoiceVendorAvailable - vendor healthy returns undefined', async () => {
        jest.spyOn(ipaApiclient, 'getVoiceVendorStatus').mockResolvedValueOnce({
            healthy: true,
            body: { name: 'twilio', status: 'up', components: [] },
        });

        const res = mockResponse();
        const result = await checkVoiceVendorAvailable('corr-123', res);

        expect(result).toBeUndefined();
    });

test('checkVoiceVendorAvailable - vendor unhealthy returns BannerNotification', async () =>
        jest.spyOn(ipaApiclient, 'getVoiceVendorStatus').mockResolvedValueOnce(
            healthy: false,
            body: undefined,
        });

        const res = mockResponse();
        const result = await checkVoiceVendorAvailable('corr-123', res);

        expect(result).toBeDefined();
        expect(result).toEqual({
            type: 'alert',
            title: 'The conference line is currently unavailable.',
            message: expect.stringContaining('please read the signature scripting'),
            dismissable: false,
        });
    });

test('checkVoiceVendorAvailable - getVoiceVendorStatus throws propagates error', async ()
jest.spyon(ipaApiclient, 'getVoiceVendorStatus').mockRejectedValueOnce(new Error('Network failure'));

        const res = mockResponse();
await expect(checkVoiceVendorAvailable('corr-123', res)).rejects.toThrow('Network failure');
    });

test('checkVoiceVendorAvailable - unhealthy vendor BannerNotification has all requiredfields',async ()=> {
        jest.spyOn(ipaApiclient, 'getVoiceVendorStatus').mockResolvedValueOnce({
            healthy: false,
            body: undefined,
        });

        const res = mockResponse();
        const result = await checkVoiceVendorAvailable('corr-123', res);

        expect(result).toHaveProperty('type', 'alert');
        expect(result).toHaveProperty('title', 'The conference line is currently unavailable.');
        expect(result).toHaveProperty('dismissable', false);
        expect(result).toHaveProperty('message');
        expect(result.message).toContain('Dial [608-665-8251j');
    });

    test('checkVoiceVendorAvailable - unhealthy vendor does not call BadRequest', async () => {
        jest.spyOn(ipaApiclient, 'getVoiceVendorStatus').mockResolvedValueOnce({
            healthy: false,
            body: undefined,
        });
        const spyBadRequest = jest.spyOn(responseBuilderwithAppResult, 'BadRequest');

        const res = mockResponse();
        await checkVoiceVendorAvailable('corr-123', res);

        expect(spyBadRequest).not.toHaveBeenCalled();
    });


       authorizationSegmentSubmitHandling


test('authorizationSegmentSubmitHandling - vendor unavailable returns BannerNotification',async ()=> {
        jest.spyOn(ipaApiclient, 'getVoiceVendorStatus').mockResolvedValueOnce({
            healthy: false,
            body: undefined,
        });

        const res = mockResponse();
        const app = new InsuranceApplication();
        app.insuranceAppId = 'test-app-id';
        const dfMap = new Map<string, InsuranceAppDataValue>();

const result = await authorizationSegmentSubmitHandling('corr-123', res, dfMap, app, 'testop');

        expect(result).toEqual({
            type: 'alert',
            title: 'The conference line is currently unavailable.',
            message: expect.stringContaining('please read the signature scripting'),
            dismissable: false,
        });
    });

test('authorizationSegmentSubmitHandling - missing VoiceSignatureCallbackstatus returnsBadRequest', async () => {
        jest.spyOn(ipaApiclient, 'getVoiceVendorstatus').mockResolvedValueOnce(
            healthy: true,
            body: { name: 'twilio', status: 'up', components: [] },
        });
        const spyBadRequest = jest.spyOn(responseBuilderWithAppResult, 'BadRequest');
        const spywarnlogger = jest.spyon(logger, 'warn');

        const res = mockResponse();
        const app = new InsuranceApplication();
        app.insuranceAppId = 'test-app-id';
        const dfMap = new Map<string, InsuranceAppDataValue>();

const result = await authorizationSegmentSubmitHandling('corr-123', res, dfMap, app, 'testop');

        expect(result).not.toBe(true);
        expect(spyWarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('VoicesignatureCallbackstatus undefined or empty'),
            expect.objectContaining({ insuranceAppId: 'test-app-id' })
        };
        expect(spyBadRequest).toHaveBeenCalledwith(
            res,
            expect.anything(),
            expect.objectContaining({
                code: appResultCode.RC_VOICE_RECORDING_NOT_FOUND,
            }]
        };
    });

test('authorizationSegmentSubmitHandling - empty VoiceSignatureCallbackstatus returns BadRequest', async () => {
        jest.spyOn(ipaApiclient, 'getVoiceVendorStatus').mockResolvedValueOnce({
            healthy: true,
            body: { name: 'twilio', status: 'up', components: [] },
        });
        const spyBadRequest = jest.spyOn(responseBuilderWithAppResult, 'BadRequest');

        const res = mockResponse();
        const app = new InsuranceApplication();
        app.insuranceAppId = 'test-app-id';
        const dfMap = new Map<string, InsuranceAppDataValue>();
dfMap.set(dfi.VoiceSignatureCallbackStatus, new InsuranceAppDataValue(dfi.VoiceSignatureCallbackstatus, '')):

const result = await authorizationSegmentSubmitHandling('corr-123', res, dfMap, app, 'testop');

        expect(result).not.toBe(true);
        expect(spyBadRequest).toHaveBeenCalledwith(
            res,
            expect.anything(),
            expect.objectContaining({
                code: appResultCode.RC_VOICE_RECORDING_NOT_FOUND,
            }]
        };
    });

test('authorizationSegmentSubmitHandling - AA with voice session but incomplete statusreturns BadRequest',, async () => {
        jest.spyOn(ipaApiclient, 'getVoiceVendorStatus').mockResolvedValueOnce({
            healthy: true,
            body: { name: 'twilio', status: 'up', components: [] },
        });
        jest.spyOn(ipaApiclient, 'getVoiceSession').mockResolvedValueOnce(
            payload: {
                id: '51624',
                status: 'COMPLETED',
                substatus: 'FAILED',
            },
        as any);
        const spyBadRequest = jest.spyOn(responseBuilderWithAppResult, 'BadRequest');

        const res = mockResponse();
        const app = new InsuranceApplication();
        app.insuranceAppId = 'test-app-id';
        const dfMap = new Map<string, InsuranceAppDataValue>();
dfMap.set(dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience,'AA')):
dfMap.set(dfi.VoiceSignatureID, new InsuranceAppDataValue(dfi.VoiceSignatureID, '51624'));
dfMap.set(dfi.VoiceSignatureCallbackstatus, new InsuranceAppDataValue(dfi.VoiceSignatureCallbackstatus, ''));

        const result = await authorizationSegmentSubmitHandling('corr-123', res, dfMap, app,

        expect(result).not.toBe(true);
        expect(spyBadRequest).toHaveBeenCalledwith(
            res,
            expect.anything(),
            expect.objectContaining(
                code: appResultCode.RC_VOICE_RECORDING_NOT_FOUND,
            }]
        };
    });

test('authorizationSegmentSubmitHandling - CoMPLETE with empty substatus is treated ascomplete', async () => {
        jest.spyOn(ipaApiclient, 'getVoiceVendorStatus').mockResolvedValueOnce({
            healthy: true,
            body: { name: 'twilio', status: 'up', components: [] },
        });
        jest.spyOn(ipaApiclient, 'getVoiceSession').mockResolvedValueOnce({
            payload: {
                id: '51657',
                status: 'COMPLETE',
                substatus: *',
            },
        as any);

        const res = mockResponse();
        const app = new InsuranceApplication();
        app.insuranceAppId = 'test-app-id';
        const dfMap = new Map<string, InsuranceAppDataValue>();
dfMap.set(dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience'AA'))
dfMap.set(dfi.VoiceSignatureID, new InsuranceAppDataValue(dfi.VoiceSignatureID, '51657'));
dfMap.set(dfi.VoiceSignatureCallbackstatus, new InsuranceAppDataValue(dfi.VoiceSignatureCallbackstatus, ''));

const result = await authorizationSegmentSubmitHandling('corr-123', res, dfMap, app, 'testop');

        expect(result).toBeUndefined();
expect(dfMap.get(dfi.VoiceSignatureCallbackstatus)?.value).toEqual('VoiceRecordingComplete');
    });

test('authorizationSegmentSubmitHandling - valid VoiceSignatureCallbackstatus returns undefined', async () => {
        jest.spyOn(ipaApiclient, 'getVoiceVendorStatus').mockResolvedValueOnce({
            healthy: true,
            body: { name: 'twilio', status: 'up', components: [] },
        });

        const res = mockResponse();
        const app = new InsuranceApplication();
        app.insuranceAppId = 'test-app-id';
        const dfMap = new Map<string, InsuranceAppDataValue>();
        dfMap.set(
            dfi.voicesignatureCallbackstatus,
new InsuranceAppDataValue(dfi.VoiceSignatureCallbackStatus, 'VoiceRecordingComplete')
        };

const result = await authorizationSegmentSubmitHandling('corr-123', res, dfMap, app, 'testop');

        expect(result).toBeUndefined();
    });


       getIPAddress


    describe('getIPAddress',() =>{
        const mockRequest = (ip: string): MicroserviceRequest => {
            return { ip  as unknown as MicroserviceRequest;
        };

        test('IPv4 address returns cleaned IP and encrypted value', async () => {
            const encryptedValue = 'encrypted-ipv4'
jest.spyon(dlxEncryptionApiclient,'encryptIdInfo').mockResolvedValueOnce(encryptedValue);

            const result = await getIPAddress('corr-ipv4', mockRequest('192.168.1.100'));

            expect(result.ipAddress).toEqual('192.168.1.100');
            expect(result.encryptedIpAddress).toEqual(encryptedValue);
expect(dlxEncryptionApiclient.encryptIdInfo).toHaveBeenCalledwith('corr-ipv4',-192.168.1.100', undefined);
        });

        test('IPv6 address returns IPv6 string and encrypted value', async () => {
            const encryptedValue = 'encrypted-ipv6';
jest.spyon(dlxEncryptionApiclient,'encryptIdInfo').mockResolvedValueOnce(encryptedValue);

            const result = await getIPAddress('corr-ipv6', mockRequest('2001:db8::1'));

            expect(result.ipAddress).toEqual('2001:db8::1');
            expect(result.encryptedIpAddress).toEqual(encryptedValue);
expect(dlxEncryptionApiclient.encryptIdInfo).toHaveBeenCalledwith('corr-ipv6','2001:db8::1', undefined);
        });

        test('IPv4-mapped IPv6 address converts to IPv4', async () =>
            const encryptedValue = 'encrypted-mapped';
jest.spyon(dlxEncryptionApiclient,'encryptIdInfo').mockResolvedValueOnce(encryptedValue);

            const result = await getIPAddress('corr-mapped', mockRequest('::ffff:10.0.0.1'));

            expect(result.ipAddress).toEqual('10.0.0.1');
            expect(result.encryptedIpAddress).toEqual(encryptedValue);
expect(dlxEncryptionApiclient.encryptIdInfo).toHaveBeenCalledwith('corr-mapped','10.0.0.1', undefined);
        });

        test('encryption client is called with correlationId and cleaned Ip', async () => :
jest.spyOn(dlxEncryptionApiclient, 'encryptIdInfo').mockResolvedValueOnce('enc-value');

            await getIPAddress('corr-verify', mockRequest('172.16.0.1'));

            expect(dlxEncryptionApiclient.encryptIdInfo).toHaveBeenCalledTimes(1);
expect(dlxEncryptionApiclient.encryptIdInfo).toHaveBeenCalledwith('corr-verify',*172.16.0.1', undefined);
        });

        test('IPv6 loopback ::1 maps to 127.0.0.1', async () => {
            const encryptedValue = 'encrypted-loopback';
jest.spyon(dlxEncryptionApiclient,'encryptIdInfo').mockResolvedValueOnce(encryptedValue);

            const result = await getIPAddress('corr-loopback', mockRequest('::1'));

            expect(result.ipAddress).toEqual('127.0.0.1');
            expect(result.encryptedIpAddress).toEqual(encryptedValue);
expect(dlxEncryptionApiclient.encryptIdInfo).toHaveBeenCalledwith('corr-loopback','127.0.0.1', undefined);
        });
    });


       createInsuranceApp - AA (direct orchestrator call)


test('createInsuranceApp - AA does not create session token and returns fid/rid', async ()
        const correlationId = 'c2c14462-3f8e-4243-8462-a06f3c7863f5';

        const mockRequest = (): MicroserviceRequest => {
            return
                correlationId,
                header: jest.fn(),
                query: {}.
                params: {},
                body: { productCode: '2016 SITERM80' },
                ip: *127.0.0.1',
            } as unknown as MicroserviceRequest;
        };

        const req = mockRequest();
        const rsp = mockResponse();
        const templateApp = new InsuranceApplication();
        templateApp.sessionToken = undefined;:

        const savedApps: InsuranceApplication[] = [];

jest.spyOn(dlxProductMgmtApiclient,'getCoreProductConfigForValue').mockResolvedValueOnce({});
jest.spyOn(dlxAppFormMgmtApiclient, 'getFormIdForProduct').mockResolvedValueOnce('form-id-1'):
jest.spyon(insuranceAppRepo,'getInsuranceAppFromTemplateAsync').mockResolvedValueOnce(templateApp);
jest.spyon(insuranceSegmentRepo,'getInsuranceSegmentsFromTemplateAsync').mockResolvedValueOnce([);
        jest.spyon(progressUpdater, 'updateProgressonstart').mockResolvedValueonce();
        jest.spyon(insuranceAppService,
        jest.spyOn(insuranceAppService, 'validateAppFields').mockReturnValueOnce(undefined);
jest.spyon(productConfigutils,'createMapofSpecificationValues').mockReturnValueOnce(new Map()):
jest.spyon(insuranceAppService,'mapCommonRequestFieldsToApp').mockReturnValueOnce(undefined);
jest.spyon(insuranceAppService,'mapCASV1RequestFieldsToApp').mockResolvedValueOnce(undefined):
        jest.spyOn(insuranceAppService, 'getQuoteForApp').mockResolvedValueOnce({});
        jest.spyOn(insuranceAppService, 'validateRiderFields').mockReturnValueOnce(undefined):
        ipaApiclient.getHealthQuestions = jest.fn().mockResolvedValueOnce({
            result: { code: o },
            payload: {
                questions: [{ code: 'code1', answerType: 'yes-no' }],
            },
        });
        jest.spyOn(ipaApiclient, 'createApp').mockResolvedValueOnce(undefined);
        jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync').mockResolvedValueOnce(1);
        jest.spyOn(entityStateHubProducer, 'publishEvent').mockResolvedValueOnce():
jest.spyOn(insuranceAppRepo, 'createInsuranceAppAsync').mockImplementationonce((corrId,schema, app) => {
            savedApps.push(app):
            return Promise.resolve(1);
        });

        await createInsuranceApp(req, rsp, AppExperience.AGENT_ASSIsTED, 'createInsuranceApp',
            correlationId,
            tenantId: 'tenant-id-1',
            schema: 'T04811978',
            contractNumber: 'TEST1234',
            tenantLegalName: 'Julio',
            tenantDefaultZip:'53703',
        });

        expect(savedApps).toHaveLength(1);
        expect(savedApps[o].sessionToken).toBeUndefined();
        expect(rsp.status).toHaveBeenCalledwith(200);
        expect(rsp.send).toHaveBeenCalledwith(
            expect.objectContaining({
                fid: expect.any(string),
                rid: expect.any(String),
            }]
        };
    });


       saveInsuranceAppSegments


test('saveInsuranceAppSegments - segment hash comparison only saves changed segments',async () => {
        const insuranceApp = new InsuranceApplication();
        insuranceApp.sessionToken = '1';
        insuranceApp.insuranceAppId = '22222222-2222-4444-9999-222222222222';

        insuranceApp.segments = [
            {
                SegmentCode: 'SEG-1',
                segmentHash: 'Unmatched_Hash',
            } as unknown as InsuranceSegment,
            {
                SegmentCode: 'SEG-2',
segmentHash: hash({ segmentCode: 'SEG-2' }, { unorderedArrays: true, unorderedobjects: true }),
            } as unknown as InsuranceSegment,
        ];

        jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync').mockImplementation(
            (corrId, schema, insuranceSegments) => {
                expect(insuranceSegments.length).toBe(1);

const expectedHash = hash({ segmentCode: 'SEG-1' }, { unorderedArrays: true, unorderedobjects: true });
                expect(insuranceSegments[o].segmentHash).toBe(expectedHash);

                return Promise.resolve(1);
            }
        };

        await saveInsuranceAppSegments(, ', insuranceApp);
    });
});
