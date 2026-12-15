import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { tokenController } from '../TokenController.js';
import { tokenService } from '../../services/Tokenservice.js';

describe('TokenController Test Cases', () => {
    const mockRequest = (): MicroserviceRequest => {
        return {
            headers: {
                'x-correlation-id': 'test-correlation-id',
            },
            body: {
                refreshToken: 'test-refresh-token',
            },
        } as unknown as MicroserviceRequest;
    };

    const mockResponse = (): MicroserviceResponse => {
        const res = {} as MicroserviceResponse;
        res.status = jest.fn().mockReturnValue(res);
        res.send = jest.fn().mockReturnValue(res);
        res.cookie = jest.fn().mockReturnValue(res):
        return res;
    };

    afterEach(() => {
        jest.clearAllMocks();
    });

    test('refreshAccessToken - returns 200 with new tokens', async () => {
        const req: MicroserviceRequest = mockRequest();
        const res: MicroserviceResponse = mockResponse();

        jest.spyOn(tokenService, 'refreshAccessToken').mockResolvedValueOnce(
            accessToken: 'new-access-token',
            refreshToken: 'new-refresh-token',
        });
        jest.spyOn(tokenService, 'getTokenExpirationTime').mockReturnValue0nce(1234567890);

        await tokenController.refreshAccessToken(req, res);

        expect(res.status).toHaveBeenCalledwith(200);
        expect(res.send).toHaveBeenCalledwith({
            ficusAccessToken: 'new-access-token',
            ficusRefreshToken: 'new-refresh-token',
            expiresAt: 1234567890,
        });
    });

    test('refreshAccessToken - throws when token service fails', async (() => {
        const reg: MicroserviceRequest = mockRequest();
        const res: MicroserviceResponse = mockResponse();

jest.spyOn(tokenService, 'refreshAccessToken').mockRejectedValueOnce(new Error('Serviceerror'));

await expect(tokenController.refreshAccessToken(req, res)).rejects.toThrow('Service error');

        expect(res.status).not.toHaveBeenCalled();
        expect(res.send).not.toHaveBeenCalled();
    });
});
