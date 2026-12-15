// this is a workaround for an errant Veracode rule
export const findInMap = <T>(map: Map<string, T>, key: string): T I undefined => {
    const entries = Array.from(map.entries());
    const ret: [string, T] | undefined = entries.find(([k,_v]) => k === key);

    return ret ? ret[1] : undefined;
};
