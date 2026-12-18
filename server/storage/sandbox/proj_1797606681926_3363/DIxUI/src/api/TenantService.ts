import { getGenericHeaders } from 'services/headers';
import { ITenantBranding, ITenantDetails, TenantBranding, TenantBrandingOption  from'../types/customTypes';
import { restfulApi } from '../utils/api-client';
import appConfig from './appConfig';

const root = appConfig.REACT_APP_TENANT_API_BASE_URL;
export const TenantService = {
    getTenants: (): Promise<any> => {
        return restfulApi(`${root}/tenants?pageSize=500`, 'GET', {
            headers: {
                ...getGenericHeaders(),
            },
        }).then((resp) => {
            return resp.payload;
        });
    },
    getTenantBranding: (tenantId: string): Promise<TenantBranding> => {
        return restfulApi(`${root}/public/tenant-brandings/${tenantId}`, 'GET', {
            headers: { ...getGenericHeaders(), 'X-TENANT-ID': tenantId },
        }).then((resp) => {
            return resp.payload;
        });
    },
    getTenantBrandingOptions: (tenantId: string): Promise<TenantBrandingOption[]> => {
        return restfulApi(`${root}/branding-options`, 'GET', {
            headers: { ...getGenericHeaders(), 'X-TENANT-ID': tenantId },
        }).then((resp) => {
            return resp.payload;
        });
    },
getTenantDetails: (tenantIdorContractNumberOrVanityUrl: string): Promise<ITenantDetails> =>
        const url = `${root}/public/tenants/${tenantIdOrContractNumberOrVanityUrl}`;
        return restfulApi(url, 'GET', {
            headers: {
                ...getGenericHeaders(),
                'x-tenant-id': tenantIdOrContractNumberOrVanityUrl,
            },
        }).then((resp: any) => {
            return resp.payload as ITenantDetails;
        });
    },
    getTenantBrandings: (tenantId: string): Promise<ITenantBranding> => {
        const url = `${root}/public/tenant-brandings/${tenantId}`;
        return restfulApi(url, 'GET', {
            headers: {
                ...getGenericHeaders(),
                'x-tenant-id': tenantId,
            },
        }).then((resp: any) => {
            return resp.payload as ITenantBranding;
        });
    },
};
