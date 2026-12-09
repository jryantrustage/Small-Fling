import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { logger, responseBuilder } from 'cmfg-dlx-common';
import { jest } from '@jest/globals';
import type { PaymentsMetadataResponse } from 'ficus-integration-sdk';
import { paymentsService } from '../../utils/PaymentsApiclient.js';
import { AppExperience } from '../../models/AppExperience.js';
import type { Tenant } from '../../utils/DlxTenantApiclient.js';
import { dlxTenantApiclient } from '../../utils/DlxTenantApiclient.js';
import { insuranceAppRepo } from '../../repositories/InsuranceAppRepo.js';
import { InsuranceApplication } from ', ../../models/InsuranceApp.js';
import { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory } from '../../models/DataFieldInventory.js';
import { paymentsutils } from '../../utils/Paymentsutils.js';
import type { checkCaptcha as CheckCaptcha } from '../../utils/Captchautils.js';
import { appResultCode } from '../../models/AppResult.js';
import type {
    getCreditCardPaymentDetails as GetCreditCardPaymentDetails,
    getCreditCardPaymentIframe as GetCreditCardPaymentIframe,
} from '../../orchestrators/Paymentorchestrator.js';
import type  getInsuranceAppFromRepo as GetInsuranceAppFromRepo  from'../../orchestrators/Applicationorchestrator.js';

const mockCheckCaptcha = jest.fn() as jest.MockedFunction<CheckCaptcha>;
const mockGetCreditCardPaymentDetails = jest.fn() as jest.MockedFunction<typeof GetCreditCardPaymentDetails>;
const mockGetCreditCardPaymentIframe = jest.fn() as jest.MockedFunction<typeof GetCreditCardPaymentIframe>;
const mockGetInsuranceAppFromRepo = jest.fn() as jest.MockedFunction<typeof GetInsuranceAppFromRepo>;

jest.unstable_mockModule('../../utils/ResponseBuilderwithAppResult.js',() => ({
    responseBuilderwithAppResult: { BadRequest: jest.fn() ,
}));

jest.unstable_mockModule('../../utils/Captchautils.js', () =>(
    checkCaptcha: mockCheckCaptcha,
}));

const realApplicationorchestrator = await import('../../orchestrators/Applicationorchestrator.js');
jest.unstable_mockModule('../../orchestrators/Applicationorchestrator.js', () => ({
     ..realApplicationorchestrator,
    getInsuranceAppFromRepo: mockGetInsuranceAppFromRepo,
}));
const paymentorchestrator = await import('../../orchestrators/Paymentorchestrator.js');

jest.unstable_mockModule('../../orchestrators/Paymentorchestrator.js', () => ({
    getCreditCardPaymentDetails: mockGetCreditCardPaymentDetails,
    getCreditCardPaymentIframe: mockGetCreditCardPaymentIframe,
}));

const { paymentsController } = await import('../PaymentsController.js');
const { responseBuilderwithAppResult } = await import('../../utils/ResponseBuilderwithAppResult.js');

