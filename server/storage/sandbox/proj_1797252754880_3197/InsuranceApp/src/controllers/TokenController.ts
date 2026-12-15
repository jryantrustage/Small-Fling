import { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { tokenService } from '../services/TokenService.js';

class TokenController {
public static async refreshAccessToken(req: MicroserviceRequest, res: MicroserviceResponse): Promise<void> {
        const refreshToken = req.body.refreshToken as string;
        const correlationId = req.headers['x-correlation-id'] as string;

        const newTokens = await tokenService.refreshAccessToken(correlationId, refreshToken);

        res.status(200).send({
            ficusAccessToken: newTokens.accessToken,
            ficusRefreshToken: newTokens.refreshToken,
            expiresAt: tokenService.getTokenExpirationTime(newTokens.accessToken),
        });
    }
}

export const tokenController = TokenController;
