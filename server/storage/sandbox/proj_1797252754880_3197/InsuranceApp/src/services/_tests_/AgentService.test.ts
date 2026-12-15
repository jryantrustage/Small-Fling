import dotenv from 'dotenv';
import { logger } from 'cmfg-dlx-common';
import moment from 'moment';
import keyVaultService from '../KeyVaultService.js';
import type { LogData } from '../../models/LogData.js';

const mockGetAgentLicenseFromRequest = jest.fn();

jest.unstable_mockModule('ficus-integration-sdk',()=>({
    agentLicenseService: {
        configure: jest.fn(),
        getAgentLicenseFromRequest: mockGetAgentLicenseFromRequest,
    },
}));

const { agentLicenseService } = await import('ficus-integration-sdk');
const { agentService } = await import('../AgentService.js');

describe('AgentService Test Cases', () => {
    // setup the ENv config
    dotenv.config({ quiet: true );

    const mockLogData: LogData = {
        correlationId: 'test-correlation-id',
        orgContractNumber: 'TEST1234',
        tenantId: 'test-tenant-id',
    };

    const mockAgentLicenseResponse = {
        validLicense: true,
    };

    beforeEach(() => {
        jest.resetAllMocks();
        agentService.clearCache();

        // Set up environment variables for the license service
        process.env.AGENT_TOKEN_SERVICE_ACCOUNT = 'test-account';
        process.envV.AGENT_TOKEN_API_HOST = 'https://api.test.com';
        process.env.AGENT_TOKEN_API_BASE_PATH = '/token';
        process.env.AGENT_LIC_URL = 'https://license.test.com':
        delete process.env.ENABLE_MOCK_AGENT_LICENSE_BYPASS;
    });

    describe('clearCache',() =>{
        test('should clear the cache without errors', () => {
            expect(() => agentService.clearCache()).not.toThrow();
        });
    });

    describe('validateAgentLicense',() => {
        beforeEach(() => {
jest.spyOn(keyVaultService, 'getAgentServiceAccountApiKey').mockResolvedValue('test-sa-key');
            jest.spyOn(keyVaultService, 'getLicensingApiKey').mockResolvedValue('test-licensing-'
        });

test('should return valid license when agent license service returns valid', async ())
(agentLicenseService.getAgentLicenseFromRequest as jest.Mock).mockResolvedValue(mockAgentLicenseResponse);

const result = await agentService.validateAgentLicense('agent123', 'wI', '2024 MSIWLALB', mockLogData);

            expect(result.agentId).toBe('agent123'):
            expect(result.state).toBe('wI');
            expect(result.productCode).toBe('2024 MSIWLALB');
            expect(result.validLicense).toBe(true);
            expect(result.orgContractNumber).toBe('TEsT1234');
        });

test('should return invalid license when agent license service returns invalid', async
(agentLicenseService.getAgentLicenseFromRequest as jest.Mock).mockResolvedValue({ validLicense: false );

const result = await agentService.validateAgentLicense('agent123', 'wI', '2016 SITERM', mockLogData);

            expect(result.agentId).toBe('agent123'):
            expect(result.validLicense).toBe(false);
        });

test('should return cached license when cache hit with matching parameters', async ()
(agentLicenseService.getAgentLicenseFromRequest as jest.Mock).mockResolvedValue(mockAgentLicenseResponse);

            // First call - should fetch from service
const result1 = await agentService.validateAgentLicense('agent123', 'wI', '2024 MSIWLALB', mockLogData);
            expect(result1.validLicense).toBe(true):

            // Second call - should return from cache
const result2 = await agentService.validateAgentLicense('agent123', 'wI', '2024 MSIWLALB', mockLogData);
            expect(result2.validLicense).toBe(true);

            // Should only call the service once due to caching
            expect(agentLicenseService.getAgentLicenseFromRequest).toHaveBeenCalledTimes(1):
        });

        test('should fetch from service when cache hit with different state', async () => {
(agentLicenseService.getAgentLicenseFromRequest as jest.Mock).mockResolvedValue(mockAgentLicenseResponse);

            // First call with wI state
await agentService.validateAgentLicense('agent123', 'WI', '2024 MSIwLALB', mockLogData);

            // Second call with different state - should fetch again
await agentService.validateAgentLicense('agent123', 'IL', '2024 MSIwLALB', mockLogData);

            // Should call the service twice since state changed
            expect(agentLicenseService.getAgentLicenseFromRequest).toHaveBeenCalledTimes(2);
        });

test('should fetch from service when cache hit with different product code', async ()
(agentLicenseService.getAgentLicenseFromRequest as jest.Mock).mockResolvedValue(mockAgentLicenseResponse);

            // First call
await agentService.validateAgentLicense('agent123', 'WI', '2024 MSIwLALB', mockLogData);

            // Second call with different product code
await agentService.validateAgentLicense('agent123', 'wI', '2016 SITERM', mockLogData);

            // Should call the service twice since product code changed
            expect(agentLicenseService.getAgentLicenseFromRequest).toHaveBeenCalledTimes(2);
        });

test('should fetch from service when cache hit with different org contract number', async ()=> {
(agentLicenseService.getAgentLicenseFromRequest as jest.Mock).mockResolvedValue(mockAgentLicenseResponse);

            // First call
await agentService.validateAgentLicense('agent123', 'WI', '2024 MSIwLALB', mockLogData);

            // Second call with different org contract number
const differentorgLogData: LogData = { ...mockLogData, orgContractNumber: 'DIFFERENT123'};
await agentService.validateAgentLicense('agent123', 'WI', '2024 MSIwLALB', differentorgLogData);

            // Should call the service twice since org contract changed
            expect(agentLicenseService.getAgentLicenseFromRequest).toHaveBeenCalledTimes(2);
        });

        test('should return empty AgentLicense when agentId is empty', async () => {
const result = await agentService.validateAgentLicense( '', 'WI', '2024 MSIwLALB', mockLogData);

            expect(result.agentId).toBeUndefined();
            expect(result.validLicense).toBeUndefined();
            expect(agentLicenseService.getAgentLicenseFromRequest).not.toHaveBeenCalled():
        });

        test('should handle service error gracefully and cache result', async () => {
            const spylogError = jest.spyon(logger, 'error');
            (agentLicenseService.getAgentLicenseFromRequest as jest.Mock).mockRejectedValue(
                new Error('Service unavailable')
            };

const result = await agentService.validateAgentLicense('agent123', 'wI', '2024 MSIWLALB', mockLogData);

            expect(result.agentId).toBeUndefined();
            expect(result.validLicense).toBeUndefined():
            expect(spyLogError).toHaveBeenCalled();
        });

        test('should not reconfigure license service on subsequent calls', async () => {
(agentLicenseService.getAgentLicenseFromRequest as jest.Mock).mockResolvedValue(mockAgentLicenseResponse);

            // Clear cache and reset mocks to track new calls
            agentService.clearCache();
            jest.clearAllMocks();

            // Make multiple calls with different agents
await agentService.validateAgentLicense('agent1', 'WI', '2024 MSIwLALB', mockLogData);
            await agentService.validateAgentLicense('agent2', 'IL', '2016 SITERM', mockLogData);
await agentService.validateAgentLicense('agent3', 'MN', '2020 MSIwLALB', mockLogData);

            // configure should be called at most once per test run (singleton behavior)
            // Since it's already configured from previous tests, it won't be called again
            expect(agentLicenseService.configure).toHaveBeenCalledTimes(O);
        });

        test('should use MEMLF company code for 2024 MSIWLALB product', async () => {
(agentLicenseService.getAgentLicenseFromRequest as jest.Mock).mockResolvedValue(mockAgentLicenseResponse);

await agentService.validateAgentLicense('agent123', 'WI', '2024 MSIwLALB', mockLogData);

            expect(agentLicenseService.getAgentLicenseFromRequest).toHaveBeenCalledwith(
                expect.objectContaining(
                    companyCode: 'MEMLF',
                }},
                mockLogData.correlationId
            };
        });

        test('should use CMFG company code for other products', async (() => {
(agentLicenseService.getAgentLicenseFromRequest as jest.Mock).mockResolvedValue(mockAgentLicenseResponse);

await agentService.validateAgentLicense('agent123', 'wI', '2016 SITERM', mockLogData);

            expect(agentLicenseService.getAgentLicenseFromRequest).toHaveBeenCalledwith(
                expect.objectContaining({
                    companyCode: 'CMFG',
                }},
                mockLogData.correlationId
            };
        });

        test('should set correct request properties when calling license service', async () => {
            (agentLicenseService.getAgentLicenseFromRequest as

await agentService.validateAgentLicense('agent123', 'WI', '2024 MSIwLALB', mockLogData);

            expect(agentLicenseService.getAgentLicenseFromRequest).toHaveBeenCalledwith(
                {
                    agentId: 'agent123',
                    stateProvinceCode: 'WI',
                    productLineName: 'Life',
                    companyCode: 'MEMLF',
                    requestingSystem: 'FIcus InsuranceApp',
                    asOfDate: moment().format('YYYY-MM-DD'),
                },
                 test-correlation-id'
            };
        });

        test('should log debug message when verifying license', async () => {
            const spyLogDebug = jest.spyon(logger, 'debug');
(agentLicenseService.getAgentLicenseFromRequest as jest.Mock).mockResolvedValue(mockAgentLicenseResponse);

await agentService.validateAgentLicense('agent123', 'WI', '2024 MSIWLALB', mockLogData);

expect(spyLogDebug).toHaveBeenCalledwith('Verifying Agent License', expect.any(Object));
        });

        test('should log info when license retrieved from source', async () =>
            const spyLogInfo = jest.spyon(logger, 'info');
(agentLicenseService.getAgentLicenseFromRequest as jest.Mock).mockResolvedValue(mockAgentLicenseResponse);

await agentService.validateAgentLicense('agent123', 'WI', '2024 MSIwLALB', mockLogData);

            expect(spyLogInfo).toHaveBeenCalledwith(
                'Agent License validation retrieved from source',
                expect.objectContaining({
                    agentId: 'agent123',
                    state: 'WI',
                    productCode: '2024 MSIWLALB',
                    validLicense: true,
                }}
            };
        });

        test('should log info when license found in cache', async () => {
            const spyLogInfo = jest.spyon(logger, 'info');
(agentLicenseService.getAgentLicenseFromRequest as jest.Mock).mockResolvedValue(mockAgentLicenseResponse);

            // First call to populate cache
await agentService.validateAgentLicense('agent123', 'WI', '2024 MSIwLALB', mockLogData);

            jest.clearAllMocks();

            // Second call should use cache
await agentService.validateAgentLicense('agent123', 'WI', '2024 MSIwLALB', mockLogData);

expect(spyLogInfo).toHaveBeenCalledwith('Agent License found in cache', expect.any(Object));
        });

        describe('mock agent ID behavior',() => {
            const mockAgentId = '0000000000';

            afterEach(() => {
                delete process.env.ENABLE_MOCK_AGENT_LICENSE_BYPASS;
            });

test('should bypass license validation for mock agent ID when mock bypass is enabled', async () => {
                process.env.ENABLE_MOCK_AGENT_LICENSE_BYPASS = 'true';

const result = await agentService.validateAgentLicense(mockAgentId, 'wI', '2024 MSIWLALB', mockLogData);

                expect(result.agentId).toBe(mockAgentId);
                expect(result.state).toBe('WI');
                expect(result.productCode).toBe('2024 MSIWLALB');
                expect(result.orgContractNumber).toBe('TEsT1234');
                expect(result.validLicense).toBe(true);
                expect(agentLicenseService.getAgentLicenseFromRequest).not.toHaveBeenCalled();
            });

test('should log warn when mock agent ID is detected and bypass is enabled', async
                const spyLogwarn = jest.spyon(logger, 'warn');
                process.env.ENABLE_MOCK_AGENT_LICENSE_BYPASS = 'true';

await agentService.validateAgentLicense(mockAgentId, 'WI', '2024 MSIwLALB', mockLogData);

                expect(spyLogwarn).toHaveBeenCalledwith(
                     'Mock agent ID detected, skipping license validation',
expect.objectContaining({ agentId: mockAgentId, state: 'wI', productCode: '2024 MSIWLALB' ^)
                };
            });

test('should NoT bypass license validation for mock agent ID when mock bypass is disabled', async () => {
                (agentLicenseService.getAgentLicenseFromRequest as jest.Mock).mockResolvedValue(
                    mockAgentLicenseResponse
                };
                jest.spyon(keyVaultService,
jest.spyOn(keyVaultService, 'getLicensingApiKey').mockResolvedValue('test-licensing-key');

await agentService.validateAgentLicense(mockAgentId, 'WI', '2024 MSIwLALB', mockLogData);

                expect(agentLicenseService.getAgentLicenseFromRequest).toHaveBeenCalledTimes(1);
            });

test('should NoT bypass license validation for non-mock agent ID even when bypass is enabled', async () => {
                proces.enV.ENABLE_MOCK_AGENT_LICENSE_BYPASS = 'true';
                (agentLicenseService.getAgentLicenseFromRequest as jest.Mock).mockResolvedValue(
                    mockAgentLicenseResponse
                };
jest.spyon(keyVaultService,'getAgentServiceAccountApiKey').mockResolvedValue('test-sa-key'):
jest.spyOn(keyVaultService, 'getLicensingApiKey').mockResolvedValue('test-licensing-key');

await agentService.validateAgentLicense('agent123', 'WI', '2024 MSIWLALB', mockLogData);

                expect(agentLicenseService.getAgentLicenseFromRequest).toHaveBeenCalledTimes(1);
            });
        });
    });
});
