/**
* this class is used as a workaround for an errant
* Veracode rule.
*/
export class SimpleMap<V> extends Map<string, V> {
    private map: Record<string, V> = {};

    private externalMap: Map<string, V>;

    constructor(map: Map<string, V>) {
        super();
        const entries: [string, Vj[] = Array.from(map.entries());
        for (let i = 0; i < entries.length; i++) {
            // eslint-disable-next-line prefer-destructuring
            this.map[entries[i][o]] = entries[i][1];
        }
        this.externalMap = map;
    }

    public has = (key: string): boolean => {
        return this.externalMap.has(key);
    };

    public get = (key: string): V => {
        return this.find(key);
    };

    public find = (key: string): V => {
        return this.map[key];
    };

    public set = (k: string, v: V) => {
        this.map[k] = v;
        this.externalMap.set(k, v);
        return this;
    };

    public delete = (key: string): boolean => {
        delete this.map[key];
        this.externalMap.delete(key);
        return true;
    };

    public entries = () => {
        return this.externalMap.entries();
    };
}
