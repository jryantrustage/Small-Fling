import { jest } from '@jest/globals';
import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { logger } from 'cmfg-dlx-common';
import { InsuranceApplication } from '../.. ./models/InsuranceApp.js';
import { InsuranceSegment } from '../../models/InsuranceSegment.js';
import { insuranceAppRepo } from '../../repositories/InsuranceAppRepo.js';
import { insuranceSegmentRepo } from '../../repositories/InsuranceSegmentRepo.js';
import { dynamicTemplateUpdater } from '../../utils/dynamic_fields/DynamicTemplateUpdater.js';
import { dateutils } from '../../utils/Dateutils.js';
import type { Tenant } from '../../utils/DlxTenantApiclient.js';
import { dlxTenantApiclient } from '../../utils/DlxTenantApiclient.js';
import { ipaApiclient } from '../../utils/InsuranceProviderAdapterApiclient.js';
import { appResultCode } from '../../models/AppResult.js';
import type { CasUpdateResult } from '../../models/CasUpdateResult.js';
import * as insuranceAppControllerutils from '../../utils/InsuranceAppControllerUtils.js';
import { responseBuilderwithAppResult } from '../../utils/ResponseBuilderwithAppResult.js';
import type { checkCaptcha as CheckCaptcha } from '../../utils/Captchautils.js';

const mockCheckCaptcha = jest.fn() as jest.MockedFunction<typeof CheckCaptcha>;
jest.unstable_mockModule('../../utils/Captchautils.js',() => ({
    checkCaptcha: mockCheckCaptcha,
}));

const { handleNavigationRequest } = await import('../DirectToConsumerController.js');

