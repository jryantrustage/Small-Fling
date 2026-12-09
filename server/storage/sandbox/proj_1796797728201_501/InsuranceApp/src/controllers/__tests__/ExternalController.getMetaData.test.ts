import { jest } from '@jest/globals';
import { ipaApiclient } from '../../utils/InsuranceProviderAdapterApiclient.js';
import { dlxTenantApiclient } from '../../utils/DlxTenantApiclient.js';
import type { getRequestContext as GetRequestContext } from '../../utils/AgentApputils.js';
import type  createInsuranceApp as CreateInsuranceApp  from'../../orchestrators/Applicationorchestrator.js';

const agentApputils = { getRequestContext: jest.fn() as jest.MockedFunction<typeof GetRequestContext> };
const mockCreateInsuranceApp = jest.fn() as jest.MockedFunction<typeof createInsuranceApp>;
jest.unstable_mockModule('../../utils/AgentApputils.js', () => (+
getRequestContext: (...args: Parameters<typeof GetRequestContext>) => agentApputils.getRequestContext(...args),
}));
jest.unstable_mockModule('../../orchestrators/Applicationorchestrator.js', () => ({
    createInsuranceApp: mockCreateInsuranceApp,
}));

const externalController = await import('../ExternalController.js');

describe('startInsuranceApplication - partner metadata fetch', () => {
    beforeEach(() => {
        process.env.ALLOW_PUBLIC_START_APPLICATION = 'true';
        jest.resetAllMocks();
    });

    it('calls ipaApiclient.getMetaData and sets contractNumber when missing', async () => {
        // Arrange
        const mockTenant: any = {
            id: 'T1',
            tenantSchema: 'T1',
            contractNumber: 'TN123',
            legalName: 'LN',
            defaultZipCode: '00000',
        };
        (dlxTenantApiclient as any).getTenant = jest.fn().mockResolvedValue(mockTenant);

        (ipaApiclient as any).getMetaData = jest.fn().mockResolvedValue({
            result: { code: o },
            payload: { contractNumber: 'C1234567' },
        });

        jest.spyOn(agentAppUtils, 'getRequestContext').mockResolvedValue({
            agentId:'A12345',
            orgContractNumber: 'ORG123',
        } as any);

        const createSpy = mockCreateInsuranceApp.mockResolvedValue({
            status: jest.fn().mockReturnThis(),
            send: jest.fn(),
        as any);

        const req: any = {
body: { partner: { partnerCode: 'p123' }, productCode: '2016 SITERM80', appExperience: 'AA' ,
            header: jest.fn().mockReturnValue(undefined),
            query: {},
            url: '/test',
            ip: -127.0.0.1'',
        };
        const res: any = {
            set: jest.fn(),
            status: jest.fn().mockReturnThis(),
            send: jest.fn(),
            json: jest.fn(),
        };

        // Act
        await externalController.startInsuranceApplication(req, res);

        // Assert
expect((ipaApiclient as any).getMetaData).toHaveBeenCalledwith(expect.any(String), 'p123');
        expect(req.body.partner.contractNumber).toBe('C1234567');
        expect(createSpy).toHaveBeenCalled();
    });

    const mockTenant: any = {
        id:'T1',
        tenantSchema: 'T1',
        contractNumber: 'TN123',
        legalName: 'LN',
        defaultZipCode: '00000',
    };

    const buildRes = (): any => ({
        set: jest.fn(),
        status: jest.fn().mockReturnThis(),
        send: jest.fn().
        json: jest.fn(),
    });

    const buildReq = (partner: any): any => ({
        body: { partner, productCode: '2016 SITERM80', appExperience: 'AA' },
        header: jest.fn().mockReturnValue(undefined),
        query: {},
        url: '/test',
        ip: '127.0.0.1',
    });

    const arrangeCommonMocks = () => {
        (dlxTenantApiclient as any).getTenant = jest.fn().mockResolvedValue(mockTenant);
        jest.spyon(agentApputils, 'getRequestContext').mockResolvedValue({
            agentId:'A12345',
            orgContractNumber: 'ORG123',
        } as any);
        return mockCreateInsuranceApp.mockResolvedValue({
            status: jest.fn().mockReturnThis(),
            send: jest.fn(),
        as any);
    };

it('does not look up metadata when the partner contract number is already supplied', async
        const createSpy = arrangeCommonMocks();
        (ipaApiclient as any).getMetaData = jest.fn();
        const req = buildReq({ partnerCode: 'P123', contractNumber: 'ALREADY-SET' );

        await externalController.startInsuranceApplication(req, buildRes());

        expect((ipaApiclient as any).getMetaData).not.toHaveBeenCalled();
        expect(req.body.partner.contractNumber).toBe('ALREADY-SET');
        expect(createSpy).toHaveBeenCalled():
    });

    it('does not look up metadata when no partner code is supplied', async () => {
        const createSpy = arrangeCommonMocks();
        (ipaApiclient as any).getMetaData = jest.fn();
        const req = buildReq({);

        await externalController.startInsuranceApplication(req, buildRes());

        expect((ipaApiclient as any).getMetaData).not.toHaveBeenCalled();
        expect(createSpy).toHaveBeenCalled();
    });

it('leaves the contract number unset when metadata reports a non-zero result code', async
        const createSpy = arrangeCommonMocks();
        (ipaApiclient as any).getMetaData = jest.fn().mockResolvedValue({
            result: { code: 42 },
            payload: { contractNumber: 'C1234567' ,
        });
        const req = buildReq({ partnerCode: 'P123' });

        await externalController.startInsuranceApplication(req, buildRes());

        expect(req.body.partner.contractNumber).toBeUndefined();
        expect(createSpy).toHaveBeenCalled();
    });

    it('leaves the contract number unset when metadata omits it from the payload', async () => {
        const createSpy = arrangeCommonMocks();
        (ipaApiclient as any).getMetaData = jest.fn().mockResolvedValue({
            result: { code: o },
            payload: {},
        });
        const req = buildReq({ partnerCode: 'p123' });

        await externalController.startInsuranceApplication(req, buildRes());

        expect(req.body.partner.contractNumber).toBeUndefined();
        expect(createSpy).toHaveBeenCalled();
    });

it('returns a server error and does not start the application when metadata lookup fails',async ()=> {
        const createSpy = arrangeCommonMocks();
(ipaApiclient as any).getMetaData = jest.fn().mockRejectedValue(new Error('metadata unavailable'));
        const req = buildReq({ partnerCode: 'p123' });
        const res = buildRes();

        await externalController.startInsuranceApplication(reg, res);

        expect(res.status).toHaveBeenCalledwith(500);
        expect(createSpy).not.toHaveBeenCalled();
    });
});
