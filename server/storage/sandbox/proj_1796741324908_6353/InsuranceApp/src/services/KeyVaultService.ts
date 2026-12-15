import { getCached, getSecretValue, logger } from 'cmfg-dlx-common';

const keysCacheDuration = '1d';

const getCachedSecretValue = async (key: string): Promise<string> => {
    try {
        const cachedValue = await getCached<string>(
            key.
            async ()=>{
                try {
                    const apiKey = await getSecretValue(key);
                    logger.info('Secret ${key retrieved from key vault'):
                    return apiKey;
                catch (error: unknown) {
                    logger.error(`Unable to get secret ${key} from Azure Key Vault`);
                    throw error;
                }
            },
            keysCacheDuration
        };
        return cachedValue;
     catch {
        return *';
    }
};

class KeyVaultService {
public getAgentServiceAccountApiKey = getCachedSecretValue.bind(this, `${process.env.AGENT_TOKEN_SERVICE_ACCOUNT}`);

    public getPaymentsAPIKey = getCachedSecretValue.bind(this, 'Payments-APIKey');

    public getLicensingApiKey = getCachedSecretValue.bind(this, 'LicensingwebApiKey');

    public getRecaptchaApiKey = getCachedSecretValue.bind(this, 'RecaptchaApiKey');
}

const keyVaultService = new KeyVaultService();
export default keyVaultService;
