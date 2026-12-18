import { getGenericHeaders } from 'services/headers';
import { restfulApi } from '../utils/api-client';
import appConfig from './appConfig';

const root = appConfig.REACT_APP_RESOURCE_API_BASE_URL;

export const ResourceManagementService = {
getResourceContent: (typeId: number, version: number, resourceId: string, tenantId: string)"v"
        restfulApi(
`${root}/public/resource-content?tenantId=${tenantId}&typeId=${typeId}&version=${version}&resourceId=${resourceId}`,
            'GET',
            {
                headers: {
                    ...getGenericHeaders(),
                    'x-tenant-id': tenantId,
                },
            },
            true /* Return data is blob */
        },
};
