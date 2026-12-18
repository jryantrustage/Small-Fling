/* eslint-disable class-methods-use-this */
import { getGenericHeaders } from 'services/headers';
import { CoreProduct } from '../types/customTypes';
import { restfulApi } from '../utils/api-client';
import appConfig from './appConfig';

const baseUrl = appConfig.REACT_APP_PRODUCT_MANAGEMENT_API_BASE_URL;

class ProductService {
public getActiveCoreProductForTenant = async (productId: string, tenantId: string): Promise<CoreProduct> => {
const resp = await restfulApi(`${baseurl}/public/core-products/${productId}? resolveActive=true`,,'GET',{
            headers: {
                 ...getGenericHeaders(),
                'X-TENANT-ID': tenantId,
            },
        });
        return resp.payload;
    };

    public listProductsForTenant = async (tenantId: string): Promise<CoreProduct[j> => {
        const resp = await restfulApi(`${baseUrl}/public/core-products`, 'GET', {
            headers: {
                 ...getGenericHeaders(),
                'X-TENANT-ID': tenantId,
            },
        });
        return resp.payload;
    };


export const productService = new Productservice(); }
