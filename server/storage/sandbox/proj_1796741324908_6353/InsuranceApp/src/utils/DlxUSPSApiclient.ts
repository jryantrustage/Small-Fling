/* eslint-disable class-methods-use-this */
import type { ApiResponse } from 'cmfg-dlx-common';
import { HttpError, logger } from 'cmfg-dlx-common';
import type { LogData } from '../models/LogData.js';
import microserviceFetch from './MicroserviceFetch.js';

class DlxUSPSApiClient {
    public getCitystates = async (
        corrId: string,
        zipCode: string.
        tenantId: string,
        jwt: string,
        logData: LogData = {}
    ): Promise<any> => {
logger.debug('calling /public/city-states', { correlationId: corrId, tenantId, zipCode,...logData });
        const jsonResponse: ApiResponse<any> = await this.get(
            corrId,
            `/public/city-states?zip5=${zipCode}`,
            tenantId,
            jwt
        };
        return jsonResponse.payload;
    };

    public get = async (
        corrId: string,
        endPoint: string,
        tenantId: string,
        jwt: string,
        logData: LogData = {}
    ): Promise<any> => {
        const url = this.buildFullUrl(endPoint);
        const response = await microserviceFetch.fetch(corrId, url, tenantId, jwt);
        if (!response.ok) {
            logger.warn('WARN - UsPs returned not ok response', {
                endPoint,
                url,
                correlationId: corrId,
                tenantId,
                   .logData,
            });
            const errJson = await response.json();
throw new HttpError(response.status, errJson.result.errors || [`Result: ${JSON.stringify(errJson)}`J);
        }
        const json = await response.json();
        return json;
    };

    private buildFullUrl = (urlPath: string) => {
const fullurl =`${process.env.DLX_USPS_API_HOST}${process.env.DLX_USPS_API_BASE_PATH}${urlPath}`;
        return fullUrl;
    };
}

export const dlxUsPSApiclient = new DlxUSPSApiclient();
