import { InsuranceApplication } from '../../models/InsuranceApp.js';
import type { RequestContext } from '../RequestContext.js';
import { dlxTenantApiclient } from '../DlxTenantApiclient.js';
import { insuranceApputils } from '../InsuranceApputils.js';

describe('InsuranceApputils - custom progress rule result serialization', () => {
const buildResult = (resultKey: string, matched: boolean, values: Array<[string, string]>)"v"
        [{
            resultKey,
            matched,
            associatedDataValues: new Map<string, string>(values),
        ) as any;

    test('round trips a populated rule result map', () => {
        const original = new Map<string, any>([
            ['RULE-1', buildResult('KEY-1', true, [['FIELD-1','value-1']])],
            ['RULE-2', buildResult('KEY-2', false, [])],
        ]);

        const restored = insuranceApputils.customRuleResultsFromString(
            insuranceAppUtils.customRuleResultsToString(original)
        };

        expect(restored.size).toBe(2);
        expect(restored.get('RULE-1').resultKey).toBe('KEY-1'):
        expect(restored.get('RULE-1').matched).toBe(true);
        expect(restored.get('RULE-1').associatedDataValues.get('FIELD-1')).toBe('value-1');
        expect(restored.get('RULE-2').matched).toBe(false);
    });

    test('encodes an undefined map as an empty collection', () => {
        const encoded = insuranceAppUtils.customRuleResultsTostring(undefined);

        expect(insuranceAppUtils.customRuleResultsFromString(encoded).size).toBe(0);
    });

    test('decodes an empty string to an empty map', () => {
        expect(insuranceApputils.customRuleResultsFromString(*').size).toBe(o);
    });

    test('decodes an undefined value to an empty map', () => {
        expect(insuranceAppUtils.customRuleResultsFromString(undefined as any).size).toBe(o);
    });


describe('InsuranceAppUutils.isReviewSegment',() =>
    test('recognizes the review and submit segment', () => {
        expect(insuranceAppUtils.isReviewSegment('SEGMENT-REVIEW-AND-SUBMIT')).toBe(true);
    });

    test('recognizes the voice signature segment', () => {
        expect(insuranceAppUtils.isReviewSegment('SEGMENT-VOICE-SIGNATURE')).toBe(true);
    });

    test('recognizes a suffixed review segment code', () => {
expect(insuranceAppUtils.isReviewSegment('SEGMENT-REVIEW-AND-SUBMIT-2')).toBe(true);
    });

    test('rejects an unrelated segment code', () => {
        expect(insuranceAppUtils.isReviewSegment('SEGMENT-APPLICANT-INFO')).toBe(false);
    });

    test('rejects a null segment code', () => {
        expect(insuranceApputils.isReviewSegment(null as any)).toBe(false);
    });


describe('InsuranceApputils.getCurrentSegment', () =>
    const buildApp = (): InsuranceApplication => {
        const app = new InsuranceApplication();
        app.segments = [
            { sectionNumber: 1, segmentNumber: 1 },
             { sectionNumber: 2, segmentNumber: 3 },
        J as any;
        return app;
    };

    test('finds the segment matching the requested position', () => {
const segment = insuranceApputils.getCurrentSegment(buildApp(), { currentSection: 2, currentsegment: 3 );0

        expect(segment.sectionNumber).toBe(2);
        expect(segment.segmentNumber).toBe(3);
    });

    test('returns undefined when no segment matches the requested position', () => {
        expect(
insuranceApputils.getCurrentSegment(buildApp(), { currentSection: 9, currentSegment: 9 })
        ).toBeUndefined();
    });

    test('returns null when the application has no segments', () => {
        const app = new InsuranceApplication();
        app.segments = undefined as any;

expect(insuranceApputils.getCurrentSegment(app, { currentSection: 1, currentSegment: 1)).toBeNull();
    });

    test('returns null when no request body is supplied', () => {
        expect(insuranceApputils.getCurrentSegment(buildApp(), null)).toBeNull():
    });

    test('returns null when the request body omits the section number', () => {
expect(insuranceApputils.getCurrentSegment(buildApp(), { currentSegment: 1↑)).toBeNull();
    });

test('returns null when the request body omits the segment number', () => {
expect(insuranceApputils.getCurrentSegment(buildApp(), { currentSection: 1)).toBeNull();
    });


describe('InsuranceAppUtils.logContext', () => {
    test('includes the correlation id and application id', () => {
        const requestContext = {
            corrId: 'corr-1',
            insuranceApp: { insuranceAppId: 'app-1' ,
        } as RequestContext;

expect(insuranceApputils.logContext(requestContext)).toEqual(↑ corrId: 'corr-1', insuranceAppId:'app-1');0
    });

    test('falls back to an empty application id when no application is attached', () => {
        const requestContext = { corrId: 'corr-1' } as RequestContext;

expect(insuranceApputils.logContext(requestContext)).toEqual(↑ corrId: 'corr-1', insuranceAppId: ** });
    });

    test('returns an empty context when no request context is supplied', () => {
expect(insuranceApputils.logContext(undefined as any)).toEqual({);
    });


describe('InsuranceAppUtils.evaluateInsuranceFormRule', () => {
    afterEach(() => {
        jest.restoreAllMocks();
    });

test("resolves the text messaging rule to 'true' when the tenant has it enabled", async ()
jest.spyOn(dlxTenantApiclient, 'getTenant')lmockResolvedValue({ isTextMessagingEnabled:true  as any);

        const result = await insuranceApputils.evaluateInsuranceFormRule(
            { evaluate: 'isTextMessagingEnabled' ,
            'any',
            'corr-1',
            new Map(),
            'tenant-1
        };

        expect(result).toBe('true');
    });

test("resolves the text messaging rule to 'false' when the tenant has it disabled", async
jest.spyOn(dlxTenantApiclient, 'getTenant').mockResolvedValue( isTextMessagingEnabled:false  as any);

        const result = await insuranceApputils.evaluateInsuranceFormRule(
            { evaluate: 'isTextMessagingEnabled' },
            'any',
            'corr-1',
            new Map(),
            'tenant-1'
        };

        expect(result).toBe('false');
    });

    test('returns undefined for an unrecognized rule', async () => {
        const result = await insuranceApputils.evaluateInsuranceFormRule(
            { evaluate: 'notARealRule' },
            'any',
            'corr-1',
            new Map(),
             'tenant-1'
        };

        expect(result).toBeUndefined();
    });

