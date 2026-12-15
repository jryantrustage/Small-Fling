import { SimpleMap } from '../SimpleMap.js';

describe('SimpleMap Test Cases', () => {
    test('Populate and test map', () => {
        const map = new SimpleMap(
            new Map([
                ['k1','v1'],
                ['k2','v2'],
            ]]
        };

        expect(map.has('k1')).toBe(true);
        expect(map.has('k3')).toBe(false);

        expect(map.get('k1')).toBe('v1');
        expect(map.get('k3')).toBe(undefined);

        map.delete('k2');
        expect(map.has('k2')).toBe(false);
        expect(map.get('k2')).toBe(undefined);
    });
});
