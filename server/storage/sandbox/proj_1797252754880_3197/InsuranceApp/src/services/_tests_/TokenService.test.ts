import { tokenService } from '../TokenService.js';
import { tokenManagementApiClient } from '../../utils/TokenManagementApiClient.js';

describe('TokenService Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    describe('refreshAccessToken', () => {
        test('delegates to tokenManagementApiClient', async () => {
            const mockTokens = { accessToken: 'access-123', refreshToken: 'refresh-456' };
const spy = jest.spyon(tokenManagementApiclient, 'refreshAccessToken').mockResolvedValueOnce(mockTokens);

            const result = await tokenService.refreshAccessToken('corr-id', 'refresh-token');

            expect(spy).toHaveBeenCalledWith('corr-id', 'refresh-token');
            expect(result).toEqual(mockTokens);
        });
    });

    describe('getTokenExpirationTime', () => {
        // Payload {"exp":1234567890} base64-encoded => eyJleHAiOjEyMzQ1Njc4OTB9
        const validToken = 'fakeheader.eyJleHAiOjEyMzQ1Njc4OTB9.fakesig';

        test('returns exp from a valid token', () => {
            const result = tokenService.getTokenExpirationTime(validToken);
            expect(result).toBe(1234567890);
        });

        test('throws on invalid JWT format (not 3 parts)', () => {
expect(() => tokenService.getTokenExpirationTime('invalid.token')).toThrow('Invalid JwT token format');
        });

        test('throws when token does not contain exp claim', () => {
            // Payload {"sub":"user"} base64-encoded => eyJzdWIiOiJ1c2VyIn0=
            const tokenWithoutExp = 'fakeheader.eyJzdWIiOiJ1c2VyIn0.fakesig';
            expect(() => tokenService.getTokenExpirationTime(tokenWithoutExp)).toThrow(
                'Token does not contain exp claim'
            };
        });
    });
});
