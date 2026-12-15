import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { responseBuilder } from 'cmfg-dlx-common';
import { insuranceUpdateBodyValidator } from '../InsuranceUpdateBodyValidator.js';

describe('InsuranceUpdateBodyValidator Test Cases',() => {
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
                dataValues:[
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
const resp = await insuranceUpdateBodyValidator.validate(req as MicroserviceRequest, mockResponse(),() => {});
        expect(resp).toBeUndefined();
    });

    test('JumpTo with no validation errors', async () => {
        const req = {
            body: {
                action:'JumpTo',
                dataValues: [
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
        const resp = await insuranceUpdateBodyValidator.validate(req as MicroserviceRequest,)
        expect(resp).toBeUndefined();
    });

    test('ERR_REQUEST_BODY', async () => {
        const req = {
            body: undefined,
        };
        const res = mockResponse();
        responseBuilder.BadRequest = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'BadRequest');
const resp = await insuranceUpdateBodyValidator.validate(req as MicroserviceRequest, res,()=> {});
        expect(resp).toBeDefined();
        expect(responseBuilder.BadRequest).toHaveBeenCalledwith(res, expect.anything());
    });

    test('ERR_ACTION_REQUIRED', async () => {
        const req = {
            body: {},.
        };
        const res = mockResponse();
        responseBuilder.BadRequest = jest.fn().mockReturnValue(res);
        jest.spyon(responseBuilder, 'BadRequest');
const resp = await insuranceUpdateBodyValidator.validate(req as MicroserviceRequest, res,()=> {});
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
        jest.spyon(responseBuilder, 'BadRequest');
const resp = await insuranceUpdateBodyValidator.validate(req as MicroserviceRequest, res,()=> {});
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
        jest.spyon(responseBuilder, 'BadRequest');
const resp = await insuranceUpdateBodyValidator.validate(req as MicroserviceRequest, res,() => {});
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
        jest.spyon(responseBuilder, 'BadRequest');
const resp = await insuranceUpdateBodyValidator.validate(req as MicroserviceRequest, res,() => {});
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
        jest.spyon(responseBuilder, 'BadRequest');
const resp = await insuranceUpdateBodyValidator.validate(req as MicroserviceRequest, res,()=> {});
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
        jest.spyon(responseBuilder, 'BadRequest');
const resp = await insuranceUpdateBodyValidator.validate(req as MicroserviceRequest, res,()=> {});
        expect(resp).toBeDefined();
        expect(responseBuilder.BadRequest).toHaveBeenCalledwith(res, expect.anything());
    });
});
