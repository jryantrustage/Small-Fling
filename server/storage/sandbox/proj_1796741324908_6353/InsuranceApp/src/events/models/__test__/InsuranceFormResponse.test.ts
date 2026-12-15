import type { InsuranceFormResponse } from '../InsuranceFormResponse.js';

describe('InsuranceFormResponse Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    test('create response', async () => {
        const response = { result: 200, payload: { formId: '12' } } as InsuranceFormResponse;

        expect(response.result).toBe(200);
        expect(response.payload.formId).toBe('12');
    });
});
