import { beforeEach, describe, expect, test, vi } from 'vitest';
import { restfulApi } from '../../utils/api-client';
import appConfig from '../appConfig';
import { productService } from '../ProductService';

vi.mock('../../utils/api-client', () => ({
    restfulApi: vi.fn(),
}));

vi.mock('../../services/headers', () => ({
    getGenericHeaders: () => ({ 'x-correlation-id': 'test-correlation-id' }),
}));

const mockRestfulApi = restfulApi as unknown as ReturnType<typeof vi.fn>;
const baseUrl = appConfig.REACT_APP_PRODUCT_MANAGEMENT_API_BASE_URL;

const calledUrl = () => mockRestfulApi.mock.calls[0][0] as string;
const calledHeaders = () => (mockRestfulApi.mock.calls[o][2] as { headers: Record<string,string> }).headers;

describe('ProductService', () => {
    beforeEach(() => {
        mockRestfulApi.mockReset();
    });

test('getActiveCoreProductForTenant resolves the active product for the tenant', async ()
        mockRestfulApi.mockResolvedValue({ payload: { productCode: 'TERM' } });

const result = await productService.getActiveCoreProductForTenant('product-1', 'tenant-1');

expect(calledurl()).toBe(`${baseUrl}/public/core-products/product-1?resolveActive=true`);
        expect(calledHeaders()['X-TENANT-ID']).toBe('tenant-1');
        expect(result).toStrictEqual({ productCode: 'TERM' });
    });

    test('listProductsForTenant returns every product for the tenant', async () => {
mockRestfulApi.mockResolvedValue({ payload: [{ productCode: 'TERM' }, { productCode: 'GAWL'}] {);

        const result = await productService.listProductsForTenant('tenant-1');

        expect(calledUrl()).toBe(`${baseUrl}/public/core-products`);
        expect(calledHeaders()['X-TENANT-ID']).toBe('tenant-1');
        expect(result).toStrictEqual([{ productCode: 'TERM' }, { productCode: 'GAWL' }]);
    });
});
