import { DBInsuranceApplicationSegmentTemplate  from'../InsuranceApplicationSegmentTemplate.js';

describe('InsuranceApplicationSegmentTemplate Test Cases',() => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    test('create template', async () => {
        const template = new DBInsuranceApplicationSegmentTemplate();

        expect(template.Created_By).toBe('InsuranceAppTemplateService');
    });
});
