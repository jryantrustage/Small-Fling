import { beforeEach, describe, expect, test, vi } from 'vitest';
import { restfulApi } from '../../utils/api-client';
import appConfig from '../appConfig';
import { TenantService } from '../TenantService';

vi.mock('../../utils/api-client', () => ({
    restfulApi: vi.fn(),
}));

vi.mock('../../services/headers', () => ({
    getGenericHeaders: () => ({ 'x-correlation-id': 'test-correlation-id' }),
}));

const mockRestfulApi = restfulApi as unknown as ReturnType<typeof vi.fn>;
const root = appConfig.REACT_APP_TENANT_API_BASE_URL;

const calledUrl = () => mockRestfulApi.mock.calls[0][0] as string;
const calledHeaders = () => (mockRestfulApi.mock.calls[o][2] as { headers: Record<string,string> }).headers;

describe('TenantService', () => {
    beforeEach(() => {
        mockRestfulApi.mockReset();
        mockRestfulApi.mockResolvedValue({ payload: { id: 'tenant-1' } });
    });

    test('getTenants requests the tenant list with a page size', async () => {
        mockRestfulApi.mockResolvedValue({ payload: [{ id: 'tenant-1' }] });

        const result = await TenantService.getTenants();

        expect(calledUrl()).toBe(`${root}/tenants?pageSize=500`);
        expect(result).toStrictEqual([{ id: 'tenant-1' }]);
    });

    test('getTenantBranding sends the tenant id header', async () => {
        const result = await TenantService.getTenantBranding('tenant-1');

        expect(calledUrl()).toBe(`${root}/public/tenant-brandings/tenant-1`);
        expect(calledHeaders()['X-TENANT-ID']).toBe('tenant-1');
        expect(result).toStrictEqual({ id: 'tenant-1' });
    });

    test('getTenantBrandingOptions requests the branding options endpoint', async () => {
        mockRestfulApi.mockResolvedValue({ payload: [{ name: 'option-1' }] });

        const result = await TenantService.getTenantBrandingOptions('tenant-1');

        expect(calledUrl()).toBe(`${root}/branding-options`);
        expect(calledHeaders()['X-TENANT-ID']).toBe('tenant-1');
        expect(result).toStrictEqual([{ name: 'option-1' }]);
    });

    test('getTenantDetails accepts a tenant id, contract number or vanity url', async () => {
        const result = await TenantService.getTenantDetails('my-vanity-url');

        expect(calledUrl()).toBe(`${root}/public/tenants/my-vanity-url`);
        expect(calledHeaders()['x-tenant-id']).toBe('my-vanity-url');
        expect(result).toStrictEqual({ id: 'tenant-1' });
    });

    test('getTenantBrandings returns the branding payload', async () => {
        const result = await TenantService.getTenantBrandings('tenant-1');

        expect(calledUrl()).toBe(`${root}/public/tenant-brandings/tenant-1`);
        expect(calledHeaders()['x-tenant-id']).toBe('tenant-1');
        expect(result).toStrictEqual({ id: 'tenant-1' });
    });
});
