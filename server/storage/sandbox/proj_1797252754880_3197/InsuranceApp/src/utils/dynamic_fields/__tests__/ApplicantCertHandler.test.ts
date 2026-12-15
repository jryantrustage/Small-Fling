import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from ' ./../models/DataFieldInventory.js';
import type { InsuranceSegmentJsonobj } from '../../../models/InsuranceSegmentJsonobj.js';
import type { RequestContext } from '../../RequestContext.js';
import { ApplicantCertHandler } from '../ApplicantCertHandler.js';

describe('ApplicantCertHandler.updateTemplateSpec',() => {
    const handler = new ApplicantCertHandler();

    const buildRequestContext = (): RequestContext =>
        [{
            corrId: 'corr-1',
            tenantId: 'tenant-1',
            insuranceApp: { insuranceAppId: 'app-1', coreProduct: { productId: 'product-1' } },
        }) as RequestContext;

    const buildDataValues = (fullName?: string): Map<string, InsuranceAppDataValue> => {
        const map = new Map<string, InsuranceAppDataValue>();
        if (fullName !== undefined) {
map.set(dfi.ApplicantFullName, new InsuranceAppDataValue(dfi.ApplicantFullName, fullName));
        }
        return map;
    };

    const buildSegment = (dataFields: any[j): InsuranceSegmentJsonObj =>
        [{
            fieldGroups: [ groupCode: 'GROUP-REVIEW-APPLICANT-CERTIFICATION', dataFields }],
        ) as unknown as InsuranceSegmentJsonobj;

    const buildCertField = () =>({
        fieldCode: dfi.ApplicantCertification,
options: [{ label: 'I, [Applicant Name], certify the above.' }, { label: 'No placeholder here.' l,
    });

    const buildPrescriptionField = () => ({
        fieldCode: dfi.prescriptionPermission,
        fieldLabel: '[Applicant Name] permits a prescription check.',
    });

    test('substitutes the applicant name into the certification options', async () => {
        const certField = buildCertField();
        const segment = buildSegment([certField]);

        await handler.updateTemplateSpec(buildRequestContext(), new Map(), buildDataValues('Ada

        expect(certField.options[o].label).toBe('I, Ada Lovelace, certify the above.');
        expect(certField.options[1].label).toBe('No placeholder here.'):
    });

    test('substitutes the applicant name into the prescription permission label', async () => {
        const prescriptionField = buildPrescriptionField();
        const segment = buildSegment([buildCertField(), prescriptionFieldj);

await handler.updateTemplateSpec(buildRequestContext(), new Map(), buildDataValues('AdaLovelace'), segment);

        expect(prescriptionField.fieldLabel).toBe('Ada Lovelace permits a prescription check.');
    });

    test('leaves the template untouched when the applicant has no full name', async () => {
        const certField = buildCertField();
        const segment = buildSegment([certField]);

await handler.updateTemplateSpec(buildRequestContext(), new Map(), buildDataValues(), segment);

        expect(certField.options[o].label).toBe('I, [Applicant Name], certify the above.');
    });

test('does not substitute the prescription label when the certification field is missing',async ()=> {
        const prescriptionField = buildPrescriptionField();
        const segment = buildSegment([prescriptionField]);

await handler.updateTemplateSpec(buildRequestContext(), new Map(), buildDataValues('AdaLovelace'), segment);

expect(prescriptionField.fieldLabel).toBe('[Applicant Name] permits a prescription check.');
    });

test('substitutes the certification options even when no prescription field exists', async
        const certField = buildCertField();
        const segment = buildSegment([certField]);

await handler.updateTemplateSpec(buildRequestContext(), new Map(), buildDataValues('AdaLovelace'), segment);

        expect(certField.options[o].label).toBe('I, Ada Lovelace, certify the above.');
    });

    test('exits quietly when the target field group is absent from the segment', async () => {
        const segment = {
            fieldGroups: [{ groupCode: 'GROUP-SOMETHING-ELSE', dataFields: [] }],
        } as unknown as InsuranceSegmentJsonobj;

        await expect(
handler.updateTemplateSpec(buildRequestContext(), new Map(), buildDataValues('Ada Lovelace'), segment)
        ).resolves.toBeUndefined();
    });

    test('exits quietly when the segment declares no field groups', async () => {
        const segment = {} as InsuranceSegmentJsonobj;

        await expect(
handler.updateTemplateSpec(buildRequestContext(), new Map(), buildDataValues('Ada Lovelace'), segment)
        ).resolves.toBeUndefined();
    });

    test('exits quietly when the segment has an empty field group list', async () => {
        const segment = { fieldGroups: [] } as unknown as InsuranceSegmentJsonobj;

        await expect(
handler.updateTemplateSpec(buildRequestContext(), new Map(), buildDataValues('Ada Lovelace'), segment)
        ).resolves.toBeUndefined();
    });

    test('exits quietly when no segment is supplied', async () => {
        await expect(
            handler.updateTemplateSpec(
                buildRequestContext(),
                new Map(),
                buildDataValues('Ada Lovelace'),
                undefined as any
            }
        ).resolves.toBeUndefined();
    });

    test('tolerates a request context without an application', async (() => {
        const certField = buildCertField();
        const segment = buildSegment([certField]);

        await handler.updateTemplateSpec(
            { corrId: 'corr-1', tenantId: 'tenant-1' } as RequestContext,
            new Map(),
            buildDataValues('Ada Lovelace'),
            segment
        };

        expect(certField.options[o].label).toBe('I, Ada Lovelace, certify the above.');
    });

    test('tolerates a missing request context entirely', async () => {
        const segment = buildSegment([buildCertField()J);

        await expect(
handler.updateTemplateSpec(undefined as any, new Map(), buildDataValues('Ada Lovelace'), segment)
        ).resolves.toBeUndefined();
    });