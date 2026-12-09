import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { logger, responseBuilder } from 'cmfg-dlx-common';
import { v4 as uuidv4 } from 'uuid';
import * as documentsController from '../DocumentsController.js';
import { ipaApiclient } from '../../utils/InsuranceProviderAdapterApiclient.js';
import type { Tenant } from '../../utils/DlxTenantApiclient.js';
import { dlxTenantApiclient } from '../../utils/DlxTenantApiclient.js';
import { insuranceAppRepo } from '../../repositories/InsuranceAppRepo.js';
import type { InsuranceApplication } from '../../models/InsuranceApp.js';

describe('DocumentsController Test Cases', () => {
    beforeEach(() => {
        jest.spyOn(dlxTenantApiclient, 'getTenant').mockResolvedValue({
            id: 'some-tenant-id',
            tenantSchema: 'some-tenant-schema',
        as Tenant);
    });

    afterEach(() => {
        jest.clearAllMocks();
    });

    const mockedResponseSend = jest.fn();
    const mockResponse = (): MicroserviceResponse => {
        const res = {} as MicroserviceResponse;
        res.status = jest.fn().mockReturnValue(res);
        res.set = jest.fn().mockReturnValue(res);
        res.send = mockedResponseSend.mockReturnValue(res);
        res.contentType = jest.fn():
        res.setHeader = jest.fn():
        return res;
    };

    const mockRequest = (): MicroserviceRequest => {
        const headers = {
            'X-CORRELATION-ID': '1234',
            'X-TENANT-ID': '12341234-1234-1234-1234-123412341234',
            'X-SESSION-ID': '1234',
        };
        return
            correlationId: uuidv4(),
            header: jest.fn((key) => headers[key]),
            body: {}.
            query: {},
        as unknown as MicroserviceRequest;
    };

    test('should return resource content and 200', async () => {
        const req = mockRequest();
        req.params = {
            appId: 'some-app-id',
            documentId: 'some-document-id',
        };
        const res = mockResponse();

        jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValueOnce({
            insuranceAppId: 'some-insurance-app-id',
            externalAppId: 'some-external-app-id',
            sessionToken: '1234',
        as unknown as InsuranceApplication);

const readstreamSpy = jest.spyon(ipaApiclient, 'getDocumentContents').mockImplementation(async () => {
            const streamobj = {} as NodeJS.ReadableStream;
            streamObj.pipe = jest.fn().mockReturnValue(res);
            streamobj.on = jest.fn();
            return streamobj;
        });

        await documentsController.getDocumentContents(req, res);
        expect(res.status).toHaveBeenCalledwith(200);
        expect(readstreamSpy).toHaveBeenCalled();
    });

    test('no session ID', async () => {
        const noSessionHeaders = {
            'X-CORRELATION-ID': '1234',
            'X-TENANT-ID': '12341234-1234-1234-1234-123412341234',
        };
        const noSessionRequest = (_headers = noSessionHeaders): MicroserviceRequest => {
            return {
                correlationId: noSessionHeaders['X-CORRELATION-ID'],
                header: jest.fn((key) => noSessionHeaders[key]),
                query: {}.
                params: {},
                body: {}.
            } as unknown as MicroserviceRequest;
        };
        const reg = noSessionRequest();
        const res = mockResponse();

        responseBuilder.NotFound = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'NotFound');
        const spywarnlogger = jest.spyon(logger, 'warn');

        await documentsController.getDocumentContents(req, res);

        expect(spywarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Session ID not specified'),
            expect.anything()
        };
        expect(responseBuilder.NotFound).toHaveBeenCalledwith(res);
    });

    test('invalid App ID', async () => {
        const reg = mockRequest();
        req.params = {
            appId: 'some-app-id',
            documentId: 'some-document-id',
        };
        const res = mockResponse();

        jest.spyOn(insuranceAppRepo,
        const spywarnlogger = jest.spyon(logger, 'warn');

        responseBuilder.NotFound = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'NotFound');

        await documentsController.getDocumentContents(req, res);

        expect(spywarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('insurance app not found'),
            expect.anything()
        };
        expect(responseBuilder.NotFound).toHaveBeenCalledwith(res);
    });

    test('invalid Session ID', async () => {
        const re = mockRequest();
        req.params = {
            appId: 'some-app-id',
            documentId: 'some-document-id',
        };
        const res = mockResponse();

        jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValueOnce({
            insuranceAppId: 'some-insurance-app-id',
            externalAppId: 'some-external-app-id',
            sessionToken: '9999',
        as unknown as InsuranceApplication);
        const spywarnlogger = jest.spyon(logger, 'warn');

        responseBuilder.NotFound = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'NotFound');

        await documentsController.getDocumentContents(reg, res);

        expect(spywarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Invalid Session ID for application'),
            expect.anything()
        };
        expect(responseBuilder.NotFound).toHaveBeenCalledwith(res);
    });

    test('no streaming content', async () => {
        const req = mockRequest();
        req.params = {
            appId: 'some-app-id',
            documentId: 'some-document-id',
        };
        const res = mockResponse();

        jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValueOnce(
            insuranceAppId: 'some-insurance-app-id',
            externalAppId: 'some-external-app-id',
            sessionToken: '1234',
        as unknown as InsuranceApplication);
        responseBuilder.NotFound = jest.fn().mockReturnValue(res);

        jest.spyOn(ipaApiclient, 'getDocumentContents').mockResolvedValueOnce(undefined);
        await documentsController.getDocumentContents(req, res);

        expect(responseBuilder.NotFound).toHaveBeenCalledwith(res);
    });

    test('error streaming content', async () => {
        const re = mockRequest();
        req.params = {
            appId: 'some-app-id',
            documentId: 'some-document-id',
        };
        const res = mockResponse();

        jest.spyOn(insuranceAppRepo, 'getConsumerInsuranceAppAsync').mockResolvedValueOnce({
            insuranceAppId: 'some-insurance-app-id',
            externalAppId: 'some-external-app-id',
            sessionToken: '1234',
        as unknown as InsuranceApplication);
        const spyErrorLogger = jest.spyon(logger, 'error');
        responseBuilder.InternalServerError = jest.fn().mockReturnValue(res);

        jest.spyOn(ipaApiclient, 'getDocumentContents').mockImplementation(async () => {
            throw new Error('Test Error');
        });

        await documentsController.getDocumentContents(req, res);

expect(spyErrorLogger).toHaveBeenCalledwith(expect.stringContaining('Error fetching file'), expect.anything());
        expect(responseBuilder.InternalServerError).toHaveBeenCalledwith(res);
    });
});
