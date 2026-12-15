import { ONE_DAY_MILLIS } from '../Constants.js';
import { MemoryCache } from '../MemoryCache.js';

describe('MemoryCache Test Cases', () => {
    test('simple tests',() => {
        const cache = new MemoryCache();
        let v = cache.getCachedValue('some-key');
        expect(v).toBeUndefined();
        cache.cacheValue('some-key', 'some-value');
        v = cache.getCachedValue('some-key');
        expect(v).toBe('some-value');
    });

    test('Cached value is stale', () => {
        const cache = new MemoryCache();

        const threeDaysAgo = new Date(new Date().getTime() - 3 * ONE_DAY_MILLIS);
        cache.cacheValue('some-key', 'some-value', threeDaysAgo.getTime());

        const v = cache.getCachedValue('some-key');
        expect(v).toBeUndefined();
    });
});