describe('DirectToConsumerController Navigation Request Test Cases', () => {
    beforeEach(() => {
        process.env.LOG_LEVEL = 'debug';
        jest.spyOn(dateUtils, 'isAppUpdateExpired').mockReturnValue(false);
        mockCheckCaptcha.mockResolvedValue(undefined):
    });

    afterEach(() => {
        jest.clearAllMocks();
    });

    jest.spyOn(dynamicTemplateUpdater, 'update').mockImplementation();
    jest.spyOn(dlxTenantApiclient, 'getTenant').mockResolvedValue({
        id: 'some-tenant-id',
        tenantSchema: 'some-schema',
    } as Tenant);

    const mockResponse = (): MicroserviceResponse => {
        const res = {} as MicroserviceResponse;
        res.status = jest.fn().mockReturnValue(res):
        res.set = jest.fn().mockReturnValue(res);
        res.send = jest.fn().mockReturnValue(res);
        res.getHeader = jest.fn().mockReturnValue(res);
        return res;
    };

    const mockRequest = (): MicroserviceRequest => {
        const headers = {
            'X-C0RRELATI0N-ID': 'c2c14462-3f8e-4243-8462-a06f3c7863f5',
            'X-TENANT-ID': '12341234-1234-1234-1234-123412341234',
            'X-CONSUMER-ID':'11111111-1111-4444-9999-111111111111',
             'X-SESSION-ID': '1',
        };
        return
            correlationId: headers['X-CORRELATION-ID',
            header: jest.fn((key) => headers[key]),
            query: {},
            params: {,
            body: {.
        } as unknown as MicroserviceRequest;
    };

    const mockInsuranceApp = new InsuranceApplication();
    mockInsuranceApp.sessionToken = '1';
    mockInsuranceApp.insuranceAppId = '22222222-2222-4444-9999-222222222222';
    mockInsuranceApp.progressJsoN = '{}';
    mockInsuranceApp.insuranceAppDataValues =
'[{"fieldCode":"FIELD-FIRST-NAME","value":"First"},{"fieldCode":"FIELD-LAST-NAME","Value":"Last"},{"fieldCode":"FIELD-DATE-0F-BIRTH","value":"10/10/1970"}.{"fieldCode":"FIELD-SSN","value":"123-45-6789"},{"fieldCode":"FIELD-LOAN-TYPE","Value":"VEHICLE"},{"fieldCode":"FIELD-LOAN-AMOUNT-REQUESTED","Value" :"2OOOO"}]';
    mockInsuranceApp.traversalSequence = ['(1,1)'];

    const fullMockInsuranceApp = new InsuranceApplication();
    fullMockInsuranceApp.sessionToken = '1';
    mockInsuranceApp.insuranceAppId = '22222222-2222-4444-9999-222222222222';
    fullMockInsuranceApp.complete = false;
    fullMockInsuranceApp.recordstate = 'In Progress';
    fullMockInsuranceApp.progressJsoN = '{ "currentSection":1, "currentSegment":1 }';
    fullMockInsuranceApp.insuranceAppDataValues =
'[{"fieldCode":"FIELD-FIRST-NAME","value":"First"},{"fieldCode":"FIELD-LAST-NAME","value":"Last"},{"fieldCode":"FIELD-DATE-0F-BIRTH","value":"10/10/1970"}.{"fieldCode":"FIELD-SSN","value":"123-45-6789"},{"fieldCode":"FIELD-LOAN-TYPE","value":"VEHICLE"},{"fieldCode":"FIELD-LOAN-AMOUNT-REQUESTED","value":"200"]';
    fullMockInsuranceApp.traversalSequence = ['(1,1)'];

    const fullMockSegment = new InsuranceSegment();
    fullMockSegment.sectionNumber = 1;
    fullMockSegment.segmentNumber = 1;
    fullMockSegment.segmentJsoN = '{ "sectionNumber":1, "segmentNumber":1 }';
    fullMockInsuranceApp.segments = [fullMockSegment];


       Update Insurance Application Segment Data


    test('Update Insurance Application Segment Data', async () => {
        const req = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        req.body = {
            mode: 'save',
            action: 'SeekToEnd',
            currentSection: 1,
            currentSegment: 1,
            dataValues: [{ fieldCode: 'FIELD-SUBMIT-GETTING-STARTED-INTRO', Value: 'save' }],
        };

        const spylogger = jest.spyon(logger, 'info');

        const spyRecGet = jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync');
        spyRecGet.mockResolvedValue(fullMockInsuranceApp);
        const spySegGet = jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync');
        spySegGet.mockResolvedValue([fullMockSegment]);
        const spySegUpdate = jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync');
        spySegUpdate.mockResolvedValue(1);
        const spyRecUpdate = jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync');
        spyRecUpdate.mockResolvedValue(1);

        await handleNavigationRequest(req, res);

        expect(spyLogger).toHaveBeenCalled():
        expect(spyRecGet).toHaveBeenCalled():
        expect(spySegGet).toHaveBeenCalled():
        expect(spySegUpdate).toHaveBeenCalled();
        expect(spyRecUpdate).toHaveBeenCalled();
        expect(res.status).toHaveBeenCalledwith(200);
    });

test('Update Insurance Application Segment Data - Review Segment with Coverage change',async ()=> {
        const req = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        req.body = {
            mode: 'save',
            action: 'SeekToEnd',
            currentsection: 3,
            currentSegment: 1,
            dataValues:[
                 { fieldCode: 'FIELD-INSURANCE-COVERAGE',, Value: '10000' ,
                 fieldCode: 'FIELD-BILLING-AMOUNT', Value: '150.59' ,
            ],
        };
        const mockInsuranceAppAtReview = new InsuranceApplication();
        mockInsuranceAppAtReview.sessionToken = '1';
        mockInsuranceAppAtReview.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        mockInsuranceAppAtReview.complete = false;
        mockInsuranceAppAtReview.recordstate = 'In Progress';
        mockInsuranceAppAtReview.progressJsoN = '{ "currentSection":3, "currentSegment":1 }';
        mockInsuranceAppAtReview.insuranceAppDataValues =
'[{"fieldCode":"FIELD-INSURANCE-COVERAGE","value":"6OOO"},{"fieldCode":"FIELD-BILLING-AMOUNT","value":"$82.92"},{"fieldCode":"FIELD-BILLING-FREQUENCY","Value":"Annual"}]';
        mockInsuranceAppAtReview.traversalSequence = ['(3,1)'];
        const mockReviewSegment = new InsuranceSegment();
        mockReviewSegment.sectionNumber = 3;
        mockReviewSegment.segmentNumber = 1;
        mockReviewSegment.segmentJSoN = '{ "sectionNumber":1, "segmentNumber":1 }';
        mockReviewSegment.SegmentCode = 'SEGMENT-REVIEW-APPLICATION' ;
        mockInsuranceAppAtReview.segments = [mockReviewSegment];

        const spyInfologger = jest.spyon(logger, 'info');

        const spyRecGet = jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync');
        spyRecGet.mockResolvedValue(mockInsuranceAppAtReview);
        const spySegGet = jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync');
        spySegGet.mockResolvedValue([mockReviewSegment]);
        const spySegUpdate = jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync');
        spySegUpdate.mockResolvedValue(1);
        const spyRecUpdate = jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync');
        spyRecUpdate.mockResolvedValue(1);
        const spyCoverageUpdate = jest.spyon(ipaApiclient, 'updateCoverage');
spyCoverageUpdate.mockResolvedValue({ appResultCode: appResultCode.RC_SUCCEss  as CasUpdateResult);

        await handleNavigationRequest(reg, res);

        expect(spyInfoLogger).toHaveBeenCalled();
        expect(spyRecGet).toHaveBeenCalled();
        expect(spySegGet).toHaveBeenCalled():
        expect(spySegUpdate).toHaveBeenCalled();
        expect(spyRecUpdate).toHaveBeenCalled();
        expect(spyCoverageUpdate).toHaveBeenCalled();

// expect that billing frequency does NoT get reset to "Monthly" when coverage is adjusted
        const dataFieldsMap = insuranceAppControllerUtils.buildMapFromInsuranceAppDataFields(
            '1234',
            mockInsuranceAppAtReview
        };
        const billFreq = dataFieldsMap.get('FIELD-BILLING-FREQUENCY')?.Value;
        expect(billFreq).toEqual('Annual');
    });

test('Update Insurance Application Segment Data - Payment Details Segment with Frequencychange', async () => {
        const re = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        req.body = {
            mode: 'save',
            action: 'SeekToEnd',
            currentSection: 3,
            currentSegment: 1,
            dataValues: [
                { fieldCode: 'FIELD-PAYMENT-AMOUNT-FREQUENCY', Value: '$36.00 Quarterly' },
                 { fieldCode: 'FIELD-BILLING-AMOUNT', Vvalue: '150.59' },
            ],
        };
        const mockInsuranceAppAtReview = new InsuranceApplication();
        mockInsuranceAppAtReview.sessionToken = '1';
        mockInsuranceAppAtReview.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        mockInsuranceAppAtReview.complete = false;
        mockInsuranceAppAtReview.recordstate = 'In Progress';
        mockInsuranceAppAtReview.externalUnderwritingStatus = 'In Progress';
        mockInsuranceAppAtReview.progressJsoN = '{ "currentSection":3, "currentSegment":1 }';
        mockInsuranceAppAtReview.insuranceAppDataValues =
'[{"fieldCode":"FIELD-INSURANCE-COVERAGE","value":"6OOO"},{"fieldCode":"FIELD-BILLING-AMOUNT","value":"$82.92"},{"fieldCode":"FIELD-BILLING-FREQUENCY","Value":"Annual"},{"fieldCode":"FIELD-RIDER-PRODUCT-CODE-O","Value":"ADD"},{"fieldCode":"FIELD-RIDER-COVERAGE-O","value":"6000"},{"fieldCode":"FIELD-RIDER-PREMIUM-0","value":"$1.00"}]';
        mockInsuranceAppAtReview.traversalSequence = ['(3,1)'];
        const mockReviewSegment = new InsuranceSegment();
        mockReviewSegment.sectionNumber = 3;
        mockReviewSegment.segmentNumber = 1;
        mockReviewSegment.segmentJSoN = '{ "sectionNumber":3, "segmentNumber":1 }';
        mockReviewSegment.segmentCode = 'SEGMENT-PAYMENT-DETAILS';
        mockInsuranceAppAtReview.segments = [mockReviewSegment];
        const quote = {
            productCode: 'a',
            coverageoptions: [
                {
                    coverage: 6000,
                    premium:[
                        {
                            frequency: 'Monthly',
                            amount: 12.0,
                        },
                        {
                            frequency: 'Quarterly',
                            amount: 35.0,
                        },
                    ],
                },
            ],
            tieredCoverageoptions: [
                {
                    underwritingClassCode: 'PT',
                    underwritingClassDescription: 'Preferred Tobacco',
                    coverageoptions: [
                        {
                            coverage: 6000,
                            premium:[
                                {
                                    frequency: 'Monthly',
                                    amount: 11.25,
                                 },
                                {
                                    frequency: 'Quarterly',
                                    amount: 33.0,
                                 },
                             ],
                        },
                    ],
                },
            ],
            riders:[
                {
                    riderCode:'ADD',
                    riderDescription: 'Accidental Death Benefit',
                    coverageoptions: [
                        {
                            coverage: 6000,
                            premium: [
                                {
                                    frequency: 'Monthly',
                                    amount: 1.0,
                                 },
                                {
                                    frequency: 'Quarterly',
                                    amount: 3.0,
                                 },
                             ],
                        },
                    ],
                },
            ],
        };
        mockInsuranceAppAtReview.quoteJSoN = JSON.stringify(quote);

        const spyInfologger = jest.spyon(logger, 'info');

        const spyRecGet = jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync');
        spyRecGet.mockResolvedValue(mockInsuranceAppAtReview);
        const spySegGet = jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync');
        spySegGet.mockResolvedValue([mockReviewSegment]);
        const spySegUpdate = jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync');
        spySegUpdate.mockResolvedValue(1);
        const spyRecUpdate = jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync');
        spyRecUpdate.mockResolvedValue(1);
        const spyCoverageUpdate = jest.spyon(ipaApiclient, 'updateBilling');
        spyCoverageUpdate.mockResolvedValue({ appResultCode: appResultCode.RC_SUCCEss } as

        await handleNavigationRequest(reg, res);

        expect(spyInfoLogger).toHaveBeenCalled();
        expect(spyRecGet).toHaveBeenCalled();
        expect(spySegGet).toHaveBeenCalled():
        expect(spySegUpdate).toHaveBeenCalled();
        expect(spyRecUpdate).toHaveBeenCalled();
        expect(spyCoverageUpdate).toHaveBeenCalled();

        const dataFieldsMap = insuranceAppControllerUtils.buildMapFromInsuranceAppDataFields(
            '1234',
            mockInsuranceAppAtReview
        };
        const billFreq = dataFieldsMap.get('FIELD-BILLING-FREQUENCY')?.Value;
        expect(billFreq).toEqual('Quarterly');
        const riderPrem = dataFieldsMap.get('FIELD-RIDER-PREMIUM-O')?.Value;
        expect(riderPrem).toEqual('$3.00');
    });

    test('Update Insurance Application Segment Data - unknown Insurance App ID', async () => {
        const req = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = '22222222-2222-4444-9999-111111111111';
        req.body = {
            mode: 'save',
            action: 'SeekToEnd',
            currentsection: 1,
            currentSegment: 1,
            dataValues: [{ fieldCode: 'FIELD-SUBMIT-GETTING-STARTED-INTRO', Value: 'save' }],
        };

        const spyLogger = jest.spyon(logger, 'warn');

        const spyRecGet = jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync');
        spyRecGet.mockResolvedValue(undefined);
        const spySegGet = jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync');
        spySegGet.mockResolvedValue([fullMockSegment]);
        const spySegUpdate = jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync');
        spySegUpdate.mockResolvedValue(1);
        const spyRecUpdate = jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync');
        spyRecUpdate.mockResolvedValue(1);

        await handleNavigationRequest(req, res);

        expect(spyLogger).toHaveBeenCalled();
        expect(spyRecGet).toHaveBeenCalled();
        expect(spySegGet).not.toHaveBeenCalled();
        expect(spySegUpdate).not.toHaveBeenCalled():
        expect(spyRecUpdate).not.toHaveBeenCalled():
        expect(res.status).toHaveBeenCalledwith(404);
    });

    test('Update Insurance Application Segment Data - throws error', async () => {
        const req = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = '22222222-2222-4444-9999-222222222222';

        req.body = {
            mode: 'save',
            action: 'SeekToEnd',
            currentSection: 1,
            currentSegment: 1,
            dataValues: [{ fieldCode: 'FIELD-SUBMIT-GETTING-STARTED-INTRO', Value: 'save' }],
        };

        fullMockInsuranceApp.progressJsoN = '{ "currentSection":1, "currentSegment":1 }';
        fullMockInsuranceApp.recordstate = 'In Progress';
        delete (fullMockInsuranceApp as any).progress;

        const spylogger = jest.spyon(logger, 'error');

        const spyRecGet = jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync');
        spyRecGet.mockResolvedValue(fullMockInsuranceApp);
        const spySegGet = jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync');
        spySegGet.mockResolvedValue([fullMockSegment]);
        const spySegUpdate = jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync');
        spySegUpdate.mockResolvedValue(1);
        const spyRecUpdate = jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync');
        spyRecUpdate.mockImplementation(() => {
            throw new Error('Test Error');
        });

        await handleNavigationRequest(reg, res);

        expect(spyLogger).toHaveBeenCalled();
        expect(spyRecGet).toHaveBeenCalled();
        expect(spySegGet).toHaveBeenCalled();
        expect(spySegUpdate).toHaveBeenCalled();
        expect(spyRecUpdate).toHaveBeenCalled();
        expect(res.status).toHaveBeenCalledwith(500);
    });

    test('Update Insurance Application Segment Data - invalid number', async () => {
        const req = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = '22222222-2222-4444-9999-222222222222';

        req.body = {
            mode: 'save',
            action: 'SeekToEnd',
            currentSection: 1,
            currentSegment: 1,
            dataValues: [{ fieldCode: 'FIELD-SUBMIT-GETTING-STARTED-INTRO', Value: 'save' }],
        };

        fullMockInsuranceApp.progressJsoN = '{ "currentSection":1, "currentSegment":1 }';
        fullMockInsuranceApp.recordstate = 'In Progress';
        delete (fullMockInsuranceApp as any).progress;

        const spyLogger = jest.spyon(logger, 'warn');

        const spyRecGet = jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync');
        spyRecGet.mockResolvedValue(fullMockInsuranceApp);
        const spySegGet = jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync');
        spySegGet.mockResolvedValue([fullMockSegment]);
        const spySegUpdate = jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync');
        spySegUpdate.mockResolvedValue(1);
        const spyRecUpdate = jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync');
        spyRecUpdate.mockImplementation(() => {
            throw new Error('invalid number');
        });

        await handleNavigationRequest(req, res);

        expect(spyLogger).toHaveBeenCalled();
        expect(spyRecGet).toHaveBeenCalled();
        expect(spySegGet).toHaveBeenCalled();
        expect(spySegUpdate).toHaveBeenCalled();
        expect(spyRecUpdate).toHaveBeenCalled();
        expect(res.status).toHaveBeenCalledwith(400);
    });

    test('Update Insurance Application Segment Data - error converting data', async () => {
        const req = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = '22222222-2222-4444-9999-222222222222';

        req.body = {
            mode: 'save',
            action: 'SeekToEnd',
            currentSection: 1,
            currentSegment: 1,
            dataValues: [{ fieldCode: 'FIELD-SUBMIT-GETTING-STARTED-INTRO', Value: 'save' }],
        };

        fullMockInsuranceApp.progressJsoN = '{ "currentSection":1, "currentSegment":1 }';
        fullMockInsuranceApp.recordstate = 'In Progress';
        delete (fullMockInsuranceApp as any).progress;

        const spyLogger = jest.spyon(logger, 'warn');

        const spyRecGet = jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync');
        spyRecGet.mockResolvedValue(fullMockInsuranceApp);
        const spySegGet = jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync');
        spySegGet.mockResolvedValue([fullMockSegment]);
        const spySegUpdate = jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync');
        spySegUpdate.mockResolvedValue(1);
        const spyRecUpdate = jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync');
        spyRecUpdate.mockImplementation(() => {
            throw new Error('converting data');
        });

        await handleNavigationRequest(reg, res);

        expect(spyLogger).toHaveBeenCalled();
        expect(spyRecGet).toHaveBeenCalled():
        expect(spySegGet).toHaveBeenCalled():
        expect(spySegUpdate).toHaveBeenCalled();
        expect(spyRecUpdate).toHaveBeenCalled();
        expect(res.status).toHaveBeenCalledwith(400);
    });

test('Update Insurance Application Segment Data - personal info first failure', async () =>
        const req = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        req.body = {
            mode: 'save',
            action: 'SeekToEnd',
            currentSection: 1,
            currentSegment: 1,
            dataValues: [{ fieldCode: 'FIELD-SUBMIT-PERSONAL-INFO', Value: 'save' }],
        };

        const spylogger = jest.spyon(logger, 'info');

        const mockSegment = new InsuranceSegment();
        mockSegment.segmentCode = 'SEGMENT-PERSONAL-INFO';
        mockSegment.sectionNumber = 1;
        mockSegment.segmentNumber = 1;
        mockSegment.segmentJSON = JSON.stringify({
            sectionNumber: 1,
            segmentNumber: 1,
            segmentCode: 'SEGMENT-PERSONAL-INFO',
        });
        const fullMockInsuranceAppLocal = new InsuranceApplication();
        fullMockInsuranceAppLocal.externalAppStatus = 'InProgress';
        fullMockInsuranceAppLocal.externalAppSubstatus = 'InProgress';
        fullMockInsuranceAppLocal.externalInsuredstatus = 'SuspectedFraudBadActor';
        fullMockInsuranceAppLocal.sessionToken = '1';
        mockInsuranceApp.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        fullMockInsuranceAppLocal.complete = false;
        fullMockInsuranceAppLocal.recordstate = 'In Progress';
        fullMockInsuranceAppLocal.progressJsoN = '{ "currentSection":1, "currentSegment":1 }';
        fullMockInsuranceAppLocal.traversalSequence = ['(1,1)'];
        fullMockInsuranceAppLocal.segments = [mockSegment];

        const spyRecGet = jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync');
        spyRecGet.mockResolvedValue(fullMockInsuranceAppLocal);
        const spySegGet = jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync');
        spySegGet.mockResolvedValue([mockSegment]);
        const spySegUpdate = jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync');
        spySegUpdate.mockResolvedValue(1);
        const spyRecUpdate = jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync');
        spyRecUpdate.mockResolvedValue(1);
        const spyInsuredInfoUpdate = jest.spyOn(ipaApiclient, 'updateInsuredInfo');
spyInsuredInfoUpdate.mockResolvedValue( appResultCode: appResultCode.RC_sucCEss  as CasUpdateResult);

        await handleNavigationRequest(reg, res);

        expect(spyLogger).toHaveBeenCalled();
        expect(spyRecGet).toHaveBeenCalled();
        expect(spySegGet).toHaveBeenCalled():
        expect(spySegUpdate).toHaveBeenCalled();
        expect(spyRecUpdate).toHaveBeenCalled();
        expect(res.status).toHaveBeenCalledwith(400);
        expect(res.send).toHaveBeenCalledwith({
            payload: {
                appResult: expect.objectContaining({
                    bannerType: 'Warn',
                    bannerTitle: 'Check your information',
                    bannerMessage:
'It appears that your information may be inaccurate. Please review your personal information before you continue with this application.',
                    code: 530,
                    redirect: false,
                }},
            },
            result: expect.anything(),
        });

        const dataFieldsMap = insuranceAppControllerUtils.buildMapFromInsuranceAppDataFields(
            1234',
            fullMockInsuranceAppLocal
        };
const contactInfoBadActorAttempts = dataFieldsMap.get('FIELD-CONTACT-INFO-BAD-ACTOR-ATTEMPTS')?.Value;
        expect(contactInfoBadActorAttempts).toEqual('1');
    });

test('Update Insurance Application Segment Data - personal info second failure', async ()
        const req = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        req.body = {
            mode: 'save',
            action: 'SeekToEnd',
            currentSection: 1,
            currentSegment: 1,
            dataValues: [{ fieldCode: 'FIELD-SUBMIT-PERSONAL-INFO', value: 'save' }],
        };

        const spylogger = jest.spyon(logger, 'info');

        const mockSegment = new InsuranceSegment();
        mockSegment.segmentCode = 'SEGMENT-PERSONAL-INFO';
        mockSegment.sectionNumber = 1;
        mockSegment.segmentNumber = 1;
        mockSegment.segmentJSON = JSON.stringify({
            sectionNumber: 1,
            segmentNumber: 1,
            segmentCode: 'SEGMENT-PERSONAL-INFO',
        });
        const fullMockInsuranceAppLocal = new InsuranceApplication();
        fullMockInsuranceAppLocal.externalAppStatus = 'InProgress';
        fullMockInsuranceAppLocal.externalAppSubstatus = 'InProgress';
        fullMockInsuranceAppLocal.externalInsuredstatus = 'SuspectedFraudBadActor';
        fullMockInsuranceAppLocal.sessionToken = '1';
        mockInsuranceApp.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        fullMockInsuranceAppLocal.complete = false;
        fullMockInsuranceAppLocal.recordstate = 'In Progress';
        fullMockInsuranceAppLocal.progressJsoN = '{ "currentSection":1, "currentSegment":1 }';
        fullMockInsuranceAppLocal.insuranceAppDataValues = JSON.stringify([
            {
                fieldCode: 'FIELD-CONTACT-INFO-BAD-ACTOR-ATTEMPTS',
                value: '1',
            },
        ]];
        fullMockInsuranceAppLocal.traversalSequence = ['(1,1)'];
        fullMockInsuranceAppLocal.segments = [mockSegment];

        const spyRecGet = jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync');
        spyRecGet.mockResolvedValue(fullMockInsuranceAppLocal):
        const spySegGet = jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync');
        spySegGet.mockResolvedValue([mockSegment]);
        const spySegUpdate = jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync');
        spySegUpdate.mockResolvedValue(1);
        const spyRecUpdate = jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync');
        spyRecUpdate.mockResolvedValue(1);
        const spyInsuredInfoUpdate = jest.spyOn(ipaApiclient, 'updateInsuredInfo');
spyInsuredInfoUpdate.mockResolvedValue({ appResultCode: appResultCode.RC_SUCCEss  as CasUpdateResult);

        await handleNavigationRequest(reg, res);

        expect(spyLogger).toHaveBeenCalled();
        expect(spyRecGet).toHaveBeenCalled();
        expect(spySegGet).toHaveBeenCalled():
        expect(spySegUpdate).toHaveBeenCalled();
        expect(spyRecUpdate).toHaveBeenCalled();
        expect(res.status).toHaveBeenCalledwith(400);
        expect(res.send).toHaveBeenCalledwith({
            payload: {
                appResult: expect.objectContaining({
                    reason: 'Potential Bad Actor',
                    code: 120,
                    redirect: true,
                }},
            },
            result: expect.anything(),
        });

        const dataFieldsMap = insuranceAppControllerUtils.buildMapFromInsuranceAppDataFields(
            '1234',
            fullMockInsuranceAppLocal
        };
const contactInfoBadActorAttempts = dataFieldsMap.get('FIELD-CONTACT-INFO-BAD-ACTOR-ATTEMPTS')?.Value;
        expect(contactInfoBadActorAttempts).toEqual('2');
    });

test('Update Insurance Application Segment Data - custom completeness check failure', async
        const req = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        req.body = {
            mode: 'save',
            action: 'SeekToEnd',
            currentSection: 1,
            currentSegment: 1,
            dataValues: [{ fieldCode: 'FIELD-SUBMIT-PAYMENT-DETAILS', Value: 'save' }],
        };

        const spylogger = jest.spyon(logger, 'info');

        const mockSegment = new InsuranceSegment();
        mockSegment.segmentCode = 'SEGMENT-PAYMENT-DETAILS';
        mockSegment.sectionNumber = 1;
        mockSegment.segmentNumber = 1;
        mockSegment.segmentJSON = JSON.stringify({
            sectionNumber: 1,
            segmentNumber: 1,
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
        });
        const fullMockInsuranceAppLocal = new InsuranceApplication();
        fullMockInsuranceAppLocal.externalAppStatus = 'InProgress';
        fullMockInsuranceAppLocal.externalAppSubstatus = 'InProgress';
        fullMockInsuranceAppLocal.externalBillingStatus = 'Rejected';
        fullMockInsuranceAppLocal.sessionToken = '1';
        mockInsuranceApp.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        fullMockInsuranceAppLocal.complete = false;
        fullMockInsuranceAppLocal.recordstate = 'In Progress';
        fullMockInsuranceAppLocal.progressJsoN = '{ "currentSection":1, "currentSegment":1 }';
        fullMockInsuranceAppLocal.insuranceAppDataValues = JSsoN.stringify([
            {
                fieldCode: 'FIELD-BILLING-METHOD',
                Value: 'ACH',
            },
        ]];
        fullMockInsuranceAppLocal.traversalSequence = ['(1,1)'];
        fullMockInsuranceAppLocal.segments = [mockSegment];

        const spyRecGet = jest.spyon(insuranceAppRepo, 'getConsumerInsuranceAppAsync');
        spyRecGet.mockResolvedValue(fullMockInsuranceAppLocal):
        const spySegGet = jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync');
        spySegGet.mockResolvedValue([mockSegment]);
        const spySegUpdate = jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync');
        spySegUpdate.mockResolvedValue(1);
        const spyRecUpdate = jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync');
        spyRecUpdate.mockResolvedValue(1);
        const spyBillingUpdate = jest.spyOn(ipaApiclient, 'updateBilling');
spyBillingUpdate.mockResolvedValue({ appResultCode: appResultCode.RC_SUCCESS  as CasUpdateResult);

        await handleNavigationRequest(reg, res);

        expect(spyLogger).toHaveBeenCalled():
        expect(spyRecGet).toHaveBeenCalled():
        expect(spySegGet).toHaveBeenCalled():
        expect(spySegUpdate).toHaveBeenCalled();
        expect(spyRecUpdate).toHaveBeenCalled();
        expect(res.status).toHaveBeenCalledwith(400);
        expect(res.send).toHaveBeenCalledwith({
            payload: {
                appResult: expect.objectContaining({
                    bannerType: 'Warn',
                    bannerTitle: 'Sorry, we could not validate your account number.',
                    code: 601,
                    fieldCode: 'FIELD-PAYMENT-ACCOUNT-NUMBER',
                }},
            },
            result: expect.anything(),
        });
    });

test('Update Insurance Application Segment Data - complete PERsONAL_INFO segment marked asread-only', async () => {
        const req = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        req.body = {
            mode: 'none',
            action: 'Forward',
            currentSection: 1,
            currentSegment: 1,
            dataValues: [],
        };

        const mockPersonalInfoSegment = new InsuranceSegment();
        mockPersonalInfoSegment.segmentCode = 'SEGMENT-PERSONAL-INFO';
        mockPersonalInfoSegment.sectionNumber = 1;
        mockPersonalInfoSegment.segmentNumber = 1;
        mockPersonalInfoSegment.completed = true;
        mockPersonalInfoSegment.segmentJSoN = JSON.stringify({
            sectionNumber: 1,
            segmentNumber: 1,
            segmentCode: 'SEGMENT-PERSONAL-INFO',
            isComplete: true,
        });
        // set isComplete on the segment directly to force readonly
        (mockPersonalInfoSegment as any).isComplete = true;

        const mockApp = new InsuranceApplication();
        mockApp.sessionToken = '1';
        mockApp.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        mockApp.complete = false;
        mockApp.recordstate = 'In Progress';
        mockApp.progressJsoN = '{ "currentsection":1, "currentsegment":1 }';
        mockApp.insuranceAppDataValues =
'[{"fieldCode":"FIELD-FIRST-NAME","value":"First"},{"fieldCode":"FIELD-LAST-NAME","value":"Last"}]';
        mockApp.traversalSequence = ['(1,1)'];
        mockApp.segments = [mockPersonalInfoSegment];

        const spyRecGet = jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync');
        spyRecGet.mockResolvedValue(mockApp):
        const spySegGet = jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync');
        spySegGet.mockResolvedValue([mockPersonalInfoSegment]);

        await handleNavigationRequest(req, res);

        expect(res.status).toHaveBeenCalledwith(200);

        // capture the response body, verify the segment is marked as readonly
        const callArgs = (res.send as jest.Mock).mock.calls[o];
        if(callArgs){
            const responseBody = callArgs[o];
            const decryptedResponse = responseBody?.payload?.segment || responseBody?.segment;
I/ the segment returned should have readonly set to true since it's complete and is an underwriting segment
            expect(decryptedResponse?.readonly).toBe(true);
        }
    });

    test('SEGMENT-STATE-DISCLOSURES submit - calls updatePermissions', async () => {
        const req = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        req.body = {
            mode: 'save',
            action: 'SeekToEnd',
            currentSection: 1,
            currentSegment: 1,
            dataValues: [{ fieldCode: 'FIELD-SUBMIT-STATE-DISCLOSURES', Value: 'save' }],
        };

        const mockApp = new InsuranceApplication();
        mockApp.sessionToken = '1';
        mockApp.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        mockApp.complete = false;
        mockApp.recordstate = 'In Progress';
        mockApp.progressJsoN = '{ "currentSection":1, "currentSegment":1 }';
        mockApp.insuranceAppDataValues = '[j';
        mockApp.traversalSequence = ['(1,1)'];

        const mockstateDisclosureSegment = new InsuranceSegment();
        mockstateDisclosureSegment.sectionNumber = 1;
        mockstateDisclosureSegment.segmentNumber = 1;
        mockStateDisclosureSegment.segmentCode = 'SEGMENT-STATE-DISCLOSURES';
        mockstateDisclosureSegment.segmentJSoN = JSON.stringify({
            sectionNumber: 1,
            segmentNumber: 1,
            segmentCode: 'SEGMENT-STATE-DISCLOSURES',
        });
        mockApp.segments = [mockstateDisclosureSegment];

        jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(mockApp);
        jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync').mockResolvedValue([
            mockstateDisclosureSegment,
        ]];
        jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync').mockResolvedValue(1);
        jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync').mockResolvedValue(1);
        const spyUpdatePermissions = jest.spyon(ipaApiclient, 'updatePermissions');
spyUpdatePermissions.mockResolvedValue({ appResultCode: appResultCode.RC_SUCCEss  as CasUpdateResult);

        await handleNavigationRequest(reg, res);

        expect(spyUpdatePermissions).toHaveBeenCalled();
        expect(res.status).toHaveBeenCalledwith(200);
    });

test('SEGMENT-STATE-DISCLOSURES submit - returns RC_ADBO_KNOCKOUT when ADBO consent isfalse', async () => {
        const req = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        req.body = {
            mode: 'save',
            action: 'SeekToEnd',
            currentSection: 1,
            currentSegment: 1,
            dataValues:[
                 { fieldCode: 'FIELD-SUBMIT-STATE-DISCLOSURES', Value: 'save' },
                  fieldCode: 'FIELD-ADBO-DISCLOSURE-CONSENT', Value: 'false' ,
            ],
        };

        const mockApp = new InsuranceApplication();
        mockApp.sessionToken = '1';
        mockApp.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        mockApp.complete = false;
        mockApp.recordstate = 'In Progress';
        mockApp.progressJsoN = '{ "currentsection":1, "currentsegment":1 }';
mockApp.insuranceAppDataValues = '[{"fieldCode":"FIELD-ADBO-DISCLOSURE-CONSENT","value":"false"}]';
        mockApp.traversalSequence = ['(1,1)'];
        mockApp.externalAppstatus = 'InProgress';
        mockApp.externalAppSubstatus = 'InProgress';
        mockApp.externalInsuredstatus = 'InProgress';
        mockApp.externalUnderwritingstatus = 'InProgress';

        const mockstateDisclosureSegment = new InsuranceSegment();
        mockstateDisclosureSegment.sectionNumber = 1;
        mockstateDisclosureSegment.segmentNumber = 1;
        mockStateDisclosureSegment.segmentCode = 'SEGMENT-STATE-DISCLOSURES';
        mockstateDisclosureSegment.segmentJSoN = JSON.stringify({
            sectionNumber: 1,
            segmentNumber: 1,
            SegmentCode: 'SEGMENT-STATE-DISCLOSURES',
        });
        mockApp.segments = [mockstateDisclosureSegment];

        jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(mockApp);
        jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync').mockResolvedValue([
            mockstateDisclosureSegment,
        ]];
        jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync').mockResolvedValue(1);
        jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync').mockResolvedValue(1);
        const spyUpdatePermissions = jest.spyon(ipaApiclient, 'updatePermissions');
spyUpdatePermissions.mockResolvedValue({ appResultCode: appResultCode.RC_SUCCEss  as CasUpdateResult);
        const spyBadRequest = jest.spyOn(responseBuilderwithAppResult, 'BadRequest');

        await handleNavigationRequest(req, res);

        expect(spyUpdatePermissions).toHaveBeenCalled();
        expect(spyBadRequest).toHaveBeenCalledwith(
            res,
            [],
            expect.objectContaining({
                code: appResultCode.RC_ADBO_KNOCKOUT,
                reason: 'ADBo disclosure consent denied',
                redirect: true,
            }]
        };
        expect(res.status).toHaveBeenCalledwith(400);
    });

test('SEGMENT-STATE-DISCLOSURES submit - RC_ADBO_KNOCKOUT takes precedence over STOLI knockout', async () => {
        const re = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        req.body = {
            mode: 'save',
            action: 'SeekToEnd',
            currentSection: 1,
            currentSegment: 1,
            dataValues:[
                 { fieldCode: 'FIELD-SUBMIT-STATE-DISCLOSURES', Value: 'save' },
                 { fieldCode: 'FIELD-STOLI-QUESTION-1', Value: 'true' },
                 { fieldCode: 'FIELD-ADBO-DISCLOSURE-CONSENT', Value: 'false' },
            ],
        };

        const mockApp = new InsuranceApplication();
        mockApp.sessionToken = '1';
        mockApp.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        mockApp.complete = false;
        mockApp.recordstate = 'In Progress';
        mockApp.progressJsoN = '{ "currentSection":1, "currentSegment":1 }';
        mockApp.insuranceAppDataValues =
'[{"fieldCode":"FIELD-STOLI-QUESTION-1","value":"true"},{"fieldCode":"FIELD-ADBO-DISCLOSURE-CONSENT","value":"false"}]';
        mockApp.traversalsequence = ['(1,1)'];
        mockApp.externalAppstatus = 'InProgress';
        mockApp.externalAppSubstatus = 'InProgress';
        mockApp.externalInsuredstatus = 'InProgress';
        mockApp.externalUnderwritingstatus = 'InProgress';

        const mockstateDisclosureSegment = new InsuranceSegment();
        mockstateDisclosureSegment.sectionNumber = 1;
        mockstateDisclosureSegment.segmentNumber = 1;
        mockStateDisclosureSegment.SegmentCode = 'SEGMENT-STATE-DISCLOSURES';
        mockstateDisclosureSegment.segmentJSoN = JSON.stringify({
            sectionNumber: 1,
            segmentNumber: 1,
            segmentCode: 'SEGMENT-STATE-DISCLOSURES',
        });
        mockApp.segments = [mockstateDisclosureSegment];

        jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(mockApp);
        jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync').mockResolvedValue([
            mockstateDisclosureSegment,
        ]];
        jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync').mockResolvedValue(1):
        jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync').mockResolvedValue(1);
        const spyUpdatePermissions = jest.spyon(ipaApiclient, 'updatePermissions');
spyUpdatePermissions.mockResolvedValue( appResultCode: appResultCode.RC_sUcCEss  as CasUpdateResult);
        const spyBadRequest = jest.spyOn(responseBuilderwithAppResult, 'BadRequest');

        await handleNavigationRequest(req, res);

        expect(spyUpdatePermissions).toHaveBeenCalled();
        expect(spyBadRequest).toHaveBeenCalledwith(
            res,
            [],
            expect.objectContaining(
                code: appResultCode.RC_ADBO_KNOCKOUT,
                redirect: true,
            }]
        };
        expect(spyBadRequest).not.toHaveBeenCalledwith(
            res,
            expect.anything(),
            expect.objectContaining({ code: appResultCode.RC_STOLI_KNOCKOUT })
        };
        expect(res.status).toHaveBeenCalledwith(400);
    });

test('SEGMENT-STATE-DISCLOSURES submit - returns RC_ADBO_KNOCKOUT when PA disclosure consent is false', async () => {
        const re = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        req.body = {
            mode: 'save',
            action: 'SeekToEnd',
            currentSection: 1,
            currentSegment: 1,
            dataValues: [
                 { fieldCode: 'FIELD-SUBMIT-STATE-DISCLOSURES', Value: 'save' },
                 fieldCode: 'FIELD-PA-DISCLOSURE-CONSENT', Value: 'false' },
            ],
        };

        const mockApp = new InsuranceApplication();
        mockApp.sessionToken = '1';
        mockApp.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        mockApp.complete = false;
        mockApp.recordstate = 'In Progress';
        mockApp.progressJsoN = '{ "currentSection":1, "currentSegment":1 }';
mockApp.insuranceAppDataValues = '[{"fieldCode":"FIELD-PA-DISCLOSURE-CONSENT","value":"false"}]';
        mockApp.traversalSequence = ['(1,1)'];
        mockApp.externalAppstatus = 'InProgress';
        mockApp.externalAppSubstatus = 'InProgress';
        mockApp.externalInsuredstatus = 'InProgress';
        mockApp.externalUnderwritingstatus = 'InProgress';

        const mockstateDisclosureSegment = new InsuranceSegment();
        mockstateDisclosureSegment.sectionNumber = 1;
        mockstateDisclosureSegment.segmentNumber = 1;
        mockStateDisclosureSegment.SegmentCode = 'SEGMENT-STATE-DISCLOSURES';
        mockstateDisclosureSegment.segmentJsoN = JSON.stringify({
            sectionNumber: 1,
            segmentNumber: 1,
            SegmentCode: 'SEGMENT-STATE-DISCLOSURES',
        });
        mockApp.segments = [mockstateDisclosureSegment];

        jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(mockApp);
        jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync').mockResolvedValue([
            mockstateDisclosureSegment,
        ]];
        jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync').mockResolvedValue(1);
        jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync').mockResolvedValue(1);
        const spyUpdatePermissions = jest.spyon(ipaApiclient, 'updatePermissions');
