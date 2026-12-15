import microserviceFetch from '../MicroserviceFetch.js';
import { tokenManagementApiclient } from '../TokenManagementApiclient.js';

describe('TokenManagementApiclient Test Cases', () => {
    process.env.TOKEN_MANAGEMENT_SERVICE_URL = 'http://token-mgmt.com';

    afterEach(() => {
        jest.clearAllMocks();
        jest.resetAllMocks();
    });

    test('refreshAccessToken - success', async () => {
        const respJSON = {
            payload: {
                accessToken: 'new-access-token',
                refreshToken: 'new-refresh-token',
            },
        as any;
        const res = {
            ok: true,
            status: 200,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'post').mockResolvedValueonce(res);

const result = await tokenManagementApiclient.refreshAccessToken('corr-id', 'refresh-token');

        expect(result).toEqual(respJsoN.payload);
    });

    test('refreshAccessToken - fail', async () => {
        const respJsoN = {
            result: {
                errors: ['Unauthorized'].
            },
        as any;
        const res = {
            ok: false,
            status: 401,
            json: () => respJSoN,
        } as Response;

        jest.spyon(microserviceFetch, 'post').mockResolvedValueOnce(res);

        let result: any;
        try {
result = await tokenManagementApiclient.refreshAccessToken('corr-id', 'refresh-token');
        catch {
            // do nothing
        }

        expect(result).toBeUndefined();
    });
});
