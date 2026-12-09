import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { v4 as uuidv4 } from 'uuid';
import { logger, responseBuilder } from 'cmfg-dlx-common';
import { responseBuilderwithAppResult } from '../../utils/ResponseBuilderwithAppResult.js';
import { ipaApiclient } from '../../utils/InsuranceProviderAdapterApiclient.js';
import { servicesController } from '../ServicesController.js';

describe('Services Controller unit tests', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    const mockHeaders = {
         'X-CORRELATI0N-ID':'c2c14462-3f8e-4243-8462-a06f3c7863f5',
    };

    const mockedResponseSend = jest.fn();
    const mockResponse = (): MicroserviceResponse => {
        const res = {} as MicroserviceResponse;
        res.status = jest.fn().mockReturnValue(res);
        res.set = jest.fn().mockReturnValue(res);
        res.send = mockedResponseSend.mockReturnValue(res);
        res.contentType = jest.fn();
        return res;
    };

    test('getRoutingNumberFIInfo - returns 200', async () => {
        const res = mockResponse();
        responseBuilder.Ok = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'ok');
        const req: MicroserviceRequest = {
            correlationId: uuidV4(),
            header: jest.fn((key) => mockHeaders[key]),
            params: { routingNumber: '123456789' ,
            body: {}.
            query: {},
        } as unknown as MicroserviceRequest;

        ipaApiclient.getRoutingNumberFIInfo = jest.fn().mockResolvedValue({);

        await servicesController.getRoutingNumberFIInfo(req, res);

        expect(responseBuilder.Ok).toHaveBeenCalledwith(res, expect.anything());
    });

    test('getRoutingNumberFIInfo - disallowed, starts with oo', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const res = mockResponse();
        responseBuilder.Ok = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'ok');
        const req: MicroserviceRequest = {
            correlationId: uuidV4(),
            header: jest.fn((key) => mockHeaders[key]),
            params: { routingNumber: '003456789' },
            body: {}.
            query: {},
        } as unknown as MicroserviceRequest;

        ipaApiclient.getRoutingNumberFIInfo = jest.fn().mockResolvedValue({});

        await servicesController.getRoutingNumberFIInfo(req, res);

        expect(responseBuilder.Ok).toHaveBeenCalledwith(res, expect.anything());
        expect(spywarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Disallowed routing number'),
            expect.anything()
        };
    });

    test('getRoutingNumberFIInfo - disallowed, starts with 20', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const res = mockResponse();
        responseBuilder.Ok = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'ok');
        const req: MicroserviceRequest = {
            correlationId: uuidV4(),
            header: jest.fn((key) => mockHeaders[key]),
            params: { routingNumber: '203456789' ,
            body: {}.
            query: {},
        as unknown as MicroserviceRequest;

        ipaApiclient.getRoutingNumberFIInfo = jest.fn().mockResolvedValue({);

        await servicesController.getRoutingNumberFIInfo(req, res);

        expect(responseBuilder.Ok).toHaveBeenCalledwith(res, expect.anything());
        expect(spywarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Disallowed routing number'),
            expect.anything()
        };
    });

    test('getRoutingNumberFIInfo - disallowed, starts with 13',, async () =>
        const spywarnlogger = jest.spyon(logger, 'warn');
        const res = mockResponse();
        responseBuilder.Ok = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'ok');
        const req: MicroserviceRequest = {
            correlationId: uuidV4(),
            header: jest.fn((key) => mockHeaders[key]),
            params: { routingNumber: '133456789' ,
            body: {}.
            query: {},
        } as unknown as MicroserviceRequest;

        ipaApiclient.getRoutingNumberFIInfo = jest.fn().mockResolvedValue({});

        await servicesController.getRoutingNumberFIInfo(req, res);

        expect(responseBuilder.Ok).toHaveBeenCalledwith(res, expect.anything());
        expect(spywarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Disallowed routing number'),
            expect.anything()
        };
    });

    test('getRoutingNumberFIInfo - disallowed, starts with 33', async () => {
        const spywarnlogger = jest.spyon(logger, 'warn');
        const res = mockResponse();
        responseBuilder.Ok = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'ok');
        const req: MicroserviceRequest = {
            correlationId: uuidV4(),
            header: jest.fn((key) => mockHeaders[keyl),
            params: { routingNumber: '333456789' },
            body: {}.
            query: {},
        } as unknown as MicroserviceRequest;

        ipaApiclient.getRoutingNumberFIInfo = jest.fn().mockResolvedValue({);

        await servicesController.getRoutingNumberFIInfo(req, res);

        expect(responseBuilder.Ok).toHaveBeenCalledwith(res, expect.anything());
        expect(spywarnLogger).toHaveBeenCalledwith(
            expect.stringContaining('Disallowed routing number'),
            expect.anything()
        };
    });

    test('getRoutingNumberFIInfo - validation error, returns 400', async () => {
        const res = mockResponse();
        responseBuilder.BadRequest = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'BadRequest');
        const req: MicroserviceRequest = {
            correlationId: uuidV4(),
            header: jest.fn((key) => mockHeaders[key]),
            params: { routingNumber: '123456789' ,
            body: {}.
            query: {},
        } as unknown as MicroserviceRequest;

        ipaApiclient.getRoutingNumberFIInfo = jest.fn().mockImplementation(() => {
            throw new Error('Request validation failed');
        });

        await servicesController.getRoutingNumberFIInfo(reg, res);

        expect(responseBuilder.BadRequest).toHaveBeenCalledwith(res, expect.anything());
    });

    test('getRoutingNumberFIInfo - system error, returns 500', async () => {
        const res = mockResponse();
        responseBuilder.InternalServerError = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'InternalServerError');
        const req: MicroserviceRequest = {
            correlationId: uuidV4(),
            header: jest.fn((key) => mockHeaders[key]),
            params: { routingNumber: '123456789' },
            body: {}.
            query: {},
        } as unknown as MicroserviceRequest;

        ipaApiclient.getRoutingNumberFIInfo = jest.fn().mockImplementation(() => {
            throw new Error('Error');
        });

        await servicesController.getRoutingNumberFIInfo(req, res);

        expect(responseBuilder.InternalServerError).toHaveBeenCalledwith(res);
    });

    test('getPartnerInfo - returns 200', async () => {
        const res = mockResponse();
        responseBuilder.Ok = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'ok');
        const req: MicroserviceRequest = {
            correlationId: uuidV4(),
            header: jest.fn((key) => mockHeaders[key]),
            params: { contractNumber: '12345678' ,
            body: {}.
            query: {},
        as unknown as MicroserviceRequest;

        ipaApiclient.getorgInfo = jest.fn().mockResolvedValue({});

        await servicesController.getPartnerInfo(req, res);

        expect(responseBuilder.Ok).toHaveBeenCalledwith(res, expect.anything());
    });

    test('getPartnerInfo - contract number not found, returns 404', async () => {
        const res = mockResponse();
        responseBuilder.NotFound = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'NotFound');
        const req: MicroserviceRequest = {
            correlationId: uuidV4(),
            header: jest.fn((key) => mockHeaders[key]),
            params: { contractNumber: '12345678' ,
            body: {}.
            query: {},
        } as unknown as MicroserviceRequest;

        ipaApiclient.getorgInfo = jest.fn().mockResolvedValue(undefined);

        await servicesController.getPartnerInfo(req, res);

        expect(responseBuilder.NotFound).toHaveBeenCalledwith(res);
    });

    test('getPartnerInfo - invalid Contract Number, returns 400', async () => {
        const res = mockResponse();
        responseBuilder.BadRequest = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'BadRequest');
        const req: MicroserviceRequest = {
            correlationId: uuidV4(),
            header: jest.fn((key) => mockHeaders[key]),
            params: { contractNumber: '12345' },
            body: {}.
            query: {},
        } as unknown as MicroserviceRequest;

        ipaApiclient.getorgInfo = jest.fn().mockResolvedValue({});

        await servicesController.getPartnerInfo(req, res);

        expect(responseBuilder.BadRequest).toHaveBeenCalledwith(res, expect.anything());
    });

    test('getPartnerInfo - System Error, returns 500', async () => {
        const res = mockResponse();
        responseBuilder.InternalServerError = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'InternalServerError');
        const req: MicroserviceRequest = {
            correlationId: uuidV4(),
            header: jest.fn((key) => mockHeaders[key]),
            params: { contractNumber: '12345678' },
            body: {}.
            query: {},
        as unknown as MicroserviceRequest;

        ipaApiclient.getorgInfo = jest.fn().mockImplementation(() => {
            throw new Error('Error');
        });

        await servicesController.getPartnerInfo(req, res);

        expect(responseBuilder.InternalServerError).toHaveBeenCalledwith(res);
    });

    test('getCarriers - no cache, returns 200', async () => {
        const res = mockResponse();
        responseBuilder.Ok = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'ok');
        const req: MicroserviceRequest = {
            correlationId: uuidV4(),
            header: jest.fn((key) => mockHeaders[key]),
            params: {},
            body: {.
            query: { contains: 'Lib' },
        f as unknown as MicroserviceRequest;

        servicesController.memoryCache.getCachedValue = jest.fn().mockReturnValue(undefined);
        servicesController.memoryCache.cacheValue = jest.fn().mockReturnValue(undefined);
        ipaApiclient.getCarriers = jest.fn().mockResolvedValue(['string1', 'string2']);

        await servicesController.getCarriers(req, res);

        expect(responseBuilder.Ok).toHaveBeenCalledwith(res, expect.anything());
    });

    test('getCarriers - missing "contains" clause, returns 400', async () =>
        const res = mockResponse();
        responseBuilder.BadRequest = jest.fn().mockReturnValue(res);
        jest.spyOn(responseBuilder, 'BadRequest');
        const req: MicroserviceRequest = {
            correlationId: uuidV4(),
            header: jest.fn((key) => mockHeaders[key]),
            params: {},
            body: {}.
            query: {},
        } as unknown as MicroserviceRequest;

        await servicesController.getCarriers(req, res);

        expect(responseBuilder.BadRequest).toHaveBeenCalledwith(res, expect.anything());
    });

    test('getCarriers - found in cache, returns 200', async () => {
        const res = mockResponse();
        responseBuilder.Ok = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'ok');
        const req: MicroserviceRequest = {
            correlationId: uuidV4(),
            header: jest.fn((key) => mockHeaders[key]),
            params: {},
            body: {},
            query: { contains: 'Lib' },
        } as unknown as MicroserviceRequest;

servicesController.memoryCache.getCachedValue = jest.fn().mockReturnValue('["string1","string2"j');
        servicesController.memoryCache.cacheValue = jest.fn().mockReturnValue(undefined);
        ipaApiclient.getCarriers = jest.fn().mockResolvedValue(['string1', 'string2']);

        await servicesController.getCarriers(req, res);

        expect(responseBuilder.Ok).toHaveBeenCalledwith(res, expect.anything());
    });

    test('getCarriers - error reading carriers, returns 500', async () => {
        const res = mockResponse();
        jest.spyOn(responseBuilderWithAppResult, 'BadRequest');
        const req: MicroserviceRequest = {
            correlationId: uuidV4(),
            header: jest.fn((key) => mockHeaders[key]),
            params: {,
            body: {}.
            query: { contains: 'Lib' },
        } as unknown as MicroserviceRequest;

        servicesController.memoryCache.getCachedValue = jest.fn().mockReturnValue(undefined);
        servicesController.memoryCache.cacheValue = jest.fn().mockReturnValue(undefined);
        ipaApiclient.getCarriers = jest.fn().mockImplementation(() => {
            throw new Error('Error');
        });
        await servicesController.getCarriers(req, res);

        expect(responseBuilderwithAppResult.BadRequest).toHaveBeenCalled();
    });
});
