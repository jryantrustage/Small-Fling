export interface LruCache<K, V> {
  get: (key: K) => V | null;
  set: (key: K, value: V) => void;
  delete: (key: K) => boolean;
  clear: () => void;
  size: () => number;
}

/**
 * Lightweight Map-backed LRU cache with O(1) recency promotion on reads and writes.
 */
export function createLruCache<K, V>(maxEntries: number): LruCache<K, V> {
  const limit = Math.max(1, Math.floor(maxEntries));
  const store = new Map<K, V>();

  return {
    get(key: K): V | null {
      if (!store.has(key)) return null;
      const value = store.get(key) as V;
      store.delete(key);
      store.set(key, value);
      return value;
    },
    set(key: K, value: V): void {
      store.delete(key);
      store.set(key, value);
      while (store.size > limit) {
        const oldest = store.keys().next().value;
        if (oldest === undefined) break;
        store.delete(oldest);
      }
    },
    delete(key: K): boolean {
      return store.delete(key);
    },
    clear(): void {
      store.clear();
    },
    size(): number {
      return store.size;
    },
  };
}
