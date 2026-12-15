import { jest } from '@jest/globals';
import dotenv from 'dotenv';
import type { getSecretValue as GetSecretValue } from 'cmfg-dlx-common';

const common = await import('cmfg-dlx-common');
const mockGetSecretValue = jest.fn() as jest.MockedFunction<typeof GetSecretValue>;

jest.unstable_mockModule('cmfg-dlx-common', () => ({
    ...common,
    getSecretValue: mockGetSecretValue,
}));

const { dataCache, logger } = common;
const { default: keyVaultService } = await import('../KeyVaultService.js');

describe('Key Vault Service Test Cases', () => {
    // setup the ENV config
    dotenv.config({ quiet: true });

    const getSecretValueSpy = mockGetSecretValue;
    beforeEach(() => {
        jest.resetAllMocks();
        dataCache.flushAll();
    });

    test('getPaymentsAPIKey throws error on the first run', async () => {
        const spyLogError = jest.spyOn(logger, 'error');
        getSecretValueSpy.mockImplementation(() => {
            throw new Error('Test Error');
        });
        const keyVal = await keyVaultService.getPaymentsAPIKey();
        expect(spyLogError).toHaveBeenCalled();
        expect(keyVal).toBe('');
    });

    test('getPaymentsAPIKey retrieves the secret', async () => {
        getSecretValueSpy.mockResolvedValue('123456789');
        const keyVal = await keyVaultService.getPaymentsAPIKey();
        expect(keyVal).toBe('123456789');
        expect(getSecretValueSpy).toHaveBeenCalledWith('Payments-APIKey');
    });

    test('getAgentServiceAccountApiKey retrieves the secret', async () => {
        getSecretValueSpy.mockResolvedValue('123456789');
        const keyVal = await keyVaultService.getAgentServiceAccountApiKey();
        expect(keyVal).toBe('123456789');
        expect(getSecretValueSpy).toHaveBeenCalled();
    });

    test('getLicensingApiKey retrieves the secret', async () => {
        getSecretValueSpy.mockResolvedValue('123456789');
        const keyVal = await keyVaultService.getLicensingApiKey();
        expect(keyVal).toBe('123456789');
        expect(getSecretValueSpy).toHaveBeenCalledWith('LicensingWebApiKey');
    });

    test('getRecaptchaApiKey does not cache an error', async () => {
        const spyLogError = jest.spyOn(logger, 'error');
        let callCount = 0;
        getSecretValueSpy.mockImplementation(async () => {
            callCount++;
            if (callCount === 1) {
                throw new Error('Test Error'); // throw an error on the first call
            }
            return 'abcdo';
        });

        const keyVal1 = await keyVaultService.getRecaptchaApiKey();
        const keyVal2 = await keyVaultService.getRecaptchaApiKey();
        expect(spyLogError).toHaveBeenCalled();

        expect(keyVal1).toBe('');
        expect(keyVal2).toBe('abcdo');
    });
});
