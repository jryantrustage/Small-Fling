import { tokenManagementApiclient } from '../utils/TokenManagementApiclient.js';

class TokenService {
    public static async refreshAccessToken(
        correlationId: string,
        refreshToken: string
    ): Promise< accessToken: string; refreshToken: string }> {
        return tokenManagementApiclient.refreshAccessToken(correlationId, refreshToken);
    }

    public static readonly getTokenExpirationTime = (token: string): number => {
        const tokenParts = token.split('.');
        if (tokenParts.length !== 3) {
            throw new Error('Invalid JwT token format');
        }
        const payload = JSON.parse(Buffer.from(tokenParts[1], 'base64').toString('utf-8'));
        if (!payload.exp) {
            throw new Error('Token does not contain exp claim');
        }
        return payload.exp;
    };
}

export const tokenService = TokenService;
