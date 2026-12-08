/* eslint-disable class-methods-use-this */

import { isValidUrl, LoanApplicationEntities } from 'commonui';
import { SS_CONSTANTS } from 'services/sessionStorage';
import {
    SubmitLoanAppRequestBody,
    IInsuranceApp,
    IInsuranceAppSummary,
    CobrandingPartner,
    InsuranceStartAppRequest,
    IInsuranceStartAppResponse,
    InsuranceAppQuoteResponse,
    InsuranceAppCancelResponse,
    FiInfo,
    GetCurrentVoiceEventStatus,
} from 'types/customTypes';
import { getGenericHeaders } from 'services/headers';
import { restfulApi } from '../utils/api-client';
import appConfig from './appConfig';

const baseUrl = appConfig.REACT_APP_INSURANCE_APP_API_BASE_URL;
const getUserTypePath = (): string => (sessionStorage.getItem(SS_CONSTANTS.ACCESS_TOKEN) ? 'agent' : 'public');
const withCaptchaHeader = (captchaToken?: string): Record<string, string> =>
    captchaToken ? { 'X-CAPTCHA-TOKEN': captchaToken } : {};

export const InsuranceAppService = {
    startInsuranceApp: async (
        startRequest: InsuranceStartAppRequest,
        updatedBaseUrl?: string,
        updatedApiKey?: string
    ): Promise<IInsuranceStartAppResponse> => {
        const resp = await restfulApi(
            `${updatedBaseUrl ?? baseUrl}/v1/ext/start-insurance-application`,
            'POST',
            {
                headers: {
                    'x-api-key': updatedApiKey || appConfig.REACT_APP_API_KEY,
                    ...getGenericHeaders(),
                },
                body: startRequest,
            }
        );
        return resp;
    },
    resumeStartedApp: async (redirectId: string): Promise<IInsuranceApp> => {
        const resp = await restfulApi(
            `${baseUrl}/v1/${getUserTypePath()}/started-insurance-applications/${redirectId}`,
            'GET',
            {
                headers: {
                    ...getGenericHeaders(),
                },
            }
        ).then((result: any) => result.payload);
        return resp;
    },
    getInsuranceApp: (insuranceAppId: string, captchaToken?: string): Promise<IInsuranceApp> => {
        return restfulApi(
            `${baseUrl}/v1/${getUserTypePath()}/insurance-applications/${insuranceAppId}`,
            'GET',
            {
                headers: {
                    ...getGenericHeaders(),
                    ...withCaptchaHeader(captchaToken),
                },
            }
        ).then((result: any) => result.payload);
    },
    getInsuranceAppSummary: (
        tenantId: string,
        insuranceAppId: string,
        captchaToken?: string
    ): Promise<IInsuranceAppSummary> => {
        return restfulApi(
            `${baseUrl}/v1/${getUserTypePath()}/insurance-application-summaries/${insuranceAppId}`,
            'GET',
            {
                headers: {
                    ...getGenericHeaders(),
                    'x-tenant-id': tenantId,
                    ...withCaptchaHeader(captchaToken),
                },
            }
        ).then((result: any) => result.payload);
    },
    getCobrandingPartner: (partnerContractNumber: string): Promise<CobrandingPartner> => {
        return restfulApi(`${baseUrl}/v1/public/partner-info/${partnerContractNumber}`, 'GET', {
            headers: {
                ...getGenericHeaders(),
            },
        }).then((result: any) => result.payload);
    },
    getInsuranceCarriers: async (input: string): Promise<string[]> => {
        return restfulApi(`${baseUrl}/v1/public/carriers?contains=${encodeURIComponent(input)}`, 'GET', {
            headers: {
                ...getGenericHeaders(),
            },
        }).then((result: any) => result.payload);
    },
    getRoutingNumberFiInfo: async (input: string): Promise<FiInfo> => {
        return restfulApi(`${baseUrl}/v1/public/financial-institutions/${input}`, 'GET', {
            headers: {
                ...getGenericHeaders(),
            },
        }).then((result: any) => result.payload);
    },
    updateInsuranceAppSegment: (
        insuranceAppId: string,
        navRequest: LoanApplicationEntities.IApplicationCallPayload,
        mode: 'none' | 'save',
        captchaToken?: string
    ): Promise<IInsuranceApp> => {
        return restfulApi(
            `${baseUrl}/v1/${getUserTypePath()}/insurance-application-data/${insuranceAppId}`,
            'PUT',
            {
                body: { ...navRequest, mode },
                headers: {
                    ...getGenericHeaders(),
                    ...withCaptchaHeader(captchaToken),
                },
            }
        ).then((result: any) => result.payload);
    },
    submitInsuranceApp: (
        insuranceAppId: string,
        submissionData?: SubmitLoanAppRequestBody,
        captchaToken?: string
    ): Promise<IInsuranceApp> => {
        return restfulApi(
            `${baseUrl}/v1/${getUserTypePath()}/insurance-application-submissions/${insuranceAppId}`,
            'POST',
            {
                body: { ...submissionData },
                headers: {
                    ...getGenericHeaders(),
                    ...withCaptchaHeader(captchaToken),
                },
            }
        ).then((result: any) => result);
    },
    getCreditCardImageUrl: async (insuranceAppId: string, captchaToken?: string): Promise<string> => {
        const resp = await restfulApi(
            `${baseUrl}/v1/${getUserTypePath()}/card-payment-url/${insuranceAppId}`,
            'GET',
            {
                headers: {
                    ...getGenericHeaders(),
                    ...withCaptchaHeader(captchaToken),
                },
            }
        );
        let iframeUrl: string = resp.payload;
        if (!isValidUrl(iframeUrl)) {
            iframeUrl = `https://${iframeUrl}`;
        }
        return iframeUrl;
    },
    getCreditCardProcessedPayment: async (insuranceAppId: string, uId: string): Promise<Record<string, string>> => {
        const resp = await restfulApi(
            `${baseUrl}/v1/${getUserTypePath()}/card-payment-metadata/${insuranceAppId}/${uId}`,
            'GET',
            {
                headers: {
                    ...getGenericHeaders(),
                },
            }
        );
        return resp.payload as Record<string, string>;
    },
    getAppQuote: async (insuranceAppId: string): Promise<InsuranceAppQuoteResponse> => {
        const resp = await restfulApi(
            `${baseUrl}/v1/${getUserTypePath()}/insurance-application-quote/${insuranceAppId}`,
            'GET',
            {
                headers: {
                    ...getGenericHeaders(),
                },
            }
        );
        return resp.payload as InsuranceAppQuoteResponse;
    },
    getDocumentContent: async (documentId: string, insuranceAppId: string): Promise<Blob> => {
        const resp = await restfulApi(
            `${baseUrl}/v1/${getUserTypePath()}/applications/${insuranceAppId}/documents/${documentId}/content`,
            'GET',
            {
                headers: {
                    ...getGenericHeaders(),
                },
            },
            true /* Return data is blob */
        );
        return resp;
    },
    cancelInsuranceApp: async (insuranceAppId: string, reason?: string): Promise<InsuranceAppCancelResponse> => {
        let url = `${baseUrl}/v1/${getUserTypePath()}/insurance-application-cancel/${insuranceAppId}`;
        if (reason) {
            url = `${url}?reason=${encodeURIComponent(reason)}`;
        }
        const resp = await restfulApi(url, 'POST', {
            headers: {
                ...getGenericHeaders(),
            },
        });
        return resp.payload;
    },
    getRefreshedAccessToken: async (
        refreshToken: string
    ): Promise<{ accessToken: string; expiresAt: number; refreshToken: string }> => {
        const resp = await restfulApi(`${baseUrl}/v1/public/token/refresh`, 'POST', {
            body: { refreshToken },
            headers: {
                ...getGenericHeaders(),
            },
        });
        return {
            accessToken: resp.ficusAccessToken,
            expiresAt: resp.expiresAt,
            refreshToken: resp.ficusRefreshToken,
        };
    },
    getCurrentVoiceEvent: async (insuranceAppId: string): Promise<GetCurrentVoiceEventStatus> => {
        const url = `${baseUrl}/v1/agent/voice/${insuranceAppId}`;
        try {
            const resp = await restfulApi(url, 'GET', {
                headers: {
                    ...getGenericHeaders(),
                },
            });
            return resp.payload as GetCurrentVoiceEventStatus;
        } catch {
            const defaultStatus: GetCurrentVoiceEventStatus = {
                eventStatus: undefined,
                id: '',
                phoneNumber: '',
                accessCode: '',
            };
            return defaultStatus;
        }
    },
};