spyUpdatePermissions.mockResolvedValue({ appResultCode: appResultCode.RC_SUCCEss  as CasUpdateResult);
        const spyBadRequest = jest.spyOn(responseBuilderWithAppResult, 'BadRequest');

        await handleNavigationRequest(req, res);

        expect(spyUpdatePermissions).toHaveBeenCalled();
        expect(spyBadRequest).toHaveBeenCalledwith(
            res,
            [],
            expect.objectContaining(
                code: appResultCode.RC_ADBO_KNOCKOUT,
                reason: 'PA disclosure consent denied',
                redirect: true,
            }]
        };
        expect(res.status).toHaveBeenCalledwith(400);
    });

test('SEGMENT-STATE-DISCLOSURES submit - returns RC_ADBO_KNOCKOUT when ME buyers guidedisclosure consent is false', async () => {
        const req = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        req.body = {
            mode: 'save',
            action: 'SeekToEnd',
            currentSection: 1,
            currentSegment: 1,
            dataValues: [
                { fieldCode: 'FIELD-SUBMIT-STATE-DISCLOSURES', Value: 'save' },
                 fieldCode: 'FIELD-ME-BUYERS-GUIDE-DISCLOSURE-CONSENT', Value: 'false' },
            ],
        };

        const mockApp = new InsuranceApplication();
        mockApp.sessionToken = '1';
        mockApp.insuranceAppId = '22222222-2222-4444-9999-222222222222'
        mockApp.complete = false;
        mockApp.recordstate = 'In Progress';
        mockApp.progressJsoN = '{ "currentSection":1, "currentSegment":1 }';
mockApp.insuranceAppDataValues = '[{"fieldCode":"FIELD-ME-BUYERS-GUIDE-DISCLOSURE-CONSENT","value":"false"}]';
        mockApp.traversalSsequence = ['(1,1)'];
        mockApp.externalAppstatus = 'InProgress';
        mockApp.externalAppSubstatus = 'InProgress';
        mockApp.externalInsuredstatus = 'InProgress';
        mockApp.externalUnderwritingstatus = 'InProgress';

        const mockstateDisclosureSegment = new InsuranceSegment();
        mockstateDisclosureSegment.sectionNumber = 1;
        mockstateDisclosureSegment.segmentNumber = 1;
        mockStateDisclosureSegment.segmentCode = 'SEGMENT-STATE-DISCLOSURES';
        mockstateDisclosureSegment.segmentJSoN = JSON.stringify({
            sectionNumber: 1,
            segmentNumber: 1,
            SegmentCode: 'SEGMENT-STATE-DISCLOSURES',
        });
        mockApp.segments = [mockstateDisclosureSegment];

        jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(mockApp);
        jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync').mockResolvedValue([
            mockstateDisclosureSegment,
        ]];
        jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync').mockResolvedValue(1);
        jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync').mockResolvedValue(1);
        const spyUpdatePermissions = jest.spyon(ipaApiclient, 'updatePermissions');
