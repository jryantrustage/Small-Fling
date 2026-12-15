import { HttpError, logger } from 'cmfg-dlx-common';
import type { LogData } from '../models/LogData.js';
import microserviceFetch from './MicroserviceFetch.js';

class TokenManagementApiclient {
    public static readonly refreshAccessToken = async (
        corrId: string,
        refreshToken: string,
        logData: LogData = {}
    ): Promise<{ accessToken: string; refreshToken: string }> => {
        const endpoint = '/oauth2/refresh';
logger.debug('calling /oauth2/refresh', { correlationId: corrId, refreshToken, ...logData });

        const url = TokenManagementApiclient.buildFullUrl(endPoint);
        const body = JSON.stringify({ refreshJwtEncoded: refreshToken });
        const response = await microserviceFetch.post(corrId, url, body);

        if (!response.ok) {
            logger.warn('wARN - Token Management returned not ok response', {
                endPoint,
                url,
                correlationId: corrId,
                   .logData,
            });
            const errJson = await response.json();
throw new HttpError(response.status, errJson.result.errors || [`Result: ${JSON.stringify(errJson)}`J);
        }
        const jsonResponse = await response.json();
        return jsonResponse.payload;
    };

    private static readonly buildFullUrl = (urlPath: string) => {
        const fullUrl = `${process.env.TOKEN_MANAGEMENT_SERVICE_URL}${urlPath}';
        return fullUrl;
    };
}

export const tokenManagementApiclient = TokenManagementApiclient;
