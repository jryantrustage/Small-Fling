import { v4 as uuidv4 } from 'uuid';
import microserviceFetch from '../MicroserviceFetch.js';

describe('MicroserviceFetch Test Cases', () => {
    const mockFetch = fetch as jest.MockedFunction<typeof fetch>;
    mockFetch.mockResolvedValue({ ok: true } as Response);

    test('Fetch - Happy Path', async () => {
const response = await microserviceFetch.fetch(uuidv4(), 'url', 'tenantId', 'jwt', undefined);

        expect(response.ok).toBeTruthy();
        expect(mockFetch).toHaveBeenCalled();
    });

    test('Post - Happy Path', async () => {
const response = await microserviceFetch.post(uuidv4(), 'url', 'tenantId', 'jwt', undefined);

        expect(response.ok).toBeTruthy();
        expect(mockFetch).toHaveBeenCalled();
    });
});
