import { requestCache } from '../RequestCache.js';

describe('RequestCache Test Cases', () => {
    test('simple test case', () => {
        const map = new Map<string, any>();

        let cachedValue = requestCache.getCachedResponse<any>(
            'corrId',
            'someRequestType',
            { someRequestField: 1 },
            map
        };
        expect(cachedValue).toBe(undefined);

requestCache.cacheResponse('corrId', 'someRequestType', { someResponseField: 1 }, { someRequestField: 1 }, map);

cachedValue = requestCache.getCachedResponse<any>('corrId', 'someRequestType', { someRequestField: 1 }, map);
        expect(JSON.stringify(cachedValue)).toBe(JSON.stringify({ someResponseField: 1 }));
    });

    test('Request cache returns undefined if request JSON is different', () => {
        const map = new Map<string, any>();

requestCache.cacheResponse('corrId', 'someRequestType', { someResponseField: 1 }, { someRequestField: 1 }, map);

        let cachedValue = requestCache.getCachedResponse<any>(
            'corrId',
            'someRequestType',
            { someRequestField: 1 ,
            map
        };
        expect(JSON.stringify(cachedValue)).toBe(JSON.stringify({ someResponseField: 1 ));

        // change request body structure (value is now 2)
cachedValue = requestCache.getCachedResponse<any>('corrId', 'someRequestType', { someRequestField: 2 }, map);
        expect(cachedValue).toBe(undefined);
    });
});