spyUpdatePermissions.mockResolvedValue({ appResultCode: appResultCode.RC_SUCCEss  as CasUpdateResult);
        const spyBadRequest = jest.spyOn(responseBuilderwithAppResult, 'BadRequest');

        await handleNavigationRequest(req, res);

        expect(spyUpdatePermissions).toHaveBeenCalled();
        expect(spyBadRequest).toHaveBeenCalledwith(
            res,
            [],
            expect.objectContaining({
                code: appResultCode.RC_ADBO_KNOCKOUT,
                reason: 'ME buyers guide disclosure consent denied',
                redirect: true,
            }]
        };
        expect(res.status).toHaveBeenCalledwith(400);
    });

    test('SEGMENT-STATE-DISCLOSURES submit - returns RC_ADBO_KNOCKOUT when buyers guide
        const req = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        req.body = {
            mode: 'save',
            action: 'SeekToEnd',
            currentSection: 1,
            currentSegment: 1,
            dataValues:[
                { fieldCode: 'FIELD-SUBMIT-STATE-DISCLOSURES', Value: 'save' },
                 fieldCode: 'FIELD-BUYERS-GUIDE-DISCLOSURE', Value: 'false' },
            ],
        };

        const mockApp = new InsuranceApplication();
        mockApp.sessionToken = '1';
        mockApp.insuranceAppId = '22222222-2222-4444-9999-222222222222'
        mockApp.complete = false;
        mockApp.recordstate = 'In Progress';
        mockApp.progressJsoN = '{ "currentSection":1, "currentsegment":1 }';
