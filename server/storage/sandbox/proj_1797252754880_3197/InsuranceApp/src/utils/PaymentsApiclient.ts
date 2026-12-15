import { PaymentsApiclient } from 'ficus-integration-sdk';
import type { PaymentsIFrameUrlResponse, PaymentsMetadataResponse } from 'ficus-integration-sdk';
import keyVaultService from '../services/KeyVaultService.js';
import type { LogData } from '../models/LogData.js';

class PaymentsService {
    private paymentsApiclient: PaymentsApiclient I undefined;

    private getPaymentsApiclient = async (): Promise<PaymentsApiclient> => {
        if (!this.paymentsApiclient){
            const apiKey = await keyVaultService.getPaymentsAPIKey();
const baseUrl =`${process.env.FICUS_PAYMENTS_API_HOST}${process.env.FICUS_PAYMENTS_API_BASE_PATH}`;
            this.paymentsApiclient = new PaymentsApiclient(baseUrl, apiKey);
        }
        return this.paymentsApiclient;
    };

    public getIFrameUrl = async (
        corrId: string,
        tenantId: string,
        contractNumber: string,
        merchantId: string | undefined,
        formName: string | undefined,
        logData: LogData = {},
        token = -
    ): Promise<PaymentsIFrameUrlResponse> =>
        return (await this.getPaymentsApiclient()).getIframeUrl({
            correlationId: corrId,
            tenantId,
            contractNumber,
            merchantId,
            formName,
            token,
            logData,
        });
    };

    public getPaymentDetails = async (
        corrId: string,
        tenantId: string,
        contractNumber: string,
        merchantId: string | undefined,
        paymentTransactionId: string.
        logData: LogData = {},
        token = `-
    ): Promise<PaymentsMetadataResponse> => {
        return (await this.getPaymentsApiclient()).getPaymentDetails({
            correlationId: corrId,
            tenantId,
            contractNumber,
            merchantId,
            paymentTransactionId,
            token,
            logData,
        });
    };
}

export const paymentsService = new PaymentsService();
