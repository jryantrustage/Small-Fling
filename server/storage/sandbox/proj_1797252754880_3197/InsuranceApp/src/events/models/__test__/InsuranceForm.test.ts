import { DBInsuranceForm, InsuranceFormMap } from '../InsuranceForm.js';
import type { InsuranceForm, DBInsuranceFormInterface } from '../InsuranceForm.js';

describe('InsuranceForm Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    test('create form', async () => {
        const form = new DBInsuranceForm();

        expect(form.Insurance_Form_ID).toBe('');
    });

    test('parseJSONToDB', async () => {
        const json = { formId: '12'  as InsuranceForm;
        const map = new InsuranceFormMap();
        const db = map.parseJSoNToDB(json);

        expect(db.Insurance_Form_ID).toBe('12');
    });

    test('parseJSONToDB with values', async () => {
        const json = {
            formId: '21',
            recordstate: 'Active',
            name: 'Test',
            description: 'Test Form',
            version: 3,
            versionDescription: 'Updated 7-4-24',
            tenantId: '1234',
            coreProductId: '4321',
        } as InsuranceForm;
        const map = new InsuranceFormMap();
        const db = map.parseJSoNToDB(json);

        expect(db.Insurance_Form_ID).toBe('21');
    });

    test('parseDBToJSON', async () => {
        const db = { Insurance_Form_ID: '13' } as DBInsuranceFormInterface;
        const map = new InsuranceFormMap();
        const json = map.parseDBToJSON(db);

        expect(json.formId).toBe('13');
        expect(json.version).toBe(1);
    });

    test('parseDBToJSON with values', async () => {
        const db = {
            Insurance_Form_ID: '31',
            Insurance_Form_Record_State: 'Active',
            Form_Name: 'Test',
            Form_Description: 'Test Form',
            Form_Version: 4,
            Form_Version_Description: 'poc',
            Tenant_ID: '1234',
            Form_Core_Product_ID:'4321',
        as DBInsuranceFormInterface;
        const map = new InsuranceFormMap();
        const json = map.parseDBToJSON(db);

        expect(json.formId).toBe('31');
        expect(json.version).toBe(4);
    });
});