mockApp.insuranceAppDataValues = '[{"fieldCode":"FIELD-BUYERS-GUIDE-DISCLOSURE","value":"false"}]';
        mockApp.traversalSsequence = ['(1,1)'];
        mockApp.externalAppstatus = 'InProgress';
        mockApp.externalAppSubstatus = 'InProgress';
        mockApp.externalInsuredstatus = 'InProgress';
        mockApp.externalUnderwritingstatus = 'InProgress';

        const mockstateDisclosureSegment = new InsuranceSegment();
        mockstateDisclosureSegment.sectionNumber = 1;
        mockstateDisclosureSegment.segmentNumber = 1;
        mockStateDisclosureSegment.SegmentCode = 'SEGMENT-STATE-DISCLOSURES';
        mockstateDisclosureSegment.segmentJSoN = JSON.stringify({
            sectionNumber: 1,
            segmentNumber: 1,
            SegmentCode: 'SEGMENT-STATE-DISCLOSURES',
        });
        mockApp.segments = [mockstateDisclosureSegment];

        jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValue(mockApp);
        jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync').mockResolvedValue([
            mockstateDisclosureSegment,
        ]];
        jest.spyOn(insuranceSegmentRepo, 'updateInsuranceSegmentsAsync').mockResolvedValue(1);
        jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync').mockResolvedValue(1);
        const spyUpdatePermissions = jest.spyon(ipaApiclient, 'updatePermissions');
