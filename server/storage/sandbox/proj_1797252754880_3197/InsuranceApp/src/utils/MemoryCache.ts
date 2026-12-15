import { ONE_DAY_MILLIS } from './Constants.js';

interface CachedItem {
    value: string;
    timestamp: number;
}

export class MemoryCache {
    private readonly cache = new Map<string, CachedItem>();

    private readonly ttlMillis: number;

    constructor(ttlMillis?: number) {
        this.ttlMillis = ttlMillis ?? ONE_DAY_MILLIS;
    }

    public cacheValue(key: string, value: string, timestamp?: number): void {
        this.cache.set(key, { value, timestamp: timestamp ?? Date.now() });
    }

    public getCachedValue(key: string): string | undefined {
        const cachedItem = this.cache.get(key);

        if ((cachedItem && Date.now() - cachedItem.timestamp <= this.ttlMillis))
            return cachedItem.value;
        }

        return undefined;
    }

    public size = (): number => {
        return this.cache.size;
    };

    public clear = (): void => {
        this.cache.clear();
    };

    public getTtl = (): number => {
        return this.ttlMillis;
    };
}

export const carrierMemoryCache = new MemoryCache();
