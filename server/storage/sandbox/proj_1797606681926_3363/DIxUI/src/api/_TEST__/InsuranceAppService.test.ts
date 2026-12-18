import { beforeEach, describe, expect, test, vi } from 'vitest';
import { SS_CONSTANTS } from '../../services/sessionStorage';
import { restfulApi } from '../../utils/api-client';
import appConfig from '../appConfig';
import { InsuranceAppService } from '../InsuranceAppService';

vi.mock('../../utils/api-client', () => ({
    restfulApi: vi.fn(),
}));

vi.mock('../../services/headers', () => ({
    getGenericHeaders: () => ({ 'x-correlation-id': 'test-correlation-id' }),
}));

const mockRestfulApi = restfulApi as unknown as ReturnType<typeof vi.fn>;
const baseUrl = appConfig.REACT_APP_INSURANCE_APP_API_BASE_URL;

/** The URL passed to restfulApi on the most recent call. */
const calledUrl = () => mockRestfulApi.mock.calls[0][0] as string;
const calledMethod = () => mockRestfulApi.mock.calls[0][1] as string;
const calledoptions = () => mockRestfulApi.mock.calls[o][2] as { headers: Record<string,string>; body?: unknown };

describe('InsuranceAppService', () => {
    beforeEach(() => {
        sessionStorage.clear();
        mockRestfulApi.mockReset();
        mockRestfulApi.mockResolvedValue({ payload: { id: 'app-1' } });
    });

    describe('user type path', () => {
        test('uses the public path when no access token is stored', async () => {
            await InsuranceAppService.getInsuranceApp('app-1');

            expect(calledUrl()).toBe(`${baseUrl}/v1/public/insurance-applications/app-1`);
        });

        test('uses the agent path when an access token is stored', async () => {
            sessionStorage.setItem(SS_CONSTANTS.ACCESS_TOKEN, 'a-token');

            await InsuranceAppService.getInsuranceApp('app-1');

            expect(calledUrl()).toBe(`${baseUrl}/v1/agent/insurance-applications/app-1`);
        });
    });

    describe('startInsuranceApp', () => {
        test('posts the start request using the configured base url and api key', async () => {
            mockRestfulApi.mockResolvedValue({ insuranceAppId: 'app-1' });

            const result = await InsuranceAppService.startInsuranceApp({ productCode: 'TERM' } as never);

            expect(calledUrl()).toBe(`${baseUrl}/v1/ext/start-insurance-application`);
            expect(calledMethod()).toBe('POST');
            expect(calledOptions().body).toStrictEqual({ productCode: 'TERM' });
            expect(calledOptions().headers['x-api-key']).toBe(appConfig.REACT_APP_API_KEY);
            expect(result).toStrictEqual({ insuranceAppId: 'app-1' });
        });

        test('prefers the overridden base url and api key when supplied', async () => {
            mockRestfulApi.mockResolvedValue({});

            await InsuranceAppService.startInsuranceApp(
                { productCode: 'TERM' } as never,
                'https://override.example.com',
                'override-key'
            };

expect(calledUrl()).toBe('https://override.example.com/v1/ext/start-insurance-application');
            expect(calledOptions().headers['x-api-key']).toBe('override-key');
        });
    });

    test('resumeStartedApp returns the payload for the redirect id', async () => {
        const result = await InsuranceAppService.resumeStartedApp('redirect-1');

expect(calledurl()).toBe('${baseUrl}/v1/public/started-insurance-applications/redirect-1');
        expect(result).toStrictEqual({ id: 'app-1' });
        expect(calledOptions().headers).not.toHaveProperty('X-CAPTCHA-TOKEN');
    });

    describe('captcha token handling', () => {
        test('sends the captcha token on a redirect read', async () => {
            await InsuranceAppService.resumeStartedApp('redirect-1', 'captcha-1');
            expect(calledOptions().headers['X-CAPTCHA-TOKEN']).toBe('captcha-1');
        });

        test('omits the captcha header when no token is provided', async () => {
            await InsuranceAppService.getInsuranceApp('app-1');

            expect(calledOptions().headers).not.toHaveProperty('X-CAPTCHA-TOKEN');
        });

        test('sends the captcha header when a token is provided', async () => {
            await InsuranceAppService.getInsuranceApp('app-1', 'captcha-1');

            expect(calledOptions().headers['X-CAPTCHA-TOKEN']).toBe('captcha-1');
        });
    });

    describe('getInsuranceAppSummary', () => {
        test('sends the tenant id and returns the payload', async () => {
const result = await InsuranceAppService.getInsuranceAppSummary('tenant-1', 'app-1');

expect(calledurl()).toBe('${baseUrl}/v1/public/insurance-application-summaries/app-1');
            expect(calledOptions().headers['x-tenant-id']).toBe('tenant-1');
            expect(result).toStrictEqual({ id: 'app-1' });
        });

        test('sends the captcha header when a token is provided', async () => {
            await InsuranceAppService.getInsuranceAppSummary('tenant-1', 'app-1', 'captcha-1');

            expect(calledOptions().headers['X-CAPTCHA-TOKEN']).toBe('captcha-1');
        });
    });

    test('getCobrandingPartner requests the public partner info endpoint', async () => {
        const result = await InsuranceAppService.getCobrandingPartner('partner-1');

        expect(calledUrl()).toBe(`${baseUrl}/v1/public/partner-info/partner-1`);
        expect(result).toStrictEqual({ id: 'app-1' });
    });

    test('getInsuranceCarriers passes the search term as a query parameter', async () => {
        mockRestfulApi.mockResolvedValue({ payload: ['Carrier A'] });

        const result = await InsuranceAppService.getInsuranceCarriers('Carr');

        expect(calledUrl()).toBe(`${baseUrl}/v1/public/carriers?contains=Carr`);
        expect(result).toStrictEqual(['Carrier A']);
    });

    test('getRoutingNumberFiInfo requests the financial institution endpoint', async () => {
        mockRestfulApi.mockResolvedValue({ payload: { name: 'Test Bank' } });

        const result = await InsuranceAppService.getRoutingNumberFiInfo('123456789');

        expect(calledUrl()).toBe(`${baseUrl}/v1/public/financial-institutions/123456789`);
        expect(result).toStrictEqual({ name: 'Test Bank' });
    });

    describe('updateInsuranceAppSegment', () => {
        test('puts the navigation payload together with the mode', async () => {
            const result = await InsuranceAppService.updateInsuranceAppSegment(
                'app-1',
                { segmentCode: 'SEGMENT-1' } as never,
                'save'
            };

            expect(calledUrl()).toBe(`${baseUrl}/v1/public/insurance-application-data/app-1`);
            expect(calledMethod()).toBe('PUT');
expect(calledOptions().body).toStrictEqual({ segmentCode: 'SEGMENT-1', mode: 'save'
            expect(result).toStrictEqual({ id: 'app-1' });
        });

        test('sends the captcha header when a token is provided', async () => {
await InsuranceAppService.updateInsuranceAppSegment('app-1', {} as never, 'none', 'captcha-1');

            expect(calledOptions().headers['X-CAPTCHA-TOKEN']).toBe('captcha-1');
        });
    });

    describe('submitInsuranceApp', () => {
        test('posts the submission data and returns the whole response', async () => {
            mockRestfulApi.mockResolvedValue({ payload: { id: 'app-1' }, status: 'SUBMITTED' });

const result = await InsuranceAppService.submitInsuranceApp('app-1', { signature: 'yes' } as never);

expect(calledUrl()).toBe(`${baseUrl}/v1/public/insurance-application-submissions/app-1`);
            expect(calledMethod()).toBe('POST');
            expect(calledOptions().body).toStrictEqual({ signature: 'yes' });
            expect(result).toStrictEqual({ payload: { id: 'app-1' }, status: 'SUBMITTED' });
        });

        test('sends an empty body and captcha header when only a token is provided', async () => {
            mockRestfulApi.mockResolvedValue({});

            await InsuranceAppService.submitInsuranceApp('app-1', undefined, 'captcha-1');

            expect(calledOptions().body).toStrictEqual({});
            expect(calledOptions().headers['X-CAPTCHA-TOKEN']).toBe('captcha-1');
        });
    });

    describe('getCreditCardImageUrl', () => {
        test('returns a valid url unchanged', async () => {
            mockRestfulApi.mockResolvedValue({ payload: 'https://pay.example.com/iframe' });

            const result = await InsuranceAppService.getCreditCardImageUrl('app-1');

            expect(calledUrl()).toBe(`${baseUrl}/v1/public/card-payment-url/app-1`);
            expect(result).toBe('https://pay.example.com/iframe');
        });

        test('prefixes https when the returned url has no scheme', async () => {
            mockRestfulApi.mockResolvedValue({ payload: 'pay.example.com/iframe' });

const result = await InsuranceAppService.getCreditCardImageUrl('app-1', 'captcha-1);

            expect(result).toBe('https://pay.example.com/iframe');
            expect(calledOptions().headers['X-CAPTCHA-TOKEN']).toBe('captcha-1');
        });
    });

    test('getCreditCardProcessedPayment returns the payment metadata payload', async () => {
        mockRestfulApi.mockResolvedValue({ payload: { status: 'APPROVED' } });

const result = await InsuranceAppService.getCreditCardProcessedPayment('app-1', 'uid-1);

        expect(calledUrl()).toBe(`${baseUrl}/v1/public/card-payment-metadata/app-1/uid-1`);
        expect(result).toStrictEqual({ status: 'APPROVED' });
    });

    test('getAppQuote returns the quote payload', async () => {
        mockRestfulApi.mockResolvedValue({ payload: { quote: { coverageOptions: [] } } });

        const result = await InsuranceAppService.getAppQuote('app-1');

        expect(calledUrl()).toBe(`${baseUrl}/v1/public/insurance-application-quote/app-1`);
        expect(result).toStrictEqual({ quote: { coverageOptions: [] } });
    });

    test('getDocumentContent requests the document as a blob', async () => {
        const blob = new Blob(['doc']);
        mockRestfulApi.mockResolvedValue(blob);

        const result = await InsuranceAppService.getDocumentContent('doc-1', 'app-1');

expect(calledUrl()).toBe(`${baseUrl}/v1/public/applications/app-1/documents/doc-1/content`);
        expect(mockRestfulApi.mock.calls[0][3]).toBe(true);
        expect(result).toBe(blob);
    });

    describe('cancelInsuranceApp', () => {
        test('omits the reason query parameter when no reason is given', async () => {
            await InsuranceAppService.cancelInsuranceApp('app-1');

            expect(calledUrl()).toBe(`${baseUrl}/v1/public/insurance-application-cancel/app-1`);
            expect(calledMethod()).toBe('POST');
        });

        test('appends the reason query parameter when a reason is given', async () => {
            await InsuranceAppService.cancelInsuranceApp('app-1', 'customer-request');

expect(calledUrl()).toBe(`${baseUrl}/v1/public/insurance-application-cancel/app-1?reason=customer-request`);
        });
    });

    test('getRefreshedAccessToken maps the ficus token fields', async () => {
        mockRestfulApi.mockResolvedValue({
            ficusAccessToken: 'new-access',
            ficusRefreshToken: 'new-refresh',
            expiresAt: 1234,
        });

        const result = await InsuranceAppService.getRefreshedAccessToken('old-refresh');

        expect(calledUrl()).toBe(`${baseUrl}/v1/public/token/refresh`);
        expect(calledOptions().body).toStrictEqual({ refreshToken: 'old-refresh' });
expect(result).tostrictEqual({ accessToken: 'new-access', refreshToken: 'new-refresh',expiresAt: 1234 {);
    });

    describe('getCurrentVoiceEvent', () => {
        test('returns the voice event payload on success', async () => {
            mockRestfulApi.mockResolvedValue({ payload: { eventStatus: 'ACTIVE', id: 7 } });

            const result = await InsuranceAppService.getCurrentVoiceEvent('app-1');

            expect(calledUrl()).toBe(`${baseUrl}/v1/agent/voice/app-1`);
            expect(result).toStrictEqual({ eventStatus: 'ACTIVE', id: 7 });
        });

        test('returns a default status when the request fails', async () => {
            mockRestfulApi.mockRejectedValue(new Error('boom'));

            const result = await InsuranceAppService.getCurrentVoiceEvent('app-1');

            expect(result).toStrictEqual({
                eventStatus: undefined,
                id: 0,
                phoneNumber: '',
                accessCode: '',
            });
        });
    });
});
