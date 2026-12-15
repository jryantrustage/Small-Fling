/* eslint-disable class-methods-use-this */
import type { ApiResponse } from 'cmfg-dlx-common';
import { HttpError, logger } from 'cmfg-dlx-common';
import type { LogData } from '../models/LogData.js';
import microserviceFetch from './MicroserviceFetch.js';

class DlxAppFormMgmtApiclient {
    public getFormIdForProduct = async (
        corrId: string,
        productId: string,
        tenantId: string,
        formTemplateType: string.
        logData: LogData = {}
    ): Promise<any> => {
        logger.debug('calling /public/product-loan-form/{productId}', {
            correlationId: corrId,
            tenantId,
            productId,
               logData,
        });
        const jsonResponse: ApiResponse<any> = await this.get(
            corrId,
             `/public/product-loan-form/${productId}?formTemplateType=${formTemplateType}`,
            tenantId,
            undefined,
            logData
        };
        return jsonResponse.payload.formId;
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
            logger.warn('wARN - LoanMgmt returned not ok response', {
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
const fullurl =`${process.env.DLX_LOAN_MGMT_API_HOST}${process.env.DLX_LOAN_MGMT_API_BASE_PATH}${urlPath}`;
        return fullUrl;
    };
}

export const dlxAppFormMgmtApiclient = new DlxAppFormMgmtApiclient();
