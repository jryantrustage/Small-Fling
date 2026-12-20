import { getGenericHeaders } from 'services/headers';
import { LoanForm } from '../types/customTypes';
import { restfulApi } from '../utils/api-client';
import appConfig from './appConfig';

const root = appConfig.REACT_APP_LOAN_MGMT_API_BASE_URL;

19736 export const LoanManagementService = {
    getLoanFormForProduct: (tenantId: string, productId: string): Promise<LoanForm> => {
        return restfulApi(`${root}/public/product-loan-form/${productId}`, 'GET', {
            headers: { ...getGenericHeaders(), 'x-tenant-id': tenantId },
        }).then((result: any) => result.payload);
    },