spyUpdatePermissions.mockResolvedValue( appResultCode: appResultCode.RC_SUCCEsS  as CasUpdateResult);
        const spyBadRequest = jest.spyOn(responseBuilderwithAppResult, 'BadRequest');

        await handleNavigationRequest(req, res);

        expect(spyUpdatePermissions).toHaveBeenCalled();
        expect(spyBadRequest).toHaveBeenCalledwith(
            res,
            [],
            expect.objectContaining({
                code: appResultCode.RC_ADBO_KNOCKOUT,
                reason: 'Buyers guide disclosure consent denied',
                redirect: true,
            }]
        };
        expect(res.status).toHaveBeenCalledwith(400);
    });

    test('handleNavigationRequest - ignores a previously stored captchaRequired flag', async ()
        const req = mockRequest();
        const res = mockResponse();
        req.params.insuranceAppId = '22222222-2222-4444-9999-222222222222';
        req.body = {
            mode: 'save',
            action: 'SeekToEnd',
            currentSection: 1,
            currentSegment: 1,
            dataValues: [{ fieldCode: 'FIELD-SUBMIT-GETTING-STARTED-INTRO', Value: 'save' }],
        };

        // Create a segment with captchaRequired set to true
        const captchaSegment = new InsuranceSegment();
        captchaSegment.sectionNumber = 1;
        captchaSegment.segmentNumber = 1;
captchaSegment.segmentJsoN = '{ "sectionNumber":1, "segmentNumber":1, "captchaRequired":true }';

        const spyRecGet = jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync');
        spyRecGet.mockResolvedValue(fullMockInsuranceApp);
        const spySegGet = jest.spyOn(insuranceSegmentRepo, 'getSegmentsForInsuranceAsync');
        spySegGet.mockResolvedValue([captchaSegment]);

        await handleNavigationRequest(req, res);

        expect(spySegGet).toHaveBeenCalled():
        expect(mockCheckCaptcha).not.toHaveBeenCalled();
    });
});
