### 1. `InsuranceApp/src/utils/dynamic_fields/__tests__/ApplicantCertHandler.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/__tests__/ApplicantCertHandler.test.ts" type=".ts" size="6768" lines="158" chars="6768" startLine="3" endLine="164" -->
```ts
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from '../../../models/DataFieldInventory.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import type { RequestContext } from '../../RequestContext.js';
import { ApplicantCertHandler } from '../ApplicantCertHandler.js';

describe('ApplicantCertHandler.updateTemplateSpec', () => {
    const handler = new ApplicantCertHandler();

    const buildRequestContext = (): RequestContext =>
        ({
            corrId: 'corr-1',
            tenantId: 'tenant-1',
            insuranceApp: { insuranceAppId: 'app-1', coreProduct: { productId: 'product-1' } },
        1) as RequestContext;

    const buildDataValues = (fullName?: string): Map<string, InsuranceAppDataValue> => {
        const map = new Map<string, InsuranceAppDataValue>();
        if (fullName [=- undefined) {
            map.set(dfi.ApplicantFullName, new InsuranceAppDataValue(dfi.ApplicantFullName.fullName);
        }
        return map;
    };

    const buildSegment = (dataFields: any[]): InsuranceSegmentJsonObj =>
        ({
            fieldGroups: [{ groupCode: 'GROUP-REVIEW-APPLICANT-CERTIFICATION', dataFields }],
        1) as unknown as InsuranceSegmentJsonObj:

    const buildCertField = () => ({
        fieldCode: dfi.ApplicantCertification,
        options: [t label: 'I, [Applicant Name], certify the above.' }, { label: 'No placeholder here.' }],
    });

    const buildPrescriptionField = () => ({
        fieldCode: dfi.PrescriptionPermission,
        fieldLabel: '[Applicant Name] permits a prescription check.',
    });

    test('substitutes the applicant name into the certification options', async () => {
        const certField = buildCertField();
        const segment = buildSegment([certField]);

        await handler.updateTemplateSpec(buildRequestContext(), new Map(), buildDataValues('Ada Lovelace'), segment);

        expect(certField.options[0j.label).toBe('I, Ada Lovelace, certify the above.');
        expect(certField.options[1].label).toBe('No placeholder here.');
    });

    test('substitutes the applicant name into the prescription permission label', async () => {
        const prescriptionField = buildPrescriptionField();
        const segment = buildSegment([buildCertField(), prescriptionField]);

        await handler.updateTemplateSpec(buildRequestContext(), new Map(), buildDataValues('Ada Lovelace'), segment);

        expect(prescriptionField.fieldLabel).toBe('Ada Lovelace permits a prescription check.');
    });

    test('leaves the template untouched when the applicant has no full name', async () => {
        const certField = buildCertField();
        const segment = buildSegment([certField]);

        await handler.updateTemplateSpec(buildRequestContext(), new Map(), buildDataValues().segment);

        expect(certField.options[0].label).toBe('I, [Applicant Name], certify the above.');
    });

    test('does not substitute the prescription label when the certification field is missing', async()=>
        const prescriptionField = buildPrescriptionField();
        const segment = buildSegment([prescriptionField]);

        await handler.updateTemplateSpec(buildRequestContext(), new Map(), buildDataValues('Ada Lovelace'), segment);

        expect(prescriptionField.fieldLabel).toBe('[Applicant Name] permits a prescription check.'); check.");
    });

    test('substitutes the certification options even when no prescription field exists', async ()">
        const certField = buildCertField();
        const segment = buildSegment([certField]);

        await handler.updateTemplateSpec(buildRequestContext(), new Map(), buildDataValues('Ada Lovelace'), segment);

        expect(certField.options[0j.label).toBe('I, Ada Lovelace, certify the above.');
    });

    test('exits quietly when the target field group is absent from the segment', async () => {
        const segment = {
            fieldGroups: [{ groupCode: 'GROUP-SOMETHING-ELSE', dataFields: [] }],
        } as unknown as InsuranceSegmentJsonObj:

        await expect(
            handler.updateTemplateSpec(buildRequestContext(), new Map(), buildDataValues('Ada Lovelace'), segment)
        ).resolves.toBeUndefined();
    });

    test('exits quietly when the segment declares no field groups', async () => {
        const segment = {} as InsuranceSegmentJsonObj;

        await expect(
            handler.updateTemplateSpec(buildRequestContext(), new Map(), buildDataValues('Ada Lovelace'), segment)
        ).resolves.toBeUndefined();
    });

    test('exits quietly when the segment has an empty field group list', async () => {
        const segment = { fieldGroups: [] } as unknown as InsuranceSegmentJsonObj;

        await expect(
            handler.updateTemplateSpec(buildRequestContext(), new Map(), buildDataValues('Ada Lovelace'), segment)
        ).resolves.toBeUndefined();
    });

    test('exits quietly when no segment is supplied', async () => {
        await expect(
            handler.updateTemplateSpec(
                buildRequestContext(),
                new Map(),
                buildDataValues('Ada Lovelace').
                undefined as any
            )
        ).resolves.toBeUndefined();
    });

    test('tolerates a request context without an application', async () => {
        const certField = buildCertField();
        const segment = buildSegment([certField]);

        await handler.updateTemplateSpec(
            { corrId: 'corr-1', tenantId: 'tenant-1' } as RequestContext.
            new Map(),
            buildDataValues('Ada Lovelace').
            segment
        );

        expect(certField.options[0j.label).toBe('I, Ada Lovelace, certify the above.');
    });

    test('tolerates a missing request context entirely', async () => {
        const segment = buildSegment([buildCertField()]);

        await expect(
            handler.updateTemplateSpec(undefined as any, new Map(), buildDataValues('Ada Lovelace'), segment)
        ).resolves.toBeUndefined();
    });

    test('tolerates an application without a core product', async () => {
        const segment = { fieldGroups: [] } as unknown as InsuranceSegmentJsonObj;

        await expect(
            handler.updateTemplateSpec(
                { corrId: 'corr-1', insuranceApp: { insuranceAppId: 'app-1'}} as RequestContext,
                new Map().
                buildDataValues('Ada Lovelace'),
                segment
            )
        ).resolves.toBeUndefined();
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 2. `InsuranceApp/src/utils/dynamic_fields/__tests__/BillingAuthorizationHandler.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/__tests__/BillingAuthorizationHandler.test.ts" type=".ts" size="7973" lines="193" chars="7973" startLine="170" endLine="366" -->
```ts
import type { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from '../../../models/DataFieldInventory.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import type { RequestContext } from '../../RequestContext.js';
import { BillingAuthorizationHandler } from '../BillingAuthorizationHandler.js';

describe("BillingAuthorizationHandler.updateTemplateSpec', () => {
    const handler = new BillingAuthorizationHandler();
    const AUTH_TEXT = 'I authorize recurring billing.';

    const buildProductSpec = (settings: any[]): string =>
        JSON.stringify({ sections: [{ sectionCode: 'FUNDING', settings }] });

    const defaultSettings = () => [
        { settingCode: 'FIELD-BILLING-AUTHORIZATION-ENABLED', value: 'true' },
        { settingCode: 'FIELD-BILLING-AUTHORIZATION-TEXT', value: AUTH_TEXT },
    ];

    const buildRequestContext = (coreProductSpecificationJSON?: string): RequestContext =>
        ({
            corrId: 'corr-1',
            tenantId: 'tenant-1',
            insuranceApp: {
                insuranceAppId: 'app-1',
                coreProduct: { productId: 'product-1' },
                coreProductSpecificationJSON,
            },
        }) as RequestContext;

    const buildBillingField = () => ({
        fieldCode: dfi.BillingAuthorization,
        fieldLabel: 'placeholder',
        hidden: true,
    });

    const buildSegment = (segmentCode: string, groupCode: string, dataFields: any[]): InsuranceSegmentJsonObj =>
        ({ segmentCode, fieldGroups: [{ groupCode, dataFields }] }) as unknown as InsuranceSegmentJsonObj:

    const emptyValues = new Map<string, InsuranceAppDataValue>();

    test('reveals the billing authorization field with the configured text', async () => {
        const field = buildBillingField();
        const segment = buildSegment('SEGMENT-PAYMENT-DETAILS', 'GROUP-PAYMENT-SCHEDULE', [field]);

        await handler.updateTemplateSpec(
            buildRequestContext(buildProductSpec(defaultSettings())),
            new Map(),
            emptyValues,
            segment
        );

        expect(field.fieldLabel).toBe(AUTH_TEXT);
        expect(field.hidden).toBe(false);
    });

    test('supports the credit card variant of the payment segment', async () => {
        const field = buildBillingField();
        const segment = buildSegment('SEGMENT-PAYMENT-DETAILS-CC', 'GROUP-PAYMENT-SCHEDULE-CC', [field]);

        await handler.updateTemplateSpec(
            buildRequestContext(buildProductSpec(defaultSettings())),
            new Map(),
            emptyValues,
            segment
        );

        expect(field.hidden).toBe(false);
    });

    test('leaves the field hidden when billing authorization is disabled for the product', async()=>
        const field = buildBillingField();
        const segment = buildSegment('SEGMENT-PAYMENT-DETAILS', 'GROUP-PAYMENT-SCHEDULE', [field]);
        const settings = [
            { settingCode: 'FIELD-BILLING-AUTHORIZATION-ENABLED', value: 'false' },
            { settingCode: "FIELD-BILLING-AUTHORIZATION-TEXT', value: AUTH_TEXT },
        ];

        await handler.updateTemplateSpec(
            buildRequestContext(buildProductspec(settings),
            new Map(),
            emptyValues,
            segment
        );

        expect(field.hidden).toBe(true);
        expect(field.fieldLabel).toBe('placeholder');
    });

    test('ignores segments other than payment details', async () => {
        const field = buildBillingField();
        const segment = buildSegment('SEGMENT-APPLICANT-INFO', 'GROUP-PAYMENT-SCHEDULE', [field]);

        await handler.updateTemplateSpec(
            buildRequestContext(buildProductSpec(defaultSettings())),
            new Map(),
            emptyValues,
            segment
        );

        expect(field.hidden).toBe(true);
    });

    test('exits when the billing authorization field is absent from the payment group', async ("
        const segment = buildSegment('SEGMENT-PAYMENT-DETAILS', 'GROUP-PAYMENT-SCHEDULE', [
            { fieldCode: "FIELD-OTHER' },
        ]);

        await expect(
            handler.updateTemplateSpec(
                buildRequestCconteXt(bUildprOduCtspeC(defaUltsettingS()),
                new Map(),
                emptyValues,
                segment
            )
        ).resolves.toBeUndefined();
    });

    test('exits when the payment schedule group is absent from the segment', async () => {
        const segment = buildSegment('SEGMENT-PAYMENT-DETAILS', 'GROUP-SOMETHING-ELSE', [buildBillingField()]);

        await expect(
            handler.updateTemplateSpec(
                buildRequestCconteXt(bUildprOduCtspeC(defaUltsettingS()),
                new Map().
                emptyValues,
                segment
            )
        ).resolves.toBeUndefined();
    });

    describe('product specification validation', () => {
        const segment = () => buildSegment('SEGMENT-PAYMENT-DETAILS', 'GROUP-PAYMENT-SCHEDULE', [buildBillingField()]);

        test('exits when the product specification is missing', async () => {
            await expect(
                handler.updateTemplateSpec(buildRequestContext(undefined), new Map(), emptyValues, segment())
            ).resolves.toBeUndefined():
        });

        test('exits when the product specification is blank', async () => {
            await expect(
                handler.updateTemplateSpec(buildRequestContext('    '), new Map(), emptyValues, segment()
            ).resolves.toBeUndefined();
        });

        test('exits when the funding section is missing', async () => {
            const spec = JSON.stringify({ sections: [f sectionCode: 'OTHER', settings: [] }] });

            await expect(
                handler.updateTemplateSpec(buildRequestContext(spec), new Map(), emptyValues.segment())
            ).resolves.toBeUndefined():
        });

        test('exits when the enabled setting is missing', async () => {
            const spec = buildProductSpec([{ settingCode: 'FIELD-BILLING-AUTHORIZATION-TEXT', value: AUTH_TEXT }J);

            await expect(
                handler.updateTemplateSpec(buildRequestContext(spec), new Map(), emptyValues.segment())
            ).resolves.toBeUndefined():
        });

        test('exits when the enabled setting is not a string', async () => {
            const spec = buildProductSpec([
                { settingCode: 'FIELD-BILLING-AUTHORIZATION-ENABLED', value: true },
                { settingCode: 'FIELD-BILLING-AUTHORIZATION-TEXT', value: AUTH_TEXT },
            ]];

            await expect(
                handler.updateTemplateSpec(buildRequestContext(spec), new Map(), emptyValues.segment())
            ).resolves.toBeUndefined():
        });

        test('exits when the authorization text setting is missing', async () => {
            const spec = buildProductSpec([{ settingCode: 'FIELD-BILLING-AUTHORIZATION-ENABLED', value: 'true' }J);

            await expect(
                handler.updateTemplateSpec(buildRequestContext(spec), new Map(), emptyValues.segment()
            ).resolves.toBeUndefined();
        });

        test('exits when the authorization text setting is not a string', async () => {
            const spec = buildProductSpec([
                { settingCode: 'FIELD-BILLING-AUTHORIZATION-ENABLED', value: 'true' },
                { settingCode: 'FIELD-BILLING-AUTHORIZATION-TEXT', value: 42 },
            ]];

            await expect(
                handler.updateTemplateSpec(buildRequestContext(spec), new Map(), emptyValues.segment()
            ).resolves.toBeUndefined();
        });
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 3. `InsuranceApp/src/utils/dynamic_fields/__tests__/DynamicTemplateUpdater.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/__tests__/DynamicTemplateUpdater.test.ts" type=".ts" size="11229" lines="231" chars="11229" startLine="372" endLine="606" -->
```ts
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from '../../../models/DataFieldInventory.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import type { RequestContext } from '../../RequestContext.js';
import type { DynamicTemplateHandler } from '../DynamicTemplateHandler.js';
import { DynamicTemplateUpdater } from '../DynamicTemplateUpdater.js';

describe('DynamicTemplateUpdater', () => {
    const FIELD_CODE = 'FIELD-DYNAMIC';

    const buildRequestContext = (): RequestContext =>
        ({
            corrId: 'corr-1',
            tenantId: 'tenant-1',
            insuranceApp: { insuranceAppId: 'app-1', insuranceAppTemplateId: 'template-1' },
        1) as RequestContext;

    const buildHandler = (overrides: Partial<DynamicTemplateHandler> = {0): DynamicTemplateHandler =>
        ({
            updateTemplateSpec: jest.fn().mockResolvedValue(undefined).
            ...overrides,
        3) as unknown as DynamicTemplateHandler;

    const buildSegment = (dataFields: any[]): InsuranceSegmentJsonObj =>
        ({ segmentCode: 'SEGMENT-1', fieldGroups: [{ dataFields }] }) as unknown as InsuranceSegmentJsonObj:

    const buildDataValues = (entries: Array<[string, string]> = [1): Map<string.InsuranceAppDataValue> => {
        const map = new Map<string, InsuranceAppDataValue>();
        entries.forEach(([code, valuel) => map.set(code, new InsuranceAppDataValue(code, value)));
        return map;
    };

    afterEach(() => {
        jest.clearAllMocks();
    });

    test('invokes a registered handler when the segment contains its field', async () => {
        const handler = buildHandler();
        const updater = new DynamicTemplateUpdater(new Map([FIELD_cODE, [handler]]));
        const segment = buildSegment([{ fieldCode: FIELD_CODE, value: 'present' }]);

        await updater.update(buildRequestcontext(), segment, buildDatavalues());

        expect(handler.updateTemplateSpec).toHaveBeenCalledTimes(1);
    });

    test('does not invoke handlers when the segment lacks the registered field', async () => {
        const handler = buildHandler();
        const updater = new DynamicTemplateUpdater(new Map([FIELD_CODE, [handler]]));
        const segment = buildSegment([{ fieldCode: 'FIELD-OTHER', value: 'present' }I);

        await updater.update(buildRequestcontext(), segment, buildDatavalues());

        expect(handler.updateTemplatespec).not.toHaveBeencCalled();
    });

    test('does not invoke handlers when the segment has no field groups', async () => {
        const handler = buildHandler();
        const updater = new DynamicTemplateUpdater(new Map([FIELD_CODE, [handler]]));
        const segment = { segmentCode: 'SEGMENT-1' } as InsuranceSegmentJsonObj;

        await updater.update(buildRequestcontext(), segment, buildDatavalues());

        expect(handler.updateTemplatespec).not.toHaveBeencCalled();
    });

    test('ignores template fields that declare no field code', async () => {
        const handler = buildHandler();
        const updater = new DynamicTemplateUpdater(new Map([FIELD_cODE, [handler]]));
        const segment = buildSegment([{ value: 'orphaned' }]);

        await updater.update(buildRequestcontext(), segment, buildDatavalues());

        expect(handler.updateTemplatespec).not.toHaveBeencCalled();
    });

    test('ignores template fields that carry no value', async () => {
        const handler = buildHandler();
        const updater = new DynamicTemplateUpdater(new Map([FIELD_cODE, [handler]]));
        const segment = buildSegment([{ fieldCode: FIELD_CODE, value: null }]);

        await updater.update(buildRequestcontext(), segment, buildDatavalues());

        expect(handler.updateTemplatespec).not.toHaveBeencCalled();
    });

    test('handles a field group that declares no data fields', async () => {
        const handler = buildHandler();
        const updater = new DynamicTemplateUpdater(new Map([FIELD_CODE, [handler]]));
        const segment = { segmentCode: 'SEGMENT-1', fieldGroups: [0}] } as unknown as InsuranceSegmentJsonObj;

        await updater.update(buildRequestcontext(), segment, buildDatavalues());

        expect(handler.updateTemplatespec).not.toHaveBeencCalled();
    });

    test('invokes the handler once when the same field appears in multiple groups', async () =>{
        const handler = buildHandler();
        const updater = new DynamicTemplateUpdater(new Map([FIELD_CODE, [handler]]));
        const segment = {
            segmentCode: 'SEGMENT-1',
            fieldGroups: [
                { dataFields: [{ fieldCode: FIELD_CODE, value: 'first' }] },
                { dataFields: [{ fieldCode: FIELD_CODE, value: 'second' }] },
            ],
        } as unknown as InsuranceSegmentJsonObj:

        await updater.update(buildRequestcontext(), segment, buildDatavalues());

        expect(handler.updateTemplateSpec).toHaveBeenCalledTimes(1);
    });

    describe('form category filtering', () => {
        test('runs a handler restricted to the form category present on the application', async
            const handler = buildHandler({ associatedFormCategories: new Set(['TAWL']) } as any);
            const updater = new DynamicTemplateUpdater(new Map([FIELD_CODE, [handler]]));
            const segment = buildSegment([{ fieldCode: FIELD_CODE, value: 'present' }]);

            await updater.update(buildRequestContext(), segment, buildDataValues([[dfi.FormCategory, 'TAWL']]);

            expect(handler.updateTemplateSpec).toHaveBeenCalledTimes(1);
        });

        test('skips a handler restricted to a different form category', async () => {
            const handler = buildHandler({ associatedFormCategories: new Set(['TAWL']) } as any);
            const updater = new DynamicTemplateUpdater(new Map([FIELD_CODE, [handler]]));
            const segment = buildSegment([{ fieldCode: FIELD_CODE, value: 'present' }]);

            await updater.update(buildRequestContext(), segment, buildDataValues([[dfi.Formcategory, 'SIWL']]);

            expect(handler.updateTemplateSpec).not.toHaveBeenCalled();
        });

        test('skips a category-restricted handler when the application has no form category'.async ()=>「
            const handler = buildHandler({ associatedFormCategories: new Set(['TAWL']) } as any);
            const updater = new DynamicTemplateUpdater(new Map([FIELD_CODE, [handler]]));
            const segment = buildSegment([{ fieldCode: FIELD_CODE, value: 'present' }]);

            await updater.update(buildRequestContext(), segment, buildDataValues());

            expect(handler.updateTemplateSpec).not.toHaveBeenCalled();
        });

        test('runs a handler that declares an empty category restriction', async () => {
            const handler = buildHandler({ associatedFormCategories: new Set() } as any);
            const updater = new DynamicTemplateUpdater(new Map([FIELD_CODE, [handler]]));
            const segment = buildSegment([{ fieldCode: FIELD_CODE, value: 'present' }]);

            await updater.update(buildRequestContext(), segment, buildDatavalues([dfi.FormCategory, 'ANY']]));

            expect(handler.updateTemplateSpec).toHaveBeenCalledTimes(1);
        });
    });

    describe('application experience filtering', () => {
        test('runs a handler matching the current application experience', async () => {
            const handler = buildHandler({ associatedAppExperience: 'AA' } as any);
            const updater = new DynamicTemplateUpdater(new Map([FIELD_CODE, [handler]]));
            const segment = buildSegment([{ fieldCode: FIELD_CODE, value: 'present' }]);

            await updater.update(buildRequestContext(), segment, buildDataValues([[dfi.ApplicationExperience, 'AA']]);

            expect(handler.updateTemplateSpec).toHaveBeenCalledTimes(1);
        });

        test('skips a handler bound to a different application experience', async () => {
            const handler = buildHandler({ associatedAppExperience: 'AA' } as any);
            const updater = new DynamicTemplateUpdater(new Map([FIELD_CODE, [handler]]));
            const segment = buildSegment([{ fieldCode: FIELD_CODE, value: 'present' }]);

            await updater.update(buildRequestContext(), segment, buildDataValues([[dfi.ApplicationExperience, 'DTC'Jl));

            expect(handler.updateTemplateSpec).not.toHaveBeenCalled();
        });

        test('runs an experience-bound handler when the application experience is unknown'.async ()=>「
            const handler = buildHandler({ associatedAppExperience: 'AA' } as any);
            const updater = new DynamicTemplateUpdater(new Map([FIELD_CODE, [handler]]));
            const segment = buildSegment([{ fieldCode: FIELD_CODE, value: 'present' }]);

            await updater.update(buildRequestContext(), segment, buildDataValues());

            expect(handler.updateTemplateSpec).toHaveBeenCalledTimes(1);
        });
    });

    test('continues running other handlers when one handler throws', async () => {
        const failing = buildHandler({
            updateTemplateSpec: jest.fn().mockRejectedValue(new Error('handler exploded')),
        });
        const succeeding = buildHandler();
        const updater = new DynamicTemplateUpdater(
            new Map([
                ['FIELD-ONE',[failing]],
                ["FIELD-TWO', [succeeding]].
            ]]
        );
        const segment = buildSegment([
            { fieldCode: 'FIELD-ONE', value: 'a' },
            { fieldCode: 'FIELD-TWO', value: 'b' },
        ]);

        await expect(updater.update(buildRequestContext(), segment, buildDatavalues()).resolves.not.toThrow());

        expect(failing.updateTemplateSpec).toHaveBeenCalledTimes(1);
        expect(succeeding.updateTemplateSpec).toHaveBeenCalledTimes(1);
    });

    test('tolerates a handler that throws synchronously', async () => {
        const handler = buildHandler({
            updateTemplateSpec: jest.fn().mockImplementation(() => {
                throw new Error('sync failure');
            }],
        });
        const updater = new DynamicTemplateUpdater(new Map([FIELD_cODE, [handler]]));
        const segment = buildSegment([{ fieldCode: FIELD_CODE, value: 'present' }]);

        await expect(updater.update(buildRequestContext(), segment, buildDatavalues()).resolves.not.toThrow());
    });

    test('tolerates an undefined data values map', async () => {
        const handler = buildHandler();
        const updater = new DynamicTemplateUpdater(new Map([FIELD_cODE, [handler]]));
        const segment = buildSegment([{ fieldCode: FIELD_CODE, value: 'present' }]);

        await expect(updater.update(buildRequestContext(), segment, undefined as any).resolves.not.toThrow());

        expect(handler.updateTemplateSpec).toHaveBeenCalledTimes(1);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 4. `InsuranceApp/src/utils/dynamic_fields/__test__/AgentRxAuthHandler.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/__test__/AgentRxAuthHandler.test.ts" type=".ts" size="10791" lines="229" chars="10791" startLine="612" endLine="844" -->
```ts
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { logger } from 'cmfg-dlx-common';
import { AppUsageCodes } from '../../../models/AppLanguageRecord.js';
import { dataFieldInventory as dfi } from '../../../models/DataFieldInventory.js';
import { DataField } from '../../../models/components/DataField.js';
import { FieldGroup } from '../../../models/components/FieldGroup.js';
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { InsuranceApplication } from '../../../models/InsuranceApp.js';
import { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import { appLanguageUtils } from '../../AppLanguageUtils.js';
import type { RequestContext } from '../../RequestContext.js';
import { dynamicTemplateUpdater } from '../DynamicTemplateUpdater.js';
import { handlerRegistry } from '../DynamicTemplateHandlerRegistry.js';
import {{ VoicesignaturescriptHandler } from '../VoicesignaturescriptHandler.js';

describe('AgentRxAuthHandler', () => {
    const requestContext: RequestContext = {
        corrId: 'test-correlation',
        insuranceApp: new InsuranceApplication(),
        originalDataFields: new Map(),
        tenantId: 'test',
        contractNumber: '',
        jwt: '',
        schema: "",
    };

    const createSegment = (): { segment: InsuranceSegmentJsonObj: field: DataField } => {
        const field = new DataField();
        field.fieldCode = dfi.AudioRecordingAuth;
        field.value = '";
        field.helpText = 'Existing agent authorization';
        const group = new FieldGroup();
        group.groupCode = 'GROUP-AUTH-RECORDING-INFO';
        group.dataFields = [field];
        const segment = new InsuranceSegmentJsonObj();
        segment.segmentCode = 'SEGMENT-AUTHORIZATION';
        segment.fieldGroups = [group];
        return { segment, field };
    };

    const createValues = (product: string, state: string, experience = 'AA'): Map<string, InsuranceAppDataValue> =>
        new Map([
            [dfi.LifeInsuranceProductCode, new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, product)],
            [dfi.ApplicantMailingAddressState, new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, state)],
            [dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, experience)],
        ]);

    beforeEach(() => {
        const voiceHandler = handlerRegistry
            ·get(dfi.AudioRecordingAuth)
            .find(handler) => handler instanceof VOiCesignatUresCriPtHandler);:
        jest.spyOn(voiceHandler, 'updateTemplateSpec').mockResolvedValue();
    });

    test('TAWL CA authorization text is consistent across the deployment scripts', () => {
        const scripts = [
            join('database', 'adhoc', '3506870_TAWL2_CA_AA_Rx.sql'),
            join('database','1000_update.sql'),
            join('database', '2000_seed_data.sql'),
        ];
        const texts = scripts.map((script) => {
            const sql = readFileSync(join(process.cwd(), script), 'utf8');
            const start = sql.indexOf("N'## Prescription record authorization'");
            expect(start).toBeGreaterThanOrEqual(0);
            const paragraphs = Array.from(sql.slice(start).matchAll(/N'((?:'"|[^'])*)'/g))
                .slice(0, 7)
                .map((match) => match[1].replace(/**/g, "*"));
            expect(paragraphs).toHaveLength(7);
            return paragraphs.join('\nin');
        });

        expect(texts[1]).toBe(texts[0]);
        expect(texts[2]).toBe(texts[0]);
        expect(texts[0]).toContain("STD's (not including HIV), diagnosis or treatment of AIDS or ARC");
        expect(texts[0]).toContain('MEMBERS Life Insurance Company');
    });

    afterEach(() =>{
        jest.restoreAllMocks();
    });

    test('updates the agent modal for TAWL 2.0 in California', async () => {
        const { segment, field } = createSegment();
        const lookup = jest.spyOn(appLanguageUtils, 'getAppLanguage').mockResolvedValue('California authorization');

        await dynamicTemplateUpdater.update(requestContext, segment, createValues('2024 MSIWLALB', ' ca '));

        expect(lookup).toHaveBeenCalledWith(
            `test-correlation',
            AppUsageCodes.USAGE_AGENT_RX_AUTH,
            '2024 MSIWLALB',
            'CA'
        );
        expect(field.helpText).toBe('California authorization');
    });

    test('updates the agent modal for TAWL 2.0 in Alabama', async () => {
        const { segment, field } = createSegment();
        const lookup = jest.spyOn(appLanguageUtils, 'getAppLanguage').mockResolvedValue('Non-CA authorization');

        await dynamicTemplateUpdater.update(requestContext, segment, createValues('2024 MSIWLALB',' al '));

        expect(lookup).toHaveBeenCalledWith(
            `test-correlation',
            AppUsageCodes.USAGE_AGENT_RX_AUTH,
            '2024 MSIWLALB',
            'AL'
        );
        expect(field.helpText).toBe('Non-CA authorization');
    });

    test.each([
        ['2016 SITERM80', 'VT'],
        ['2017 SITERM80 B2', 'VT'],
        ['2017 SITERM80 B2', 'CA'],
        ['2017 SITERM80 B2', 'WI'],
    1)('updates the agent modal for %s in %s from the existing language', async (product, state)=>(state)=> {
        const { segment, field } = createSegment();
        const lookup = jest.spyOn(appLanguageUtils, 'getAppLanguage').mockResolvedValue('State authorization');

        await dynamicTemplateUpdater.update(requestContext, segment, createValues(product, ~ ${state.toLowerCase()} "));

        expect(lookup).toHaveBeenCalledWith('test-correlation', AppUsageCodes.USAGE_RX_AUTH, product, state);
        expect(field.helpText).toBe('State authorization');
    });

    test.each([
        ['2020 MSIWLALB', 'CA', 'AA'],
        ['2024 MSIWLALB', 'CA', 'DTC'],
        ['2016 SITERM80', 'VT', 'DTC'],
    1)('preserves existing modal for product %s, state %s and experience %s', async (product.state, experience) => {
        const { segment, field } = createSegment();
        const lookup = jest.spyOn(appLanguageUtils, 'getAppLanguage');

        await dynamicTemplateUpdater.update(requestContext, segment, createValues(product, state, experience));

        expect(lookup).not.toHaveBeenCalled();
        expect(field.helpText).toBe('Existing agent authorization');
    });

    test('shows an explicit unavailable message when California language is missing', async () "
        const { segment, field } = createSegment();
        jest.spyOn(appLanguageUtils, 'getAppLanguage').mockResolvedValue(undefined);
        const warning = jest.spyOn(logger, `warn');

        await dynamicTemplateUpdater.update(requestContext, segment, createValues('2024 MSIWLALB', 'CA'));

        expect(field.helpText).toContain('authorization is unavailable');
        expect(warning).toHaveBeenCalledWith(
            expect.stringContaining('missing prescription authorization language'),
            expect.objectContaining({ productCode: '2024 MSIWLALB', state: 'CA' })
        );
    });

    test('shows an unavailable message when non-California TAWL language is missing', async () ">
        const { segment, field } = createSegment();
        jest.spyOn(appLanguageUtils, 'getAppLanguage').mockResolvedValue(undefined);
        const warning = jest.spyOn(logger, `warn');

        await dynamicTemplateUpdater.update(requestContext, segment, createValues('2024 MSIWLALB', "WI'));

        expect(field.helpText).toContain('authorization is unavailable');
        expect(warning).toHaveBeenCalledWith(
            expect.stringContaining('missing prescription authorization language'),
            expect.objectContaining({ productCode: '2024 MSIWLALB', state: "WI' })
        );
    });

    test('shows an unavailable message when no SiTerm language is returned', async () => {
        const { segment, field } = createSegment();
        jest.spyOn(appLanguageUtils, 'getAppLanguage').mockResolvedValue(undefined);
        const warning = jest.spyOn(logger, `warn');

        await dynamicTemplateUpdater.update(requestContext, segment, createValues('2016 SITERM80', "VT'));

        expect(field.helpText).toContain('authorization is unavailable');
        expect(warning).toHaveBeenCalledWith(
            expect.stringContaining('missing prescription authorization language'),
            expect.objectContaining({ productCode: '2016 SITERM80', state: 'VT' })
        );
    });

    test('does not show the default authorization when the state is missing', async () => {
        const { segment, field } = createSegment();
        const lookup = jest.spyOn(appLanguageUtils, 'getAppLanguage');
        const warning = jest.spyOn(logger, `warn');

        await dynamicTemplateUpdater.update(requestContext, segment, createValues('2024 MSIWLALB', ""));

        expect(lookup).not.toHaveBeenCalled();
        expect(field.helpText).toContain('authorization is unavailable');
        expect(warning).toHaveBeenCalledWith(
            expect.stringContaining('missing applicant state'),
            expect.objectContaining({ productCode: '2024 MSIWLALB' })
        );
    });

    test('does not show the default authorization when SiTerm state is missing', async () => {
        const { segment, field } = createSegment();
        const lookup = jest.spyOn(appLanguageUtils, 'getAppLanguage');
        const warning = jest.spyOn(logger, `warn');

        await dynamicTemplateUpdater.update(requestContext, segment, createValues('2016 SITERM80', '"));

        expect(lookup).not.toHaveBeenCalled();
        expect(field.helpText).toContain('authorization is unavailable');
        expect(warning).toHaveBeenCalledWith(
            expect.stringContaining('missing applicant state'),
            expect.objectContaining({ productCode: '2016 SITERM80' })
        );
    });

    test('does not show the default authorization when the lookup fails', async () => {
        const { segment, field } = createSegment();
        jest.spyon(appLanguageutils, 'getAppLanguage').mockRejectedvalue(new Error('database unavailable'));
        const exception = jest.spyOn(logger, 'exception');

        await dynamicTemplateUpdater.update(requestContext, segment, createValues('2024 MSIWLALB', 'CA'));

        expect(field.helpText).toContain('authorization is unavailable');
        expect(exception).toHaveBeenCalledWith(
            expect.stringContaining('AgentRxAuthHandler'),
            expect.any(Error),
            expect.anything()
        );
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 5. `InsuranceApp/src/utils/dynamic_fields/__test__/ApplicantCertHandler.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/__test__/ApplicantCertHandler.test.ts" type=".ts" size="6333" lines="137" chars="6333" startLine="850" endLine="990" -->
```ts
import { logger } from 'cmfg-dlx-common';
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory } from '../../../models/DataFieldInventory.js';
import type { DataField } from '../../../models/components/DataField.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import type { RequestContext } from '../../RequestContext.js';
import { ApplicantCertHandler } from '../ApplicantCertHandler.js';

describe('ApplicantCertHandler Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    test('updateTemplateSpec - Fails because of field groups not present', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT',
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new ApplicantCertHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledTimes(1);
        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('cannot find segment or fieldGroups'),
            expect.anything()
        );
    });

    test('ApplicantCertHandler should log warning if fields are not in fieldGroup', async () =>{
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const fullName = 'John Doe';
        const requestContext: RequestContext = { insuranceApp: {} } as unknown as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map([
            [
                dataFieldInventory.ApplicantFullName,
                new InsuranceAppDataValue(dataFieldInventory.ApplicantFullName, fullName),
            ],
        ]);
        const nextSegment: InsuranceSegmentJsonObj = {
            fieldGroups: [
                {
                    groupCode: 'GROUP-REVIEW-APPLICANT-CERTIFICATION',
                    groupTitle: 'Applicant Certification',
                    dataFields:[
                        {
                            fieldCode: 'FIELD-ANY-NAME',
                            value: '',
                        },
                    ],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:

        const handler = new ApplicantCertHandler();
        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledTimes(1);
        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('cannot find field in group').
            expect.anything()
        );
    });

    test('ApplicantCertHandler should inject full applicant name into fieldLabel and option labels', async () => {
        const fullName = 'John Doe';
        const requestContext: RequestContext = { insuranceApp: {} } as unknown as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map([
            [
                dataFieldInventory.ApplicantFullName,
                new InsuranceAppDataValue(dataFieldInventory.ApplicantFullName, fullName),
            ],
        ]);
        const nextSegment: InsuranceSegmentJsonObj = {
            fieldGroups: [
                {
                    groupCode: 'GROUP-REVIEW-APPLICANT-CERTIFICATION',
                    groupTitle: 'Applicant Certification',
                    dataFields:[
                        {
                            fieldCode: 'FIELD-APPLICANT-CERTIFICATION',
                            fieldLabel:
                                'This application must be completed and signed by the person being insured. As the person completing this application, please certify one of the following.',
                            options:[
                                {
                                    label: 'I am [Applicant Name]',
                                    order: 1,
                                    value: 'true',
                                },
                                {
                                    label: 'I am not [Applicant Name]',
                                    order: 2,
                                    value: 'false',
                                },
                            ],
                            value: '',
                        },
                        {
                            fieldCode: 'FIELD-PRESCRIPTION-PERMISSION',
                            fieldLabel: 'I give permission to check [Applicant Name]"s prescription records',
                            options:[
                                {
                                    label: 'Yes',
                                    order: 1,
                                    value: 'true',
                                },
                                {
                                    label: 'No',
                                    order: 2,
                                    value: 'false',
                                },
                            ],
                            value: '',
                        },
                    ],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:

        const handler = new ApplicantCertHandler();
        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

expect(nextsegment.fieldGroups[0].dataFields[0].fieldcode).toBe(dataFieldInventory.Applicantcertification);
        expect(nextsegment.fieldGroups[0].dataFields[0].options[0].label).toEqual(`I am ${fullName}`);
        expect(nextSegment.fieldGroups[0].dataFields[0].options[1].label).toEqual(`I am not ${fulIName}`);
expect(nextsegment.fieldGroups[0].dataFields[1].fieldcode).toBe(dataFieldInventory.PrescriptionPermission);
        expect(nextSegment.fieldGroups[0].dataFields[1].fieldLabel).toBe(
            `I give permission to check ${fullName}"s prescription records`
        );
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 6. `InsuranceApp/src/utils/dynamic_fields/__test__/AppReviewEmailDeliveryAddressHandler.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/__test__/AppReviewEmailDeliveryAddressHandler.test.ts" type=".ts" size="4732" lines="114" chars="4732" startLine="996" endLine="1113" -->
```ts
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from '../../../models/DataFieldInventory.js';
import type { DataField } from '../../../models/components/DataField.js';
import {( AppReviewEmailDeliveryAddressHandler } from '../AppReviewEmailDeliveryAddressHandler.js';
import { handlerRegistry } from '../DynamicTemplateHandlerRegistry.js';
import type { RequestContext } from '../../RequestContext.js';

describe('AppReviewEmailDeliveryAddressHandler Test Cases', () => {
    const requestContext = {} as RequestContext;
    const handler = new AppReviewEmailDeliveryAddressHandler();

    const buildDataValues = (email?: string, state: string | null = 'TX'): Map<string, InsuranceAppDataValue> => {
        const dataValues = new Map<string, InsuranceAppDataValue>();
        if (state !== null) {
            dataValues.set(
                dfi.ApplicantMailingAddressState,
                new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, state)
            );
        }
        if (email !== undefined) {
            dataValues.set(dfi.ApplicantEmail, new InsuranceAppDataValue(dfi.ApplicantEmail, email));
        }
        return dataValues;
    };

    const buildDataFieldsMap = (value: string): { map: Map<string, DataField[]>; field: DataField}=> {
        const field = { fieldCode: dfi.AppReviewEmailDeliveryAddress, value } as unknown as DataField;
        return { map: new Map<string, DataField[]>([[dfi.AppReviewEmailDeliveryAddress, [field]], field };
    };

    test('is registered for the app review email delivery address field', () => {
        expect(handlerRegistry.get(dfi.AppReviewEmailDeliveryAddress)).toEqual(
            expect.arrayContaining([expect.any(AppReviewEmailDeliveryAddressHandler)])
        );
    });

    test('updateTemplateSpec - prefills the delivery address from the applicant email', async "
        const { map, field } = buildDataFieldsMap('");

        await handler.updateTemplateSpec(requestContext, map, buildDatavalues('test@example.com');

        expect(field.value).toBe('test@example.com');
    });

    test('updateTemplateSpec - trims the applicant email', async () => {
        const { map, field } = buildDataFieldsMap('");

        await handler.updateTemplateSpec(requestContext, map, buildDataValues(' test@example.com  `));

        expect(field.value).toBe('test@example.com');
    });

    test('updateTemplateSpec - matches the state case-insensitively', async () => {
        const { map, field } = buildDataFieldsMap('");

        await handler.updateTemplateSpec(requestContext, map, buildDatavalues('test@example.com', ' tx ');

        expect(field.value).toBe('test@example.com');
    });

    test('updateTemplateSpec - does nothing for a state that does not use app review', async () "
        const { map, field } = buildDataFieldsMap('");

        await handler.updateTemplateSpec(requestContext, map, buildDataValues('test@example.com', 'PA'));

        expect(field.value).toBe("");
    });

    test('updateTemplateSpec - does nothing when the state is missing', async () => {
        const { map, field } = buildDataFieldsMap('");

        await handler.updateTemplateSpec(requestContext, map, buildDataValues('test@example.com', null));

        expect(field.value).toBe("");
    });

    test('updateTemplateSpec - keeps an address that was already saved or edited', async () => {
        const { map, field } = buildDataFieldsMap('edited@example.com');

        await handler.updateTemplateSpec(requestContext, map, buildDatavalues('test@example.com');

        expect(field.value).toBe('edited@example.com');
    });

    test('updateTemplateSpec - overwrites a whitespace-only value', async () => {
        const { map, field } = buildDataFieldsMap('   `);

        await handler.updateTemplateSpec(requestContext, map, buildDatavalues('test@example.com');

        expect(field.value).toBe('test@example.com');
    });

    test.each([[undefined],['"], ['    `]]](
        'updateTemplateSpec - does nothing when applicant email is %p',
        async (email) => {
            const { map. field } = buildDataFieldsMap('');

            await handler.updateTemplatespec(requestContext, map, buildDatavalues(email);

            expect(field.value).toBe('");
        }
    ];

    test('updateTemplateSpec - does nothing when the field is not in the segment', async () => {
        await expect(
            handler.updateTemplateSpec(
                requestContext,
                new Map<string, DataField[]>(),
                buildDataValues('test@example.com')
            )
        ).resolves.toBeUndefined();
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 7. `InsuranceApp/src/utils/dynamic_fields/__test__/BeneficiariesReviewHandler.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/__test__/BeneficiariesReviewHandler.test.ts" type=".ts" size="4751" lines="106" chars="4751" startLine="1119" endLine="1228" -->
```ts
import { logger } from 'cmfg-dlx-common';
import type { DataField } from '../../../models/components/DataField.js';
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import type { RequestContext } from '../../RequestContext.js';
import { BeneficiariesReviewHandler } from '../BeneficiariesReviewHandler.js';

describe('BeneficiariesReviewHandler Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    test('BeneficiariesReviewHandler - Fails because of field groups not present', async () => {-       Const spyWarnLogger = iest.spyOn(logger, `warn'):     "   `      `           `    ``    `
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-REVIEW-APPLICATION',
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new BeneficiariesReviewHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledTimes(1);
        expect(spyWarnLogger).toHaveBeenCalledWith(expect.stringContaining('segment does not have'), expect.anything());
    });

    test('BeneficiariesReviewHandler - Fails because of review field group not present', async ()=>{
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map([
            [
                'FIELD-BENEFICIARY-RELATIONSHIP-0',
                new InsuranceAppDataValue('"FIELD-BENEFICIARY-RELATIONSHIP-0', 'Child'),
            ],
            ['FIELD-BENEFICIARY-FIRST-NAME-0', new InsuranceAppDataValue('FIELD-BENEFICIARY-FIRST-NAME-0', 'George')],
            ['FIELD-BENEFICIARY-LAST-NAME-0', new InsuranceAppDataValue("FIELD-BENEFICIARY-LAST-NAME-0', 'Smith')],
            ['FIELD-BENEFICIARY-SUFFIX-0', new InsuranceAppDataValue('"FIELD-BENEFICIARY-SUFFIX-0','II'")],
        ]);
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-REVIEW-APPLICATION',
            fieldGroups:[[
                {
                    groupCode: 'GROUP-1',
                    dataFields: [],
                },
                {
                    groupCode: 'GROUP-2',
                    dataFields: [],
                },
                {
                    groupCode: 'GROUP-WHATEVER-BENEFICIARIES-INFO',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new BeneficiariesReviewHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledTimes(1);
        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('beneficiaries fieldGroup not found'),
            expect.anything()
        );
    });

    test('BeneficiariesReviewHandler - success', async () => {
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map([
            [
                'FIELD-BENEFICIARY-RELATIONSHIP-0',
                new InsuranceAppDataValue('"FIELD-BENEFICIARY-RELATIONSHIP-0', 'Child'),
            ],
            ['FIELD-BENEFICIARY-FIRST-NAME-0', new InsuranceAppDataValue('FIELD-BENEFICIARY-FIRST-NAME-0', 'George')],
            ['FIELD-BENEFICIARY-LAST-NAME-0', new InsuranceAppDataValue("FIELD-BENEFICIARY-LAST-NAME-0', 'Smith')],
            ['FIELD-BENEFICIARY-SUFFIX-0', new InsuranceAppDataValue('"FIELD-BENEFICIARY-SUFFIX-0','II'")],
        ]);
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-REVIEW-APPLICATION',
            fieldGroups: [
                {
                    groupCode: 'GROUP-1',
                    dataFields: [],
                },
                {
                    groupCode: 'GROUP-2',
                    dataFields: [],
                },
                {
                    groupCode: 'GROUP-REVIEW-BENEFICIARIES-INFO',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new BeneficiariesReviewHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(nextSegment.fieldGroups[2].dataFields.length).toBe(2);
    });
});

```
<!-- CODESCAN_FILE_END -->

---
共## 8  +Insuranceanp/src(utils/dynamic fields!  >>>>  (BillingAuthorizationHandler test ts`
### 8. `InsuranceApp/src/utils/dynamic_fields/__test__/BillingAuthorizationHandler.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/__test__/BillingAuthorizationHandler.test.ts" type=".ts" size="10326" lines="197" chars="10326" startLine="1234" endLine="1434" -->
```ts
import { logger } from 'cmfg-dlx-common';
import type { DataField } from '../../../models/components/DataField.js';
import type { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { ProductInfo } from '../../../models/components/ProductInfo.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import { dataFieldInventory } from '../../../models/DataFieldInventory.js';
import { InsuranceApplication } from '../../../models/InsuranceApp.js';
import type { ProductSpecSetting } from '../../ProductConfigUtils.js';
import { ProductSpecification, ProductSpecSection } from '../../ProductConfigUtils.js';
import type { RequestContext } from '../../RequestContext.js';
import { BillingAuthorizationHandler } from '../BillingAuthorizationHandler.js';

describe("BillingAuthorizationHandler Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    test.each([undefined, null, ", '     `])(
        'updateTemplateSpec - Fails because of missing or invalid coreProductSpecificationJSON - p%',
        async (specification: string) => {
            const spyErrorlogger = jest.spyOn(logger, 'error');
            const dataFieldsMap = new Map<string, DataField[]>();
            const dataValues = new Map<string, InsuranceAppDataValue>();
            const requestContext = {} as RequestContext;
            requestContext.insuranceApp = new InsuranceApplication();
            requestContext.insuranceApp.coreProductSpecificationJSON = specification;
            const handler = new BillingAuthorizationHandler();
            const nextSegment: InsuranceSegmentJsonObj = {
                segmentCode: 'SEGMENT-PAYMENT-DETAILS',
            } as unknown as InsuranceSegmentJsonObj:

            await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

            expect(spyErrorLogger).toHaveBeenCalledTimes(1);
            expect(spyErrorLogger).toHaveBeenCalledWith(
                expect.stringContaining('Invalid Product Specification').
                expect.anything()
            );
        }
    ];

    test('updateTemplateSpec - Fails because of missing setup section in coreProductSpecificationJSON', async () => {
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        const productSpecification = new ProductSpecification();
        productSpecification.sections = [{ sectionCode: 'NOT-SETUP' } as ProductSpecSection];
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        const handler = new BillingAuthorizationHandler();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
        } as unknown as InsuranceSegmentJsonObj:

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(1);
        expect(spyErrorLogger).toHaveBeencCalledwith(
            expect.stringContaining('Missing Product Specification Section'),
            expect.anything()
        );
    });

    test('updateTemplatespec - Fails because of missing FIELD-BILLING-AUTHORIZATION-ENABLED setting in the setup section of coreProductSpecificationJSON', async () => {
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'FUNDING';
        productSpecSection.settings = [
            { settingCode: 'FIELD-BILLING-AUTHORIZATION-TEXT', value: 'I authorize...' } as ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        const handler = new BillingAuthorizationHandler();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
        } as unknown as InsuranceSegmentJsonObj:

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(1);
        expect(spyErrorLogger).toHaveBeencCalledwith(
            expect.stringContaining('Missing Product Specification Setting in Section').
            expect.anything()
        );
    });

    test('updateTemplatespec - Fails because of missing FIELD-BILLING-AUTHORIZATION-TEXT setting in the setup section of coreProductSpecificationJSON', async () => {
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'FUNDING';
        productSpecSection.settings = [
            { settingCode: 'FIELD-BILLING-AUTHORIZATION-ENABLED', value: 'true' } as ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        const handler = new BillingAuthorizationHandler();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
        } as unknown as InsuranceSegmentJsonObj:

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(1);
        expect(spyErrorLogger).toHaveBeencCalledwith(
            expect.stringContaining('Missing Product Specification Setting in Section').
            expect.anything()
        );
    });

    test('updateTemplateSpec - Warn due to missing billing auth field', async () => {
        const requestContext = {} as RequestContext;
        const spyWarnLogger = jest.spyOn(logger, `warn');
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.coreProduct = new ProductInfo();
        requestContext.insuranceApp.coreProduct.productId = 'productId';
        const dataFieldsMap = new Map<string, DataField[]>([]);
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'FUNDING';
        productSpecSection.settings = [
            { settingCode: "FIELD-BILLING-AUTHORIZATION-ENABLED', value: 'false' } as ProductSpecSetting,
            { settingCode: 'FIELD-BILLING-AUTHORIZATION-TEXT', value: 'I authorize...' } as ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new BillingAuthorizationHandler();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
            fieldGroups: [
                {
                    groupCode: 'GROUP-PAYMENT-SCHEDULE',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledTimes(1);
        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('cannot find field or field group'),
            expect.anything()
        );
    });

    test('updateTemplateSpec - Shows billing auth field based on product configuration', async ("
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.coreProduct = new ProductInfo();
        requestContext.insuranceApp.coreProduct.productId = 'productId';
        const billingAuthDataField = {
            fieldCode: dataFieldInventory.BillingAuthorization,
            hidden: true,
            required: false,
            fieldLabel:'',
        } as DataField;
        const dataFieldsMap = new Map<string, DataField[]>([]);
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'FUNDING';
        productSpecSection.settings = [
            { settingCode: 'FIELD-BILLING-AUTHORIZATION-ENABLED', value: 'true' } as ProductSpecSetting,
            { settingCode: 'FIELD-BILLING-AUTHORIZATION-TEXT', value: 'I authorize...' } as ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new BillingAuthorizationHandler();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
            fieldGroups:[
                {
                    groupCode: 'GROUP-PAYMENT-SCHEDULE',
                    dataFields: [billingAuthDataField],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(billingAuthDataField.hidden).toBe(false);
        expect(billingAuthDataField.fieldLabel).toBe('I authorize...');
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 9. `InsuranceApp/src/utils/dynamic_fields/__test__/BillingDateHandler.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/__test__/BillingDateHandler.test.ts" type=".ts" size="34458" lines="789" chars="34458" startLine="1440" endLine="2232" -->
```ts
import { logger } from 'cmfg-dlx-common';
import moment from 'moment';
import 'moment-timezone';
import type { DataField } from '../../../models/components/DataField.js';
import { InsuranceApplication } from '../../../models/InsuranceApp.js';
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import type { ProductSpecSetting } from '../../ProductConfigUtils.js';
import { ProductSpecification, ProductSpecSection } from '../../ProductConfigUtils.js';
import type { RequestContext } from '../../RequestContext.js';
import { dataFieldInventory as dfi } from '../../../models/DataFieldInventory.js';
import { BillingDateHandler } from '../BillingDateHandler.js';

describe("BillingDateHandler Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    describe.each(['BankAccount', 'CreditCard'I)('HALF age rate mode with %s', (billingMethod) "
        beforeEach(() => {
            jest.useFakeTimers();
        });

        afterEach(() => {
            jest.useRealTimers();
        });

        test.each([
            {
                name: 'adds 182 days for a normal birthday year and includes the cutoff',
                today: '2026-07-13',
                birthDate: '1980-01-15',
                dates: ['2026-07-13', '2026-07-15', '2026-07-16', '2026-07-17'],
                expected: ['2026-07-13', '2026-07-15', '2026-07-16'],
            },
            {
                name: 'adds 183 days for a leap birthday year',
                today: '2028-07-14',
                birthDate: '1980-01-15',
                dates: ['2028-07-15', '2028-07-16', '2028-07-17'],
                expected: ['2028-07-15', '2028-07-16'],
            },
            {
                name: 'uses 182 days for June 20 in a normal year even when the next year is leap',
                today: '2027-12-17',
                birthDate: '1980-06-20',
                dates: ['2027-12-18', '2027-12-19', '2027-12-20'],
                expected: ['2027-12-18', '2027-12-19'],
            },
            {
                name: 'uses 183 days for June 20 in a leap year even when the next year is normal',
                today: '2028-12-18',
                birthDate: '1980-06-20',
                dates: ['2028-12-19', '2028-12-20', '2028-12-21'],
                expected: ['2028-12-19', '2028-12-20'],
            },
            {
                name: 'does not filter at the birthday',
                today: '2026-01-13',
                birthDate: '1980-01-15',
                dates: ['2026-01-13', '2026-01-15', '2026-01-16'],
                expected: ['2026-01-13', '2026-01-15', '2026-01-16'],
            },
            {
                name: 'finds the boundary across a year rollover',
                today: '2026-01-11',
                birthDate: '1980-07-15',
                dates: ['2026-01-12', '2026-01-13', '2026-01-14'],
                expected: ['2026-01-12', '2026-01-13'],
            },
            {
                name: 'keeps the first option when it is at the boundary',
                today: '2026-07-13',
                birthDate: '1980-01-15',
                dates: ['2026-07-16', '2026-07-17'],
                expected: ['2026-07-16'],
            },
            {
                name: 'removes all dates when every option is after the boundary',
                today: '2026-07-13',
                birthDate: '1980-01-15',
                dates: ['2026-07-17', '2026-07-18'],
                expected: [],
            },
            {
                name: 'retains the cutoff when today is the half birthday and excludes later dates',
                today: '2026-07-16',
                birthDate: '1980-01-15',
                dates: ['2026-07-16', '2026-07-17'],
                expected: ['2026-07-16'],
            },
            {
                name: 'does not show the banner when options end at the boundary',
                today: '2026-07-13',
                birthDate: '1980-01-15',
                dates: ['2026-07-15', '2026-07-16'],
                expected: ['2026-07-15', '2026-07-16'],
            },
            {
                name: 'retains dates after an already passed half birthday',
                today: '2026-07-17',
                birthDate: '1980-01-15',
                dates: ['2026-07-17', '2026-07-18'],
                expected: ['2026-07-17', '2026-07-18'],
            },
            {
                name: 'adds 182 days to a month-end birthday in a normal year',
                today: '2026-02-26',
                birthDate: '1980-08-31',
                dates: ['2026-02-28', '2026-03-01', '2026-03-02'],
                expected: ['2026-02-28', '2026-03-01'],
            },
            {
                name: 'uses the normal birthday year when the cutoff falls in the following leap year',
                today: '2028-02-27',
                birthDate: '1980-08-31',
                dates: ['2028-02-28', '2028-02-29', '2028-03-01'],
                expected: ['2028-02-28', '2028-02-29'],
            },
            {
                name: 'uses the leap birthday year when the cutoff falls in the following normal year',
                today: '2029-02-28',
                birthDate: '1980-08-31',
                dates: ['2029-03-01', '2029-03-02', '2029-03-03'],
                expected: ['2029-03-01', '2029-03-02'],
            },
            {
                name: 'uses February 28 anniversaries for a leap-day DOB between non-leap years',
                today: '2026-08-26',
                birthDate: '1980-02-29',
                dates: ['2026-08-28', '2026-08-29', '2026-08-30'],
                expected: ['2026-08-28', '2026-08-29'],
            },
            {
                name: 'uses 182 days for a leap-day DOB anniversary in a normal year',
                today: '2023-08-28',
                birthDate: '1980-02-29',
                dates: ['2023-08-29', '2023-08-30', '2023-08-31'],
                expected: ['2023-08-29'],
            },
            {
                name: 'uses 183 days for a February 29 birthday in a leap year',
                today: '2024-08-27',
                birthDate: '1980-02-29',
                dates: ['2024-08-29', '2024-08-30', '2024-08-31'],
                expected: ['2024-08-29', '2024-08-30'],
            },
            {
                name: 'uses 183 days for a leap birthday year even after February 29',
                today: '2028-08-28',
                birthDate: '1980-03-01',
                dates: ['2028-08-30', '2028-08-31', '2028-09-01'],
                expected: ['2028-08-30', '2028-08-31'],
            },
            {
                name: 'counts calendar days across daylight saving changes',
                today: '2026-09-04',
                birthDate: '1980-03-08',
                dates: ['2026-09-05', '2026-09-06', '2026-09-07'],
                expected: ['2026-09-05', '2026-09-06'],
            },
            {
                name: 'finds the next day-based cutoff after the previous cutoff has passed',
                today: '2026-07-17',
                birthDate: '1980-01-15',
                dates: ['2027-07-15', '2027-07-16', '2027-07-17'],
                expected: ['2027-07-15', '2027-07-16'],
            },
            {
                name: 'filters unsorted options individually',
                today: '2026-07-13',
                birthDate: '1980-01-15',
                dates: ['2026-07-17', '2026-07-14', '2026-07-16', '2026-07-13'],
                expected: ['2026-07-14', '2026-07-16', '2026-07-13'],
            },
            {
                name: 'keeps an empty options list empty',
                today: '2026-07-13',
                birthDate: '1980-01-15',
                dates: [],
                expected: [],
            },
            {
                name: 'does not replace past-only options with Today',
                today: '2026-07-13',
                birthDate: '1980-01-15',
                dates: ['2026-07-12'],
                expected: [],
            },
            {
                name: 'does not invent a cutoff for an invalid DOB',
                today: '2026-07-13',
                birthDate: 'invalid',
                dates: ['2026-07-13', '2026-07-14'],
                expected: ['2026-07-13', '2026-07-14'],
            },
        J)('Sname', async ({ today, birthDate, dates, expected }) => {
            jest.setSystemTime(new Date(`${today}T12:00:00-05:00`));
            const insuranceApp = new InsuranceApplication();
            insuranceApp.coreProductSpecificationJSON = JSON.stringify({
                sections: [{ sectionCode: 'SETUP', settings: [{ settingCode: 'AGE-RATE-MODE', value: 'HALF' }] }],
            });
            const requestContext = { insuranceApp } as RequestContext;
            const optionsField =
                billingMethod === 'CreditCard' ? dfi.FirstBillingDateOptionsCard : dfi.FirstBillingDateOptions;
            const dataValues = new Map([
                [dfi.BillingMethod, new InsuranceAppDataValue(dfi.BillingMethod,
                [dfi.DateOfBirth, new InsuranceAppDataValue(dfi.DateOfBirth, birthDate)],
                [
                    optionsField,
                    new InsuranceAppDataValue(optionsField, JSON.stringify(dates.map(date) => ({ date })),
                ],
            ]];
            const nextSegment = {
                segmentCode: billingMethod === 'CreditCard' ? 'SEGMENT-PAYMENT-DETAILS-CC' : 'SEGMENT-PAYMENT-DETAILS'.
                fieldGroups: [
                    {
                        groupCode:
                            billingMethod === 'CreditCard' ? 'GROUP-PAYMENT-SCHEDULE-CC' : 'GROUP-PAYMENT-SCHEDULE',
                        dataFields: [{ fieldCode: dfi.BillingPaymentDate }],
                    },
                ],
            } as unknown as InsuranceSegmentJsonObj:

            await new BillingDateHandler().updateTemplateSpec(requestContext, new Map(), dataValues, nextSegment);

            expect(nextSegment.fieldGroups[0].dataFields[0].options.map((option) => option.value).toEqual(expected);
            const hasSuppressedDates = dates.filter((date) => date >= today).length > expected.length;
expect(dataValues.get(dfi.DisplayBannerUpcomingBirthday)?.value).toBe(String(hasSuppressedDates));
            expect(logger.error).not.toHaveBeenCalled();
        });
    });

    test('BillingDateHandler - Fails because of field groups not present', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new BillingDateHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledTimes(1);
        expect(spyWarnLogger).toHaveBeenCalledWith(expect.stringContaining('segment does not have'), expect.anything());
    });

    test('BillingDateHandler - Fails because of field groups not present', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS-CC',
            fieldGroups: [
                {
                    groupCode: 'GROUP-PAYMENTS',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new BillingDateHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledTimes(1);
        expect(spyWarnLogger).toHaveBeenCalledWith(expect.stringContaining('group codes not found'), expect.anything());
    });

    test('BillingDateHandler - failure, No FIELD-PAYMENT-DATE', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
            fieldGroups: [
                {
                    groupCode: 'GROUP-PAYMENT-SCHEDULE',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new BillingDateHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledTimes(1);
        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('cannot find field FIELD-PAYMENT-DATE'),
            expect.anything()
        );
    });

    test('BillingDateHandler - failure, parsing JSON', async () => {
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map([
            [dfi.FirstBillingDateOptions, new InsuranceAppDataValue(dfi.FirstBillingDateOptions, '{')],
        ]);
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
            fieldGroups: [
                {
                    groupCode: 'GROUP-PAYMENT-SCHEDULE',
                    dataFields:[
                        {
                            fieldCode: 'FIELD-PAYMENT-DATE',
                        },
                    ],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new BillingDateHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(1);
        expect(spyErrorLogger).toHaveBeencCalledwith(expect.stringcontaining('parsing JSON'), expect.anything());
    });

    test('BillingDateHandler - failure, no payment dates', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
            fieldGroups: [
                {
                    groupCode: 'GROUP-PAYMENT-SCHEDULE',
                    dataFields:[
                        {
                            fieldCode: 'FIELD-PAYMENT-DATE',
                        },
                    ],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new BillingDateHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledTimes(1);
        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('cannot find payment date options'),
            expect.anything()
        );
    });

    test('BillingDateHandler - failure, no card payment dates', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map([[dfi.BillingMethod, new InsuranceAppDataValue(dfi.BillingMethod, 'CreditCard')Jl);
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS-CC',
            fieldGroups: [
                {
                    groupCode: 'GROUP-PAYMENT-SCHEDULE',
                    dataFields:[
                        {
                            fieldCode: 'FIELD-PAYMENT-DATE',
                        },
                    ],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new BillingDateHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledTimes(1);
        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('cannot find payment date options'),
            expect.anything()
        );
    });

    test('BillingDateHandler - success', async () => {
        const spyDebugLogger = jest.spyOn(logger, 'debug');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dates = [
            { date: moment().tz('America/Chicago').tz('America/Chicago').format('YY-MM-DD') },
            { date: moment().tz('America/Chicago').tz('America/Chicago').add(1, 'days').format("YY-MM-DD') },
            { date: moment().tz('America/Chicago').tz('America/Chicago').add(2, 'days').format("YY-MM-DD') },
        ];
        const dataValues = new Map([
            [
                dfi.FirstBillingDateOptions,
                new InsuranceAppDataValue(dfi.FirstBillingDateOptions, JSON.stringify(dates)),
            ],
        ]);
        requestContext.insuranceApp = new InsuranceApplication();

        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productspecSection.sectioncCode = 'SETUP';
        productSpecSection.settings = [
            { settingCode: 'AGE-RATE-MODE', value: 'NONE' } as unknown as ProductSpecSetting.
        ];
        productSpecification.sections = [productSpecSection]:
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
            fieldGroups:[
                {
                    groupCode: 'GROUP-PAYMENT-SCHEDULE',
                    dataFields:[
                        {
                            fieldCode: 'FIELD-PAYMENT-DATE',
                        },
                    ],
                },
                {
                    groupCode: 'GROUP-2',
                    dataFields: [],
                },
                {
                    groupCode: 'GROUP-REVIEW-BENEFICIARIES-INFO',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new BillingDateHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyDebuglogger).toHaveBeencCalledwith(
            expect.stringContaining('BillingDateField Options Count'),
            expect.anything()
        );
        expect(nextSegment.fieldGroups[0].dataFields[0].options).toHaveLength(3);
    });

    test('BillingDateHandler - success with Card', async () => {
        const spyDebuglogger = jest.spyOn(logger, 'debug');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dates = [
            { date: moment().tz('America/Chicago').format('YYY-MM-DD') },
            { date: moment().tz('America/Chicago').add(1, 'days').format('YY-MM-DD') },
        ];
        const dataValues = new Map([
            [dfi.BillingMethod, new InsuranceAppDataValue(dfi.BillingMethod, 'CreditCard')],
            [
                dfi.FirstBillingDateOptionsCard,
                new InsuranceAppDataValue(dfi.FirstBillingDateOptionsCard, JSON.stringify(dates)),
            ],
        ]);
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
            fieldGroups:[
                {
                    groupCode: 'GROUP-PAYMENT-SCHEDULE',
                    dataFields:[
                        {
                            fieldCode: 'FIELD-PAYMENT-DATE',
                        },
                    ],
                },
                {
                    groupCode: 'GROUP-2',
                    dataFields: [],
                },
                {
                    groupCode: 'GROUP-REVIEW-BENEFICIARIES-INFO',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new BillingDateHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyDebugLogger).toHaveBeencCalledwith(
            expect.stringContaining('BillingDateField Options Count'),
            expect.anything()
        );
    });

    test('BillingDateHandler - success filtering out options with SIGNIFICANT_5 age rate mode ',async () => {
        const spyDebuglogger = jest.spyOn(logger, 'debug');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dates = [
            { date: moment().tz('America/Chicago').format('YY-MM-DD') },
            { date: moment().tz('America/Chicago').add(1, 'days').format('YY-MM-DD') },
            { date: moment().tz('America/Chicago').add(2, 'days').format('YY-MM-DD') },
            { date: moment().tz('America/Chicago').add(3, 'days').format('YY-MM-DD') },
            { date: moment().tz('America/Chicago').add(4, 'days').format('YY-MM-DD') },
        ];
        const birthDate = moment().tz('America/Chicago').subtract(60, 'years').add(2, 'days').format('YY-MM-DD');
        const dataValues = new Map([
            [
                dfi.FirstBillingDateOptions,
                new InsuranceAppDataValue(dfi.FirstBillingDateOptions, JSON.stringify(dates)),
            ],
            [dfi.DateOfBirth, new InsuranceAppDataValue(dfi.DateOfBirth, birthDate)],
        ]);
        requestContext.insuranceApp = new InsuranceApplication();

        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productspecSection.sectioncCode = 'SETUP';
        productSpecSection.settings = [
            { settingCode: 'AGE-RATE-MODE', value: 'SIGNIFICANT_5' } as unknown as ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);

        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
            fieldGroups:[
                {
                    groupCode: 'GROUP-PAYMENT-SCHEDULE',
                    dataFields:[
                        {
                            fieldCode: 'FIELD-PAYMENT-DATE',
                        },
                    ],
                },
                {
                    groupCode: 'GROUP-2',
                    dataFields: [],
                },
                {
                    groupCode: 'GROUP-REVIEW-BENEFICIARIES-INFO',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new BillingDateHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyDebuglogger).toHaveBeencCalledwith(
            expect.stringContaining('BillingDateField Options Count'),
            expect.anything()
        );

        expect(nextSegment.fieldGroups[0].dataFields[0].fieldCode).toBe(dfi.BillingPaymentDate);
        expect(nextSegment.fieldGroups[0].dataFields[0].options).toHaveLength(2);

        expect(JSON.stringify(Array.from(datavalues.values()).toBe(
            JSON.stringify([
                {
                    value: JSON.stringify(dates),
                    fieldCode: dfi.FirstBillingDateOptions,
                },
                {
                    value: birthDate,
                    fieldCode: dfi.DateOfBirth,
                },
                {
                    value: 'true',
                    fieldCode: dfi.DisplayBannerUpcomingBirthday,
                },
            ]]
        );
    });

    test('BillingDateHandler - success not filtering out options with NONE age rate mode ', async()=>
        const spyDebugLogger = jest.spyOn(logger, 'debug');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dates = [
            { date: moment().tz('America/Chicago').format('YY-MM-DD') },
            { date: moment().tz('America/Chicago').add(1, 'days').format('YY-MM-DD') },
            { date: moment().tz('America/Chicago').add(2, 'days').format('YY-MM-DD') },
            { date: moment().tz('America/Chicago').add(3, 'days').format('YY-MM-DD') },
            { date: moment().tz('America/Chicago').add(4, 'days').format('YY-MM-DD') },
        ];
        const birthDate = moment().tz('America/Chicago').subtract(60, 'years').add(2, 'days').format('YY-MM-DD');
        const dataValues = new Map([
            [
                dfi.FirstBillingDateOptions,
                new InsuranceAppDataValue(dfi.FirstBillingDateOptions, JSON.stringify(dates)),
            ],
            [dfi.DateOfBirth, new InsuranceAppDataValue(dfi.DateOfBirth, birthDate)],
        ]);
        requestContext.insuranceApp = new InsuranceApplication();

        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productspecSection.sectioncCode = 'SETUP';
        productSpecSection.settings = [
            { settingCode: 'AGE-RATE-MODE', value: 'NONE' } as unknown as ProductSpecSetting.
        ];
        productSpecification.sections = [productSpecSection]:
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);

        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
            fieldGroups:[
                {
                    groupCode: 'GROUP-PAYMENT-SCHEDULE',
                    dataFields:[
                        {
                            fieldCode: 'FIELD-PAYMENT-DATE',
                        },
                    ],
                },
                {
                    groupCode: 'GROUP-2',
                    dataFields: [],
                },
                {
                    groupCode: 'GROUP-REVIEW-BENEFICIARIES-INFO',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new BillingDateHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyDebuglogger).toHaveBeencCalledwith(
            expect.stringContaining('BillingDateField Options Count'),
            expect.anything()
        );

        expect(nextSegment.fieldGroups[0].dataFields[0].fieldCode).toBe(dfi.BillingPaymentDate);
        expect(nextSegment.fieldGroups[0].dataFields[0].options).toHaveLength(5);

        expect(JSON.stringify(Array.from(datavalues.values()).toBe(
            JSON.stringify([
                {
                    value: JSON.stringify(dates),
                    fieldCode: dfi.FirstBillingDateOptions,
                },
                {
                    value: birthDate,
                    fieldCode: dfi.DateOfBirth,
                },
                {
                    value: 'false',
                    fieldCode: dfi.DisplayBannerUpcomingBirthday,
                },
            ]]
        );
    });

    test('BillingDateHandler - success filtering out options with EVERY age rate mode ', async
        const spyDebugLogger = jest.spyOn(logger, 'debug');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dates = [
            { date: moment().tz('America/Chicago').format('YYY-MM-DD') },
            { date: moment().tz('America/Chicago').add(1, 'days').format('YY-MM-DD') },
            { date: moment().tz('America/Chicago').add(2, 'days').format('YY-MM-DD') },
            { date: moment().tz('America/Chicago').add(3, 'days').format('YY-MM-DD') },
            { date: moment().tz('America/Chicago').add(4, 'days').format('YY-MM-DD') },
            { date: moment().tz('America/Chicago').add(5, 'days').format('YY-MM-DD') },
        ];
        const birthDate = moment().tz('America/Chicago').subtract(60, 'years').add(3, 'days').format('YY-MM-DD');
        const dataValues = new Map([
            [
                dfi.FirstBillingDateOptions,
                new InsuranceAppDataValue(dfi.FirstBillingDateOptions, JSON.stringify(dates)),
            ],
            [dfi.DateOfBirth, new InsuranceAppDataValue(dfi.DateOfBirth, birthDate)],
        ]);
        requestContext.insuranceApp = new InsuranceApplication();

        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productspecSection.sectioncCode = 'SETUP';
        productSpecSection.settings = [
            { settingCode: 'AGE-RATE-MODE', value: 'EVERY' } as unknown as ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);

        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
            fieldGroups:[
                {
                    groupCode: 'GROUP-PAYMENT-SCHEDULE',
                    dataFields:[
                        {
                            fieldCode: 'FIELD-PAYMENT-DATE',
                        },
                    ],
                },
                {
                    groupCode: 'GROUP-2',
                    dataFields: [],
                },
                {
                    groupCode: 'GROUP-REVIEW-BENEFICIARIES-INFO',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new BillingDateHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyDebuglogger).toHaveBeencCalledwith(
            expect.stringContaining('BillingDateField Options Count'),
            expect.anything()
        );

        expect(nextSegment.fieldGroups[0].dataFields[0].fieldCode).toBe(dfi.BillingPaymentDate);
        expect(nextSegment.fieldGroups[0].dataFields[0].options).toHaveLength(3);

        expect(JSON.stringify(Array.from(datavalues.values()).toBe(
            JSON.stringify([
                {
                    value: JSON.stringify(dates),
                    fieldCode: dfi.FirstBillingDateOptions,
                },
                {
                    value: birthDate,
                    fieldCode: dfi.DateOfBirth,
                },
                {
                    value: 'true',
                    fieldCode: dfi.DisplayBannerUpcomingBirthday,
                },
            ]]
        );
    });

    test('BillingDateHandler - success filtering out date options from the past ', async () => {
        const spyDebugLogger = jest.spyOn(logger, 'debug');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dates = [
            { date: moment().tz('America/Chicago').subtract(2, 'days').format('YYY-MM-DD') },
            { date: moment().tz('America/Chicago').subtract(1, 'days').format('YYY-MM-DD') },
            { date: moment().tz('America/Chicago').format('YYY-MM-DD') },
            { date: moment().tz('America/Chicago').add(1, 'days').format('YY-MM-DD') },
            { date: moment().tz('America/Chicago').add(2, 'days').format('YY-MM-DD') },
        ];
        const dataValues = new Map([
            [
                dfi.FirstBillingDateOptions,
                new InsuranceAppDataValue(dfi.FirstBillingDateOptions, JSON.stringify(dates)),
            ],
        ]);
        requestContext.insuranceApp = new InsuranceApplication();

        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productspecSection.sectioncCode = 'SETUP';
        productSpecSection.settings = [
            { settingCode: 'AGE-RATE-MODE', value: 'NONE' } as unknown as ProductSpecSetting.
        ];
        productSpecification.sections = [productSpecSection]:
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
            fieldGroups: [
                {
                    groupCode: 'GROUP-PAYMENT-SCHEDULE',
                    dataFields:[
                        {
                            fieldCode: 'FIELD-PAYMENT-DATE',
                        },
                    ],
                },
                {
                    groupCode: 'GROUP-2',
                    dataFields: [],
                },
                {
                    groupCode: 'GROUP-REVIEW-BENEFICIARIES-INFO',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new BillingDateHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyDebuglogger).toHaveBeencCalledwith(
            expect.stringContaining('BillingDateField Options Count'),
            expect.anything()
        );
        expect(nextsegment.fieldGroups[0] .dataFields[0].options).toHaveLength(3);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 10. `InsuranceApp/src/utils/dynamic_fields/__test__/BillingFrequencyHandler.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/__test__/BillingFrequencyHandler.test.ts" type=".ts" size="25398" lines="474" chars="25398" startLine="2238" endLine="2715" -->
```ts
import { logger } from 'cmfg-dlx-common';
import type { DataField } from '../../../models/components/DataField.js';
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import type { RequestContext } from '../../RequestContext.js';
import { dataFieldInventory as dfi } from '../../../models/DataFieldInventory.js';
import { BillingFrequencyHandler } from '../BillingFrequencyHandler.js';

describe("BillingFrequencyHandler Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    test('BillingFrequencyHandler - Fails because of insufficient field groups', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new BillingFrequencyHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledTimes(1);
        expect(spyWarnLogger).toHaveBeenCalledWith(expect.stringContaining('segment does not have'), expect.anything());
    });

    test('BillingFrequencyHandler - Fails because of field group not found', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
            fieldGroups: [
                {
                    groupCode: 'GROUP-CARD-INFO',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new BillingFrequencyHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledTimes(1);
        expect(spyWarnLogger).toHaveBeenCalledWith(expect.stringContaining('group codes not found'), expect.anything());
    });

    test('BillingFrequencyHandler - failure, No FIELD-PAYMENT-AMOUNT-FREQUENCY', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
            fieldGroups: [
                {
                    groupCode: 'GROUP-PAYMENT-SCHEDULE',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new BillingFrequencyHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledTimes(1);
        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('cannot find field in group').
            expect.anything()
        );
    });

    test('BillingFrequencyHandler - failure, parsing JSON', async () => {
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const requestContext = {
            insuranceApp: {
                quoteJSON: '{",
            },
        } as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map([
            [dfi.LifeInsuranceProductCoverage, new
        ]);
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
            fieldGroups: [
                {
                    groupCode: 'GROUP-PAYMENT-SCHEDULE',
                    dataFields:[
                        {
                            fieldCode: dfi.PaymentAmountFreq,
                        },
                    ],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new BillingFrequencyHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(1);
        expect(spyErrorLogger).toHaveBeenCalledWith(expect.stringContaining('parsing Quote').expect.anything());
    });

    test('BillingFrequencyHandler - failure, no quote', async () => {
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const requestContext = {
            insuranceApp: {},
        } as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
            fieldGroups: [
                {
                    groupCode: 'GROUP-PAYMENT-SCHEDULE',
                    dataFields:[
                        {
                            fieldCode: dfi.PaymentAmountFreq,
                        },
                    ],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new BillingFrequencyHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(1);
        expect(spyErrorLogger).toHaveBeenCalledWith(expect.stringContaining('parsing Quote').expect.anything());
    });

    test('BillingFrequencyHandler - failure, no coverage', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const requestContext = {
            insuranceApp: {
                quoteJSON: '{}',
            },
        } as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
            fieldGroups: [
                {
                    groupCode: 'GROUP-PAYMENT-SCHEDULE',
                    dataFields:[
                        {
                            fieldCode: dfi.PaymentAmountFreq,
                        },
                    ],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new BillingFrequencyHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledTimes(1);
        expect(spyWarnLogger).toHaveBeenCalledWith(expect.stringContaining('missing coverage').expect.anything());
    });

    test('BillingFrequencyHandler - no annual in Maine', async () => {
        const spyDebugLogger = jest.spyOn(logger, 'debug');
        const requestContext = {
            insuranceApp: {
                quoteJSON:
                    '{"productCode": "2016 SITER80","calculatedIssueAge": 0,"isEligible": true,"coverageOptions": [!"billingMethod": "ACH","billingFrequency": "Monthly","underwritingClassCode": "N","underwritingDescription": "Preferred","coveragePremiums": [{"coverage": 10000,"premium": 6.9}]}, "billingMethod": "ACH","billingFrequency": "Quarterly","underwritingClassCode": "N","underwritingDescription": "Preferred","coveragePremiums": [{"coverage": 10000,"premium": 20.7}]},f"billingMethod": "ACH","billingFrequency": "Semi-Annually","underwritingClassCode": "N","underwritingDescription": "Preferred","coveragePremiums": {"coverage": 10ooo,"premium": 41.4}]}},{"billingMethOd": "ACH","billingFrequency": "Annually","underwritingClassCode": "N","underwritingDescription": "Preferred","coveragePremiums": {"coverage": 10ooo,"premium": 82.8}]}],"riders": [),"billingOptions": [{"billingMethod": "ACH","billingFrequencies": ["Annually","Monthly","Quarterly","Semi-Annually"]},t"billingMethod": "CreditCard","billingFrequencies": ["Annually","Monthly","Quarterly","Semi-Annually"]}, {"billingMethod": "DirectBill","billingFrequencies": ["Annually","Monthly","Quarterly","Semi-Annually"]}],"coverageOptionsRidersMap": [1,"isDollarDeviated": false,"dollarDeviatedAmount": 0,"lineofBusiness": "Life","systemProductcode": "IST8016","perLifeMaxCoverage": 10000}',
            },
        } as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map([
            [dfi.LifeInsuranceProductCoverage, new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '10000')],
            [dfi.BillingFrequency, new InsuranceAppDataValue(dfi.BillingFrequency, 'Annually')],
            [dfi.ApplicantMailingAddressState, new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'ME')],
            [dfi.StartAppUnderwritingClass, new InsuranceAppDataValue(dfi.StartAppUnderwritingClass, 'Preferred')],
        ]);
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS-CC',
            fieldGroups: [
                {
                    groupCode: 'GROUP-PAYMENT-SCHEDULE',
                    dataFields:[
                        {
                            fieldCode: dfi.PaymentAmountFreq,
                        },
                    ],
                },
                {
                    groupCode: 'GROUP-2',
                    dataFields: [],
                },
                {
                    groupCode: 'GROUP-REVIEW-BENEFICIARIES-INFO',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new BillingFrequencyHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyDebuglogger).toHaveBeenCalledWith(expect.stringContaining('skipping Annual'));
        expect(spyDebugLogger).toHaveBeencCalledwith(
            expect.stringContaining('BillingFrequencyHandler Options Count'),
            expect.anything()
        );
    });

    test('BillingFrequencyHandler - success', async () => {
        const spyDebuglogger = jest.spyOn(logger, 'debug');
        const requestContext = {
            insuranceApp: {
                quoteJSON:
                    '{"productCode": "2016 SITER80","calculatedIssueAge": 0,"isEligible": true,"coverageOptions": [!"billingMethod": "ACH","billingFrequency": "Monthly","underwritingClassCode": "S","underwritingDescription": "standard","coveragePremiums": ["coverage": 10000,"premium": 6.9}]},f"billingMethod": "ACH","billingFrequency": "Quarterly","underwritingClassCode": "S","underwritingDescription": "standard","coveragePremiums": [{"coverage": 1000,"premium": 20.7}]}, "billingMethod": "ACH","billingFrequency": "Semi-Annually","underwritingClassCode": "S","underwritingDescription": "Standard","coveragePremiums": [{"coverage": 10O0O,"premium": 41.4}]},t"billingMethod": "ACH","billingFrequency": "Annually","underwritingClassCode": "S","underwritingDescription": "Standard","coveragePremiums": [{"coverage": 10O0O,"premium": 82.8}]}],"riders": [),"billingOptions": [{"billingMethod": "ACH","billingFrequencies": ["Annually","Monthly","Quarterly","Semi-Annually"]},""billingMethod": "CreditCard","billingFrequencies": ["Annually","Monthly","Quarterly","Semi-Annually"]}, {"billingMethod": "DirectBill","billingFrequencies": ["Annually","Monthly","Quarterly","Semi-Annually"]}],"coverageOptionsRidersMap": [1,"isDollarDeviated": false,"dollarDeviatedAmount": 0,"lineofBusiness": "Life","systemProductcode": "IST8016","perLifeMaxCoverage": 10000}',
            },
        } as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map([
            [dfi.LifeInsuranceProductCoverage, new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '10000')],
            [dfi.BillingFrequency, new InsuranceAppDataValue(dfi.BillingFrequency, 'Annually')],
            [dfi.StartAppUnderwritingClass, new InsuranceAppDataValue(dfi.StartAppUnderwritingClass, 'Standard')],
        ]);
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
            fieldGroups: [
                {
                    groupCode: 'GROUP-PAYMENT-SCHEDULE',
                    dataFields:[
                        {
                            fieldCode: dfi.PaymentAmountFreq,
                        },
                    ],
                },
                {
                    groupCode: 'GROUP-2',
                    dataFields: [],
                },
                {
                    groupCode: 'GROUP-REVIEW-BENEFICIARIES-INFO',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new BillingFrequencyHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyDebugLogger).toHaveBeencCalledwith(
            expect.stringContaining('BillingFrequencyHandler Options Count'),
            expect.anything()
        );
    });

    test('BillingFrequencyHandler - success, only Monthly', async () => {
        const spyDebuglogger = jest.spyOn(logger, 'debug');
        const requestContext = {
            insuranceApp: {
                quoteJSON:
                    '{"productCode": "2016 SITER80","calculatedIssueAge": 0,"isEligible": true,"coverageOptions": [!"billingMethod": "ACH","billingFrequency": "Monthly","underwritingClassCode": "S","underwritingDescription": "standard","coveragePremiums": [{"coverage": 1000,"premium": 6.9}]}],"riders": [],"billingoptions": ["billingMethod": "ACH","billingFrequencies": ["Annually","Monthly","Quarterly","Semi-Annually"}},""billingethod": "CreditCard","billingFrequencies": ["Annually","Monthly","Quarterly","Semi-Annually"]}, {"billingMethod": "DirectBill","billingFrequencies": ["Annually","Monthly","Quarterly","Semi-Annually"]}],"coverageOptionsRidersMap": [1,"isDollarDeviated": false,"dollarDeviatedAmount": 0,"lineofBusiness": "Life","systemProductcode": "IST8016","perLifeMaxCoverage": 10000}',
            },
        } as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map([
            [dfi.LifeInsuranceProductCoverage, new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '10000')],
            [dfi.StartAppUnderwritingClass, new InsuranceAppDataValue(dfi.StartAppUnderwritingClass, 'Standard')],
        ]);
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
            fieldGroups:[
                {
                    groupCode: 'GROUP-PAYMENT-SCHEDULE',
                    dataFields:[
                        {
                            fieldCode: dfi.PaymentAmountFreq,
                        },
                    ],
                },
                {
                    groupCode: 'GROUP-2',
                    dataFields: [],
                },
                {
                    groupCode: 'GROUP-REVIEW-BENEFICIARIES-INFO',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new BillingFrequencyHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyDebuglogger).toHaveBeencCalledwith(
            expect.stringContaining('BillingFrequencyHandler Options Count'),
            expect.anything()
        );
    });

    test('BillingFrequencyHandler - success, no Monthly', async () => {
        const spyDebuglogger = jest.spyOn(logger, 'debug');
        const requestContext = {
            insuranceApp: {
                quoteJSON:
                    '{"productCode": "2016 SITER80","calculatedIssueAge": 0,"isEligible": true,"coverageOptions": [t"billingMethod": "ACH","billingFrequency": "Quarterly","underwritingClassCode": "S","underwritingDescription": "standard","coveragePremiums": [{"coverage": 1000,"premium": 6.9}]}],"riders": [],"billingoptions": ["billingMethod": "ACH","billingFrequencies": ["Annually","Monthly","Quarterly","Semi-Annually"]},t"billingMethod": "CreditCard","billingFrequencies": ["Annually","Monthly","Quarterly","Semi-Annually"]}, {"billingMethod": "DirectBill","billingFrequencies": ["Annually","Monthly","Quarterly","Semi-Annually"]}],"coverageOptionsRidersMap": [1,"isDollarDeviated": false,"dollarDeviatedAmount": 0,"lineofBusiness": "Life","systemProductcode": "IST8016","perLifeMaxCoverage": 10000}',
            },
        } as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map([
            [dfi.LifeInsuranceProductCoverage, new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '10000')],
            [dfi.BillingFrequency, new InsuranceAppDataValue(dfi.BillingFrequency.'Quarterly')],
            [dfi.StartAppUnderwritingClass, new InsuranceAppDataValue(dfi.StartAppUnderwritingClass, 'Standard')],
        ]);
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
            fieldGroups:[
                {
                    groupCode: 'GROUP-PAYMENT-SCHEDULE',
                    dataFields:[
                        {
                            fieldCode: dfi.PaymentAmountFreq,
                        },
                    ],
                },
                {
                    groupCode: 'GROUP-2',
                    dataFields: [],
                },
                {
                    groupCode: 'GROUP-REVIEW-BENEFICIARIES-INFO',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new BillingFrequencyHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyDebugLogger).toHaveBeencCalledwith(
            expect.stringContaining('BillingFrequencyHandler Options Count'),
            expect.anything()
        );
    });

    test('BillingFrequencyHandler - success with Semi-annual payments', async () => {
        const spyDebuglogger = jest.spyOn(logger, 'debug');
        const requestcontext = ({
            insuranceApp: {
                quoteJSON:
                    '{"productCode": "2016 SITER80","calculatedIssueAge": 0,"isEligible": true,"coverageOptions": [!"billingMethod": "ACH","billingFrequency": "Monthly","underwritingClassCode": "S","underwritingDescription": "standard","coveragePremiums": ["coverage": 10000,"premium": 6.9}]},f"billingMethod": "ACH","billingFrequency": "Quarterly","underwritingClassCode": "S","underwritingDescription": "standard","coveragePremiums": [{"coverage": 1000,"premium": 20.7}]}, "billingMethod": "ACH","billingFrequency": "Semi-Annually","underwritingClassCode": "S","underwritingDescription": "Standard","coveragePremiums": [{"coverage": 10O0O,"premium": 41.4}]},t"billingMethod": "ACH","billingFrequency": "Annually","underwritingClassCode": "S","underwritingDescription": "Standard","coveragePremiums": [{"coverage": 10O0O,"premium": 82.8}]}],"riders": [),"billingOptions": [{"billingMethod": "ACH","billingFrequencies": ["Annually","Monthly","Quarterly","Semi-Annually"}},""billingethod": "CreditCard","billingFrequencies": ["Annually","Monthly","Quarterly","Semi-Annually"]}, {"billingMethod": "DirectBill","billingFrequencies": ["Annually","Monthly","Quarterly","Semi-Annually"]}],"coverageOptionsRidersMap": [1,"isDollarDeviated": false,"dollarDeviatedAmount": 0,"lineofBusiness": "Life","systemProductcode": "IST8016","perLifeMaxCoverage": 10000}',
            },
        } as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map([
            [dfi.LifeInsuranceProductCoverage, new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '10000')],
            [dfi.BillingFrequency, new InsuranceAppDataValue(dfi.BillingFrequency, 'Semi-annual')],
            [dfi.StartAppUnderwritingClass, new InsuranceAppDataValue(dfi.StartAppUnderwritingClass, 'Standard')],
        ]);
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
            fieldGroups: [
                {
                    groupCode: 'GROUP-PAYMENT-SCHEDULE',
                    dataFields: [
                        {
                            fieldCode: dfi.PaymentAmountFreq,
                        },
                    ],
                },
                {
                    groupCode: 'GROUP-2',
                    dataFields: [],
                },
                {
                    groupCode: 'GROUP-REVIEW-BENEFICIARIES-INFO',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:

        const handler = new BillingFrequencyHandler();
        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyDebuglogger).toHaveBeencCalledwith(
            expect.stringContaining('BillingFrequencyHandler Options Count'),
            expect.anything()
        );
    });
    const premiumOption = (frequency: string, underwritingDescription: string, coverage: number, premium: number) =>(t
        billingMethod: 'ACH',
        billingFrequency: frequency,
        underwritingDescription,
        coveragePremiums: [f coverage, premium }],
    });

    const riderDataValues = (entries: string[][]) =>
        new Map(entries.map(([code, value]) => [code, new InsuranceAppDataValue(code, value)])):

    const paymentSegment = (paymentAmountFreq: DataField) =>
        ({
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
            fieldGroups: [{ groupCode: 'GROUP-PAYMENT-SCHEDULE', dataFields: [paymentAmountFreq] }],
        }) as unknown as InsuranceSegmentJsonObj:

    test('BillingFrequencyHandler - options include selected rider premium for the underwriting class', async ()=> {
        const quote = {
            productCode: '2024 MSIWLALB',
            isEligible: true,
            coverageOptions: [
                premiumOption('Monthly', 'Standard', 10000, 20).
                premiumOption('Quarterly', 'Standard', 10000, 60),
            ],
            riders: [
                {
                    name:'ISRDADB24',
                    isEligible: true,
                    coverageOptions: [
                        premiumOption('Monthly', "Preferred', 15000, 9),
                        premiumOption('Monthly', 'Standard', 15000, 1.95),
                        premiumOption('Quarterly', 'Standard', 15000, 5.85),
                    ],
                },
            ],
        };
        const requestContext = { insuranceApp: { quoteJSON: JSON.stringify(quote) } } as RequestContext;
        const dataValues = riderDataValues([
            [dfi.LifeInsuranceProductCoverage, '10000'],
            [dfi.BillingFrequency,'Monthly'],
            [dfi.StartAppUnderwritingClass, 'Standard'],
            [dfi.RiderName(0), 'Accidental Death Benefit'],
            [dfi.RiderProductCode(O), 'ISRDADB24'],
            [dfi.RiderCoverage(0), '15000'],
            [dfi.RiderSelected(0), 'true'],
        ]);
        const paymentAmountFreq = { fieldCode: dfi.PaymentAmountFreq } as DataField;

        await new BillingFrequencyHandler().updateTemplateSpec(
            requestContext,
            new Map(),
            dataValues,
            paymentSegment(paymentAmountFreq)
        );

        expect(paymentAmountFreq.options.map((o) => 0.value).toStrictEqual(['$21.95 Monthly', '$65.85 Quarterly']);
        expect(paymentAmountFreq.value).toBe('$21.95 Monthly');
    });

    test('BillingFrequencyHandler - rider missing from quote keeps primary-only options', async"
        const quote = { coverageoptions: [premiumoption('Monthly', 'standard', 1000, 20)], riders:[}};
        const requestContext = { insuranceApp: { quoteJSON: JSON.stringify(quote) } } as RequestContext;
        const dataValues = riderDataValues([
            [dfi.LifeInsuranceProductCoverage, '10000'],
            [dfi.StartAppUnderwritingClass, 'Standard'],
            [dfi.RiderName(0), 'Accidental Death Benefit'],
            [dfi.RiderProductCode(0), 'ISRDADB24'],
            [dfi.RiderCoverage(0), '15000'],
            [dfi.RiderSelected(0), 'true'],
        ]);
        const paymentAmountFreq = { fieldCode: dfi.PaymentAmountFreq } as DataField;

        await new BillingFrequencyHandler().updateTemplateSpec(
            requestContext,
            new Map(),
            dataValues,
            paymentSegment(paymentAmountFreq)
        );

        expect(paymentAmountFreq.options.map((o) => 0.value).toStrictEqual(['$20.00 Monthly']);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 11. `InsuranceApp/src/utils/dynamic_fields/__test__/CoverageAdjustmentHandler.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/__test__/CoverageAdjustmentHandler.test.ts" type=".ts" size="9551" lines="200" chars="9551" startLine="2721" endLine="2924" -->
```ts
import { logger } from 'cmfg-dlx-common';
import type { DataField } from '../../../models/components/DataField.js';
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import type { RequestContext } from '../../RequestContext.js';
import { dataFieldInventory as dfi } from '../../../models/DataFieldInventory.js';
import { CoverageAdjustmentHandler } from '../CoverageAdjustmentHandler.js';
import { Productspecification, Productspecsection, Productspecsetting } from '../../ProductConfigUtils.js'; import { InsuranceApplication } from '../../../models/InsuranceApp.js'; -       `          ` `        `                                 ```'../../ProductConfigUtils.js';
import { InsuranceApplication } from '../../../models/InsuranceApp.js';

describe('CoverageAdjustmentHandler Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    test('CoverageAdjustmentHandler - Fails because of field groups not present', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-TL-ADJUST-COVERAGE',
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new CoverageAdjustmentHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledTimes(1);
        expect(spyWarnLogger).toHaveBeenCalledWith(expect.stringContaining('segment does not have'), expect.anything());
    });

    test('CoverageAdjustmentHandler - failure, No GROUP-COVERAGE-CONFIRMATION field group', async()=>
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-TL-ADJUST-COVERAGE',
            fieldGroups: [
                {
                    groupCode: 'GROUP-PAYMENT-SCHEDULE',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new CoverageAdjustmentHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledTimes(1);
        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('group code GROUP-COVERAGE-CONFIRMATION not found').
            expect.anything()
        );
    });

    test('CoverageAdjustmentHandler - failure, No FIELD-COVERAGE-ADJUST-APPROVAL', async () => {
        const spywarnLogger = jest.spyon(logger, warn');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-TL-ADJUST-COVERAGE',
            fieldGroups: [
                {
                    groupCode: 'GROUP-COVERAGE-CONFIRMATION',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new CoverageAdjustmentHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledTimes(1);
        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('cannot find field in group').
            expect.anything()
        );
    });

    test('CoverageAdjustmentHandler - success, with content authoring', async () => {
        const spyDebuglogger = jest.spyOn(logger, 'debug');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        const productDetailsProductName = 'TEST';
        const productName = 'product';
        requestContext.insuranceApp = new InsuranceApplication();
        productSpecSection.sectionCode = 'CONTENT-AUTHORING';
        productSpecSection.settings = [
            {
                settingCode: 'PRODUCT-DETAILS-PRODUCT-NAME',
                value: productDetailsProductName,
            } as unknown as ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:

        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        dataValues.set(
            dfi.LifeInsuranceProductName,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductName, productName)
        );
        dataValues.set(dfi.AdjustedCoverage, new InsuranceAppDataValue(dfi.AdjustedCoverage, "10000*));
        dataValues.set(
            dfi.AdjustedCoverageMonthlyPremium,
            new InsuranceAppDataValue(dfi.AdjustedCoverageMonthlyPremium, '15.50')
        );
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-TL-ADJUST-COVERAGE',
            fieldGroups: [
                {
                    groupCode: 'GROUP-COVERAGE-CONFIRMATION',
                    dataFields:[
                        {
                            fieldCode: 'FIELD-COVERAGE-ADJUST-APPROVAL',
                        },
                    ],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const fieldGroup = nextsegment.fieldroups.find(fg) => fg.groupcode === 'GRoup-COVERAGE-CONFIRMATION');
        const coverageApprovalField = fieldGroup.dataFields.find(
            (df) => df.fieldCode === dfi.CoverageAdjustmentApproval
        );
        const handler = new CoverageAdjustmentHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);
        expect(coverageApprovalField.options.length).toBe(2);
        expect(coverageApprovalField.options[0].label).toBe(
            `I'd like to buy an additional $10,000.00 of ${productDetailsProductName} for $15.50 per month`
        );
        expect(coverageApprovalField.options[1].label).toBe(
            "I'm interested in another coverage amount or product, end this application."
        );
        expect(spyDebugLogger).toHaveBeenCalledWith(
            expect.stringContaining('CoverageAdjustmentHandler Options Count').
            expect.anything()
        );
    });

    test('CoverageAdjustmentHandler - success, without content authoring', async () => {
        const spyDebuglogger = jest.spyOn(logger, 'debug');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        const productName = 'product';
        requestContext.insuranceApp = new InsuranceApplication();
        productSpecSection.sectionCode = 'CONTENT-AUTHORING';
        productSpecSection.settings = [{} as unknown as ProductSpecSetting];
        productSpecification.sections = [productSpecSection]:

        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        dataValues.set(
            dfi.LifeInsuranceProductName,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductName, productName)
        );
        dataValues.set(dfi.AdjustedCoverage, new InsuranceAppDataValue(dfi.AdjustedCoverage, "10000*));
        dataValues.set(
            dfi.AdjustedCoverageMonthlyPremium,
            new InsuranceAppDataValue(dfi.AdjustedCoverageMonthlyPremium, '15.50')
        );
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-TL-ADJUST-COVERAGE',
            fieldGroups: [
                {
                    groupCode: 'GROUP-COVERAGE-CONFIRMATION',
                    dataFields:[
                        {
                            fieldCode: 'FIELD-COVERAGE-ADJUST-APPROVAL',
                        },
                    ],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const fieldGroup = nextsegment.fieldroups.find(fg) => fg.groupcode === 'GRoup-COVERAGE-CONFIRMATION');
        const coverageApprovalField = fieldGroup.dataFields.find(
            (df) => df.fieldCode === dfi.CoverageAdjustmentApproval
        );
        const handler = new CoverageAdjustmentHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);
        expect(coverageApprovalField.options.length).toBe(2);
        expect(coverageApprovalField.options[0].label).toBe(
            `I'd like to buy an additional $10,000.00 of ${productName} for $15.50 per month`
        );
        expect(coverageApprovalField.options[1].label).toBe(
            "I'm interested in another coverage amount or product, end this application."
        );
        expect(spyDebugLogger).toHaveBeenCalledWith(
            expect.stringContaining('CoverageAdjustmentHandler Options Count').
            expect.anything()
        );
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 12. `InsuranceApp/src/utils/dynamic_fields/__test__/DynamicFieldUpdater.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/__test__/DynamicFieldUpdater.test.ts" type=".ts" size="4829" lines="117" chars="4829" startLine="2930" endLine="3050" -->
```ts
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory } from '../../../models/DataFieldInventory.js';
import type { DynamicFieldHandler } from '../DynamicFieldHandler.js';
import { DynamicFieldUpdater } from '../DynamicFieldUpdater.js';

describe('DynamicFieldUpdater Test Cases', () => {
    test('Update only changed values', async () => {
        let changedValueUpdated = false;
        let unchangedValueUpdated = false;
        let newWalueUpdated = false;

        const handlerForChangedField: DynamicFieldHandler = {
            associatedFields: ['FIELD-THAT-CHANGED'],
            updateDataValues: async (_requestContext, _dataValues) => {
                changedValueUpdated = true;
                return [];
            },
        };

        const handlerForUnchangedField: DynamicFieldHandler = {
            associatedFields: ["FIELD-THAT-DIDN'T-CHANGE"],
            updateDataValues: async (_requestContext, _dataValues) => {
                unchangedValueUpdated = true;
                return [];
            },
        };

        const handlerForNewField: DynamicFieldHandler = {
            associatedFields: ["FIELD-THAT'S-NEW"],
            updateDataValues: async (_requestContext, _dataValues) => {
                newWalueUpdated = true;
                return [];
            },
        };

        const mockRegistry = new Map<string, DynamicFieldHandler[]>([
            [handlerForChangedField.associatedFields[0], [handlerForChangedField]],
            [handlerForUnchangedField.associatedFields[0], [handlerForUnchangedField]],
            [handlerForNewField.associatedFields[0], [handlerForNewField]],
        ]);

        const dynamicFieldUpdater = new DynamicFieldUpdater(mockRegistry);

        const originalDataValues = new Map<string, InsuranceAppDataValue>([
            ['FIELD-THAT-CHANGED', new InsuranceAppDataValue('FIELD-THAT-CHANGED', 'OLD1')],
            ["FIELD-THAT-DIDN'T-CHANGE", new InsuranceAppDataValue("FIELD-THAT-DIDN'T-CHANGE", 'OLD2')],
        ]);

        const updatedDataValues = new Map<string, InsuranceAppDataValue>([
            ['FIELD-THAT-CHANGED', new InsuranceAppDataValue('FIELD-THAT-CHANGED', 'NEW1')],
            ["FIELD-THAT-DIDN'T-CHANGE", new InsuranceAppDataValue("FIELD-THAT-DIDN'T-CHANGE", 'OLD2')],
            ["FIELD-THAT'S-NEW", new InsuranceAppDataValue("FIELD-THAT'S-NEW", 'NEW2')],
        ]);

        await dynamicFieldUpdater.updateIfChanged(null, originalDataValues, updatedDataValues);

        expect(changedValueUpdated).toBe(true);
        expect(unchangedValueUpdated).toBe(false);
        expect(newValueUpdated).toBe(true);
    });

    test('Test associated form categories', async () => {
        // run handler with associated form category that does NOT match

        let changedValueUpdated = false;

        const handlerWithDifferentCategory: DynamicFieldHandler = {
            associatedFields: ["FIELD-THAT-CHANGED'],
            associatedFormCategories: new Set(['ANOTHER-FORM-CATEGORY']),

            updateDataValues: async (_requestContext, _dataValues) => {
                changedValueUpdated = true;
                return [];
            },
        };

        let mockRegistry = new Map<string, DynamicFieldHandler[]>([
            [handlerWithDifferentCategory.associatedFields[0]. [handlerWithDifferentCategory]],
        ]);

        let dynamicFieldUpdater = new DynamicFieldUpdater(mockRegistry);

        const originalDataValues = new Map<string, InsuranceAppDataValue>([
            ['FIELD-THAT-CHANGED', new InsuranceAppDataValue('FIELD-THAT-CHANGED', 'OLD1')],
        ]);

        const updatedDataValues = new Map<string, InsuranceAppDataValue>([
            [
                dataFieldInventory.FormCategory,
                new InsuranceAppDataValue(dataFieldInventory.FormcCategory, 'SOME-FORM-CATEGORY'),
            ],
            ['FIELD-THAT-CHANGED', new InsuranceAppDataValue('FIELD-THAT-CHANGED', 'NEW1')],
        ]);

        await dynamicFieldUpdater.updateIfChanged(null, originalDataValues, updatedDataValues);

        expect(changedValueUpdated).toBe(false);

        // ... now run handler with associated form category that matches

        const handlerWithCategory: DynamicFieldHandler = {
            ...handlerWithDifferentCategory.
            associatedFormCategories: new Set(['SOME-FORM-CATEGORY']),
        };

        mockRegistry = new Map<string, DynamicFieldHandler[]>([
            [handlerWithCategory.associatedFields[0], [handlerWithCategory]],
        ]);

        dynamicFieldUpdater = new DynamicFieldUpdater(mockRegistry);

        await dynamicFieldUpdater.updateIfChanged(null, originalDataValues, updatedDataValues);

        expect(changedValueUpdated).toBe(true);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 13. `InsuranceApp/src/utils/dynamic_fields/__test__/DynamicTemplateUpdater.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/__test__/DynamicTemplateUpdater.test.ts" type=".ts" size="11588" lines="251" chars="11588" startLine="3056" endLine="3310" -->
```ts
import type { DataField } from '../../../models/components/DataField.js';
import type { FieldGroup } from '../../../models/components/FieldGroup.js';
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory } from '../../../models/DataFieldInventory.js';
import { InsuranceApplication } from '../../../models/InsuranceApp.js';
import { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import { formCategories } from '../../FormCategories.js';
import type { RequestContext } from '../../RequestContext.js';
import type { DynamicTemplateHandler } from '../DynamicTemplateHandler.js';
import { handlerRegistry } from '../DynamicTemplateHandlerRegistry.js';
import { DynamicTemplateUpdater } from '../DynamicTemplateUpdater.js';

describe('DynamicTemplateUpdater Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    test('Update only changed values', async () => {
        const templateHandler: DynamicTemplateHandler = {
            associatedFields: ['FIELD-TO-UPDATE'],
            updateTemplateSpec: async (_requestContext, dataFieldsMap, _dataValues) => {
                const dataFieldEntries = dataFieldsMap.get('FIELD-TO-UPDATE');
                // eslint-disable-next-line no-return-assign, no-param-reassign
                dataFieldEntries.forEach((entry) => (entry.value = 'NEW VALUE'));
            },
        };

        const nextSegment = {
            fieldGroups: [
                {
                    dataFields:[
                        {
                            fieldCode: 'FIELD-TO-UPDATE',
                            value: 'OLD VALUE 1',
                        },
                        {
                            fieldCode: 'FIELD-UNCHANGED',
                            value: 'OLD VALUE 2',
                        },
                    ],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:

        const mockRegistry = new Map<string, DynamicTemplateHandler[]>([
            [templateHandler.associatedFields[0], [templateHandler]],
        ]);

        const dynamicTemplateUpdater = new DynamicTemplateUpdater(mockRegistry);

        const mockRequestContext: RequestContext = {
            corrId: '',
            insuranceApp: new InsuranceApplication(),
            tenantId: "",
            jwt: '',
            contractNumber: '',
        } as unknown as RequestContext;
        await dynamicTemplateUpdater.update(mockRequestContext, nextSegment, null);

        expect(nextSegment.fieldGroups[0].dataFields.length).toBe(2);
        expect(nextSegment.fieldGroups[0].dataFields[0].fieldCode).toBe("FIELD-TO-UPDATE');
        expect(nextSegment.fieldGroups[0].dataFields[0].value).toBe('NEW VALUE');
        expect(nextsegment.fieldGroups[0] .dataFields[1].fieldcode).toBe("FIELD-UNCHANGED');
        expect(nextSegment.fieldGroups[0].dataFields[1].value).toBe('OLD VALUE 2');
    });

    test.each(Object.values(formcategories.allCategories()(
        'Update - Runs only handlers setup for %p forms.',
        async (formCategory: string) => {
            const requestContext = {} as RequestContext;
            requestContext.corrId = 'corrId';
            requestContext.insuranceApp = new InsuranceApplication();
            requestContext.insuranceApp.insuranceAppTemplateId = 'templateId';
            const nextSegment = new InsuranceSegmentJsonObj();
            const testGroup = { groupCode: 'GROUP-TEST', dataFields: [] } as unknown as FieldGroup;
            nextSegment.fieldGroups = [testGroup];
            const dataValues = new Map<string, InsuranceAppDataValue>([
                [
                    dataFieldInventory.FormCategory,
                    { fieldCode: dataFieldInventory.FormCategory, value: formCategory } as InsuranceAppDataValue,
                ],
            ]];
            const handlerSet = new Set<DynamicTemplateHandler>();
            Array.from(handlerRegistry.values()).forEach((handlerArray) => {
                handlerArray.forEach((handler) => handlerSset.add(handler);
            });
            const mockedHandlersThatShouldRun = new Set<jest.SpyInstance>();
            const mockedHandlersThatShouldNotRun = new Set<jest.SpyInstance>();
            const fieldCodeSet = new Set<string>();
            const handlerNamesThatShouldNotRun = Array.from(handlerSet)
                .filter(
                    (handler) => handler.associatedFormCategories && !handler.associatedFormCategories.has(formCategory)
                )
                .map(handler) => handler.constructor.name);
            Array.from(handlerSet).forEach((handler) => {
                const mockHandler = jest.spyOn(handler, 'updateTemplateSpec');
                mockHandler.mockResolvedValue();
                mockHandler.mockName(handler.constructor.name);
                if ( !handler.associatedFormCategories || handler.associatedFormCategories.has(formCategory)) {
                    mockedHandlersThatShouldRun.add(mockHandler);
                } else {
                    mockedHandlersThatShouldNotRun.add(mockHandler);
                }
                handler.associatedFields.forEach((fieldCode) => {
                    fieldCodeSet.add(fieldCode);
                });
            });

            fieldCodeSet.forEach((fieldCode) => testGroup.dataFields.push({ fieldCode, value: `value' } as DataField));

            const templateUpdater = new DynamicTemplateUpdater(handlerRegistry);

            await templateUpdater.update(requestContext, nextSegment, dataValues);

            mockedHandlersThatShouldRun.forEach((spyInstance) => {
                expect(spyInstance).toHaveBeenCalledTimes(1);
            });

            mockedHandlersThatShouldNotRun.forEach((spyInstance) => {
                expect(spyInstance).not.toHaveBeenCalled();
            });

expect(mockedHandlersThatShouldNotRun.size).toBe(handlerNamesThatShouldNotRun.length);
        }
    ];

    test('Only run associated handlers for a given app experience', async () => {
        const templateHandlerThis: DynamicTemplateHandler = {
            associatedFields: ["FIELD-THIS'],
            associatedAppExperience: 'THIS',
            updateTemplateSpec: async (_requestContext, dataFieldsMap, _dataValues) => {
                const dataFieldEntries = dataFieldsMap.get('FIELD-THIS');
                // eslint-disable-next-line no-return-assign, no-param-reassign
                dataFieldEntries.forEach((entry) => (entry.value = 'NEW VALUE'));
            },
        };
        const templateHandlerThat: DynamicTemplateHandler = ({
            associatedFields: ["FIELD-THAT'],
            associatedAppExperience: 'THAT',
            updateTemplateSpec: async (_requestContext, dataFieldsMap, _dataValues) => {
                const dataFieldEntries = dataFieldsMap.get('FIELD-THAT');
                // eslint-disable-next-line no-return-assign, no-param-reassign
                dataFieldEntries.forEach((entry) => (entry.value = 'NEW VALUE'));
            },
        };

        const nextSegment = {
            fieldGroups: [
                {
                    dataFields:[
                        {
                            fieldCode: 'FIELD-THIS',
                            value: 'OLD VALUE',
                        },
                        {
                            fieldCode: 'FIELD-THAT',
                            value: 'OLD VALUE',
                        },
                    ],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:

        const mockRegistry = new Map<string, DynamicTemplateHandler[]>([
            [templateHandlerThis.associatedFields[0], [templateHandlerThis]],
            [templateHandlerThat.associatedFields[0], [templateHandlerThat]],
        ]);

        const dynamicTemplateUpdater = new DynamicTemplateUpdater(mockRegistry);

        const mockRequestContext: RequestContext = {
            corrId: '',
            insuranceApp: new InsuranceApplication(),
            tenantId: "",
            jwt: '',
            contractNumber: '',
        } as unknown as RequestContext;
        const dataValuesMap = new Map<string, InsuranceAppDataValue>();
        dataValuesMap.set(
            'FIELD-APPLICATION-EXPERIENCE',
            new InsuranceAppDataValue('FIELD-APPLICATION-EXPERIENCE', 'THAT')
        );
        await dynamicTemplateUpdater.update(mockRequestContext, nextSegment, dataValuesMap);

        expect(nextSegment.fieldGroups[0].dataFields.length).toBe(2);
        expect(nextSegment.fieldGroups[0].dataFields[0].fieldCode).toBe("FIELD-THIS');
        expect(nextSegment.fieldGroups[0].dataFields[0].value).toBe('OLD VALUE');
        expect(nextsegment.fieldGroups[0] .dataFields[1].fieldcode).toBe("FIELD-THAT');
        expect(nextSegment.fieldGroups[0].dataFields[1].value).toBe('NEW VALUE');
    });
});

describe('DynamicTemplateUpdater - health question submit field dispatch', () => {
    const requestContext = {
        corrId: 'corr-1',
        insuranceApp: { insuranceAppTemplateId: 'template-1', healthQuestionsJSON: '[]' },
    } as unknown as RequestContext;

    const handlerFor = (fieldCode: string): DynamicTemplateHandler => handlerRegistry.get(fieldCode)[0];

    const segmentWithSubmitField = (fieldCode: string): InsuranceSegmentJsonObj =>
        ({
            segmentCode: 'SEGMENT-HEALTH-QUESTIONS',
            fieldGroups: [{ dataFields: [[[ fieldcode, value: *· }] }],
        1) as unknown as InsuranceSegmentJsonObj:

    afterEach(() =>{
        jest.restoreAllMocks();
    });

    test('runs only the old health questions handler for -OLD submit fields', async () => {
        const oldHandler = jest
            .spyOn(handlerFor('FIELD-SUBMIT-HEALTH-QUESTIONS-OLD'), 'updateTemplateSpec')
            .mockResolvedValue(undefined);
        const rawHandler = jest
            .spyOn(handlerFor("FIELD-SUBMIT-HEALTH-QUESTIONS'), 'updateTemplateSpec')
            .mockResolvedValue(undefined);
        oldHandler.mockClear();
        rawHandler.mockClear();

        await new DynamicTemplateUpdater(handlerRegistry).update(
            requestContext,
            segmentWithSubmitField('FIELD-SUBMIT-HEALTH-QUESTIONS-OLD'),
            new Map<string, InsuranceAppDataValue>()
        );

        expect(oldHandler).toHaveBeenCalledTimes(1);
        expect(rawHandler).not.toHaveBeenCalled();
    });

    test('runs only the raw health questions handler for plain submit fields', async () => {
        const oldHandler = jest
            .spyOn(handlerFor('FIELD-SUBMIT-HEALTH-QUESTIONS-OLD'), 'updateTemplateSpec')
            .mockResolvedValue(undefined);
        const rawHandler = jest
            .spyOn(handlerFor("FIELD-SUBMIT-HEALTH-QUESTIONS'), 'updateTemplateSpec')
            .mockResolvedValue(undefined);
        oldHandler.mockClear();
        rawHandler.mockClear();

        await new DynamicTemplateUpdater(handlerRegistry).update(
            requestContext,
            segmentWithSubmitField('FIELD-SUBMIT-HEALTH-QUESTIONS'),
            new Map<string, InsuranceAppDataValue>()
        );

        expect(rawHandler).toHaveBeenCalledTimes(1);
        expect(oldHandler].not.toHaveBeencCalled());
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 14. `InsuranceApp/src/utils/dynamic_fields/__test__/EditLinksHandler.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/__test__/EditLinksHandler.test.ts" type=".ts" size="3616" lines="116" chars="3616" startLine="3316" endLine="3435" -->
```ts
import { v4 as uuid } from 'uuid';
import { InsuranceApplication } from '../../../models/InsuranceApp.js';
import type { InsuranceSegment } from '../../../models/InsuranceSegment.js';
import type { RequestContext } from '../../RequestContext.js';
import { EditLinksHandler } from '../EditLinksHandler.js';

describe('EditLinksHandler Test Cases', () => {
    const createMockSegment = (segmentCode: string, sectionNumber: number, segmentNumber: number): InsuranceSegment => {
        return {
            segmentCode,
            sectionNumber,
            segmentNumber,
        } as unknown as InsuranceSegment;
    };

    const mockRequestContext = (segments: InsuranceSegment[]): RequestContext => {
        const insuranceApp = new InsuranceApplication();
        insuranceApp.insuranceAppId = uuid();
        insuranceApp.segments = segments;

        return {
            corrId: uuid(),
            insuranceApp,
            tenantId: uuid(),
            jwt: '',
            contractNumber: '',
        } as unknown as RequestContext;
    };

    test('Successful update of edit links', () => {
        const segments = [createMockSegment('SEGMENT-1', 1, 2), createMockSegment('SEGMENT-2', 3, 4)];

        const requestContext = mockRequestContext(segments);

        const dataFieldsMap = new Map([
            [
                'FIELD-1'.
                [
                    {
                        fieldType: 'input',
                    },
                    {
                        fieldType: 'edit-link',
                        value: 'SEGMENT-1',
                    },
                ],
            ],
            [
                'FIELD-2',
                [
                    {
                        fieldType: 'input',
                    },
                    {
                        fieldType: 'edit-link',
                        value: 'SEGMENT-2',
                    },
                ],
            ],
            [
                'FIELD-3',
                [
                    {
                        fieldType: 'input',
                    },
                    {
                        fieldType: 'edit-button-link',
                        value: 'SEGMENT-2',
                    },
                ],
            ],
        ]);

        const editLinksHandler = new EditLinksHandler();
        editLinksHandler.updateTemplateSpec(requestContext, dataFieldsMap, null);

        expect(JSON.stringify(Array.from(dataFieldsMap.values())).toBe(
            JSON.stringify([
                [
                    {
                        fieldType: 'input',
                    },
                    {
                        fieldType: 'edit-link',
                        value: 'SEGMENT-1',
                        sectionNumber: 1,
                        segmentNumber: 2,
                    },
                ],
                [
                    {
                        fieldType: 'input',
                    },
                    {
                        fieldType: 'edit-link',
                        value: 'SEGMENT-2',
                        sectionNumber: 3,
                        segmentNumber: 4,
                    },
                ],
                [
                    {
                        fieldType: 'input',
                    },
                    {
                        fieldType: 'edit-button-link',
                        value: 'SEGMENT-2',
                        sectionNumber: 3,
                        segmentNumber: 4,
                    },
                ],
            ]]
        );
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 15. `InsuranceApp/src/utils/dynamic_fields/__test__/EnteredAccountNumberHandler.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/__test__/EnteredAccountNumberHandler.test.ts" type=".ts" size="4878" lines="108" chars="4878" startLine="3441" endLine="3552" -->
```ts
import { logger } from 'cmfg-dlx-common';
import type { DataField } from '../../../models/components/DataField.js';
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import type { RequestContext } from '../../RequestContext.js';
import { dataFieldInventory as dfi } from '../../../models/DataFieldInventory.js';
import { EnteredAccountNumberHandler } from '../EnteredAccountNumberHandler.js';

describe('EnteredAccountNumberHandler Test Cases', (() => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    test('EnteredAccountNumberHandler - Fails because of field groups not present', async () =>{
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new EnteredAccountNumberHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledTimes(1);
        expect(spyWarnLogger).toHaveBeenCalledWith(expect.stringContaining('segment does not have'), expect.anything());
    });

    test('EnteredAccountNumberHandler - Fails because no FIELD-PAYMENT-ACCOUNT-NUMBER datavalue', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
            fieldGroups: [
                {
                    groupCode: 'GROUP-PAYMENT-DETAILS',
                    dataFields: [
                        {
                            fieldCode: 'FIELD-PAYMENT-ACCOUNT-NUMBER',
                        },
                    ],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new EnteredAccountNumberHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledTimes(1);
        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('cannot find data value').
            expect.anything()
        );
    });

    test('EnteredAccountNumberHandler - failure, No FIELD-PAYMENT-ACCOUNT-NUMBER-MASKED', async(">
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
            fieldGroups: [
                {
                    groupCode: 'GROUP-PAYMENT-DETAILS',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new EnteredAccountNumberHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledTimes(1);
        expect(spyWarnLogger).toHaveBeenCalledWith(expect.stringContaining('cannot find field'), expect.anything());
    });

    test('EnteredAccountNumberHandler - success', async () => {
        const spyDebuglogger = jest.spyOn(logger, 'debug');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map([
            [dfi.BillingAccountNumberMasked, new InsuranceAppDatavalue(dfi.BillingAccountNumberMasked, *****6789')],
        ]);
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
            fieldGroups: [
                {
                    groupCode: 'GROUP-PAYMENT-DETAILS',
                    dataFields: [
                        {
                            fieldCode: 'FIELD-PAYMENT-ACCOUNT-NUMBER',
                        },
                    ],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new EnteredAccountNumberHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyDebuglogger).toHaveBeencCalledwith(expect.stringcontaining('Masked Acct No.set'), expect.anything());
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 16. `InsuranceApp/src/utils/dynamic_fields/__test__/ExistingCoverageReviewHandler.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/__test__/ExistingCoverageReviewHandler.test.ts" type=".ts" size="14279" lines="334" chars="14279" startLine="3558" endLine="3895" -->
```ts
import { logger } from 'cmfg-dlx-common';
import type { DataField } from '../../../models/components/DataField.js';
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory } from '../../../models/DataFieldInventory.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import type { RequestContext } from '../../RequestContext.js';
import { ExistingCoverageReviewHandler } from '../ExistingCoverageReviewHandler.js';

describe('ExistingCoverageReviewHandler Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    test('ExistingCoverageReviewHandler - Fails because of field groups not present', async () "
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-REVIEW-APPLICATION',
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new ExistingCoverageReviewHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledTimes(1);
        expect(spyWarnLogger).toHaveBeenCalledWith(expect.stringContaining('segment does not have'), expect.anything());
    });

    test('ExistingCoverageReviewHandler - Fails because of existing coverage field group not found', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-REVIEW-APPLICATION',
            fieldGroups: [
                {
                    groupCode: 'GROUP-1',
                    dataFields: [],
                },
                {
                    groupCode: 'GROUP-2',
                    dataFields: [],
                },
                {
                    groupCode: 'GROUP-3',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new ExistingCoverageReviewHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledTimes(1);
        expect(spyWarnLogger).toHaveBeenCalledWith(expect.stringContaining('fieldGroup not found'), expect.anything());
    });

    test('ExistingCoverageReviewHandler - success with existing coverage', async () => {
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map([
            [
                dataFieldInventory.ExistingCoverageCheck,
                new InsuranceAppDataValue(dataFieldInventory.ExistingCoverageCheck, 'true'),
            ],
            [
                'FIELD-EXISTING-COVERAGE-NAME-0',
                new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty Mutual Insurance Company'),
            ],
            [
                'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
                new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O'.'123456789'),
            ],
        ]);
        const additionalInfoFieldGroup = {
            groupCode: 'GROUP-REVIEW-ADDITIONAL-INFORMATION',
            dataFields: [I as any[],
        };
        const existingCoverageFieldGroup = {
            groupCode: 'GROUP-REVIEW-EXISTING-COVERAGE',
            dataFields: [I as any[],
            hidden: true,
        };
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-REVIEW-APPLICATION',
            fieldGroups: [
                {
                    groupCode: 'GROUP-1',
                    dataFields: [],
                },
                additionalInfoFieldGroup,
                existingCoverageFieldGroup,
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new ExistingCoverageReviewHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        // Additional info field group should have coverage check field
        expect(additionalInfoFieldGroup.dataFields.length).toBe(1);
        expect(additionalInfoFieldGroup.dataFields[0] as any).fieldcode).toBe("FIELD-R-CURRENT-COVERAGE-CHECK');
        expect(additionalInfoFieldGroup.dataFields[0] as any).value).toBe('Yes');

        // Existing coverage field group should be visible and have coverage details
        expect(existingCoverageFieldGroup.hidden).toBe(false);
        expect(existingCoverageFieldGroup.dataFields.length).toBe(2);
        expect(existingCoverageFieldGroup.dataFields[0]).toEqual(
            expect.objectContaining({
                fieldCode: 'FIELD-EXISTING-COVERAGE-COMPANY-NAME-O',
                fieldLabel: 'Company name',
                value: 'Liberty Mutual Insurance Company',
                maxLength: 150,
            }]
        );
        expect(existingCoverageFieldGroup.dataFields[1]).toEqual(
            expect.objectContaining({
                fieldCode: 'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
                fieldLabel: 'Policy number',
                value: '123456789',
                maxLength: 50,
            }]
        );
    });

    test('ExistingCoverageReviewHandler - success without existing coverage', async () => {
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map([
            [
                dataFieldInventory.ExistingCoverageCheck,
                new InsuranceAppDataValue(dataFieldInventory.ExistingCoverageCheck, 'false').
            ],
        ]);
        const additionalInfoFieldGroup = {
            groupCode: 'GROUP-REVIEW-ADDITIONAL-INFORMATION',
            dataFields: [],
        };
        const existingCoverageFieldGroup = {
            groupCode: 'GROUP-REVIEW-EXISTING-COVERAGE',
            dataFields: [],
            hidden: true,
        };
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-REVIEW-APPLICATION',
            fieldGroups: [
                {
                    groupCode: 'GROUP-1',
                    dataFields: [],
                },
                additionalInfoFieldGroup,
                existingCoverageFieldGroup,
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new ExistingCoverageReviewHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        // Additional info field group should only have the coverage check field with 'No' value
        expect(additionalInfoFieldGroup.dataFields.length).toBe(1);
        expect(additionalInfoFieldGroup.dataFields[0]).toEqual(
            expect.objectContaining({
                fieldCode: 'FIELD-R-CURRENT-COVERAGE-CHECK',
                fieldLabel: 'Current coverage',
                value: 'No',
                presentationOrder: 4,
            }]
        );

        // Existing coverage field group should remain hidden with no fields added
        expect(existingCoverageFieldGroup.hidden).toBe(true);
        expect(existingCoverageFieldGroup.dataFields.length).toBe(0);
    });

    test('ExistingCoverageReviewHandler - success with multiple existing coverage entries', async()=>
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map([
            [
                dataFieldInventory.ExistingCoverageCheck,
                new InsuranceAppDataValue(dataFieldInventory.ExistingCoverageCheck, 'true'),
            ],
            [
                'FIELD-EXISTING-COVERAGE-NAME-0',
                new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty Mutual'),
            ],
            [
                'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
                new InsuranceAppDataValue('"FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O', 'POL-001'),
            ],
            [
                'FIELD-EXISTING-COVERAGE-NAME-1',
                new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-1', 'State Farm'),
            ],
            [
                'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-1',
                new InsuranceAppDataValue('"FIELD-EXISTING-COVERAGE-POLICY-NUMBER-1', 'POL-002'),
            ],
        ]);
        const additionalInfoFieldGroup = {
            groupCode: 'GROUP-REVIEW-ADDITIONAL-INFORMATION',
            dataFields: [I as any[],
        };
        const existingCoverageFieldGroup = {
            groupCode: 'GROUP-REVIEW-EXISTING-COVERAGE',
            dataFields: [I as any[],
            hidden: true,
        };
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-REVIEW-APPLICATION',
            fieldGroups: [
                {
                    groupCode: 'GROUP-1',
                    dataFields: [],
                },
                additionalInfoFieldGroup,
                existingCoverageFieldGroup,
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new ExistingCoverageReviewHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        // Existing coverage field group should have 4 fields (2 entries × 2 fields)
        expect(existingCoverageFieldGroup.dataFields.length).toBe(4);
        expect(existingcoverageFieldGroup.dataFields.map(f: any) => f.fieldcode)).toEqual([
            'FIELD-EXISTING-COVERAGE-COMPANY-NAME-O',
            'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            'FIELD-EXISTING-COVERAGE-COMPANY-NAME-1',
            'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-1',
        ]);
    });

    test('ExistingCoverageReviewHandler - success with empty policy number', async () => {
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map([
            [
                dataFieldInventory.ExistingCoverageCheck,
                new InsuranceAppDataValue(dataFieldInventory.ExistingCoverageCheck, 'true'),
            ],
            [
                'FIELD-EXISTING-COVERAGE-NAME-0',
                new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty Mutual'),
            ],
        ]);
        const existingCoverageFieldGroup = {
            groupCode: 'GROUP-REVIEW-EXISTING-COVERAGE',
            dataFields: [],
            hidden: true,
        };
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-REVIEW-APPLICATION',
            fieldGroups: [
                {
                    groupCode: 'GROUP-1',
                    dataFields: [],
                },
                {
                    groupCode: 'GROUP-REVIEW-ADDITIONAL-INFORMATION',
                    dataFields: [],
                },
                existingCoverageFieldGroup,
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new ExistingCoverageReviewHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        // Should have coverage name and policy number fields with 'Not Provided' as default
        expect(existingCoverageFieldGroup.dataFields.length).toBe(2);
        expect(existingCoverageFieldGroup.dataFields[1]).toEqual(
            expect.objectContaining({
                fieldCode: 'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
                value: 'Not Provided',
            }]
        );
    });

    test('ExistingCoverageReviewHandler - TAWL style review with no existing coverage group still shows replacement answer', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map([
            [
                dataFieldInventory.ExistingCoverageCheck,
                new InsuranceAppDataValue(dataFieldInventory.ExistingCoverageCheck, 'true'),
            ],
            [
                'FIELD-EXISTING-COVERAGE-NAME-O',
                new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Should Not Be Rendered Here'),
            ],
        ]);
        const additionalInfoFieldGroup = {
            groupCode: 'GROUP-REVIEW-ADDITIONAL-INFORMATION',
            dataFields: [] as any[],
        };
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-REVIEW-APPLICATION',
            fieldGroups: [
                {
                    groupCode: 'GROUP-REVIEW-APPLICATION-HEALTH',
                    dataFields: [],
                },
                additionalInfoFieldGroup,
                {
                    groupCode: 'GROUP-SUBMIT-REVIEW-APPLICATION',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new ExistingCoverageReviewHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(additionalInfoFieldGroup.dataFields.length).toBe(1);
        expect(additionalInfoFieldGroup.dataFields[0]).toEqual(
            expect.objectContaining({
                fieldCode: 'FIELD-R-CURRENT-COVERAGE-CHECK',
                fieldLabel: 'Current coverage',
                value: 'Yes',
                presentationOrder: 4,
            }]
        );

        // Missing GROUP-REVIEW-EXISTING-COVERAGE should no longer warn/fail for TAWL DTC style review segments.
        expect(spywarnLogger).not.toHaveBeencCalledwith(
            expect.stringContaining('fieldGroup not found'),
            expect.anything()
        );
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 17. `InsuranceApp/src/utils/dynamic_fields/__test__/FinalRateHandler.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/__test__/FinalRateHandler.test.ts" type=".ts" size="8498" lines="167" chars="8498" startLine="3901" endLine="4071" -->
```ts
import { logger } from 'cmfg-dlx-common';
import type { DataField } from '../../../models/components/DataField.js';
import type { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { ProductInfo } from '../../../models/components/ProductInfo.js';
import { dataFieldInventory } from '../../../models/DataFieldInventory.js';
import { InsuranceApplication } from '../../../models/InsuranceApp.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import type { ProductSpecSetting } from '../../ProductConfigUtils.js';
import { ProductSpecification, ProductSpecSection } from '../../ProductConfigUtils.js';
import type { RequestContext } from '../../RequestContext.js';
import { FinalRateHandler } from '../FinalRateHandler.js';

describe('FinalRateHandler Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    const nextSegment: InsuranceSegmentJsonObj = {
        segmentCode: 'SEGMENT-FINAL-RATE',
        fieldGroups:[
            {
                groupCode: 'GROUP-FINAL-RATE',
                groupTitle: "We've put together your best offer- check it out!",
            },
            {
                groupCode: 'GROUP-SUBMIT-FINAL-RATE',
                groupSubTitle: '',
            },
        ],
    } as unknown as InsuranceSegmentJsonObj;

    test('updateTemplateSpec - Fails because of missing RequestContext', async () => {
        const spyErrorlogger = jest.spyOn(logger, 'error');
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new FinalRateHandler();

        await handler.updateTemplateSpec(undefined, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(1);
        expect(spyErrorLogger).toHaveBeencCalledwith(
            expect.stringContaining('Failed to run FinalRateHandler.  Invalid RequestContext.'),
            expect.anything()
        );
    });

    test('updateTemplateSpec - Fails because of missing InsuranceApp', async () => {
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const requestContext = {} as RequestContext;
        const handler = new FinalRateHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(1);
        expect(spyErrorLogger).toHaveBeencCalledwith(
            expect.stringContaining('Failed to run FinalRateHandler. Invalid InsuranceApp.').
            expect.anything()
        );
    });

    test('updateTemplateSpec - Fails because of final rates field group not found', async () =>{
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-FINAL-RATE',
            fieldGroups: [
                {
                    groupCode: 'GROUP-ANYTHING',
                    groupSubTitle: '',
                },
                {
                    groupCode: '',
                    groupSubTitle: '',
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const spyErrorlogger = jest.spyOn(logger, 'error');
        const value: string = 'something';
        const value2: string = 'something2';
        const value3: string = 'something3';
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.coreProduct = new ProductInfo();
        requestContext.insuranceApp.coreProduct.productId = 'productId';
        const pdfDataField = { fieldCode: dataFieldInventory.TermsDocumentsLink } as DataField;
        const authDataField = { fieldCode: dataFieldInventory.TermsAuthorization } as DataField;
        const privacyPolicyDataField = { fieldCode: dataFieldInventory.TermsPrivacyPolicy } as DataField;
        const dataFieldsMap = new Map<string, DataField[]>([
            [dataFieldInventory.TermsDocumentsLink, [pdfDataField],
            [dataFieldInventory.TermsAuthorization, [authDataField],
            [dataFieldInventory.TermsPrivacyPolicy, [privacyPolicyDataField]],
        ]);
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'TERMS-DISCLAIMERS';
        productSpecSection.settings = [
            { settingCode: 'FIELD-TERMS-DISCLAIMER', value } as unknown as ProductSpecSetting,
            { settingCode: 'FIELD-TERMS-AUTHORIZATION', value: value2 } as unknown as ProductSpecSetting,
            { settingCode: "FIELD-TERMS-PRIVACY-POLICY', value: value3 } as unknown as ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new FinalRateHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(2);
        expect(spyErrorLogger).toHaveBeenCalledWith(expect.stringContaining('could not parse'));
        expect(spyErrorLogger).toHaveBeencCalledwith(
            expect.stringContaining('Failed to locate Final Rate field group.'),
            expect.anything()
        );
    });

    test('updateTemplateSpec - Successfully sets group title to approved text', async () => {
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.coreProduct = new ProductInfo();
        requestContext.insuranceApp.coreProduct.productId = 'productId';
        requestContext.insuranceApp.externalUnderwritingStatus = 'Approved';
        const approvedValue = "Hiya pal, you're approved!";
        const dataFieldsMap = new Map<string, DataField[]>();
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'CONTENT-AUTHORING';
        productSpecSection.settings = [
            { settingCode: 'FINAL-RATE-APPROVED-RATE-HEADER', value: approvedValue } as unknownas ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new FinalRateHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(nextSegment.fieldGroups[0] groupTitle).toBe(approvedValue);
    });

    test('updateTemplateSpec - Successfully sets group title to not-yet-approved text', async (">
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.coreProduct = new ProductInfo();
        requestContext.insuranceApp.coreProduct.productId = 'productId';
        requestContext.insuranceApp.externalUnderwritingStatus = 'Incomplete';
        const notYetApprovedValue = 'Dearest friend... I regret to inform you that your application is pending.';
        const dataFieldsMap = new Map<string, DataField[]>();
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'CONTENT-AUTHORING';
        productSpecSection.settings = [
            {
                settingCode: 'FINAL-RATE-PENDING-RATE-HEADER',
                value: notYetApprovedValue,
            } as unknown as ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new FinalRateHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(nextsegment.fieldGroups[0] .groupTitle).toBe(notYetApprovedValue);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 18. `InsuranceApp/src/utils/dynamic_fields/__test__/HealthquestionsHandler.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/__test__/HealthquestionsHandler.test.ts" type=".ts" size="6248" lines="154" chars="6248" startLine="4077" endLine="4234" -->
```ts
import { logger } from 'cmfg-dlx-common';
import type { DataField } from '../../../models/components/DataField.js';
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import type { RequestContext } from '../../RequestContext.js';
import { dataFieldInventory as dfi } from '../../../models/DataFieldInventory.js';
import { HealthQuestionsHandler } from '../HealthQuestionsHandler.js';
import { InsuranceApplication } from '../../../models/InsuranceApp.js';

describe('HealthQuestionsHandler Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    test('HealthQuestionsHandler - Fails because of field groups not present', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-HEALTH-QUESTIONS',
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new HealthQuestionsHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledTimes(1);
        expect(spyWarnLogger).toHaveBeenCalledWith(expect.stringContaining('segment does not have'), expect.anything());
    });

    test('HealthQuestionsHandler - SEGMENT-HEALTH-QUESTIONS cannot read health questions', async()=>
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2016 SITERM80')
        );
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, "WI')
        );
        datavalues.set(dfi.HealthQuestionsLocked, new InsuranceAppDataValue(dfi.HealthQuestionsLocked, 'false'));
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-HEALTH-QUESTIONS',
            fieldGroups: [
                {
                    groupCode: 'GROUP-HEALTH-QUESTIONS',
                    dataFields: [],
                },
                {
                    groupCode: 'GROUP-CHECK-RECORDS',
                    dataFields:[
                        {
                            fieldCode: 'FIELD-CHECK-RECORDS-PERMISSION',
                        },
                    ],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:

        const handler = new HealthQuestionsHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledwith(
            expect.stringContaining('No Health Questions attached'),
            expect.anything()
        );
    });

    test('HealthQuestionsHandler - SEGMENT-HEALTH-QUESTIONS', async () => {
        const spyDebuglogger = jest.spyOn(logger, 'debug');
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2016 SITERM80')
        );
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, "WI')
        );
        datavalues.set(dfi.HealthQuestionsLocked, new InsuranceAppDatavalue(dfi.HealthQuestionsLocked, 'false');
        datavalues.set(dfi.Tobaccouse, new InsuranceAppDatavalue(dfi.TobaccoUse, '1');
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-HEALTH-QUESTIONS',
            fieldGroups: [
                {
                    groupCode: 'GROUP-HEALTH-QUESTIONS',
                    dataFields: [],
                },
                {
                    groupCode: 'GROUP-CHECK-RECORDS',
                    dataFields:[
                        {
                            fieldCode: 'FIELD-CHECK-RECORDS-PERMISSION',
                        },
                    ],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:

        const questions = [
            {
                code: 'code1',
                answerType: 'yes-no',
            },
            {
                code: 'cQuestion1',
                answerType: 'yes-no',
                componentQuestions: [
                    {
                        code: 'c1',
                    },
                ],
            },
            {
                code: 'rQuestion1',
                answerType: 'yes-no',
                reflexiveQuestions: [
                    {
                        code: 'r1',
                        answerType: 'yes-no',
                    },
                ],
            },
            {
                code: 'Tobacco_User',
            },
            {
                code: 'feet',
            },
            {
                code: 'weight',
            },
        ];
        requestContext.insuranceApp.healthQuestionsJSON = JSON.stringify(questions);

        const handler = new HealthQuestionsHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyDebugLogger).toHaveBeencCalledwith(
            expect.stringContaining('Health Question dataFields').
            expect.anything()
        );
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 19. `InsuranceApp/src/utils/dynamic_fields/__test__/HealthquestionsRawHandler.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/__test__/HealthquestionsRawHandler.test.ts" type=".ts" size="8895" lines="217" chars="8895" startLine="4240" endLine="4460" -->
```ts
import { logger } from 'cmfg-dlx-common';
import type { DataField } from '../../../models/components/DataField.js';
import { InsuranceApplication } from '../../../models/InsuranceApp.js';
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from '../../../models/DataFieldInventory.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import type { RequestContext } from '../../RequestContext.js';
import { HealthQuestionsRawHandler ] from '../HealthQuestionsRawWHandler.js';

describe('HealthQuestionsRawHandler Test Cases', () => {
    afterEach(() =>{
        jest.clearAllMocks();
    });

    test('HealthQuestionsRawHandler - maps question labels and option labels for TAWL', async
        const requestcontext = ({
            corrId: 'corr-1',
            insuranceApp: {
                insuranceAppId: 'app-1',
                healthQuestionsJSON: JSON.stringify([
                    {
                        questionId: 'Q_Med_Hospitalized',
                        description: 'Have you been hospitalized?',
                    },
                    {
                        questionId: 'Q_SubMed_Heart_Other',
                        text: 'Other heart condition',
                    },
                ]),
            },
        } as RequestContext;

        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2024 MSIWLALB')
        );

        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-HEALTH-QUESTIONS',
            fieldGroups: [
                {
                    groupCode: 'GROUP-HEALTH-QUESTIONS',
                    dataFields:[
                        {
                            fieldCode: 'FIELD-HEALTH-QUESTION-Hospitalized',
                            fieldLabel: 'Q_Med_Hospitalized',
                            hidden: true,
                            options:[
                                {
                                    value: 'Q_SubMed_Heart_Other',
                                    label: '',
                                },
                            ],
                        },
                    ],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:

        const handler = new HealthQuestionsRawHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        const firstField = nextSegment.fieldGroups?.[0]?.dataFields?.[0] as any;
        expect(firstField.questionId).toEqual('Q_Med_Hospitalized');
        expect(firstField.fieldLabel).toEqual("Have you been hospitalized?');
        expect(firstField.hidden).toEqual(false);
        expect(firstField.options?.[0j?.label).toEqual('Other heart condition');
    });

    test('HealthQuestionsRawHandler - hides unresolved raw question IDs', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const requestContext = {
            corrId: 'corr-2',
            insuranceApp: {
                insuranceAppId: 'app-2',
                healthQuestionsJSON: JSON.stringify([
                    {
                        questionId: 'Q_Med_Another',
                        description: 'Another question',
                    },
                ]),
            },
        } as RequestContext;

        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2024 MSIWLALB')
        );

        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-HEALTH-QUESTIONS-CONTINUED',
            fieldGroups: [
                {
                    groupCode: 'GROUP-HEALTH-QUESTIONS-CONTINUED',
                    dataFields: [
                        {
                            fieldCode: 'FIELD-HEALTH-QUESTION-Unknown',
                            fieldLabel:'Q_Med_unknown',
                            required: true,
                            hidden: false,
                        },
                    ],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:

        const handler = new HealthQuestionsRawHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        const unresolvedField = nextSegment.fieldGroups?.[0]?.dataFields?.[0] as any;
        expect(unresolvedField.hidden).toEqual(true);
        expect(unresolvedField.required).toEqual(false);
        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('questionId not found in healthQuestionsJSON'),
            expect.anything()
        );
    });

    test('HealthQuestionsRawHandler - logs error when health questions are missing', async () =>{
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const requestContext = {
            corrId: 'corr-3',
            insuranceApp: new InsuranceApplication(),
        } as RequestContext;

        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2024 MSIWLALB')
        );

        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-HEALTH-QUESTIONS',
            fieldGroups: [
                {
                    groupCode: 'GROUP-HEALTH-QUESTIONS',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:

        const handler = new HealthQuestionsRawHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledwith(
            expect.stringContaining('No TAWL Health Questions attached to application').
            expect.anything()
        );
    });

    test.each([
        { productCode: '2016 SITERM80', expectedHidden: true },
        { productCode: '2017 SITERM80 B2', expectedHidden: false },
    ])(
        'HealthQuestionsRawHandler - TermLifeAA height and weight for $productCode',
        async ({ productCode, expectedHidden }) => {
            const requestContext = {
                corrId: 'corr-1',
                insuranceApp: {
                    insuranceAppId: 'app-1',
                    healthQuestionsJSON: JSON.stringify([1),
                },
            ↑ as RequestContext;

            const dataValues = new Map<string, InsuranceAppDataValue>();
            dataValues.set(
                dfi.LifeInsuranceProductCode,
                new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, productCode)
            );

            const nextSegment = {
                segmentCode: 'SEGMENT-TL-AA-HEALTH-QUESTIONS',
                fieldGroups: [
                    {
                        groupCode: 'GROUP-HEALTH-QUESTIONS',
                        dataFields: [
                            {
                                fieldCode: 'FIELD-HEALTH-QUESTION-HEIGHT',
                                fieldLabel: 'Height',
                                hidden: false,
                                required: true,
                            },
                            {
                                fieldCode: 'FIELD-HEALTH-QUESTION-WEIGHT',
                                fieldLabel: "Weight',
                                hidden: false,
                                required: true,
                            },
                        ],
                    },
                ],
            } as unknown as InsuranceSegmentJsonObj:

            await new HealthQuestionsRawHandler().updateTemplateSpec(
                requestContext,
                new Map<string, DataField[]>(),
                dataValues,
                nextSegment
            );

            const [height, weight] = nextSegment.fieldGroups?.[0]?.dataFields as any[];
            expect(height.hidden).toEqual(expectedHidden);
            expect(height.required).toEqual(lexpectedHidden);
            expect(weight.hidden).toEqual(expectedHidden);
            expect(weight.required).toEqual(lexpectedHidden);
        }
    ];
});

```
<!-- CODESCAN_FILE_END -->

---

### 20. `InsuranceApp/src/utils/dynamic_fields/__test__/HealthquestionsReviewHandler.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/__test__/HealthquestionsReviewHandler.test.ts" type=".ts" size="14991" lines="395" chars="14991" startLine="4466" endLine="4864" -->
```ts
import { logger } from 'cmfg-dlx-common';
import type { DataField } from '../../../models/components/DataField.js';
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import type { RequestContext } from '../../RequestContext.js';
import { dataFieldInventory as dfi } from '../../../models/DataFieldInventory.js';
import { HealthQuestionsReviewHandler } from '../HealthQuestionsReviewHandler.js';
import { InsuranceApplication } from '../../../models/InsuranceApp.js';

describe('HealthQuestionsReviewHandler Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    test('HealthQuestionsReviewHandler - Fails because of field groups not present', async () "
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-REVIEW-APPLICATION',
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new HealthQuestionsReviewHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledTimes(1);
        expect(spyWarnLogger).toHaveBeenCalledWith(expect.stringContaining('segment does not have'), expect.anything());
    });

    test('HealthQuestionsReviewHandler - SEGMENT-REVIEW-APPLICATION cannot read health questions', async () => {
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2016 SITERM80')
        );
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, "WI')
        );
        dataValues.set(dfi.HealthQuestionsLocked, new InsuranceAppDatavalue(dfi.HealthQuestionsLocked, 'false');
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-REVIEW-APPLICATION',
            fieldGroups: [
                {
                    groupCode: 'GROUP-HEALTH-QUESTIONS',
                    dataFields: [],
                },
                {
                    groupCode: 'GROUP-CHECK-RECORDS',
                    dataFields:[
                        {
                            fieldCode: 'FIELD-CHECK-RECORDS-PERMISSION',
                        },
                    ],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:

        const handler = new HealthQuestionsReviewHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledwith(
            expect.stringContaining('No Health Questions attached'),
            expect.anything()
        );
    });

    test('HealthQuestionsReviewHandler - SEGMENT-REVIEW-APPLICATION', async () => {
        const spyDebuglogger = jest.spyOn(logger, 'debug');
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-REVIEW-APPLICATION',
            fieldGroups: [
                {
                    groupCode: 'GROUP-REVIEW-APPLICATION-HEALTH',
                    dataFields: [],
                },
                {
                    groupCode: 'GROUP-2',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:

        const questions = [
            {
                code: 'code1',
                answerType: 'yes-no',
            },
            {
                code: 'question1',
                answerType: 'yes-no',
                group: 'Knockout',
                displayOrder: 1,
                componentQuestions: [],
            },
            {
                code: 'question2',
                answerType: 'yes-no',
                group: 'Knockout',
                displayOrder: 2,
                componentQuestions: [],
            },
            {
                code: 'question3',
                answerType: 'yes-no',
                group: 'Additional',
                displayOrder: 1,
                componentQuestions: [],
            },
            {
                code: 'cQuestion2',
                answerType: 'yes-no',
                componentQuestions: [
                    {
                        code: 'c1',
                    },
                ],
            },
            {
                code: 'rquestion1',
                answerType: 'yes-no',
                reflexiveQuestions: [
                    {
                        code: 'r1',
                        answerType: 'yes-no',
                    },
                ],
            },
            {
                code: 'Tobacco_User',
            },
            {
                code: 'feet',
            },
            {
                code: 'weight',
            },
        ];
        requestContext.insuranceApp.healthQuestionsJSON = JSON.stringify(questions);

        const handler = new HealthQuestionsReviewHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyDebugLogger).toHaveBeencCalledwith(
            expect.stringContaining('Loop thru Health Questions').
            expect.anything()
        );
        expect(spyDebugLogger).toHaveBeencCalledwith(
            expect.stringContaining('Health Question dataFields'),
            expect.anything()
        );
    });

    test('HealthQuestionsReviewHandler - error processing questions', async () => {
        const spyErrorlogger = jest.spyOn(logger, 'error');
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-REVIEW-APPLICATION',
            fieldGroups: [
                {
                    groupCode: 'GROUP-REVIEW-APPLICATION-HEALTH',
                    dataFields: [],
                },
                {
                    groupCode: 'GROUP-2',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:

        const questions = [
            {
                code: 'code1',
                answerType: 'yes-no',
            },
            {
                code: 'question1',
                answerType: 'yes-no',
                group: 'Knockout',
                displayOrder: 1,
                componentQuestions: [],
            },
            {
                code: 'question2',
                answerType: 'yes-no',
                group: 'Knockout',
                displayOrder: 2,
                componentQuestions: [],
            },
        ];
        requestContext.insuranceApp.healthQuestionsJSON = JSON.stringify(questions);

        const handler = new HealthQuestionsReviewHandler();
        handler['addFieldToForm'] = jest.fn().mockImplementationOnce(() => {
            throw new Error('Error');
        });

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeenCalledWith(
            expect.stringContaining('processing JSON Health Questions'),
            expect.anything()
        );
    });

    test('HealthQuestionsReviewHandler - wrong segment', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-OTHER',
            fieldGroups: [
                {
                    groupCode: 'GROUP-1',
                    dataFields: [],
                },
                {
                    groupCode: 'GROUP-2',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:

        const handler = new HealthQuestionsReviewHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('no handling defined for segment').
            expect.anything()
        );
    });

    test('HealthQuestionsReviewHandler - with _Other component question', async () => {
        const spyDebuglogger = jest.spyOn(logger, 'debug');
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set('FIELD-HQA-question2', new InsuranceAppDataValue('FIELD-HQA-question2', `true'));
        dataValues.set("FIELD-HQA-q2_Other', new InsuranceAppDataValue("FIELD-HQA-q2_Other', `true'));
        dataValues.set(
            'FIELD-HQA-q2_Other_Free_Text',
            new InsuranceAppDataValue('FIELD-HQA-q2_Other_Free_Text', 'test entry')
        );
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-REVIEW-APPLICATION',
            fieldGroups: [
                {
                    groupCode: 'GROUP-REVIEW-APPLICATION-HEALTH',
                    dataFields: [],
                },
                {
                    groupCode: 'GROUP-REVIEW-APPLICATION-HEALTH-CONTINUED',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:

        const questions = [
            {
                code: 'code1',
                answerType: 'yes-no',
            },
            {
                code: 'question1',
                answerType: 'yes-no',
                group: 'Knockout',
                displayOrder: 1,
                componentQuestions: [],
            },
            {
                code: 'question2',
                answerType: 'yes-no',
                group: 'Additional',
                displayOrder: 2,
                componentQuestions: [
                    {
                        code: 'q2_Other',
                    },
                    {
                        code: 'q2_Other_Free_Text',
                    },
                ],
            },
            {
                code: 'question3',
                answerType: 'yes-no',
                group: 'Additional',
                displayOrder: 1,
                componentQuestions: [],
            },
        ];
        requestContext.insuranceApp.healthQuestionsJSON = JSON.stringify(questions);

        const handler = new HealthQuestionsReviewHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyDebugLogger).toHaveBeencCalledwith(
            expect.stringContaining('Loop thru Health Questions').
            expect.anything()
        );
        expect(spyDebugLogger).toHaveBeencCalledwith(
            expect.stringContaining('Health Question dataFields').
            expect.anything()
        );
    });

    test('HealthQuestionsReviewHandler - TAWL routes continued raw questions to continued group', async ()) =>{
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();

        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set('FIELD-HQA-Q_Med_Tobacco', new InsuranceAppDataValue("FIELD-HQA-Q_Med_Tobacco', 'true');
        dataValues.set('FIELD-HQA-Q_SubMed_Heart', new InsuranceAppDataValue('FIELD-HQA-Q_SubMed_Heart', 'false'));
        dataValues.set(
            'FIELD-HQA-Q_Med_Past5Years_B',
            new InsuranceAppDataValue('FIELD-HQA-Q_Med_Past5Years_B', 'true')
        );

        const primaryHealthGroup = {
            groupCode: 'GROUP-REVIEW-APPLICATION-HEALTH',
            dataFields: [] as any[],
        };
        const continuedHealthGroup = {
            groupCode: 'GROUP-REVIEW-APPLICATION-HEALTH-CONTINUED',
            dataFields: [] as any[],
        };

        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-REVIEW-APPLICATION',
            fieldGroups: [primaryHealthGroup, continuedHealthGroup],
        } as unknown as InsuranceSegmentJsonObj:

        requestContext.insuranceApp.healthQuestionsJSON = JSON.stringify([
            {
                questionId: 'Q_Med_Tobacco',
                description: 'Tobacco use',
                answerType: 'yes-no',
                displayOrder: 1,
            },
            {
                questionId: 'Q_SubMed_Heart',
                description: 'Heart condition',
                answerType: 'yes-no',
                displayOrder: 2,
            },
            {
                questionId: 'Q_Med_Past5Years_B',
                description: 'Past 5 years - part B',
                answerType: 'yes-no',
                displayOrder: 3,
            },
        ]);

        const handler = new HealthQuestionsReviewHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(primaryHealthGroup.dataFields.map((f: any) => f.fieldcode).tocontain(
            "FIELD-HEALTH-QUESTION-Q_Med_Tobacco*
        );
        expect(primaryHealthGroup.dataFields.map((f: any) => f.fieldcode).not.tocontain(
            'FIELD-HEALTH-QUESTION-Q_SubMed_Heart'
        );
        expect(primaryHealthGroup.dataFields.map((f: any) => f.fieldcode).not.tocontain(
            *FIELD-HEALTH-QUESTION-Q_Med_Past5Years_B*
        );

        expect(continuedHealthGroup.dataFields.map((f: any) => f.fieldcode).tocontain(
            'FIELD-HEALTH-QUESTION-Q_SubMed_Heart'
        );
        expect(continuedHealthGroup.dataFields.map((f: any) => f.fieldcode).tocontain(
            "FIELD-HEALTH-QUESTION-Q_Med_Past5Years_B*
        );
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 21. `InsuranceApp/src/utils/dynamic_fields/__test__/PaymentMethodHandler.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/__test__/PaymentMethodHandler.test.ts" type=".ts" size="14834" lines="305" chars="14834" startLine="4870" endLine="5178" -->
```ts
import { logger } from 'cmfg-dlx-common';
import type { DataField } from '../../../models/components/DataField.js';
import type { DataFieldOption } from '../../../models/components/DataFieldOption.js';
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { ProductInfo } from '../../../models/components/ProductInfo.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
limport { dataFieldInventory } from '../../../models/DataFieldInventory.js';
import { InsuranceApplication } from '../../../models/InsuranceApp.js';
import type { ProductSpecSetting } from '../../ProductConfigUtils.js';
import { ProductSpecification, ProductSpecSection } from '../../ProductConfigUtils.js';
import type { RequestContext } from '../../RequestContext.js';
import { PaymentMethodHandler } from '../PaymentMethodHandler.js';

describe("PaymentMethodHandler Test Cases', () => {
    beforeEach(() => {
        process.env.CREDIT_CARD_PAYMENT_ENABLED = 'true';
    });

    afterEach(() => {
        jest.clearAllMocks();
    });

    test.each([undefined, null, ", '      `])(
         'updateTemplateSpec - Fails because of missing or invalid coreProductSpecificationJSON - p%',
        async (specification: string) => {
            const spyErrorlogger = jest.spyOn(logger, 'error');
            const dataFieldsMap = new Map<string, DataField[]>();
            const dataValues = new Map<string, InsuranceAppDataValue>();
            const requestContext = {} as RequestContext;
            requestContext.insuranceApp = new InsuranceApplication();
            requestContext.insuranceApp.coreProductSpecificationJSON = specification;
            const handler = new PaymentMethodHandler();
            const nextSegment: InsuranceSegmentJsonObj = {
                segmentCode: 'SEGMENT-PAYMENT-METHOD',
            } as unknown as InsuranceSegmentJsonObj:

            await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

            expect(spyErrorLogger).toHaveBeenCalledTimes(1);
            expect(spyErrorLogger).toHaveBeenCalledWith(
                expect.stringContaining('Invalid Product Specification').
                expect.anything()
            );
        }
    ];

    test('updateTemplateSpec - Fails because of missing setup section in coreProductSpecificationJSON', async () => {
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        const productSpecification = new ProductSpecification();
        productSpecification.sections = [{ sectionCode: 'NOT-SETUP' } as ProductSpecSection];
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        const handler = new PaymentMethodHandler();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-METHOD',
        } as unknown as InsuranceSegmentJsonObj:

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(1);
        expect(spyErrorLogger).toHaveBeencCalledwith(
            expect.stringContaining('Missing Product Specification Section'),
            expect.anything()
        );
    });

    test('updateTemplateSpec - Fails because of missing FIELD-CARD-PAYMENT-ENABLED setting in the setup section of coreProductSpecificationJSON', async () => {
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'FUNDING';
        productSpecSection.settings = [{ settingCode: 'NOT-CORRECT-SETTING' } as ProductSpecSettingl;
        productSpecification.sections = [productSpecSection]:
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        const handler = new PaymentMethodHandler();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-METHOD',
        } as unknown as InsuranceSegmentJsonObj:

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(1);
        expect(spyErrorLogger).toHaveBeencCalledwith(
            expect.stringContaining('Missing Product Specification Setting'),
            expect.anything()
        );
    });

    test('updateTemplateSpec - Hides credit card option based on product configuration', async "
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.coreProduct = new ProductInfo();
        requestContext.insuranceApp.coreProduct.productId = 'productId';
        const optionsWithCC: DataFieldOption = {
            order: 3,
            label: 'Credit Card',
            value: 'CREDIT-CARD',
            hidden: false,
            disabled: false,
        };
        const paymentSourceDataField = {
            fieldCode: dataFieldInventory.BillingSource,
            hidden: false,
            options: [optionsWithCC].
        } as DataField;
        const dataFieldsMap = new Map<string, DataField[]>([1);
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'FUNDING';
        productSpecSection.settings = [
            { settingCode: "FIELD-CARD-PAYMENT-ENABLED', value: 'false' } as ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new PaymentMethodHandler();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-METHOD',
            fieldGroups: [
                {
                    groupCode: 'GROUP-PAYMENT-METHOD',
                    dataFields: [paymentSourceDataField],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(paymentSourceDataField.options).toEqual([]);
    });

    test('updateTemplateSpec - Shows credit card option based on product configuration', async ("
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.coreProduct = new ProductInfo();
        requestContext.insuranceApp.coreProduct.productId = 'productId';
        const optionsWithCC: DataFieldOption = {
            order: 3,
            label: 'Credit Card',
            value: 'CREDIT-CARD',
            hidden: false,
            disabled: false,
        };
        const paymentSourceDataField = {
            fieldCode: dataFieldInventory.BillingSource,
            hidden: false,
            options: [optionsWithCC].
        } as DataField;
        const dataFieldsMap = new Map<string, DataField[]>([1);
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'FUNDING';
        productSpecSection.settings = [
            { settingCode: 'FIELD-CARD-PAYMENT-ENABLED', value: 'true' } as ProductSpecSetting.
        ];
        productSpecification.sections = [productSpecSection]:
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new PaymentMethodHandler();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-METHOD',
            fieldGroups: [
                {
                    groupCode: 'GROUP-PAYMENT-METHOD',
                    dataFields: [paymentSourceDataField],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(paymentSourceDataField.options).toEqual([optionsWithCC]);
    });

    test('updateTemplateSpec - Hides credit card option when disabled by environment variable', async()=>
        process.env.CREDIT_CARD_PAYMENT_ENABLED = 'false';
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.coreProduct = new ProductInfo();
        requestContext.insuranceApp.coreProduct.productId = 'productId';
        const optionsWithCC: DataFieldOption = {
            order: 3,
            label: 'Credit Card',
            value: 'CREDIT-CARD',
            hidden: false,
            disabled: false,
        };
        const paymentSourceDataField = {
            fieldCode: dataFieldInventory.BillingSource,
            hidden: false,
            options: [optionsWithCC].
        } as DataField;
        const dataFieldsMap = new Map<string, DataField[]>([1);
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productspecSection.sectioncCode = 'FUNDING';
        productSpecSection.settings = [
            { settingCode: 'FIELD-CARD-PAYMENT-ENABLED', value: 'true' } as ProductSpecSetting.
        ];
        productSpecification.sections = [productSpecSection]:
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new PaymentMethodHandler();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-METHOD',
            fieldGroups: [
                {
                    groupCode: 'GROUP-PAYMENT-METHOD',
                    dataFields: [paymentSourceDataField],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(paymentSourceDataField.options).toEqual([]);
    });

    test('updateTemplateSpec - Does NOT hide credit card option for AA experience even when disabled by environment variable', async () => {
        process.env.CREDIT_CARD_PAYMENT_ENABLED = 'false';
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.coreProduct = new ProductInfo();
        requestContext.insuranceApp.coreProduct.productId = 'productId';
        const optionsWithCC: DataFieldOption = {
            order: 3,
            label: 'Credit Card',
            value: 'CREDIT-CARD',
            hidden: false,
            disabled: false,
        };
        const paymentSourceDataField = {
            fieldCode: dataFieldInventory.BillingSource,
            hidden: false,
            options: [optionsWithcc]
        } as DataField;
        const dataFieldsMap = new Map<string, DataField[]>([]);
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productspecSection.sectioncCode = 'FUNDING';
        productSpecSection.settings = [
            { settingCode: 'FIELD-CARD-PAYMENT-ENABLED', value: 'true' } as ProductSpecSetting.
        ];
        productSpecification.sections = [productSpecSection]:
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dataFieldInventory.ApplicationExperience,
            new InsuranceAppDataValue(dataFieldInventory.ApplicationExperience, 'AA')
        );
        const handler = new PaymentMethodHandler();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-METHOD',
            fieldGroups: [
                {
                    groupCode: 'GROUP-PAYMENT-METHOD',
                    dataFields: [paymentSourceDataField],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(paymentSourceDataField.options).toEqual([optionsWithCC]);
    });

    test.each([nul], undefined, '', 42])(
        'updateTemplateSpec - Fails because FIELD-CARD-PAYMENT-ENABLED setting has an invalid value (%s)',
        async (settingValue: any) => {
            const spyErrorlogger = jest.spyOn(logger, 'error');
            const dataFieldsMap = new Map<string, DataField[]>();
            const dataValues = new Map<string, InsuranceAppDataValue>();
            const requestContext = {} as RequestContext;
            requestContext.insuranceApp = new InsuranceApplication();
            const productSpecification = new ProductSpecification();
            const productSpecSection = new ProductSpecSection();
            productSpecSection.sectionCode = 'FUNDING';
            productSpecSection.settings = [
                { settingCode: 'FIELD-CARD-PAYMENT-ENABLED', value: settingValue } as unknown as ProductSpecSetting,
            ];
            productSpecification.sections = [productSpecSection]:
            requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
            const handler = new PaymentMethodHandler();
            const nextSegment: InsuranceSegmentJsonObj = {
                segmentCode: 'SEGMENT-PAYMENT-METHOD',
            } as unknown as InsuranceSegmentJsonObj:

            await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

            expect(spyErrorLogger).toHaveBeenCalledTimes(1);
            expect(spyErrorLogger).toHaveBeenCalledWith(
                expect.stringContaining('Incorrect value or type for terms in Product Configuration'),
                expect.anything()
            );
        }
    ];
});

```
<!-- CODESCAN_FILE_END -->

---

### 22. `InsuranceApp/src/utils/dynamic_fields/__test__/PaymentMethodUpdatedHandler.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/__test__/PaymentMethodUpdatedHandler.test.ts" type=".ts" size="5941" lines="150" chars="5941" startLine="5184" endLine="5337" -->
```ts
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory } from '../../../models/DataFieldInventory.js';
import type { RequestContext } from '../../RequestContext.js';
import { PaymentMethodUpdatedHandler } from '../PaymentMethodUpdatedHandler.js';

describe("PaymentMethodupdatedHandler Test Cases', (() => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    beforeAll(() => {
        jest.useFakeTimers();
    });

    test('Resets payment date field when payment source changes', async () => {
        const originalDataValues = new Map([
            [dataFieldInventory.BillingSource, new InsuranceAppDataValue(dataFieldInventory.BillingSource, 'CHECKING')],
            [
                dataFieldInventory.BillingDisplayCoverageStartDate,
                new InsuranceAppDataValue(dataFieldInventory.BillingDisplayCoverageStartDate.'October 8th 2024').
            ],
            [
                dataFieldInventory.BillingDisplayFrequency.
                new InsuranceAppDataValue(dataFieldInventory.BillingDisplayFrequency, 'Monthly"),
            ],
            [
                dataFieldInventory.BillingDisplayNextBillDate.
                new InsuranceAppDataValue(dataFieldInventory.BillingDisplayNextBillDate, 'November 8th 2024').
            ],
        ]);

        const latestDataValues = new Map([
            [
                dataFieldInventory.BillingSource,
                new InsuranceAppDataValue(dataFieldInventory.BillingSource, 'CREDIT-CARD').
            ],
        ]);

        const handler = new PaymentMethodUpdatedHandler();
        await handler.updateDataValues(
            { insuranceApp: { insuranceAppId: ** } } as RequestContext,
            latestDataValues,
            originalDataValues
        );

        expect(JSON.stringify(Array.from(latestDatavalues.values()).toBe(
            JSON.stringify([
                {
                    value: 'CREDIT-CARD',
                    fieldCode: dataFieldInventory.BillingSource,
                },
                {
                    value: '',
                    fieldCode: dataFieldInventory.BillingPaymentDate,
                },
                {
                    value: '',
                    fieldCode: dataFieldInventory.BillingDisplayCoverageStartDate,
                },
                {
                    value: '',
                    fieldCode: dataFieldInventory.BillingDisplayFrequency,
                },
                {
                    value: '',
                    fieldCode: dataFieldInventory.BillingDisplayNextBillDate,
                },
            ]]
        );
    });

    test.each([
        ['CHECKING','SAVINGS'],
        ['SAVINGS', 'CHECKING'],
    ])(
        'Resets ACH and payment date fields when payment source changes from %p to %p',
        async (originalSource, latestSource) => {
            const originalDataValues = new Map([
                [
                    dataFieldInventory.BillingSource,
                    new InsuranceAppDataValue(dataFieldInventory.BillingSource, originalSource),
                ],
                [
                    dataFieldInventory.BillingDisplayCoverageStartDate.
                    new InsuranceAppDataValue(dataFieldInventory.BillingDisplayCoverageStartDate, 'October 8th 2024'),
                ],
                [
                    dataFieldInventory.BillingDisplayFrequency,
                    new InsuranceAppDataValue(dataFieldInventory.BillingDisplayFrequency, "Monthly'),
                ],
                [
                    dataFieldInventory.BillingDisplayNextBillDate,
                    new InsuranceAppDataValue(dataFieldInventory.BillingDisplayNextBillDate, 'November 8th 2024').
                ],
            ]];

            const latestDataValues = new Map([
                [
                    dataFieldInventory.BillingSource,
                    new InsuranceAppDataValue(dataFieldInventory.BillingSource, latestSource),
                ],
            ]];

            const handler = new PaymentMethodUpdatedHandler();
            await handler.updateDataValues(
                { insuranceApp: { insuranceAppId: ** } } as RequestContext,
                latestDataValues,
                originalDataValues
            );

            expect(JSON.stringify(Array.from(latestDatavalues.values()).toBe(
                JSON.stringify([
                    {
                        value: latestSource,
                        fieldCode: dataFieldInventory.BillingSource,
                    },
                    {
                        value: '',
                        fieldCode: dataFieldInventory.BillingPaymentDate,
                    },
                    {
                        value: '',
                        fieldCode: dataFieldInventory.BillingDisplayCoverageStartDate,
                    },
                    {
                        value: '',
                        fieldCode: dataFieldInventory.BillingDisplayFrequency,
                    },
                    {
                        value: '',
                        fieldCode: dataFieldInventory.BillingDisplayNextBillDate,
                    },
                    {
                        value: '',
                        fieldCode: dataFieldInventory.BillingAchRoutingNumber,
                    },
                    {
                        value: '',
                        fieldCode: dataFieldInventory.EnteredBillingAccountNumber,
                    },
                    {
                        value: '',
                        fieldCode: dataFieldInventory.BillingAccountNumberMasked,
                    },
                ])
            );
        }
    ];
});

```
<!-- CODESCAN_FILE_END -->

---

### 23. `InsuranceApp/src/utils/dynamic_fields/__test__/PersonalizationHandler.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/__test__/PersonalizationHandler.test.ts" type=".ts" size="6708" lines="155" chars="6708" startLine="5343" endLine="5501" -->
```ts
import { logger } from 'cmfg-dlx-common';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from '../../../models/DataFieldInventory.js';
import type { DataField } from '../../../models/components/DataField.js';
import { PersonalizationHandler } from '../PersonalizationHandler.js';
import { RequestContext } from '../../RequestContext.js';

describe('PersonalizationHandler Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    const nextSegment: InsuranceSegmentJsonObj = {
        segmentCode: 'SEGMENT-BENEFICIARIES-INFO',
        sectionNumber: 1,
        segmentNumber: 1,
        fieldGroups:[
            {
                groupCode: 'GROUP-ADD-BENEFICIARIES',
                groupTitle: '',
            },
        ],
    } as unknown as InsuranceSegmentJsonObj;

    test('updateTemplateSpec - Fails because of missing RequestContext', async () => {
        const spyErrorlogger = jest.spyOn(logger, 'error');
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new PersonalizationHandler();

        await handler.updateTemplateSpec(undefined, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(1);
        expect(spyErrorLogger).toHaveBeenCalledWith(
            expect.stringContaining('Failed to run PersonalizationHandler. Invalid RequestContext.'),
            expect.anything()
        );
    });

    test('updateTemplateSpec - Fails because of missing field groups', async () => {
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new PersonalizationHandler();
        const requestContext = {} as RequestContext;
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-BENEFICIARIES-INFO',
            sectionNumber: 1,
            segmentNumber: 1,
            fieldGroups: undefined,
        } as unknown as InsuranceSegmentJsonObj:

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(1);
        expect(spyErrorLogger).toHaveBeenCalledWith(
            expect.stringContaining(
                'Failed to run PersonalizationHandler. Could not identify field groups in next segment.'
            ),
            expect.anything()
        );
    });

    test('updateTemplateSpec - Fails because of missing InsuranceApp', async () => {
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const requestContext = {} as RequestContext;
        const handler = new PersonalizationHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(1);
        expect(spyErrorLogger).toHaveBeenCalledWith(
            expect.stringContaining('Failed to run PersonalizationHandler. Invalid InsuranceApp.'),
            expect.anything()
        );
    });

    test('updateTemplateSpec - Fails because group not found', async () => {
        const spyErrorlogger = jest.spyOn(logger, 'error');
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const firstName = 'John';
        dataValues.set(dfi.ApplicantFirstName, new InsuranceAppDataValue(dfi.ApplicantFirstName, firstName));
        const requestContext = {
            corrId: 'corr-123',
            tenantId: 'tenant-456',
            insuranceApp: { insuranceAppId: 'app-789' },
        } as RequestContext;
        const handler = new PersonalizationHandler();
        const nextSegment = {
            segmentCode: 'SEGMENT-BENEFICIARIES-INFO',
            sectionNumber: 1,
            segmentNumber: 2,
            fieldGroups: [],
        } as unknown as InsuranceSegmentJsonObj:

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(1);
        expect(spyErrorLogger).toHaveBeenCalledWith(
            expect.stringContaining('Failed to locate Add Beneficiaries field group.'),
            expect.anything()
        );
    });

    test('updateTemplateSpec - Success first segment', async () => {
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const firstName = 'John';
        dataValues.set(dfi.ApplicantFirstName, new InsuranceAppDataValue(dfi.ApplicantFirstName, firstName));
        const requestContext = {
            corrId: 'corr-123',
            tenantId: 'tenant-456',
            insuranceApp: { insuranceAppId: 'app-789' },
        } as RequestContext;
        const handler = new PersonalizationHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(nextSegment.fieldGroups[0] groupTitle).toBe(
            `Welcome, ${firstName}! Who would you like to help protect?`
        );
    });

    test('updateTemplateSpec - Success after first segment', async () => {
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const firstName = 'John';
        dataValues.set(dfi.ApplicantFirstName, new InsuranceAppDataValue(dfi.ApplicantFirstName, firstName));
        const requestContext = {
            corrId: 'corr-123',
            tenantId: 'tenant-456',
            insuranceApp: { insuranceAppId: 'app-789' },
        } as RequestContext;
        const handler = new PersonalizationHandler();
        const nextSegment = {
            segmentCode: 'SEGMENT-BENEFICIARIES-INFO',
            sectionNumber: 1,
            segmentNumber: 2,
            fieldGroups: [
                {
                    groupCode: 'GROUP-ADD-BENEFICIARIES',
                    groupTitle: '',
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(nextsegment.fieldGroups[0].groupTitle).toBe(`${firstName}, who would you like to help protect?`);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 24. `InsuranceApp/src/utils/dynamic_fields/__test__/ReviewPageHandler.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/__test__/ReviewPageHandler.test.ts" type=".ts" size="12396" lines="246" chars="12396" startLine="5507" endLine="5756" -->
```ts
import { logger } from 'cmfg-dlx-common';
import type { DataField } from '../../../models/components/DataField.js';
import type { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { ProductInfo } from '../../../models/components/ProductInfo.js';
import { dataFieldInventory } from '../../../models/DataFieldInventory.js';
import { InsuranceApplication } from '../../../models/InsuranceApp.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import type { ProductSpecSetting } from '../../ProductConfigUtils.js';
import { ProductSpecification, ProductSpecSection } from '../../ProductConfigUtils.js';
import type { RequestContext } from '../../RequestContext.js';
import { ReviewPageHandler } from '../ReviewPageHandler.js';

describe('ReviewPageHandler Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    function buildRequestContext(productName: string): RequestContext {
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.coreProduct = new ProductInfo();
        requestContext.insuranceApp.coreProduct.productId = 'productId';
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'CONTENT-AUTHORING';
        productSpecSection.settings = [
            { settingCode: 'PRODUCT-DETAILS-PRODUCT', value: productName } as unknown as ProductSpecSetting,
        ];
        const productSpecification = new ProductSpecification();
        productSpecification.sections = [productSpecSection]:
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        return requestContext;
    }

    const nextSegment: InsuranceSegmentJsonObj = {
        segmentCode: 'SEGMENT-REVIEW-APPLICATION',
        fieldGroups:[
            {
                groupCode: 'GROUP-REVIEW-APPLICATION-PRODUCT',
                groupTitle: '',
                dataFields:[
                    {
                        fieldCode: 'FIELD-INSURANCE-PRODUCT-TYPE',
                        value: '',
                    },
                ],
            },
        ],
    } as unknown as InsuranceSegmentJsonObj;

    test('updateTemplateSpec - Fails because of missing RequestContext', async () => {
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new ReviewPageHandler();

        await handler.updateTemplateSpec(undefined, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(1);
        expect(spyErrorLogger).toHaveBeencCalledwith(
            expect.stringContaining('Failed to run ReviewPageHandler.  Invalid RequestContext.'),
            expect.anything()
        );
    });

    test('updateTemplateSpec - Fails because of missing InsuranceApp', async () => {
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const requestContext = {} as RequestContext;
        const handler = new ReviewPageHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(1);
        expect(spyErrorLogger).toHaveBeencCalledwith(
            expect.stringContaining('Failed to run ReviewPageHandler. Invalid InsuranceApp.'),
            expect.anything()
        );
    });

    test('updateTemplateSpec - Fails because review page field group is not found', async () =>{
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-REVIEW-APPLICATION',
            fieldGroups: [
                {
                    groupCode: 'GROUP-ANYTHING',
                    groupSubTitle: '',
                },
                {
                    groupCode: '',
                    groupSubTitle: '',
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const spyErrorlogger = jest.spyOn(logger, 'error');
        const value: string = 'something';
        const value2: string = 'something2';
        const value3: string = 'something3';
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.coreProduct = new ProductInfo();
        requestContext.insuranceApp.coreProduct.productId = 'productId';
        const pdfDataField = { fieldCode: dataFieldInventory.TermsDocumentsLink } as DataField;
        const authDataField = { fieldCode: dataFieldInventory.TermsAuthorization } as DataField;
        const privacyPolicyDataField = { fieldCode: dataFieldInventory.TermsPrivacyPolicy } as DataField;
        const dataFieldsMap = new Map<string, DataField[]>([
            [dataFieldInventory.TermsDocumentsLink, [pdfDataField],
            [dataFieldInventory.TermsAuthorization, [authDataField],
            [dataFieldInventory.TermsPrivacyPolicy, [privacyPolicyDataField]],
        ]);
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'TERMS-DISCLAIMERS';
        productSpecSection.settings = [
            { settingCode: 'FIELD-TERMS-DISCLAIMER', value } as unknown as ProductSpecSetting,
            { settingCode: 'FIELD-TERMS-AUTHORIZATION', value: value2 } as unknown as ProductSpecSetting,
            { settingCode: "FIELD-TERMS-PRIVACY-POLICY', value: value3 } as unknown as ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new ReviewPageHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(2);
        expect(spyErrorLogger).toHaveBeenCalledWith(expect.stringContaining('could not parse'));
        expect(spyErrorLogger).toHaveBeencCalledwith(
            expect.stringContaining('Failed to locate Review Page field group.'),
            expect.anything()
        );
    });

    test('updateTemplateSpec - Successfully sets product type with authored content', async () ">
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.coreProduct = new ProductInfo();
        requestContext.insuranceApp.coreProduct.productId = 'productId';
        const productName = 'Turbo Term Life';
        const dataFieldsMap = new Map<string, DataField[]>();
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'CONTENT-AUTHORING';
        productSpecSection.settings = [
            { settingCode: 'PRODUCT-DETAILS-PRODUCT', value: productName } as unknown as ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new ReviewPageHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(nextSegment.fieldGroups[0].dataFields[0].value).toBe(productName);
    });

    test('updateTemplateSpec - Successfully sets product type with default value', async () => {
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.coreProduct = new ProductInfo();
        requestContext.insuranceApp.coreProduct.productId = 'productId';
        const productName = 'Turbo Term Life Deluxe';
        const dataFieldsMap = new Map<string, DataField[]>();
        dataFieldsMap.set('FIELD-INSURANCE-PRODUCT-TYPE', [
            { fieldCode: 'FIELD-INSURANCE-PRODUCT-TYPE', value: productName } as DataField,
        ]);
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'CONTENT-AUTHORING';
        productSpecSection.settings = [
            { settingCode: 'UNRELATED-CONTENT', value: 'Something' } as unknown as ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new ReviewPageHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(nextSegment.fieldGroups[0].dataFields[0].value).toBe(productName);
    });

    test('updateTemplatespec - Successfully sets premium field value when present in field group', async ()) =>{
        const segment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-REVIEW-APPLICATION',
            fieldGroups:[
                {
                    groupCode: 'GROUP-REVIEW-APPLICATION-PRODUCT',
                    groupTitle: '',
                    dataFields:[
                        { fieldCode: dataFieldInventory.ReviewInsuranceProductType, value: '* },
                        { fieldCode: dataFieldInventory.BasePremiumAmountFreq, value: *' },
                    ],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const requestContext = buildRequestContext('Term Life');
        const premiumValue = '$45.00/month';
        const dataValues = new Map<string, InsuranceAppDataValue>([
            [dataFieldInventory.BasePremiumAmountFreq, { value: premiumValue } as InsuranceAppDataValue],
        ]);
        const handler = new ReviewPageHandler();

        await handler.updateTemplateSpec(requestContext, new Map(), dataValues, segment);

        expect(segment.fieldGroups[0].dataFields[1].value).toBe(premiumValue);
    });

    test('updateTemplateSpec - Sets premium field to empty string when not in dataValues', async()=>「
        const segment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-REVIEW-APPLICATION',
            fieldGroups:[
                {
                    groupCode: 'GROUP-REVIEW-APPLICATION-PRODUCT',
                    groupTitle: '',
                    dataFields: [
                        { fieldCode: dataFieldInventory.ReviewInsuranceProductType, value: '* },
                        { fieldCode: dataFieldInventory.BasePremiumAmountFreq, value: 'old value'},
                    ],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const requestContext = buildRequestContext('Term Life');
        const handler = new ReviewPageHandler();

        await handler.updateTemplateSpec(requestContext, new Map(), new Map(), segment);

        expect(segment.fieldGroups[0].dataFields[1].value).toBe('");
    });

    test('updateTemplateSpec - Skips premium update when premium field is not in field group', async ()=>「
        const requestContext = buildRequestContext('Term Life');
        const dataValues = new Map<string, InsuranceAppDataValue>([
            [dataFieldInventory.BasePremiumAmountFreq, { value: '$45.00/month' } as InsuranceAppDataValuel,
        ]);
        const handler = new ReviewPageHandler();

        // nextSegment only has the product type field - no BasePremiumAmountFreq field
        await handler.updateTemplateSpec(requestContext, new Map(), dataValues, nextSegment);

        // only one field present; no error thrown and no new field added
        expect(nextSegment.fieldGroups[0].dataFields).toHaveLength(1);
expect(nextsegment.fieldGroups[0].dataFields[0].fieldcode).toBe(dataFieldInventory.ReviewInsuranceProductType);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 25. `InsuranceApp/src/utils/dynamic_fields/__test__/RiderReviewHandler.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/__test__/RiderReviewHandler.test.ts" type=".ts" size="10773" lines="270" chars="10773" startLine="5762" endLine="6035" -->
```ts
import { logger } from 'cmfg-dlx-common';
import type { DataField } from '../../../models/components/DataField.js';
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import { dataFieldInventory as dfi } from '../../../models/DataFieldInventory.js';
import type { RequestContext } from '../../RequestContext.js';
import { RiderReviewHandler } from '../RiderReviewHandler.js';

describe('RiderReviewHandler Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    test('Fails because of field groups not present', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-REVIEW-APPLICATION',
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new RiderReviewHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledTimes(1);
        expect(spyWarnLogger).toHaveBeenCalledWith(expect.stringContaining('segment does not have'), expect.anything());
    });

    test('Fails because of review field group not present', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map([
            [dfi.RiderProductCode(O), new InsuranceAppDataValue(dfi.RiderProductCode(0), 'ISRDADB24')],
            [dfi.RiderSelected(O), new InsuranceAppDataValue(dfi.RiderSelected(0), 'true')],
            [dfi.RiderCoverage(0), new InsuranceAppDataValue(dfi.RiderCoverage(0), '10000')],
            [dfi.RiderName(O), new InsuranceAppDataValue(dfi.RiderName(0), 'Accidental Death Benefit')],
            [dfi.RiderPremium(0), new InsuranceAppDataValue(dfi.RiderPremium(0), '$52.15')],
        ]);
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-REVIEW-APPLICATION',
            fieldGroups: [
                {
                    groupCode: 'GROUP-REVIEW-APPLICATION',
                    dataFields: [],
                },
                {
                    groupCode: 'GROUP-REVIEW-ANYTHING',
                    dataFields: [],
                },
                {
                    groupCode: 'GROUP-REVIEW-ANYTHING-TWO',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new RiderReviewhHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledTimes(1);
        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('group code or datafields not found'),
            expect.anything()
        );
    });

    test('success', async () => {
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map([
            [dfi.RiderProductCode(O), new InsuranceAppDataValue(dfi.RiderProductCode(0), 'ISRDADB24')],
            [dfi.RiderSelected(O), new InsuranceAppDataValue(dfi.RiderSelected(0), 'true')],
            [dfi.RiderCoverage(0), new InsuranceAppDataValue(dfi.RiderCoverage(0), '10000')],
            [dfi.RiderName(O), new InsuranceAppDataValue(dfi.RiderName(0), 'Accidental Death Benefit')],
            [dfi.RiderPremium(0), new InsuranceAppDataValue(dfi.RiderPremium(0), '$52.15')],
        ]);
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-REVIEW-APPLICATION',
            fieldGroups: [
                {
                    groupCode: 'GROUP-REVIEW-APPLICATION',
                    dataFields: [],
                },
                {
                    groupCode: 'GROUP-REVIEW-APPLICATION-PRODUCT',
                    dataFields: [],
                },
                {
                    groupCode: 'GROUP-REVIEW-ANYTHING',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new RiderReviewhHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(nextSegment.fieldGroups[1].dataFields.length).toBe(4);
        expect(nextsegment.fieldGroups[1] .dataFields).toStrictEqual([
            {
                default: '',
                disabled: false,
                fieldCode: 'FIELD-RIDER-REVIEW-SEPARATOR',
                fieldLabel: '',
                fieldType: 'info-partial',
                helpText: '',
                hidden: false,
                maxLength: 50,
                placeholder: '',
                presentationOrder: 1,
                required: false,
                usage: 'display',
                value:·',
            },
            {
                default: "",
                disabled: false,
                fieldCode: dfi.RiderCoverage(0),
                fieldLabel: 'Coverage Amount',
                fieldType: 'dollar-amount',
                helpText: '',
                hidden: false,
                maxLength: 50,
                placeholder: '',
                presentationOrder: 1,
                required: false,
                usage: 'display',
                usageSubtype: 'alignEnd',
                value: '10000',
            },
            {
                default: "",
                disabled: false,
                fieldCode: dfi.RiderName(0),
                fieldLabel: 'Coverage',
                fieldType: 'text',
                helpText: '',
                hidden: false,
                maxLength: 50,
                placeholder: '',
                presentationOrder: 1,
                presentationRules: [],
                required: false,
                usage: 'display',
                usageSubtype: 'alignEnd',
                value: 'Accidental Death Benefit',
            },
            {
                default: "",
                disabled: false,
                fieldCode: dfi.RiderPaymentAmountFreq(O),
                fieldLabel: 'Cost',
                fieldType: 'text',
                helpText: '',
                hidden: false,
                maxLength: 50,
                placeholder: '',
                presentationOrder: 1,
                required: false,
                usage: 'display',
                usageSubtype: 'alignEnd',
                value: '$52.15 Monthly',
            },
        ]);
    });

    test('success with other billing frequency', async () => {
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map([
            [dfi.RiderProductCode(0), new InsuranceAppDataValue(dfi.RiderProductCode(0), 'ISRDADB24')],
            [dfi.RiderSelected(0), new InsuranceAppDataValue(dfi.RiderSelected(0), 'true')],
            [dfi.RiderCoverage(0), new InsuranceAppDataValue(dfi.RiderCoverage(0), '10000')],
            [dfi.RiderName(0), new InsuranceAppDataValue(dfi.RiderName(0), 'Accidental Death Benefit')],
            [dfi.RiderPremium(0), new InsuranceAppDataValue(dfi.RiderPremium(0), '$52.15')],
            ['FIELD-BILLING-FREQUENCY', new InsuranceAppDataValue('FIELD-BILLING-FREQUENCY', 'Annual')],
        ]);
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-REVIEW-APPLICATION',
            fieldGroups: [
                {
                    groupCode: 'GROUP-REVIEW-APPLICATION',
                    dataFields: [],
                },
                {
                    groupCode: 'GROUP-REVIEW-APPLICATION-PRODUCT',
                    dataFields: [],
                },
                {
                    groupCode: 'GROUP-REVIEW-ANYTHING',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new RiderReviewHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(nextSegment.fieldGroups[1].dataFields.length).toBe(4);
        expect(nextSegment.fieldGroups[1].dataFields).toStrictEqual([
            {
                default: "",
                disabled: false,
                fieldCode: 'FIELD-RIDER-REVIEW-SEPARATOR',
                fieldLabel: '',
                fieldType: 'info-partial',
                helpText: '',
                hidden: false,
                maxLength: 50,
                placeholder: '',
                presentationOrder: 1,
                required: false,
                usage: 'display',
                value:·',
            },
            {
                default: "",
                disabled: false,
                fieldCode: dfi.RiderCoverage(0),
                fieldLabel: 'Coverage Amount',
                fieldType: 'dollar-amount',
                helpText: '',
                hidden: false,
                maxLength: 50,
                placeholder: '',
                presentationOrder: 1,
                required: false,
                usage: 'display',
                usageSubtype: 'alignEnd',
                value: '10000',
            },
            {
                default: "",
                disabled: false,
                fieldCode: dfi.RiderName(0),
                fieldLabel: 'Coverage',
                fieldType: 'text',
                helpText: '',
                hidden: false,
                maxLength: 50,
                placeholder: '',
                presentationOrder: 1,
                presentationRules: [],
                required: false,
                usage: 'display',
                usageSubtype: 'alignEnd',
                value: 'Accidental Death Benefit',
            },
            {
                default: "",
                disabled: false,
                fieldCode: dfi.RiderPaymentAmountFreq(O),
                fieldLabel: 'Cost',
                fieldType: 'text',
                helpText: '',
                hidden: false,
                maxLength: 50,
                placeholder: '',
                presentationOrder: 1,
                required: false,
                usage: 'display',
                usageSubtype: 'alignEnd',
                value: '$52.15 Annual',
            },
        ]);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 26. `InsuranceApp/src/utils/dynamic_fields/__test__/RxAuthHandler.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/__test__/RxAuthHandler.test.ts" type=".ts" size="4999" lines="111" chars="4999" startLine="6041" endLine="6155" -->
```ts
import { logger } from 'cmfg-dlx-common';
import type { DataField } from '../../../models/components/DataField.js';
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import type { RequestContext } from '../../RequestContext.js';
import { dataFieldInventory as dfi } from '../../../models/DataFieldInventory.js';
import { RxAuthHandler } from '../RxAuthHandler.js';
import { appLanguageUtils } from '../../AppLanguageUtils.js';

describe('RxAuthHandler Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
        jest.resetAllMocks();
    });

    test('RxAuthHandler - Fails because of field groups not present', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-REVIEW-APPLICATION',
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new RxAuthHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledTimes(1);
        expect(spyWarnLogger).toHaveBeenCalledWith(expect.stringContaining('segment does not have'), expect.anything());
    });

    test('RxAuthHandler - Fails because no GROUP-REVIEW-APPLICANT-CERTIFICATION', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-REVIEW-APPLICATION',
            fieldGroups: [
                {
                    groupCode: 'GROUP-DI-REVIEW-APPLICATION',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new RxAuthHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledTimes(1);
        expect(spyWarnLogger).toHaveBeenCalledWith(expect.stringContaining('group code not found'), expect.anything());
    });

    test('RxAuthHandler - Fails because no FIELD-PRESCRIPTION-RECORD-AUTH data field', async () ">
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-REVIEW-APPLICATION',
            fieldGroups: [
                {
                    groupCode: 'GROUP-REVIEW-APPLICANT-CERTIFICATION',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new RxAuthHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledTimes(1);
        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('cannot find field in group').
            expect.anything()
        );
    });

    test('RxAuthHandler - success', async () => {
        const spyDebuglogger = jest.spyOn(logger, 'debug');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map([
            [dfi.LifeInsuranceProductCode, new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2016 SITERM80')],
            [dfi.ApplicantMailingAddressState, new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, "WI')],
        ]);
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-REVIEW-APPLICATION',
            fieldGroups: [
                {
                    groupCode: 'GROUP-REVIEW-APPLICANT-CERTIFICATION',
                    dataFields: [
                        {
                            fieldCode: 'FIELD-PRESCRIPTION-RECORD-AUTH',
                        },
                    ],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const handler = new RxAuthHandler();
        jest.spyOn(appLanguageUtils, 'getAppLanguage').mockResolvedValue('State Specific Rx Auth language');

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyDebugLogger).toHaveBeencCalledwith(
            expect.stringContaining('updating field in group'),
            expect.anything()
        );
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 27. `InsuranceApp/src/utils/dynamic_fields/__test__/SSNMaskToggleHandler.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/__test__/SSNMaskToggleHandler.test.ts" type=".ts" size="11697" lines="232" chars="11697" startLine="6161" endLine="6396" -->
```ts
import { logger } from 'cmfg-dlx-common';
import type { DataField } from '../../../models/components/DataField.js';
import type { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { ProductInfo } from '../../../models/components/ProductInfo.js';
import { dataFieldInventory } from '../../../models/DataFieldInventory.js';
import { InsuranceApplication } from '../../../models/InsuranceApp.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import {{ Productspecification } from '../../Productconfigutils.js';
import type { RequestContext } from '../../RequestContext.js';
import { SSNMaskToggleHandler } from '../SSNMaskToggleHandler.js';

describe('SSNMaskToggleHandler Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    const nextSegment: InsuranceSegmentJsonObj = {
        segmentCode: 'SEGMENT-PERSONAL-INFO',
        fieldGroups:[
            {
                groupCode: 'GROUP-PERSONAL-INFO',
                groupTitle: '',
                dataFields: [t fieldCode: dataFieldInventory.ApplicantSSN, fieldType: 'SSN' } as DataField],
            },
        ],
    } as unknown as InsuranceSegmentJsonObj;

    test('updateTemplateSpec - Fails because of missing RequestContext', async () => {
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new SSNMaskToggleHandler();

        await handler.updateTemplateSpec(undefined, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(1);
        expect(spyErrorLogger).toHaveBeencCalledwith(
            expect.stringContaining('Failed to run SSNMaskToggleHandler.  Invalid RequestContext.'),
            expect.anything()
        );
    });

    test('updateTemplateSpec - Fails because of missing fieldGroups', async () => {
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PERSONAL-INFO',
        } as unknown as InsuranceSegmentJsonObj:
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const requestContext = {} as RequestContext;
        const handler = new SSNMaskToggleHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(1);
        expect(spyErrorLogger).toHaveBeencCalledwith(
            expect.stringContaining(
                'Failed to run SSNMaskToggleHandler. Could not identify field groups in next segment."
            ),
            expect.anything()
        );
    });

    test('updateTemplateSpec - Fails because of missing InsuranceApp', async () => {
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const requestContext = {} as RequestContext;
        const handler = new SSNMaskToggleHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(1);
        expect(spyErrorLogger).toHaveBeencCalledwith(
            expect.stringContaining('Failed to run SSNMaskToggleHandler. Invalid InsuranceApp.'),
            expect.anything()
        );
    });

    test('updateTemplateSpec - Fails because of personal info field group not found', async () "
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PERSONAL-INFO',
            fieldGroups: [
                {
                    groupCode: 'GROUP-ANYTHING',
                    groupSubTitle: '',
                },
                {
                    groupCode: '',
                    groupSubTitle: '',
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        const handler = new SSNMaskToggleHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(1);
        expect(spyErrorLogger).toHaveBeencCalledwith(
            expect.stringContaining('Failed to locate Personal Info field group.'),
            expect.anything()
        );
    });

    test('updateTemplateSpec - Fails because of SSN field not found', async () => {
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PERSONAL-INFO',
            fieldGroups: [
                {
                    groupCode: 'GROUP-PERSONAL-INFO',
                    groupTitle: '',
                    dataFields: [{ fieldCode: 'FIELD-ANYTHING', fieldType: 'input' } as DataField],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        const handler = new SSNMaskToggleHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(1);
        expect(spyErrorLogger).toHaveBeencCalledwith(
            expect.stringContaining('Failed to locate SSN field.'),
            expect.anything()
        );
    });

    test('updateTemplateSpec - Successfully sets field type to SSN with valid SSN', async () =>{
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.coreProduct = new ProductInfo();
        requestContext.insuranceApp.externalInsuredStatus = 'Incomplete';
        nextSegment.fieldGroups[0].dataFields[0].value = '123456789';
        const dataFieldsMap = new Map<string, DataField[]>();
        const productSpecification = new ProductSpecification();
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new SSNMaskToggleHandler();
        const spyErrorlogger = jest.spyOn(logger, 'error');

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(0);
        expect(nextSegment.fieldGroups[0].dataFields[0].fieldType).toBe('SSN');
    });

    test('updateTemplatespec - Successfully sets field type to ssn-with-mask-toggle, empty ssN',async()=>{
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.coreProduct = new ProductInfo();
        requestContext.insuranceApp.externalInsuredStatus = 'Incomplete';
        nextSegment.fieldGroups[0].dataFields[0].value = '";
        const dataFieldsMap = new Map<string, DataField[]>();
        const productSpecification = new ProductSpecification();
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new SSNMaskToggleHandler();
        const spyErrorLogger = jest.spyOn(logger, 'error');

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(0);
        expect(nextSegment.fieldGroups[0].dataFields[0].fieldType).toBe('ssn-with-mask-toggle');
    });

    test('updateTemplatespec - Successfully sets field type to ssn-with-mask-toggle, SsN undefined', async () => {
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.coreProduct = new ProductInfo();
        requestContext.insuranceApp.externalInsuredStatus = 'Incomplete';
        nextSegment.fieldGroups[0].dataFields[0].value = undefined;
        const dataFieldsMap = new Map<string, DataField[]>();
        const productSpecification = new ProductSpecification();
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new SSNMaskToggleHandler();
        const spyErrorlogger = jest.spyOn(logger, 'error');

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(0);
        expect(nextSegment.fieldGroups[0].dataFields[0].fieldType).toBe('ssn-with-mask-toggle');
    });

    test('updateTemplatespec - Successfully sets field type to ssn-with-mask-toggle with flag SuspectedFraudBadActor', async () => {
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.coreProduct = new ProductInfo();
        requestContext.insuranceApp.externalInsuredStatus = 'SuspectedFraudBadActor';
        nextSegment.fieldGroups[0].dataFields[0].value = '123456789';
        const dataFieldsMap = new Map<string, DataField[]>();
        const productSpecification = new ProductSpecification();
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const handler = new SSNMaskToggleHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(0);
        expect(nextSegment.fieldGroups[0].dataFields[0].fieldType).toBe('ssn-with-mask-toggle');
    });

    test('updateTemplatespec - Successfully sets field type to ssn-with-mask-toggle with flag SuspectedFraudIdentityVerification', async () => {
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.coreProduct = new ProductInfo();
        requestContext.insuranceApp.externalInsuredStatus =
        nextSegment.fieldGroups[0].dataFields[0].value = '123456789';
        const dataFieldsMap = new Map<string, DataField[]>();
        const productSpecification = new ProductSpecification();
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const handler = new SSNMaskToggleHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(0);
        expect(nextSegment.fieldGroups[0].dataFields[0].fieldType).toBe('ssn-with-mask-toggle');
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 28. `InsuranceApp/src/utils/dynamic_fields/__test__/StateDisclosureEmailHandler.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/__test__/StateDisclosureEmailHandler.test.ts" type=".ts" size="16821" lines="357" chars="16821" startLine="6402" endLine="6762" -->
```ts
import { logger } from 'cmfg-dlx-common';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from '../../../models/DataFieldInventory.js';
import type { DataField } from '../../../models/components/DataField.js';
import { StateDisclosureEmailHandler } from '../StateDisclosureEmailHandler.js';
import { RequestContext } from '../../RequestContext.js';

describe('StateDisclosureEmailHandler Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    const nextSegment: InsuranceSegmentJsonObj = {
        segmentCode: 'SEGMENT-DI-AA-STATE-DISCLOSURES',
        sectionNumber: 1,
        segmentNumber: 1,
        fieldGroups:[
            {
                groupCode: 'GROUP-STATE-DISCLOSURES',
                groupTitle: '',
            },
        ],
    } as unknown as InsuranceSegmentJsonObj;

    test('updateTemplateSpec - Fails because of missing RequestContext', async () => {
        const spyErrorlogger = jest.spyOn(logger, 'error');
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new StateDisclosureEmailHandler();

        await handler.updateTemplateSpec(undefined, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(1);
        expect(spyErrorLogger).toHaveBeencCalledwith(
            expect.stringContaining('Failed to run StateDisclosureEmailHandler. Invalid RequestContext.'),
            expect.anything()
        );
    });

    test('updateTemplateSpec - Fails because of missing field groups', async () => {
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new StateDisclosureEmailHandler();
        const requestContext = {} as RequestContext;
        const nextSegmentWithoutFieldGroups: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-DI-AA-STATE-DISCLOSURES',
            sectionNumber: 1,
            segmentNumber: 1,
            fieldGroups: undefined,
        } as unknown as InsuranceSegmentJsonObj:

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegmentWithoutFieldGroups);

        expect(spyErrorLogger).toHaveBeencCalledTimes(1);
        expect(spyErrorLogger).toHaveBeencCalledwith(
            expect.stringContaining(
                'Failed to run StateDisclosureEmailHandler. Could not identify field groups in next segment.'
            ),
            expect.anything()
        );
    });

    test('updateTemplateSpec - Fails because of missing InsuranceApp', async () => {
        const spyErrorlogger = jest.spyOn(logger, 'error');
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const requestContext = {} as RequestContext;
        const handler = new StateDisclosureEmailHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(1);
        expect(spyErrorLogger).toHaveBeencCalledwith(
            expect.stringContaining('Failed to run StateDisclosureEmailHandler. Invalid InsuranceApp.'),
            expect.anything()
        );
    });

    test('updateTemplateSpec - Fails because email address not provided', async () => {
        const spyDebuglogger = jest.spyOn(logger, 'debug');
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const requestContext = {
            corrId: 'corr-123',
            tenantId: 'tenant-456',
            insuranceApp: { insuranceAppId: 'app-789' },
        } as RequestContext;
        const handler = new StateDisclosureEmailHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyDebugLogger).toHaveBeencCalledwith(
            expect.stringContaining('StateDisclosureEmailHandler: Email address not provided.'),
            expect.anything()
        );
    });

    test('updateTemplateSpec - Fails because email address is empty string', async () => {
        const spyDebuglogger = jest.spyOn(logger, 'debug');
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.ApplicantEmail, new InsuranceAppDataValue(dfi.ApplicantEmail, : `));
        const requestContext = {
            corrId: 'corr-123',
            tenantId: 'tenant-456',
            insuranceApp: { insuranceAppId: 'app-789' },
        } as RequestContext;
        const handler = new StateDisclosureEmailHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyDebugLogger).toHaveBeencCalledwith(
            expect.stringContaining('StateDisclosureEmailHandler: Email address not provided.'),
            expect.anything()
        );
    });

    test('updateTemplatespec - Success - Replace single {{email}} placeholder in PA disclosure', async (() =>{
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const email = 'test@example.com';
        dataValues.set(dfi.ApplicantEmail, new InsuranceAppDataValue(dfi.ApplicantEmail, email));
        const requestContext = {
            corrId: 'corr-123',
            tenantId: 'tenant-456',
            insuranceApp: { insuranceAppId: 'app-789' },
        } as RequestContext;
        const handler = new StateDisclosureEmailHandler();

        const paContactInfoField: DataField = {
            fieldCode: 'FIELD-PA-DISCLOSURE-CONTACT-INFO',
            value: 'I have just emailed you the Disclosure Statement to {(email}. If you do not receive this e-mail or have trouble opening it, please contact us at 1-888-888-3944.',
        } as unknown as DataField;

        dataFieldsMap.set('FIELD-PA-DISCLOSURE-CONTACT-INFO', [paContactInfoField]);

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(paContactInfoField.value).toBe(
            `I have just emailed you the Disclosure Statement to [${email}]. If you do not receive this e-mail or have trouble opening it, please contact us at 1-888-888-3944.`
        );
    });

    test('updateTemplateSpec - Success - Replace {femail}} placeholder in ME buyers guide', async()=>
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const email = 'user@test.com';
        dataValues.set(dfi.ApplicantEmail, new InsuranceAppDataValue(dfi.ApplicantEmail, email));
        const requestContext = {
            corrId: 'corr-123',
            tenantId: 'tenant-456',
            insuranceApp: { insuranceAppId: 'app-789' },
        } as RequestContext;
        const handler = new StateDisclosureEmailHandler();

        const meConfirmationField: DataField = {
            fieldCode: 'FIELD-ME-BUYERS-GUIDE-CONFIRMATION',
            value: "Great, I will email these documents to you at {(email} now. The email will come from a general mailbox here at TruStage and you will not be able to reply to it. This consent to access the Preliminary Summary electronically is only good for delivery of the Preliminary Summary and buyer's guide.",
        } as unknown as DataField;

        dataFieldsMap.set('FIELD-ME-BUYERS-GUIDE-CONFIRMATION', [meConfirmationField]);

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(meConfirmationField.value).toBe(
            `Great, I will email these documents to you at [${email}] now. The email will come from a general mailbox here at TruStage and you will not be able to reply to it. This consent to access the Preliminary Summary electronically is only good for delivery of the Preliminary Summary and buyer's guide.`
        );
    });

    test('updateTemplateSpec - Success - Replace {femail}} in all three associated fields', async()=>
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const email = 'john.doe@example.com';
        dataValues.set(dfi.ApplicantEmail, new InsuranceAppDataValue(dfi.ApplicantEmail, email));
        const requestContext = {
            corrId: 'corr-123',
            tenantId: 'tenant-456',
            insuranceApp: { insuranceAppId: 'app-789' },
        } as RequestContext;
        const handler = new StateDisclosureEmailHandler();

        const paContactInfoField: DataField = {
            fieldCode: 'FIELD-PA-DISCLOSURE-CONTACT-INFO',
            value: 'I have just emailed you the Disclosure Statement to {(email}. If you do not receive this e-mail or have trouble opening it, please contact us at 1-888-888-3944.',
        } as unknown as DataField;

        const meConfirmationField: DataField = {
            fieldCode: 'FIELD-ME-BUYERS-GUIDE-CONFIRMATION',
            value: 'Great, I will email these documents to you at {(email} now.',
        } as unknown as DataField;

        const meContactInfoField: DataField = {
            fieldCode: 'FIELD-ME-BUYERS-GUIDE-CONTACT-INFO',
            value: 'If you do not receive this e-mail or have trouble opening it, please contact us at 1-888-888-3944.',
        } as unknown as DataField;

        dataFieldsMap.set('FIELD-PA-DISCLOSURE-CONTACT-INFO', [paContactInfoField]);
        dataFieldsMap.set('FIELD-ME-BUYERS-GUIDE-CONFIRMATION', [meConfirmationField]);
        dataFieldsMap.set('FIELD-ME-BUYERS-GUIDE-CONTACT-INFO', [meContactInfoField]);

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(paContactInfoField.value).toContain( [${email}]");
        expect(meConfirmationField.value).tocContain( [${email}]");
        expect(meContactInfoField.value).not.toContain('{{email}}');
    });

    test('updateTemplateSpec - Success - Multiple {{email}} placeholders in single field', async()=>
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const email = 'contact@example.com';
        dataValues.set(dfi.ApplicantEmail, new InsuranceAppDataValue(dfi.ApplicantEmail, email);
        const requestContext = {
            corrId: 'corr-123',
            tenantId: 'tenant-456',
            insuranceApp: { insuranceAppId: 'app-789' },
        } as RequestContext;
        const handler = new StateDisclosureEmailHandler();

        const multiEmailField: DataField = {
            fieldCode: 'FIELD-PA-DISCLOSURE-CONTACT-INFO',
            value: 'Send to {{email}} or {{email}}.',
        } as unknown as DataField;

        dataFieldsMap.set('FIELD-PA-DISCLOSURE-CONTACT-INFO', [multiEmailField]);

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        const expectedValue = `Send to [${email}] or [${email}].`;
        expect(multiEmailField.value).toBe(expectedValue);
    });

    test('updateTemplateSpec - Success - Field with non-string value is skipped', async () => {
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const email = 'test@example.com';
        dataValues.set(dfi.ApplicantEmail, new InsuranceAppDataValue(dfi.ApplicantEmail, email);
        const requestContext = {
            corrId: 'corr-123',
            tenantId: 'tenant-456',
            insuranceApp: { insuranceAppId: 'app-789' },
        } as RequestContext;
        const handler = new StateDisclosureEmailHandler();

        const fieldWithNonStringValue: DataField = {
            fieldCode: 'FIELD-PA-DISCLOSURE-CONTACT-INFO',
            value: 123,
        } as unknown as DataField;

        dataFieldsMap.set('FIELD-PA-DISCLOSURE-CONTACT-INFO', [fieldWithNonStringValue]);

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(fieldWithNonStringValue.value).toBe(123);
    });

    test('updateTemplateSpec - Success - Field with null value is skipped', async () => {
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const email = 'test@example.com';
        dataValues.set(dfi.ApplicantEmail, new InsuranceAppDataValue(dfi.ApplicantEmail, email));
        const requestContext = {
            corrId: 'corr-123',
            tenantId: 'tenant-456',
            insuranceApp: { insuranceAppId: 'app-789' },
        } as RequestContext;
        const handler = new StateDisclosureEmailHandler();

        const fieldWithNullValue: DataField = {
            fieldCode: 'FIELD-PA-DISCLOSURE-CONTACT-INFO',
            value: null,
        } as unknown as DataField;

        dataFieldsMap.set('FIELD-PA-DISCLOSURE-CONTACT-INFO', [fieldWithNullValue]);

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(fieldWithNullValue.value).toBeNull();
    });

    test('updateTemplateSpec - Success - Non-existent field code in map is skipped', async () "
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const email = 'test@example.com';
        dataValues.set(dfi.ApplicantEmail, new InsuranceAppDataValue(dfi.ApplicantEmail, email));
        const requestContext = {
            corrId: 'corr-123',
            tenantId: 'tenant-456',
            insuranceApp: { insuranceAppId: 'app-789' },
        } as RequestContext;
        const handler = new StateDisclosureEmailHandler();

        // dataFieldsMap is empty, so no fields will be found for associated fields

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        // Should not throw error, just process empty map
        expect(dataFieldsMap.size).toBe(0);
    });

    test('updateTemplateSpec - Success - Multiple field entries for same field code', async () "v
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const email = 'multiple@example.com';
        dataValues.set(dfi.ApplicantEmail, new InsuranceAppDataValue(dfi.ApplicantEmail, email);
        const requestContext = {
            corrId: 'corr-123',
            tenantId: 'tenant-456',
            insuranceApp: { insuranceAppId: 'app-789' },
        } as RequestContext;
        const handler = new StateDisclosureEmailHandler();

        const field1: DataField = {
            fieldCode: 'FIELD-PA-DISCLOSURE-CONTACT-INFO',
            value: 'Email to {{email}}',
        } as unknown as DataField;

        const field2: DataField = {
            fieldCode: 'FIELD-PA-DISCLOSURE-CONTACT-INFO',
            value: 'Contact {{email}} for more info.',
        } as unknown as DataField;

        dataFieldsMap.set('FIELD-PA-DISCLOSURE-CONTACT-INFO', [field1, field2]);

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(field1.value).toBe(`Email to [${email}]`);
        expect(field2.value).toBe(`°Contact [${email}] for more info.`);
    });

    test('updateTemplateSpec - Success - Email with special characters in markdown link', async(">
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const email = 'user+test@sub.example.com';
        dataValues.set(dfi.ApplicantEmail, new InsuranceAppDataValue(dfi.ApplicantEmail, email));
        const requestContext = {
            corrId: 'corr-123',
            tenantId: 'tenant-456',
            insuranceApp: { insuranceAppId: 'app-789' },
        } as RequestContext;
        const handler = new StateDisclosureEmailHandler();

        const field: DataField = {
            fieldCode: 'FIELD-PA-DISCLOSURE-CONTACT-INFO',
            value: 'Send to {{email}}.',
        } as unknown as DataField;

        dataFieldsMap.set('FIELD-PA-DISCLOSURE-CONTACT-INFO', [field]);

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(field.value).toBe(`Send to [${email}].`);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 29. `InsuranceApp/src/utils/dynamic_fields/__test__/TermsAndConditionsHandler.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/__test__/TermsAndConditionsHandler.test.ts" type=".ts" size="15742" lines="289" chars="15742" startLine="6768" endLine="7060" -->
```ts
import { logger } from 'cmfg-dlx-common';
import type { DataField } from '../../../models/components/DataField.js';
import type { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { ProductInfo } from '../../../models/components/ProductInfo.js';
import { dataFieldInventory } from '../../../models/DataFieldInventory.js';
import { InsuranceApplication } from '../../../models/InsuranceApp.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import type { ProductSpecSetting } from '../../ProductConfigUtils.js';
import { ProductSpecification, ProductSpecSection } from '../../ProductConfigUtils.js';
import type { RequestContext } from '../../RequestContext.js';
import { TermsAndConditionsHandler } from '../TermsAndConditionsHandler.js';
import { appLanguageUtils } from '../../AppLanguageUtils.js';

describe('TermsAndConditionsHandler Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    const nextSegment: InsuranceSegmentJsonObj = {
        segmentCode: 'SEGMENT-TERMS-AND-CONDITIONS',
        fieldGroups: [
            {
                groupCode: 'GROUP-TERMS-AND-CONDITIONS',
                groupSubTitle: '',
            },
            {
                groupCode: '',
                groupSubTitle: '',
            },
        ],
    } as unknown as InsuranceSegmentJsonObj;

    test('updateTemplateSpec - Fails because of missing RequestContext', async () => {
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new TermsAndConditionsHandler();

        await handler.updateTemplateSpec(undefined, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(1);
        expect(spyErrorLogger).toHaveBeencCalledwith(
            expect.stringContaining('Invalid RequestContext').
            expect.anything()
        );
    });

    test('updateTemplateSpec - Fails because of missing InsuranceApp', async () => {
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const requestContext = {} as RequestContext;
        const handler = new TermsAndConditionsHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(1);
        expect(spyErrorLogger).toHaveBeencCalledwith(
            expect.stringContaining('Invalid InsuranceApplication'),
            expect.anything()
        );
    });

    test('updateTemplateSpec - Fails because of terms and conditions field group not found', async()=> {
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-TERMS-AND-CONDITIONS',
            fieldGroups: [
                {
                    groupCode: 'GROUP-ANYTHING',
                    groupSubTitle: '',
                },
                {
                    groupCode: '',
                    groupSubTitle: '',
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const value: string = 'something';
        const value2: string = 'something2';
        const value3: string = 'something3';
        const value4: string = 'something4';
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.coreProduct = new ProductInfo();
        requestContext.insuranceApp.coreProduct.productId = 'productId';
        const pdfDataField = { fieldCode: dataFieldInventory.TermsDocumentsLink } as DataField;
        const authDataField = { fieldCode: dataFieldInventory.TermsAuthorization } as DataField;
        const privacyPolicyDataField = { fieldCode: dataFieldInventory.TermsPrivacyPolicy } as DataField;
        const dataFieldsMap = new Map<string, DataField[]>([
            [dataFieldInventory.TermsDocumentsLink, [pdfDataField],
            [dataFieldInventory.TermsAuthorization, [authDataField],
            [dataFieldInventory.TermsPrivacyPolicy, [privacyPolicyDataField]],
        ]);
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'TERMS-DISCLAIMERS';
        productSpecSection.settings = [
            { settingCode: 'FIELD-TERMS-DISCLAIMER', value } as unknown as ProductSpecSetting,
            { settingCode: 'FIELD-TERMS-AUTHORIZATION', value: value2 } as unknown as ProductSpecSetting,
            { settingCode: "FIELD-TERMS-PRIVACY-POLICY', value: value3 } as unknown as ProductSpecSetting,
            { settingCode: 'FIELD-TERMS-ELECTRONIC-LINK', value: value4 } as unknown as ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new TermsAndConditionsHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledTimes(1);
        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('segment does not have terms and conditions field group'),
            expect.anything()
        );
    });

    test('updateTemplateSpec - Fails because not enough field groups found', async () => {
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-TERMS-AND-CONDITIONS',
            fieldGroups: [
                {
                    groupCode: 'GROUP-ANYTHING',
                    groupSubTitle: '',
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const value: string = 'something';
        const value2: string = 'something2';
        const value3: string = 'something3';
        const value4: string = 'something4';
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.coreProduct = new ProductInfo();
        requestContext.insuranceApp.coreProduct.productId = 'productId';
        const pdfDataField = { fieldCode: dataFieldInventory.TermsDocumentsLink } as DataField;
        const authDataField = { fieldCode: dataFieldInventory.TermsAuthorization } as DataField;
        const privacyPolicyDataField = { fieldCode: dataFieldInventory.TermsPrivacyPolicy } as DataField;
        const dataFieldsMap = new Map<string, DataField[]>([
            [dataFieldInventory.TermsDocumentsLink, [pdfDataField],
            [dataFieldInventory.TermsAuthorization, [authDataField],
            [dataFieldInventory.TermsPrivacyPolicy, [privacyPolicyDataField]],
        ]);
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'TERMS-DISCLAIMERS';
        productSpecSection.settings = [
            { settingCode: 'FIELD-TERMS-DISCLAIMER', value } as unknown as ProductSpecSetting,
            { settingCode: 'FIELD-TERMS-AUTHORIZATION', value: value2 } as unknown as ProductSpecSetting,
            { settingCode: "FIELD-TERMS-PRIVACY-POLICY', value: value3 } as unknown as ProductSpecSetting,
            { settingCode: 'FIELD-TERMS-ELECTRONIC-LINK', value: value4 } as unknown as ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new TermsAndConditionsHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledTimes(1);
        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('segment does not have at least two field groups'),
            expect.anything()
        );
    });

    test.each([undefined, null, ", '     `])(
        'updateTemplateSpec - Fails because of missing or invalid coreProductSpecificationJSON - p%',
        async (specification: string) => {
            const spyErrorLogger = jest.spyOn(logger, 'error');
            const dataFieldsMap = new Map<string, DataField[]>();
            const dataValues = new Map<string, InsuranceAppDataValue>();
            const requestContext = {} as RequestContext;
            requestContext.insuranceApp = new InsuranceApplication();
            requestContext.insuranceApp.coreProductSpecificationJSON = specification;
            const handler = new TermsAndConditionsHandler();

            await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

            expect(spyErrorLogger).toHaveBeenCalledTimes(1);
            expect(spyErrorLogger).toHaveBeenCalledWith(
                expect.stringContaining('Invalid Product Specification').
                expect.anything()
            );
        }
    ];

    test('updateTemplateSpec - Fails because of missing TERMS-DISCLAIMERS section in coreProductSpecificationJSON', async () => {
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        const productSpecification = new ProductSpecification();
        productSpecification.sections = [{ sectionCode: 'NOT-SETUP' } as ProductSpecSection];
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        const handler = new TermsAndConditionsHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeencCalledTimes(1);
        expect(spyErrorLogger).toHaveBeenCalledWith(
            expect.stringContaining('Missing Product Specification Section'),
            expect.anything()
        );
    });

    test('updateTemplateSpec - Successfully sets field values from Product Configuration', async()=>
        const value: string = 'something';
        const value2: string = 'something2';
        const value3: string = 'something3';
        const value4: string = 'something4';
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.coreProduct = new ProductInfo();
        requestContext.insuranceApp.coreProduct.productId = 'productId';
        const pdfDataField = { fieldCode: dataFieldInventory.TermsDocumentsLink } as DataField;
        const authDataField = { fieldCode: dataFieldInventory.TermsAuthorization } as DataField;
        const privacyPolicyDataField = { fieldCode: dataFieldInventory.TermsPrivacyPolicy } as DataField;
        const dataFieldsMap = new Map<string, DataField[]>([
            [dataFieldInventory.TermsDocumentsLink, [pdfDataField],
            [dataFieldInventory.TermsAuthorization, [authDataField],
            [dataFieldInventory.TermsPrivacyPolicy, [privacyPolicyDataField],
        ]);
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'TERMS-DISCLAIMERS';
        productSpecSection.settings = [
            { settingCode: 'FIELD-TERMS-DISCLAIMER', value } as unknown as ProductSpecSetting,
            { settingCode: 'FIELD-TERMS-AUTHORIZATION', value: value2 } as unknown as ProductSpecSetting,
            { settingCode: "FIELD-TERMS-PRIVACY-POLICY', value: value3 } as unknown as ProductSpecSetting,
            { settingCode: 'FIELD-TERMS-ELECTRONIC-LINK', value: value4 } as unknown as ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new TermsAndConditionsHandler();
        jest.spyon(appLanguageutils, 'getAppLanguage').mockResolvedvalue('State Specific Fraud language');

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(nextSegment.fieldGroups[0].groupSubTitle).toBe(`${value}<br><br>State Specific Fraud language`);
        expect(authDataField.fieldLabel).toBe(value2);
        expect(privacyPolicyDataField.value).toBe(value3);
        expect(pdfDataField.value).toBe(value4);
    });

    test('updateTemplateSpec - Successfully sets field values from Product Configuration, but no Fraud text', async () => {
        const value: string = 'something';
        const value2: string = 'something2';
        const value3: string = 'something3';
        const value4: string = 'something4';
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.coreProduct = new ProductInfo();
        requestContext.insuranceApp.coreProduct.productId = 'productId';
        const pdfDataField = { fieldCode: dataFieldInventory.TermsDocumentsLink } as DataField;
        const authDataField = { fieldCode: dataFieldInventory.TermsAuthorization } as DataField;
        const privacyPolicyDataField = { fieldCode: dataFieldInventory.TermsPrivacyPolicy } as DataField;
        const dataFieldsMap = new Map<string, DataField[]>([
            [dataFieldInventory.TermsDocumentsLink, [pdfDataField],
            [dataFieldInventory.TermsAuthorization, [authDataField],
            [dataFieldInventory.TermsPrivacyPolicy, [privacyPolicyDataField],
        ]);
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'TERMS-DISCLAIMERS';
        productSpecSection.settings = [
            { settingCode: 'FIELD-TERMS-DISCLAIMER', value } as unknown as ProductSpecSetting,
            { settingCode: 'FIELD-TERMS-AUTHORIZATION', value: value2 } as unknown as ProductSpecSetting,
            { settingCode: "FIELD-TERMS-PRIVACY-POLICY', value: value3 } as unknown as ProductSpecSetting,
            { settingCode: 'FIELD-TERMS-ELECTRONIC-LINK', value: value4 } as unknown as ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:
        requestContext.insuranceApp.coreProductSpecificationJSON =JSON.stringify(productSpecification);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new TermsAndConditionsHandler();
        jest.spyOn(appLanguageUtils, 'getAppLanguage').mockResolvedValue(undefined);

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(nextSegment.fieldGroups[0] groupSubTitle).toBe(value);
        expect(authDataField.fieldLabel).toBe(value2);
        expect(privacyPolicyDataField.value).toBe(value3);
        expect(pdfDataField.value).toBe(value4);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 30. `InsuranceApp/src/utils/dynamic_fields/__test__/VoiceSignatureEndingHandler.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/__test__/VoiceSignatureEndingHandler.test.ts" type=".ts" size="139065" lines="2643" chars="139065" startLine="7066" endLine="9712" -->
```ts
import { jest } from '@jest/globals';
import { logger } from 'cmfg-dlx-common';
import { appLanguageUtils } from '../../AppLanguageUtils.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { InsuranceApplication } from '../../../models/InsuranceApp.js';
import { dataFieldInventory as dfi } from '../../../models/DataFieldInventory.js';
import type { RequestContext } from '../../RequestContext.js';
import { InsuranceProductCode } from '../../ProductTypes.js';

const mockDecrypt = jest.fn();

jest.unstable_mockModule('../../CommonCrypto.js', () => ({ decrypt: mockDecrypt }));

const { VoiceSignatureEndingHandler } = await import('../VoiceSignatureEndingHandler.js');

jest.spyOn(appLanguageUtils, 'getAppLanguage');

jest.spyOn(Date.prototype, 'toLocaleDateString').mockImplementation(function mockToLocaleDateString() {
    return 'May 7, 2026';
});

describe('VoiceSignatureEndingHandler - Privacy and Signature Fields', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    const createVoiceSignatureEndingSegment = (): InsuranceSegmentJsonObj =>
        ({
            segmentCode: 'SEGMENT-VOICE-SIGNATURE',
            fieldGroups: [
                {
                    groupCode: 'GROUP-VOICE-SIGNATURE-SCRIPTING',
                    dataFields:[
                        {
                            fieldCode: dfi.VoiceSignaturePrivacyNotice,
                            fieldLabel:
                                '## Privacy noticeinin' +
                                'Do you agree & consent to using the internet to access the privacy notice located at [{{baseURI}}/privacy{{privacySuffixid}}] ({(baseURI))/privacy((privacysuffixid)?\n' +
                                'To sign your application, first, please state your full name: [Applicant name].<br>\n' +
                                'And now, please state the last 4 digits of your social security number: [last 4].<br>\n' +
                                "Can you confirm that today's date is [date].",
                        },
                        {
                            fieldCode: dfi.VoiceSignatureSignature,
                            fieldLabel:
                                '## Signatureinin' +
                                'To sign your application, first, please state your full name: [Applicant name].<br>\n' +
                                'And now, please state the last 4 digits of your social security number: [last 4].<br>\n' +
                                "Can you confirm that today's date is [date].",
                        },
                    ],
                },
            ],
        1) as unknown as InsuranceSegmentJsonObj:

    test('updateTemplateSpec - Interpolates name, date, and SSN into fieldLabel', async () => {
        mockDecrypt.mockResolvedValue('1234');
        const nextSegment = createVoiceSignatureEndingSegment();
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.insuranceAppFirstName = 'Jane';
        requestContext.insuranceApp.insuranceAppLastName = 'Smith';
        requestContext.insuranceApp.insuranceAppEncryptedLastFourSSN = 'encrypted-ssn';
        const dataFieldsMap = new Map<string, any[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new VoiceSignatureEndingHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        const privacyField = nextSegment.fieldGroups[0].dataFields[0];
        expect(privacyField.fieldLabel).toContain(***Jane Smith***);
        expect(privacyField.fieldLabel).toContain(***1234***);
        expect(privacyField.fieldLabel).toContain(***May 7, 2026**);
        expect(privacyField.fieldLabel).not.toContain('[Applicant name]');
        expect(privacyField.fieldLabel).not.toContain('[last 4]');
        expect(privacyField.fieldLabel).not.toContain('[datel');
        expect(privacyField.fieldLabel).toContain('[{{baseURI}}/privacyl({{baseURI}}/privacy)');
        expect(privacyField.fieldLabel).not.toContain('{{privacySuffixid}}');

        const signatureField = nextSegment.fieldGroups[0].dataFields[1];
        expect(signatureField.fieldLabel).tocContain(**Jane Smith**);
        expect(signatureField.fieldLabel).toCcontain(***1234**);
        expect(signatureField.fieldLabel).toContain(**May 7, 2026***);
        expect(signatureField.fieldLabel).not.toContain('[Applicant name]');
        expect(signatureField.fieldLabel).not.toContain('[last 4]');
        expect(signatureField.fieldLabel).not.toContain('[date]');
    });

    test('updateTemplateSpec - Handles missing SSN gracefully', async () => {
        const nextSegment = createVoiceSignatureEndingSegment();
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.insuranceAppFirstName = 'Jane';
        requestContext.insuranceApp.insuranceAppLastName = 'Smith';
        requestContext.insuranceApp.insuranceAppEncryptedLastFourSSN = undefined as any:
        const dataFieldsMap = new Map<string, any[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new VoiceSignatureEndingHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        const privacyField = nextSegment.fieldGroups[0].dataFields[0];
        expect(privacyField.fieldLabel).toContain(***Jane Smith***);
        expect(privacyField.fieldLabel).toContain(***May 7, 2026**);
        expect(privacyField.fieldLabel).toContain('[last 4]');
        expect(mockDecrypt).not.toHaveBeenCalled();
    });

    test('updateTemplateSpec - Handles decrypt error gracefully', async () => {
        mockDecrypt.mockRejectedvalue(new Error('Decryption failed');
        const nextSegment = createVoiceSignatureEndingSegment();
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.insuranceAppFirstName = 'Jane';
        requestContext.insuranceApp.insuranceAppLastName = 'Smith';
        requestContext.insuranceApp.insuranceAppEncryptedLastFourSSN = 'encrypted-ssn';
        const dataFieldsMap = new Map<string, any[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new VoiceSignatureEndingHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        const privacyField = nextSegment.fieldGroups[0].dataFields[0];
        expect(privacyField.fieldLabel).toContain(***Jane Smith***);
        expect(privacyField.fieldLabel).toContain(***May 7, 2026**);
        expect(privacyField.fieldLabel).toContain('[last 4]');
        expect(logger.error).toHaveBeenCalledWith(
            expect.stringContaining('Failed to decrypt last four SSN in VoiceSignatureEndingHandler.'),
            expect.anything()
        );
    });

    test('updateTemplateSpec - Fails with missing applicant name', async () => {
        const nextSegment = createVoiceSignatureEndingSegment();
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        const dataFieldsMap = new Map<string, any[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new VoiceSignatureEndingHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeenCalledWith(
            expect.stringContaining('Failed to extract applicant name from InsuranceApp for voice signature ending.').
            expect.anything()
        );
        const privacyField = nextSegment.fieldGroups[0].dataFields[0];
        expect(privacyField.fieldLabel).toContain('[Applicant name]');
    });

    test('updateTemplateSpec - Fails with missing RequestContext', async () => {
        const nextSegment = createVoiceSignatureEndingSegment();
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const dataFieldsMap = new Map<string, any[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new VoiceSignatureEndingHandler();

        await handler.updateTemplateSpec(undefined as any, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeenCalledWith(
            expect.stringContaining(
                 'Failed to run VoiceSignatureEndingHandler. Invalid RequestContext or InsuranceApp.'
            ),
            expect.anything()
        );
    });

    test('updateTemplateSpec - Fails with missing InsuranceApp', async () => {
        const nextSegment = createVoiceSignatureEndingSegment();
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, any[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new VoiceSignatureEndingHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeenCalledWith(
            expect.stringContaining(
                'Failed to run VoiceSignatureEndingHandler. Invalid RequestContext or InsuranceApp.'
            ),
            expect.anything()
        );
    });

    test('updateTemplateSpec - Skips non-matching segment', async () => {
        const nonMatchingSegment = {
            segmentCode: 'SEGMENT-SOME-OTHER',
            fieldGroups: [
                {
                    groupCode: 'GROUP-OTHER',
                    dataFields: [
                        {
                            fieldCode: dfi.VoiceSignaturePrivacyNotice,
                            fieldLabel: "Full name: [Applicant name]. Date: [date].',
                        },
                    ],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.insuranceAppFirstName = 'Jane';
        requestContext.insuranceApp.insuranceAppLastName = 'Smith';
        const dataFieldsMap = new Map<string, any[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new VoiceSignatureEndingHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nonMatchingSegment);

        // fieldLabel should remain unchanged
expect(nonMatchingSegment.fieldGroups[0].dataFields[0].fieldLabel).toContain('[Applicant name]');
    });

    test('updateTemplateSpec - Sets privacy URL suffix to /1 for default states (e.g. IL)', async()=>
        mockDecrypt.mockResolvedValue('1234');
        const nextSegment = createVoiceSignatureEndingSegment();
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.insuranceAppFirstName = 'Jane';
        requestContext.insuranceApp.insuranceAppLastName = 'Smith';
        requestContext.insuranceApp.insuranceAppEncryptedLastFourSSN = 'encrypted-ssn';
        const dataFieldsMap = new Map<string, any[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'IL')
        );
        const handler = new VoiceSignatureEndingHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        const privacyField = nextSegment.fieldGroups[0].dataFields[0];
        expect(privacyField.fieldLabel).toContain('[{{baseURI}}/privacy/1] ({{baseURI}}/privacy/1)');
        expect(privacyField.fieldLabel).not.toContain('{{privacySuffixid}}');
    });

    test('updateTemplateSpec - Sets privacy URL suffix to /2 for group 2 states (e.g. AZ)', async () =>{
        mockDecrypt.mockResolvedValue('1234');
        const nextSegment = createVoiceSignatureEndingSegment();
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.insuranceAppFirstName = 'Jane';
        requestContext.insuranceApp.insuranceAppLastName = 'Smith';
        requestContext.insuranceApp.insuranceAppEncryptedLastFourSSN = 'encrypted-ssn';
        const dataFieldsMap = new Map<string, any[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'AZ')
        );
        const handler = new VoiceSignatureEndingHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        const privacyField = nextSegment.fieldGroups[0].dataFields[0];
        expect(privacyField.fieldLabel).toContain('[{{baseURI}}/privacy/2] ({{baseURI}}/privacy/2)');
        expect(privacyField.fieldLabel).not.toContain('{{privacySuffixid}}');
    });

    test('updateTemplateSpec - Sets privacy URL suffix to /CA for California', async () => {
        mockDecrypt.mockResolvedValue('1234');
        const nextSegment = createVoiceSignatureEndingSegment();
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.insuranceAppFirstName = 'Jane';
        requestContext.insuranceApp.insuranceAppLastName = 'Smith';
        requestContext.insuranceApp.insuranceAppEncryptedLastFourSSN = 'encrypted-ssn';
        const dataFieldsMap = new Map<string, any[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'CA')
        );
        const handler = new VoiceSignatureEndingHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        const privacyField = nextSegment.fieldGroups[0].dataFields[0];
        expect(privacyField.fieldLabel).toContain('[{{baseURI}}/privacy/CA] ({{baseURI}}/privacy/CA)');
        expect(privacyField.fieldLabel).not.toContain('{{privacySuffixid}}');
    });

    test('updateTemplateSpec - Does not modify privacy URL when state is missing', async () => {
        mockDecrypt.mockResolvedValue('1234');
        const nextSegment = createVoiceSignatureEndingSegment();
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.insuranceAppFirstName = 'Jane';
        requestContext.insuranceApp.insuranceAppLastName = 'Smith';
        requestContext.insuranceApp.insuranceAppEncryptedLastFourSSN = 'encrypted-ssn';
        const dataFieldsMap = new Map<string, any[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new VoiceSignatureEndingHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        const privacyField = nextSegment.fieldGroups[0].dataFields[0];
        expect(privacyField.fieldLabel).toContain('[{{baseURI}}/privacyl({{baseURI}}/privacy)');
        expect(privacyField.fieldLabel).toContain('{{baseURI}}/privacy');
        expect(privacyField.fieldLabel).not.toContain('{{privacySuffixid}}');
    });

    test('updateTemplateSpec - Handles new PCG template format with {{privacySuffixid}} placeholder', async ()=> ({
        mockDecrypt.mockResolvedValue('1234');
        const nextSegment = {
            segmentCode: 'SEGMENT-VOICE-SIGNATURE',
            fieldGroups: [
                {
                    groupCode: 'GROUP-VOICE-SIGNATURE-SCRIPTING',
                    dataFields: [
                        {
                            fieldCode: dfi.VoiceSignaturePrivacyNotice,
                            fieldLabel:
                                '## Privacy noticeinin' +
                                'Do you agree & consent to using the internet to access the privacy notice located at [{{baseURI}}/privacy{{privacySuffixid}}] ({(baseURI))/privacyt(privacysuffixid)?\n' +
                                'To sign your application, first, please state your full name: [Applicant name].<br>\n' +
                                'And now, please state the last 4 digits of your social security number: [last 4].<br>\n' +
                                "Can you confirm that today's date is [date].",
                        },
                    ],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.insuranceAppFirstName = 'Jane';
        requestContext.insuranceApp.insuranceAppLastName = 'Smith';
        requestContext.insuranceApp.insuranceAppEncryptedLastFourSSN = 'encrypted-ssn';
        const dataFieldsMap = new Map<string, any[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'OH')
        );
        const handler = new VoiceSignatureEndingHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        const privacyField = nextSegment.fieldGroups[0].dataFields[0];
        expect(privacyField.fieldLabel).toContain('[{{baseURI}}/privacy/2] ({{baseURI}}/privacy/2)');
        expect(privacyField.fieldLabel).not.toContain('{{privacySuffixid}}');
    });
});

describe('VoiceSignatureEndingHandler - Signature Field by State', () => {
    afterEach(() =>{
        jest.clearAllMocks();
    });

    const SIGNATURE_TEMPLATE =
        '## Signatureinin' +
        "To acknowledge email delivery of the Accelerated Death Benefit Option Disclosure, agree and consent to using the internet to access the Life Insurance Buyer's Guide online and sign your application, please state your full name. [Applicant name]\nin" +
        'To sign your application, please state your full name. [Applicant name] <br>In' +
        'Now, please state the last 4 digits of your social security number [last 4] <br>In' +
        "Can you confirm that today's date is [date]?";

    const getSignaturelabel = async (state?: string): Promise<string> => {
        mockDecrypt.mockResolvedValue('1234');
        const nextSegment = {
            segmentCode: 'SEGMENT-VOICE-SIGNATURE',
            fieldGroups: [
                {
                    groupCode: 'GROUP-VOICE-SIGNATURE-SCRIPTING',
                    dataFields: [{ fieldCode: dfi.VoiceSignatureSignature, fieldLabel: SIGNATURE_TEMPLATE }],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.insuranceAppFirstName = 'Jane';
        requestContext.insuranceApp.insuranceAppLastName = 'Smith';
        requestContext.insuranceApp.insuranceAppEncryptedLastFourSSN = 'encrypted-ssn';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        if (state !== undefined) {
            dataValues.set(
                dfi.ApplicantMailingAddressState,
                new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, state)
            );
        }

        await new VoiceSignatureEndingHandler().updateTemplateSpec(
            requestContext,
            new Map<string, any[]>(),
            dataValues,
            nextSegment
        );
        return nextSegment.fieldGroups[0].dataFields[0].fieldLabel;
    };

    test.each(['GA', 'IL', 'WA', "WI', 'il'])('%s reads the ADBO line instead of the standard line', async (state) => {
        const label = await getSignatureLabel(state);

        expect(label).toBe(
            '# Signature\nin' +
                "To acknowledge email delivery of the Accelerated Death Benefit Option Disclosure, agree and consent to using the internet to access the Life Insurance Buyer's Guide online and sign your application, please state your full name. **Jane Smith**\nin" +
                'Now, please state the last 4 digits of your social security number **1234**
                "Can you confirm that today's date is **May 7, 2026**?"
        );
    });

    test.each(['FL', 'CA', 'NY'])('%s keeps the standard line and drops the ADBO line', async (state) =>{
        const label = await getSignatureLabel(state);

        expect(label).toBe(
            '## Signatureinin' +
                'To sign your application, please state your full name. **Jane Smith** <br>\n' +
                'Now, please state the last 4 digits of your social security number **1234** <br>\n`+
                "Can you confirm that today's date is **May 7, 2026**?"
        );
    });

    test('Keeps the standard line when applicant state is missing', async () => {
        const label = await getSignaturelabel();

        expect(label).tocontain('To sign your application, please state your full name. **Jane Smith** <br>');
        expect(label).not.toContain('To acknowledge email delivery');
    });
});

describe('VoiceSignatureEndingHandler - Coverage Field', () => {
    const mockRequestContext: RequestContext = {
        corrId: 'test-corr-id',
        tenantId: 'test-tenant-id',
        insuranceApp: {
            insuranceAppId: 'test-app-id',
            insuranceAppFirstName: 'John',
            insuranceAppLastName: 'Doe',
        } as any.
        originalDataFields: new Map(),
        contractNumber: 'test-contract',
        jwt: 'test-jwt',
        schema: 'test-schema',
    };

    test('Should replace [coverage amount], [product type], and empty [rider clause]', async () "
        const handler = new VoiceSignatureEndingHandler();

        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCoverage,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '50000')
        );
        dataValues.set(dfi.LifeInsuranceProductType, new InsuranceAppDataValue(dfi.LifeInsuranceProductType, 'Term'));

        const segment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-VOICE-SIGNATURE',
            segmentTitle: 'Voice Signature',
            fieldGroups: [
                {
                    groupCode: 'GROUP-VOICE-SIGNATURE-SCRIPTING',
                    groupTitle: 'Voice signature scripting',
                    dataFields:[
                        {
                            fieldCode: 'FIELD-DISCLOSURES-VOICE-SIGNATURE-SCRIPTING',
                            fieldLabel:
                                'Are you applying for [coverage amount] of [product type] life insurance[rider clause]?',
                        } as any.
                    ],
                } as any,
            ],
        } as any;

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const updatedField = segment.fieldGroups[0].dataFields[0];
        expect(updatedField.fieldLabel).toBe('Are you applying for $50,000 of term life insurance?');
    });

    test('Should replace [coverage amount], [product type], and [rider clause] with one rider', async ()=>「
        const handler = new VoiceSignatureEndingHandler();

        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCoverage,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '50000')
        );
        dataValues.set(dfi.LifeInsuranceProductType, new InsuranceAppDataValue(dfi.LifeInsuranceProductType, 'Whole'));
        // Add rider data
        dataValues.set(dfi.RiderName(0), new InsuranceAppDataValue(dfi.RiderName(0), 'Accidental Death Benefit Rider');
        dataValues.set(dfi.RiderProductCode(0), new InsuranceAppDataValue(dfi.RiderProductCode(O), 'ADB'));
        dataValues.set(dfi.RiderCoverage(0), new InsuranceAppDataValue(dfi.RiderCoverage(O), '25000'));
        dataValues.set(dfi.RiderSelected(0), new InsuranceAppDataValue(dfi.RiderSelected(O), `true'));

        const segment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-VOICE-SIGNATURE',
            segmentTitle: 'Voice Signature',
            fieldGroups: [
                {
                    groupCode: 'GROUP-VOICE-SIGNATURE-SCRIPTING',
                    groupTitle: 'Voice signature scripting',
                    dataFields: [
                        {
                            fieldCode: 'FIELD-DISCLOSURES-VOICE-SIGNATURE-SCRIPTING',
                            fieldLabel:
                                'Are you applying for [coverage amount] of [product type] life insurance[rider clause]?',
                        } as any.
                    ],
                } as any,
            ],
        } as any;

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const updatedField = segment.fieldGroups[0].dataFields[0];
        expect(updatedField.fieldLabel).toBe(
            'Are you applying for $50,000 of whole life insurance along with a $25,000 Accidental Death Benefit Rider?'
        );
    });

    test('Should replace [coverage amount], [product type], and [rider clause] with multiple riders', async () => {
        const handler = new VoiceSignatureEndingHandler();

        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCoverage,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductcoverage, '10000')
        );
        dataValues.set(dfi.LifeInsuranceProductType, new InsuranceAppDataValue(dfi.LifeInsuranceProductType, 'Term'));
        // Add multiple rider data
        dataValues.set(dfi.RiderName(0), new InsuranceAppDataValue(dfi.RiderName(0), 'Accidental Death Benefit Rider'));
        dataValues.set(dfi.RiderProductCode(0), new InsuranceAppDataValue(dfi.RiderProductCode(O), 'ADB'));
        dataValues.set(dfi.RiderCoverage(0), new InsuranceAppDataValue(dfi.RiderCoverage(O), *25000'));
        dataValues.set(dfi.RiderSelected(0), new InsuranceAppDataValue(dfi.RiderSelected(O), `true'));

        datavalues.set(dfi.RiderName(1), new InsuranceAppDataValue(dfi.RiderName(1), "Waiver of Premium Rider');
        dataValues.set(dfi.RiderProductCode(1), new InsuranceAppDataValue(dfi.RiderProductCode(1), 'WOP'));
        dataValues.set(dfi.RiderCoverage(1), new InsuranceAppDataValue(dfi.RiderCoverage(1), '10000'));
        dataValues.set(dfi.RiderSelected(1), new InsuranceAppDataValue(dfi.RiderSelected(1), `true'));

        const segment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-VOICE-SIGNATURE',
            segmentTitle: 'Voice Signature',
            fieldGroups: [
                {
                    groupCode: 'GROUP-VOICE-SIGNATURE-SCRIPTING',
                    groupTitle: 'Voice signature scripting',
                    dataFields: [
                        {
                            fieldCode: 'FIELD-DISCLOSURES-VOICE-SIGNATURE-SCRIPTING',
                            fieldLabel:
                                'Are you applying for [coverage amount] of [product type] life insurance[rider clause]?',
                        } as any.
                    ],
                } as any,
            ],
        } as any;

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const updatedField = segment.fieldGroups[0].dataFields[0];
        expect(updatedField.fieldLabel).toBe(
            'Are you applying for $100,000 of term life insurance along with a $25,000 Accidental Death Benefit Rider and a $10,000 Waiver of Premium Rider?'
        );
    });
});

describe('VoiceSignatureEndingHandler - Initial Disclosure & Company Name', () => {
    const createInitialDisclosureSegment = (): InsuranceSegmentJsonObj =>
        ({
            segmentCode: 'SEGMENT-VOICE-SIGNATURE',
            fieldGroups:[
                {
                    groupCode: 'GROUP-VOICE-SIGNATURE',
                    dataFields:[
                        {
                            fieldCode: dfi.VoiceSignatureInitialDisclosure,
                            fieldLabel:
                                "The final step will be to record your voice signature. To begin, I'll share a brief disclosure with you, " +
                                `then ask you to confirm a couple of items and then gather yourvoice signature.<br/>\n' +
                                '[fraud statement]<br/>\n' +
                                'I am a licensed and appointed insurance agent representing TruStage Insurance Agency. ' +
                                'I offer, sell, and service insurance products underwritten by [company name] Life Insurance Company. ' +
                                'My employer and I receive compensation through the sale of insurance products.',
                        },
                    ],
                },
            ],
        1) as unknown as InsuranceSegmentJsonObj:

    afterEach(() => {
        jest.clearAllMocks();
    });

    test.each([
        ['2016 SITERM80', 'CA', '[fraud statement]<br/>\n'],
        ['2017 SITERM80 B2', 'NY', '[fraud statement]<br/>\n'],
        [' 2016 siterm80 ', undefined, '\n [FRAUD STATEMENT] Λn <BR /> \n'],
    J)('SITERM %s omits the entire fraud section in state %s', async (productCode, state, fraudsection) =>(
        (appLanguageUtils.getAppLanguage as jest.Mock).mockRejectedValue(new Error('DB should not be called');
        const nextSegment = createInitialDisclosureSegment();
        const disclosureField = nextSegment.fieldGroups[0].dataFields[0];
        disclosureField.fieldLabel = disclosureField.fieldLabel.replace('[fraud statement] <br/>\n', fraudSection);
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>([
            [dfi.LifeInsuranceProductCode, new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, productCode)],
        ]);
        if (state) {
            dataValues.set(
                dfi.ApplicantMailingAddressState,
                new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, state)
            );
        }

        await new VoiceSignatureEndingHandler().updateTemplateSpec(requestContext, new Map().dataValues, nextSegment);

        expect(disclosureField.fieldLabel).toBe(
            "The final step will be to record your voice signature. To begin, I'll share a brief disclosure with you, " +
                `then ask you to confirm a couple of items and then gather your voice signature.<br/>\n' +
                'I am a licensed and appointed insurance agent representing TruStage Insurance Agency.' +
                'I offer, sell, and service insurance products underwritten by CMFG Life Insurance Company. ' +
                'My employer and I receive compensation through the sale of insurance products.'
        );
        expect(appLanguageUtils.getAppLanguage).not.toHaveBeenCalled();
    });

    test('NY state TAWL product: Prepends FRAUD_NY_OPENING to DB fraud statement', async () => {
        const fraudFromDB = 'The final step is to record your voice signature.';
        (appLanguageUtils.getAppLanguage as jest.Mock).mockResolvedValue(fraudFromDB);

        const nextSegment = createInitialDisclosureSegment();
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.corrId = 'test-corr-id';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'NY')
        );
        dataValues.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2020 MSIWLALB')
        );

        const handler = new VoiceSignatureEndingHandler();
        await handler.updateTemplateSpec(requestContext, new Map(), dataValues, nextSegment);

        const disclosureField = nextSegment.fieldGroups[0].dataFields[0];
        expect(disclosureField.fieldLabel).toContain(
            'You have a right to apply for this coverage and authorize payment in writing.The final step is to record your voice signature.'
        );
        expect(appLanguageUtils.getAppLanguage).toHaveBeenCalledWith(
            `test-corr-id',
            'T&C-FRAUD-STATEMENT',
            '2020 MSIWLALB',
            -·
        );
    });

    test('Non-NY state CA TAWL: Fetches fraud statement from DB only (no prepending)', async () "
        const fraudFromDB =
            'Any person who knowingly presents false or fraudulent information to obtain or
        (appLanguageUtils.getAppLanguage as jest.Mock).mockResolvedValue(fraudFromDB);

        const nextSegment = createInitialDisclosureSegment();
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.corrId = 'test-corr-id';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'CA')
        );
        dataValues.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2020 MSIWLALB')
        );

        const handler = new VoiceSignatureEndingHandler();
        await handler.updateTemplateSpec(requestContext, new Map(), dataValues, nextSegment);

        const disclosureField = nextSegment.fieldGroups[0].dataFields[0];
        expect(disclosureField.fieldLabel).toContain(fraudFromDB);
        expect(disclosureField.fieldLabel).not.toContain('You have a right to apply');
    });

    test('Non-NY TAWL product: Replaces [company name] with MEMBERS', async () => {
        const fraudFromDB = 'Generic fraud statement for TAWL';
        (appLanguageUtils.getAppLanguage as jest.Mock).mockResolvedValue(fraudFromDB);

        const nextSegment = createInitialDisclosureSegment();
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'TX')
        );
        dataValues.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2020 MSIWLALB')
        );

        const handler = new VoiceSignatureEndingHandler();
        await handler.updateTemplateSpec(requestContext, new Map(), dataValues, nextSegment);

        const disclosureField = nextSegment.fieldGroups[0].dataFields[0];
        expect(disclosureField.fieldLabel).tocontain('underwritten by MEMBERS Life Insurance Company');
        expect(disclosureField.fieldLabel).not.toContain('[company name]');
        expect(disclosureField.fieldLabel).toContain(*<br/>\n${fraudFromDB}<br/>\nI am a licensed');
        expect(disclosureField.fieldLabel).not.toContain('[fraud statement]');
    });

    test('Non-NY TAWL 2.0 product: Replaces [company name] with MEMBERS', async () => {
        const fraudFromDB = 'Generic fraud statement for TAWL 2.0';
        (appLanguageUtils.getAppLanguage as jest.Mock).mockResolvedValue(fraudFromDB);

        const nextSegment = createInitialDisclosureSegment();
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'FL')
        );
        dataValues.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2024 MSIWLALB')
        );

        const handler = new VoiceSignatureEndingHandler();
        await handler.updateTemplateSpec(requestContext, new Map(), dataValues, nextSegment);

        const disclosureField = nextSegment.fieldGroups[0].dataFields[0];
        expect(disclosureField.fieldLabel).toContain('underwritten by MEMBERS Life Insurance Company');
        expect(disclosureField.fieldLabel).not.toContain('[company name]');
        expect(disclosureField.fieldLabel).toContain(*<br/>\n${fraudFromDB}<br/>\nI am a licensed');
        expect(disclosureField.fieldLabel).not.toContain('[fraud statement]');
    });

    test('Non-NY non-TAWL product (SITB2): Replaces [company name] with CMFG', async () => {
        const fraudFromDB = 'Generic fraud statement for SITB2';
        (appLanguageUtils.getAppLanguage as jest.Mock).mockResolvedValue(fraudFromDB);

        const nextSegment = createInitialDisclosureSegment();
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'GA')
        );
        dataValues.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2017 SITERM80 B2')
        );

        const handler = new VoiceSignatureEndingHandler();
        await handler.updateTemplateSpec(requestContext, new Map(), dataValues, nextSegment);

        const disclosureField = nextSegment.fieldGroups[0].dataFields[0];
        expect(disclosureField.fieldLabel).toContain('underwritten by CMFG Life Insurance Company');
    });

    test('NY state any product: Company name always CMFG (not MEMBERS for TAWL)', async () => {
        const fraudFromDB = 'NY fraud statement';
        (appLanguageUtils.getAppLanguage as jest.Mock).mockResolvedValue(fraudFromDB);

        const nextSegment = createInitialDisclosureSegment();
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'NY')
        );
        dataValues.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2020 MSIWLALB') // TAWL -would normally be MEMBERS
        );

        const handler = new VoiceSignatureEndingHandler();
        await handler.updateTemplateSpec(requestContext, new Map(), dataValues, nextSegment);

        const disclosureField = nextSegment.fieldGroups[0].dataFields[0];
        expect(disclosureField.fieldLabel).toContain('underwritten by CMFG Life Insurance
        expect(disclosureField.fieldLabel).not.toContain('MEMBERS');
    });

    test('Missing fraud statement from DB: Field not updated, warning logged', async () => {
        (appLanguageUtils.getAppLanguage as jest.Mock).mockResolvedValue(undefined);
        const spyWarnLogger = jest.spyOn(logger, `warn');

        const nextSegment = createInitialDisclosureSegment();
        const originalLabel = nextSegment.fieldGroups[0].dataFields[0].fieldLabel;
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.corrId = 'test-corr-id';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'TX')
        );
        dataValues.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2020 MSIWLALB')
        );

        const handler = new VoiceSignatureEndingHandler();
        await handler.updateTemplateSpec(requestContext, new Map(), dataValues, nextSegment);

        // Field should remain unchanged
        expect(nextSegment.fieldGroups[0].dataFields[0].fieldLabel).toBe(originalLabel);
        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('Could not fetch fraud language from DB'),
            expect.anything()
        );
    });

    test('DB error for non-NY state: Field not updated, error logged', async () => {
        (appLanguageUtils.getAppLanguage as jest.Mock).mockRejectedValue(new Error('Database connection failed')):
        const spyErrorLogger = jest.spyOn(logger, 'error');

        const nextSegment = createInitialDisclosureSegment();
        const originalLabel = nextSegment.fieldGroups[0].dataFields[0].fieldLabel;
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.corrId = 'test-corr-id';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'IL')
        );
        dataValues.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2020 MSIWLALB')
        );

        const handler = new VoiceSignatureEndingHandler();
        await handler.updateTemplateSpec(requestContext, new Map(), dataValues, nextSegment);

        // Field should remain unchanged
        expect(nextSegment.fieldGroups[0].dataFields[0].fieldLabel).toBe(originalLabel);
        expect(spyErrorLogger).toHaveBeenCalledWith(
            expect.stringContaining('Error fetching fraud language from DB'),
            expect.anything()
        );
    });

    test('DB error for NY state: Field not updated, error logged', async () => {
        (appLanguageUtils.getAppLanguage as jest.Mock).mockRejectedValue(new Error('Database
        const spyErrorLogger = jest.spyOn(logger, 'error');

        const nextSegment = createInitialDisclosureSegment();
        const originalLabel = nextSegment.fieldGroups[0].dataFields[0].fieldLabel;
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.corrId = 'test-corr-id';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'NY')
        );
        dataValues.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2020 MSIWLALB')
        );

        const handler = new VoiceSignatureEndingHandler();
        await handler.updateTemplateSpec(requestContext, new Map(), dataValues, nextSegment);

        // Field should remain unchanged
        expect(nextSegment.fieldGroups[0].dataFields[0].fieldLabel).toBe(originalLabel);
        expect(spyErrorLogger).toHaveBeenCalledWith(
            expect.stringContaining('Error fetching fraud language from DB for NY').
            expect.anything()
        );
    });

    test('Missing state data: Field not updated gracefully', async () => {
        const nextSegment = createInitialDisclosureSegment();
        const originalLabel = nextSegment.fieldGroups[0].dataFields[0].fieldLabel;
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2020 MSIWLALB')
        );
        // State is missing

        const handler = new VoiceSignatureEndingHandler();
        await handler.updateTemplateSpec(requestContext, new Map(), dataValues, nextSegment);

        // Field should remain unchanged
        expect(nextSegment.fieldGroups[0].dataFields[0].fieldLabel).toBe(originalLabel);
    });

    test('Missing product code: Field not updated gracefully', async () => {
        const nextSegment = createInitialDisclosureSegment();
        const originalLabel = nextSegment.fieldGroups[0].dataFields[0].fieldLabel;
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'TX')
        );
        // Product code is missing

        const handler = new VoiceSignatureEndingHandler();
        await handler.updateTemplateSpec(requestContext, new Map(), dataValues, nextSegment);

        // Field should remain unchanged
        expect(nextsegment.fieldGroups[0] .dataFields[0].fieldLabel).toBe(originalLabel);
    });

    test('Missing disclosure field in segment: Logs warning, returns gracefully', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const nextSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-VOICE-SIGNATURE',
            fieldGroups: [
                {
                    groupCode: 'GROUP-VOICE-SIGNATURE',
                    dataFields: [], // No disclosure field
                },
            ],
        } as anyi

        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'TX')
        );
        dataValues.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2017 SITERM80 B2')
        );

        const handler = new VoiceSignatureEndingHandler();
        await handler.updateTemplateSpec(requestContext, new Map(), dataValues, nextSegment);

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('Could not find FIELD-DISCLOSURES-VOICE-SIGNATURE'),
            expect.anything()
        );
    });
});

describe('VoiceSignatureEndingHandler - Coverage Field (PCG format)', () => {
    const PCG_COVERAGE_TEMPLATE =
        'Are you applying for [$5,000] of [term/whole] life insurance [along with a [$25,000] [Accidenta] Death Benefit Rider]]?';

    const mockRequestContext: RequestContext = {
        corrId: 'test-corr-id',
        tenantId: 'test-tenant-id',
        insuranceApp: { insuranceAppId: 'test-app-id' } as any,
        originalDataFields: new Map(),
        contractNumber: 'test-contract',
        jwt: 'test-jwt',
        schema: 'test-schema',
    };

    const makeSegment = (fieldLabel: string): InsuranceSegmentJsonObj =>
        ({
            segmentCode: 'SEGMENT-VOICE-SIGNATURE',
            fieldGroups: [
                {
                    groupCode: 'GROUP-VOICE-SIGNATURE-SCRIPTING',
                    dataFields: [{ fieldCode: 'FIELD-DISCLOSURES-VOICE-SIGNATURE-SCRIPTING', fieldLabel } as anyl.
                } as any,
            ],
        }) as any:

    test('updates coverage, billing and replacement scripting with numeric saved coverage', async()=>
        const segment = makeSegment(
            'Are you applying for [coverage amount] of [product type] insurance [along with a
        );
        segment.fieldGroups[0].dataFields.push(
            {
                fieldCode: dfi.BillingAuthorization,
                fieldLabel:
                    '[I understand the initial bill will be sent to the address provided [premium amount] [payment frequency].]<br>Billing footer.',
            } as any,
            {
                fieldCode: dfi.ReplacementQuestions,
                fieldLabel: '## Replacement questionsInin[replacement questions content]',
            } as any
        );
        const savedValues: InsuranceAppDataValue[] = JSON.parse(
            JSON.stringify([
                { fieldCode: dfi.LifeInsuranceProductCode, value: InsuranceProductCode.SITERM_B1 },
                { fieldCode: dfi.LifeInsuranceProductCoverage, value: 50000 },
                { fieldCode: dfi.LifeInsuranceProductType, value: 'Term' },
                { fieldCode: dfi.BillingMethod, value: 'DirectBill' },
                { fieldCode: dfi.BillingAmount, value: '53.92' },
                { fieldCode: dfi.BillingFrequency, value: 'Monthly' },
                { fieldCode: dfi.ApplicantMailingAddressState, value: 'IL' },
            ]]
        );
        const dataValues = new Map(savedValues.map((value) => [value.fieldCode, value]));

        await new VoicesignatureEndingHandler().updateTemplatespec(mockRequestContext, new Map(), dataValues, segment);

        const [coverage, billing, replacement] = segment.fieldGroups[0].dataFields;
        expect(coverage.fieldLabel).toBe('Are you applying for $50,000 of term insurance?');
        expect(billing.fieldLabel).toContain('$53.92');
        expect(billing.fieldLabel).not.toContain('[premium amount]');
        expect(replacement.fieldLabel).not.toContain('[replacement questions content]');
    });

    test.each*
        productCode                       I productType I riderSelected I includeRider
        ${InsuranceProductCode.SITERM_B1} I $t'Term'}    I $t'true'}     I ${false}
        ${InsuranceProductCode.SITERM_B2} I $t'Term'}    I $t'true'}     I ${false}
        $f' 2016 siterm80 '}              | $t'Term'}    I $t'true'}     I ${false}
        ${'PREFIX 2016 SITERM80'}         | $t'Term'}    I $t'true'}     I ${true}
        ${InsuranceProductCode.TAWL}      I $t"Whole'}   I $t'true'}     I ${true}
        ${InsuranceProductCode.TAWL_2_0}  | ${"Whole'}   I $t'true'}     I ${true}
        ${InsuranceProductCode.TAWL}      | ${"Whole'}   I $t'false'}    I ${false}
        ${InsuranceProductCode.TAWL_2_0}  | ${"Whole'}   I $t'false'}    I ${false}
    `(
        'Should render coverage for SproductCode with rider selected=SriderSelected',
        async ({ productCode, productType, riderSelected, includeRider }) => {
            const handler = new VoiceSignatureEndingHandler();
            const dataValues = new Map<string, InsuranceAppDataValue>([
                [dfi.LifeInsuranceProductCode, new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, productCode)],
                [
                    dfi.LifeInsuranceProductCoverage.
                    new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '50000'),
                ],
                [dfi.LifeInsuranceProductType, new InsuranceAppDataValue(dfi.LifeInsuranceProductType, productType)],
                [dfi.RiderName(0), new InsuranceAppDataValue(dfi.RiderName(0), 'Accidental Death Benefit Rider')],
                [dfi.RiderProductCode(O), new InsuranceAppDataValue(dfi.RiderProductCode(O), 'ADB')],
                [dfi.RiderCoverage(0), new InsuranceAppDataValue(dfi.RiderCoverage(O), '25000')],
                [dfi.RiderSelected(O), new InsuranceAppDataValue(dfi.RiderSelected(O), riderSelected)],
            ]];
            const segment = makeSegment(
                'Are you applying for [coverage amount] of [product type] insurance [along with a [rider amount] [rider name]]?'
            );

            await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

            const expectedRider = includeRider ? ' along with a $25,000 Accidental Death Benefit Rider' : '';
            expect(segment.fieldGroups[0].dataFields[0].fieldLabel).toBe(
                `Are you applying for $50,000 of ${productType.toLowerCase()} insuranceS{expectedRider}?`
            );
        }
    ];

    test.each'
        productCode                       I coverage      I productType  I expected
        ${InsuranceProductCode.SITERM_B1} I ${undefined} I ${'Term'}     I $t'Are you applying for [coverage amount] of [product type] insurance?'}
        ${InsuranceProductCode.SITERM_B2} I $t'50000`}    I ${undefined} I $t`Are you applying for [coverage amount] of [product type] insurance?'}
        ${InsuranceProductCode.SITERM_B2} I ${undefined} I ${undefined} I $t'Are you applying for [coverage amount] of [product type] insurance?'}
        ${'PREFIX 2016 SITERM80`}         I ${undefined} I $t`Whole'}    I $t'Are you applying for [coverage amount] of [product type] insurance [along with a [rider amount] [rider name]]?'}
        ${InsuranceProductCode.TAWL}      I ${undefined} I $t"Whole'}    I $t'Are you applying for [coverage amount] of [product type] insurance [along with a [rider amount] [rider name]]?'}
        ${InsuranceProductCode.TAWL_2_0}  |${'50000`}     I ${undefined} I $t`Are you applying for [coverage amount] of [product type] insurance [along with a [rider amount] [rider name]]?'}
    `(
        'Should apply only SITERM suppression when coverage=$coverage and type=$productType for $productCode',
        async ({ productCode, coverage, productType, expected }) => {
            const dataValues = new Map<string, InsuranceAppDataValue>([
                [dfi.LifeInsuranceProductCode, new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, productCode)],
            ]];
            if (coverage !== undefined) {
                dataValues.set(
                    dfi.LifeInsuranceProductCoverage.
                    new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, coverage)
                );
            }
            if (productType !== undefined) {
                dataValues.set(
                    dfi.LifeInsuranceProductType,
                    new InsuranceAppDataValue(dfi.LifeInsuranceProductType, productType)
                );
            }
            const segment = makeSegment(
                 'Are you applying for [coverage amount] of [product type] insurance [along with a [rider amount] [rider name]]?'
            );

            await new VoiceSignatureEndingHandler().updateTemplateSpec(
                mockRequestContext,
                new Map(),
                dataValues,
                segment
            );

            expect(segment.fieldGroups[0].dataFields[0].fieldLabel).toBe(expected);
        }
    ];

    test('Should replace PCG coverage amount and product type with no riders', async () => {
        const handler = new VoiceSignatureEndingHandler();

        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCoverage,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '5000')
        );
        dataValues.set(dfi.LifeInsuranceProductType, new InsuranceAppDataValue(dfi.LifeInsuranceProductType, 'Term'));

        const segment = makeSegment(PCG_COVERAGE_TEMPLATE);
        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const updatedField = segment.fieldGroups[0].dataFields[0];
        expect(updatedField.fieldLabel).toBe('Are you applying for $5,000 of term life insurance?');
    });

    test('Should replace PCG coverage amount and product type with a rider', async () => {
        const handler = new VoiceSignatureEndingHandler();

        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCoverage,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '50000')
        );
        dataValues.set(dfi.LifeInsuranceProductType, new InsuranceAppDataValue(dfi.LifeInsuranceProductType, "Whole'));
        dataValues.set(dfi.RiderName(0), new InsuranceAppDataValue(dfi.RiderName(0), 'Accidental Death Benefit Rider');
        dataValues.set(dfi.RiderProductCode(0), new InsuranceAppDataValue(dfi.RiderProductCode(O), 'ADB'));
        dataValues.set(dfi.RiderCoverage(0), new InsuranceAppDataValue(dfi.RiderCoverage(O), *25000'));
        dataValues.set(dfi.RiderSelected(0), new InsuranceAppDataValue(dfi.RiderSelected(O), `true'));

        const segment = makeSegment(PCG_COVERAGE_TEMPLATE);
        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const updatedField = segment.fieldGroups[0].dataFields[0];
        expect(updatedField.fieldLabel).toBe(
            'Are you applying for $50,000 of whole life insurance along with a $25,000 Accidental Death Benefit Rider?'
        );
    });

    test('Should remove PCG rider clause when rider is not selected', async () => {
        const handler = new VoiceSignatureEndingHandler();

        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCoverage,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '15000')
        );
        dataValues.set(dfi.LifeInsuranceProductType, new InsuranceAppDataValue(dfi.LifeInsuranceProductType, 'Term'));
        dataValues.set(dfi.RiderName(0), new InsuranceAppDataValue(dfi.RiderName(0), 'Accidental Death Benefit Rider'));
        dataValues.set(dfi.RiderProductCode(0), new
        dataValues.set(dfi.RiderCoverage(0), new InsuranceAppDataValue(dfi.RiderCoverage(O), *25000'));
        dataValues.set(dfi.RiderSelected(0), new InsuranceAppDataValue(dfi.RiderSelected(O), *false'));

        const segment = makeSegment(PCG_COVERAGE_TEMPLATE);
        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const updatedField = segment.fieldGroups[0].dataFields[0];
        expect(updatedField.fieldLabel).toBe('Are you applying for $15,000 of term life insurance?');
    });

    test('Should handle new PCG semantic placeholder template without rider', async () => {
        const handler = new VoiceSignatureEndingHandler();

        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCoverage,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '25000')
        );
        dataValues.set(dfi.LifeInsuranceProductType, new

        const segment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-VOICE-SIGNATURE',
            segmentTitle: 'Voice Signature',
            fieldGroups: [
                {
                    groupCode: 'GROUP-VOICE-SIGNATURE-SCRIPTING',
                    groupTitle: 'Voice signature scripting',
                    dataFields:[
                        {
                            fieldCode: 'FIELD-DISCLOSURES-VOICE-SIGNATURE-SCRIPTING',
                            fieldLabel:
                                'Are you applying for [coverage amount] of [product type] life insurance [along with a [rider amount] [rider name]]?',
                        } as any.
                    ],
                } as any,
            ],
        } as anyi

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const updatedField = segment.fieldGroups[0].dataFields[0];
        expect(updatedField.fieldLabel).toBe('Are you applying for $25,000 of whole life insurance?');
    });

    test('Should handle new PCG semantic placeholder template with rider selected', async () =>{
        const handler = new VoiceSignatureEndingHandler();

        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCoverage,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '50000')
        );
        dataValues.set(dfi.LifeInsuranceProductType, new InsuranceAppDataValue(dfi.LifeInsuranceProductType, 'Term'));
        dataValues.set(dfi.RiderName(0), new InsuranceAppDataValue(dfi.RiderName(0), 'Accidental Death Benefit Rider');
        dataValues.set(dfi.RiderProductCode(0), new InsuranceAppDataValue(dfi.RiderProductCode(O), 'ADB'));
        dataValues.set(dfi.RiderCoverage(0), new InsuranceAppDataValue(dfi.RiderCoverage(0), '30000'));
        dataValues.set(dfi.RiderSelected(0), new InsuranceAppDataValue(dfi.RiderSelected(O), `true'));

        const segment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-VOICE-SIGNATURE',
            segmentTitle: 'Voice Signature',
            fieldGroups: [
                {
                    groupCode: 'GROUP-VOICE-SIGNATURE-SCRIPTING',
                    groupTitle: 'Voice signature scripting',
                    dataFields:[
                        {
                            fieldCode: 'FIELD-DISCLOSURES-VOICE-SIGNATURE-SCRIPTING',
                            fieldLabel:
                                'Are you applying for [coverage amount] of [product type] life insurance [along with a [rider amount] [rider name]]?',
                        } as any.
                    ],
                } as any,
            ],
        } as anyi

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const updatedField = segment.fieldGroups[0].dataFields[0];
        expect(updatedField.fieldLabel).toBe(
            'Are you applying for $50,000 of term life insurance along with a $30,000 Accidental Death Benefit Rider?'
        );
    });
});

describe('VoiceSignatureEndingHandler - Billing Field', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    const mockRequestContext = {
        corrId: 'test-corr-id',
        tenantId: 'test-tenant',
        insuranceApp: { insuranceAppId: 'test-app-id' },
    } as any;

    const createBillingSegment = (templateLabel: string): InsuranceSegmentJsonObj =>
        ({
            segmentCode: 'SEGMENT-VOICE-SIGNATURE',
            segmentTitle: 'Voice Signature',
            fieldGroups: [
                {
                    groupCode: 'GROUP-VOICE-SIGNATURE-SCRIPTING',
                    groupTitle: 'Voice signature scripting',
                    dataFields:[
                        {
                            fieldCode: 'FIELD-BILLING-AUTHORIZATION',
                            fieldLabel: templateLabel,
                        } as any.
                    ],
                } as any,
            ],
        1) as unknown as InsuranceSegmentJsonObj:

    const ACH_TEMPLATE =
        '[I have reviewed the Billing Authorization language with you and you are requesting to have your premium of · +
        '[premium amount] deducted from your [account type] account [payment frequency].]<br>' +
        '[I have reviewed the Billing Authorization language with you and you are requesting to have your premium of • +
        '[premium amount] deducted from your [account type] account [payment frequency] on the [day of the month for deduction] of the month?]<br>' +
        'By stating your name you authorize this payment.';

    const CC_TEMPLATE =
        '[I have reviewed the Billing Authorization language with you and you are requesting to charge your credit card • +
        '[premium amount] [payment frequency].]<br>' +
        '[I have reviewed the Billing Authorization language with you and you are requesting to charge your credit card • +
        '[premium amount] [payment frequency] on the [day of the month for deduction] of the month?]<br>' +
        'By stating your name you authorize this payment.';

    const DIRECT_BILL_TEMPLATE =
        '[I understand the initial bill will be sent to the address provided [premium amount] [payment frequency].]<br>' +
        'By stating your name you authorize this payment.';

    test('ACH without payment date - replaces placeholders and omits day clause', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createBillingSegment(ACH_TEMPLATE);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.BillingMethod, new InsuranceAppDatavalue(dfi.BillingMethod, 'ACH');
        dataValues.set(dfi.BillingAmount, new InsuranceAppDataValue(dfi.BillingAmount, '53.92'));
        dataValues.set(dfi.BillingFrequency, new InsuranceAppDataValue(dfi.BillingFrequency, "Monthly"));
        dataValues.set(dfi.BillingSource, new InsuranceAppDataValue(dfi.BillingSource, 'SAVINGS'));

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain('$53.92');
        expect(label).toContain('savings');
        expect(label).toContain('monthly');
        expect(label).not.toContain('[day of the month for deduction]');
    });

    test('ACH - authorizes the total incl. riders, falling back to base premium when total is not a real amount', async () => {
        const authorizedAmount = async (paymentAmountFreq: string) => {
            const segment = createBillingSegment(ACH_TEMPLATE);
            const dataValues = new Map<string, InsuranceAppDataValue>();
            dataValues.set(dfi.BillingMethod, new InsuranceAppDataValue(dfi.BillingMethod, 'ACH"));
            dataValues.set(dfi.BillingAmount, new InsuranceAppDataValue(dfi.BillingAmount, *$28.60'));
            dataValues.set(dfi.PaymentAmountFreq, new InsuranceAppDataValue(dfi.PaymentAmountFreq, paymentAmountFreq);
            dataValues.set(dfi.BillingFrequency, new InsuranceAppDataValue(dfi.BillingFrequency, 'Monthly'));
            dataValues.set(dfi.BillingSource, new InsuranceAppDataValue(dfi.BillingSource, 'CHECKING'));
            await new VoiceSignatureEndingHandler().updateTemplateSpec(
                mockRequestContext,
                new Map().
                dataValues,
                segment
            );
            return segment.fieldGroups[0].dataFields[0].fieldLabel;
        };

        expect(await authorizedAmount('$30.55 Monthly')).toContain('$30.55');
        const zeroTotal = await authorizedAmount('SO.OO Monthly');
        expect(zeroTotal).toContain('$28.60');
        expect(zeroTotal).not.toContain('SO.00');
    });

    test('ACH with payment date (12th) - formats as 12th of the month', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createBillingSegment(ACH_TEMPLATE);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.BillingMethod, new InsuranceAppDatavalue(dfi.BillingMethod, 'ACH');
        dataValues.set(dfi.BillingAmount, new InsuranceAppDataValue(dfi.BillingAmount, '53.92'));
        dataValues.set(dfi.BillingFrequency, new InsuranceAppDataValue(dfi.BillingFrequency, "Monthly"));
        dataValues.set(dfi.BillingSource, new InsuranceAppDataValue(dfi.BillingSource, 'SAVINGS'));
        dataValues.set(dfi.BillingPaymentDate, new InsuranceAppDataValue(dfi.BillingPaymentDate, '2026-05-12'));

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain('12th of the month');
        expect(label).toContain('$53.92');
        expect(label).toContain('savings');
    });

    test('ACH with payment date (1st) - formats with st suffix', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createBillingSegment(ACH_TEMPLATE);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.BillingMethod, new InsuranceAppDatavalue(dfi.BillingMethod, 'ACH');
        dataValues.set(dfi.BillingAmount, new InsuranceAppDataValue(dfi.BillingAmount, 100.00'));
        dataValues.set(dfi.BillingFrequency, new InsuranceAppDataValue(dfi.BillingFrequency, "Monthly"));
        dataValues.set(dfi.BillingSource, new InsuranceAppDataValue(dfi.BillingSource, 'CHECKING'));
        dataValues.set(dfi.BillingPaymentDate, new InsuranceAppDataValue(dfi.BillingPaymentDate, '2026-01-01'));

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain('1st of the month');
    });

    test('ACH with payment date (2nd) - formats with nd suffix', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createBillingSegment(ACH_TEMPLATE);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.BillingMethod, new InsuranceAppDatavalue(dfi.BillingMethod, 'ACH');
        dataValues.set(dfi.BillingAmount, new InsuranceAppDataValue(dfi.BillingAmount, 100.00'));
        dataValues.set(dfi.BillingFrequency, new InsuranceAppDataValue(dfi.BillingFrequency, "Monthly"));
        dataValues.set(dfi.BillingSource, new InsuranceAppDataValue(dfi.BillingSource, 'CHECKING'));
        dataValues.set(dfi.BillingPaymentDate, new InsuranceAppDataValue(dfi.BillingPaymentDate, '2026-03-02'));

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain('2nd of the month');
    });

    test('ACH with payment date (3rd) - formats with rd suffix', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createBillingSegment(ACH_TEMPLATE);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.BillingMethod, new InsuranceAppDatavalue(dfi.BillingMethod, 'ACH');
        dataValues.set(dfi.BillingAmount, new InsuranceAppDataValue(dfi.BillingAmount, 100.00'));
        dataValues.set(dfi.BillingFrequency, new InsuranceAppDataValue(dfi.BillingFrequency, "Monthly"));
        dataValues.set(dfi.BillingSource, new InsuranceAppDataValue(dfi.BillingSource, 'CHECKING'));
        dataValues.set(dfi.BillingPaymentDate, new InsuranceAppDataValue(dfi.BillingPaymentDate, '2026-02-03'));

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain('3rd of the month');
    });

    test('ACH with payment date (11th) - formats with th suffix (teen edge case)', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createBillingSegment(ACH_TEMPLATE);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.BillingMethod, new InsuranceAppDatavalue(dfi.BillingMethod, 'ACH');
        dataValues.set(dfi.BillingAmount, new InsuranceAppDataValue(dfi.BillingAmount, 100.00'));
        dataValues.set(dfi.BillingFrequency. new InsuranceAppDataValue(dfi.BillingFrequency, "Monthly"));
        dataValues.set(dfi.BillingSource, new InsuranceAppDataValue(dfi.BillingSource, 'CHECKING'));
        dataValues.set(dfi.BillingPaymentDate, new InsuranceAppDataValue(dfi.BillingPaymentDate, '2026-11-11'));

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain('11th of the month');
    });

    test('ACH with payment date (21st) - formats with st suffix', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createBillingSegment(ACH_TEMPLATE);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.BillingMethod, new InsuranceAppDatavalue(dfi.BillingMethod, 'ACH');
        dataValues.set(dfi.BillingAmount, new InsuranceAppDataValue(dfi.BillingAmount, 100.00'));
        dataValues.set(dfi.BillingFrequency, new InsuranceAppDataValue(dfi.BillingFrequency, "Monthly"));
        dataValues.set(dfi.BillingSource, new InsuranceAppDataValue(dfi.BillingSource, 'CHECKING'));
        dataValues.set(dfi.BillingPaymentDate, new InsuranceAppDataValue(dfi.BillingPaymentDate, '2026-08-21'));

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain('21st of the month');
    });

    test('Credit card without payment date - omits day clause', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createBillingSegment(CC_TEMPLATE);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.BillingMethod, new InsuranceAppDataValue(dfi.BillingMethod, *CreditCard');
        dataValues.set(dfi.BillingAmount, new InsuranceAppDataValue(dfi.BillingAmount, *75.00*));
        dataValues.set(dfi.BillingFrequency, new InsuranceAppDataValue(dfi.BillingFrequency, "Monthly"));

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain('$75');
        expect(label).toContain('monthly');
        expect(label).not.toContain('[day of the month for deduction]');
    });

    test('Credit card with payment date (3rd) - includes rd suffix with day clause', async ()
        const handler = new VoiceSignatureEndingHandler();
        const segment = createBillingSegment(CC_TEMPLATE);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.BillingMethod, new InsuranceAppDataValue(dfi.BillingMethod, *CreditCard');
        dataValues.set(dfi.BillingAmount, new InsuranceAppDataValue(dfi.BillingAmount, *75.00*));
        dataValues.set(dfi.BillingFrequency, new InsuranceAppDataValue(dfi.BillingFrequency, "Monthly"));
        dataValues.set(dfi.BillingPaymentDate, new InsuranceAppDataValue(dfi.BillingPaymentDate, '2026-06-03'));

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain('$75');
        expect(label).toContain('3rd of the month');
    });

    test('ACH with payment date - renders [insert date] from selected payment date', async () "
        const handler = new VoiceSignatureEndingHandler();
        const segment = createBillingSegment(
            "[Do you agree I have reviewed the Billing Authorization language with you and you are requesting to have your premium of [premium amount] deducted from your [account type] account [payment frequency] on the [day of the month for deduction] of the month? We'll initiate your payment on [insert date].]<br>" +
                'By stating your name you authorize this payment.'
        );
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.BillingMethod, new InsuranceAppDatavalue(dfi.BillingMethod, 'ACH');
        dataValues.set(dfi.BillingAmount, new InsuranceAppDataValue(dfi.BillingAmount, '53.92'));
        dataValues.set(dfi.BillingFrequency, new InsuranceAppDataValue(dfi.BillingFrequency, "Monthly"));
        dataValues.set(dfi.BillingSource, new InsuranceAppDataValue(dfi.BillingSource, 'SAVINGS'));
        dataValues.set(dfi.BillingPaymentDate, new InsuranceAppDataValue(dfi.BillingPaymentDate, '2026-05-12'));

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain('12th of the month');
        expect(label).toContain('payment on 05/12/2026');
    });

    test('Credit card with payment date - renders [insert date] from selected payment date', async()=>「
        const handler = new VoiceSignatureEndingHandler();
        const segment = createBillingSegment(
            "[Do you understand your billing options and have you requested to have your [payment frequency] payment of [premium amount] charged to your Credit Card on the [day of month for deduction] of the month? We'll initiate your payment on [insert date].]<br>" +
                'By stating your name you authorize this payment.'
        );
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.BillingMethod, new InsuranceAppDataValue(dfi.BillingMethod, 'CreditCard'));
        dataValues.set(dfi.BillingAmount, new InsuranceAppDataValue(dfi.BillingAmount, *75.00*));
        dataValues.set(dfi.BillingFrequency, new InsuranceAppDataValue(dfi.BillingFrequency, "Monthly"));
        dataValues.set(dfi.BillingPaymentDate, new InsuranceAppDataValue(dfi.BillingPaymentDate, '2026-06-03'));

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain('3rd of the month');
        expect(label).toContain('payment on 06/03/2026');
    });

    test('Direct bill non-NY - includes initial bill variant', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createBillingSegment(DIRECT_BILL_TEMPLATE);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.BillingMethod, new InsuranceAppDataValue(dfi.BillingMethod, "DirectBill');
        dataValues.set(dfi.BillingAmount, new InsuranceAppDataValue(dfi.BillingAmount, 120.00'));
        dataValues.set(dfi.BillingFrequency, new InsuranceAppDataValue(dfi.BillingFrequency, "Annual'));
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'IL')
        );

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain('$120');
        expect(label).toContain('annual');
        expect(label).toContain('initial bill');
    });

    test('Direct bill NY - returns footer only (no initial bill variant)', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createBillingSegment(DIRECT_BILL_TEMPLATE);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.BillingMethod, new InsuranceAppDataValue(dfi.BillingMethod, "DirectBill');
        dataValues.set(dfi.BillingAmount, new InsuranceAppDataValue(dfi.BillingAmount, 120.00'));
        dataValues.set(dfi.BillingFrequency, new InsuranceAppDataValue(dfi.BillingFrequency, "Annual'));
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'NY')
        );

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain('By stating your name you authorize this payment');
        expect(label).not.toContain('initial bill');
    });

    test('Missing billing method - does not update billing field', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createBillingSegment(ACH_TEMPLATE);
        const dataValues = new Map<string, InsuranceAppDataValue>();

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toBe(ACH_TEMPLATE);
    });

    // Tests for actual PCG template format (multi-line variants with <br> inside brackets)
    const PCG_BILLING_TEMPLATE =
        '## Billing authorization\n\n' +
        '[I have reviewed the billing authorization language with you and you will receive an initial bill for [premium amount]<br>\n' +
        '[Do you agree I have reviewed the Billing Authorization language with you and you are requesting to have your premium of [premium amount] deducted from your [account type] account [payment frequency]?<br>InYour coverage will start once payment is received and the transaction on your statement will say TRUSTAGE LIFE INS.J<br>\n' +
        "[Do you agree I have reviewed the Billing Authorization language with you and you are requesting to have your premium of [premium amount] deducted from your [account type] account [payment frequency] on the [day of the month for deduction] of the month?<br>InWe'll initiate your payment on [insert date]. Your coverage will start once payment is received and the transaction on your statement will say TRUSTAGE LIFE INS.J<br>In" +
        '[Do you understand your billing options and have you requested to have your [payment frequency] payment of [premium amount] charged to your Credit Card?<br>InYour coverage will start once payment is received and the transaction on your statement will say TRUSTAGE LIFE INS.I<br>In' +
        "[Do you understand your billing options and have you requested to have your [payment frequency] payment of [premium amount] charged to your Credit Card on the [day of month for deduction] of the month?<br>\nwe'll initiate your payment on [insert date]. Your coverage will start once payment is received and the transaction on your statement will say TRUSTAGE LIFE INS.J<br>\n" +
         'If you need anything after we conclude today, including anything for your records, or if you need to update that banking info or change how you pay premiums in the future, you can cancel the consent you provide today and tell us how you want to be billed by calling 1-888-888-0375.';

    test('PCG format: ACH without payment date - selects correct multi-line variant', async () "v
        const handler = new VoiceSignatureEndingHandler();
        const segment = createBillingSegment(PCG_BILLING_TEMPLATE);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.BillingMethod, new InsuranceAppDatavalue(dfi.BillingMethod, 'ACH');
        dataValues.set(dfi.BillingAmount, new InsuranceAppDataValue(dfi.BillingAmount, '53.92'));
        dataValues.set(dfi.BillingFrequency, new InsuranceAppDataValue(dfi.BillingFrequency, "Monthly"));
        dataValues.set(dfi.BillingSource, new InsuranceAppDataValue(dfi.BillingSource, 'SAVINGS'));

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain('$53.92');
        expect(label).toContain('savings');
        expect(label).toContain('monthly');
        expect(label).toContain('Your coverage will start once payment is received');
        // Verify <br> tags inside variants are preserved for line breaks
        expect(label).toContain('<br>');
        expect(label).not.toContain('of the month');
        expect(label).not.toContain('Credit Card');
        expect(label).not.toContain('initial bill');
        expect(label).toContain('1-888-888-0375'); // Footer
    });

    test('PCG format: ACH with payment date - selects variant with day clause and insert date', async()=>「
        const handler = new VoiceSignatureEndingHandler();
        const segment = createBillingSegment(PCG_BILLING_TEMPLATE);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.BillingMethod, new InsuranceAppDatavalue(dfi.BillingMethod, 'ACH');
        dataValues.set(dfi.BillingAmount, new InsuranceAppDataValue(dfi.BillingAmount, *75.00*));
        dataValues.set(dfi.BillingFrequency, new InsuranceAppDataValue(dfi.BillingFrequency, "Monthly"));
        dataValues.set(dfi.BillingSource, new InsuranceAppDataValue(dfi.BillingSource, 'CHECKING'));
        dataValues.set(dfi.BillingPaymentDate, new InsuranceAppDataValue(dfi.BillingPaymentDate, '2026-05-15'));

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain('$75');
        expect(label).toContain('checking');
        expect(label).toContain('15th of the month');
        expect(label).toContain('payment on 05/15/2026');
        expect(label).not.toContain('Credit Card');
        expect(label).not.toContain('initial bill');
    });

    test('PCG format: Credit Card without payment date - selects correct variant', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createBillingSegment(PCG_BILLING_TEMPLATE);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.BillingMethod, new InsuranceAppDataValue(dfi.BillingMethod,
        dataValues.set(dfi.BillingAmount, new InsuranceAppDataValue(dfi.BillingAmount, 100.00'));
        dataValues.set(dfi.BillingFrequency, new InsuranceAppDataValue(dfi.BillingFrequency, "Annual'));

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain('$100');
        expect(label).toContain('Credit Card');
        expect(label).toContain('annual');
        expect(label).not.toContain('of the month');
        expect(label).not.toContain('deducted from your');
        expect(label).not.toContain('initial bill');
    });

    test('PCG format: Direct Bill non-NY - selects initial bill variant', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createBillingSegment(PCG_BILLING_TEMPLATE);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.BillingMethod, new InsuranceAppDataValue(dfi.BillingMethod, "DirectBill'));
        dataValues.set(dfi.BillingAmount, new InsuranceAppDataValue(dfi.BillingAmount, 200.00'));
        dataValues.set(dfi.BillingFrequency, new InsuranceAppDataValue(dfi.BillingFrequency, Semi-Annual'));
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'IL')
        );

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain('initial bill');
        expect(label).toContain('$200');
        expect(label).not.toContain('Credit Card');
        expect(label).not.toContain('deducted from your');
    });
});

describe('VoiceSignatureEndingHandler - Health Questions Confirmation', () => {
    const mockRequestContext: RequestContext = {
        corrId: 'test-corr-id',
        tenantId: 'test-tenant-id',
        insuranceApp: {
            insuranceAppId: 'test-app-id',
            insuranceAppFirstName: 'John',
            insuranceAppLastName: 'Doe',
            healthQuestionsJSON: JSON.stringify([
                {
                    code: 'Impairment',
                    answerType: 'yes-no',
                    text: 'Do you have any impairment, whether physical or mental, for which you need or receive assistance?',
                },
                {
                    code: 'Oxygen',
                    answerType: 'yes-no',
                    text: 'Have you been advised to use, or do you require the use of oxygen?',
                },
                {
                    code:'Medical',
                    answerType: 'none',
                    text: 'Within the past 5 years, been treated for or diagnosed by a medical
                    componentQuestions: [
                        {
                            code: 'MedicalChk_Cancer',
                            answerType: 'check',
                            text: 'Cancer',
                        },
                        {
                            code: 'MedicalChk_Depression',
                            answerType: 'check',
                            text: 'Chronic Depression',
                        },
                        {
                            code: 'MedicalChk_Stroke',
                            answerType: 'check',
                            text: 'Stroke',
                        },
                        {
                            code: 'MedicalChk_Other',
                            answerType: 'check',
                            text: 'Other (please specify)',
                        },
                    ],
                },
            ]],
        } as any.
        originalDataFields: new Map(),
        contractNumber: 'test-contract',
        jwt: 'test-jwt',
        schema: 'test-schema',
    };

    const HEALTH_FIELD_LABEL =
        '## Health questionsininNext, I will ask you to confirm I have accurately recorded your answers to the application health questions asked earlier in our call.<br>In[health questions confirmationj<br>InAll of my statements and answers are true to the best of my knowledge and belief.';

    const createHealthSegment = () =>
        ({
            segmentCode: 'SEGMENT-VOICE-SIGNATURE',
            fieldGroups: [
                {
                    groupCode: 'GROUP-VOICE-SIGNATURE-SCRIPTING',
                    dataFields: [
                        {
                            fieldCode: 'FIELD-HEALTH-QUESTIONS',
                            fieldLabel: HEALTH_FIELD_LABEL,
                        },
                    ],
                },
            ],
        }) as any:

    test('Should show all-NO text when all health questions are answered No', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createHealthSegment();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set('FIELD-HQA-Impairment', new InsuranceAppDataValue('FIELD-HQA-Impairment', 'false'));
        dataValues.set('FIELD-HQA-Oxygen', new InsuranceAppDataValue("FIELD-HQA-Oxygen', `false'));

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain("You answered NO to all of the application's health questions.
        expect(label).not.toContain('[health questions confirmation]');
    });

    test('Should show EXCEPT text with one question when one yes-no question (without options) is answered Yes', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createHealthSegment();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set('FIELD-HQA-Impairment', new InsuranceAppDataValue('FIELD-HQA-Impairment', 'true'));
        dataValues.set('FIELD-HQA-Oxygen', new InsuranceAppDataValue("FIELD-HQA-Oxygen', *false'));

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain("You answered NO to all of the application's health questions EXCEPT:");
        expect(label).toContain(
             +**Do you have any impairment, whether physical or mental, for which you need or receive assistance?***
        );
        expect(label).toContain('to which you answered YESs. Is that correct?');
        expect(label).not.toContain('[health questions confirmation]');
    });

    test('Should show ExcCEPT text with both questions on separate lines when both yes-no questions (without options) are Yes', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createHealthSegment();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set('FIELD-HQA-Impairment', new InsuranceAppDataValue('FIELD-HQA-Impairment', 'true'));
        dataValues.set('FIELD-HQA-Oxygen', new InsuranceAppDataValue("FIELD-HQA-Oxygen', `true'));

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain("You answered NO to all of the application's health questions EXCEPT:");
        expect(label).toContain(
            +**Do you have any impairment, whether physical or mental, for which you need or
        );
        expect(label).toContain(***Have you been advised to use, or do you require the use of oxygen?***);
        expect(label).toContain('<br>In\n');
        expect(label).toContain('to which you answered YESs. Is that correct?');
    });

    test('Should show single selected option text when one component option is selected', async"
        const handler = new VoiceSignatureEndingHandler();
        const segment = createHealthSegment();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set('FIELD-HQA-Impairment', new InsuranceAppDataValue('FIELD-HQA-Impairment','false'));
        dataValues.set('FIELD-HQA-Oxygen', new InsuranceAppDataValue("FIELD-HQA-Oxygen', *false'));
        dataValues.set('FIELD-HQA-MedicalChk_Cancer', new InsuranceAppDataValue('FIELD-HQA-Medicalchk_Cancer', 'true');

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain("You answered NO to all of the application's health questions EXCEPT:");
        expect(label).toContain(***Cancer***);
        expect(label).toContain('to which you answered YESs. Is that correct?');
        expect(label).not.toContain('[health questions confirmation]');
    });

    test('Should show multiple selected options joined by "and" when multiple component optionsare selected', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createHealthSegment();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set('FIELD-HQA-Impairment', new InsuranceAppDataValue('FIELD-HQA-Impairment','false'));
        dataValues.set('FIELD-HQA-Oxygen', new InsuranceAppDataValue("FIELD-HQA-Oxygen', *false'));
        dataValues.set('FIELD-HQA-MedicalChk_Cancer', new InsuranceAppDataValue('FIELD-HQA-Medicalchk_Cancer', 'true');
        dataValues.set(
            "FIELD-HQA-MedicalChk_Depression',
            new InsuranceAppDataValue('FIELD-HQA-MedicalChk_Depression', 'true')
        );
        dataValues.set('FIELD-HQA-MedicalChk_Stroke', new InsuranceAppDataValue('FIELD-HQA-MedicalChk_Stroke', 'true'));

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain("You answered NO to all of the application's health questions EXCEPT:");
        expect(label).toContain(**Cancer and Chronic Depression and Stroke**');
        expect(label).toContain('to which you answered YESs. Is that correct?');
    });

    test('Should show YES answers in question sequence order (matching healthQuestionsJSON order)', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createHealthSegment();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set('FIELD-HQA-Impairment', new InsuranceAppDataValue('FIELD-HQA-Impairment', 'true'));
        dataValues.set('FIELD-HQA-Oxygen', new InsuranceAppDataValue("FIELD-HQA-Oxygen', `true'));
        dataValues.set('FIELD-HQA-MedicalChk_Cancer', new InsuranceAppDataValue('FIELD-HQA-Medicalchk_Cancer', 'true');
        dataValues.set(
            'FIELD-HQA-MedicalChk_Depression',
            new InsuranceAppDataValue('FIELD-HQA-MedicalChk_Depression', 'true')
        );

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain("You answered NO to all of the application's health questions EXCEPT:");
        // Questions without options
        expect(label).toContain(
            +**Do you have any impairment, whether physical or mental, for which you need or receive assistance?***
        );
        expect(label).toContain(***Have you been advised to use, or do you require the use of oxygen?***);
        // Options joined by "and"
        expect(label).toContain(**Cancer and Chronic Depression***);

        // Verify sequence order matches healthQuestionsJSON: Impairment, Oxygen, then Medical options
        const impairmentIndex = label.indexOf('Do you have any impairment');
        const oxygenIndex = label.indexOf('Have you been advised to use');
        const optionsIndex = label.indexOf('Cancer and Chronic Depression');
        expect(impairmentIndex).toBeLessThan(oxygenIndex);
        expect(oxygenIndex).toBeLessThan(optionsIndex);
    });

    test('Should use free text value for "Other" option when free text is provided', async () "
        const handler = new VoiceSignatureEndingHandler();
        const segment = createHealthSegment();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set('FIELD-HQA-Impairment', new InsuranceAppDataValue('FIELD-HQA-Impairment','false'));
        dataValues.set('FIELD-HQA-Oxygen', new InsuranceAppDataValue("FIELD-HQA-Oxygen', *false'));
        dataValues.set('FIELD-HQA-MedicalChk_Other', new InsuranceAppDataValue("FIELD-HQA-MedicalChk_Other', 'true'));
        dataValues.set(
            'FIELD-HQA-MedicalChk_Other_Free_Text',
            new InsuranceAppDataValue('FIELD-HQA-MedicalChk_Other_Free_Text', 'A Spinal Condition')
        );

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain("You answered NO to all of the application's health questions EXCEPT:");
        expect(label).tocontain(**A Spinal Condition***);
        expect(label).not.toContain('Other (please specify)');
    });

    test('Should use option text for "Other" option when free text is not provided', async () "
        const handler = new VoiceSignatureEndingHandler();
        const segment = createHealthSegment();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set('FIELD-HQA-Impairment', new InsuranceAppDataValue('FIELD-HQA-Impairment', 'false'));
        dataValues.set('FIELD-HQA-Oxygen', new InsuranceAppDataValue("FIELD-HQA-Oxygen',
        dataValues.set('FIELD-HQA-MedicalChk_Other', new InsuranceAppDataValue("FIELD-HQA-MedicalChk_Other', 'true'));

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain("You answered NO to all of the application's health questions EXCEPT:");
        expect(label).toContain(**other (please specify)***);
    });

    test('Should combine free text with other options using "and"', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createHealthSegment();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set('FIELD-HQA-Impairment', new InsuranceAppDataValue('FIELD-HQA-Impairment','false'));
        dataValues.set('FIELD-HQA-Oxygen', new InsuranceAppDataValue("FIELD-HQA-Oxygen', `false'));
        dataValues.set('FIELD-HQA-MedicalChk_Cancer', new InsuranceAppDataValue('FIELD-HQA-Medicalchk_Cancer', 'true');
        dataValues.set('FIELD-HQA-MedicalChk_Other', new InsuranceAppDataValue("FIELD-HQA-
        dataValues.set(
            'FIELD-HQA-MedicalChk_Other_Free_Text',
            new InsuranceAppDataValue('FIELD-HQA-MedicalChk_Other_Free_Text', 'Arthritis')
        );

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain("You answered NO to all of the application's health questions EXCEPT:");
        expect(label).toContain(**Cancer and Arthritis**);
    });

    test('Should handle multiple questions with component options separately', async () => {
        // Create a context with two questions that have component options
        const multiOptionContext = {
            ...mockRequestContext,
            insuranceApp: {
                ...mockRequestContext.insuranceApp,
                healthQuestionsJSON: JSON.stringify([
                    {
                        code: 'Medical',
                        answerType: 'none',
                        text: 'Medical conditions',
                        componentQuestions: [
                            { code: 'MedicalChk_Cancer', answerType: 'check', text: 'Cancer' },
                            { code: 'MedicalChk_Stroke', answerType: 'check', text: 'Stroke' },
                        ],
                    },
                    {
                        code: 'Lifestyle',
                        answerType: 'none',
                        text: 'Lifestyle factors',
                        componentQuestions: [
                            { code: 'LifestyleChk_Tobacco', answerType: 'check', text: 'TobaccoUse'},
                            { code: 'LifestyleChk_Alcohol', answerType: 'check', text: 'AlcoholUse'},
                        ],
                    },
                    {
                        code: 'Impairment',
                        answerType: 'yes-no',
                        text: 'Do you have any impairment?',
                    },
                ]),
            },
        } as any;

        const handler = new VoiceSignatureEndingHandler();
        const segment = createHealthSegment();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        // Select options from both questions with options
        dataValues.set('FIELD-HQA-MedicalChk_Cancer', new InsuranceAppDataValue('FIELD-HQA-Medicalchk_Cancer', 'true');
        dataValues.set('FIELD-HQA-MedicalChk_Stroke', new InsuranceAppDataValue('FIELD-HQA-MedicalChk_Stroke','true'));
        dataValues.set(
            'FIELD-HQA-LifestyleChk_Tobacco',
            new InsuranceAppDataValue('FIELD-HQA-LifestyleChk_Tobacco', 'true')
        );
        // Also answer yes to a question without options
        dataValues.set('FIELD-HQA-Impairment', new InsuranceAppDataValue('FIELD-HQA-Impairment','true'));

        await handler.updateTemplateSpec(multiOptionContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain("You answered NO to all of the application's health questions EXCEPT:");
        // First question's options
        expect(label).tocontain(**Cancer and Stroke**);
        // Second question's options
        expect(label).toContain(***Tobacco Use**);
        // Question without options
        expect(label).tocontain(**Do you have any impairment?**');

        // Verify order: options first, then questions
        const cancerIndex = label.indexOf('Cancer and Stroke');
        const tobaccoIndex = label.indexOf('Tobacco Use');
        const impairmentIndex = label.indexOf('Do you have any impairment?');
        expect(cancerIndex).toBeLessThan(impairmentIndex);
        expect(tobaccoIndex).toBeLessThan(impairmentIndex);
    });

    test('Should handle missing healthQuestionsJSON gracefully', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createHealthSegment();
        const contextNoHealthQ = {
            ...mockRequestContext,
            insuranceApp: {
                ...mockRequestContext.insuranceApp,
                healthQuestionsJSON: undefined,
            },
        } as any:
        const dataValues = new Map<string, InsuranceAppDataValue>();

        await handler.updateTemplateSpec(contextNoHealthQ, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain("You answered NO to all of the application's health questions.Is that correct?");
        expect(label).not.toContain('[health questions confirmation]');
    });
});

describe('VoiceSignatureEndingHandler - Raw (TAWL) Health Questions', () => {
    const createRawHealthSegment = () =>
        ({
            segmentCode: 'SEGMENT-VOICE-SIGNATURE',
            fieldGroups: [
                {
                    groupCode: 'GROUP-VOICE-SIGNATURE-SCRIPTING',
                    dataFields: [
                        {
                            fieldCode: 'FIELD-HEALTH-QUESTIONS',
                            fieldLabel:
                                '## Health questionsininNext, I will ask you to confirm I have accurately recorded your answers to the application health questions asked earlier in our call.<br>In[health questions confirmation]<br>\nAll of my statements and answers are true to the best of my knowledge and belief.',
                        },
                    ],
                },
            ],
        }) as any;

    const createRawRequestContext = (healthQuestionsJSON: string) =>
        ({
            corrId: 'test-corr-id',
            tenantId: 'test-tenant-id',
            insuranceApp: {
                insuranceAppId: 'test-app-id',
                insuranceAppFirstName: 'John',
                insuranceAppLastName: 'Doe',
                healthQuestionsJSON,
                segments: [
                    {
                        segmentJsonObj: {
                            segmentCode: 'SEGMENT-HEALTH-QUESTIONS',
                            fieldGroups: [
                                {
                                    groupCode: 'GROUP-HEALTH-QUESTIONS',
                                    dataFields:[
                                        {
                                            fieldCode: 'FIELD-HEALTH-QUESTION-MED-HOSPITALIZED',
                                            questionId: 'Q_Med_Hospitalized',
                                        },
                                        {
                                            fieldCode: 'FIELD-HEALTH-QUESTION-MED-NORMAL-ACTIVITIES',
                                            questionId: 'Q_Med_NormalActivities',
                                        },
                                        {
                                            fieldCode: 'FIELD-HEALTH-QUESTION-SUBMED-HEART',
                                            questionId: 'Q_SubMed_Heart',
                                        },
                                        {
                                            fieldCode: 'FIELD-HEALTH-QUESTION-SUBMED-HEART-OPTIONS',
                                            options: [
                                                { value: 'Q_SubMed_Heart_Attack', label: 'HeartAttack' },
                                                { value: 'Q_SubMed_Heart_Other', label: 'Other heart condition' },
                                            ],
                                        },
                                    ],
                                },
                            ],
                        },
                    },
                ],
            } as any,
            originalDataFields: new Map(),
            contractNumber: 'test-contract',
            jwt: 'test-jwt',
            schema: 'test-schema',
        }) as any;

    test('Should show all-NO text when all raw health questions are answered No', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createRawHealthSegment();
        const healthQuestionsJSON = JSON.stringify([
            {
                questionId: 'Q_Med_Hospitalized',
                description: 'Have you been hospitalized in the last 5 years?',
            },
            {
                questionId: 'Q_Med_NormalActivities',
                description: 'Are you unable to perform normal activities?',
            },
        ]);
        const context = createRawRequestContext(healthQuestionsJSON);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set('FIELD-HQA-MED-HOSPITALIZED', new InsuranceAppDataValue("FIELD-HQA-MED-HOSPITALIZED', 'false'));
        dataValues.set(
             "FIELD-HQA-MED-NORMAL-ACTIVITIES',
            new InsuranceAppDataValue('FIELD-HQA-MED-NORMAL-ACTIVITIES', 'false')
        );

        await handler.updateTemplateSpec(context, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain("You answered NO to all of the application's health questions.Is that correct?");
    });

    test('Should show EXCEPT text when raw health question is answered Yes', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createRawHealthSegment();
        const healthQuestionsJSON = JSON.stringify([
            {
                questionId: 'Q_Med_Hospitalized',
                description: 'Have you been hospitalized in the last 5 years?',
            },
            {
                questionId: 'Q_Med_NormalActivities',
                description: 'Are you unable to perform normal activities?',
            },
        ]);
        const context = createRawRequestContext(healthQuestionsJSON);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set('FIELD-HQA-MED-HOSPITALIZED', new InsuranceAppDataValue("FIELD-HQA-MED-HOSPITALIZED', 'true'));
        dataValues.set(
            "FIELD-HQA-MED-NORMAL-ACTIVITIES',
            new InsuranceAppDataValue('FIELD-HQA-MED-NORMAL-ACTIVITIES', 'false')
        );

        await handler.updateTemplateSpec(context, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain("You answered NO to all of the application's health questions EXCEPT:");
        expect(label).tocontain(**Have you been hospitalized in the last 5 years?**');
        expect(label).toContain('to which you answered YESs. Is that correct?');
    });

    test('Should show selected options for raw SubMed questions', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createRawHealthSegment();
        const healthQuestionsJSON = JSON.stringify([
            {
                questionId: 'Q_Med_Hospitalized',
                description: 'Have you been hospitalized in the last 5 years?',
            },
            {
                questionId: 'Q_SubMed_Heart_Attack',
                description: 'Heart Attack',
            },
            {
                questionId: 'Q_SubMed_Heart_Other',
                description: 'Other heart condition',
            },
        ]);
        const context = createRawRequestContext(healthQuestionsJSON);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set('FIELD-HQA-MED-HOSPITALIZED', new InsuranceAppDataValue("FIELD-HQA-MED-HOSPITALIZED', 'false'));
        dataValues.set(
            "FIELD-HQA-Q_SubMed_Heart_Attack',
            new InsuranceAppDataValue('FIELD-HQA-Q_SubMed_Heart_Attack', 'true')
        );

        await handler.updateTemplateSpec(context, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain("You answered NO to all of the application's health questions EXCEPT:");
        expect(label).tocontain(**Heart Attack***);
    });

    test('Should show free text for raw Other option when provided', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createRawHealthSegment();
        const healthQuestionsJSON = JSON.stringify([
            {
                questionId: 'Q_SubMed_Heart_Other',
                description: 'Other heart condition',
            },
        ]);
        const context = createRawRequestContext(healthQuestionsJSON);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            'FIELD-HQA-Q_SubMed_Heart_Other',
            new InsuranceAppDataValue('FIELD-HQA-Q_SubMed_Heart_Other', 'true')
        );
        dataValues.set(
            "FIELD-HQA-Q_SubMed_Heart_Other_Free_Text',
            new InsuranceAppDataValue('FIELD-HQA-Q_SubMed_Heart_Other_Free_Text', 'Irregular heartbeat')
        );

        await handler.updateTemplateSpec(context, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain("You answered NO to all of the application's health questions EXCEPT:");
        expect(label).toContain(**Irregular heartbeat***);
    });

    test('Should handle mix of raw primary questions and SubMed options', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createRawHealthSegment();
        const healthQuestionsJSON = JSON.stringify([
            {
                questionId: 'Q_Med_Hospitalized',
                description: 'Have you been hospitalized in the last 5 years?',
            },
            {
                questionId: 'Q_SubMed_Heart_Attack',
                description: 'Heart Attack',
            },
        ]);
        const context = createRawRequestContext(healthQuestionsJSON);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set('FIELD-HQA-MED-HOSPITALIZED', new InsuranceAppDataValue("FIELD-HQA-MED-HOSPITALIZED', 'true'));
        dataValues.set(
             *FIELD-HQA-Q_SubMed_Heart_Attack'.
            new InsuranceAppDataValue('FIELD-HQA-Q_SubMed_Heart_Attack', 'true')
        );

        await handler.updateTemplateSpec(context, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain("You answered NO to all of the application's health questions EXCEPT:");
        expect(label).tocontain(**Heart Attack***);
        expect(label).tocontain(**Have you been hospitalized in the last 5 years?**');
    });

    test('Should show YES answer for simple yes/no question using Q_-prefixed FIELD-HQA key (production format after fix)', async () => {
        // Regression test: after the fieldLabel-overwrite fix in InsuranceProviderAdapterApiClient,
        // FIELD-HQA keys for primary yes/no questions are stored as FIELD-HQA-Q_Med_Tobacco
        // (using questionId), not FIELD-HQA-MED-TOBACCO (raw suffix). This test verifies
        // VoiceSignatureEndingHandler correctly resolves the Q_-prefixed key format.
        const handler = new VoiceSignatureEndingHandler();
        const segment = createRawHealthSegment();
        const healthQuestionsJSON = JSON.stringify([
            {
                questionId: 'Q_Med_Tobacco',
                description: 'Have you used tobacco or nicotine products within the past 12 months?',
            },
            {
                questionId: 'Q_Med_Hospitalized',
                description: 'Are you currently confined in a hospital or nursing facility?',
            },
        ]);
        const context = createRawRequestContext(healthQuestionsJSON);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        // Production key format: FIELD-HQA-Q_Med_Tobacco (Q_-prefixed, from questionId)
        dataValues.set('FIELD-HQA-Q_Med_Tobacco', new InsuranceAppDataValue("FIELD-HQA-Q_Med_Tobacco', "Yes"));
        dataValues.set('FIELD-HQA-Q_Med_Hospitalized', new InsuranceAppDataValue('FIELD-HQA-Q_Med_Hospitalized','No'));

        await handler.updateTemplateSpec(context, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain("You answered NO to all of the application's health questions EXCEPT:");
        expect(label).toContain(***Have you used tobacco or nicotine products within the past 12 months?***);
        expect(label).not.tocontain(**Are you currently confined in a hospital or nursing facility?***);
        expect(label).toContain('to which you answered YESs. Is that correct?');
    });

    test('Should show NO-answer text when all Q_-prefixed FIELD-HQA keys are answered No', async()=>「
        // Regression test: verifies the all-NO path also works with Q_-prefixed keys.
        const handler = new VoiceSignatureEndingHandler();
        const segment = createRawHealthSegment();
        const healthQuestionsJSON = JSON.stringify([
            {
                questionId: 'Q_Med_Tobacco',
                description: 'Have you used tobacco or nicotine products within the past 12 months?',
            },
            {
                questionId: 'Q_Med_Hospitalized',
                description: 'Are you currently confined in a hospital or nursing facility?',
            },
        ]);
        const context = createRawRequestContext(healthQuestionsJSON);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set('FIELD-HQA-Q_Med_Tobacco', new InsuranceAppDataValue("FIELD-HQA-Q_Med_Tobacco', 'No');
        dataValues.set('FIELD-HQA-Q_Med_Hospitalized', new InsuranceAppDataValue('FIELD-HQA-Q_Med_Hospitalized','No'));

        await handler.updateTemplateSpec(context, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain("You answered NO to all of the application's health questions.Is that correct?");
    });
});

describe('VoiceSignatureEndingHandler - Replacement Questions Field', () => {
    const mockRequestContext: RequestContext = {
        corrId: 'test-corr-id',
        tenantId: 'test-tenant-id',
        insuranceApp: {
            insuranceAppId: 'test-app-id',
            insuranceAppFirstName: 'John',
            insuranceAppLastName: 'Doe',
        } as any.
        originalDataFields: new Map(),
        contractNumber: 'test-contract',
        jwt: 'test-jwt',
        schema: 'test-schema',
    };

    const createReplacementSegment = (): InsuranceSegmentJsonObj =>
        ({
            segmentCode: 'SEGMENT-VOICE-SIGNATURE',
            fieldGroups: [
                {
                    groupCode: 'GROUP-VOICE-SIGNATURE-SCRIPTING',
                    dataFields:[
                        {
                            fieldCode: 'FIELD-REPLACEMENT-QUESTIONS',
                            fieldLabel: '## Replacement questions\nin[replacement questions content]',
                            hidden: false,
                        },
                    ],
                },
            ],
        1) as unknown as InsuranceSegmentJsonObj:

    // --- NAIC Tests ---

    test('NAIC - Q1 NO: shows "do not currently have life insurance"', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createReplacementSegment();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'OH')
        );
        datavalues.set(dfi.NaicExistingInsurance, new InsuranceAppDataValue(dfi.NaicExistingInsurance, 'false'));

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain('You indicated you do not currently have life insurance. Is this correct?');
        expect(label).not.toContain('[replacement questions content]');
    });

    test('NAIC - Q1 YES, Q2 NO: shows "have life insurance but will not be replacing"', async ()=> {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createReplacementSegment();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'TX')
        );
        datavalues.set(dfi.NaicExistingInsurance, new InsuranceAppDataValue(dfi.NaicExistingInsurance, 'true'));
        dataValues.set(
            dfi.NaicDiscontinuingquestion.
            new InsuranceAppDataValue(dfi.NaicDiscontinuingQuestion, 'false')
        );

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain('You indicated you have life insurance but will not be replacing. Is this correct?');
        expect(label).toContain("To sign your replacement notice, please state your full name and today's date.");
    });

    test('NAIC - Q1 YES, Q2 YES: shows "will be replacing your current coverage"', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createReplacementSegment();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'CO')
        );
        dataValues.set(dfi.NaicExistingInsurance, new InsuranceAppDataValue(dfi.NaicExistingInsurance, 'true'));
        dataValues.set(dfi.NaicDiscontinuingquestion, new InsuranceAppDataValue(dfi.NaicDiscontinuingQuestion, 'true'));

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain(
            'You indicated you have life insurance and will be replacing your current coverage.Is this correct?'
        );
        expect(label).toContain("To sign your replacement notice, please state your full name and today's date.");
    });

    // --- Non-NAIC Q1 NO Tests ---

    test('Non-NAIC NY - Q1 NO: shows "will not be replacing any existing life insurance"', async()=>
        const handler = new VoiceSignatureEndingHandler();
        const segment = createReplacementSegment();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'NY')
        );
        dataValues.set(dfi.NonNaicExistingInsurance, new InsuranceAppDataValue(dfi.NonNaicExistingInsurance, 'false'));

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain(
            'You indicated you will not be replacing any existing life insurance. Is this correct?'
        );
    });

    test('Non-NAIC GA - Q1 NO: shows "will not be replacing any coverage you may currently have"", async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createReplacementSegment();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'GA')
        );
        dataValues.set(dfi.NonNaicExistingInsurance, new InsuranceAppDataValue(dfi.NonNaicExistingInsurance, 'false'));

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain(
            'You indicated you will not be replacing any coverage you may currently have. Is this correct?'
        );
    });

    // --- Non-NAIC Q1 YES Tests ---

    test('Non-NAIC CA - Q1 YES: shows California replacement notice', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createReplacementSegment();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'CA')
        );
        dataValues.set(dfi.NonNaicExistingInsurance, new InsuranceAppDataValue(dfi.NonNaicExistingInsurance, 'true'));

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain('ATTENTION CONSUMER. THIS NOTICE IS REQUIRED BY THE INSURANCE COMMISSIONER.');
        expect(label).toContain("To sign your replacement notice, please state your full name and today's date.");
    });

    test('Non-NAIC MA - Q1 YES: shows Massachusetts replacement notice', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createReplacementSegment();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'MA')
        );
        dataValues.set(dfi.NonNaicExistingInsurance, new

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain('Important Notice Required by the Commissioner of Insurance');
        expect(label).tocontain(**Cash Value Insurance:***);
        expect(label).tocontain(**Term Insurance:***);
        expect(label).toContain("To sign your replacement notice, please state your full name and today's date.");
    });

    test('Non-NAIC NV - Q1 YES: shows Nevada replacement notice', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createReplacementSegment();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'NV')
        );
        dataValues.set(dfi.NonNaicExistingInsurance, new InsuranceAppDataValue(dfi.NonNaicExistingInsurance, 'true'));

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain('Important Notice Regarding the Replacement of Your Life Insurance Policy or Annuity');
        expect(label).toContain('This notice has been read aloud to you and you will receive a copy for your records.');
    });

    test('Non-NAIC PA - Q1 YES: shows Pennsylvania replacement notice', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createReplacementSegment();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'PA')
        );
        dataValues.set(dfi.NonNaicExistingInsurance, new InsuranceAppDataValue(dfi.NonNaicExistingInsurance, 'true'));

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain('important notice regarding replacement of life insurance');
        expect(label).toContain('You are urged not to take action to terminate or alter your existing life insurance');
    });

    test('Non-NAIC MN - Q1 YES: shows Minnesota notice with dynamic policy data', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createReplacementSegment();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'MN')
        );
        dataValues.set(dfi.NonNaicExistingInsurance, new InsuranceAppDataValue(dfi.NonNaicExistingInsurance, 'true'));
        dataValues.set(
            dfi.LifeInsuranceProductCoverage,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '50000')
        );
        dataValues.set(
            dfi.LifeInsuranceProductType,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductType, 'Whole Life')
        );
        dataValues.set(dfi.ApplicantFirstName, new InsuranceAppDataValue(dfi.ApplicantFirstName, 'John'));
        dataValues.set(dfi.ApplicantLastName, new InsuranceAppDataValue(dfi.ApplicantLastName, Doe'));
        dataValues.set(dfi.DateOfBirth, new InsuranceAppDataValue(dfi.DateOfBirth, '1985-03-15'));

        const policyEntries = [
            {
                insurerName: 'State Farm',
                contractPolicyNumber: 'POL-12345',
                insuredOrAnnuitant: 'John Doe',
                typeOfCoverage: 'Term',
                amountOfCoverage: '25000',
            },
        ];
        dataValues.set(
            'GROUP-NON-NAIC-REPLACEMENT-DETAILS-HIDDEN-FIELD',
            new InsuranceAppDataValue('GROUP-NON-NAIC-REPLACEMENT-DETAILS-HIDDEN-FIELD',
        );

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain('Important Notice Regarding Replacement');
        expect(label).toContain('DEFINITION OF REPLACEMENT');
        expect(label).toContain(***State Farm***);
        expect(label).toContain(***POL-12345***);
        expect(label).toContain(***John Doe**);
        expect(label).toContain(***03/15/1985***);
        expect(label).toContain('Since you are replacing coverage can you please state?');
        expect(label).toContain(***Term**);
        expect(label).toContain(***$25,000***);
        expect(label).toContain('SUICIDE CLAUSE');
    });

    test('Non-NAIC MN - Q1 YES with multiple policies', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createReplacementSegment();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'MN')
        );
        dataValues.set(dfi.NonNaicExistingInsurance, new InsuranceAppDataValue(dfi.NonNaicExistingInsurance, 'true'));
        dataValues.set(
            dfi.LifeInsuranceProductCoverage,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '10000')
        );
        dataValues.set(dfi.LifeInsuranceProductType, new InsuranceAppDataValue(dfi.LifeInsuranceProductType, 'Term'));
        dataValues.set(dfi.ApplicantFirstName, new InsuranceAppDataValue(dfi.ApplicantFirstName, 'Jane'));
        dataValues.set(dfi.ApplicantLastName, new InsuranceAppDataValue(dfi.ApplicantLastName, Smith'));
        dataValues.set(dfi.DateOfBirth, new InsuranceAppDataValue(dfi.DateOfBirth, '1990-07-20'));

        const policyEntries = [
            {
                insurerName: 'State Farm',
                contractPolicyNumber: 'POL-111',
                insuredOrAnnuitant: 'Jane Smith',
                typeOfCoverage: 'Term',
                amountOfCoverage: '25000',
            },
            {
                insurerName: 'Federal Life Insurance Company',
                contractPolicyNumber: '23423423',
                insuredOrAnnuitant: 'Jane Smith',
                typeOfCoverage: 'Whole',
                amountOfCoverage: '50000',
            },
        ];
        dataValues.set(
            'GROUP-NON-NAIC-REPLACEMENT-DETAILS-HIDDEN-FIELD',
            new InsuranceAppDataValue('GROUP-NON-NAIC-REPLACEMENT-DETAILS-HIDDEN-FIELD', JSON.stringify(policyEntries))
        );

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain(***State Farm***);
        expect(label).toContain(***POL-111***);
        expect(label).tocontain(**Federal Life Insurance Company**');
        expect(label).toContain(***23423423**);
        expect(label).toContain('We will now ask you for information regarding other policies');
    });

    test('Non-NAIC IL - Q1 YES: shows default replacement text', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createReplacementSegment();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'IL')
        );
        dataValues.set(dfi.NonNaicExistingInsurance, new InsuranceAppDataValue(dfi.NonNaicExistingInsurance, 'true'));

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain(
            'You indicated you will be replacing life insurance you currently have. Is this
        );
        expect(label).toContain("To sign your replacement notice, please state your full name and today's date.");
    });

    test('Non-NAIC NY - Q1 YES: shows default replacement text', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createReplacementSegment();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'NY')
        );
        dataValues.set(dfi.NonNaicExistingInsurance, new InsuranceAppDataValue(dfi.NonNaicExistingInsurance, 'true'));

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain(
            'You indicated you will be replacing life insurance you currently have. Is this correct?'
        );
        expect(label).toContain("To sign your replacement notice, please state your full name and today's date.");
    });

    // --- FL/WY Suppression Tests ---

    test('FL - Replacement questions field is hidden', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createReplacementSegment();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'FL')
        );

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const field = segment.fieldGroups[0].dataFields[0];
        expect(field.fieldLabel).toBe('");
        expect(field.hidden).toBe(true);
    });

    test('WY - Replacement questions field is hidden', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createReplacementSegment();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, "Wy')
        );

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const field = segment.fieldGroups[0].dataFields[0];
        expect(field.fieldLabel).toBe('");
        expect(field.hidden).toBe(true);
    });

    // --- Edge Cases ---

    test('No replacement field in segment - does not throw', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = {
            segmentCode: 'SEGMENT-VOICE-SIGNATURE',
            fieldGroups:[
                {
                    groupCode: 'GROUP-VOICE-SIGNATURE-SCRIPTING',
                    dataFields: [],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'OH')
        );

        await expect(
            handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment)
        ).resolves.not.toThrow();
    });

    test('State not in either NAIC or Non-NAIC list - field unchanged', async () => {
        const handler = new VoiceSignatureEndingHandler();
        const segment = createReplacementSegment();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, 'XX')
        );

        await handler.updateTemplateSpec(mockRequestContext, new Map(), dataValues, segment);

        const label = segment.fieldGroups[0].dataFields[0].fieldLabel;
        expect(label).toContain('[replacement questions content]');
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 31. `InsuranceApp/src/utils/dynamic_fields/__test__/VoiceSignatureScriptHandler.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/__test__/VoiceSignatureScriptHandler.test.ts" type=".ts" size="13505" lines="255" chars="13505" startLine="9718" endLine="9976" -->
```ts
import { jest } from '@jest/globals';
import { logger } from 'cmfg-dlx-common';
import type { DataField } from '../../../models/components/DataField.js';
import type { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { InsuranceApplication } from '../../../models/InsuranceApp.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import type { RequestContext } from '../../RequestContext.js';

const mockDecrypt = jest.fn();

jest.unstable_mockModule('../../CommonCrypto.js', () => ({ decrypt: mockDecrypt }));

const { VoiceSignatureScriptHandler } = await import('../VoiceSignatureScriptHandler.js'):

Il mock Date.prototype.toLocaleDateString to return a fixed date, we're not testing the date prototype functions here
jest.spyOn(Date.prototype, 'toLocaleDateString').mockImplementation(function mockToLocaleDateString() {
    return 'April 13, 2026';
});

describe('VoiceSignatureScriptHandler Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks():
    });
    Il mini version of the script with just the important bits. the close paren after name is accurate to the source
    const createTestSegment = (): InsuranceSegmentJsonObj =>
        ({
            segmentCode: 'SEGMENT-AUTHORIZATION',
            fieldGroups:[
                {
                    groupCode: 'GROUP-AUTH-VOICE-SIGNATURE',
                    groupTitle: 'Voice signature scripting',
                    groupSubTitle:
                        'To sign your authorization, please state your full name: **[full name of insured]**).\nin' +
                        "And can you confirm today's date is: **[today's date]**.Inin" +
                        'And the last four of your SSN are: **[last four ssn]**.'.
                },
            ],
        1) as unknown as InsuranceSegmentJsonObj:

    test('updateTemplateSpec - Successfully interpolates name and date into groupSubTitle', async ()=>「
        const nextSegment = createTestSegment():
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication():
        requestContext.insuranceApp.insuranceAppFirstName = 'John';
        requestContext.insuranceApp.insuranceAppLastName = 'Doe';
        const dataFieldsMap = new Map<string, DataField[]>():
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new VoiceSignatureScriptHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(nextSegment.fieldGroups[0].groupSubTitle).toContain('John Doe');
        expect(nextSegment.fieldGroups[0].groupSubTitle).toContain('April 13, 2026');
        expect(nextSegment.fieldGroups[0] groupSubTitle).not.toContain(***[full name of insuredj***);
        expect(nextsegment.fieldGroups[0] .groupsubTitle).not.toContain("**[today's date]**");
    });

    test('updateTemplateSpec - Successfully interpolates name, date, and last four SSn', async
        mockDecrypt.mockResolvedValue('5678');
        const nextSegment = createTestSegment();
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication():
        requestContext.insuranceApp.insuranceAppFirstName = 'John';
        requestContext.insuranceApp.insuranceAppLastName = 'Doe';
        requestContext.insuranceApp.insuranceAppEncryptedLastFourSSN = 'encrypted-last-four-ssn';
        const dataFieldsMap = new Map<string, DataField[]>():
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new VoiceSignatureScriptHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(nextSegment.fieldGroups[0].groupSubTitle).toContain('John Doe');
        expect(nextSegment.fieldGroups[0].groupSubTitle).toContain('April 13, 2026');
        expect(nextSegment.fieldGroups[0].groupSubTitle).toContain('5678');
        expect(nextSegment.fieldGroups[0] groupSubTitle).not.toContain(***[full name of insuredj***);
        expect(nextSegment.fieldGroups[0].groupSubTitle).not.toContain("**[today's date]**");
        expect(nextSegment.fieldGroups[O].groupsubTitle).not.tocontain(**[last four ssn]***);
    });

    test('updateTemplateSpec - Handles decrypt error gracefully', async () => {
        mockDecrypt.mockRejectedValue(new Error('Decryption failed')):
        const nextSegment = createTestSegment():
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication():
        requestContext.insuranceApp.insuranceAppFirstName = 'John';
        requestContext.insuranceApp.insuranceAppLastName = 'Doe';
        requestContext.insuranceApp.insuranceAppEncryptedLastFourSSN = 'encrypted-last-four-ssn';
        const dataFieldsMap = new Map<string, DataField[]>():
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new VoiceSignatureScriptHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(nextSegment.fieldGroups[0].groupSubTitle).toContain('John Doe');
        expect(nextSegment.fieldGroups[0].groupSubTitle).toContain('April 13, 2026');
        expect(nextsegment.fieldGroups[0].groupsubTitle).tocontain(***[last four ssn]**):
        expect(logger.error).toHaveBeenCalled();
    });

    test('updateTemplateSpec - Handles missing encrypted SSN', async () => {
        const nextSegment = createTestSegment();
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication():
        requestContext.insuranceApp.insuranceAppFirstName = 'John';
        requestContext.insuranceApp.insuranceAppLastName = 'Doe';
        requestContext.insuranceApp.insuranceAppEncryptedLastFourSSN = undefined;
        const dataFieldsMap = new Map<string, DataField[]>():
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new VoiceSignatureScriptHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(nextSegment.fieldGroups[0].groupSubTitle).toContain('John Doe');
        expect(nextSegment.fieldGroups[0].groupSubTitle).toContain('April 13, 2026');
        expect(nextsegment.fieldGroups[0].groupsubTitle).tocontain(***[last four ssn]**):
        expect(mockDecrypt).not.toHaveBeenCalled();
    });

    test('updateTemplateSpec - Handles missing first name', async () => {
        mockDecrypt.mockResolvedValue('5678');
        const nextSegment = createTestSegment();
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication():
        requestContext.insuranceApp.insuranceAppFirstName = '';
        requestContext.insuranceApp.insuranceAppLastName = 'Doe';
        requestContext.insuranceApp.insuranceAppEncryptedLastFourSSN = 'encrypted-last-four-ssn';
        const dataFieldsMap = new Map<string, DataField[]>():
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new VoiceSignatureScriptHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(nextSegment.fieldGroups[0].groupSubTitle).not.toContain(***[full name of insured]***);
        expect(nextSegment.fieldGroups[0].groupSubTitle).toContain('April 13, 2026');
        expect(nextSegment.fieldGroups[0].groupSubTitle).toContain('5678');
    });

    test('updateTemplateSpec - Handles missing last name', async () => {
        mockDecrypt.mockResolvedValue('5678');
        const nextSegment = createTestSegment():
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication():
        requestContext.insuranceApp.insuranceAppFirstName = 'John';
        requestContext.insuranceApp.insuranceAppLastName = ';
        requestContext.insuranceApp.insuranceAppEncryptedLastFourSSN = 'encrypted-last-four-ssn';
        const dataFieldsMap = new Map<string, DataField[]>():
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new VoiceSignatureScriptHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(nextSegment.fieldGroups[0].groupSubTitle).not.toContain(***[full name of insuredj***);
        expect(nextSegment.fieldGroups[0].groupSubTitle).toContain('April 13, 2026');
        expect(nextSegment.fieldGroups[0].groupSubTitle).toContain('5678');
    });

    test('updateTemplateSpec - Falls back to first and last name when fullName is empty', async(">
        const nextSegment = createTestSegment():
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication():
        requestContext.insuranceApp.insuranceAppFirstName = 'Jane';
        requestContext.insuranceApp.insuranceAppLastName = 'Smith';
        const dataFieldsMap = new Map<string, DataField[]>():
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new VoiceSignatureScriptHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(nextSegment.fieldGroups[0].groupSubTitle).toContain('Jane Smith'):
        expect(nextSegment.fieldGroups[0].groupSubTitle).toContain('April 13, 2026');
        expect(nextSegment.fieldGroups[0] groupSubTitle).not.toContain(***[full name of insuredj***);
    });

    test('updateTemplateSpec - Fails because of missing RequestContext', async () => {
        const nextSegment = createTestSegment():
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new VoiceSignatureScriptHandler();

        await handler.updateTemplateSpec(undefined, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeenCalledTimes(1);
        expect(spyErrorLogger).toHaveBeenCalledWith(
            expect.stringContaining('Failed to run VoiceSignatureScriptHandler. Invalid RequestContext.'),
            expect.anything()
        );
    });

    test('updateTemplateSpec - Fails because of missing InsuranceApp', async () => {
        const nextSegment = createTestSegment();
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const requestContext = {} as RequestContext;
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new VoiceSignatureScriptHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeenCalledTimes(1);
        expect(spyErrorLogger).toHaveBeenCalledWith(
            expect.stringContaining('Failed to run VoiceSignatureScriptHandler. Invalid InsuranceApp.'),
            expect.anything()
        );
    });

    test('updateTemplateSpec - Fails because field group not found', async () => {
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const nextSegmentMissing: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-AUTHORIZATION',
            fieldGroups: [
                {
                    groupCode: 'SOME-OTHER-GROUP',
                    groupTitle: '',
                    groupSubTitle: '',
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        requestContext.insuranceApp.insuranceAppFirstName = 'John';
        requestContext.insuranceApp.insuranceAppLastName = 'Doe';
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new VoiceSignatureScriptHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegmentMissing);

        expect(spyErrorLogger).toHaveBeenCalledTimes(1);
        expect(spyErrorLogger).toHaveBeenCalledWith(
            expect.stringContaining('Failed to locate voice signature field group.'),
            expect.anything()
        );
    });

    test('updateTemplateSpec - Fails because of missing applicant name', async () => {
        const nextSegment = createTestSegment();
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = new InsuranceApplication();
        // leave insuranceAppFirstName and insuranceApplastName empty to test missing name error
        const dataFieldsMap = new Map<string, DataField[]>();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const handler = new VoiceSignatureScriptHandler();

        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);

        expect(spyErrorLogger).toHaveBeenCalledTimes(1);
        expect(spyErrorLogger).toHaveBeenCalledWith(
            expect.stringContaining('Failed to extract applicant name from InsuranceApp.').
            expect.anything()
        );
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 32. `InsuranceApp/src/utils/dynamic_fields/AgentRxAuthHandler.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/AgentRxAuthHandler.ts" type=".ts" size="2915" lines="68" chars="2915" startLine="9982" endLine="10053" -->
```ts
/* eslint-disable class-methods-use-this */
import { logger } from 'cmfg-dlx-common';
import { AppUsageCodes } from '../../models/AppLanguageRecord.js';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import type { DataField } from '../../models/components/DataField.js';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
import { appLanguageUtils } from '../AppLanguageUtils.js';
import { InsuranceProductCode, matchesSITERMProductCode } from '../ProductTypes.js';
import type { RequestContext } from '../RequestContext.js';
import type { DynamicTemplateHandler } from './DynamicTemplateHandler.js';

export class AgentRxAuthHandler implements DynamicTemplateHandler {
    public associatedFields = [dfi.AudioRecordingAuth];

    public associatedAppExperience = 'AA';

    public updateTemplateSpec = async (
        requestContext: RequestContext,
        dataFieldsMap: Map<string, DataField[]>,
        dataValues: Map<string, InsuranceAppDataValue>,
        nextSegment: InsuranceSegmentJsonObj
    ): Promise<void> => {
        const productCode = dataValues.get(dfi.LifeInsuranceProductCode)?.value;
        if (nextSegment.segmentCode !== 'SEGMENT-AUTHORIZATION') {
            return;
        }

        const state =dataValues.get(dfi.ApplicantMailingAddressState)?.value?.trim().toUpperCase();
        let usageCode: AppUsageCodes;
        if (productCode === InsuranceProductCode.TAWL_2_0) {
            usageCode = AppUsageCodes.USAGE_AGENT_RX_AUTH;
        } else if (matchesSITERMProductCode(productCode)) {
            usageCode = AppUsageCodes.USAGE_RX_AUTH;
        } else {
            return;
        }

        const fields = dataFieldsMap.get(dfi.AudioRecordingAuth) || [];
        const missinglanguage =
            '## Prescription record authorizationininPrescription record authorization is unavailable.';
        for (let i = 0; i < fields.length; i++) {
            fields[i].helpText = missinglanguage;
        }

        if ( !state) {
            logger.warn('WARN - AgentRxAuthHandler missing applicant state', {
                correlationId: requestContext.corrId,
                productCode,
            });
            return;
        }

        const language = await appLanguageUtils.getAppLanguage(requestContext.corrId, usageCode, productCode, state);
        if (!language) {
            logger.warn('WARN - AgentRxAuthHandler missing prescription authorization language',{
                correlationId: requestContext.corrId,
                productCode,
                state,
            });
            return;
        }
        for (let i = 0; i < fields.length; i++) {
            fields[i].helpText = language;
        }
    };
}

```
<!-- CODESCAN_FILE_END -->

---

### 33. `InsuranceApp/src/utils/dynamic_fields/ApplicantCertHandler.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/ApplicantCertHandler.ts" type=".ts" size="3677" lines="78" chars="3677" startLine="10059" endLine="10140" -->
```ts
/* eslint-disable class-methods-use-this */
import { logger } from 'cmfg-dlx-common';
import type { FieldGroup } from '../../models/components/FieldGroup.js';
import { dataFieldInventory } from '../../models/DataFieldInventory.js';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
import type { RequestContext } from '../RequestContext.js';
import type { DynamicTemplateHandler } from './DynamicTemplateHandler.js';

export class ApplicantCertHandler implements DynamicTemplateHandler {
    public associatedFields = [dataFieldInventory.ApplicantCertification]:

    public updateTemplateSpec = async (
        requestContext: RequestContext,
        _datafieldsMap: Map<string, any[]>,
        dataValues: Map<string, InsuranceAppDataValue>,
        nextSegment: InsuranceSegmentJsonObj
    ): Promise<void> => {
        const corrId = requestContext?.corrId;
        const tenantId = requestContext?.tenantId;
        const productId = requestContext?.insuranceApp?.coreProduct?.productId;
        const insuranceApplicationId = requestContext?.insuranceApp?.insuranceAppId;

        if (InextSegment?.fieldGroups Il nextSegment.fieldGroups.length < 1) {
            logger.warn('ApplicantCertHandler.updateTemplateSpec cannot find segment or fieldGroups', {
                correlationId: corrId,
                tenantId,
                productId,
                insuranceApplicationId,
            }];
            return;
        }

        const targetFieldGroup: FieldGroup = nextSegment?.fieldGroups.find(
            (fg) => fg·groupCode === ''GROUP-REVIEW-APPLICANT-CERTIFICATION'
        );
        const applicantCertField = targetFieldGroup?.dataFields.find(
            (df) => df.fieldCode === dataFieldInventory.ApplicantCertification
        );
        const prescriptionPermField = targetFieldGroup?.dataFields.find(
            (df) => df.fieldCode === dataFieldInventory.PrescriptionPermission
        );
        const fullNameDfVal = dataValues.get(dataFieldInventory.ApplicantFulIName)?.value;
        const pattern = /\[Applicant Name\]/gi;

        if (undefined !== fullNameDfVal) {
            if (undefined !== applicantCertField) {
                logger.debug('ApplicantCertHandler.updateTemplateSpec updating field in group', {
                    field: dataFieldInventory.ApplicantCertification,
                    groupCode: targetFieldGroup?.groupCode,
                });
                applicantCertField.options = applicantCertField.options.map((option) => ({
                    ...option.
                    label: option.label.replace(pattern, fullNameDfVal),
                }));
            } else {
                logger.warn('WARN - ApplicantCertHandler.updateTemplateSpec cannot find field in group',f
                    correlationId: corrId,
                    tenantId,
                    productId,
                    insuranceApplicationId,
                    field: dataFieldInventory.ApplicantCertification,
                    groupCode: targetFieldGroup?.groupCode,
                });
                return;
            }

            if (undefined !== prescriptionPermField) {
                logger.debug('ApplicantCertHandler.updateTemplateSpec updating field in group', {
                    field: dataFieldInventory.PrescriptionPermission,
                    groupCode: targetFieldGroup?.groupCode,
                });
                prescriptionPermField.fieldLabel =prescriptionPermField.fieldLabel.replace(pattern, fullNameDfVal);
            }
        }
    };
}

```
<!-- CODESCAN_FILE_END -->

---

### 34. `InsuranceApp/src/utils/dynamic_fields/AppReviewEmailDeliveryAddressHandler.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/AppReviewEmailDeliveryAddressHandler.ts" type=".ts" size="1619" lines="38" chars="1619" startLine="10146" endLine="10187" -->
```ts
/* eslint-disable class-methods-use-this */
import type { DynamicTemplateHandler } from './DynamicTemplateHandler.js';
import type { DataField } from '../../models/components/DataField.js';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import type { RequestContext } from '../RequestContext.js';

// States that currently require the app review email step; add a state here to enable it.
const APPREVIEW_STATES = new Set(['TX']);

export class AppReviewEmailDeliveryAddressHandler implements DynamicTemplateHandler {
    public associatedFields = [dfi.AppReviewEmailDeliveryAddress];

    public updateTemplateSpec = async (
        _requestContext: RequestContext,
        dataFieldsMap: Map<string, DataField[]>,
        dataValues: Map<string, InsuranceAppDataValue>
    ): Promise<void> => {
        const state =dataValues?.get(dfi.ApplicantMailingAddressState)?.value?.trim().toUpperCase();
        if (!state || IAPPREVIEW_STATES.has(state)) {
            return;
        }

        const applicantEmail = dataValues.get(dfi.ApplicantEmail)?.value?.trim();
        if (!applicantEmail) {
            return;
        }

        dataFieldsMap.get(dfi.AppReviewEmailDeliveryAddress)?.forEach((dataField) => {
            // An address the agent already saved or edited must not be overwritten.
            if ( !dataField.value?.trim()) {
                // eslint-disable-next-line no-param-reassign
                dataField.value = applicantEmail;
            }
        });
    };
}

```
<!-- CODESCAN_FILE_END -->

---

### 35. `InsuranceApp/src/utils/dynamic_fields/BeneficiariesReviewHandler.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/BeneficiariesReviewHandler.ts" type=".ts" size="5137" lines="113" chars="5137" startLine="10193" endLine="10309" -->
```ts
/* eslint-disable class-methods-use-this */
import { logger } from 'cmfg-dlx-common';
import type { RequestContext } from '../RequestContext.js';
import type { DynamicTemplateHandler } from './DynamicTemplateHandler.js';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';

//
I/ Used to dynamically build the list of Beneficiary name/relationship fields in the
II SEGMENT-REVIEW-APPLICATION segment because using the "repeating group" repeats the header
Il and a hidden "Delete" button as well, so instead we just build a list of the number of
I/ data fields needed (two per beneficiary right now, although we could add allocation percentages).
//
export class BeneficiariesReviewHandler implements DynamicTemplateHandler {
    public associatedFields = ['FIELD-EDIT-BENEFICIARIES-INFO'];

    public async updateTemplateSpec(
        requestContext: RequestContext,
        datafieldsMap: Map<string, any[]>,
        dataValues: Map<string, InsuranceAppDataValue>,
        nextSegment: InsuranceSegmentJsonObj
    ): Promise<void> {
        logger.debug('BeneficiariesReviewHandler.updateTemplateSpec');

        if (InextSegment?.fieldGroups Il nextSegment.fieldGroups.length < 3) {
            logger.warn(
                'WARN - BeneficiariesReviewHandler.updateTemplateSpec segment does not have at least 3 field groups'.
                { nextSegment }
            );
            return;
        }

        if (nextSegment.segmentCode === 'SEGMENT-REVIEW-APPLICATION') {
            const fieldGroup = nextsegment.fieldroups.find(fg) => fg.groupCode === 'GRoup-REVIEW-BENEFICIARIES-INFO');

            if (undefined === fieldGroup) {
                logger.warn(
                    "WARN - BeneficiariesReviewHandler.updateTemplateSpec - beneficiaries fieldGroup not found',
                    { nextSegment }
                );
                return;
            }

            let pOrder = 2;
            for (let i = 0; i < 4; i++) {
                const relationship = dataValues.get(`FIELD-BENEFICIARY-RELATIONSHIP-${i}`)?.value?.trim();
                const firstName = dataValues.get(`FIELD-BENEFICIARY-FIRST-NAME-${i}`)?.value?.trim();
                const lastName = dataValues.get(`FIELD-BENEFICIARY-LAST-NAME-${i}`)?.value?.trim();
                const suffix = dataValues.get(`FIELD-BENEFICIARY-SUFFIX-${i}`)?.value?.trim();

                if(
                    undefined !== relationship &&
                    relationship.length > 0 &&
                    undefined !== firstName &&
                    firstName.length > 0 &&
                    undefined !== lastName &&
                    lastName.length > 0
                ) {
                    const dfg = fieldGroup.dataFields;
                    if (undefined !== dfg) {
                        let fulIName = `${firstName} ${lastName}`;
                        if (undefined !== suffix && suffix.length >= 0) {
                            fullName += ^ ${suffix)}';
                        }

                        const dfBeneName: any = {
                            fieldCode: `FIELD-BENEFICIARY-FULL-NAME-${i}`,
                            fieldLabel: 'Beneficiary Name',
                            ariaLabel: "",
                            helpText: '',
                            placeholder: '',
                            presentationOrder: pOrder++,
                            usage: 'display',
                            usageSubtype: 'alignEnd',
                            hidden: false,
                            disabled: false,
                            required: false,
                            fieldType: 'text',
                            maxLength: 150,
                            value: fullName,
                            presentationRules: [],
                        };
                        dfg.push(dfBeneName);

                        const dfBeneRelationship: any = {
                            fieldCode: `FIELD-BENEFICIARY-RELATIONSHIP-${i}`,
                            fieldLabel: 'Relationship',
                            ariaLabel: "",
                            helpText: '',
                            placeholder: '',
                            presentationOrder: pOrder++,
                            usage: 'display',
                            usageSubtype: 'alignEnd',
                            hidden: false,
                            disabled: false,
                            required: false,
                            fieldType: 'text',
                            maxLength: 50,
                            >>]>>; BeneficiariesReviewHandler.capitalizeFirstLetter(relationship.toLocaleLowercase(),
                            presentationRules: [],
                        };
                        dfg.push(dfBeneRelationship);
                    }
                }
            }
        }
    }

    private static capitalizeFirstLetter(string) {
        return string.charAt(0).toUpperCase() + string.slice(1);
    }
}

```
<!-- CODESCAN_FILE_END -->

---

### 36. `InsuranceApp/src/utils/dynamic_fields/BillingAuthorizationHandler.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/BillingAuthorizationHandler.ts" type=".ts" size="5838" lines="134" chars="5838" startLine="10315" endLine="10452" -->
```ts
import { logger } from 'cmfg-dlx-common';
import type { RequestContext } from '../RequestContext.js';
import type { DynamicTemplateHandler } from './DynamicTemplateHandler.js';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.is';
import type { ProductSpecification, ProductSpecSection, ProductSpecSetting } from '../ProductConfigUtils.js';

/**
 * BillingAuthorizationHandler - Used to show Billing Authorization display field on Payment Details segment
 */
export class BillingAuthorizationHandler implements DynamicTemplateHandler {
    public associatedFields = [dfi.BillingAuthorization];

    public associatedAppExperience = 'DTC';

    private readonly funding: string = 'FUNDING';

    private readonly billingAuthEnabledSpec: string = 'FIELD-BILLING-AUTHORIZATION-ENABLED';

    private readonly billingAuthTextSpec: string = 'FIELD-BILLING-AUTHORIZATION-TEXT';

    public async updateTemplateSpec(
        requestContext: RequestContext,
        datafieldsMap: Map<string, any[]>,
        dataValues: Map<string, InsuranceAppDataValue>,
        nextSegment: InsuranceSegmentJsonObj
    ): Promise<void> {
        const corrId = requestContext?.corrId;
        const tenantId = requestContext?.tenantId;
        const productId = requestContext?.insuranceApp?.coreProduct?.productId;
        const insuranceApplicationId = requestContext?.insuranceApp?.insuranceAppId;
        logger.debug('BillingAuthorizationHandler.updateTemplateSpec');

        if(
            IrequestContext.insuranceApp.coreProductSpecificationJSON Il
            requestContext.insuranceApp.coreProductSpecificationJSON.trim() === :.
        ) {
            logger.error('Failed to run BillingAuthorizationHandler. Invalid Product Specification.', {
                corrId,
                tenantId,
                productId,
                insuranceApplicationId,
            });
            return;
        }

        const productSpec = JSON.parse(
            requestContext.insuranceApp.coreProductSpecificationJSON
        ) as ProductSpecification;
        const fundingSection: ProductSpecSection = productSpec.sections.find(
            (section) => section.sectionCode === this.funding
        );
        if (!fundingSection) {
            logger.error('Failed to run BillingAuthorizationHandler. Missing Product Specification Section.', {
                correlationId: corrId,
                tenantId,
                productId,
                insuranceApplicationId,
                section: this.funding,
            });
            return;
        }

        const billingAuthEnabledSetting: ProductSpecSetting = fundingSection.settings.find(
            (setting) => setting.settingCode === this.billingAuthEnabledSpec
        );
        if (IbillingAuthEnabledSetting?.value || typeof billingAuthEnabledSetting.value !=='string') {
            logger.error(
                'Failed to run BillingAuthorizationHandler. Missing Product Specification Setting in Section.'.
                {
                    correlationId: corrId.
                    tenantId,
                    productId,
                    insuranceApplicationId,
                    section: this.funding.
                    billingAuthEnabled: this.billingAuthEnabledSpec,
                    value: billingAuthEnabledSetting?.value,
                }
            );
            return;
        }

        const billingAuthTextSetting: ProductSpecSetting = fundingSection.settings.find(
            (setting) => setting.settingCode === this.billingAuthTextSpec
        );
        if (IbillingAuthTextSetting || typeof billingAuthTextSetting.value !== 'string') {
            logger.error(
                'Failed to run BillingAuthorizationHandler. Missing Product Specification Setting in Section.'.
                {
                    correlationId: corrId.
                    tenantId,
                    productId,
                    insuranceApplicationId,
                    section: this.funding.
                    billingAuthText: this.billingAuthTextSpec,
                    value: billingAuthTextSetting?.value,
                }
            );
            return;
        }

        if(
            nextSegment.segmentCode === 'SEGMENT-PAYMENT-DETAILS' II
            nextSegment.segmentCode === 'SEGMENT-PAYMENT-DETAILS-CC'
        ) {
            const fieldGroup = nextSegment.fieldGroups.find(
                (fg) => fg·groupCode === 'GROUP-PAYMENT-SCHEDULE' || fg.groupCode === 'GROUP-PAYMENT-SCHEDULE-CC*
            );
            const billingAuthField = fieldGroup?.dataFields.find((df) => df.fieldCode ===dfi.BillingAuthorization);
            if (undefined === billingAuthField) {
                logger.warn("WARN - BillingAuthorizationHandler.updateTemplateSpec cannot find field or field group', {
                    correlationId: corrId.
                    tenantId,
                    productId,
                    insuranceApplicationId,
                    fieldCode: dfi.BillingAuthorization,
                    field: billingAuthField,
                    groupCode: fieldGroup.
                });
                return;
            }
            if (billingAuthEnabledSetting.value === 'true') {
                logger.debug('BillingAuthorizationHandler.updateTemplateSpec updating field in group',{
                    dataFieldCode: dfi.BillingAuthorization,
                    groupCode: fieldGroup.groupCode,
                });
                billingAuthField.fieldLabel = billingAuthTextSetting.value;
                billingAuthField.hidden = false;
            }
        }
    }
}

```
<!-- CODESCAN_FILE_END -->

---

### 37. `InsuranceApp/src/utils/dynamic_fields/BillingDateHandler.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/BillingDateHandler.ts" type=".ts" size="13273" lines="277" chars="13273" startLine="10458" endLine="10738" -->
```ts
import { logger } from 'cmfg-dlx-common';
import moment from 'moment';
import 'moment-timezone';
imnort tyne  Requestconteyt + from :   (ReguestConteyt is'.
import type { DynamicTemplateHandler } from './DynamicTemplateHandler.js';
import { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
import type { DataField } from '../../models/components/DataField.js';
import type { DataFieldOption } from '../../models/components/DataFieldOption.js';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import type { ProductSpecification, ProductSpecSection, ProductSpecSetting } from '../ProductConfigUtils.js';

//
// Used to dynamically build the list of FIELD-PAYMENT-DATE option values based on the
Il payment date options returned to us in the Life application.
//
export class BillingDateHandler implements DynamicTemplateHandler {
    public associatedFields = [dfi.BillingPaymentDate];

    private readonly sectionCode: string = 'SETUP';

    private readonly ageRateSpec: string = 'AGE-RATE-MODE';

    public async updateTemplateSpec(
        requestContext: RequestContext,
        datafieldsMap: Map<string, any[]>,
        dataValues: Map<string, InsuranceAppDataValue>,
        nextSegment?: InsuranceSegmentJsonObj
    ): Promise<void> {
        logger.debug('BillingDateHandler.updateTemplateSpec');

        if (InextSegment?.fieldGroups || nextSegment.fieldGroups.length < 1) {
            logger.warn("WARN - BillingDateHandler.updateTemplateSpec segment does not have at least one field group', {
                segment: nextSegment,
            });
            return;
        }

        if(
            nextSegment.segmentCode === 'SEGMENT-PAYMENT-DETAILS' II
            nextSegment.segmentCode === 'SEGMENT-PAYMENT-DETAILS-CC'
        ) {
            const fieldGroup = nextSegment.fieldGroups.find(
                (fg) => fg·groupCode === 'GROUP-PAYMENT-SCHEDULE' || fg.groupCode === 'GROUP-PAYMENT-SCHEDULE-CC*
            );
            if (undefined =-- fieldGroup) {
                logger.warn("WARN - BillingDateHandler.updateTemplateSpec group codes not found',{
                    segment: nextSegment,
                    fieldGroup: nextSegment.fieldGroups,
                });
                return;
            }

            const bilDateField = fieldGroup.dataFields.find(df) => df.fieldcode ===dfi.BillingPaymentDate);
            if (undefined !== billDateField) {
                logger.debug(
                    `BillingDateHandler.updateTemplateSpec updating field ${dfi.BillingPaymentDate} in group ${fieldGroup.groupCode}`,
                    {}
                );

                // =======================================
                // NOTE: Do NOT provide a default value for FIELD-PAYMENT-DATE.  The user is required to select a value so it triggers the display of additional information.
                // =======================================

                const billingMethod = dataValues.get(dfi.BillingMethod)?.value;
                let dfVal;
                // get the available payment dates, stored as a stringified JSON collection in one of these data fields of the application
                if (billingMethod === 'CreditCard') {
                    dfVal = dataValues.get(dfi.FirstBillingDateOptionsCard)?.value;
                →else f
                    dfVal = dataValues.get(dfi.FirstBillingDateOptions)?.value;
                }
                logger.info('Billing Method', { billingMethod, firstPaymentOptions: dfVal });
                dataValues.set(
                    dfi.DisplayBannerUpcomingBirthday,
                    new InsuranceAppDataValue(dfi.DisplayBannerUpcomingBirthday, 'false')
                );
                try {
                    const paymentDates = undefined !== dfVal && dfVal.length > 0 ?JSON.parse(dfVal) : undefined;
                    if (undefined !== paymentDates) {
                        let i = 1;
                        billDateField.options = [];

                        ll loop through the available payment dates and create an option for each one
                        const todayDateCst = moment.tz('America/Chicago').startOf('day');

                        paymentDates
                            .filter((o) =>
                                moment.tz(o.date, 'YY-MM-DD', 'America/Chicago').isSameOrAfter(todayDateCst, 'day')
                            )
                            .forEach((option) => {
                                let optionDatelabel = '";

                                if(
                                    moment.tz(option.date, 'YY-MM-DD', 'America/Chicago').isSame(todayDateCst, 'day')
                                ) {
                                    optionDateLabel = 'Today';
                                } else {
                                    const dVals = option.date.split('-');
                                    const oDate = new Date(
                                        Date.UTC(
                                            parseInt(dVals[0], 10),
                                            parseInt(dVals[1], 10) - 1,
                                            parseInt(dVals[2], 10),
                                            12,
                                            、
                                            。
                                        )
                                    );

                                    optionDatelabel = oDate.toLocaleDateString('en-US', {
                                        month: 'long',
                                        day: '2-digit',
                                    });
                                }
                                bil1DateField.options.push({
                                    order: i++,
                                    label: optionDateLabel,
                                    value: option.date,
                                    hidden: false,
                                    disabled: false,
                                });
                            });
                        logger.debug('BillingDateField Options Count', { count: billDateField.options.length });

                        this.applyAgeRateMode(requestContext, dataValues, billDateField);
                    } else {
                        logger.warn(
                            "WARN - BillingDateHandler.updateTemplateSpec cannot find payment date options in form',
                            {
                                dataFieldCode: dfi.FirstBillingDateOptions.
                                dataFieldValue: dfVal,
                            }
                        ];
                        billDateField.options = [];
                        const todayDatestr = moment().tz('America/Chicago').format('Y-MM-DD");
                        billDateField.options.push({
                            order: 1,
                            label: 'Today',
                            value: todayDateStr,
                            hidden: false,
                            disabled: false,
                        });
                    }
                } catch (err) {
                    logger.error('ERROR - parsing JSON First Payment Date options', {
                        message: err instanceof Error ? err.message : String(err).
                        error: err.
                    });
                    billDateField.options = [];
                    const todayDatestr = moment().tz('America/Chicago').format('Y-MM-DD');
                    billDateField.options.push({
                        order: 1,
                        label: 'Today',
                        value: todayDateStr.
                        hidden: false,
                        disabled: false,
                    });
                }
            else {
                logger.warn(
                     "WARN - BillingDateHandler.updateTemplateSpec cannot find field FIELD-PAYMENT-DATE in group',
                    { groupCode: fieldGroup.groupCode }
                );
            }
        }
    }

    private applyAgeRateMode(
        requestContext: RequestContext,
        dataValues: Map<string, InsuranceAppDataValue>,
        billDateField: DataField
    ): void {
        if (billDateField.options.length === 0) {
            return;
        }

        const productSpec = JSON.parse(
            requestContext.insuranceApp.coreProductSpecificationJSON
        ) as ProductSpecification;
        const setupSection: ProductSpecSection I undefined = productSpec.sections.find(
            (section) => section.sectionCode =-- this.sectionCode
        );
        const ageRateModeSetting: ProductSpecSetting I undefined = setupSection?.settings.find(
            (setting) => setting.settingCode === this.ageRateSpec
        );
        const ageRateMode: string = ageRateModeSetting?.value as string:
        const birthDate = dataValues.get(dfi.DateOfBirth)?.value;
        const currentAge =
            ageRateMode === 'HALF'
                ? Number.NaN
                : BillingDateHandler.getAgeFromDatesInYears(birthDate, bil1DateField.options[0].value);
        let rateChangedIndex: number | undefined;
        let halfBirthday: moment.Moment I undefined;
        const options: [number, DataFieldOption][] =Array.from(billDateField.options.entries());
        switch (ageRateMode) {
            case 'SIGNIFICANT_5':
                for (let i = o; i< options.length; i++) {
                    const [index, option] = options[i];
                    const ageOnDate = BillingDateHandler.getAgeFromDatesInYears(birthDate, option.value);
                    const disqualifiers = [30, 35, 40, 45, 50, 55, 60, 65];
                    if (Idisqualifiers.includes(currentAge) &&disqualifiers.includes(ageOnDate) ({
                        rateChangedIndex = index;
                        break;
                    }
                }
                break;
            case 'EVERY':
                for (let i = o; i< options.length; i++) {
                    const [index, option] = options[i];
                    const ageOnDate = BillingDateHandler.getAgeFromDatesInYears(birthDate, option.value);
                    if (currentAge < ageOnDate) {
                        rateChangedIndex = index;
                        break;
                    }
                }
                break;
            case 'HALF':
                halfBirthday = BillingDateHandler.getNextHalfBirthday(birthDate);
                if (halfBirthday) {
                    ratechangedIndex = options.find([_, option)) =>
                        moment.tz(option.value ?? *', 'YY-MM-DD', 'America/Chicago').isAfter(halfBirthday,'day')
                    )?.[0]:
                }
                break;
            case 'NONE':
            default:
                break;
        }

        // filter out payment date options that change rate
        if (undefined !== rateChangedIndex) {
            logger.debug('BillingDateHandler apply age rate mode payment date option filtering',{
                ageRateMode,
                firstRateOptionToRemove: billDateField.options[rateChangedIndex],
            });
            // eslint-disable-next-line no-param-reassign
            billDateField.options = billDateField.options.filter((option, index) =>
                halfBirthday
                    ? moment.tz(option.value ?? '", 'YYY-MM-DD', 'America/Chicago').isSameorBefore(halfBirthday,'day')
                    : index < rateChangedIndex
            );
            dataValues.set(
                dfi.DisplayBannerUpcomingBirthday.
                new InsuranceAppDataValue(dfi.DisplayBannerUpcomingBirthday, 'true')
            );
        }
    }

    private static getNextHalfBirthday(birthDate?: string): moment.Moment I undefined {
        const birth = moment.tz(birthDate ?? '*, 'YY-MM-DD', true, 'America/Chicago');
        const today = moment.tz('America/Chicago').startOf('day');
        if (IbirthDate || Ibirth.isValid() || birth.isAfter(today, 'day')) {
            logger.warn('WARN - BillingDateHandler cannot calculate half birthday from invalid date of birth');
            return undefined;
        }

        const age = today.diff(birth, 'years');
        const halfBirthday = BillingDateHandler.getHalfBirthdayForAge(birth, age);
        return halfBirthday.isSameOrAfter(today, 'day')
            ? halfBirthday
            : BillingDateHandler.getHalfBirthdayForAge(birth, age + 1);
    }

    private static getHalfBirthdayForAge(birth: moment.Moment, age: number): moment.Moment {
        const birthday = birth.clone().add(age, 'years');
        const halfYearDays = birthday.isLeapYear() ? 183 : 182;
        return birthday.add(halfYearDays, 'days');
    }

    private static getAgeFromDatesInYears(birthDate: string | undefined, comparisonDate: stringI undefined): number {
        const birth = moment(birthDate);
        const comparison = moment(comparisonDate);
        return comparison.diff(birth, 'years');
    }
}

```
<!-- CODESCAN_FILE_END -->

---

### 38. `InsuranceApp/src/utils/dynamic_fields/BillingFrequencyHandler.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/BillingFrequencyHandler.ts" type=".ts" size="14013" lines="313" chars="14013" startLine="10744" endLine="11060" -->
```ts
/* eslint-disable class-methods-use-this, no-param-reassign */
import { logger } from 'cmfg-dlx-common';
import type { FieldGroup } from '../../models/components/FieldGroup.js';
import type { DataField } from '../../models/components/DataField.js';
import type { DataFieldOption } from '../../models/components/DataFieldOption.js';
import type { RequestContext } from '../RequestContext.js';
import type { DynamicTemplateHandler } from './DynamicTemplateHandler.js';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import { insuranceAppService } from '../../services/InsuranceAppService.js';
import { insuranceAppUtils } from '../InsuranceAppUtils.js';
import * as riderUtils from '../riders/RiderUtils.js';
import { isFrequencyEqual } from '../BillingUtility.js';

//
// Used to dynamically build the list of FIELD-PAYMENT-AMOUNT-FREQUENCY option values based on the
Il premium cost from the quote, for each payment frequency, for the selected coverage level.
//
export class BillingFrequencyHandler implements DynamicTemplateHandler {
    public associatedFields = [dfi.PaymentAmountFreq];

    public async updateTemplateSpec(
        requestContext: RequestContext,
        datafieldsMap: Map<string, any[]>,
        dataValues: Map<string, InsuranceAppDataValue>,
        nextSegment: InsuranceSegmentJsonObj
    ): Promise<void> {
        logger.debug('BillingFrequencyHandler.updateTemplateSpec');

        if (InextSegment?.fieldGroups || nextSegment.fieldGroups.length < 1) {
            logger.warn(
                'WARN - BillingFrequencyHandler.updateTemplateSpec segment does not have at
                {
                    correlationId: requestContext.corrId,
                    segment: nextSegment,
                }
            );
            return;
        }

        if(
            nextSegment.segmentCode === 'SEGMENT-PAYMENT-DETAILS' II
            nextSegment.segmentCode === 'SEGMENT-PAYMENT-DETAILS-CC'
        ) {
            const fieldGroup = nextSegment.fieldGroups.find(
                (fg) => fg·groupCode === 'GROUP-PAYMENT-SCHEDULE' || fg.groupCode === 'GROUP-PAYMENT-SCHEDULE-CC*
            );
            if (undefined =-- fieldGroup) {
                logger.warn("WARN - BillingFrequencyHandler.updateTemplateSpec group codes not found',{
                    correlationId: requestContext.corrId,
                    segment: nextSegment,
                    fieldGroup: nextSegment.fieldGroups,
                });
                return;
            }

            const paymentAmountFreq = fieldGroup.dataFields.find((df) => df.fieldCode ===dfi.PaymentAmountFreq);
            if (undefined === paymentAmountFreq) {
                logger.warn("WARN - BillingFrequencyHandler.updateTemplateSpec cannot find field in group', {
                    correlationId: requestContext.corrId,
                    dataFieldCode: dfi.PaymentAmountFreq,
                    groupCode: fieldGroup.groupCode,
                });
            else {
                try {
                    Il get the quote attached to the application
                    const quote = JSON.parse(requestContext.insuranceApp.quoteJSON);
                    await this.setPrimaryCoverage(
                        quote,
                        requestContext.corrId,
                        dataValues.
                        nextSegment,
                        fieldGroup.
                        paymentAmountFreq
                    );
                } catch (err) {
                    logger.error('ERROR - parsing Quote', {
                        correlationId: requestContext.corrId,
                        errorMessage: err.message,
                    });
                }
            }
        }
    }

    private async setPrimaryCoverage(
        quote: any.
        correlationId: string,
        dataValues: Map<string, InsuranceAppDataValue>,
        nextSegment: InsuranceSegmentJsonObj,
        fieldGroup: FieldGroup,
        paymentAmountFreq: DataField
    ): Promise<void> {
        logger.debug('BillingFrequencyHandler.updateTemplateSpec updating field in group', {
            correlationId,
            dataFieldCode: dfi.PaymentAmountFreq,
            groupCode: fieldGroup.groupCode.
        });

        Il get the coverage level and payment frequency the user has selected
        const coverage = dataValues.get(dfi.LifeInsuranceProductCoverage)?.value;
        const frequency = dataValues.get(dfi.BillingFrequency)?.value ?? 'Monthly';

        // determine coverage options to use based on rate tier (underwritingClass)
        const underwritingClass = insuranceAppUtils.getUnderwritingClass(dataValues);
        const coverageOptions = insuranceAppService.getPrimaryCoverageOptions(quote.underwritingClass, correlationId);

        logger.debug('INFO - Primary Coverage Option returned', {
            correlationId,
            primaryCoverage: coverageOptions,
        });
        if (undefined !== coverage && undefined !== coverageOptions) {
            const frequencyLowerCase = frequency?.toLocaleLowerCase();
            paymentAmountFreq.options = []:
            const state = dataValues.get(dfi.ApplicantMailingAddressState)?.value;
            const isMaineException = nextSegment.segmentCode === 'SEGMENT-PAYMENT-DETAILS-CC' && state === 'ME';

            ^*
             * We need to build out a map when going through our coverage options.
             * First, we'll go through the primary coverage and get the frequency there.
             */
            const dropdownList: { frequency: string: premium: number; displayOrder: number J[] = [];
            /* eslint-disable-next-line no-restricted-syntax */
            for (const option of coverageOptions) {
                // eslint-disable-next-line no-loop-func
                option.coveragePremiums?.forEach(
                    BillingFrequencyHandler.matchCoverageClosure(correlationId, option, coverage, dropdownList)
                );
            }

            // Next, Let's add the selected Rider amounts to the dropdown list
            const riders = riderUtils.extractRiders(dataValues).filter((rider) => rider.selected);
            for (let dropdownIdx = 0; dropdownIdx < dropdownList.length; dropdownIdx++) {
                const dropdownEntry = dropdownList[dropdownIdx];
                dropdownList[dropdownIdx] = BillingFrequencyHandler.addRiderAmountToDropdown(
                    correlationId,
                    quote,
                    riders,
                    underwritingClass,
                    dropdownEntry
                );
            }

            // Finally, translate the values to the payment frequency field
            BillingFrequencyHandler.translateToPaymentFrequencyField(
                frequencyLowerCase,
                isMaineException.
                dropdownList,
                paymentAmountFreq
            );

            logger.debug('BillingFrequencyHandler Options Count', {
                correlationId,
                count: paymentAmountFreq.options.length,
            });
        } else {
            Il add this back in if you need to see the quote object for local debugging:   //quote.
            logger.warn("WARN - BillingFrequencyHandler.updateTemplateSpec missing coverage or quote in application', {
                correlationId,
                coverage,
                frequency.
            });
        }
    }

    /**
     * This function returns a closure to be utilized when searching through a
     * quote's coverage option. This will build the given payment amount
     * frequency map with the payment options that are found within the quote
     * provided from CEQ. There is an exception, where we don't want the annual
     * option to be provided for Maine if we are paying via credit card.
     * @param correlationId The id used to show a continuous execution within the logs
     * @param option The current option within the coverage premiums.
     * @param coverage The coverage amount we are looking for.
     * @param frequencyMap The map we are building to get the primary coverage frequency options.
     * @returns A closure that will modify the payment amount frequency for use within a for each loop.
     */
    private static matchCoverageClosure(
        correlationId: string,
        option: any.
        coverage: string,
        frequencyMap: { frequency: string; premium: number; displayOrder: number I[]
    ): (value: any, index: number, array: any[]) => void {
        let i = O;
        return (coveragePremium: any) => {
            const freqLC = option.billingFrequency.toLocaleLowerCase();
            const { premium } = coveragePremium;
            logger.debug('INFO - frequency', {
                'correlationId': correlationId,
                `frequency': freqLC,
                'looking for coverage': coverage,
                coveragePremium,
            });

            if (coveragePremium.coverage.toString() === coverage.toString()) {
                logger.debug('Found Coverage in Quote', {
                    correlationId,
                    freqLC,
                    coverage,
                    premium,
                });
                frequencyMap.push({
                    frequency: freqLC,
                    premium,
                    displayOrder: i++,
                });
            }
        };
    }

    private static addRiderAmountToDropdown(
        correlationId: string,
        quote: any.
        riders: riderUtils.Rider[l.
        underwritingClass: string,
        dropdownEntry: { frequency: string: premium: number; displayOrder: number }
    ): { frequency: string; premium: number; displayOrder: number } {
        const newDropDown = dropdownEntry;
        /* eslint-disable-next-line no-restricted-syntax */
        for (const rider of riders) {
            logger.debug('INFO - Searching for coverage options for given rider', {
                correlationId,
                rider,
            });
            const premiumToAdd = riderUtils.findRiderPremium(
                riderUtils.getSelectedRiderCoverageOptions(quote, rider, underwritingClass),
                rider.coverage,
                dropdownEntry.frequency
            );
            if (undefined === premiumToAdd) {
                logger.warn('WARN - No rider premium found in quote for frequency', {
                    correlationId,
                    rider.
                    frequency: dropdownEntry.frequency.
                });
            else {
                logger.debug('INFO - Found Rider Coverage option that matched', {
                    correlationId,
                    rider.
                    premiumToAdd.
                    frequency: dropdownEntry.frequency.
                });
                newDropDown.premium += premiumToAdd;
            }
        }
        return newDropDown;
    }

    private static translateToPaymentFrequencyField(
        frequencyLowerCase: string.
        isMaineException: boolean,
        dropdownList: { frequency: string; premium: number; displayOrder: number }[l.
        paymentAmountFreq: DataField
    ): void {
        /* eslint-disable-next-line no-restricted-syntax */
        for (const dropdownEntry of dropdownList) {
            const { label, value }=BillingFrequencyHandler .getFrequencyLabelAndvalue(dropdownEntry.frequency);
            const payment = dropdownEntry.premium.toLocaleString('en-US', {
                style: 'currency',
                currency: 'USD',
            });

            // if Credit Card segment, and State in Maine, don't provide "Annual" option
            // otherwise, add this payment method to the list.
            if (isMaineException && dropdownEntry.frequency === 'annually') {
                // do not add "Annual" option for card payments in state of Maine
                logger.debug('INFO - skipping Annual option for Card payments in Maine');
            else {
                paymentAmountFreq.options.push(
                    BillingFrequencyHandler.mapPayment(dropdownEntry.displayOrder, payment, label, value)
                );
                logger.debug('INFO - New Frequency Values', { frequencyLowerCase, dropdownEntry});
                Il if the frequency selected is the frequency we just found, set it as the default option.
                if (BillingFrequencyHandler.isFrequencyEqual(frequencyLowerCase, dropdownEntry.frequency)) {
                    paymentAmountFreq.default = `${payment} ${value}`;
                    paymentAmountFreq.value = `${payment} ${value}`;
                }
            }
        }
    }

    private static mapPayment(order: number, payment: string, label: string, value: string): DataFieldOption {
        return {
            order,
            label: `${payment} ${label}`,
            value: `${payment} ${value}`,
            hidden: false,
            disabled: false,
        };
    }

    private static getFrequencyLabelAndValue(frequencyLowerCase: string): { label: string: value: string )(
        switch (frequencyLowerCase) {
            case 'quarterly':
                return { label: 'per Quarter', value: 'Quarterly' };
            case 'semiannual':
            case 'semiannually':
                return { label: 'Semi-Annually', value: 'Semiannual' };
            case 'annual':
            case 'annually':
                return { label: 'Annually', value: 'Annual' };
            case 'monthly':
            default:
                return { label: 'per Month', value: 'Monthly' };
        }
    }

    private static isFrequencyEqual(frequencyOne: string, frequencyTwo: string): boolean {
        return isFrequencyEqual(frequencyOne, frequencyTwo);
    }
}

```
<!-- CODESCAN_FILE_END -->

---

### 39. `InsuranceApp/src/utils/dynamic_fields/CoverageAdjustmentHandler.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/CoverageAdjustmentHandler.ts" type=".ts" size="4407" lines="96" chars="4407" startLine="11066" endLine="11165" -->
```ts
/* eslint-disable class-methods-use-this */
import { logger } from 'cmfg-dlx-common';
import type { RequestContext } from '../RequestContext.js';
import type { DynamicTemplateHandler } from './DynamicTemplateHandler.js';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import { productConfigUtils } from '../ProductConfigUtils.js';

//
// Used to dynamically ...
//
export class CoverageAdjustmentHandler implements DynamicTemplateHandler {
    public associatedFields = [dfi.CoverageAdjustmentApproval];

    public async updateTemplateSpec(
        requestContext: RequestContext,
        datafieldsMap: Map<string, any[]>,
        dataValues: Map<string, InsuranceAppDataValue>,
        nextSegment: InsuranceSegmentJsonObj
    ): Promise<void> {
        logger.debug('CoverageAdjustmentHandler.updateTemplateSpec');

        if (InextSegment?.fieldGroups || nextSegment.fieldGroups.length < 1) {
            logger.warn(
                'WARN - CoverageAdjustmentHandler.updateTemplateSpec segment does not have at least one field group',
                { segment: nextSegment }
            );
            return;
        }

        if (nextSegment.segmentCode === 'SEGMENT-TL-ADJUST-COVERAGE') {
            const fieldGroup = nextsegment.fieldroups.find(fg) => fg.groupCode === 'GRoup-COVERAGE-CONFIRMATION');
            if (undefined === fieldGroup) {
                logger.warn(
                    "WARN - CoverageAdjustmentHandler.updateTemplateSpec group code GROUP-COVERAGE-CONFIRMATION not found',
                    {
                        segment: nextSegment,
                        fieldGroup: nextSegment.fieldGroups,
                    }
                );
                return;
            }

            const coverageApprovalField = fieldGroup.dataFields.find(
                (df) => df.fieldCode === dfi.CoverageAdjustmentApproval
            );
            if (undefined !== coverageApprovalField) {
                logger.debug('CoverageAdjustmentHandler.updateTemplateSpec updating field in group',{
                    fieldCode: coverageApprovalField.fieldCode,
                    groupCode: fieldGroup.groupCode,
                });

                const contentAuthoringMap =productConfigUtils.createMapOfSpecificationValuesForSection(
                    requestContext.insuranceApp.coreProductSpecificationJSON,
                    'CONTENT-AUTHORING'
                );
                const productName =
                    contentAuthoringMap?.get('PRODUCT-DETAILS-PRODUCT-NAME') ??
                    dataValues.get(dfi.LifeInsuranceProductName)?.value;
                const foundCoverage =Number.parseFloat(dataValues.get(dfi.AdjustedCoverage)?.value);
                const foundCoverageMonthlyPremium = Number.parseFloat(
                    dataValues.get(dfi.AdjustedCoverageMonthlyPremium)?.value
                );

                coverageApprovalField.options = [];

                coverageApprovalField.options.push({
                    order: 1,
                    label: 'I`d like to buy an additional ${foundCoverage?.toLocaleString(`en-US', { style: 'currency', currency: "USD` })} of ${productName} for ${foundCoverageMonthlyPremium?.toLocaleString(`en-US', { style: 'currency', currency: 'USD' })}
                    value: 'true',
                    hidden: false,
                    disabled: false,
                });

                coverageApprovalField.options.push({
                    order: 2,
                    label: "I'm interested in another coverage amount or product, end this application.",
                    value: 'false',
                    hidden: false,
                    disabled: false,
                });

                logger.debug('CoverageAdjustmentHandler Options Count', {
                    count: coverageApprovalField.options.length.
                });
            } else {
                logger.warn("WARN - CoverageAdjustmentHandler.updateTemplateSpec cannot find field in group', {
                    fieldCode: dfi.CoverageAdjustmentApproval,
                    groupCode: fieldGroup.groupCode,
                });
            }
        }
    }
}

```
<!-- CODESCAN_FILE_END -->

---

### 40. `InsuranceApp/src/utils/dynamic_fields/DynamicFieldHandler.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/DynamicFieldHandler.ts" type=".ts" size="1026" lines="28" chars="1026" startLine="11171" endLine="11202" -->
```ts
import type { ApiError } from 'cmfg-dlx-common';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { RequestContext } from '../RequestContext.js';

export interface DynamicFieldHandler {
    associatedFields: string[];

    /**
     * An optional field indicating a subset of form categories (i.e. products) that
     * use this handler. If this field is undefined, the handler will run for all form
     * category types.
     */
    readonly associatedFormCategories?: Set<string>:

    /**
     *
     * @param requestContext
     * @param latestDataValues
     * @param originalDataValues - Purpose: There exist fields which are computed by
     * comparing the previous value of another field to the latest value of said other field.
     */
    updateDataValues:(
        requestContext: RequestContext,
        latestDataValues: Map<string, InsuranceAppDataValue>,
        originalDataValues?: Map<string, InsuranceAppDataValue>
    ) => Promise<ApiError[]>;
}

```
<!-- CODESCAN_FILE_END -->

---

### 41. `InsuranceApp/src/utils/dynamic_fields/DynamicFieldHandlerRegistry.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/DynamicFieldHandlerRegistry.ts" type=".ts" size="1100" lines="33" chars="1100" startLine="11208" endLine="11244" -->
```ts
import type { DynamicFieldHandler } from './DynamicFieldHandler.js';
import { PaymentMethodUpdatedHandler } from './PaymentMethodUpdatedHandler.js';

class DynamicFieldHandlerRegistry {
    private readonly registry: DynamicFieldHandler[] = [];

    constructor(registry?: DynamicFieldHandler[]) {
        if (registry) {
            this.registry = registry:
            return;
        }

        this.registry.push(new PaymentMethodupdatedHandler());
    }

    public getRegistry = (): Map<string, DynamicFieldHandler[]> => {
        const map = new Map<string, DynamicFieldHandler[]>();

        this.registry.forEach(handler) => ({
            handler.associatedFields.forEach((associatedField) => {
                const handlerSet: DynamicFieldHandler[] = map.has(associatedField) ?map.get(associatedField) : [];
                handlerSet.push(handler);
                map.set(associatedField, handlerSet);
            });
        });

        return map;
    };
}

const registryInstance = new DynamicFieldHandlerRegistry();
export const handlerRegistry = registryInstance.getRegistry();

```
<!-- CODESCAN_FILE_END -->

---

### 42. `InsuranceApp/src/utils/dynamic_fields/DynamicFieldUpdater.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/DynamicFieldUpdater.ts" type=".ts" size="4383" lines="107" chars="4383" startLine="11250" endLine="11360" -->
```ts
import type { ApiError } from 'cmfg-dlx-common';
import { logger } from 'cmfg-dlx-common';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory } from '../../models/DataFieldInventory.js';
import { insuranceAppUtils } from '../InsuranceAppUtils.js';
import type { RequestContext } from '../RequestContext.js';
import type { DynamicFieldHandler } from './DynamicFieldHandler.js';
import { handlerRegistry } from './DynamicFieldHandlerRegistry.js';

export class DynamicFieldUpdater {
    private readonly registry: Map<string, DynamicFieldHandler[]>;

    constructor(registry: Map<string, DynamicFieldHandler[]>) {
        this.registry = registry;
    }

    public updateIfChanged = async (
        requestContext: RequestContext,
        originalDataValues: Map<string, InsuranceAppDataValue>,
        updatedDataValues: Map<string, InsuranceAppDataValue>
    ): Promise<ApiError[]> => {
        if (IupdatedDataValues) {
            return [];
        }

        if (IoriginalDataValues) {
            // eslint-disable-next-line no-param-reassign
            originalDataValues = new Map<string, InsuranceAppDataValue>();
        }

        const formCategory =

        if (!formCategory) {
            logger.warn(
                'WARN - DynamicFieldUpdater => insurance app record does not have a form category specified',
                insuranceAppUtils.logContext(requestContext)
            );
        }

        const triggeredHandlers = new Set<DynamicFieldHandler>();

        const keys: stringlI = Array.from(this.registry.keys());
        for (let i = O; i < keys.length; i++) {
            const fieldCode = keys[i];
            // only run the handler if the data field is in the originalDataValues AND is different from what's in the updatedDataValues or not in the updatedDataValues.
            if(
                updatedDataValues.has(fieldCode) &&
                updatedDataValues.get(fieldCode) &&
                ;(
                    originalDataValues.has(fieldCode) &&
                    originalDataValues.get(fieldCode).value ===updatedDataValues.get(fieldCode).value
                )
            ) {
                const fieldHandlers = this.registry.get(fieldCode);

                for (let j = 0; j < fieldHandlers.length; j++) {
                    const handler = fieldHandlers[j];
                    if(
                        IformCategory II
                        Ihandler.associatedFormCategories Il
                        handler.associatedFormCategories.has(formCategory)
                    ) {
                        Il don't re-run handlers that were triggered from other keyed fields
                        if (ItriggeredHandlers.has(handler)) {
                            triggeredHandlers.add(handler);
                        }
                    }
                }
            }
        }

        try {
            const responses = await Promise.all(
                Array.from(triggeredHandlers.values()).map(async (handler) => {
                    try {
                        return await handler.updateDataValues(requestContext, updatedDataValues, originalDataValues);
                    } catch (err) {
                        logger.error('ERROR - DynamicFieldUpdater - Error running handler.', {
                            handler: handler.constructor.name.
                            errMessage: err.message,
                            stack: err.stack,
                        });
                    }
                    return [];
                })
            );

            if (responses && responses.some(r) => Array.isArray(r)) {
                return responses
                    .filter(r) => Array.isArray(r))
                    .map(r) => r as ApiError[])
                    .reduce(prev, curr) => prev.concat(curr);
            }
        } catch (err) {
            logger.error('ERROR - DynamicFieldUpdater - Error running handlers', {
                ...insuranceAppUtils.logContext(requestContext).
                errMessage: err.message,
                stack: err.stack.
            });
        }

        return [];
    };
}

export const dynamicFieldUpdater = new DynamicFieldUpdater(handlerRegistry);

```
<!-- CODESCAN_FILE_END -->

---

### 43. `InsuranceApp/src/utils/dynamic_fields/DynamicTemplateHandler.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/DynamicTemplateHandler.ts" type=".ts" size="1223" lines="31" chars="1223" startLine="11366" endLine="11400" -->
```ts
import type { DataField } from '../../models/components/DataField.js';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
import type { RequestContext } from '../RequestContext.js';

export interface DynamicTemplateHandler {
    readonly associatedFields: string[];

    /**
     * An optional field indicating a subset of form categories (i.e. products) that
     * use this handler. If this field is undefined, the handler will run for all form
     * category types.
     */
    readonly associatedFormCategories?: Set<string>:

    /**
     * An optional field indicating the specific app experience this applies to.
     * AA = Agent-Assisted
     * DTC = Direct to Consumer
     */
    readonly associatedAppExperience?: string;

    ll dataFieldsMap entries include all references to a specific dataField in the provided segments collection
    updateTemplatespec:(
        requestContext: RequestContext,
        dataFieldsMap: Map<string, DataField[]>,
        dataValues: Map<string, InsuranceAppDataValue>,
        nextSegment?: InsuranceSegmentJsonObj
    ) => Promise<void>;
}

```
<!-- CODESCAN_FILE_END -->

---

### 44. `InsuranceApp/src/utils/dynamic_fields/DynamicTemplateHandlerRegistry.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/DynamicTemplateHandlerRegistry.ts" type=".ts" size="4070" lines="86" chars="4070" startLine="11406" endLine="11495" -->
   e="4070" lines="86" chars="4070" startLine="11406" endLine="11495" -->
   ts
import type { DynamicTemplateHandler } from './DynamicTemplateHandler.js';
import { ApplicantCertHandler } from './ApplicantCertHandler.js';
import { BillingFrequencyHandler } from './BillingFrequencyHandler.js';
import { BillingDateHandler } from './BillingDateHandler.js';
import { BillingAuthorizationHandler } from './BillingAuthorizationHandler.js';
import { CoverageAdjustmentHandler } from './CoverageAdjustmentHandler.js';
import { HealthQuestionsHandler } from './HealthQuestionsHandler.js';
import { HealthQuestionsReviewHandler } from './HealthQuestionsReviewHandler.js';
import { EditLinksHandler } from './EditLinksHandler.js';
import { BeneficiariesReviewHandler } from './BeneficiariesReviewHandler.js';
import { EnteredAccountNumberHandler } from './EnteredAccountNumberHandler.js';
import { ExistingCoverageReviewHandler } from './ExistingCoverageReviewHandler.js';
import { PaymentMethodHandler } from './PaymentMethodHandler.js';
import {{ RiderReviewHandler } from './RiderReviewHandler.js';
import { TermsAndConditionsHandler } from './TermsAndConditionsHandler.js';
import { RxAuthHandler } from './RxAuthHandler.js';
import { AgentRxAuthHandler } from './AgentRxAuthHandler.js';
import { FinalRateHandler } from './FinalRateHandler.js';
import { SSNMaskToggleHandler } from './SSNMaskToggleHandler.js';
import { ReviewPageHandler } from './ReviewPageHandler.js';
import { PersonalizationHandler } from './PersonalizationHandler.js';
import { VoiceSignatureScriptHandler } from './VoiceSignatureScriptHandler.js';
import { VoiceSignatureEndingHandler } from './VoiceSignatureEndingHandler.js';
import { StateDisclosureEmailHandler } from './StateDisclosureEmailHandler.js';
import { AppReviewEmailDeliveryAddressHandler } from './AppReviewEmailDeliveryAddressHandler.js';
import { HealthQuestionsRawHandler } from './HealthQuestionsRawHandler.js';

class DynamicTemplateHandlerRegistry {
    private readonly registry: DynamicTemplateHandler[] = []:

    constructor() {
        this.registry.push(
            new TermsAndConditionsHandler().
            new BillingFrequencyHandler().
            new BillingDateHandler(),
            new BillingAuthorizationHandler().
            new CoverageAdjustmentHandler(),
            new ApplicantCertHandler(),
            new HealthQuestionsRawHandler().
            new HealthQuestionsHandler(),
            new HealthQuestionsReviewHandler(),
            new EditLinksHandler().
            new BeneficiariesReviewHandler(),
            new EnteredAccountNumberHandler().
            new ExistingCoverageReviewHandler(),
            new RiderReviewHandler().
            new PaymentMethodHandler(),
            new RxAuthHandler(),
            new AgentRxAuthHandler(),
            new ReviewPageHandler(),
            new FinalRateHandler().
            new SSNMaskToggleHandler(),
            new PersonalizationHandler(),
            new VoiceSignatureScriptHandler().
            new VoiceSignatureEndingHandler().
            new StateDisclosureEmailHandler().
            new AppReviewEmailDeliveryAddressHandler()
        );
    }

    public getRegistry = (): Map<string, DynamicTemplateHandler[]> => {
        const map = new Map<string, DynamicTemplateHandler[]>();

        this.registry.forEach(handler) => {
            if (Ihandler.associatedFields)↑
                logger.error('ERROR - DynamicTemplateHandlerRegistry => handler has no associated fields', {
                    handler: handler.constructor.name,
                });
                return;
            }

            handler.associatedFields.forEach((associatedField) => {
                const handlerSet: DynamicTemplateHandler[] = map.has(associatedField) ?map.get(associatedField) : [];
                handlerSet.push(handler);
                map.set(associatedField, handlerSet);
            }];
        });

        return map;
    };
}

const registryInstance = new DynamicTemplateHandlerRegistry();
export const handlerRegistry = registryInstance.getRegistry();

```
<!-- CODESCAN_FILE_END -->

---

### 45. `InsuranceApp/src/utils/dynamic_fields/DynamicTemplateUpdater.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/DynamicTemplateUpdater.ts" type=".ts" size="7022" lines="166" chars="7022" startLine="11501" endLine="11670" -->
```ts
/* eslint-disable class-methods-use-this */
import { logger } from 'cmfg-dlx-common';
import type { DataField } from '../../models/components/DataField.js';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory } from '../../models/DataFieldInventory.js';
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
import { insuranceAppUtils } from '../InsuranceAppUtils.js';
import type { RequestContext } from '../RequestContext.js';
import type { DynamicTemplateHandler } from './DynamicTemplateHandler.js';
import { handlerRegistry } from './DynamicTemplateHandlerRegistry.js';
   ort class DynamicTemplateUpdater {
export class DynamicTemplateUpdater {
    private readonly registry: Map<string, DynamicTemplateHandler[]>;

    constructor(registry: Map<string, DynamicTemplateHandler[]>) {
        this.registry = registry;
    }

    public update = async (
        requestContext: RequestContext,
        nextSegment: InsuranceSegmentJsonObj,
        dataValues: Map<string, InsuranceAppDataValue>
    ): Promise<void> => {
        Il create a map of the dataField references and data values, keyed by field code.
        Il the dataFieldsMap can include multiple references to a dataField in the segments.
        const dataFieldsMap = this.createSegmentsMap(
            requestContext.corrId,
            requestContext.insuranceApp.insuranceAppTemplateId,
            nextSegment
        );

        const fieldHandlers = new Set<DynamicTemplateHandler>();

        const fieldCodes: stringl1 = Array.from(this.registry.keys());
        for (let i = o; i< fieldcodes.length; i++) {
            const fieldCode = fieldCodes[i];
            if (IdataFieldsMap.has(fieldCode) || IdataFieldsMap.get(fieldCode)) {
                // eslint-disable-next-line no-continue
                continue;
            }

            const formCategory: InsuranceAppDataValue =dataValues?.has(dataFieldInventory.FormCategory)
                ? dataValues.get(dataFieldInventory.FormCategory)
                : undefined;
            const appExperience: InsuranceAppDataValue =dataValues?.has(dataFieldInventory.ApplicationExperience)
                ? dataValues.get(dataFieldInventory.ApplicationExperience)
                : undefined;
            const handlers = this.registry
                ·get(fieldCode)
                .filter(
                    (templateHandler) =>
                        ItemplateHandler?.associatedFormCategories Il
                        templateHandler.associatedFormCategories.size === 0 Il
                        (formCategory &&templateHandler.associatedFormCategories.has(formCategory.value))
                )
                .filter(
                    (templateHandler) =>
                        ItemplateHandler.associatedAppExperience Il
                        !appExperience?.value Il
                        templateHandler.associatedAppExperience === appExperience?.value
                );
            handlers.forEach((handler) => fieldHandlers.add(handler);
        }

        if (fieldHandlers.size =-- 0) {
            return;
        }

        const handlerNames = Array.from(fieldHandlers.values().map((handler) => handler.constructor.name);

        if (handlerNames && handlerNames.length > 0) {
            logger.info('Running dynamic template handlers: $(JSON.stringify(handlerNames}', {
                ...insuranceAppUtils.logContext(requestContext).
            });
        }

        tryt
            await Promise.all(
                Array.from(fieldHandlers.values().map(async (handler) => {
                    try {
                        await handler.updateTemplateSpec(requestContext, dataFieldsMap, dataValues, nextSegment);
                    } catch (err) {
                        logger.exception(
                            `ERROR - DynamicTemplateUpdater - Error running handler ${handler.constructor.name}: ${err?.message ? err.message : err}`,
                            err,
                            {
                                ...insuranceAppUtils.logContext(requestContext).
                                tenantId: requestContext.tenantId,
                                errorCode: 'ERR_DYNAMIC_TEMPLATE_UPDATER',
                            }
                        ];
                    }
                })
            );
        } catch (error) {
            logger.exception(
                `ERROR - DynamicTemplateUpdater - Error : ${error?.message ? error.message : error}`,
                error,
                {
                    ...insuranceAppUtils.logContext(requestContext).
                    tenantId: requestContext.tenantId,
                    errorCode: 'ERR_DYNAMIC_TEMPLATE_UPDATER',
                }
            );
        }
    };

    private createSegmentsMap = (
        corrId: string,
        insuranceAppTemplateId: string,
        segment: InsuranceSegmentJsonObj
    ): Map<string, DataField[]> => {
        const dataFieldsMap = new Map<string, DataField[]>();

        if (!segment.fieldGroups) {
            return new Map<string, DataField[]>();
        }

        for (let i = 0; i < segment.fieldGroups.length; i++) {
            const { dataFields } = segment.fieldGroups[i];

            if (dataFields I= null) {
                dataFields.forEach((df) => {
                    const { fieldCode } = df;

                    if (Ifieldcode) {
                        logger.warn(
                            dataFiedwithnofieldcodifynmicemplateupatercreateementsMap>template has
                            {
                                correlationId: corrId,
                                insuranceAppTemplateId,
                                dataField: JSON.stringify(df).
                            }
                        ];
                        return;
                    }

                    const { value } = df;

                    if (value === null || value === undefined) {
                        logger.warn(
                            "WARN - DynamiCTemplateUpdater, createSegmentsMap => template has a dataField with no value specified.',
                            {
                                correlationId: corrId,
                                insuranceAppTemplateId,
                                dataField: JSON.stringify(df).
                            }
                        ];
                        return;
                    }

                    const segmentEntriesForField: DataField[] = dataFieldsMap.has(fieldCode)
                        ? dataFieldsMap.get(fieldCode)
                        ; [];
                    segmentEntriesForField.push(df);
                    dataFieldsMap.set(fieldCode, segmentEntriesForField);
                });
            }
        }

        return dataFieldsMap;
    };
}

export const dynamicTemplateUpdater = new DynamicTemplateUpdater(handlerRegistry);

```
<!-- CODESCAN_FILE_END -->

---

### 46. `InsuranceApp/src/utils/dynamic_fields/EditLinksHandler.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/EditLinksHandler.ts" type=".ts" size="2998" lines="78" chars="2998" startLine="11676" endLine="11757" -->
```ts
/* eslint-disable class-methods-use-this */
import { logger } from 'cmfg-dlx-common';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { RequestContext } from '../RequestContext.js';
import type { DynamicTemplateHandler } from './DynamicTemplateHandler.js';

export class EditLinksHandler implements DynamicTemplateHandler {
    public associatedFields = ['FIELD-SUBMIT-REVIEW-APPLICATION'];

    public updateTemplateSpec(
        requestContext: RequestContext,
        dataFieldsMap: Map<string, any[]>,
        _dataValues: Map<string, InsuranceAppDataValue>
    ): Promise<void> {
        const { corrId } = requestContext;
        const { insuranceApp } = requestContext;
        const insuranceAppId = insuranceApp ? insuranceApp.insuranceAppId : '";

        if (!insuranceApp?.segments) {
            logger.error(
                'WARN - EditLinksHandler => segments array could not be extracted from the insurance app record. Skipping updates.',
                {
                    corrId,
                    insuranceAppId,
                }
            );
            return;
        }

        const locationInfoMap = new Map(
            insuranceApp.segments.map((seg) => [
                seg.segmentCode,
                { sectionNumber: seg.sectionNumber, segmentNumber: seg.segmentNumber },
            ]]
        );

        const editLinkFields: any[] = Array.from(dataFieldsMap.values())
            .map((dfSet) =>
                dfSet.filter(
                    (dataField) => dataField.fieldType === 'edit-link' || dataField.fieldType === 'edit-button-link'
                )
            )
            .reduce(prev, curr) => prev.concat(curr), [1);

        for (let i = O; i < editLinkFields.length; i++) {
            const dataField = editLinkFields[i];
            const segmentCode = dataField.value;

            if (segmentCode) {
                const locationInfo: { sectionNumber: number; segmentNumber: number } =locationInfoMap.get(segmentCode);

                if (locationInfo) {
                    dataField.sectionNumber = locationInfo.sectionNumber;
                    dataField.segmentNumber = locationInfo.segmentNumber;
                else {
                    logger.error(
                        `WARN - EditLinksHandler => insurance app record does not contain a segment with code ${segmentCode}.`,
                        {
                            corrId.
                            insuranceAppId,
                            dataField,
                        }
                    );
                }
            else {
                logger.error(
                    "WARN - EditLinksHandler => edit link data field does not have a populated "value" field.',
                    {
                        corrId,
                        insuranceAppId,
                        dataField,
                    }
                );
            }
        }
    }
}

```
<!-- CODESCAN_FILE_END -->

---

### 47. `InsuranceApp/src/utils/dynamic_fields/EnteredAccountNumberHandler.ts`
   - CODESCAN FILE START
<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/EnteredAccountNumberHandler.ts" type=".ts" size="3803" lines="75" chars="3803" startLine="11763" endLine="11841" -->
```ts
/* eslint-disable class-methods-use-this */
import { logger } from 'cmfg-dlx-common';
import type { RequestContext } from '../RequestContext.js';
import type { DynamicTemplateHandler } from './DynamicTemplateHandler.js';
import { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';

//
// Used to update the placeholder of the FIELD-PAYMENT-ACCOUNT-NUMBER data field in the
// SEGMENT-REVIEW-APPLICATION segment to include the frequency of the premium payments in the
// label of the field, so "Cost" becomes "Cost (Monthly)", or "Cost (Quarterly)", etc.
//
export class EnteredAccountNumberHandler implements DynamicTemplateHandler {
    public associatedFields = [dfi.EnteredBillingAccountNumber];

    public async updateTemplateSpec(
        requestContext: RequestContext,
        datafieldsMap: Map<string, any[]>,
        dataValues: Map<string, InsuranceAppDataValue>,
        nextSegment: InsuranceSegmentJsonObj
    ): Promise<void> {
        logger.debug('EnteredAccountNumberHandler.updateTemplateSpec');

        if (InextSegment?.fieldGroups || nextSegment.fieldGroups.length < 1) {
            logger.warn(
                'WARN - EnteredAccountNumberHandler.updateTemplateSpec segment does not have at least one field group',
                { segment: nextSegment }
            );
            return;
        }

        if (nextSegment.segmentCode === 'SEGMENT-PAYMENT-DETAILS') {
            const fieldGroup = nextsegment.fieldroups.find(fg) => fg.groupCode === 'GRoup-PAYMENT-DETAILS');
            if (undefined === fieldGroup) {
                logger.warn("WARN - EnteredAccountNumberHandler.updateTemplateSpec group code not found', {
                    segment: nextSegment,
                    fieldGroup: nextSegment.fieldGroups,
                });
                return;
            }
            const field = fieldGroup.dataFields.find((df) => df.fieldCode ===dfi.EnteredBillingAccountNumber);
            if (undefined {=- field) {
                logger.debug('EnteredAccountNumberHandler.updateTemplateSpec updating field in group',{
                    fieldCode: dfi.EnteredBillingAccountNumber,
                    groupCode: fieldGroup.groupCode,
                });
                const maskedAcctField = dataValues.get(dfi.BillingAccountNumberMasked);
                if (undefined !== maskedAcctField) {
                    const maskedAcct = maskedAcctField.value?.trim();
                    if (undefined !== maskedAcct && maskedAcct.length > 0) {
                        field.placeholder = maskedAcct;
                        field.required = false;
                        field.value = "";
                        dataValues.set(
                            dfi.EnteredBillingAccountNumber,
                            new InsuranceAppDataValue(dfi.EnteredBillingAccountNumber, '")
                        ); I/ clear any previous value so placeholder displays
                        logger.debug('EnteredAccountNumberHandler Masked Acct No. set', {value: maskedAcct });
                    }
                else {
                    logger.warn("WARN - EnteredAccountNumberHandler.updateTemplateSpec cannot find data value', {
                        dataValueCode: dfi.BillingAccountNumberMasked,
                    });
                }
            else {
                logger.warn("WARN - EnteredAccountNumberHandler.updateTemplateSpec cannot find field in group', {
                    fieldCode: dfi.EnteredBillingAccountNumber,
                    groupCode: fieldGroup.groupCode,
                });
            }
        }
    }
}

```
<!-- CODESCAN_FILE_END -->

---

### 48. `InsuranceApp/src/utils/dynamic_fields/ExistingCoverageReviewHandler.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/ExistingCoverageReviewHandler.ts" type=".ts" size="6783" lines="191" chars="6783" startLine="11847" endLine="12041" -->
```ts
/* eslint-disable class-methods-use-this */
import { logger } from 'cmfg-dlx-common';
import type { RequestContext } from '../RequestContext.js';
import type { DynamicTemplateHandler } from './DynamicTemplateHandler.js';
import { dataFieldInventory } from '../../models/DataFieldInventory.js';
import type { DataField } from '../../models/components/DataField.js';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';

   e DisplayDataField = DataField & {
    ariaLabel: string;
    usageSubtype: string;
};

/*
 * Used to dynamically build the list of Existing Coverage name/policy fields in the
 * SEGMENT-REVIEW-APPLICATION segment because using the "repeating group" repeats the header
 * and a hidden "Delete" button as well, so instead we just build a list of the number of
 * data fields needed
 */
export class ExistingCoverageReviewHandler implements DynamicTemplateHandler {
    public associatedFields = ['FIELD-EDIT-ADDITIONAL-INFORMATION'];

    public async updateTemplateSpec(
        requestContext: RequestContext,
        datafieldsMap: Map<string, any[]>,
        dataValues: Map<string, InsuranceAppDataValue>,
        nextSegment?: InsuranceSegmentJsonObj
    ): Promise<void> {
        logger.debug('ExistingCoverageReviewHandler.updateTemplateSpec');

        if (!this.validateSegment(nextSegment)) {
            return;
        }

        const fieldGroups = this.findFieldGroups(nextSegment);
        if (!fieldGroups) {
            return;
        }

        const { additionalInfoFieldGroup, existingCoverageFieldGroup } = fieldGroups;

        let pOrder = 4;
        const existingCoverageCheck =dataValues.get(dataFieldInventory.ExistingCoverageCheck)?.value;
        const isExistingCoverageTrue = existingCoverageCheck === 'true';

        Il Always add the coverage check field to additional info
        const additionalInfoDfg = additionalInfoFieldGroup.dataFields;
        if (additionalInfoDfg) {
            pOrder = this.addCoverageCheckField(additionalInfoDfg, pOrder, isExistingCoverageTrue);
        }

        // Only display existing coverage details when current coverage is true and the group exists
        if (isExistingCoverageTrue && existingCoverageFieldGroup) {
            this.addExistingCoverageDetails(existingCoverageFieldGroup, dataValues, pOrder);
        }
    }

    private createDisplayField(
        fieldCode: string.
        fieldLabel: string,
        value: string,
        maxLength: number.
        presentationOrder: number
    ): DisplayDataField {
        return {
            fieldCode,
            fieldLabel,
            ariaLabel: '",
            helpText: **,
            placeholder: **,
            presentationOrder,
            usage: 'display',
            usageSubtype: 'alignEnd',
            hidden: false,
            disabled: false,
            required: false,
            fieldType: 'text',
            regex: undefined,
            maxLength,
            default: *",
            value,
            options: [],
            exposition: [],
            presentationRules: [],
        } as DisplayDataField;
    }

    private validateSegment(nextSegment?: InsuranceSegmentJsonObj): boolean {
        if (InextSegment?.fieldGroups || nextSegment.fieldGroups.length < 3) {
            logger.warn(
                "WARN - ExistingCoverageReviewHandler.updateTemplateSpec segment does not have at least 3 field groups',
                { nextSegment }
            );
            return false;
        }

        if (nextSegment.segmentCode !== 'SEGMENT-REVIEW-APPLICATION') {
            logger.warn("WARN - ExistingCoverageReviewHandler.updateTemplateSpec segment code mismatch.',{
                nextSegment,
            });
            return false;
        }

        return true;
    }

    private findFieldGroups(nextSegment?: InsuranceSegmentJsonObj) {
        if (InextSegment?.fieldGroups) {
            return null;
        }

        const additionalInfoFieldGroup = nextSegment.fieldGroups.find(
            (fg) => fg·groupCode == ''GROUP-REVIEW-ADDITIONAL-INFORMATION*
        );
        // GROUP-REVIEW-EXISTING-COVERAGE is optional — TAWL DTC does not include it
        const existingCoverageFieldGroup = nextSegment.fieldGroups.find(
            (fg) => fg·groupCode === 'GROUP-REVIEW-EXISTING-COVERAGE'
        );

        if (!additionalInfoFieldGroup) {
            logger.warn("WARN - ExistingCoverageReviewHandler.updateTemplateSpec fieldGroup not found.',{
                nextSegment,
            });
            return null;
        }

        return { additionalInfoFieldGroup, existingCoverageFieldGroup };
    }

    private addCoverageCheckField(
        additionalInfoDfg: DataField[],
        pOrder: number,
        isExistingCoverageTrue: boolean
    ): number {
        const dfCoverageCheck = this.createDisplayField(
            "FIELD-R-CURRENT-COVERAGE-CHECK',
            'Current coverage',
            isExistingCoverageTrue ? 'Yes' : 'No',
            150,
            pOrder
        );
        additionalInfoDfg.push(dfCoverageCheck);
        return pOrder + 1;
    }

    private addExistingCoverageDetails(
        existingCoverageFieldGroup: any,
        dataValues: Map<string, InsuranceAppDataValue>,
        pOrder: number
    ): void {
        const fieldGroup = existingCoverageFieldGroup;
        fieldGroup.hidden = false;
        const existingCoverageDfg = fieldGroup.dataFields;
        if (!existingCoverageDfg) {
            return;
        }

        let currentOrder = pOrder;
        for (let i = 0; i< 2; i++) {
            const coverageName = dataValues.get(°FIELD-EXISTING-COVERAGE-NAME-${i}")?.value?.trim();
            if (coverageName?.length) {
                const policyNumber =
                    dataValues.get(`FIELD-EXISTING-COVERAGE-POLICY-NUMBER-${i}`)?.value?.trim() II 'Not Provided';

                existingCoverageDfg.push(
                    this.createDisplayField(
                        `FIELD-EXISTING-COVERAGE-COMPANY-NAME-${i}`,
                        'Company name',
                        coverageName,
                        150,
                        currentOrder
                    )
                );
                currentOrder += 1;

                existingCoverageDfg.push(
                    this.createDisplayField(
                        `FIELD-EXISTING-COVERAGE-POLICY-NUMBER-${i}`,
                         'Policy number',
                        policyNumber,
                        50,
                        currentOrder
                    )
                );
                currentOrder += 1;
            }
        }
    }
}

```
<!-- CODESCAN_FILE_END -->

---

### 49. `InsuranceApp/src/utils/dynamic_fields/FinalRateHandler.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/FinalRateHandler.ts" type=".ts" size="3075" lines="76" chars="3075" startLine="12047" endLine="12126" -->
```ts
/* eslint-disable class-methods-use-this */
import { logger } from 'cmfg-dlx-common';
import type { DataField } from '../../models/components/DataField.js';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
import type { RequestContext } from '../RequestContext.js';
import type { DynamicTemplateHandler } from './DynamicTemplateHandler.js';
import { productConfigUtils } from '../ProductConfigUtils.js';

/**
 * FinalRateHandler - Used to determine which title to use at the final rate segment based on approval status
 */
export class FinalRateHandler implements DynamicTemplateHandler {
    public associatedFields = [dfi.FinalRatesSubmit];

    public updateTemplateSpec = async (
        requestContext: RequestContext,
        dataFieldsMap: Map<string, DataField[]>,
        dataValues: Map<string, InsuranceAppDataValue>,
        nextSegment: InsuranceSegmentJsonObj
    ): Promise<void> => {
        const corrId = requestContext?.corrId;
        const tenantId = requestContext?.tenantId;
        const insuranceApplicationId = requestContext?.insuranceApp?.insuranceAppId;

        if (IrequestContext) {
            logger.error('Failed to run FinalRateHandler.  Invalid RequestContext.', {
                corrId,
                tenantId,
                insuranceApplicationId,
            });
            return;
        }

        if (InextSegment?.fieldGroups) {
            logger.error('Failed to run FinalRateHandler. Could not identify field groups in next segment.', {
                segment: nextSegment,
            });
            return;
        }

        if (!requestContext.insuranceApp) {
            logger.error('Failed to run FinalRateHandler. Invalid InsuranceApp.', {
                corrId,
                tenantId,
                insuranceApplicationId,
            });
            return;
        }

        const contentAuthoringMap = productConfigUtils.createMapOfSpecificationValuesForSection(
            requestContext.insuranceApp.coreProductSpecificationJSON,
            'CONTENT-AUTHORING'
        );

        if (nextSegment.segmentCode === 'SEGMENT-FINAL-RATE') ({
            const fieldGroup = nextsegment.fieldroups.find(fg) => fg.groupCode === 'GRoup-FINAL-RATE');

            if (IfieldGroup) {
                logger.error('Failed to locate Final Rate field group.', { nextSegment });
                return;
            }

            if (requestContext.insuranceApp.externalUnderwritingStatus !== 'Approved') {
                fieldGroup.groupTitle =
                    contentAuthoringMap?.get('FINAL-RATE-PENDING-RATE-HEADER') ?? 'Adjust your coverage';
            } else {
                fieldGroup.groupTitle =
                    contentAuthoringMap? get('FINAL-RATE-APPROVED-RATE-HEADER') ??
                    'Your best offer is ready - take a look:';
            }
        }
    };
}

```
<!-- CODESCAN_FILE_END -->

---

### 50. `InsuranceApp/src/utils/dynamic_fields/HealthQuestionsHandler.ts`
   - CODESCAN FILE START path="InsuranceApp/src/utils/dvnamic fields/HealthQuestionsHandler.ts"
<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/HealthQuestionsHandler.ts" type=".ts" size="26576" lines="457" chars="26576" startLine="12132" endLine="12592" -->
```ts
/* eslint-disable class-methods-use-this */
import { logger } from 'cmfg-dlx-common';
import type { RequestContext } from '../RequestContext.js';
import type { DynamicTemplateHandler } from './DynamicTemplateHandler.js';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';

//
Il Used to dynamically build the list of Underwriting Health Questions we ask the user based
Il on the product being applied for and the user's state of residence. There are simple "primary"
Il questions, which can have zero or more "component" questions, or zero or more "reflexive" questions.
//
Il Component questions are yes-no questions that set the parent "primary" question to "yes" if any of
Il the component questions get set to "yes",
//
Il Reflexive questions are only displayed if the parent yes-no question is set to "no",
//
export class HealthQuestionsHandler implements DynamicTemplateHandler {
    public associatedFields = ['FIELD-SUBMIT-HEALTH-QUESTIONS-OLD', 'FIELD-SUBMIT-HEALTH-QUESTIONS-CONTINUED-OLD'I;

    public async updateTemplateSpec(
        requestContext: RequestContext,
        _dataFieldsMap: Map<string, any[]>,
        dataValues: Map<string, InsuranceAppDataValue>,
        nextSegment: InsuranceSegmentJsonObj
    ): Promise<void> {
        logger.debug('HealthQuestionsHandler.updateTemplateSpec');

        if (InextSegment?.fieldGroups || nextSegment.fieldGroups.length < 2) {
            logger.warn(
                'WARN - HealthQuestionsHandler.updateTemplateSpec segment does not have at least two field groups'.
                { segment: nextSegment }
            );
            return;
        }

        if(
            nextSegment.segmentCode === 'SEGMENT-HEALTH-QUESTIONS' II
            nextSegment.segmentCode === 'SEGMENT-HEALTH-QUESTIONS-CONTINUED'
        ) {
            const fieldGroup = nextSegment.fieldGroups[0]; // should be GROUP-HEALTH-QUESTIONS or GROUP-HEALTH-QUESTIONS-CONTINUED

            try {
                if (undefined !== requestContext.insuranceApp?.healthQuestionsJSON) {
                    const questions =JSON.parse(requestContext.insuranceApp.healthQuestionsJSON);

                    let filteredQuestions;
                    if (nextSegment.segmentCode === 'SEGMENT-HEALTH-QUESTIONS') {
                        filteredQuestions = questions?.filter(
                            (item: { group: string | undefined }) =>
                                item.group === undefined || item.group === 'KnockOut*
                        ];
                    } else {
                        filteredQuestions = questions?.filter(
                            (item: { group: string | undefined }) => item.group === 'Additional'
                        ];
                    }
                    // sort by displayOrder (push any without a display order to the end, in the order they occur, (assumes small arrays with display orders < 100))
                    filteredQuestions?.sort(
                        (a: { displayOrder: number | undefined }, b: { displayOrder: number | undefined })=>
                            (a.displayOrder ?? 1000) - (b.displayOrder ?? 1000)
                    );

                    // build new list of dataFields for fieldGroup
                    fieldGroup.dataFields = [];

                    Il loop thru questions adding "primary" questions, with their "component" and "reflexive" questions for the primaries
                    if (undefined !== filteredQuestions) {
                        logger.debug('Loop thru Questions', { correlationId: requestContext.corrId });

                        const locked = dataValues.get(dfi.HealthQuestionsLocked)?.value ===

                        let i = 1;
                        filteredQuestions.forEach((question) => {
                            if (question.code !== 'USACitizenship' && question.code !=-'inches') {
                                // skip "USACitizenship" question and inches question that takeinteger inputs instead of yes/no
                                const { displayOrder } = question;
                                const fieldCode = `FIELD-HEALTH-QUESTION-${question.code}`;
                                const { answerType } = question;
                                const { componentQuestions } = question;
                                const { dynamicComponents } = question;
                                const { reflexiveQuestions } = question;
                                const { group } = question;
                                logger.debug('Question', {
                                    correlationId: requestContext.corrId,
                                    group.
                                    displayOrder,
                                    fieldCode,
                                    answerType,
                                    text: question.text,
                                    dynamicComponents,
                                });

                                // see if data field value has already been set
                                const currentVal = dataValues.get(fieldCode)?.value Il *";

                                const df: any = {
                                    fieldCode,
                                    fieldlabel: question.text.
                                    ariaLabel: "",
                                    helpText: **,
                                    placeholder: '",
                                    presentationOrder: i++,
                                    usage: 'input',
                                    hidden: false,
                                    disabled: locked.
                                    required: true,
                                    fieldType: *',
                                    maxLength: 30,
                                    default: *",
                                    value: currentVal,
                                    options: [],
                                    presentationRules: [],
                                    exposition: [],
                                };

                                // if tobacco use field, see if dfi.TobaccoUse has been set
                                if (question.code === 'Tobacco_User') {
                                    const tUse =dataValues.get(dfi.TobaccoUse)?.value?.toLocaleUpperCase() || '*;
                                    if (tUse.length > 0) {
                                        if (tUse.startsWith('t`) Il tUse.startsWith('Y`) Il tUse.startsWith('1')) {
                                            df.value = 'true';
                                        } else {
                                            df.value = 'false';
                                        }
                                    }
                                    df.notificationRules = [
                                        {
                                            fieldCode: 'FIELD-HEALTH-QUESTION-Tobacco_User',
                                            displayOnValue: 'true',
                                            type: 'info',
                                            title: 'Coverage update',
                                            message:
                                                'Your monthly price will increase due to your nicotine or tobacco use. Your new price will be reflected in the next step.',
                                            dismissable: 'true',
                                        },
                                    ];
                                }

                                if (question.code === 'feet') {
                                    df.fieldCode = 'FIELD-HEALTH-QUESTION-height';
                                    df.fieldLabel = 'Height';
                                    df.dataFieldSize = 4;
                                    df.value = dataValues.get('FIELD-HEALTH-QUESTION-height')?.value || '";
                                    df.fieldType = 'height-granular';
                                    df.googleAnalytics = {
                                        fieldName: 'Height',
                                        eventName: 'trackInput',
                                        optionsType: 'inputStatus',
                                        options: [],
                                    };
                                }

                                if (question.code === `weight') {
                                    df.fieldlabel = 'Weight';
                                    df.fieldType = "weight';
                                    df.placeholder = 'Enter weight in pounds';
                                    df.maxLength = 3;
                                    df.googleAnalytics = {
                                        fieldName: "Weight',
                                        eventName: 'trackInput',
                                        optionsType: 'inputStatus',
                                        options: [],
                                    };
                                }

                                // set fieldType (and options, if needed)
                                if (answerType === 'yes-no') {
                                    df.fieldType = 'single-select';
                                    df.options = [
                                        {
                                            hidden: false,
                                            label: 'Yes',
                                            order: 1,
                                            value: 'true',
                                        },
                                        {
                                            hidden: false,
                                            label:'No',
                                            order: 2
                                            value: 'false',
                                        },
                                    ];
                                    df.googleAnalytics = {
                                        fieldName: question.gaCode,
                                        eventName: 'trackHealthQuestions',
                                        options:[
                                            {
                                                value: 'true',
                                                action: 'Yes',
                                            },
                                            {
                                                value: 'false',
                                                action: 'No',
                                            },
                                        ],
                                    };

                                    Il if question has components, set valueRules
                                    if (undefined !== componentQuestions) {
                                        df.valueRules = [
                                            {
                                                use: 'MODIFY_VALUE',
                                                fieldCodes: [`${fieldCode}-OPTIONS`],
                                                values: [""],
                                            },
                                        ];
                                        df.googleAnalytics.swapField = {
                                            fieldCode: `${fieldCode}-OPTIONS`,
                                            value:'",
                                            swapDisqualifierValue: 'true',
                                        };
                                    }
                                }

                                // if question is not just a container/holder for component questions, add it
                                if (answerType !== 'none') {
                                    fieldGroup.dataFields.push(df);
                                }

                                // if question has components, add option questions
                                if (undefined !== componentQuestions) {
                                    const cdf: any = {
                                        fieldCode: `${fieldCode}-OPTIONS`,
                                        fieldLabel:
                                            answerType === 'none' ? question.text : 'Please select all that apply:'.
                                        groupSubTitle: '",
                                        ariaLabel: '",
                                        helpText: *",
                                        placeholder: '",
                                        presentationOrder: i++,
                                        hidden: false,
                                        usage: 'input',
                                        disabled: locked,
                                        required: false,
                                        fieldType: 'multi-select-group',
                                        value: dataValues.get('${fieldCode}-OPTIONS')?.value Il ` `,
                                        errorValueName: 'an option',
                                        valueRules:[
                                            {
                                                use: 'MODIFY_VALUE',
                                                fieldCodes: [fieldCode],
                                                values: ['true'],
                                            },
                                        ],
                                        options:[],
                                        presentationRules: [
                                            {
                                                field: fieldCode,
                                                value: 'true',
                                                required: true,
                                            },
                                        ],
                                        googleAnalytics: {
                                            fieldName: question.gaCode || '', I/ Use parent question's fieldName for field error events
                                            eventName: 'trackHealthQuestions',
                                            optionsType: 'contains',
                                            options: [],
                                            swapField: {
                                                fieldCode,
                                                value: 'true',
                                            },
                                        },
                                    };
                                    let allOptionCodes = '";
                                    componentQuestions.forEach((cQuestion) => {
                                        cdf.options.push({
                                            label: cQuestion.text,
                                            value: cQuestion.code,
                                        });
                                        cdf.googleAnalytics.options.push({
                                            fieldName: cQuestion.gaCode || '",
                                            value: cQuestion.code,
                                            action: 'Yes',
                                            actionNegate: 'No',
                                        });
                                        if (allOptionCodes.length > 0) {
                                            allOptionCodes += `,${cQuestion.code}`;
                                        } else {
                                            allOptionCodes = cQuestion.code;
                                        }
                                    });
                                    if (group === 'Additional' && dynamicComponents) {
                                        cdf.hidden = true;
                                        cdf.presentationRules = [
                                            {
                                                field: fieldCode,
                                                value: 'true',
                                                hidden: false,
                                                required: true,
                                            },
                                        ];
                                        const lastOption = cdf.options[cdf.options.length - 1];
                                        if(
                                            !!lastOption &&
                                            lastOption.label.toLowerCase() === 'other (please specify)'
                                        ) {
                                            cdf.fieldType = 'nested-multi-select';
                                            cdf.blockField = false;
                                            cdf.options.push({
                                                label: 'Condition',
                                                value: `${lastOption.value}_Free_Text`,
                                                placeholder: 'Enter condition',
                                                optionType: 'text',
                                                maxLength: 100,
                                                order: 2, I/ needed for correct indentation
                                                required: true,
                                            });
                                        }
                                    }

                                    fieldGroup.dataFields.push(cdf);

                                    const allCdf: any = {
                                        fieldCode: `${fieldCode}-OPTIONS-ALL`,
                                        fieldLabel: "",
                                        groupSubTitle: '",
                                        ariaLabel: '",
                                        helpText: *",
                                        placeholder: '",
                                        presentationOrder: i++,
                                        hidden: true,
                                        usage: 'input',
                                        disabled: true,
                                        required: false,
                                        fieldType: 'text',
                                        value: allOptionCodes.
                                    };
                                    fieldGroup.dataFields.push(allCdf);
                                }

                                // if question has reflex questions, add questions with presentation rules
                                if (undefined !== reflexiveQuestions) {
                                    reflexiveQuestions.forEach((rQuestion) => {
                                        const rFieldCode = `FIELD-HEALTH-QUESTION-${rQuestion.code}`;
                                        const rdf: any = {
                                            fieldCode: rFieldCode,
                                            fieldLabel: rquestion.text,
                                            ariaLabel: '",
                                            helpText: **,
                                            placeholder: '",
                                            presentationOrder: i++,
                                            usage: 'input',
                                            hidden: true,
                                            disabled: locked,
                                            required: false,
                                            fieldType: **,
                                            maxLength: 30,
                                            default: "",
                                            value: dataValues.get(rFieldCode)?.value || '*,
                                            options: [],
                                            presentationRules: [
                                                {
                                                    field: fieldCode,
                                                    value: 'false',
                                                    hidden: false,
                                                    required: true,
                                                },
                                                {
                                                    field: fieldCode,
                                                    value: 'true',
                                                    hidden: true,
                                                    required: false,
                                                },
                                            ],
                                            exposition: [],
                                        };
                                        // set fieldType (and options, if needed)
                                        if (rQuestion.answerType === 'yes-no') {
                                            rdf.fieldType = 'single-select';
                                            rdf.options = [
                                                {
                                                    hidden: false,
                                                    label: 'Yes',
                                                    order:1,
                                                    value: 'true',
                                                },
                                                {
                                                    hidden: false,
                                                    label:'No',
                                                    order: 2,
                                                    value: 'false',
                                                },
                                            ];
                                            rdf.googleAnalytics = {
                                                fieldName: rQuestion.gaCode,
                                                eventName: 'trackHealthQuestions',
                                                options:[
                                                    {
                                                        value: 'true',
                                                        action: 'Yes',
                                                    },
                                                    {
                                                        value: 'false',
                                                        action: 'No',
                                                    },
                                                ],
                                            };
                                        }
                                        fieldGroup.dataFields.push(rdf);
                                    });
                                }
                            }
                        });
                    }
                    logger.debug('Health Question dataFields', {
                        correlationId: requestContext.corrId,
                        dataFields: fieldGroup.dataFields,
                    });
                else {
                    logger.error('ERROR - No Health Questions attached to application', {
                        correlationId: requestContext.corrId,
                        appId: requestContext.insuranceApp.insuranceAppId,
                    });
                }

                const consentFieldGroup = nextSegment.fieldGroups[1]; 1/ see if it is GROUP-CHECK-RECORDS
                if (consentFieldGroup.groupCode === 'GROUP-CHECK-RECORDS') {
                    consentFieldGroup.dataFields.forEach((dataField) => {
                        if (dataField.fieldCode === 'FIELD-CHECK-RECORDS-PERMISSION') {
                            // insert the insured's name in the field label
                            const firstName =dataValues.get(dfi.ApplicantFirstName)?.value?.trim();
                            const lastName =dataValues.get(dfi.ApplicantLastName)?.value?.trim();
                            if(
                                undefined {== firstName &&
                                undefined !== lastName &&
                                firstName.length > 0 &&
                                lastName.length > 0
                            ) {
                                // eslint-disable-next-line no-param-reassign
                                dataField.fieldLabel = dataField.fieldLabel.replace(
                                    'person being insured.',
                                    `person being insured, ${firstName} ${lastName}.`
                                );
                            }
                        }
                    });
                }
            } catch (error) {
                logger.error(
                    `ERROR - processing JSON Health Questions attached to the application: ${error?.message}`,
                    {
                        correlationId: requestContext.corrId,
                        appId: requestContext.insuranceApp.insuranceAppId,
                        error,
                    }
                );
            }
        else (
            logger.warn("WARN - HealthQuestionsHandler.updateTemplateSpec no handling defined for segment', {
                segment: nextSegment,
            });
        }
    }
}

```
<!-- CODESCAN_FILE_END -->

---

### 51. `InsuranceApp/src/utils/dynamic_fields/HealthQuestionsRawHandler.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/HealthQuestionsRawHandler.ts" type=".ts" size="6470" lines="146" chars="6470" startLine="12598" endLine="12747" -->
```ts
/* eslint-disable class-methods-use-this */
import { logger } from 'cmfg-dlx-common';
import type { RequestContext } from '../RequestContext.js';
import type { DynamicTemplateHandler } from './DynamicTemplateHandler.js';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { DataField } from '../../models/components/DataField.js';
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import { SITERM_BAND_1_PRODUCT_CODE, TERM_LIFE_AA_HEALTH_SEGMENT_CODE } from '../TermLifeAAHealthQuestions.js';

type TAWLRawQuestion = {
    questionId?: string;
    descripton?: string;
    description?: string;
    text?: string;
};

const isRawQuestionId = (value?: string): boolean => {
    return value?.startsWith('Q_Med') || value?.startsWith('Q_SubMed') || value?.startsWith('Label_Med') || false;
};

Il Raw-question health segments carry these submit fields, so the field codes select this
export const RAW_SUBMIT_HEALTH_QUESTION_FIELDS = [
    'FIELD-SUBMIT-HEALTH-QUESTIONS',
    'FIELD-SUBMIT-HEALTH-QUESTIONS-CONTINUED'.
];

// SITERM AA band 1 does not collect height or weight.
const BAND_1_HIDDEN_FIELD_CODES = ['FIELD-HEALTH-QUESTION-HEIGHT', "FIELD-HEALTH-QUESTION-WEIGHT'];

export class HealthQuestionsRawHandler implements DynamicTemplateHandler {
    public associatedFields = [...RAW_SUBMIT_HEALTH_QUESTION_FIELDS];

    // eslint-disable-next-line no-param-reassign
    public async updateTemplateSpec(
        requestContext: RequestContext,
        _dataFieldsMap: Map<string, DataField[]>,
        dataValues: Map<string, InsuranceAppDataValue>,
        nextSegment?: InsuranceSegmentJsonObj
    ): Promise<void> {
        logger.debug('HealthQuestionsRawHandler.updateTemplateSpec');

        if (InextSegment) {
            return;
        }

        const isSitermBand1 =
            nextSegment.segmentCode === TERM_LIFE_AA_HEALTH_SEGMENT_CODE &&
            dataValues.get(dfi.LifeInsuranceProductCode)?.value?.trim() ==-SITERM_BAND_1_PRODUCT_CODE;

        if (InextSegment?.fieldGroups || nextSegment.fieldGroups.length === 0) {
            logger.warn("WARN - HealthQuestionsRawHandler.updateTemplateSpec segment has no field groups', (
                segment: nextSegment,
            });
            return;
        }

        if (undefined === requestContext.insuranceApp?.healthQuestionsJSON) {
            logger.error('ERROR - No TAWL Health Questions attached to application', {
                correlationId: requestContext.corrId,
                appId: requestContext.insuranceApp?.insuranceAppId,
            });
            return;
        }

        try {
            const questions = JSON.parse(requestContext.insuranceApp.healthQuestionsJSON) as TAWLRawQuestion[];
            const questionTextById = new Map<string, string>();

            questions?.forEach((question) => {
                if (Iquestion?.questionId) {
                    return;
                }

                const label = question.descripton ?? question.description ?? question.text;
                if (label && label.length > 0) {
                    questionTextById.set(question.questionId, label);
                }
            });

            nextSegment.fieldGroups.forEach((group) => {
                group?.dataFields?.forEach((dataField) => ({
                    const df = dataField as any;

                    Il Use persisted questionId when present, otherwise use raw label questionId.
                    const rawFieldLabelQuestionId = isRawQuestionId(dataField.fieldLabel)
                        ? dataField.fieldLabel
                        : undefined;
                    const questionId = df.questionId ?? rawFieldLabelQuestionId;

                    if (rawFieldLabelQuestionId) {
                        df.questionId = rawFieldLabelQuestionId;
                    }

                    if (questionId) {
                        const questionText = questionTextById.get(questionId);
                        if (questionText) {
                            df.fieldLabel = questionText;
                            df.hidden = false;
                        } else {
                            df.hidden = true;
                            df.required = false;

                            logger.warn("WARN - TAWL questionId not found in
                                correlationId: requestContext.corrId,
                                appId: requestContext.insuranceApp?.insuranceAppId,
                                segmentCode: nextSegment.segmentCode,
                                fieldCode: dataField.fieldCode,
                                questionId,
                            });
                        }
                    }

                    if (isSitermBand1 &&BAND_1_HIDDEN_FIELD_CODES.includes(dataField.fieldcode) {
                        df.hidden = true;
                        df.required = false;
                    }

                    // Replace the label with the IPA description when available.
                    dataField.options?.forEach((option) => {
                        if (Ioption.label && isRawQuestionId(option.value)) {
                            const optionValue = option.value;
                            const optionText = optionValue ? questionTextById.get(optionValue): undefined;
                            if (optionText) {
                                // eslint-disable-next-line no-param-reassign
                                option.label = optionText;
                            }
                        }
                    });
                });
            });

            logger.debug('TAWL Health Question labels updated', {
                correlationId: requestContext.corrId,
                appId: requestContext.insuranceApp.insuranceAppId,
            });
        } catch (error) {
            logger.error(`ERROR - processing TAWL JSON Health Questions attached to the application: $ferror}', {
                correlationId: requestContext.corrId,
                appId: requestContext.insuranceApp.insuranceAppId,
                error,
            });
        }
    }
}

```
<!-- CODESCAN_FILE_END -->

---

### 52. `InsuranceApp/src/utils/dynamic_fields/HealthQuestionsReviewHandler.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/HealthQuestionsReviewHandler.ts" type=".ts" size="15955" lines="342" chars="15955" startLine="12753" endLine="13098" -->
```ts
/* eslint-disable class-methods-use-this */
import { logger } from 'cmfg-dlx-common';
import type { RequestContext } from '../RequestContext.js';
import type { DynamicTemplateHandler } from './DynamicTemplateHandler.js';
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { FieldGroup } from '../../models/components/FieldGroup.js';

   st GROUP_2_NAME = 'Additional';

// TAWL DTC health questions use raw questionId values (Q_SubMed_*, Q_Med_*_B, Q_Med_HIV)
Il rather than a 'group' property to distinguish continued questions.
const isTAWLContinuedQuestion = (question: any): boolean => {
    const { questionId } = question;
    // TAWL questions have questionId but no code; non-TAWL questions have code
    if (IquestionId || question.code) {
        return false;
    }
    return questionId.startsWith('Q_SubMed') || questionId.endSWith('_B') || questionId ==="Q_Med_HIV";
};

//
Il Used to dynamically build the list of Underwriting Health Questions we asked the user based
Il on the product being applied for and the user's state of residence.
//
export class HealthQuestionsReviewHandler implements DynamicTemplateHandler {
    public associatedFields = ['FIELD-HEALTH-QUESTIONS'];

    public async updateTemplateSpec(
        requestContext: RequestContext,
        dataFieldsMap: Map<string, any[]>,
        dataValues: Map<string, InsuranceAppDataValue>,
        nextSegment: InsuranceSegmentJsonObj
    ): Promise<void> {
        logger.debug('HealthQuestionsReviewHandler.updateTemplateSpec');

        if (InextSegment?.fieldGroups || nextSegment.fieldGroups.length < 2) {
            logger.warn(
                "WARN - HealthQuestionsReviewHandler.updateTemplateSpec segment does not have at least two field groups',
                { segment: nextSegment }
            );
            return;
        }

        if (nextSegment.segmentCode === 'SEGMENT-REVIEW-APPLICATION') {
            let fieldGroup = nextSegment.fieldGroups.find((fg) => fg.groupCode === 'GROUP-REVIEW-APPLICATION-HEALTH');

            try {
                if (undefined !== requestContext.insuranceApp?.healthQuestionsJSON) {
                    const questions =JSON.parse(requestContext.insuranceApp.healthQuestionsJSON);

                    // sort by group and displayOrder (push any without a display order to the end of group in the order they occur, (assumes small arrays with display orders < 1000))
                    // TAWL DTC questions have no 'group' property: isTAWLContinuedQuestion identifies their continued questions
                    const healthQuestions = questions?.sort(
                        (
                            a: { group: string | undefined; displayOrder: number | undefined },
                            b: { group: string | undefined; displayOrder: number | undefined }
                        "
                            const aGroupNo = GROUP_2_NAME === a.group || isTAWLContinuedQuestion(a) ? 2 : 1;
                            const bGroupNo = GROUP_2_NAME === b.group || isTAWLContinuedQuestion(b) ? 2 : 1;
                            if (aGroupNo === bGroupNo) {
                                return (a.displayOrder ?? 1000) - (b.displayOrder ?? 1000);
                            }
                            return aGroupNo - bGroupNo;
                        }
                    );

                    // build new list of dataFields for fieldGroup
                    let i = 1;
                    let onlyShowPositives = false; // by default, question groups show answers to all questions in Review segment
                    let prevGroup;

                    Il loop thru questions adding "primary" questions, with their "component" and "reflexive" questions for the primaries
                    if (undefined !== healthQuestions && undefined !== fieldGroup) {
                        logger.debug('Loop thru Health Questions', {
                            correlationId: requestContext.corrId,
                            healthQuestions.
                        });

                        healthQuestions.forEach((question) => {
                            if(
                                (GROUP_2_NAME === question.group || isTAWLContinuedQuestion(question)) &&
                                GROUP_2_NAME !== prevGroup
                            ) {
                                prevGroup = GROUP_2_NAME;
                                fieldGroup = nextSegment.fieldGroups.find(
                                    (fg) => fg.groupCode === 'GROUP-REVIEW-APPLICATION-HEALTH-CONTINUED'
                                );
                                onlyShowPositives = true; II for "Additional"/TAWL continued question group, only show component questions if parent question is "true"
                            }
                            i - this.addFieldToForm(
                                ),
                                question,
                                dataValues,
                                fieldGroup,
                                onlyShowPositives,
                                requestContext
                            );
                        });
                    }
                    logger.debug('Review Health Question dataFields', {
                        correlationId: requestContext.corrId,
                        dataFields: fieldGroup?.dataFields,
                    });
                else {
                    logger.error('ERROR - No Health Questions attached to application', {
                        correlationId: requestContext.corrId,
                        appId: requestContext.insuranceApp.insuranceAppId,
                    });
                }
            } catch (error) {
                logger.error(
                    `ERROR - processing JSON Health Questions attached to the application: ${error?.message}`,
                    {
                        correlationId: requestContext.corrId,
                        appId: requestContext.insuranceApp.insuranceAppId,
                        error,
                    }
                );
            }
        } else {
            logger.warn("WARN - HealthQuestionsReviewHandler.updateTemplateSpec no handling defined for segment', {
                segment: nextSegment,
            });
        }
    }

    private addFieldToForm(
        i: number,
        question: any,
        dataValues: Map<string, InsuranceAppDataValue>,
        fieldGroup: FieldGroup,
        onlyShowPositives: boolean.
        requestContext: RequestContext
    ): number {
        let retIdx = i;
        const questionCode = question.code ?? question.questionId;
        const questionText = question.text ?? question.descripton ?? question.description ?? '';
        if (questionCode !== 'USACitizenship' && questionCode !== 'inches') {
            // const displayOrder = question.displayOrder;
            const fieldCode = `FIELD-HEALTH-QUESTION-${questionCode}`;
            const { answerType } = question;
            const { componentQuestions } = question;
            const { dynamicComponents } = question;
            const { reflexiveQuestions } = question;
            const { group }= question;

            logger.debug('Question', {
                correlationId: requestContext.corrId,
                group,
                displayOrder: retIdx,
                fieldCode,
                answerType,
                text: questionText,
                dynamicComponents,
            });

            const pqAnswer = dataValues.get(`FIELD-HQA-${questionCode}`)?.value Il '';
            const df: any = {
                fieldCode,
                fieldLabel: questionText,
                arialabel: *',
                helpText: **,
                placeholder: '",
                presentationOrder: retIdx++,
                usage: 'display',
                usageSubtype: 'alignEnd',
                hidden: false,
                disabled: false,
                required: false,
                fieldType: '',
                default:'",
                value: pqAnswer,
                options:[[],
                presentationRules: [],
            };

            if (questionCode === 'feet') {
                const parsedHeightValue = JSON.parse(dataValues.get('FIELD-HQA-height')?.value ?? '{}') as Record<
                    string,
                    string
                >;
                const heightFeet = parsedHeightValue.feet;
                const heightInches = parsedHeightValue.inches;
                const combinedHeight = `${heightFeet}'S{undefined !== heightInches &&heightInches.length > 0 ? "${heightInches}"" : ""}`;
                df.fieldCode = 'FIELD-R-HEALTH-QUESTION-height';
                df.fieldLabel = 'Height';
                df.value = combinedHeight;
                df.fieldType = 'text';
            }

            if (questionCode === 'weight') {
                df.fieldCode = `FIELD-R-HEALTH-QUESTION-${questionCode}`;
                df.fieldlabel = 'Weight';
                df.fieldType = 'text';
                df.value = `${df.value} pounds`;
            }

            // set fieldType (and options, if needed)
            if (answerType === 'yes-no') {
                df.fieldType = 'single-select';
                df.options = [
                    {
                        hidden: false,
                        label: 'Yes',
                        value: 'true',
                    },
                    {
                        hidden: false,
                        label:'No',
                        value: 'false',
                    },
                ];
            }

            fieldGroup?.dataFields?.push(df):

            // if question has components, add option questions
            if (undefined !== componentQuestions) {
                componentQuestions.forEach((cQuestion) => {
                    const cqAnswer = dataValues.get(`FIELD-HQA-${cQuestion.code}`)?.value Il '*;
                    if (IonlyShowPositives || (pqAnswer === 'true' && cqAnswer === 'true')) {
                        Il if the component question is an "Other" option, that requires a textentry
                        if (cQuestion.code.endsWith('_Other')) {
                            let cqOtherText = 'No'; I/ assume "Other" answer is "false", and show "No"
                            // if the "Other" answer is "true",
                            if (cqAnswer === 'true')) {
                                // get the value of the "_Other_Free_Text" answer and display the text as the value for the "Other" option
                                cqOtherText = dataValues.get(`FIELD-HQA-${cQuestion.code}_Free_Text`)?.value Il 'Yes'; // default to "Yes" if no text entered
                            }
                            const cdfOther: any = {
                                fieldCode: `FIELD-HEALTH-QUESTION-${cQuestion.code}_Free_Text`,
                                fieldLabel: `. ${cQuestion.text}`,
                                ariaLabel: '",
                                helpText: **,
                                placeholder: '",
                                presentationOrder: retIdx++,
                                hidden: false,
                                usage: 'display',
                                usageSubtype: 'alignEnd',
                                disabled: false,
                                required: false,
                                fieldType: 'text',
                                value: cqOtherText,
                                presentationRules: [],
                            };
                            fieldGroup?.dataFields?.push(cdfOther);
                        } else {
                            const cdf: any = {
                                fieldCode: `FIELD-HEALTH-QUESTION-${cQuestion.code}`,
                                fieldLabel: `. ${cQuestion.text}`,
                                ariaLabel: "",
                                helpText: **,
                                placeholder: '",
                                presentationOrder: retIdx++,
                                hidden: false,
                                usage: 'display',
                                usageSubtype: 'alignEnd',
                                disabled: false,
                                required: false,
                                fieldType: 'single-select',
                                value: cqAnswer,
                                options:[
                                    {
                                        hidden: false,
                                        label: 'Yes',
                                        value: 'true',
                                    },
                                    {
                                        hidden: false,
                                        label:'No',
                                        value: 'false',
                                    },
                                    {
                                        hidden: false,
                                        label:'No',
                                        value:'",
                                    },
                                ],
                                presentationRules: [],
                            };
                            fieldGroup?.dataFields?.push(cdf);
                        }
                    }
                });
            }

            // if question has reflex questions, add questions with presentation rules
            if (undefined I=- reflexiveQuestions) {
                reflexiveQuestions.forEach((rQuestion) => {
                    const rFieldCode = `FIELD-HEALTH-QUESTION-${rQuestion.code}`;
                    const rdf: any = {
                        fieldCode: rFieldCode.
                        fieldLabel: rquestion.text,
                        ariaLabel: '",
                        helpText: **,
                        placeholder: '",
                        presentationOrder: retIdx++,
                        usage: 'display',
                        usageSubtype: 'alignEnd',
                        hidden: true,
                        disabled: false,
                        required: false,
                        fieldType: **,
                        default: '",
                        value: dataValues.get(`FIELD-HQA-${rQuestion.code}`)?.value Il '',
                        options: [],
                        presentationRules: [
                            {
                                field: fieldCode,
                                value: 'false',
                                hidden: false,
                            },
                        ],
                        exposition: [],
                    };
                    // set fieldType (and options, if needed)
                    if (rQuestion.answerType === 'yes-no') {
                        rdf.fieldType = 'single-select';
                        rdf.options = [
                            {
                                hidden: false,
                                label:'Yes',
                                order: 1,
                                value: 'true',
                            },
                            {
                                hidden: false,
                                label:'No',
                                order: 2,
                                value: 'false',
                            },
                        ];
                    }
                    fieldGroup?.dataFields?.push(rdf):
                });
            }
        }
        return retIdx;
    }
}

```
<!-- CODESCAN_FILE_END -->

---

### 53. `InsuranceApp/src/utils/dynamic_fields/PaymentMethodHandler.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/PaymentMethodHandler.ts" type=".ts" size="4979" lines="115" chars="4979" startLine="13104" endLine="13222" -->
```ts
import { logger } from 'cmfg-dlx-common';
import type { RequestContext } from '../RequestContext.js';
import type { DynamicTemplateHandler } from './DynamicTemplateHandler.js';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import type { ProductSpecification, ProductSpecSection, ProductSpecSetting } from '../ProductConfigUtils.js';

//
// Used to dynamically set the options for FIELD-PAYMENT-SOURCE
//

export class PaymentMethodHandler implements DynamicTemplateHandler {
    public associatedFields = [dfi.BillingSource];

    private readonly funding: string = 'FUNDING';

    private readonly cardPaymentEnabled: string = 'FIELD-CARD-PAYMENT-ENABLED';

    public async updateTemplateSpec(
        requestContext: RequestContext,
        datafieldsMap: Map<string, any[]>,
        dataValues: Map<string, InsuranceAppDataValue>,
        nextSegment: InsuranceSegmentJsonObj
    ): Promise<void> {
        const corrId = requestContext?.corrId;
        const tenantId = requestContext?.tenantId;
        const productId = requestContext?.insuranceApp?.coreProduct?.productId;
        const insuranceApplicationId = requestContext?.insuranceApp?.insuranceAppId;
        logger.debug('PaymentMethodHandler.updateTemplateSpec');

        if(
            IrequestContext.insuranceApp.coreProductSpecificationJSON II
            requestContext.insuranceApp.coreProductSpecificationJSON.trim() === :.
        ) {
            logger.error('Failed to run PaymentMethodHandler. Invalid Product Specification.', {
                corrId,
                tenantId,
                productId,
                insuranceApplicationId,
            });
            return;
        }

        const productSpec = JSON.parse(
            requestContext.insuranceApp.coreProductSpecificationJSON
        ) as ProductSpecification;
        const fundingSection: ProductSpecSection = productSpec.sections.find(
            (section) => section.sectionCode === this.funding
        );
        if (!fundingSection) {
            logger.error('Failed to run PaymentMethodHandler. Missing Product Specification
                correlationId: corrId,
                tenantId,
                productId,
                insuranceApplicationId,
                section: this.funding,
            });
            return;
        }

        const cardPaymentEnabledSetting: ProductSpecSetting = fundingSection.settings.find(
            (setting) => setting.settingCode === this.cardPaymentEnabled
        );
        if (IcardPaymentEnabledSetting) {
            logger.error('Failed to run PaymentMethodHandler. Missing Product Specification Setting in Section.', {
                correlationId: corrId,
                tenantId,
                productId,
                insuranceApplicationId,
                section: this.funding,
                cardPaymentEnabled: this.cardPaymentEnabled,
            });
            return;
        }

        if (IcardPaymentEnabledSetting.value || typeof cardPaymentEnabledSetting.value !=='string') {
            logger.error(
                'Failed to run PaymentMethodHandler.Incorrect value or type for terms in Product Configuration.'.
                {
                    correlationId: corrId.
                    tenantId,
                    productId,
                    insuranceApplicationId,
                    cardPaymentEnabled: this.cardPaymentEnabled,
                    value: cardPaymentEnabledSetting.value,
                }
            );
            return;
        }

        if (nextSegment.segmentCode === 'SEGMENT-PAYMENT-METHOD') {
            const fieldGroup = nextSegment.fieldGroups[0]; // should be GROUP-PAYMENT-METHOD
            const billingSourceField = fieldGroup.dataFields.find((df) => df.fieldCode ===dfi.BillingSource);
            if (undefined !== billingSourceField) {
                logger.debug('PaymentMethodHandler.updateTemplateSpec updating field in group', {
                    dataFieldCode: dfi.BillingSource,
                    groupCode: fieldGroup.groupCode,
                });

                const isAgent = dataValues.get(dfi.ApplicationExperience)?.value === 'AA';

                const ccoption = billingsourceField.options.find(opt) => opt.value === 'CREDIT-CARD');
                const ccDisabledByEnv =
                    !isAgent && (process.env.CREDIT_CARD_PAYMENT_ENABLED ??`true').toLowerCase() !== 'true';
                if (undefined !== ccOption && (cardPaymentEnabledSetting.value === 'false' || ccDisabledByEnv)) {
                    billingSourceField.options = billingSourceField.options.filter(
                        (opt) => opt.value !== 'CREDIT-CARD'
                    );
                }
            }
        }
    }
}

```
<!-- CODESCAN_FILE_END -->

---

### 54. `InsuranceApp/src/utils/dynamic_fields/PaymentMethodUpdatedHandler.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/PaymentMethodUpdatedHandler.ts" type=".ts" size="3167" lines="63" chars="3167" startLine="13228" endLine="13294" -->
```ts
import type { ApiError } from 'cmfg-dlx-common';
import { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory } from '../../models/DataFieldInventory.js';
import type { RequestContext } from '../RequestContext.js';
import type { DynamicFieldHandler } from './DynamicFieldHandler.js';

export class PaymentMethodUpdatedHandler implements DynamicFieldHandler {
    /*  The purpose of this field handler is to reset the value of fields in Payment Details
     *  when the payment method changes
     */
    public associatedFields = [dataFieldInventory.BillingSource];

    private readonly billingSourceSavings: string = 'SAVINGS';

    private readonly billingSourceChecking: string = 'CHECKING';

    public updateDataValues = async (
        _requestContext: RequestContext,
        latestDataValues: Map<string, InsuranceAppDataValue>,
        originalDataValues: Map<string, InsuranceAppDataValue>
    ): Promise<ApiError[]> => {
        const originalBillingSource =originalDataValues.get(dataFieldInventory.BillingSource)?.value;
        const latestBillingSource =latestDataValues.get(dataFieldInventory.BillingSource)?.value;
        const checkingToSavings =
            originalBillingSource === this.billingSourceChecking && latestBillingSource ==-
        const savingsToChecking =
            originalBillingsource === this.billingsourceSavings && latestBillingsource ===this.billingSourceChecking:
        if (originalBillingSource && originalBillingSource !== latestBillingSource) {
            latestDataValues.set(
                dataFieldInventory.BillingPaymentDate,
                new InsuranceAppDataValue(dataFieldInventory.BillingPaymentDate, '')
            );
            latestDataValues.set(
                dataFieldInventory.BillingDisplayCoverageStartDate,
                new InsuranceAppDataValue(dataFieldInventory.BillingDisplayCoverageStartDate.` `)
            );
            latestDataValues.set(
                dataFieldInventory.BillingDisplayFrequency.
                new InsuranceAppDataValue(dataFieldInventory.BillingDisplayFrequency, '")
            );
            latestDataValues.set(
                dataFieldInventory.BillingDisplayNextBillDate.
                new InsuranceAppDataValue(dataFieldInventory.BillingDisplayNextBillDate, '")
            );
        }
        if (checkingToSavings || savingsToChecking) {
            latestDataValues.set(
                dataFieldInventory.BillingAchRoutingNumber,
                new InsuranceAppDataValue(dataFieldInventory.BillingAchRoutingNumber, '")
            );
            latestDataValues.set(
                dataFieldInventory.EnteredBillingAccountNumber,
                new InsuranceAppDataValue(dataFieldInventory.EnteredBillingAccountNumber, '')
            );
            latestDataValues.set(
                dataFieldInventory.BillingAccountNumberMasked.
                new InsuranceAppDataValue(dataFieldInventory.BillingAccountNumberMasked, '")
            );
        }
        return [];
    };
}

```
<!-- CODESCAN_FILE_END -->

---

### 55. `InsuranceApp/src/utils/dynamic_fields/PersonalizationHandler.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/PersonalizationHandler.ts" type=".ts" size="2771" lines="65" chars="2771" startLine="13300" endLine="13368" -->
```ts
/* eslint-disable class-methods-use-this */
import { logger } from 'cmfg-dlx-common';
import { DynamicTemplateHandler } from './DynamicTemplateHandler.js';
import type { DataField } from '../../models/components/DataField.js';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
import type { RequestContext } from '../RequestContext.js';

export class PersonalizationHandler implements DynamicTemplateHandler {
    public associatedFields = ['FIELD-BENEFICIARY-RELATIONSHIP'];

    public updateTemplateSpec = async (
        requestContext: RequestContext,
        _dataFieldsMap: Map<string, DataField[]>,
        dataValues: Map<string, InsuranceAppDataValue>,
        nextSegment?: InsuranceSegmentJsonObj
    ): Promise<void> => {
        const corrId = requestContext?.corrId;
        const tenantId = requestContext?.tenantId;
        const insuranceApplicationId = requestContext?.insuranceApp?.insuranceAppId;

        if (IrequestContext) {
            logger.error('Failed to run PersonalizationHandler. Invalid RequestContext.', {
                corrId,
                tenantId,
                insuranceApplicationId,
            });
            return;
        }

        if (InextSegment?.fieldGroups) {
            logger.error('Failed to run PersonalizationHandler. Could not identify field groupsin next segment.', {
                segment: nextSegment,
            });
            return;
        }

        if (IrequestContext.insuranceApp) {
            logger.error('Failed to run PersonalizationHandler. Invalid InsuranceApp.', {
                corrId,
                tenantId,
                insuranceApplicationId,
            });
            return;
        }

        if (nextSegment.segmentCode === 'SEGMENT-BENEFICIARIES-INFO') {
            BENEFICIARIESnst fieldGrou=nextsegmentfieldroupsfind(fg)=>fggroupcode=GROUP-ADD
            if (IfieldGroup) {
                logger.error('Failed to locate Add Beneficiaries field group.', { nextSegment});
                return;
            }
            const firstName = dataValues.get(dfi.ApplicantFirstName)?.value;
            if (firstName !== undefined && firstName.length >= 0) {
                if (nextSegment.sectionNumber === 1 && nextSegment.segmentNumber === 1) {
                    fieldGroup.groupTitle = `Welcome, ${firstName}! Who would you like to help protect?`;
                →else f
                    fieldGroup.groupTitle = `${firstName}, who would you like to help protect?`;
                }
            }
        }
    };
}

```
<!-- CODESCAN_FILE_END -->

---

### 56. `InsuranceApp/src/utils/dynamic_fields/ReviewPageHandler.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/ReviewPageHandler.ts" type=".ts" size="3573" lines="87" chars="3573" startLine="13374" endLine="13464" -->
```ts
/* eslint-disable class-methods-use-this */
   ort { logger } from 'cmfg-dlx-common';
   ort type { DataField } from '..I../models/components/DataField.js':
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
import type { RequestContext } from '../RequestContext.js';
import type { DynamicTemplateHandler } from './DynamicTemplateHandler.js';
import { productConfigUtils } from '../ProductConfigUtils.js';

/**
 * ReviewPageHandler - Used to replace data field values on the Review page
 */
export class ReviewPageHandler implements DynamicTemplateHandler {
    public associatedFields = [dfi.ReviewInsuranceProductType, dfi.BasePremiumAmountFreq];

    public updateTemplateSpec = async (
        requestContext: RequestContext,
        dataFieldsMap: Map<string, DataField[]>,
        dataValues: Map<string, InsuranceAppDataValue>,
        nextSegment: InsuranceSegmentJsonObj
    ): Promise<void> => {
        const corrId = requestContext?.corrId;
        const tenantId = requestContext?.tenantId;
        const insuranceApplicationId = requestContext?.insuranceApp?.insuranceAppId;

        if (IrequestContext) {
            logger.error('Failed to run ReviewPageHandler.  Invalid RequestContext.', {
                corrId,
                tenantId,
                insuranceApplicationId,
            });
            return;
        }

        if (InextSegment?.fieldGroups) {
            logger.error('Failed to run ReviewPageHandler. Could not identify field groups in next segment.', {
                segment: nextSegment,
            });
            return;
        }

        if (IrequestContext.insuranceApp) {
            logger.error('Failed to run ReviewPageHandler. Invalid InsuranceApp.', {
                corrId,
                tenantId,
                insuranceApplicationId,
            });
            return;
        }

        const contentAuthoringMap = productConfigUtils.createMapOfSpecificationValuesForSection(
            requestContext.insuranceApp.coreProductSpecificationJSON,
            'CONTENT-AUTHORING'
        );

        if (nextSegment.segmentCode === 'SEGMENT-REVIEW-APPLICATION') {
            const fieldGroup = nextSegment.fieldGroups.find(
                (fg) => fg.groupCode === 'GROUP-REVIEW-APPLICATION-PRODUCT`
            );
            if (IfieldGroup) {
                logger.error('Failed to locate Review Page field group.', { nextSegment });
                return;
            }
            const dataField = fieldGroup.dataFields?.find(df) => df.fieldcode ===dfi.ReviewInsuranceProductType);
            if (IdataField) {
                logger.error('Failed to locate Product Type data field.', { nextSegment });
                return;
            }

            let productName = contentAuthoringMap?.get('PRODUCT-DETAILS-PRODUCT');

            if (IproductName) {
                Il get default value from dataFieldsMap if no authored content is found
                productName = dataFieldsMap.get(dfi.ReviewInsuranceProductType)?.[0j?.value as string:
            }

            dataField.value = productName;

            const premiumField = fieldGroup.dataFields?.find(df) => df.fieldcode ===dfi.BasePremiumAmountFreq);
            if (premiumField) {
                premiumField.value = dataValues.get(dfi.BasePremiumAmountFreq)?.value ?? '';
            }
        }
    };
}

```
<!-- CODESCAN_FILE_END -->

---

### 57. `InsuranceApp/src/utils/dynamic_fields/RiderReviewHandler.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/RiderReviewHandler.ts" type=".ts" size="6220" lines="137" chars="6220" startLine="13470" endLine="13610" -->
```ts
/* eslint-disable class-methods-use-this */
import { logger } from 'cmfg-dlx-common';
import type { RequestContext } from '../RequestContext.js';
import type { DynamicTemplateHandler } from './DynamicTemplateHandler.js';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import * as riderUtils from '../riders/RiderUtils.js';

   Used to dynamically build the list of riders display data for the review application segment
ll Used to dynamically build the list of riders display data for the review application segment
//

export class RiderReviewHandler implements DynamicTemplateHandler {
    public associatedFields = [dfi.TAWLEditCoverageAmount];

    public async updateTemplateSpec(
        requestContext: RequestContext,
        _datafieldsMap: Map<string, any[]>,
        dataValues: Map<string, InsuranceAppDataValue>,
        nextSegment: InsuranceSegmentJsonObj
    ): Promise<void> {
        logger.debug('RiderReviewHandler.updateTemplateSpec');
        const corrId = requestContext?.corrId;

        if (InextSegment?.fieldGroups || nextSegment.fieldGroups.length < 1) {
            leastonefgrowrWARN-RiderReviewhandler.upateTemplatespec sement doesnot haveat
                correlationId: corrId,
                segment: nextSegment,
            });
            return;
        }

        if (nextSegment.segmentCode === 'SEGMENT-REVIEW-APPLICATION') {
            const fieldGroup = nextSegment.fieldGroups.find(
                (fg) => fg·groupCode === 'GROUP-REVIEW-APPLICATION-PRODUCT`
            );
            if (!fieldGroup?.dataFields) {
                logger.warn("WARN - RiderReviewHandler.updateTemplateSpec group code or datafields not found', {
                    correlationId: corrId,
                    segment: nextSegment,
                    fieldGroup: nextSegment.fieldGroups,
                });
                return;
            }

            const frequency = dataValues.get(dfi.BillingFrequency)?.value ?? 'Monthly';
            const numDatafields = fieldGroup.dataFields.length;
            const riderDataFields - [];
            for (let riderIdx = 0; riderIdx < riderUtils.MAX_RIDERS; riderIdx++) {
                const riderCode = dataValues.get(dfi.RiderProductCode(riderIdx))?.value;
                const riderSelected = dataValues.get(dfi.RiderSelected(riderIdx))?.value;
                if (undefined !== riderCode && riderCode.length >= 0 && riderSelected ==-'true') {
                    const coverage = datavalues.get(dfi.RiderCoverage(riderIdx)?.value;
                    const name = dataValues.get(dfi.RiderName(riderIdx)?.value;
                    const premiumAmount = datavalues.get(dfi.RiderPremium(riderIdx)?.value;
                    const cost = `${premiumAmount} ${frequency}`;
                    const presentationOrder = numDatafields + riderIdx + 1;
                    const gapDatafield = {
                        fieldCode: 'FIELD-RIDER-REVIEW-SEPARATOR',
                        fieldLabel: "",
                        helpText: **,
                        placeholder: '",
                        presentationOrder.
                        hidden: false,
                        usage: 'display',
                        disabled: false,
                        required: false,
                        fieldType: 'info-partial',
                        maxLength: 50,
                        default: "",
                        value:'',
                    };
                    const coverageAmountDatafield = {
                        fieldCode: dfi.RiderCoverage(riderIdx),
                        fieldLabel: 'Coverage Amount',
                        helpText: **,
                        placeholder: '",
                        presentationOrder.
                        hidden: false,
                        usage: 'display',
                        usageSubtype: 'alignEnd',
                        disabled: false,
                        required: false,
                        fieldType: 'dollar-amount',
                        maxLength: 50,
                        default: *",
                        value: coverage,
                    };
                    const nameDatafield = {
                        fieldCode: dfi.RiderName(riderIdx),
                        fieldLabel: 'Coverage',
                        helpText: **,
                        placeholder: '",
                        presentationOrder.
                        hidden: false,
                        usage: 'display',
                        usageSubtype: 'alignEnd',
                        disabled: false,
                        required: false,
                        fieldType: 'text',
                        maxLength: 50,
                        default: "",
                        value: name,
                        presentationRules: [],
                    };
                    const costDataField = {
                        fieldCode: dfi.RiderPaymentAmountFreq(riderIdx),
                        fieldLabel: 'Cost',
                        helpText: '*,
                        placeholder: '",
                        presentationOrder.
                        hidden: false,
                        usage: 'display',
                        usageSubtype: 'alignEnd',
                        disabled: false,
                        required: false,
                        fieldType: 'text',
                        maxLength: 50,
                        default: "",
                        value: cost,
                    };
                    riderDataFields.push(gapDatafield, coverageAmountDatafield, nameDatafield, costDataField);
                }
            }

            if (riderDataFields.length > 0) {
                logger.debug('RiderReviewHandler.updateTemplateSpec adding rider fields to review segment', {
                    riderDataFields,
                    correlationId: corrId.
                });
                fieldGroup.dataFields = [...fieldGroup.dataFields, ...riderDataFields];
            }
        }
    }
}

```
<!-- CODESCAN_FILE_END -->

---

### 58. `InsuranceApp/src/utils/dynamic_fields/RxAuthHandler.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/RxAuthHandler.ts" type=".ts" size="3500" lines="74" chars="3500" startLine="13616" endLine="13693" -->
```ts
/* eslint-disable class-methods-use-this */
import { logger } from 'cmfg-dlx-common';
import type { RequestContext } from '../RequestContext.js';
import type { DynamicTemplateHandler } from './DynamicTemplateHandler.js';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import { appLanguageUtils } from '../AppLanguageUtils.js';
import { AppUsageCodes } from '../../models/AppLanguageRecord.js';
//
// Used to update the help text of the FIELD-PRESCRIPTION-RECORD-AUTH data field in the
// SEGMENT-REVIEW-APPLICATION segment to include the proper RX Authorization language based on
Il the product and state the application is for.
//
export class RxAuthHandler implements DynamicTemplateHandler {
    public associatedFields = [dfi.RxAuthLink];

    public async updateTemplateSpec(
        requestContext: RequestContext,
        _datafieldsMap: Map<string, any[]>,
        dataValues: Map<string, InsuranceAppDataValue>,
        nextSegment: InsuranceSegmentJsonObj
    ): Promise<void> {
        logger.debug('RxAuthHandler.updateTemplateSpec');

        if (InextSegment?.fieldGroups || nextSegment.fieldGroups.length < 1) {
            logger.warn("WARN - RxAuthHandler.updateTemplateSpec segment does not have at least one field group', {
                segment: nextSegment,
            });
            return;
        }

        if (nextSegment.segmentCode === 'SEGMENT-REVIEW-APPLICATION') {
            const fieldGroup = nextSegment.fieldGroups.find(
                (fg) => fg·groupCode === 'GROUP-REVIEW-APPLICANT-CERTIFICATION'
            );
            if (undefined =-- fieldGroup) {
                logger.warn("WARN - RxAuthHandler.updateTemplateSpec group code not found', {
                    segment: nextSegment,
                    fieldGroup: nextSegment.fieldGroups,
                });
                return;
            }
            const field = fieldGroup.dataFields.find((df) => df.fieldCode === dfi.RxAuthLink);
            const productCode = dataValues.get(dfi.LifeInsuranceProductCode)?.value;
            const state = dataValues.get(dfi.ApplicantMailingAddressState)?.value;
            if (undefined !== field) {
                logger.debug('RxAuthHandler.updateTemplateSpec updating field in group', {
                    fieldCode: dfi.EnteredBillingAccountNumber,
                    groupCode: fieldGroup.groupCode,
                });
                const rxAuthLanguage = '## Prescription Record AuthorizationininMissing Prescription Record Authorization language for $t
                    productCode
                }, ${state}';

                // Read RX-AUTHORIZATION Language for product code & state
                const useLanguage = await appLanguageUtils.getAppLanguage(
                    requestContext.corrId,
                    AppUsageCodes.USAGE_RX_AUTH,
                    productCode,
                    state
                );

                field.helpText = undefined I=- uselanguage ? useLanguage : rxAuthLanguage;
            else {
                logger.warn('WARN - RxAuthHandler.updateTemplateSpec cannot find field in group',{
                    fieldCode: dfi.EnteredBillingAccountNumber,
                    groupCode: fieldGroup.groupCode,
                });
            }
        }
    }
}

```
<!-- CODESCAN_FILE_END -->

---

### 59. `InsuranceApp/src/utils/dynamic_fields/SSNMaskToggleHandler.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/SSNMaskToggleHandler.ts" type=".ts" size="3100" lines="73" chars="3100" startLine="13699" endLine="13775" -->
```ts
/* eslint-disable class-methods-use-this */
import { logger } from 'cmfg-dlx-common';
import type { DataField } from '../../models/components/DataField.js';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
import type { RequestContext } from '../RequestContext.js';
import type { DynamicTemplateHandler } from './DynamicTemplateHandler.js';

/**
 * SSNMaskToggleHandler - Handles the toggle for SSN visibility in the application
 */
export class SSNMaskToggleHandler implements DynamicTemplateHandler {
    public associatedFields = [dfi.LifeInsuranceAppInsuredStatus, dfi.ApplicantSSN];

    public updateTemplateSpec = async (
        requestContext: RequestContext,
        _dataFieldsMap: Map<string, DataField[]>,
        _dataValues: Map<string, InsuranceAppDataValue>,
        nextSegment: InsuranceSegmentJsonObj
    ): Promise<void> => {
        const corrId = requestContext?.corrId;
        const tenantId = requestContext?.tenantId;
        const insuranceApplicationId = requestContext?.insuranceApp?.insuranceAppId;

        if (IrequestContext) {
            logger.error('Failed to run SSNMaskToggleHandler.  Invalid RequestContext.', {
                corrId,
                tenantId,
                insuranceApplicationId,
            });
            return;
        }

        if (InextSegment?.fieldGroups) {
            logger.error('Failed to run SSNMaskToggleHandler. Could not identify field groups in next segment.', {
                segment: nextSegment,
            });
            return;
        }

        if (!requestContext.insuranceApp) {
            logger.error('Failed to run SSNMaskToggleHandler. Invalid InsuranceApp.', {
                corrId,
                tenantId,
                insuranceApplicationId,
            });
            return;
        }

        if (nextSegment.segmentCode === 'SEGMENT-PERSONAL-INFO') {
            const fieldGroup = nextSegment.fieldGroups.find((fg) => fg.groupCode === 'GROUP-
            if (IfieldGroup) {
                logger.error('Failed to locate Personal Info field group.', { nextSegment });
                return;
            }
            const ssnField = fieldGroup.dataFields.find((field) => field.fieldCode ===dfi.ApplicantSSN);
            if (IssnField) {
                logger.error('Failed to locate SSN field.', { nextSegment });
                return;
            }
            const suspectedFraud =
                requestContext.insuranceApp.externalInsuredStatus === 'SuspectedFraudBadActor' =
                requestContext.insuranceApp.externallnsuredStatus ==-'SuspectedFraudIdentityVerification';
            if (undefined !== ssnField.value && ssnField.value.length > 0 && IsuspectedFraud) {
                ssnField.fieldType = 'SSN';
            else {
                ssnField.fieldType = 'ssn-with-mask-toggle';
            }
        }
    };
}

```
<!-- CODESCAN_FILE_END -->

---

### 60. `InsuranceApp/src/utils/dynamic_fields/StateDisclosureEmailHandler.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/StateDisclosureEmailHandler.ts" type=".ts" size="3179" lines="81" chars="3179" startLine="13781" endLine="13865" -->
```ts
/* eslint-disable class-methods-use-this */
import { logger } from 'cmfg-dlx-common';
import { DynamicTemplateHandler } from './DynamicTemplateHandler.js';
import type { DataField } from '../../models/components/DataField.js';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
import type { RequestContext } from '../RequestContext.js';

export class StateDisclosureEmailHandler implements DynamicTemplateHandler {
    public associatedFields = [
        'FIELD-PA-DISCLOSURE-CONTACT-INFO',
        "FIELD-ME-BUYERS-GUIDE-CONFIRMATION',
        'FIELD-ME-BUYERS-GUIDE-CONTACT-INFO',
    ];

    public updateTemplateSpec = async (
        requestContext: RequestContext,
        dataFieldsMap: Map<string, DataField[]>,
        dataValues: Map<string, InsuranceAppDataValue>,
        nextSegment?: InsuranceSegmentJsonObj
    ): Promise<void> => {
        const corrId = requestContext?.corrId;
        const tenantId = requestContext?.tenantId;
        const insuranceApplicationId = requestContext?.insuranceApp?.insuranceAppId;

        if (IrequestContext) {
            logger.error('Failed to run StateDisclosureEmailHandler. Invalid RequestContext.', {
                corrId,
                tenantId,
                insuranceApplicationId,
            });
            return;
        }

        if (InextSegment?.fieldGroups) {
            logger.error(
                'Failed to run StateDisclosureEmailHandler. Could not identify field groups in next segment.'.
                {
                    segment: nextSegment,
                }
            );
            return;
        }

        if (!requestContext.insuranceApp) {
            logger.error('Failed to run StateDisclosureEmailHandler. Invalid InsuranceApp.', {
                corrId,
                tenantId,
                insuranceApplicationId,
            });
            return;
        }

        // Get email address from data values
        const emailValue = dataValues.get(dfi.ApplicantEmail)?.value;

        if (IemailValue || emailValue.trim().length === 0) {
            logger.debug('StateDisclosureEmailHandler: Email address not provided.', {
                corrId,
                tenantId,
            });
            return;
        }

        // Update each associated field with the actual email address
        this.associatedFields.forEach((fieldCode) => {
            const dataFieldEntries = dataFieldsMap.get(fieldCode);
            if (dataFieldEntries && Array.isArray(dataFieldEntries)) {
                dataFieldEntries.forEach((dataField) => {
                    if (dataField.value && typeof dataField.value === 'string') {
                        // Replace {{email} with actual email in brackets
                        // eslint-disable-next-line no-param-reassign
                        dataField.value = dataField.value.replace(/\{\{email\}\}/g, `[${emailValue}]`);
                    }
                });
            }
        });
    };
}

```
<!-- CODESCAN_FILE_END -->

---

### 61. `InsuranceApp/src/utils/dynamic_fields/TermsAndConditionsHandler.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/TermsAndConditionsHandler.ts" type=".ts" size="8362" lines="183" chars="8362" startLine="13871" endLine="14057" -->
```ts
import { logger } from 'cmfg-dlx-common';
import type { DataField } from '../../models/components/DataField.js';
   ort type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
   ort { dataFieldInventory as dfi } from '../../models/DataFieldInventory.is':
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
import type { ProductSpecification, ProductSpecSection, ProductSpecSetting } from '../ProductConfigUtils.js';
import type { RequestContext } from '../RequestContext.js';
import type { DynamicTemplateHandler } from './DynamicTemplateHandler.js';
import { appLanguageUtils } from '../AppLanguageUtils.js';
import { AppUsageCodes } from '../../models/AppLanguageRecord.js';

/**
 * TermsAndConditionsHandler - Used to update Terms and Conditions segment fields
 */
export class TermsAndConditionsHandler implements DynamicTemplateHandler {
    public associatedFields = [dfi.TermsAuthorization, dfi.TermsPrivacyPolicy, dfi.TermsDocumentsLinkl;

    private readonly sectionCode: string = 'TERMS-DISCLAIMERS';

    private readonly termsDisclaimerSpec: string = 'FIELD-TERMS-DISCLAIMER';

    private readonly termsAuthorizationSpec: string = 'FIELD-TERMS-AUTHORIZATION';

    private readonly termsPrivacyPolicySpec: string = 'FIELD-TERMS-PRIVACY-POLICY';

    private readonly electronicTermsSpec: string = 'FIELD-TERMS-ELECTRONIC-LINK';

    /**
     * updateTemplateSpec - Updates the T&C segment dataFields with information from the Product Configuration
     * @param requestContext - Contains the InsuranceApp, correlationId, tenantId, and productId needed for the calculations
     * @param dataFieldsMap - A map of the DataFields from the Segments in the template.  These are what will be modified.
     * @param dataValues - Contains the current values for the fields.  This is not needed for this particular template handler.
     * @returns void
     */
    public updateTemplateSpec = async (
        requestContext: RequestContext,
        dataFieldsMap: Map<string, DataField[]>,
        dataValues: Map<string, InsuranceAppDataValue>,
        nextSegment: InsuranceSegmentJsonObj
    ): Promise<void> => {
        const corrId = requestContext?.corrId;
        const tenantId = requestContext?.tenantId;
        const productId = requestContext?.insuranceApp?.coreProduct?.productId;
        const insuranceApplicationId = requestContext?.insuranceApp?.insuranceAppId;

        if (IrequestContext) {
            logger.error('Failed to run TermsAndConditionsHandler.  Invalid RequestContext.', {
                corrId,
                tenantId,
                productId,
                insuranceApplicationId,
            });
            return;
        }

        if (!requestContext.insuranceApp) {
            logger.error('Failed to run TermsAndConditionsHandler.  Invalid InsuranceApplication.', {
                corrId,
                tenantId,
                productId,
                insuranceApplicationId,
            });
            return;
        }

        if(
            IrequestContext.insuranceApp.coreProductSpecificationJSON Il
            requestContext.insuranceApp.coreProductSpecificationJSON.trim() === :.
        ) {
            logger.error('Failed to run TermsAndConditionsHandler.  Invalid Product Specification.', {
                corrId,
                tenantId,
                productId,
                insuranceApplicationId,
            });
            return;
        }

        const productSpec = JSON.parse(
            requestContext.insuranceApp.coreProductSpecificationJSON
        ) as ProductSpecification;
        const termsDisclaimersSection: ProductSpecSection = productSpec.sections.find(
            (section) => section.sectionCode =-- this.sectionCode
        );
        if (ItermsDisclaimersSection) {
            logger.error(
                'Failed to run TermsAndConditionsHandler.  Missing Product Specification Section.  Unable to extract term fields'.
                {
                    correlationId: corrId.
                    tenantId,
                    productId,
                    insuranceApplicationId,
                    section: this.sectionCode.
                }
            );
            return;
        }

        if (InextSegment?.fieldGroups || nextSegment.fieldGroups.length < 2) {
            logger.warn(
                'WARN - TermsAndConditionsHandler.updateTemplateSpec segment does not have at least two field groups'.
                { segment: nextSegment }
            );
            return;
        }

        if (nextSegment.segmentCode === 'SEGMENT-TERMS-AND-CONDITIONS') {
            const fieldGroup = nextsegment.fieldroups.find(fg) => fg.groupCode === 'GRoup-TERMS-AND-CONDITIONS');

            if (IfieldGroup) {
                logger.warn(
                    "WARN - TermsAndConditionsHandler.updateTemplateSpec segment does not have terms and conditions field group',
                    { segment: nextSegment }
                );
                return;
            }

            const termsDisclaimerSetting: ProductSpecSetting =termsDisclaimersSection.settings.find(
                (setting) => setting.settingCode === this.termsDisclaimerSpec
            );

            // set field group sub title from product spec
            if (termsDisclaimerSetting?.value) {
                fieldGroup.groupSubTitle = termsDisclaimerSetting.value as string;
            }

            // Read USAGE_TC_FRAUD Language for product code & state
            const productCode = dataValues.get(dfi.LifeInsuranceProductCode)?.value;
            const state = dataValues.get(dfi.ApplicantMailingAddressState)?.value;
            const fraudLanguage = await appLanguageUtils.getAppLanguage(
                corrId,
                AppUsageCodes.USAGE_TC_FRAUD,
                productCode,
                state
            );
            if (undefined !== fraudLanguage) {
                fieldGroup.groupSubTitle = `${fieldGroup.groupSubTitle}<br> <br>${fraudLanguage}`;
            else {
                logger.warn("WARN - TermsAndConditionsHandler.updateTemplateSpec cannot find fraud language', {
                    productCode,
                    state.
                });
            }

            // set authorization field label from product spec
            const termsAuthorizationSetting: ProductSpecSetting =termsDisclaimersSection.settings.find(
                (setting) => setting.settingCode === this.termsAuthorizationSpec
            );
            const termsAuthorizationFields = dataFieldsMap.get(dfi.TermsAuthorization);
            if (termsAuthorizationFields && termsAuthorizationSetting?.value) {
                termsAuthorizationFields.forEach((spec) => {
                    // eslint-disable-next-line no-param-reassign
                    spec.fieldLabel = termsAuthorizationSetting.value as string;
                });
            }

            // set privacy policy field value from product spec
            const termsPrivacyPolicySetting: ProductSpecSetting =termsDisclaimersSection.settings.find(
                (setting) => setting.settingCode === this.termsPrivacyPolicySpec
            );
            const termsPrivacyPolicyFields = dataFieldsMap.get(dfi.TermsPrivacyPolicy);
            if (termsPrivacyPolicySetting?.value && termsPrivacyPolicyFields) {
                termsPrivacyPolicyFields.forEach((spec) => {
                    // eslint-disable-next-line no-param-reassign
                    spec.value = termsPrivacyPolicySetting.value as string;
                });
            }

            // set documents pdf field from product spec
            const electronicTermsLinkSetting: ProductSpecSetting =termsDisclaimersSection.settings.find(
                (setting) => setting.settingCode === this.electronicTermsSpec
            );
            const electronicTermsDocumentsLinkFields =dataFieldsMap.get(dfi.TermsDocumentsLink);
            if (electronicTermsLinkSetting?.value && electronicTermsDocumentsLinkFields) {
                electronicTermsDocumentsLinkFields.forEach((spec) => {
                    // eslint-disable-next-line no-param-reassign
                    spec.value = electronicTermsLinkSetting.value as string;
                });
            }
        }
    };
}

```
<!-- CODESCAN_FILE_END -->

---

### 62. `InsuranceApp/src/utils/dynamic_fields/VoiceSignatureEndingHandler.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/dynamic_fields/VoiceSignatureEndingHandler.ts" type=".ts" size="82024" lines="1685" chars="82024" startLine="14063" endLine="15751" -->
```ts
/* eslint-disable class-methods-use-this */
import { logger } from 'cmfg-dlx-common';
import { decrypt } from '../CommonCrypto.js';
import type { DataField } from '../../models/components/DataField.js';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import { AppUsageCodes } from '../../models/AppLanguageRecord.js';
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
   ort type { RequestContext } from '../RequestContext.js';
   ort tVPe { DvnamicTemplateHandler ↑ from :./DvnamicTemplateHandler.is':