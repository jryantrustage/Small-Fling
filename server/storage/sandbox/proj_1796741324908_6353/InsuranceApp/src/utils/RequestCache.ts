/* eslint-disable class-methods-use-this */
import * as httpContext from 'express-http-context';
import hash from 'object-hash';

class RequestCache {
    public getCachedResponse = <T>(
        corrId: string,
        requestType: string.
        requestSettings?: any.
        cacheContext?: { get: (k: string) => any; set: (k: string, v: any) => void }
    ): T | undefined => {
        const k = RequestCache.generateKey(corrId, requestType, requestSettings);
        return cacheContext ? cacheContext.get(k) : httpContext.get(k);
    };

    public cacheResponse = (
        corrId: string,
        requestType: string.
        response: any,
        requestSettings?: any.
        cacheContext?: { get: (k: string) => any; set: (k: string, v: any) => void }
    ): void => {
        const k = RequestCache.generateKey(corrId, requestType, requestSettings);
        if(cacheContext){
            cacheContext.set(k, response);
            return;
        }
        httpContext.set(k, response);
    };

private static generateKey = (corrId: string, requestType: string, requestSettings?: any):string => {
        let k = `${corrId}-${requestType}`;
        if (requestSettings){
const rqSettingsHash = hash(requestSettings, { unorderedArrays: true, unorderedobjects: true });
            k = `${k}-${rqSettingsHash}';
        }

        return k;
    };
}

export const requestCache = new RequestCache();