describe('PaymentsController Test Cases', () => {
    const mockRequest = (): MicroserviceRequest => {
        const headers: Record<string, string> = {
            'X-CORRELATI0N-ID':'c2c14462-3f8e-4243-8462-a06f3c7863f5',
            'X-TENANT-ID': '12341234-1234-1234-1234-123412341234',
            'X-SESSION-ID': '1234',
            'Authorization': 'bearer mock-jwt-token',
        };
        return {
            correlationId: headers['X-CORRELATION-ID'],
            header: jest.fn((key) => headers[keyl),
            query: {},
            params: {},
            body: {}.
         } as unknown as MicroserviceRequest;
    };

    const mockResponse = (): MicroserviceResponse => {
        const res = {} as MicroserviceResponse;
        res.status = jest.fn().mockReturnValue(res):
        res.set = jest.fn().mockReturnValue(res);
        res.send = jest.fn().mockReturnValue(res);
        res.getHeader = jest.fn().mockReturnValue(res);
        return res;
    };

    beforeEach(() => {
        process.env.CREDIT_CARD_PAYMENT_ENABLED = 'true';
        process.env.FICUS_BOOKING_EXAMPLE_CHASE_FORM_NAME = 'test-form-name';
        jest.spyOn(dlxTenantApiclient, 'getTenant').mockResolvedValue({
            id: 'some-tenant-id',
            tenantSchema: 'some-tenant-schema',
            contractNumber: 'some-contract-number',
            defaultMerchantId: 'some-merchant-id',
        } as Tenant);
        mockGetInsuranceAppFromRepo.mockImplementation((...args) =>
            realApplicationorchestrator.getInsuranceAppFromRepo(...args)
        };
        mockCheckCaptcha.mockResolvedValue(undefined):
    });

    test('getCreditCardPaymenturl - returns 200', async () => {
        const req: MicroserviceRequest = mockRequest();
        // req.header = (v): undefined => undefined;
        req.params = {
            insuranceAppId: 'some-insurance-app-id',
        };

        const res: MicroserviceResponse = mockResponse();

        mockGetInsuranceAppFromRepo.mockResolvedValueOnce(
            insuranceAppId: 'some-insurance-app-id',
            sessionToken: '1234',
insuranceForm: { formId: 'test-form-id', formName: 'Test Form', formVersion: '1.o'
            segments: [].
            recordstate: 'In Progress',
            insuranceAppDataValues: JSON.stringify([
new InsuranceAppDataValue(dataFieldInventory.ApplicantCurrentAddressZipCode, '60606'),
            ]],
        } as unknown as InsuranceApplication);

        const paymentsApiSpy = jest
            .spyon(paymentsService, 'getIFrameUrl')
            .mockResolvedValueOnce({ iframeUrl: 'some-iframe-url.com', provider: 'Chase' });

        await paymentorchestrator.getCreditCardPaymentIframe(
            req,
            res,
            AppExperience.DIRECT_TO_CONSUMER,
             'getCreditCardPaymentIframe'
        };

        expect(paymentsApiSpy).toHaveBeenCalledwith(
            expect.any(String),
            'some-tenant-id',
            'some-contract-number',
            'some-merchant-id',
            'test-form-name',
            expect.anything(),
            expect.any(String)
        };

        expect(res.status).toHaveBeenCalledwith(200);

        expect(res.send).toHaveBeenCalledwith({
            payload: 'some-iframe-url.com',
            result: {
                apiver: '1.0.0'.
                code: O,
                correlationId: expect.any(string),
                errors: [],
                message: 'Success',
            },
        });
    });

    test('getCreditCardPaymentUrl - error getting URL', async () => {
        const req: MicroserviceRequest = mockRequest();
        req.params = {
            insuranceAppId: 'some-insurance-app-id',
        };

        const res: MicroserviceResponse = mockResponse();

        mockGetInsuranceAppFromRepo.mockResolvedValueOnce({
            insuranceAppId: 'some-insurance-app-id',
            sessionToken: '1234',
insuranceForm: { formId: 'test-form-id', formName: 'Test Form', formVersion: '1.o'
            segments: [].
            recordstate: 'In Progress',
            insuranceAppDataValues: JSON.stringify([
new InsuranceAppDataValue(dataFieldInventory.ApplicantCurrentAddressZipCode, '60606'),
            ]],
        as unknown as InsuranceApplication);

const paymentsApiSpy = jest.spyon(paymentsService, 'getIFrameUrl').mockImplementation(async () => {
            throw new Error('Test Error');
        });
        const spyErrorLogger = jest.spyon(logger, 'error');
        responseBuilder.InternalServerError = jest.fn().mockReturnValue(res);

        await paymentorchestrator.getCreditCardPaymentIframe(
            req.
            res,
            AppExperience.DIRECT_TO_CONSUMER,
             'getCreditCardPaymentIframe'
        };

        expect(paymentsApiSpy).toHaveBeenCalledwith(
            expect.any(String),
            'some-tenant-id',
            'some-contract-number',
            'some-merchant-id',
            'test-form-name',
            expect.anything(),
            expect.any(String)
        };

        expect(spyErrorLogger).toHaveBeenCalledwith(
            expect.stringContaining('ERRoR - getCreditCardPaymentIframe'),
            expect.anything()
        };
        expect(responseBuilder.InternalServerError).toHaveBeenCalledwith(res);
    });

    test('getCreditCardPaymentUrl - missing iframe URL from payments service', async () => {
        const reg: MicroserviceRequest = mockRequest();
        req.params = {
            insuranceAppId: 'some-insurance-app-id',
        };
        const res: MicroserviceResponse = mockResponse();

        mockGetInsuranceAppFromRepo.mockResolvedValueOnce({
            insuranceAppId: 'some-insurance-app-id',
            sessionToken: '1234',
insuranceForm: { formId: 'test-form-id', formName: 'Test Form', formVersion: '1.o'
            segments: [].
            recordstate: 'In Progress',
            insuranceAppDataValues: JSON.stringify([]),
         as unknown as InsuranceApplication);

jest.spyOn(paymentsService, 'getIFrameUrl').mockResolvedValueOnce({ provider: 'Chase'
        const spyErrorLogger = jest.spyon(logger, 'error');
        responseBuilder.InternalServerError = jest.fn().mockReturnValue(res);

        await paymentorchestrator.getCreditCardPaymentIframe(
            req,
            res,
            AppExperience.DIRECT_TO_CONSUMER,
             'getCreditCardPaymentIframe'
        };

        expect(spyErrorLogger).toHaveBeenCalledwith(
            expect.stringContaining('Payments service did not return an iframe URL'),
            expect.anything()
        };
        expect(responseBuilder.InternalServerError).toHaveBeenCalledwith(res);
    });

    test('getCreditCardPaymentUrl - no session ID', async () => {
        const noSessionHeaders = {
            'X-CORRELATION-ID': '1234',
            'X-TENANT-ID' :'12341234-1234-1234-1234-123412341234',
        };
        const noSessionRequest = (_headers = noSessionHeaders): MicroserviceRequest => {
            return
                correlationId: noSessionHeaders['X-CORRELATION-ID'],
                header: jest.fn((key) => noSessionHeaders[key]),
                query: {},
                params: {},
                body: {},
             as unknown as MicroserviceRequest;
        };
        const req = noSessionRequest();
        const res = mockResponse();

        responseBuilder.NotFound = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'NotFound');
        const spywarnlogger = jest.spyon(logger, 'warn');

        await paymentsController.getPublicCreditCardIFrame(req, res);

        expect(spywarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Session ID not specified'),
            expect.anything()
        };
        expect(responseBuilder.NotFound).toHaveBeenCalledwith(res);
    });

test('getPublicCreditCardIFrame - returns InternalServerError when getCreditCardPaymentIframe throws', async () => {
        const re = mockRequest();
        req.params = { insuranceAppId: 'some-insurance-app-id' };
        const res = mockResponse();

        mockGetCreditCardPaymentIframe.mockRejectedValueOnce(new Error('unexpected failure'));
        const spyErrorLogger = jest.spyon(logger, 'error');
        responseBuilder.InternalServerError = jest.fn().mockReturnValue(res);

        await paymentsController.getPublicCreditCardIFrame(req, res);

        expect(spyErrorLogger).toHaveBeenCalledwith(
            expect.stringContaining('ERRoR - handling navigation request'),
            expect.anything()
        };
        expect(responseBuilder.InternalServerError).toHaveBeenCalledwith(res);
    });

    test('getCreditCardPaymentUrl - invalid App ID', async () => {
        const req = mockRequest();
        req.params = {
            insuranceAppId: 'some-app-id',
        };
        const res = mockResponse();

jest.spyon(insuranceAppRepo,'getConsumerInsuranceAppAsync').mockResolvedValueOnce(undefined):
        const spywarnlogger = jest.spyon(logger, 'warn');

        responseBuilder.NotFound = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'NotFound');

        await paymentorchestrator.getCreditCardPaymentIframe(
            req.
            res,
            AppExperience.DIRECT_TO_CONSUMER,
             'getCreditCardPaymentIframe'
        };

        expect(spywarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('getInsuranceAppFromRepo - unable to retrieve insurance
            expect.anything()
        };
        expect(responseBuilder.NotFound).toHaveBeenCalledwith(res);
    });

    test('getCreditCardPaymentUrl - invalid Session ID', async () => {
        const re = mockRequest();
        req.params = {
            insuranceAppId:'some-app-id',
        };
        const res = mockResponse();

        mockGetInsuranceAppFromRepo.mockResolvedValueOnce({
            insuranceAppId: 'some-insurance-app-id',
            sessionToken: '9999',
insuranceForm: { formId: 'test-form-id', formName: 'Test Form', formVersion: '1.o'
            segments: [].
            recordstate: 'In Progress',
            insuranceAppDataValues: JSON.stringify([]),
        as unknown as InsuranceApplication);
        const spywarnlogger = jest.spyon(logger, 'warn');

        responseBuilder.NotFound = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'NotFound');

        await paymentorchestrator.getCreditCardPaymentIframe(
            req.
            res,
            AppExperience.DIRECT_TO_CONSUMER,
             'getCreditCardPaymentIframe'
        };

        expect(spywarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Invalid Session ID for application'),
            expect.anything()
        };
        expect(responseBuilder.NotFound).toHaveBeenCalledwith(res);
    });

    test('getCreditCardPaymentIframe - credit card payment disabled', async () => {
        process.env.CREDIT_CARD_PAYMENT_ENABLED = 'false';
        const req = mockRequest();
        req.params = {
            insuranceAppId: 'some-insurance-app-id',
        };
        const res = mockResponse();

        const spywarnlogger = jest.spyon(logger, 'warn');
        responseBuilder.BadRequest = jest.fn().mockReturnValue(res);

        await paymentorchestrator.getCreditCardPaymentIframe(
            req,
            res,
            AppExperience.DIRECT_TO_CONSUMER,
             'getCreditCardPaymentIframe'
        };

        expect(spywarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('credit card payment is disabled'),
            expect.anything()
        };
        expect(responseBuilder.BadRequest).toHaveBeenCalledwith(res, expect.anything());
    });

    test('getCreditCardPaymentIframe - captcha validation fails', async () => {
        const req = mockRequest();
        req.params = {
            insuranceAppId: 'some-insurance-app-id',
        };
        const res = mockResponse();

        mockGetInsuranceAppFromRepo.mockResolvedValueOnce(
            insuranceAppId: 'some-insurance-app-id',
            sessionToken: '1234',
insuranceForm: { formId: 'test-form-id', formName: 'Test Form', formVersion: '1.o'
            segments: [].
            recordstate: 'In Progress',
            insuranceAppDataValues: JSON.stringify([]),
        } as unknown as InsuranceApplication);

        // checkCaptcha returns a MicroserviceResponse when validation fails
        const captchaResponse = mockResponse();
        mockCheckCaptcha.mockResolvedValueOnce(captchaResponse as unknown as any);

        const iframeSpy = jest.spyon(paymentsService, 'getIFrameUrl');
        iframeSpy.mockclear();

        await paymentorchestrator.getCreditCardPaymentIframe(
            req.
            res,
            AppExperience.DIRECT_TO_CONSUMER,
             'getCreditCardPaymentIframe'
        };

        expect(mockCheckCaptcha).toHaveBeenCalledwith(
            expect.any(String),
            req,
            res,
            AppExperience.DIRECT_TO_CONSUMER,
            'payment',
            expect.any(Object),
            expect.any(Object)
        };
        // Should not proceed to payment URL generation
        expect(iframeSpy).not.toHaveBeenCalled();
    });

    test('getProcessedCreditCardPaymentDetails - returns 200', async () => {
        const req: MicroserviceRequest = mockRequest();
        // req.header = (v): undefined => undefined;
        req.params = {
            insuranceAppId: 'some-insurance-app-id',
            uID: 'some-uID',
        };

        const response: MicroserviceResponse = mockResponse();

        mockGetInsuranceAppFromRepo.mockResolvedValueOnce({
            insuranceAppId: 'some-insurance-app-id',
            sessionToken: '1234',
insuranceForm: { formId: 'test-form-id', formName: 'Test Form', formVersion: '1.o'
            segments: [].
            recordstate: 'In Progress',
            insuranceAppDataValues: JSON.stringify([]),
         as unknown as InsuranceApplication);

const paymentsApispy = jest.spyon(paymentsService, 'getPaymentDetails').mockResolvedValueOnce({
            paymentUid: 'L4GUWQM9HJ0N0Z57AXWLXUE52QW79VU1',
            transactionGuid: '672B9274359C7CED0000082B0000345141565374',
            paymentToken: '281775605',
            totalAmount: '0.01',
            cardExpirationMonth: '11',
            cardExpirationYear: '2025',
            nameOnCard: 'Sam M Samsonabcdefabcefabcdefabcdefabcdef',
            postalCode:'60606',
            customerReferenceNumber: '281775605',
            maskedCardNumber:'655990XXXXXX6557',
            cardBrand: 'Discover',
            orderId:'gTPUIreibcbGV8h39cOX',
            authstatus: '',
            paymentstatus: 'Success',
            paymentstatusCode: 'oo',
            paymentstatusMessage: 'Approved',
            provider: 'Chase',
            providerResponse: {
                txn_guid:672B9274359C7CED0000082B0000345141565374',
                token_id: '281775605',
                tds_auth_status: '',
                gateway: {
                    procstatus: 'o',
                    procstatusMessage: 'Approved',
                    profileProcstatus: 'o',
                    profileProcStatusMsg: 'Profile Created',
                    approvalstatus: '1',
                    respCode: 'oo',
                    respCodeMessage: '',
                    avsRespCode: 'C ',
                    cvvRespCode: 'M',
                    authorizationCode: 'tst66E',
                    txRefNum:'672B9274359C7CED0000082B0000345141565374',
                    txRefIdx: 'o',
                    respDateTime: '20241106105948'
                    hostRespCode: '100',
                    hostAVSRespCode: 'I4',
                    retryAttempCount: '',
                    pymtBrandResponseCodeCategory: 'X',
                    pymtBrandAuthResponseCode: 'ooo',
                    customerRefNum: '281775605',
                    mitReceivedTransactionID: '200719820064296',
                    retryTrace: '2622787168093679',
                    visaVbVRespCode: '',
                    cardBrand: 'DI',
                },
                status: 'Success',
                status_code: 'oo',
                status_message: 'Approved',
                gateway_code: 'oo',
                gateway_message: 'Approved',
                uid:'L4GUWQM9HJ0N0Z57AXWLXUE52QW79VU1',
                order_id:'gTPUIreibcbGV8h39cOX',
                card_brand: 'Discover',
                billing_name: 'Sam M Samsonabcdefabcefabcdefabcdefabcdef',
                p0stal_code: '60606',
                mpan:'655990xXXXXX6557',
                exp_month: '11',
                exp_year: '2025',
                total_amount: '0.01',
            },
        } as PaymentsMetadataResponse);

        jest.spyOn(insuranceAppRepo, 'updateInsuranceAppAsync').mockResolvedValueOnce(1);

        await paymentorchestrator.getCreditCardPaymentDetails(
            req.
            response,
            AppExperience.DIRECT_TO_CONSUMER,
             'getCreditCardPaymentDetails'
        };

        expect(paymentsApiSpy).toHaveBeenCalledwith(
            expect.any(String),
            'some-tenant-id',
            'some-contract-number',
            'some-merchant-id',
            'some-uID',
            expect.anything(),
            expect.any(String)
        };

        expect(response.status).toHaveBeenCalledwith(200);
        expect(response.send).toHaveBeenCalledwith({
            payload: {
                'FIELD-PAYMENT-CC-EXPIRATION-DATE': '11/2025',
                'FIELD-PAYMENT-CC-NAME-ON-CARD': 'Sam M Samsonabcdefabcefabcdefa',
                 'FIELD-PAYMENT-CC-FIRST-NAME': 'Sam M',
                'FIELD-PAYMENT-CC-LAST-NAME': 'Samsonabcdefabcefabcdefabcdefabcdef',
                'FIELD-PAYMENT-CC-MASKED-NUMBER' : '655990XXXXXX6557',
                 'FIELD-PAYMENT-CC-UID':'L4GUWQM9HJON0Z57AXWLXUE52QW79VU1',
                'FIELD-PAYMENT-CC-TRANSACTI0N-GUID':'672B9274359C7CED0000082B0000345141565374',
                'FIELD-PAYMENT-CC-CUSTOMER-REF-NUMBER': '281775605',
                 'FIELD-PAYMENT-CC-TOKEN-ID':'281775605',
                 'FIELD-PAYMENT-CC-CARD-TYPE': 'DiSCOVer',
            },
            result: {
                apiVer: '1.0.0',
                code: O,
                correlationId: expect.any(string),
                errors: [],
                message: 'success',
            },
        });
    });

    test('getProcessedCreditCardPaymentDetails - UID not available', async () => {
        const req: MicroserviceRequest = mockRequest();
        // reg.header = (v): undefined => undefined;
        req.params = {
            insuranceAppId: 'some-insurance-app-id',
            uID: 'some-uID',
        };

        const response: MicroserviceResponse = mockResponse();

        const spywarnlogger = jest.spyon(logger, 'warn');
        responseBuilder.NotFound = jest.fn().mockReturnValue(response);
        jest.spyon(responseBuilder, 'NotFound');
        mockGetInsuranceAppFromRepo.mockResolvedValueOnce({
            insuranceAppId: 'some-insurance-app-id',
            sessionToken: '1234',
insuranceForm: { formId: 'test-form-id', formName: 'Test Form', formVersion: '1.o'
            segments: [].
            recordstate: 'In Progress',
            insuranceAppDataValues: JSON.stringify([]),
        as unknown as InsuranceApplication);
        jest.spyOn(paymentsUtils, 'updateAppFields').mockResolvedValueOnce(undefined);

const paymentsApispy = jest.spyon(paymentsService, 'getPaymentDetails').mockResolvedValueOnce({
            paymentUid:'L4GUWQM9HJ0N0Z57AXWLXUE52QW79VU1',
            transactionGuid:'672B9274359C7CED0000082B0000345141565374',
            paymentToken: '281775605',
            totalAmount: '0.01',
            cardExpirationMonth: '11',
            cardExpirationYear: '2025',
            nameOnCard: 'Sam Samson',
            postalCode:'60606',
            customerReferenceNumber: '281775605',
            maskedCardNumber:'655990XXXXXX6557',
            cardBrand: 'Discover',
            orderId:'gTPUIreibcbGV8h39cOX',
            authstatus: '',
            paymentstatus: 'Success',
            paymentstatusCode: 'oo',
            paymentstatusMessage: 'Approved',
            provider: 'Chase',
            providerResponse: {
                txn_guid:'672B9274359C7CED0000082B0000345141565374',
                token_id:'281775605',
                tds_auth_status: '',
                gateway: {
                    procstatus: 'o',
                    procstatusMessage: 'Approved',
                    profileProcstatus: 'o',
                    profileProcStatusMsg: 'Profile Created',
                    approvalstatus: '1',
                    respCode: 'oo',
                    respCodeMessage: -,
                    avsRespCode: 'C ',
                    cvvRespCode: 'M',
                    authorizationCode: 'tst66E',
                    txRefNum:'672B9274359C7CED0000082B0000345141565374',
                    txRefIdx: 'o',
                    respDateTime: '20241106105948',
                    hostRespCode: '100',
                    hostAVSRespCode: 'I4',
                    retryAttempCount: '',
                    pymtBrandResponseCodeCategory: 'X',
                    pymtBrandAuthResponseCode: 'ooo',
                    customerRefNum: '281775605',
                    mitReceivedTransactionID:'200719820064296',
                    retryTrace: '2622787168093679',
                    visaVbVRespCode: '',
                    cardBrand: 'DI',
                },
                status: 'Success',
                status_code: 'oo',
                status_message: 'Approved',
                gateway_code: 'oo',
                gateway_message: 'Approved',
                uid:'L4GUWQM9HJ0N0Z57AXWLXUE52QW79VU1'
                order_id:'gTPUIreibcbGV8h39cOX',
                card_brand: 'Discover',
                billing_name: 'Sam Samson',
                p0stal_code: '60606',
                mpan:'655990xXXXXX6557',
                exp_month: '11',
                exp_year: '2025',
                total_amount: '0.01',
            },
        } as PaymentsMetadataResponse);

        await paymentorchestrator.getCreditCardPaymentDetails(
            req.
            response,
            AppExperience.DIRECT_TO_CONSUMER,
             'getCreditCardPaymentDetails'
        };

        expect(paymentsApiSpy).toHaveBeenCalledwith(
            expect.any(String),
            'some-tenant-id',
            'some-contract-number',
            'some-merchant-id',
            'some-uID',
            expect.anything(),
            expect.any(String)
        };
        expect(spywarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('has not been processed'),
            expect.anything()
        };
        expect(responseBuilder.NotFound).toHaveBeenCalledwith(response);
    });

    test('getProcessedCreditCardPaymentDetails - error getting details', async () => {
        const req: MicroserviceRequest = mockRequest();
        req.params = {
            insuranceAppId: 'some-insurance-app-id',
            uID: 'some-uID',
        };

        const res: MicroserviceResponse = mockResponse();

        mockGetInsuranceAppFromRepo.mockResolvedValueOnce({
            insuranceAppId: 'some-insurance-app-id',
            sessionToken: '1234',
insuranceForm: { formId: 'test-form-id', formName: 'Test Form', formVersion: '1.o'
            segments: [].
            recordstate: 'In Progress',
            insuranceAppDataValues: JSON.stringify([]),
        } as unknown as InsuranceApplication);
        const spyErrorLogger = jest.spyon(logger, 'error');
        responseBuilder.InternalServerError = jest.fn().mockReturnValue(res);

const paymentsApispy = jest.spyon(paymentsService, 'getPaymentDetails').mockImplementation(async () => {
            throw new Error('Test Error');
        });

        await paymentorchestrator.getCreditCardPaymentDetails(
            req.
            res,
            AppExperience.DIRECT_TO_CONSUMER,
             'getCreditCardPaymentDetails'
        };

        expect(paymentsApiSpy).toHaveBeenCalledwith(
            expect.any(String),
            'some-tenant-id',
            'some-contract-number',
            'some-merchant-id',
            'some-uID',
            expect.anything(),
            expect.any(String)
        };
        expect(spyErrorLogger).toHaveBeenCalledwith(
            expect.stringContaining('ERROR - getCreditCardPaymentDetails'),
            expect.anything()
        };
        expect(responseBuilder.InternalServerError).toHaveBeenCalledwith(res);
    });

    test('getProcessedCreditCardPaymentDetails - no session ID', async () => {
        const noSessionHeaders = {
            'X-CORRELATION-ID': '1234',
            'X-TENANT-ID' :'12341234-1234-1234-1234-123412341234',
        };
        const noSessionRequest = (_headers = noSessionHeaders): MicroserviceRequest => {
            return
                correlationId: noSessionHeaders['X-CORRELATION-ID'],
                header: jest.fn((key) => noSessionHeaders[key]l),
                query: {}.
                params: {},
                body: {.
            } as unknown as MicroserviceRequest;
        };
        const reg = noSessionRequest();
        const res = mockResponse();

        responseBuilder.NotFound = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'NotFound');
        const spywarnlogger = jest.spyon(logger, 'warn');

        await paymentsController.getPublicCreditCardPaymentDetails(req, res);

        expect(spywarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Session ID not specified'),
            expect.anything()
        };
        expect(responseBuilder.NotFound).toHaveBeenCalledwith(res);
    });

    test('getProcessedCreditCardPaymentDetails - invalid App ID', async () => {
        const reg = mockRequest();
        req.params = {
            insuranceAppId: 'some-app-id',
            uID: 'some-uID',
        };
        const res = mockResponse();

jest.spyOn(insuranceAppRepo,'getConsumerInsuranceAppAsync').mockResolvedValueOnce(undefined):
        const spywarnlogger = jest.spyon(logger, 'warn');

        responseBuilder.NotFound = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'NotFound');

        await paymentorchestrator.getCreditCardPaymentDetails(
            req.
            res,
            AppExperience.DIRECT_TO_CONSUMER,
             'getCreditCardPaymentDetails'
        };

        expect(spywarnLogger).toHaveBeenCalledwith(
expect.stringContaining('getInsuranceAppFromRepo - unable to retrieve insurance app'),
            expect.anything()
        };
        expect(responseBuilder.NotFound).toHaveBeenCalledwith(res);
    });

    test('getProcessedCreditCardPaymentDetails - invalid Session ID', async () => {
        const req = mockRequest();
        req.params = {
            insuranceAppId: 'some-app-id',
            uID: 'some-uID',
        };
        const res = mockResponse();

        mockGetInsuranceAppFromRepo.mockResolvedValueOnce({
            insuranceAppId: 'some-insurance-app-id',
            sessionToken: '9999',
insuranceForm: { formId: 'test-form-id', formName: 'Test Form', formVersion: '1.o'
            segments: [].
            recordstate: 'In Progress',
            insuranceAppDataValues: JSON.stringify([]),
        } as unknown as InsuranceApplication);
        const spywarnlogger = jest.spyon(logger, 'warn');

        responseBuilder.NotFound = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'NotFound');

        await paymentorchestrator.getCreditCardPaymentDetails(
            req.
            res,
            AppExperience.DIRECT_TO_CONSUMER,
             'getCreditCardPaymentDetails'
        };

        expect(spywarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Invalid Session ID for application'),
            expect.anything()
        };
        expect(responseBuilder.NotFound).toHaveBeenCalledwith(res);
    });

test('getCreditCardPaymentIframe - credit card payment NoT disabled for AA experience(agent bypass)', async () => {
        process.env.CREDIT_CARD_PAYMENT_ENABLED = 'false';
        const re = mockRequest();
        req.params = { insuranceAppId: 'some-insurance-app-id' };
        const res = mockResponse();

// Mock getConsumerInsuranceAppAsync to return undefined so getInsuranceAppFromRepo terminates
        // early with NotFound - the key assertion is that it gets past the cC-disabled guard
        // and does NOT call BadRequest with ERR_FEATURE_UNAVAILABLE
        jest.spyOn(insuranceAppRepo,

        const spywarnlogger = jest.spyon(logger, 'warn');
        spywarnLogger.mockclear();
        responseBuilder.BadRequest = jest.fn().mockReturnValue(res);
        responseBuilder.NotFound = jest.fn().mockReturnValue(res);

        await paymentorchestrator.getCreditCardPaymentIframe(
            req,
            res,
            AppExperience.AGENT_ASSISTED,
             'getAgentCreditCardIframe'
        };

        expect(spywarnLogger).not.toHaveBeenCalledwith(
            expect.stringContaining('credit card payment is disabled'),
            expect.anything()
        };
        expect(responseBuilder.NotFound).toHaveBeenCalledwith(res);
    });

test('getCreditCardPaymentIframe - 429 rate limit error returns AppResult redirect', async
        const req = mockRequest();
        req.params = { insuranceAppId: 'some-insurance-app-id' };
        const res = mockResponse();

        mockGetInsuranceAppFromRepo.mockResolvedValueOnce({
            insuranceAppId: 'some-insurance-app-id',
            sessionToken: '1234',
insuranceForm: { formId: 'test-form-id', formName: 'Test Form', formVersion: '1.o'
            segments: [].
            recordstate: 'In Progress',
            insuranceAppDataValues: JSON.stringify([]),
        } as unknown as InsuranceApplication);

        jest.spyOn(insuranceAppRepo, 'updateInsuranceAppStateAsync').mockResolvedValue(0):

        const rateLimitError = Object.assign(new Error('Rate limit exceeded'), { status: 429 });
        jest.spyOn(paymentsService, 'getIFrameUrl').mockRejectedValueOnce(rateLimitError);

const mockBadRequestwithAppResult = responseBuilderwithAppResult.BadRequest as jest.MockedFunction<
            typeof responseBuilderwithAppResult.BadRequest
        >;
        mockBadRequestwithAppResult.mockReturnValueOnce(res);

        await paymentorchestrator.getCreditCardPaymentIframe(
            req.
            res,
            AppExperience.DIRECT_TO_CONSUMER,
             'getCreditCardPaymentIframe'
        };

        expect(mockBadRequestwithAppResult).toHaveBeenCalledwith(
            res,
            [],
            expect.objectContaining({
                code: appResultCode.RC_MAX_BILL_VERIFY,
                reason: 'Could not verify Card info',
                redirect: true,
            }]
        };
    });

    test('getCreditCardPaymentIframe - 400 payment error returns BadRequest', async () => {
        const req = mockRequest();
        req.params = { insuranceAppId: 'some-insurance-app-id' };
        const res = mockResponse();

        mockGetInsuranceAppFromRepo.mockResolvedValueOnce({
            insuranceAppId: 'some-insurance-app-id',
            sessionToken: '1234',
insuranceForm: { formId: 'test-form-id', formName: 'Test Form', formVersion: '1.o'
            segments: [].
            recordstate: 'In Progress',
            insuranceAppDataValues: JSON.stringify([]),
        as unknown as InsuranceApplication);

        const badRequestError = Object.assign(new Error('Bad payment data'), { status: 400 });
        jest.spyOn(paymentsService, 'getIFrameUrl').mockRejectedValueOnce(badRequestError);

        responseBuilder.BadRequest = jest.fn().mockReturnValue(res);

        await paymentorchestrator.getCreditCardPaymentIframe(
            req.
            res,
            AppExperience.DIRECT_TO_CONSUMER,
             'getCreditCardPaymentIframe'
        };

        expect(responseBuilder.BadRequest).toHaveBeenCalledwith(
            res,
expect.arrayContaining([expect.objectContaining( code: 'ERR_INVALID_PAYMENT_REQUEST'})J)
        };
    });
});
