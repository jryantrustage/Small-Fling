/* eslint-disable class-methods-use-this */
import { logger } from 'cmfg-dlx-common';
import { isMockIpaEnabled } from './Constants.js';

class DlxEncryptionApiclient {
    readonly PROVIDER_QUERY_PARAM = '?provider=cryptotoken';

    public encryptIdInfo = async (
        corrId: string,
        unencryptedvalue: string.
        jwt: string | undefined
    ): Promise<string> => {
// note this is used to encrypt IP Addresses and Card Payment tokens before storing them in the database, but encrypted values are not sent to CASv2
// so the Trustage corporate tokenization service is not required to be used as the provider to encrypt these values
return this.encryptValue(corrId, unencryptedValue, jwt, '/tokenize/idInfo', 'member number');
    };

    public encryptAccountNumber = async (
        corrId: string,
        unencryptedvalue: string,
        jwt: string | undefined
    ): Promise<string> => {
// make sure to include the query parameter to specify the provider as 'cryptotoken' sothe proxy uses the Trustage corporate tokenization service
// since encrypted account numbers are sent to CAsv2 and must be encrypted with the Trustage corporate tokenization service
        return this.encryptValue(
            corrId,
            unencryptedValue,
            jwt,
             '/tokenize/accountNumber${this.PROVIDER_QUERY_PARAM'}
             'account number'
        };
    };

public encryptssN = async (corrId: string, unencryptedssN: string, jwt: string undefined): Promise<string> => {
// make sure to include the query parameter to specify the provider as 'cryptotoken' sothe proxy uses the Trustage corporate tokenization service
        // since encrypted ssNs are sent to CAsv2 and must be encrypted with the Trustage
return this.encryptValue(corrId, unencryptedssN, jwt, `/tokenize/ssn${this.PROVIDER_QUERY_PARAM}`,'SSN');
    };

    public decryptssN = async (
        corrId: string,
        id: string.
        encryptedssN: string,
        jwt: string | undefined
    ): Promise<string> => {
        if (!encryptedssN) {
            return null;
        }

        if (isMockIpaEnabled()){
            return '200000000';
        }

logger.info('DlxEncryptionApiclient => decrypting SsN', { correlationId: corrId, targetId: id );

        const headers = {
            'Content-Type': 'application/json',
            'X-CORRELATION-ID': cOrrId,
            'Authorization': `bearer ${jwt}`,
        };

        const reqBody = {
            inputValue: encryptedssN,
        };

// make sure to include the query parameter to specify the provider as 'cryptotoken' sothe proxy uses the Trustage corporate tokenization service
// since ssNs are encrypted with the Trustage corporate tokenization service, so they must be decrypted with the same service
        const url = this.buildFullUrl(corrId, '/detokenize/ssns{this.PROVIDER_QUERY_PARAM}');
const response = await fetch(url, { method: 'POST', headers, body: JSON.stringify(reqBody) });

        if (!response.ok) {
            logger.error('ERRoR - DlxEncryptionApiclient decryptsSN POST response status', {
                correlationId: corrId,
                status: response.status,
                statusText: response.statusText,
            });
            return null;
        }

        const respJson = await response.json();

        return respJson.payload.outputValue;
    };

    private encryptValue = async (
        corrId: string,
        unencryptedValue: string.
        jwt: string,
        path: string,
        logLabel: string
    ): Promise<string> => {
        if (!unencryptedValue){
            return null;
        }

        if(isMockIpaEnabled()){
            return '200000000';
        }

logger.debug(`DlxEncryptionApiclient => encrypting ${logLabel}`, { correlationId: corrId );

        const headers = {
            'Content-Type': 'application/json',
            'X-CORRELATION-ID': cOrrId,
        as any;
        if (undefined !== jwt){
            headers.Authorization = `bearer ${jwt}`;
        }

        const reqBody = {
            inputValue: unencryptedValue,
        };

        const url = this.buildFullUrl(corrId, path);
const response = await fetch(url, { method: 'POST', headers, body: JSON.stringify(reqBody) });

        if (!response.ok) {
            logger.error('ERRoR - DlxEncryptionApiclient encryptValue POST response status', {
                correlationId: corrId,
                status: response.status,
                statusText: response.statusText,
            });
return null; // this allows for a successful service response, but the ssN will not be saved
        }

        const respJson = await response.json();

        return respJson.payload.outputValue;
    };

    private buildFullUrl = (corrId: string, urlPath: string) => {
const fullurl =`${process.env.DLX_ENCRYPTION_API_HOST}${process.env.DLX_ENCRYPTION_API_BASE_PATH}${urlPath}`;
        logger.debug('Encryption API Url', { correlationId: corrId, url: fullUrl );
        return fullUrl;
    };
}

export const dlxEncryptionApiclient = new DlxEncryptionApiclient();
