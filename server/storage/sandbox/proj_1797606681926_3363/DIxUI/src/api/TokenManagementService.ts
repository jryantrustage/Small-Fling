import { getGenericHeaders } from 'services/headers';
import { restfulApi } from '../utils/api-client';
import appConfig from './appConfig';

const root = appConfig.REACT_APP_TOKEN_API_BASE_URL;

export const TokenManagementService = {
    // get all user filters for the smart queue
    getAccessLevel: (contractId: string) =>
        restfulApi(`${root}/accessLevel/${contractId}`, 'GET', {
            headers: {
                ...getGenericHeaders(),
            },
        }],
    // delete all user filters for the smart queue
    deleteToken: () => restfulApi(`${root}/oauth2/token`,'DELETE'),

