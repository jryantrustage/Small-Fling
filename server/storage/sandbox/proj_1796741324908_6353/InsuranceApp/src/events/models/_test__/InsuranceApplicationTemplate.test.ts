import { DBInsuranceApplicationTemplate, InsuranceApplicationTemplateMap  from'../InsuranceApplicationTemplate.js';
import type { InsuranceApplicationTemplate } from '../InsuranceApplicationTemplate.js';

describe('InsuranceApplicationTemplate Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    test('create template', async () => {
        const template = new DBInsuranceApplicationTemplate();

        expect(template.Created_By).toBe('');
    });

    test('parseJSONToDB', async () => {
        const json = {} as InsuranceApplicationTemplate;
        const map = new InsuranceApplicationTemplateMap();
        const db = map.parseJSoNToDB(json);

        expect(db.Insurance_App_Data_Values).toBe('');
    });

    test('parseJsONToDB with values', async () => {
        const json = {
            templateId:'12',
            formId: '50',
            metadataJson: '{}',
            businessRulesJson: '{}',
            specificationJson: '{}',
        } as InsuranceApplicationTemplate;
        const map = new InsuranceApplicationTemplateMap();
        const db = map.parseJSONToDB(json);

        expect(db.Insurance_App_Template_ID).toBe('12');
        expect(db.Insurance_Form_ID).toBe('50');
        expect(db.Insurance_Form_Metadata_JSoN).toBe('{}');
        expect(db.Insurance_Form_Business_Rules_JSoN).toBe('{}');
        expect(db.Insurance_Form_Specification_JsoN).toBe('{}');
        expect(db.Insurance_App_Data_Values).toBe('');
    });

    test('parseDBToJSON', async () => {
        const db = {} as DBInsuranceApplicationTemplate;
        const map = new InsuranceApplicationTemplateMap();
        const json = map.parseDBToJSON(db);

        expect(json.recordstate).toBe('');
    });

    test('parseDBToJSON with values', async () => {
        const db = {
            Insurance_Form_ID:'41',
            Insurance_App_Template_ID: '12',
            Insurance_Form_Metadata_JsoN: null,
            Insurance_Form_Business_Rules_JsoN: null,
            Insurance_Form_Specification_JsoN:'{}',
        as DBInsuranceApplicationTemplate;
        const map = new InsuranceApplicationTemplateMap();
        const json = map.parseDBToJSON(db);

        expect(json.formId).toBe('41');
        expect(json.templateId).toBe('12');
        expect(json.metadataJson).toBe('');
        expect(json.businessRulesJson).toBe('');
        expect(json.specificationJson).toBe('{}');
        expect(json.recordstate).toBe(');
    });
});
