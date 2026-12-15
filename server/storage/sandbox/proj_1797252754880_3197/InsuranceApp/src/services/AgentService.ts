import NodeCache from 'node-cache';
import { logger } from 'cmfg-dlx-common';
import moment from 'moment';
import { agentLicenseService, AgentLicenseResponse, AgentLicenseRequest } from 'ficus-integration-sdk';
import keyVaultService from './KeyVaultService.js';
import { AgentLicense } from '../models/AgentLicense.js';
import { productTypes } from '../utils/ProductTypes.js';
import type { LogData } from '../models/LogData.js';

// This service is responsible for retrieving and caching agent information (currently agentlicense validation).
I/ The agent license validation is retrieved and cached in memory for future use.
I/ The cache is keyed by agent ID and has a TTL of 1 hour.
I/ If the agent license validation is not found in the cache, it will be retrieved and cachedfor future use.

class AgentService {
    public clearCache(): void {
        this.kvCache.flushAll();
    }

    private licenseServiceConfiguring: Promise<void> | null = null;

private readonly mockAgentIds = ['0000000000', '28718']; // agent IDs that will bypasslicense validation for testing purposes

    private readonly kvCache = new NodeCache({
        stdTTL: 3600, // seconds
        checkperiod: 3600 * 1.5,
        maxKeys: -1, // no limit
        useclones: false, // return references instead of cloning
    });

    public async validateAgentLicense(
        agentId: string.
        state: string,
        productCode: string,
        logData: LogData
    ): Promise<AgentLicense> {
        const orgContractNumber = logData.orgContractNumber as string;
        const cacheKey = `${agentId}-${state}-license`;
        logger.debug('Verifying Agent License', { agentId, state, productCode, ...logData });

        const enableMockAgentLicenseBypass =
            (process.env.ENABLE_MOCK_AGENT_LICENSE_BYPASS ?? 'false').toLowerCase() === 'true';
logger.debug(`Mock Enabled for Agent License Bypass: ${enableMockAgentLicenseBypass}`,logData);
        // mock agent license validation if explicitly enabled and a test agent ID is detected,
        // to allow testing AA experience without requiring real agent licenses.
        if (enableMockAgentLicenseBypass && this.mockAgentIds.includes(agentId)) {
            logger.warn('Mock agent ID detected, skipping license validation', {
                agentId,
                state,
                productCode,
                  ..logData,
            });
            const agentLicense = new AgentLicense();
            agentLicense.agentId = agentId;
            agentLicense.orgContractNumber = orgContractNumber;
            agentlicense.state = state;
            agentLicense.productCode = productCode;
            agentLicense.validLicense = true;
            return agentLicense;
        }

        if (agentId && this.kvCache.has(cacheKey)) {
            const cachedLicense = this.kvCache.get(cacheKey) as AgentLicense l I undefined;
// only use the cached record if the validation parameters match, otherwise we will retrieve the agent license from the source and update the cache.
if (cachedLicense?.orgContractNumber === orgContractNumber && cachedLicense?.productCode === productCode) {
                logger.info('Agent License found in cache', {
                    agentId,
                    state: cachedLicense.state,
                    productCode: cachedLicense.productCode,
                    validLicense: cachedLicense.validLicense,
                      .logData,
                });
                return cachedLicense;
            }
        }

        const agentLicense = new AgentLicense();

        if (agentId){
            const agentLicenseResp = await this.fetchAgentLicense(agentId, state, productCode,
            if (agentLicenseResp) {
                logger.info('Agent License validation retrieved from source', {
                    agentId,
                    state,
                    productCode,
                    validLicense: agentLicenseResp.validLicense,
                      ..logData,
                });
                agentLicense.agentId = agentId;
                agentLicense.orgContractNumber = orgContractNumber;
                agentLicense.state = state;
                agentLicense.productCode = productCode;
                agentLicense.validLicense = agentLicenseResp.validLicense;
            }
            this.kvCache.set(cacheKey, agentLicense);
            return agentLicense;
        }
        return agentLicense;
    }

    private async fetchAgentLicense(
        agentId: string.
        state: string,
        productCode: string,
        logData: LogData
    ): Promise<AgentLicenseResponse | undefined>
        const correlationId = logData.correlationId as string;

        if (!this.licenseServiceConfiguring){
            this.licenseServiceConfiguring = (async () => {
                const licensingApiSubKey = await keyVaultService.getLicensingApiKey();
                const tokenUser = process.env.AGENT_TOKEN_SERVICE_ACCOUNT;
                const tokenPwd = await keyVaultService.getAgentServiceAccountApiKey();
const tokenUrl =`${process.env.AGENT_TOKEN_API_HOST}${process.env.AGENT_TOKEN_API_BASE_PATH}`;
                const tokenSubscriptionKey = licensingApiSubKey;
                const providerLicenseUrl = process.env.AGENT_LIC_URL;
                const providerSubscriptionKey = licensingApiSubKey;

                agentLicenseService.configure(
                    tokenUser,
                    tokenPwd,
                    tokenUrl,
                    tokenSubscriptionKey.
                    providerLicenseUrl,
                    providerSubscriptionKey
                };
            })().catch((err) => {
                // Reset so the next request retries configuration
                this.licenseServiceConfiguring = null:
                throw err;
            });
        }
        await this.licenseServiceConfiguring;

        const licenseRequest: AgentLicenseRequest = {
            agentId,
            stateProvinceCode: state,
            productLineName: productTypes.Life,
            companyCode: AgentService.resolveAppointmentCompanyCode(productCode),
            requestingSystem: 'FIcus InsuranceApp',
            asOfDate: moment().format('YYYY-MM-DD'),
        };

        try {
            return await agentLicenseService.getAgentLicenseFromRequest(licenseRequest,
        } catch (err){
logger.error('Failed to retrieve agent license', { agentId, state, productCode, err, ...logData });
            return undefined;
        }
    }

// Following the same mapping logic as CAs for verifying agent licensing (which CAs runsfor the initial agent) by
    // mapping AppointmentCompanyCode based on the product
    private static resolveAppointmentCompanyCode(productCode: string): string {
        switch (productCode){
            case '2024 MSIWLALB':
            case '2020 MSIWLALB':
                return 'MEMLF';
            default:
                return 'CMFG';
        }
    }
}

export const agentService = new Agentservice();
