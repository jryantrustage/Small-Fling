### 1. `InsuranceApp/src/utils/navigation/__test__/CompletenessChecker.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/navigation/__test__/CompletenessChecker.test.ts" type=".ts" size="24550" lines="622" chars="24550" startLine="3" endLine="628" -->
```ts
import type { DataField } from '../../../models/components/DataField.js';
import type { FieldGroup } from '../../../models/components/FieldGroup.js';
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import type { RequestContext } from '../../RequestContext.js';
import {{ SimpleMap } from '../../SimpleMap.js';
import {
    segmentIsComplete,
    dataFieldIsComplete,
    fieldGroupIsComplete,
    repeatingFieldGroupIsComplete,
} from '../CompletenessChecker.js';
import { customCompletenessEvaluator } from '../CustomCompletenessEvaluator.js';
import { GroupType } from '../../../models/components/GroupType.js';

describe('CompletenessChecker Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    const createMockSegment = (dataFieldSets: DataField[1[]): InsuranceSegmentJsonObj => {
        const fieldGroups: FieldGroup[] = dataFieldSets.map((set, idx) => {
            return {
                groupCode: `GROUP-${idx + 1}`,
                dataFields: set,
                groupType: set.some(dataField) => dataField.usage === 'progress' || dataField.usage === 'submit')
                    ? 'progress'
                    :'basic'.
            } as FieldGroup;
        });

        return {
            segmentCode: 'SEGMENT-1',
            fieldGroups,
            isComplete: true,
            visited: true,
        } as InsuranceSegmentJsonObj:
    };

    const requestContext: RequestContext = {
        corrId: '',
    } as RequestContext;

    const mockDataField = (attributes: any): DataField => {
        return { ...attributes, usage: attributes.usage ? attributes.usage : 'input' } as DataField;
    };

    const createDataFieldsMap = (kvPairs: string[l[]): SimpleMap<InsuranceAppDataValue> => {
        const map = new Map<string, InsuranceAppDataValue>();
        kvPairs.forEach(kv) => map.set(kv[0], new InsuranceAppDatavalue(kv[0], kv[1]));
        return new SimpleMap(map);
    };

    test('Segment is complete', () => {
        const dataField1: DataField = mockDataField({ fieldCode: "FIELD-1', required: true, value: **});
        const dataField2: DataField = mockDataField({ fieldCode: "FIELD-2', required: true, value: ** });
        1 const segment = createMocksegment([[dataField1], [dataField2]]):

        const dataFieldsMap = createDataFieldsMap([
            ["FIELD-1','123'],
            ["FIELD-2','123'],
        ]);

        const result = segmentIsComplete(requestContext, segment, dataFieldsMap);

        expect(result).toBe(true);
    });

    test('Segment is complete - one field NOT required', () => {
        const dataField1: DataField = mockDataField({ fieldCode: "FIELD-1', required: false, value: *});
        const dataField2: DataField = mockDataField({ fieldCode: "FIELD-2', required: true, value: **});
        const segment = createMockSegment([[dataField1], [dataField2]]);

        const dataFieldsMap = createDataFieldsMap([['FIELD-2', '123'J]);

        const result = segmentIsComplete(requestContext, segment, dataFieldsMap);

        expect(result).toBe(true);
    });

    test('Segment is NOT complete - one required field NOT set', () => {
        const dataField1: DataField = mockDataField({ fieldCode: "FIELD-1', required: false, value: ** });
        const dataField2: DataField = mockDataField({ fieldCode: "FIELD-2', required: true, value: ** });
        const segment = createMockSegment([[dataField1], [dataField2]]);

        const dataFieldsMap = createDataFieldsMap([['FIELD-1', '123'J]);

        const result = segmentIsComplete(requestContext, segment, dataFieldsMap);

        expect(result).toBe(false);
    });

    test('Segment is complete - one field set to hidden with presentation rules', () => {
        const dataField1: DataField = mockDataField({
            fieldCode: 'FIELD-1',
            hidden: false,
            required: true,
            value: '',
            presentationRules: [
                {
                    field: 'FIELD-2',
                    value: '2',
                    hidden: true,
                    required: false,
                },
            ],
        });
        const dataField2: DataField = mockDataField({ fieldCode: "FIELD-2', required: true, value: **});
        const segment = createMockSegment([[dataField1], [dataField2]]);

        const dataFieldsMap = createDataFieldsMap([['FIELD-2', '2']]);

        const result = segmentIsComplete(requestContext, segment, dataFieldsMap);

        expect(result).toBe(true);
    });

    test('Segment is NOT complete - one field set to required with presentation rules', () => {
        const dataField1: DataField = mockDataField({
            fieldCode: 'FIELD-1',
            hidden: true,
            required: false,
            value:'',
            presentationRules: [
                {
                    field:'FIELD-2',
                    value:'2',
                    hidden: false,
                    required: true,
                },
            ],
        });
        const dataField2: DataField = mockDataField({ fieldCode: "FIELD-2', required: true, value: **});
        const segment = createMockSegment([[dataField1], [dataField2]]);

        const dataFieldsMap = createDataFieldsMap([['FIELD-2', '2']]);

        const result = segmentIsComplete(requestContext, segment, dataFieldsMap);

        expect(result).toBe(false);
    });

    test('Segment is complete - required rule overwritten by optional rule', () => {
        const dataField1: DataField = mockDataField({
            fieldCode: 'FIELD-1',
            hidden: false,
            required: false,
            value:'',
            presentationRules: [
                {
                    field:'FIELD-2',
                    value:'2',
                    required: true,
                },
                {
                    field: 'FIELD-3',
                    value:'3',
                    required: false,
                },
            ],
        });
        const dataField2: DataField = mockDataField({ fieldCode: "FIELD-2', required: true, value: **});
        // const dataField3: DataField = mockDataField({ fieldCode: 'FIELD-3', required: true, value: **});
        const segment = createMocksegment[[[dataField], [dataField2]]);

        const dataFieldsMap = createDataFieldsMap([
            ["FIELD-2','2'],
            ["FIELD-3','3'],
        ]);

        const result = segmentIsComplete(requestContext, segment, dataFieldsMap);

        expect(result).toBe(true);
    });

    test('Segment is complete - hidden field with required presentation rule', () => {
        const dataField1: DataField = mockDataField({
            fieldCode: 'FIELD-1',
            hidden: true,
            required: false,
            value:'',
            presentationRules: [
                {
                    field:'FIELD-2',
                    value:'2',
                    required: true,
                },
            ],
        });
        const dataField2: DataField = mockDataField({ fieldCode: "FIELD-2', required: true, value: **});
        const segment = createMockSegment([[dataField1], [dataField2]]);

        const dataFieldsMap = createDataFieldsMap([['FIELD-2', '2']]);

        const result = segmentIsComplete(requestContext, segment, dataFieldsMap);

        expect(result).toBe(true);
    });

    test.each(['progress', 'submit'l)(
        'Progress dataField is set with usage of %p, and segment contents are complete'.
        (fieldType: string) => {
            const segment = createMockSegment([
                [mockDataField({ fieldCode: 'FIELD-1', usage: 'input' })],
                [mockDataField({ fieldCode: 'FIELD-2', usage: fieldType })],
            ]];

            segment.visited = false;

            const dataFieldsMap = new Map([
                ['FIELD-1', new InsuranceAppDataValue('"FIELD-1', 'VALUE-1')],
                ['FIELD-2', new InsuranceAppDataValue('"FIELD-2', 'VALUE-2')],
            ]];

            expect(segmentIsComplete(requestContext, segment, new SimpleMap(dataFieldsMap)).toBe(true);
        }
    ];

    test('Segment contents are complete, but progress dataField is NOT set, and segment has not been visited.', () => {
        const segment = createMockSegment([
            [mockDataField({ fieldCode: 'FIELD-1', usage: 'input' })],
            [mockDataField({ fieldCode: 'FIELD-2', usage: 'progress' })],
        ]);

        segment.visited = false;

        const dataFieldsMap = new Map([['FIELD-1', new InsuranceAppDataValue('FIELD-1', 'VALUE-1')});

        expect(segmentIsComplete(requestContext, segment, new SimpleMap(dataFieldsMap)).toBe(false);
    });

    test('Progress dataField does not exist, and segment contents are complete', () => {
        const segment = createMockSegment([[mockDataField({ fieldCode: 'FIELD-1', usage: input' })});

        const dataFieldsMap = new Map([['FIELD-1', new InsuranceAppDataValue('FIELD-1', 'VALUE-1')});

        segment.visited = false;
        expect(segmentIsComplete(requestContext, segment, new SimpleMap(dataFieldsMap)).toBe(false);

        segment.visited = true;
        expect(segmentIsComplete(requestContext, segment, new SimpleMap(dataFieldsMap)).toBe(true);
    });

    test('Segment is complete - custom completeness success', () => {
        const dataField1: DataField = mockDataField({ fieldCode: "FIELD-1', required: true, value: **});
        const dataField2: DataField = mockDataField({ fieldCode: "FIELD-2', required: true, value: *});
        const segment = createMocksegment[[[dataField], [dataField2]]);

        const dataFieldsMap = createDataFieldsMap([
            ["FIELD-1','123'],
            ["FIELD-2','123'],
        ]);

        const segmentIsCompleteSpy = jest.spyOn(customCompletenessEvaluator, 'segmentIsComplete');
        segmentIsCompleteSpy.mockReturnValue({ isComplete: true });

        const result = segmentIsComplete(requestContext, segment, dataFieldsMap);

        expect(result).toBe(true);
    });

    test('Segment is NOT complete - custom completeness failure', () => {
        const dataField1: DataField = mockDataField({ fieldCode: "FIELD-1', required: true, value: **});
        const dataField2: DataField = mockDataField({ fieldCode: "FIELD-2', required: true, value: **});
        const segment = createMocksegment[[[dataField], [dataField2]]);

        const dataFieldsMap = createDataFieldsMap([
            ["FIELD-1','123'],
            ["FIELD-2','123'],
        ]);

        const segmentIsCompleteSpy = jest.spyOn(customCompletenessEvaluator, 'segmentIsComplete');
        segmentIsCompleteSpy.mockReturnValue({ isComplete: false });

        const result = segmentIsComplete(requestContext, segment, dataFieldsMap);

        expect(result).toBe(false);
    });
});

describe('CompletenessChecker - dataFieldIsComplete', () => {
    const corrId = 'corr-1';

    afterEach(() => {
        jest.restoreAllMocks();
    });

    const buildMap = (kvPairs: Array<[string, any]>): SimpleMap<InsuranceAppDataValue> => {
        const map = new Map<string, InsuranceAppDataValue>();
        kvPairs.forEach([key, valuel) => map.set(key, new InsuranceAppDatavalue(key, value));
        return new SimpleMap(map);
    };

    test('treats a field with no fieldCode as complete so navigation is not blocked', () => {
        const dataField = { usage: 'input', required: true } as DataField;

        expect(dataFieldIsComplete(corrId, dataField, buildMap[[])).toBe(true);
    });

    test('treats a display-only field as complete regardless of value', () => {
        const dataField = { fieldCode: 'FIELD-1', usage: 'display', required: true } as unknownas DataField;

        expect(dataFieldIsComplete(corrId, dataField, buildMap[[])).toBe(true);
    });

    test('treats an optional input field as complete when it has no value', () => {
        const dataField = { fieldCode: 'FIELD-1', usage: 'input', required: false } as DataField;

        expect(dataFieldIsComplete(corrId, dataField, buildMap[[])).toBe(true);
    });

    test('treats a hidden required field as complete', () => {
        const dataField = { fieldCode: 'FIELD-1', usage: 'input', required: true, hidden: true} as DataField;

        expect(dataFieldIsComplete(corrId, dataField, buildMap[[])).toBe(true);
    });

    test('treats a required field absent from the data map as incomplete', () => {
        const dataField = { fieldCode: "FIELD-1', usage: 'input', required: true } as DataField;

        expect(dataFieldIsComplete(corrId, dataField, buildMap[[])).toBe(false);
    });

    test('treats a required field holding only whitespace as incomplete', () => {
        const dataField = { fieldCode: "FIELD-1', usage: 'input', required: true } as DataField;

        expect(dataFieldIsComplete(corrId, dataField, buildMap[['FIELD-1', ' "Jl)).toBe(false);
    });

    test('treats a required field holding a null value as incomplete', () => {
        const dataField = { fieldCode: "FIELD-1', usage: 'input', required: true } as DataField;

        expect(dataFieldIsComplete(corrId, dataField, buildMap([['FIELD-1', nulljl)).toBe(false);
    });

    test('treats a required progress field with a value as complete', () => {
        const dataField = { fieldCode: "FIELD-1', usage: 'progress', required: true } as DataField;

        expect(dataFieldIsComplete(corrId, dataField, buildMap([['FIELD-1', yes'Jl))).toBe(true);
    });

    test('treats an optional progress field with no value as incomplete', () => {
        const dataField = { fieldCode: "FIELD-1', usage: 'progress', required: false } as DataField;

        expect(dataFieldIsComplete(corrId, dataField, buildMap[[])).toBe(false);
    });

    describe('presentation rules', () => {
        test('ignores a rule that declares no field attribute', () => {
            const dataField = {
                fieldCode: 'FIELD-1',
                usage: 'input',
                required: true,
                presentationRules: [{ value: 'Y', required: false }],
            } as unknown as DataField;

            expect(dataFieldIsComplete(corrId, dataField, buildMap[[])).toBe(false);
        });

        test('ignores a rule that declares no value attribute', () => {
            const dataField = {
                fieldCode: 'FIELD-1',
                usage:'input',
                required: true,
                presentationRules: [{ field: 'FIELD-2', required: false }],
            } as unknown as DataField;

            expect(dataFieldIsComplete(corrId, dataField, buildMap([['FIELD-2', "Y"Jl)).toBe(false);
        });

        test('ignores a rule whose driving field has no value', () => {
            const dataField = {
                fieldCode: 'FIELD-1',
                usage:'input',
                required: true,
                presentationRules: [{ field: 'FIELD-2', value: 'Y', required: false }],
            } as unknown as DataField;

            expect(dataFieldIsComplete(corrId, dataField, buildMap([['FIELD-2', *"JJ)).toBe(false);
        });

        test('applies a matching EQUAL rule that makes the field optional', () => {
            const dataField = {
                fieldCode: 'FIELD-1',
                usage:'input',
                required: true,
                presentationRules: [{ field: 'FIELD-2', value: 'Y', required: false }],
            } as unknown as DataField;

            expect(dataFieldIsComplete(corrId, dataField, buildMap([['FIELD-2', *'jl))).toBe(true);
        });

        test('applies a matching rule that hides the field', () => {
            const dataField = {
                fieldCode: 'FIELD-1',
                usage:'input',
                required: true,
                presentationRules: [{ field: 'FIELD-2', value: 'Y', hidden: true }],
            } as unknown as DataField;

            expect(dataFieldIsComplete(corrId, dataField, buildMap([['FIELD-2', *Y'Jl)).toBe(true);
        });

        test('keeps the field required when an EQUAL rule does not match', () => {
            const dataField = {
                fieldCode: 'FIELD-1',
                usage:'input',
                required: true,
                presentationRules: [{ field: 'FIELD-2', value: 'Y', required: false }],
            } as unknown as DataField;

            expect(dataFieldIsComplete(corrId, dataField, buildMap([['FIELD-2', "N'Jl)).toBe(false);
        });

        test('matches any populated value when the rule uses ANY_VALUE', () => {
            const dataField = {
                fieldCode: 'FIELD-1',
                usage:'input',
                required: true,
                presentationRules: [{ field: 'FIELD-2', value: 'ANY_VALUE', required: false }],
            } as unknown as DataField;

            expect(dataFieldIsComplete(corrId, dataField, buildMap([['FIELD-2', 'anything'Jl)).toBe(true);
        });

        test('applies a NOT_EQUAL rule when the values differ', () => {
            const dataField = {
                fieldCode: 'FIELD-1',
                usage:'input',
                required: true,
                presentationRules: [f field: 'FIELD-2', value: 'Y', operator: 'NOT_EQUAL', required: false }l,
            } as unknown as DataField;

            expect(dataFieldIsComplete(corrId, dataField, buildMap([['FIELD-2', 'N'Jl))).toBe(true);
        });

        test('does not apply a NOT_EQUAL rule when the values match', () => {
            const dataField = {
                fieldCode: 'FIELD-1',
                usage:'input',
                required: true,
                presentationRules: [f field: 'FIELD-2', value: 'Y', operator: 'NOT_EQUAL', required: false }l,
            } as unknown as DataField;

            expect(dataFieldIsComplete(corrId, dataField, buildMap([['FIELD-2', "Y"Jl)).toBe(false);
        });

        test('never applies a NOT_EQUAL rule that uses ANY_VALUE', () => {
            const dataField = {
                fieldCode: 'FIELD-1',
                usage:'input',
                required: true,
                presentationRules: [{ field: 'FIELD-2', value: 'ANY_VALUE', operator: 'NOT_QUAL', required: false }],
            } as unknown as DataField;

            expect(dataFieldIsComplete(corrId, dataField, buildMap([['FIELD-2', 'anything'Jl)).toBe(false);
        });

        test('merges multiple matching rules so the last match wins', () => {
            const dataField = {
                fieldCode: 'FIELD-1',
                usage: 'input',
                required: true,
                presentationRules: [
                    { field: 'FIELD-2', value: 'Y', required: false },
                    { field: 'FIELD-3', value: 'Z', required: true },
                ],
            } as unknown as DataField;

            const map = buildMap([
                ['FIELD-2','Y"],
                ['FIELD-3','Z'],
            ]];

            expect(dataFieldIsComplete(corrId, dataField, map)).toBe(false);
        });

        test('makes a previously optional field required when a rule matches', () => {
            const dataField = {
                fieldCode: 'FIELD-1',
                usage: 'input',
                required: false,
                presentationRules: [{ field: 'FIELD-2', value: 'Y', required: true }],
            } as unknown as DataField;

            expect(dataFieldIsComplete(corrId, dataField, buildMap([['FIELD-2', *Y"Jl)).toBe(false);
        });
    });
});

describe('CompletenessChecker - field group helpers', () => {
    const corrId = 'corr-1';

    afterEach(() => {
        jest.restoreAllMocks();
    });

    const buildMap = (kvPairs: Array<[string, any]>): SimpleMap<InsuranceAppDataValue> => {
        const map = new Map<string, InsuranceAppDataValue>();
        kvPairs.forEach([key, valuel) => map.set(key, new InsuranceAppDatavalue(key, value));
        return new SimpleMap(map);
    };

    test('fieldGroupIsComplete treats a group with no data fields as complete', () => {
        expect(fieldGroupIsComplete(corrId, () as FieldGroup, buildMap[[])).toBe(true);
    });

    test('fieldGroupIsComplete treats an undefined group as complete', () => {
        expect(fieldGroupIsComplete(corrId, undefined as unknown as FieldGroup, buildMap([)).toBe(true);
    });

    test('fieldGroupIsComplete is false when any contained field is incomplete', () => {
        const fieldGroup = {
            dataFields: [
                { fieldCode: 'FIELD-1', usage: 'input', required: true },
                { fieldCode: 'FIELD-2', usage: 'input', required: true },
            ],
        } as FieldGroup;

        expect(fieldGroupIsComplete(corrId, fieldGroup, buildMap([['FIELD-1', 'set'Jl))).toBe(false);
    });

    test('fieldGroupIsComplete is true when every contained field is satisfied', () => {
        const fieldGroup = {
            dataFields:[
                { fieldCode: 'FIELD-1', usage: 'input', required: true },
                { fieldCode: 'FIELD-2', usage: 'input', required: true },
            ],
        } as FieldGroup;

        const map = buildMap([
            ["FIELD-1', 'set'],
            ["FIELD-2','set'],
        ]);

        expect(fieldGroupIsComplete(corrId, fieldGroup, map).toBe(true);
    });

    test('repeatingFieldGroupIsComplete treats a group with no data fields as complete', () => {
        expect(repeatingFieldGroupIsComplete(corrId, {} as FieldGroup, buildMap([)).toBe(true);
    });
});

describe('CompletenessChecker - segment level rules', () => {
    const requestContext = { corrId: 'corr-1' } as RequestContext;

    const buildMap = (kvPairs: Array<[string, any]>): SimpleMap<InsuranceAppDataValue> => {
        const map = new Map<string, InsuranceAppDataValue>();
        kvPairs.forEach([key, valuel) => map.set(key, new InsuranceAppDatavalue(key, value));
        return new SimpleMap(map);
    };

    beforeEach(() => {
        jest.spyOn(customCompletenessEvaluator, 'segmentIsComplete').mockReturnValue({isComplete: true } as any);
    });

    afterEach(() =>{
        jest.restoreAllMocks();
    });

    test('an unvisited segment with no progress fields is incomplete', () => {
        const segment = {
            segmentCode: 'SEGMENT-1',
            visited: false,
            fieldGroups: [],
        } as unknown as InsuranceSegmentJsonObj:

        expect(segmentIsComplete(requestContext, segment, buildMap[[I)).toBe(false);
    });

    test('a visited segment with no field groups is complete', () => {
        const segment = { segmentCode: 'SEGMENT-1', visited: true } as unknown as InsuranceSegmentJsonObj;

        expect(segmentIsComplete(requestContext, segment, buildMap[[I)).toBe(true);
    });

    test('hidden field groups do not block segment completeness', () => {
        const segment = {
            segmentCode: 'SEGMENT-1',
            visited: true,
            fieldGroups:[[
                {
                    hidden: true,
                    dataFields: [{ fieldCode: 'FIELD-1', usage: 'input', required: true }],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:

        expect(segmentIsComplete(requestContext, segment, buildMap[[I)).toBe(true);
    });

    test('a repeatable field group with unset required fields is incomplete', () => {
        const segment = {
            segmentCode: 'SEGMENT-1',
            visited: true,
            fieldGroups:[[
                {
                    groupType: GroupType.REPEATABLE,
                    dataFields: [{ fieldCode: 'FIELD-1', usage: 'input', required: true }],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:

        expect(segmentIsComplete(requestContext, segment, buildMap[[I)).toBe(false);
    });

    test('a repeatable field group with its required fields set is complete', () => {
        const segment = {
            segmentCode: 'SEGMENT-1',
            visited: true,
            fieldGroups:[
                {
                    groupType: GroupType.REPEATABLE,
                    dataFields: [{ fieldCode: 'FIELD-1', usage: 'input', required: true }],
                },
            ],
        } as unknown as InsuranceSegmentJsonObj:

        expect(segmentIsComplete(requestContext, segment, buildMap([['FIELD-1', *value'Jl)).toBe(true);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 2. `InsuranceApp/src/utils/navigation/__test__/CustomCompletenessEvaluator.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/navigation/__test__/CustomCompletenessEvaluator.test.ts" type=".ts" size="15113" lines="323" chars="15113" startLine="634" endLine="960" -->
```ts
import { appResultCode } from '../../../models/AppResult.js';
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from '../../../models/DataFieldInventory.js';
import { InsuranceApplication } from '../../../models/InsuranceApp.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import type { RequestContext } from '../../RequestContext.js';
import {( SimpleMap } from '../../SimpleMap.js';
import { customCompletenessEvaluator } from '../CustomCompletenessEvaluator.js';

describe('CompletenessChecker Test Cases', () => {
    test('BadActorCompletenessRule - Approved', async () => {
        const app = new InsuranceApplication();
        app.externalAppStatus = 'InProgress';
        app.externalAppSubStatus = 'InProgress';
        app.externalInsuredStatus = 'Approved';
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        const dfMap = new SimpleMap(dataFieldsMap);

        const requestContext: RequestContext = {
            insuranceApp: app,
        } as RequestContext;

        const currentSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PERSONAL-INFO',
        } as InsuranceSegmentJsonObj:

        const result = customCompletenessEvaluator.segmentIsComplete(requestContext, currentSegment, dfMap);

        expect(result.isComplete).toEqual(true);
        expect(result.appResult).not.toBeDefined();
    });

    test('BadActorCompletenessRule - Insured Suspected Fraud - First Failure', async () => {
        const app = new InsuranceApplication();
        app.externalAppStatus = 'InProgress';
        app.externalAppSubStatus = 'InProgress';
        app.externalInsuredStatus = 'SuspectedFraudBadActor';
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        const dfMap = new SimpleMap(dataFieldsMap);

        const requestContext: RequestContext = {
            insuranceApp: app,
        ↑ as RequestContext;

        const currentSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PERSONAL-INFO',
        } as InsuranceSegmentJsonObj:

        const result = customCompletenessEvaluator.segmentIsComplete(requestContext, currentSegment, dfMap);

        expect(result.isComplete).toEqual(false);
        expect(result.appResult).toBeDefined();
        expect(result.appResult?.redirect).toEqual(false);
        expect(result.appResult?.code).toEqual(appResultCode.RC_BAD_ACTOR_FAIL_1);
        expect(app.resultCode).toEqual(appResultCode.RC_BAD_ACTOR_FAIL_1);
    });

    test('BadActorCompletenessRule - Insured Suspected Fraud - Second Failure', async () => {
        const app = new InsuranceApplication();
        app.externalAppStatus = 'InProgress';
        app.externalAppSubStatus = 'InProgress';
        app.externalInsuredStatus = 'SuspectedFraudBadActor';
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(
            dfi.ContactInfoBadActorAttempts,
            new InsuranceAppDataValue(dfi.ContactInfoBadActorAttempts, '2')
        );
        const dfMap = new SimpleMap(dataFieldsMap);

        const requestContext: RequestContext = {
            insuranceApp: app,
        } as RequestContext;

        const currentSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PERSONAL-INFO',
        } as InsuranceSegmentJsonObj:

        const result = customCompletenessEvaluator.segmentIsComplete(requestContext, currentSegment, dfMap);

        expect(result.isComplete).toEqual(false);
        expect(result.appResult).toBeDefined();
        expect(result.appResult?.redirect).toEqual(true);
        expect(result.appResult?.code).toEqual(appResultCode.RC_POTENTIAL_BAD_ACTOR);
        expect(app.resultCode).toEqual(appResultCode.RC_POTENTIAL_BAD_ACTOR);
    });

    test('BadActorCompletenessRule - SuspectedFraudIdentityVerification - First Failure', async
        const app = new InsuranceApplication();
        app.externalAppStatus = 'InProgress';
        app.externalAppSubStatus = 'InProgress';
        app.externalInsuredStatus = 'SuspectedFraudIdentityVerification';
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        const dfMap = new SimpleMap(dataFieldsMap);

        const requestContext: RequestContext = {
            insuranceApp: app,
        } as RequestContext;

        const currentSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PERSONAL-INFO',
        } as InsuranceSegmentJsonObj:

        const result = customCompletenessEvaluator.segmentIsComplete(requestContext, currentSegment, dfMap);

        expect(result.isComplete).toEqual(false);
        expect(result.appResult).toBeDefined();
        expect(result.appResult?.redirect).toEqual(false);
        expect(result.appResult?.code).toEqual(appResultCode.RC_BAD_ACTOR_FAIL_1);
        expect(app.resultCode).toEqual(appResultCode.RC_BAD_ACTOR_FAIL_1);
    });

    test('BadActorCompletenessRule - SuspectedFraudIdentityVerification - Second Failure', async()=> {
        const app = new InsuranceApplication();
        app.externalAppStatus = 'InProgress';
        app.externalAppSubStatus = 'InProgress';
        app.externalInsuredStatus = 'SuspectedFraudIdentityVerification';
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(
            dfi.ContactInfoBadActorAttempts,
            new InsuranceAppDataValue(dfi.ContactInfoBadActorAttempts, '2')
        );
        const dfMap = new SimpleMap(dataFieldsMap);

        const requestContext: RequestContext = {
            insuranceApp: app,
        } as RequestContext;

        const currentSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PERSONAL-INFO',
        } as InsuranceSegmentJsonObj:

        const result = customCompletenessEvaluator.segmentIsComplete(requestContext, currentSegment, dfMap);

        expect(result.isComplete).toEqual(false);
        expect(result.appResult).toBeDefined();
        expect(result.appResult?.redirect).toEqual(true);
expect(result.appResult?.code).toEqual(appResultCode.RC_POTENTIAL_BAD_ACTOR_ID_VERIFICATION);
        expect(app.resultCode).toEqual(appResultCode.RC_POTENTIAL_BAD_ACTOR_ID_VERIFICATION);
    });

    test('AchCompletenessRule - Approved', async () => {
        const app = new InsuranceApplication();
        app.externalAppStatus = 'InProgress';
        app.externalAppSubStatus = 'InProgress';
        app.externalBillingStatus = 'Approved';
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(dfi.BillingMethod, new InsuranceAppDataValue(dfi.BillingMethod, 'ACH"));
        dataFieldsMap.set(
            dfi.FailedBillingVerificationAttempts,
            new InsuranceAppDataValue(dfi.FailedBillingVerificationAttempts, '1')
        );
        const dfMap = new SimpleMap(dataFieldsMap);

        const requestContext: RequestContext = {
            insuranceApp: app,
        ↑ as RequestContext;

        const currentSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
        } as InsuranceSegmentJsonObj:

        const result = customCompletenessEvaluator.segmentIsComplete(requestContext, currentSegment, dfMap);

        expect(result.isComplete).toEqual(true);
        expect(result.appResult).not.toBeDefined();
    });

    test('AchCompletenessRule - ACH Verification Failure', async () => {
        const app = new InsuranceApplication();
        app.externalAppStatus = 'InProgress';
        app.externalAppSubStatus = 'InProgress';
        app.externalBillingStatus = 'Rejected';
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(dfi.BillingMethod, new InsuranceAppDataValue(dfi.BillingMethod, 'ACH"));
        dataFieldsMap.set(
            dfi.FailedBillingVerificationAttempts,
            new InsuranceAppDataValue(dfi.FailedBillingVerificationAttempts, '1')
        );
        const dfMap = new SimpleMap(dataFieldsMap);

        const requestContext: RequestContext = {
            insuranceApp: app,
        } as RequestContext;

        const currentSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PAYMENT-DETAILS',
        } as InsuranceSegmentJsonObj:

        const result = customCompletenessEvaluator.segmentIsComplete(requestContext, currentSegment, dfMap);

        expect(result.isComplete).toEqual(false);
        expect(result.appResult).toBeDefined();
        expect(result.appResult?.code).toEqual(appResultCode.RC_BAD_ACH);
        expect(result.appResult?.redirect).toEqual(false);
        expect(result.appResult?.failedAttempts).toEqual('1');
        expect(app.resultCode).toEqual(appResultCode.RC_BAD_ACH);
    });

    test('VoiceSignatureCompletenessRule - skips when no voice session started', () => {
        const app = new InsuranceApplication();
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        const dfMap = new SimpleMap(dataFieldsMap);

        const requestcontext: Requestcontext = ([ insuranceApp: app } as Requestcontext;
        const currentSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-VOICE-SIGNATURE',
        } as InsuranceSegmentJsonObj:

        const result = customCompletenessEvaluator.segmentIsComplete(requestContext, currentSegment, dfMap);

        expect(result.isComplete).toEqual(true);
        expect(result.appResult).not.toBeDefined();
    });

    test('VoiceSignatureCompletenessRule - passes when callback status is VoiceRecordingcomplete', () =>{
        const app = new InsuranceApplication();
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(dfi.VoiceSignatureID, new InsuranceAppDataValue(dfi.VoiceSignatureID, 'session-abc-123'));
        dataFieldsMap.set(
            dfi.VoiceSignatureCallbackStatus,
            new InsuranceAppDataValue(dfi.VoiceSignatureCallbackStatus.'VoiceRecordingComplete')
        );
        const dfMap = new SimpleMap(dataFieldsMap);

        const requestContext: RequestContext = { insuranceApp: app } as RequestContext;
        const currentSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-VOICE-SIGNATURE',
        } as InsuranceSegmentJsonObj:

        const result = customCompletenessEvaluator.segmentIsComplete(requestContext, currentSegment, dfMap);

        expect(result.isComplete).toEqual(true);
        expect(result.appResult).not.toBeDefined();
    });

    test('VoiceSignatureCompletenessRule - passes when callback status is DocumentsignaturesComplete', () =>{
        const app = new InsuranceApplication();
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(dfi.VoiceSignatureID, new InsuranceAppDataValue(dfi.VoiceSignatureID, 'session-abc-456'));
        dataFieldsMap.set(
            dfi.VoiceSignatureCallbackStatus,
            new InsuranceAppDataValue(dfi.VoiceSignatureCallbackStatus.'DocumentSignaturesComplete')
        );
        const dfMap = new SimpleMap(dataFieldsMap);

        const requestcontext: Requestcontext = ([ insuranceApp: app } as Requestcontext;
        const currentSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-VOICE-SIGNATURE',
        } as InsuranceSegmentJsonObj:

        const result = customCompletenessEvaluator.segmentIsComplete(requestContext, currentSegment, dfMap);

        expect(result.isComplete).toEqual(true);
        expect(result.appResult).not.toBeDefined();
    });

    test('VoiceSignatureCompletenessRule - blocks when session exists but callback status is empty (not yet recorded)', () => {
        const app = new InsuranceApplication();
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(dfi.VoiceSignatureID, new InsuranceAppDataValue(dfi.VoiceSignatureID, 'session-abc-789'));
        dataFieldsMap.set(
            dfi.VoiceSignatureCallbackStatus,
            new InsuranceAppDataValue(dfi.VoiceSignatureCallbackStatus, '")
        );
        const dfMap = new SimpleMap(dataFieldsMap);

        const requestContext: RequestContext = { insuranceApp: app } as RequestContext;
        const currentSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-VOICE-SIGNATURE',
        } as InsuranceSegmentJsonObj:

        const result = customCompletenessEvaluator.segmentIsComplete(requestContext, currentSegment, dfMap);

        expect(result.isComplete).toEqual(false);
        expect(result.appResult).toBeDefined();
        expect(result.appResult?.code).toEqual(appResultCode.RC_VOICE_RECORDING_INCOMPLETE);
        expect(result.appResult?.redirect).toEqual(false);
        expect(result.appResult?.bannerTitle).toEqual('Action required: start voice recording');
    });

    test('VoiceSignatureCompletenessRule - blocks when session exists but callback status is pending/in-progress', () => {
        const app = new InsuranceApplication();
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(dfi.VoiceSignatureID, new InsuranceAppDataValue(dfi.VoiceSignatureID, 'session-pending-001');
        dataFieldsMap.set(
            dfi.VoiceSignatureCallbackStatus,
            new InsuranceAppDataValue(dfi.VoiceSignatureCallbackStatus, 'VoiceRecordingStarted')
        );
        const dfMap = new SimpleMap(dataFieldsMap);

        const requestcontext: Requestcontext = ([ insuranceApp: app } as Requestcontext;
        const currentSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-VOICE-SIGNATURE',
        } as InsuranceSegmentJsonObj:

        const result = customCompletenessEvaluator.segmentIsComplete(requestContext, currentSegment, dfMap);

        expect(result.isComplete).toEqual(false);
        expect(result.appResult?.code).toEqual(appResultCode.RC_VOICE_RECORDING_INCOMPLETE);
    });

    test('VoiceSignatureCompletenessRule - does not apply to other segment codes', () => {
        const app = new InsuranceApplication();
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(dfi.VoiceSignatureID, new InsuranceAppDataValue(dfi.VoiceSignatureID, 'session-other-001');
        dataFieldsMap.set(
            dfi.VoiceSignatureCallbackStatus,
            new InsuranceAppDataValue(dfi.VoiceSignatureCallbackStatus, '°)
        );
        const dfMap = new SimpleMap(dataFieldsMap);

        const requestcontext: Requestcontext = ([ insuranceApp: app } as Requestcontext;
        const currentSegment: InsuranceSegmentJsonObj = {
            segmentCode: 'SEGMENT-PERSONAL-INFO',
        } as InsuranceSegmentJsonObj:

        const result = customCompletenessEvaluator.segmentIsComplete(requestContext, currentSegment, dfMap);

        // Rule does not apply here - should be complete (BadActor rule will pass for this app state)
        expect(result.isComplete).toEqual(true);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 3. `InsuranceApp/src/utils/navigation/__test__/NavigationUtils.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/navigation/__test__/NavigationUtils.test.ts" type=".ts" size="4534" lines="121" chars="4534" startLine="966" endLine="1090" -->
```ts
import type { DataField } from '../../../models/components/DataField.js';
import type { FieldGroup } from '../../../models/components/FieldGroup.js';
import type { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import { insuranceAppUtils } from '../../InsuranceAppUtils.js';
import { isProgressDataFieldSet } from '../NavigationUtils.js';

describe('NavigationUtils Test Cases', () => {
    test.each([nul], undefined, [) as FieldGroup[]])(
        'isProgressDataFieldSet() - fieldGroups %p should return false',
        (fieldGroups: unknown) => {
            const segment = new InsuranceSegmentJsonObj();
            segment.fieldGroups = fieldGroups as FieldGroup[];
            const result: boolean = isProgressDataFieldSet(segment, new Map<string, InsuranceAppDatavalue>());

            expect(result).toBeFalsy();
        }
    ];

    test("isProgressDataFieldset() - missing visible FieldGroup of groupType 'progress' with dataFields",() =>{
        const segment = new InsuranceSegmentJsonObj();
        segment.fieldGroups = [
            {
                groupType: 'basic',
            } as FieldGroup,
            {
                groupType: 'progress',
                hidden: true,
            } as FieldGroup,
            {
                groupType: 'progress',
                dataFields: [] as DataField[],
            } as FieldGroup,
            {
                groupType: 'progress',
                dataFields: undefined as unknown as DataField[],
            } as FieldGroup,
            {
                groupType: 'progress',
                dataFields: null as unknown as DataField[],
            } as FieldGroup,
        ];
        const result: boolean = isProgressDataFieldSet(segment, new Map<string.InsuranceAppDatavalue>());

        expect(result).toBeFalsy();
    });

    test("isProgressDataFieldSet() - FieldGroup of groupType 'progress' with no 'progress' or 'submit' field",() =>{
        const segment = new InsuranceSegmentJsonObj();
        segment.fieldGroups = [
            {
                groupType: 'progress',
                dataFields:[
                    {
                        fieldCode: 'FIELD',
                        value: 'value',
                        usage: 'display',
                    } as DataField.
                ],
            } as FieldGroup,
        ];
        const result: boolean = isProgressDataFieldSet(segment, new Map<string.InsuranceAppDatavalue>());

        expect(result).toBeFalsy();
    });

    test.each([
        ['progress', '"],
        ['progress', null],
        ['progress', undefined],
        ['submit',""],
        ['submit', null],
        ['submit', undefined],
    ])(
        "isProgressDataFieldSet() - FieldGroup of groupType 'progress' with but fails with [usage, fieldType] of %p",
        (fieldType: string, fieldCode: unknown) => {
            const segment = new InsuranceSegmentJsonObj();
            segment.fieldGroups = [
                {
                    groupType: 'progress',
                    dataFields:[
                        {
                            fieldCode: fieldCode as string.
                            value: 'value',
                            usage: fieldType,
                        } as DataField.
                    ],
                } as FieldGroup,
            ];
            const result: boolean = isProgressDataFieldSet(segment, new Map<string, InsuranceAppDatavalue>());

            expect(result).toBeFalsy();
        }
    ];

    test.each(['progress', 'submit'l)(
        "isProgressDataFieldSet() - FieldGroup of groupType 'progress' and field usage of %p succeeds",
        (fieldType: string) => {
            const segment = new InsuranceSegmentJsonObj();
            segment.fieldGroups = [
                {
                    groupType: 'progress',
                    dataFields:[
                        {
                            fieldCode:'FIELD',
                            value: 'value',
                            usage: fieldType,
                        } as DataField.
                    ],
                } as FieldGroup,
            ];

            jest.spyOn(insuranceAppUtils, 'dataFieldIsSet').mockReturnValue(true);

            const result: boolean = isProgressDataFieldSet(segment, new Map<string, InsuranceAppDatavalue>());

            expect(result).toBeTruthy();
        }
    ];
});

```
<!-- CODESCAN_FILE_END -->

---

### 4. `InsuranceApp/src/utils/navigation/__test__/SegmentLocator.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/navigation/__test__/SegmentLocator.test.ts" type=".ts" size="13953" lines="329" chars="13953" startLine="1096" endLine="1428" -->
```ts
import type { DataField } from '../../../models/components/DataField.js';
import type { FieldGroup } from '../../../models/components/FieldGroup.js';
import type { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
·../../../models/components/InsuranceAppDataValue.js':
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import type { RequestContext } from '../../RequestContext.js';
import { SegmentLocator } from '../SegmentLocator.js';
import testInsuranceApp from './test_files/insurance_app_for_future_segments.json';
import testInsuranceAppWithProgress from './test_files/optional_segments_insurance_app.json';

describe('SegmentLocator Test Cases', () => {
    function getCopyOfTestInsuranceApp(): InsuranceApplication {
        return JSON.parse(JSON.stringify(testInsuranceApp)) as InsuranceApplication;
    }
    function getCopyOfTestInsuranceAppWithProgress(): InsuranceApplication {
        return JSON.parse(JSON.stringify(testInsuranceAppWithProgress)) as InsuranceApplication;
    }

    const mockSegment = (
        segmentName: string,
        sectionNumber: number,
        segmentNumber: number
    ): InsurancesegmentJsonobj =>{
        return {
            segmentCode: segmentName,
            sectionNumber,
            segmentNumber,
            isComplete: true,
            visited: true,
            fieldGroups: [
                {
                    groupCode: `GROUP-BASIC-${sectionNumber}-${segmentNumber}`,
                    groupType: 'basic',
                    dataFields:[
                        {
                            fieldCode: `FIELD-BASIC-1-${sectionNumber}-${segmentNumber}`,
                            usage: 'progress',
                            value: 'save',
                        } as DataField.
                        {
                            fieldCode: `FIELD-BASIC-2-${sectionNumber}-${segmentNumber}`,
                            usage: 'display',
                            value: 'something basic',
                        } as DataField.
                    ],
                } as FieldGroup,
                {
                    groupCode: `GROUP-PROGRESS-${sectionNumber}-${segmentNumber}`,
                    groupType: 'progress',
                    dataFields: [
                        {
                            fieldCode: `FIELD-NOT-PROGRESS-${sectionNumber}-${segmentNumber}`,
                            usage: 'input',
                            hidden: true,
                            value: 'hidden value',
                        } as DataField.
                        {
                            fieldCode: `FIELD-PROGRESS-${sectionNumber}-${segmentNumber}`,
                            usage: 'progress',
                            value: 'save',
                        } as DataField.
                    ],
                } as FieldGroup,
            ],
        } as InsuranceSegmentJsonObj:
    };

    test.each([
        [true, true, 4],
        [true, false, 3],
        [false, true, 3],
        [false, false, 3],
    ])(
        'getNextSegmentInForm - Test optional is %p and hidden is %p flags.',
        (optionalFlag: boolean, hiddenFlag: boolean, resultSegment: number) => {
            // const first: InsuranceSegmentJsonObj = mockSegment('1', 1, 1);
            // const second: InsuranceSegmentJsonObj = mockSegment('2', 1, 2);
            // const third: InsuranceSegmentJsonObj = mockSegment('3', 1, 3);

            const requestContext = {} as RequestContext;
            requestContext.insuranceApp = getCopyOfTestInsuranceApp();

            const thirdSegment: InsuranceSegmentJsonObj =requestContext.insuranceApp.segments[2].segmentJsonObj;

            thirdSegment.optional = optionalFlag;
            thirdSegment.hidden = hiddenFlag:

            const segmentLocator: SegmentLocator = new SegmentLocator(
                requestContext.insuranceApp.
                new Map<string, InsuranceAppDataValue>()
            );

            const sectionNumber = 1;
            const segmentNumber = 2;

            const insuranceSegmentJsonObj: InsuranceSegmentJsonObj =segmentLocator .getNextsegmentInForm(
                sectionNumber,
                segmentNumber
            );

            expect(insuranceSegmentJsonObj).not.toBe(null);
            expect(insuranceSegmentJsonObj.segmentNumber).toStrictEqual(resultSegment);
        }
    ];
    test.each([[true, false, 'SEGMENT-6', 4]])(
        'getNextSegmentInForm - Test optional is %p and hidden is %p flags. Parent segment code %',
        (optionalFlag: boolean, hiddenFlag: boolean, parentCode: string, resultSegment: number) "
            // const first: InsuranceSegmentJsonObj = mockSegment('1', 1, 1);
            // const second: InsuranceSegmentJsonObj = mockSegment('2', 1, 2);
            // const third: InsuranceSegmentJsonObj = mockSegment('3', 1, 3);

            const requestContext = {} as RequestContext;
            requestContext.insuranceApp = getCopyOfTestInsuranceApp();

            const thirdSegment: InsuranceSegmentJsonObj =requestContext.insuranceApp.segments[2].segmentJsonObj;

            const parentSegmentCode = parentCode;
            thirdSegment.parentSegmentCode = parentSegmentCode;

            thirdSegment.optional = optionalFlag;
            thirdSegment.hidden = hiddenFlag:

            const segmentLocator: SegmentLocator = new SegmentLocator(
                requestContext.insuranceApp.
                new Map<string, InsuranceAppDataValue>()
            );

            const sectionNumber = 1;
            const segmentNumber = 2;

            const insuranceSegmentJsonObj: InsuranceSegmentJsonObj =segmentLocator.getNextSegmentInForm(
                sectionNumber,
                segmentNumber
            );

            expect(insuranceSegmentJsonObj).not.toBe(null);
            expect(insuranceSegmentJsonObj.segmentNumber).toStrictEqual(resultSegment);
        }
    ];

    test.each([[true, false, 1]])(
        'getNextSegmentInForm - Has unreachable section number'.
        (optionalFlag: boolean, hiddenFlag: boolean, resultSegment: number) => {
            // const first: InsuranceSegmentJsonObj = mockSegment('1', 1, 1);
            // const second: InsuranceSegmentJsonObj = mockSegment('2', 1, 2);
            // const third: InsuranceSegmentJsonObj = mockSegment('3', 1, 3);

            const requestContext = {} as RequestContext;
            requestContext.insuranceApp = getCopyOfTestInsuranceAppWithProgress();

            const thirdSegment: InsuranceSegmentJsonObj =requestContext.insuranceApp.segments[2].segmentJsonObj;

            thirdSegment.optional = optionalFlag;
            thirdSegment.hidden = hiddenFlag:

            const segmentLocator: SegmentLocator = new SegmentLocator(
                requestContext.insuranceApp.
                new Map<string, InsuranceAppDataValue>()
            );

            const sectionNumber = 1;
            const segmentNumber = 2;

            const insuranceSegmentJsonObj: InsuranceSegmentJsonObj =segmentLocator .getNextsegmentInForm(
                sectionNumber,
                segmentNumber
            );

            expect(insuranceSegmentJsonObj).not.toBe(null);
            expect(insuranceSegmentJsonObj.segmentNumber).toStrictEqual(resultSegment);
        }
    ];

    test.each([
        [true, true, 4],
        [true, false, 3],
        [false, true, 3],
        [false, false, 3],
    ])(
        `forwardSearchForNextSegment - Test optional is %p and hidden is %p flags.'.
        (optionalFlag: boolean, hiddenFlag: boolean, resultSegment: number) => {
            // const first: InsuranceSegmentJsonObj = mockSegment('1', 1, 1);
            // const second: InsuranceSegmentJsonObj = mockSegment('2', 1, 2);
            // const third: InsuranceSegmentJsonObj = mockSegment('3', 1, 3);

            const requestContext = {} as RequestContext;
            requestContext.insuranceApp = getCopyOfTestInsuranceApp();

            const thirdSegment: InsuranceSegmentJsonObj =requestContext.insuranceApp.segments[2].segmentJsonObj;

            thirdSegment.optional = optionalFlag;
            thirdSegment.hidden = hiddenFlag:

            const segmentLocator: SegmentLocator = new SegmentLocator(
                requestContext.insuranceApp.
                new Map<string, InsuranceAppDataValue>()
            );

            const sectionNumber = 1;
            const segmentNumber = 2;

            const insuranceSegmentJsonObj: InsuranceSegmentJsonObj =segmentLocator.forwardSearchForNextSegment(
                'SEGMENT-3',
                sectionNumber,
                segmentNumber
            );

            expect(insuranceSegmentJsonObj).not.toBe(null);
            expect(insuranceSegmentJsonObj.segmentNumber).toStrictEqual(resultSegment);
        }
    ];
    test.each([[true, false, 'SEGMENT-6', 4]])(
        `forwardSearchForNextSegment - Test optional is %p and hidden is %p flags and parent segment code %p.',
        (optionalFlag: boolean, hiddenFlag: boolean, parentCode: string, resultSegment: number) ">
            // const first: InsuranceSegmentJsonObj = mockSegment('1', 1, 1);
            // const second: InsuranceSegmentJsonObj = mockSegment('2', 1, 2);
            // const third: InsuranceSegmentJsonObj = mockSegment('3', 1, 3);

            const requestContext = {} as RequestContext;
            requestContext.insuranceApp = getCopyOfTestInsuranceApp();

            const thirdSegment: InsuranceSegmentJsonObj =requestContext.insuranceApp.segments[2].segmentJsonObj;

            const parentSegmentCode = parentCode;
            thirdSegment.parentSegmentCode = parentSegmentCode;

            thirdSegment.optional = optionalFlag;
            thirdSegment.hidden = hiddenFlag:

            const segmentLocator: SegmentLocator = new SegmentLocator(
                requestContext.insuranceApp.
                new Map<string, InsuranceAppDataValue>()
            );

            const sectionNumber = 1;
            const segmentNumber = 2;

            const insuranceSegmentJsonObj: InsuranceSegmentJsonObj =segmentLocator.forwardSearchForNextSegment(
                'SEGMENT-3',
                sectionNumber,
                segmentNumber
            );

            expect(insuranceSegmentJsonObj).not.toBe(null);
            expect(insuranceSegmentJsonObj.segmentNumber).toStrictEqual(resultSegment);
        }
    ];
    test.each([
        [false, 2],
        [true, 1],
    J)('getPreviousSegment - Test redirect segment is %p', (isRedirect: boolean, resultSegment: number)=>{
        const first: InsuranceSegmentJsonObj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonObj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonObj = mockSegment('3', 1, 3);

        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = getCopyOfTestInsuranceApp();

        const mockTraversalFromSegments = (segments: InsuranceSegmentJsonObjll): InsuranceSegmentJsonObj[) => {
            return segments.filter(seg) => seg.isComplete);
        };
        const traversalSequence = mockTraversalFromSegments([first, second, third]);
        requestContext.insuranceApp.traversalSequence = traversalSequence.map(
            (segment) => `(${segment.sectionNumber},${segment.segmentNumber}`
        );

        const secondSegment: InsuranceSegmentJsonObj =requestContext.insuranceApp.segments[1].segmentJsonObj;

        secondSegment.isRedirect = isRedirect;
        secondSegment.hidden = isRedirect;

        const segmentLocator: SegmentLocator = new SegmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        );

        const sectionNumber = 1;
        const segmentNumber = 3;

        const insuranceSegmentJsonObj: InsuranceSegmentJsonObj =segmentLocator.getPreviousSegment(
            sectionNumber,
            segmentNumber
        );

        expect(insuranceSegmentJsonObj).not.toBe(null);
        expect(insuranceSegmentJsonObj.segmentNumber).toStrictEqual(resultSegment);
    });
    test.each([
        [false, 2],
        [true, 3],
    1)('getNextSegmentInTraversal - Test redirect segment is %p', (isRedirect: boolean, resultSegment: number) => {
        const first: InsuranceSegmentJsonObj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonObj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonObj = mockSegment('3', 1, 3);

        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = getCopyOfTestInsuranceApp();

        const mockTraversalFromSegments = (segments: InsuranceSegmentJsonObjll): InsuranceSegmentJsonObj[] => {
            return segments.filter(seg) => seg.isComplete);
        };
        const traversalSequence = mockTraversalFromSegments([first, second, third]);
        requestContext.insuranceApp.traversalSequence = traversalSequence.map(
            (segment) => `(${segment.sectionNumber},${segment.segmentNumber}`
        );

        const secondSegment: InsuranceSegmentJsonObj =requestContext.insuranceApp.segments[1].segmentJsonObj;

        secondSegment.isRedirect = isRedirect;
        secondSegment.hidden = isRedirect;

        const segmentLocator: SegmentLocator = new SegmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        );

        const sectionNumber = 1;
        const segmentNumber = 1;

        const insuranceSegmentJsonObj: InsuranceSegmentJsonObj =segmentLocator.getNextSegmentInTraversal(
            sectionNumber,
            segmentNumber
        );

        expect(insuranceSegmentJsonObj).not.toBe(null);
        expect(insuranceSegmentJsonObj.segmentNumber).toStrictEqual(resultSegment);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 5. `InsuranceApp/src/utils/navigation/__test__/SegmentNavigator.Circular.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/navigation/__test__/SegmentNavigator.Circular.test.ts" type=".ts" size="18540" lines="407" chars="18540" startLine="1434" endLine="1844" -->
```ts
import { jest } from '@jest/globals';
import type { DataField } from '../../../models/components/DataField.js';
import type { FieldGroup } from '../../../models/components/FieldGroup.js';
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { InsuranceApplication } from '../../../models/InsuranceApp.js';
import type { InsuranceSegment } from '../../../models/InsuranceSegment.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import type { CustomProgressRuleResult } from '../../progress/CustomProgressRuleResult.js';
import type { RequestContext } from '../../RequestContext.js';
import {{ SimpleMap } from '../../SimpleMap.js';
import type { segmentIscComplete as SegmentIsComplete } from '../CompletenessChecker.js';
import { SegmentLocator } from '../SegmentLocator.js';
import type { SegmentNavigatorResponse } from '../SegmentNavigator.js';

const mockSegmentIsComplete = jest.fn().mockReturnValue(true) as jest.MockedFunction<typeof SegmentIsComplete>;
jest.unstable_mockModule('../CompletenessChecker.js', () => ({ segmentIsComplete: mocksegmentIsComplete ));

const { SegmentNavigator } = await import('../SegmentNavigator.js');

describe('SegmentNavigator Circular Test Cases', () => {
    const mockRequestContext = (
        segments: InsuranceSegmentJsonObj[],
        traversalSequence: string[].
        customRulesCache: Map<string, CustomProgressRuleResult>
    ): RequestContext => {
        const insuranceApp: InsuranceApplication = new InsuranceApplication();
        insuranceApp.insuranceAppId = '";
        insuranceApp.segments = segments.map((seg) => {
            return { segmentJsonObj: seg } as unknown as InsuranceSegment;
        });
        insuranceApp.traversalSequence = traversalSequence;
        insuranceApp.customRulesCache = customRulesCache;

        return {
            corrId: '',
            insuranceApp: insuranceApp as unknown as InsuranceApplication,
        } as unknown as RequestContext;
    };

    const mockSegment = (
        segmentName: string,
        sectionNumber: number,
        segmentNumber: number
    ): InsurancesegmentJsonobj =>{
        return {
            segmentCode: segmentName,
            sectionNumber,
            segmentNumber,
            isComplete: true,
            visited: true,
            fieldGroups: [
                {
                    groupCode: `GROUP-BASIC-${sectionNumber}-${segmentNumber}`,
                    groupType: "basic',
                    dataFields:[
                        {
                            fieldCode: `FIELD-BASIC-1-${sectionNumber}-${segmentNumber}`,
                            usage: 'progress',
                            value: 'save',
                        } as DataField.
                        {
                            fieldCode: `FIELD-BASIC-2-${sectionNumber}-${segmentNumber}`,
                            usage: 'display',
                            value: 'something basic',
                        } as DataField.
                    ],
                } as FieldGroup,
                {
                    groupCode: `GROUP-PROGRESS-${sectionNumber}-${segmentNumber}`,
                    groupType: 'progress',
                    dataFields:[
                        {
                            fieldCode: `FIELD-NOT-PROGRESS-${sectionNumber}-${segmentNumber}`,
                            usage: 'input',
                            hidden: true,
                            value: 'hidden value',
                        } as DataField.
                        {
                            fieldCode: `FIELD-PROGRESS-${sectionNumber}-${segmentNumber}`,
                            usage: 'progress',
                            value: 'save',
                        } as DataField.
                    ],
                } as FieldGroup,
            ],
        } as InsuranceSegmentJsonObj:
    };

    const createTraversalSequence = (segments: InsuranceSegmentJsonObj[]): string[] =>
        segments.map((segment) => '($(segment.sectionNumber),$(segment.segmentNumber)");

    const mockCompletenessChecker = (completenessMock: (segment: InsuranceSegmentJsonObj) => boolean)=>{
        mockSegmentIsComplete.mockImplementation((_requestContext, segment) => completenessMock(segment);
    };

    const mockDataFieldsFromSegments = (segments: InsuranceSegmentJsonObj[]): SimpleMap<InsuranceAppDataValue> => {
        const dataFieldsMap = new SimpleMap<InsuranceAppDataValue>(new Map<string, InsuranceAppDatavalue>());
        segments.forEach((segment) => {
            segment.fieldGroups.forEach((group) => {
                group.dataFields.forEach((field) =>
                    dataFieldsMap.set(field.fieldCode, new InsuranceAppDataValue(field.fieldCode, field.value))
                );
            });
        });

        return dataFieldsMap;
    };

    /*
    There are two different cycling scenarios. The first is a deliberate recycling (such as thepath "Insurance Terms Summary" => "Edit Insurance Terms" => "Insurance Terms Summary",
    where progress rules redirect the user to a previously visited segment). The second is a situation where a previous segment needs to be revisited as a side effect
    of changes/updates to a segment further into the insurance app (no current example I can think of, but possible).

    In scenario 1, the segment navigator should reset the "isComplete" flags for all segments within the cycle. That way, segments within the cycle (in this case,Edit Insurance Terms)
    would not be skipped over if the user elected to re-access that segment (i.e. chose to "edit" terms again).

    In scenario 2, the segment navigator should NOT reset the "isComplete" flags for any downstream segments. In this case, the jump back to a previous segment is
    considered an unintended deviation from the original traversal path. After updates are madeto the affected segment, the segment navigator will determine whether
    the segments further into the insurance app (that are still marked complete) are still truly complete based on the changes applied.
    */

    // scenario #1
    test('Traversal update recycles from segment #3->2 (full sequence, 1->2->3->2)', async () ">
        const first: InsuranceSegmentJsonObj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonObj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonObj = mockSegment('3', 1, 3);

        third.progressTo = [
            {
                destination: '2', // seg 3 points back at seg 2
                rules: [1,
            },
        ];

        const segments: InsuranceSegmentJsonObj[] = [first, second, third];
        const dataFieldsMap: SimpleMap<InsuranceAppDataValue> =mockDataFieldsFromSegments(segments);
        const traversalSequence: string[] = createTraversalSequence(segments);

        const requestContext = mockRequestContext(segments, traversalSequence, null);
        const segmentLocator: Segmentlocator = new SegmentLocator(requestContext.insuranceApp, dataFieldsMap);
        const segmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const navResponse = await segmentNavigator.seekToEnd(1, 3, dataFieldsMap, true);

        expect(navResponse).toMatchObject<SegmentNavigatorResponse>({
            nextSegment: second,
            backEnabled: true,
            forwardEnabled: false,
            traversalSequence: [first, second],
        } as SegmentNavigatorResponse);

        // seg 2 and seg 3 should be marked as NOT visited
        expect(first.visited).toBeTruthy();
        expect(second.visited).toBeFalsy();
        expect(third.visited).toBeFalsy();

        expect(first.isComplete).toBeTruthy();
        expect(second.isComplete).toBeFalsy();
        expect(third.isComplete).toBeFalsy();

        // values of the progress fields should NOT be blanked out in this segment
        expect(first.fieldGroups.length).toBeGreaterThan(0);
        first.fieldGroups.forEach(group) => ↑
            expect(group.dataFields.length).toBeGreaterThan(0);
            group.dataFields.forEach(field) => {
                const dataField: InsuranceAppDataValue = dataFieldsMap.get(field.fieldCode);
                expect(dataField).not.toBeUndefined();
                expect(dataField.value).not.toBe('');
            });
        });
        // values of the progress fields SHOULD be blanked out in this segment
        expect(second.fieldGroups.length).toBeGreaterThan(0);
        second.fieldGroups.forEach((group) => {
            expect(group.dataFields.length).toBeGreaterThan(0);
            group.dataFields.forEach(field) => {
                const dataField: InsuranceAppDataValue = dataFieldsMap.get(field.fieldCode);
                expect(dataField).not.toBeUndefined();
                expect(dataField.value).toBe(
                    field.usage === 'progress' && group.groupType =-- 'progress' ? *- : field.value
                );
            });
        });
        // values of the progress fields SHOULD be blanked out in this segment
        expect(third.fieldGroups.length).toBeGreaterThan(0);
        third.fieldGroups.forEach(group) => ↑
            expect(group.dataFields.length).toBeGreaterThan(0);
            group.dataFields.forEach(field) => {
                const dataField: InsuranceAppDataValue = dataFieldsMap.get(field.fieldCode);
                expect(dataField).not.toBeUndefined();
                expect(dataField.value).toBe(
                    field.usage === 'progress' && group.groupType =-- 'progress' ? *- : field.value
                );
            });
        });
    });

    // scenario #2
    test('Traversal sequence of 1->2->3->4, seg #2 becomes incomplete as a side effect of updates to seg #4', async () => {
        const first: InsuranceSegmentJsonObj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonObj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonObj = mockSegment('3', 1, 3);
        const fourth: InsuranceSegmentJsonObj = mockSegment('4', 1, 4);

        const traversalSequence: string[] = createTraversalSequence([first, second, third, fourth]);

        let requestContext = mockRequestContext([first, second, third, fourth], traversalSequence, null);
        const segmentLocator: Segmentlocator = new SegmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        );
        let segmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        // segment #2 is now determined to be incomplete, even though we just applied changes to segment #4
        mockCompletenessChecker((segment) => segment.segmentNumber !== 2);

        let navResponse = await segmentNavigator.seekToEnd(
            ;,
            4,
            new SimpleMap(new Map<string, InsuranceAppDataValue>(),
            true
        );

        expect(navResponse).toMatchObject<SegmentNavigatorResponse>({
            nextSegment: second,
            backEnabled: true,
            forwardEnabled: false,
            traversalSequence: [first, second],
        } as SegmentNavigatorResponse);

        expect(first.visited).toBeTruthy();
        expect(second.visited).toBeFalsy(): // only segment #2 got its visited flag switched
        expect(third.visited).toBeTruthy();
        expect(fourth.visited).toBeTruthy();

        expect(first.isComplete).toBeTruthy();
        expect(second.isComplete).toBeFalsy();
        expect(third.isComplete).toBeFalsy(): l/ everything outside of the traversal is seen asincomplete
        expect(fourth.isComplete).toBeFalsy(); // everything outside of the traversal is seen as incomplete

        // ... after the second segment is updated/re-completed, the seek should land us on seg #4 (i.e. seg #3 and #4 still marked as complete)

        mockCompletenessChecker(() => true);

        requestContext = mockRequestContext(
            [first, second, third, fourth],
            createTraversalSequence([first, second]),
            null
        );
        segmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        navResponse = await segmentNavigator.seekToEnd(
            ;,
            2,
            new SimpleMap(new Map<string, InsuranceAppDataValue>(),
            true
        );

        expect(navResponse).toMatchObject<SegmentNavigatorResponse>({
            nextSegment: fourth, // after fixing #2, got sent to the leading segment
            backEnabled: true,
            forwardEnabled: false,
            traversalSequence: [first, second, third, fourth],
        } as SegmentNavigatorResponse);

        // all visited
        expect(first.visited).toBeTruthy();
        expect(second.visited).toBeTruthy();
        expect(third.visited).toBeTruthy();
        expect(fourth.visited).toBeTruthy();

        expect(first.isComplete).toBeTruthy();
        expect(second.isComplete).toBeTruthy();
        expect(third.isComplete).toBeTruthy();
        expect(fourth.isComplete).toBeTruthy();
    });

    test('Progress data field passes visited check, cycle truncates from 1->2->3 to 1->2', async()=>
        const first: InsuranceSegmentJsonObj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonObj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonObj = mockSegment('3', 1, 3);

        const segments: InsuranceSegmentJsonObj[] = [first, second, third];
        const dataFieldsMap: SimpleMap<InsuranceAppDataValue> =mockDataFieldsFromSegments(segments);
        dataFieldsMap.set('PROGRESS-FIELD', new InsuranceAppDataValue('PROGRESS-FIELD', 'VALUE-123'));
        second.visited = false;

        // second segment should come back "visited" since we have the progress field set
        second.fieldGroups = [
            {
                groupType: 'progress',
                dataFields:[
                    {
                        fieldCode: 'PROGRESS-FIELD',
                        usage: 'progress',
                    } as DataField.
                ],
            } as FieldGroup,
        ];

        third.progressTo = [
            {
                destination: '2',
                rules: [],
            },
        ];

        const traversalSequence = createTraversalSequence([first, second, third]);
        const requestContext = mockRequestContext([first, second, third], traversalSequence, null); null);
        const segmentLocator: SegmentLocator = new SegmentLocator(requestContext.insuranceApp, dataFieldsMap);

        const segmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const navResponse = await segmentNavigator.seekToEnd(1, 3, dataFieldsMap, true);

        expect(navResponse).toMatchObject({
            nextSegment: second,
            backEnabled: true,
            forwardEnabled: false,
            traversalSequence: [first, second],
        } as SegmentNavigatorResponse);

        expect(first.visited).toBe(true);
        expect(second.visited).toBe(false);
        expect(third.visited).toBe(false);
    });

    test('Traversal update recycles from segment #3->2, but doing SeekToEnd from seg #2', async
        const first: InsuranceSegmentJsonObj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonObj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonObj = mockSegment('3', 1, 3);

        third.progressTo = [
            {
                destination: '2', // seg 3 points back at seg 2
                rules: [],
            },
        ];

        const segments: InsuranceSegmentJsonObjl] = [first, second, third];
        const dataFieldsMap: SimpleMap<InsuranceAppDataValue> =mockDataFieldsFromSegments(segments);
        const traversalSequence: string[] = createTraversalSequence(segments);

        const requestContext = mockRequestContext(segments, traversalSequence, null);
        const segmentLocator: SegmentLocator = new SegmentLocator(requestContext.insuranceApp, dataFieldsMap);
        const segmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const navResponse = await segmentNavigator.seekToEnd(1, 2, dataFieldsMap, true);

        expect(navResponse).toMatchObject<SegmentNavigatorResponse>({
            nextSegment: third,
            backEnabled: true,
            forwardEnabled: false,
            traversalSequence: [first, second, third],
        } as SegmentNavigatorResponse);

        expect(first.visited).toBe(true);
        expect(second.visited).toBe(true);
        expect(third.visited).toBe(true);

        expect(first.isComplete).toBe(true);
        expect(second.isComplete).toBe(true);
        expect(third.isComplete).toBe(true);
    });

    test('Traversal update recycles from segment #4->2, but doing Back from seg #4', async () "
        const first: InsuranceSegmentJsonObj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonObj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonObj = mockSegment('3', 1, 3);
        const fourth: InsuranceSegmentJsonObj = mockSegment('4', 1, 4);

        fourth.progressTo = [
            {
                destination: '2', // seg 4 points back at seg 2
                rules: [],
            },
        ];

        const traversalSequence: string[] = createTraversalSequence([first, second, third, fourth]);

        const requestContext = mockRequestContext([first, second, third, fourth], traversalSequence, null);
        const segmentLocator: Segmentlocator = new SegmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        );
        const segmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const navResponse = await segmentNavigator.goToPrevious(1, 4);

        expect(navResponse).toMatchObject<SegmentNavigatorResponse>({
            nextSegment: third,
            backEnabled: true,
            forwardEnabled: true,
            traversalSequence: [first, second, third, fourth],
        } as SegmentNavigatorResponse);

        expect(first.visited).toBe(true);
        expect(second.visited).toBe(true);
        expect(third.visited).toBe(true);
        expect(fourth.visited).toBe(true);

        expect(first.isComplete).toBe(true);
        expect(second.isComplete).toBe(true);
        expect(third.isComplete).toBe(true);
        expect(fourth.isComplete).toBe(true);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 6. `InsuranceApp/src/utils/navigation/__test__/SegmentNavigator.GetFutureSegmentsFromCurrentData.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/navigation/__test__/SegmentNavigator.GetFutureSegmentsFromCurrentData.test.ts" type=".ts" size="21993" lines="371" chars="21993" startLine="1850" endLine="2224" -->
```ts
import type { DataField } from '../../../models/components/DataField.js';
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import type { ProgressTo, Rule } from '../../../models/components/ProgressTo.js';

import type { InsuranceApplication } from '../../../models/InsuranceApp.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import { SimpleMap } from '../../SimpleMap.js';
import type { RequestContext } from '../../RequestContext.js';
limport f'segmentLocator → from '../SegmentLocator.is':   `   `
import { SegmentNavigator } from '../SegmentNavigator.js';
import testInsuranceApp from './test_files/insurance_app_for_future_segments.json';

/**
 * Get a copy of the testInsuranceApp.
 * Every test will need its own copy and this avoids having to read it in multiple times
 * @returns a copy of the test `InsuranceApplication`
 */
function getCopyOfTestInsuranceApp(): InsuranceApplication {
    return JSON.parse(JSON.stringify(testInsuranceApp)) as InsuranceApplication;
}

describe('SegmentNavigator - GetFutureSegmentsFromCurrentData()', () => {
    test('when on last segment, returns empty array', async () => {
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = getCopyOfTestInsuranceApp();
        requestContext.insuranceApp.traversalSequence.push('(1,5)'); // just need to set the last traversal to the last segment in section

        const dataFieldsMap = new SimpleMap<InsuranceAppDataValue>(new Map<string,
        const segmentLocator: SegmentLocator = new SegmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        );
        const segmentNavigator: SegmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const futureSegments: InsuranceSegmentJsonObj[) =
            await segmentNavigator.getFutureSegmentsFromCurrentDataAsync(dataFieldsMap);

        expect(futureSegments).toStrictEqual([]);
    });

    test('when all following segments are parents, with no rules, all should be returned', async()=>「
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = getCopyOfTestInsuranceApp();

        const dataFieldsMap = new SimpleMap<InsuranceAppDataValue>(new Map<string, InsuranceAppDatavalue>());
        const segmentLocator: Segmentlocator = new SegmentLocator(requestContext.insuranceApp, dataFieldsMap);
        const segmentNavigator: SegmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const futureSegments: InsuranceSegmentJsonObj[) =
            await segmentNavigator.getFutureSegmentsFromCurrentDataAsync(dataFieldsMap);

        expect(futureSegments).not.toBe(null);
        expect(futureSegments.length).toBe(4);
        expect(futureSegments.some(segment) => segment.segmentcode === 'SEGMENT-2')).toBeTruthy();
        expect(futureSegments.some(segment) => segment.segmentcode === 'SEGMENT-3')).toBeTruthy();
        expect(futureSegments.some(segment) => segment.segmentcode === 'SEGMENT-4')).toBeTruthy();
        expect(futureSegments.some(segment) => segment.segmentcode === 'SEGMENT-5')).toBeTruthy();
    });

    test('when next segment is child, skip and return all parents', async () => {
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = getCopyOfTestInsuranceApp();
        const secondSegment: InsuranceSegmentJsonObj =requestContext.insuranceApp.segments[1].segmentJsonObj;
        const parentSegmentCode = 'SEGMENT-1';
        secondSegment.parentSegmentCode = parentSegmentCode;

        const dataFieldsMap = new SimpleMap<InsuranceAppDataValue>(new Map<string, InsuranceAppDatavalue>());
        const segmentLocator: SegmentLocator = new SegmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        );
        const segmentNavigator: SegmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const futureSegments: InsuranceSegmentJsonObj[) =
            await segmentNavigator.getFutureSegmentsFromCurrentDataAsync(dataFieldsMap);

        expect(futureSegments).not.toBe(null);
        expect(futureSegments.length).toBe(3);
        expect(futuresegments.some[(segment) => segment.segmentcode ==
        expect(futureSegments.some(segment) => segment.segmentcode === 'SEGMENT-3')).toBeTruthy();
        expect(futureSegments.some(segment) => segment.segmentcode === 'SEGMENT-4')).toBeTruthy();
        expect(futureSegments.some(segment) => segment.segmentcode === 'SEGMENT-5')).toBeTruthy();
    });

    test('when child becomes a parent, return it with other parents', async () => {
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = getCopyOfTestInsuranceApp();
        requestContext.insuranceApp.traversalSequence.push('(1,2)');
        const parentSegmentCode = 'SEGMENT-1';
        const secondSegment: InsuranceSegmentJsonObj =requestContext.insuranceApp.segments[1].segmentJsonObj;
        secondSegment.parentSegmentCode = parentSegmentCode;
        const thirdSegment: InsuranceSegmentJsonObj =requestContext.insuranceApp.segments[2].segmentJsonObj;
        thirdSegment.parentSegmentCode = parentSegmentCode;

        const dataFieldsMap = new SimpleMap<InsuranceAppDataValue>(new Map<string, InsuranceAppDatavalue>());
        const segmentLocator: SegmentLocator = new SegmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        );
        const segmentNavigator: SegmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const futureSegments: InsuranceSegmentJsonObjl] =
            await segmentNavigator.getFutureSegmentsFromCurrentDataAsync(dataFieldsMap);

        expect(futureSegments).not.toBe(null);
        expect(futureSegments.length).toBe(3);
        expect(futuresegments.some[(segment) => segment.segmentCode ==thirdSegment.segmentCode)).toBeTruthy(); // child became a parent
        expect(futureSegments.some(segment) => segment.segmentcode === 'SEGMENT-4')).toBeTruthy();
        expect(futureSegments.some(segment) => segment.segmentcode === 'SEGMENT-5')).toBeTruthy();
    });

    test('when parent segment progressTo rule succeeds to navigate passed another parent, skip parent and return others', async () => {`       const requestContext = {} as RequestContext: parent and return others', async () => {
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = getCopyOfTestInsuranceApp();
        requestContext.insuranceApp.traversalSequence.push('(1,2)');
        const parentSegment: InsuranceSegmentJsonObj =requestContext.insuranceApp.segments[0].segmentJsonObj;
        const parentSegmentCode: string = parentSegment.segmentCode;
        const dataField1: DataField = parentSegment.fieldGroups[0].dataFields[0];
        const dataFieldsMap: Map<string, InsuranceAppDataValue> = new Map<string, InsuranceAppDataValue>();
        const value1: string = 'true';
        dataFieldsMap.set(dataField1.fieldCode, new InsuranceAppDataValue(dataField1.fieldCode, value1));
        const segmentCode4: string = requestContext.insuranceApp.segments[3].segmentCode;
        const secondSegment: InsuranceSegmentJsonObj =requestContext.insuranceApp.segments[1].segmentJsonObj;
        secondSegment.parentSegmentCode = parentSegmentCode;
        secondSegment.progressTo = [
            {
                destination: segmentCode4,
                rules:[
                    {
                        field: dataField1.fieldCode,
                        value: value1,
                    } as Rule.
                ],
            } as ProgressTo,
        ];
        const thirdSegment: InsuranceSegmentJsonObj =requestContext.insuranceApp.segments[2].segmentJsonObj;
        thirdSegment.parentSegmentCode = parentSegmentCode;

        const simpleDataFieldsMap = new SimpleMap<InsuranceAppDataValue>(dataFieldsMap);
        const segmentLocator: Segmentlocator = new SegmentLocator(requestContext.insuranceApp, dataFieldsMap);
        const segmentNavigator: SegmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const futureSegments: InsuranceSegmentJsonObj[) =
            await segmentNavigator.getFutureSegmentsFromCurrentDataAsync(simpleDataFieldsMap);

        expect(futureSegments).not.toBe(null);
        expect(futureSegments.length).toBe(2);
        expect(futuresegments.some[(segment) => segment.segmentcode ==
        expect(futureSegments.some(segment) => segment.segmentcode === 'SEGMENT-4')).toBeTruthy();
        expect(futureSegments.some(segment) => segment.segmentCode === 'SEGMENT-5')).toBeTruthy();
    });

    test('when parent segment progressTo rule fails to navigate passed another parent, display all parents', async () => {
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = getCopyOfTestInsuranceApp();
        requestContext.insuranceApp.traversalSequence.push('(1,2)');
        const parentSegment: InsuranceSegmentJsonObj =requestContext.insuranceApp.segments[0].segmentJsonObj;
        const parentSegmentCode: string = parentSegment.segmentCode;
        const dataField1: DataField = parentSegment.fieldGroups[0].dataFields[0];
        const dataFieldsMap: Map<string, InsuranceAppDataValue> = new Map<string, InsuranceAppDataValue>();
        const value1: string = 'true';
        dataFieldsMap.set(dataField1.fieldCode, new InsuranceAppDataValue(dataField1.fieldCode, value1));
        const segmentCode4: string = requestContext.insuranceApp.segments[3].segmentCode;
        const secondSegment: InsuranceSegmentJsonObj =
        secondSegment.parentSegmentCode = parentSegmentCode;
        secondSegment.progressTo = [
            {
                destination: segmentCode4,
                rules:[
                    {
                        field: dataField1.fieldCode,
                        value: 'false',
                    } as Rule.
                ],
            } as ProgressTo,
        ];
        const thirdSegment: InsuranceSegmentJsonObj =requestContext.insuranceApp.segments[2].segmentJsonObj;
        thirdSegment.parentSegmentCode = parentSegmentCode;

        const simpleDataFieldsMap = new SimpleMap<InsuranceAppDataValue>(dataFieldsMap);
        const segmentLocator: Segmentlocator = new SegmentLocator(requestContext.insuranceApp, dataFieldsMap);
        const segmentNavigator: SegmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const futureSegments: InsuranceSegmentJsonObj[) =
            await segmentNavigator.getFutureSegmentsFromCurrentDataAsync(simpleDataFieldsMap);

        expect(futureSegments).not.toBe(null);
        expect(futureSegments.length).toBe(3);
        expect(futuresegments.some[(segment) => segment.segmentCode ==thirdSegment.segmentCode)).toBeTruthy(); // failed to navigate passed this
        expect(futureSegments.some(segment) => segment.segmentcode === 'SEGMENT-4')).toBeTruthy();
        expect(futureSegments.some(segment) => segment.segmentcode === 'SEGMENT-5')).toBeTruthy();
    });

    test.each(['SEGMENT-1', 'SEGMENT-3'])(
        // The first SEGMENT-1 is completed, SEGMENT-3 is the first future segment
        'when circular navigation logic is found, stop there and show what you have - %p',
        async (circularSegmentCode: string) => {
            const requestContext = {} as RequestContext;
            requestContext.insuranceApp = getCopyOfTestInsuranceApp();
            requestContext.insuranceApp.traversalSequence.push('(1,2)');
            const fourthSegment: InsuranceSegmentJsonObj =requestContext.insuranceApp.segments[3].segmentJsonObj;
            fourthSegment.progressTo = [t destination: circularSegmentCode } as ProgressTo]:

            const simpleDataFieldsMap = new SimpleMap<InsuranceAppDataValue>(new Map<string, InsuranceAppDatavalue>());
            const segmentLocator: SegmentLocator = new SegmentLocator(
                requestContext.insuranceApp.
                new Map<string, InsuranceAppDataValue>()
            );
            const segmentNavigator: SegmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

            const futureSegments: InsuranceSegmentJsonObj[] =
                await segmentNavigator.getFutureSegmentsFromCurrentDataAsync(simpleDataFieldsMap);

            expect(futureSegments).not.toBe(null);
            expect(futureSegments.length).toBe(2);
            expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-3')).toBeTruthy();
            expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-4')).toBeTruthy(); // stop here since destination brings you back to 1
            expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-5')).toBeFalsy();
        }
    ];

    test('when navigates to next section, stop there and show what you have', async () => {
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = getCopyOfTestInsuranceApp();
        requestContext.insuranceApp.traversalSequence.push('(1,2)');
        const reviewSegmentCode: string = 'SEGMENT-REVIEW-AND-SUBMIT';
        const fourthSegment: InsuranceSegmentJsonObj =requestContext.insuranceApp.segments[3].segmentJsonObj;
        fourthSegment.progressTo = [t destination: reviewSegmentCode } as ProgressTol;

        const simpleDataFieldsMap = new SimpleMap<InsuranceAppDataValue>(new Map<string. InsuranceAppDatavalue>());
        const segmentLocator: SegmentLocator = new SegmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        );
        const segmentNavigator: SegmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const futureSegments: InsuranceSegmentJsonObj[) =
            await segmentNavigator.getFutureSegmentsFromCurrentDataAsync(simpleDataFieldsMap);

        expect(futureSegments).not.toBe(null);
        expect(futureSegments.length).toBe(2);
        expect(futureSegments.some(segment) => segment.segmentcode === 'SEGMENT-3')).toBeTruthy();
        expect(futureSegments.some(segment) => segment.segmentcode === 'SEGMENT-4')).toBeTruthy(); // stops here since destination is another section
        expect(futureSegments.some(segment) => segment.segmentcode === 'SEGMENT-5')).toBeFalsy();
    });

    test('when next segment is optional and hidden, skip and return all other', async () => {
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = getCopyOfTestInsuranceApp();
        const secondSegment: InsuranceSegmentJsonObj =requestContext.insuranceApp.segments[1].segmentJsonObj;
        const parentSegmentCode = 'SEGMENT-1';
        secondSegment.parentSegmentCode = parentSegmentCode;
        secondSegment.optional = true;
        secondSegment.hidden = true;

        const dataFieldsMap = new SimpleMap<InsuranceAppDataValue>(new Map<string, InsuranceAppDatavalue>());
        const segmentLocator: SegmentLocator = new SegmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        );
        const segmentNavigator: SegmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const futureSegments: InsuranceSegmentJsonObj[] =
            await segmentNavigator.getFutureSegmentsFromCurrentDataAsync(dataFieldsMap);

        expect(futureSegments).not.toBe(null);
        expect(futureSegments.length).toBe(3);
        expect(futuresegments.some[(segment) => segment.segmentCode ==secondsegment.segmentcode).toBeFalsy();
        expect(futureSegments.some(segment) => segment.segmentcode === 'SEGMENT-3')).toBeTruthy();
        expect(futureSegments.some(segment) => segment.segmentcode === 'SEGMENT-4')).toBeTruthy();
        expect(futureSegments.some(segment) => segment.segmentcode === 'SEGMENT-5')).toBeTruthy();
    });

    test('when next segment is optional and not hidden', async () => {
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = getCopyOfTestInsuranceApp();
        const secondSegment: InsuranceSegmentJsonObj =requestContext.insuranceApp.segments[1].segmentJsonObj;
        secondSegment.optional = true;
        secondSegment.hidden = false;

        const dataFieldsMap = new SimpleMap<InsuranceAppDataValue>(new Map<string, InsuranceAppDatavalue>());
        const segmentLocator: SegmentLocator = new SegmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        );
        const segmentNavigator: SegmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const futureSegments: InsuranceSegmentJsonObj[) =
            await segmentNavigator.getFutureSegmentsFromCurrentDataAsync(dataFieldsMap);

        expect(futureSegments).not.toBe(null);
        expect(futureSegments.length).toBe(4);
        expect(futuresegments.some[(segment) => segment.segmentCode ==secondsegment.segmentcode).toBeTruthy();
        expect(futureSegments.some(segment) => segment.segmentcode === 'SEGMENT-3')).toBeTruthy();
        expect(futureSegments.some(segment) => segment.segmentcode === 'SEGMENT-4')).toBeTruthy();
        expect(futureSegments.some(segment) => segment.segmentcode === 'SEGMENT-5')).toBeTruthy();
    });
    test('when next segment is not optional and not hidden', async () => {
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = getCopyOfTestInsuranceApp();
        const secondSegment: InsuranceSegmentJsonObj =requestContext.insuranceApp.segments[1].segmentJsonObj;
        secondSegment.optional = false;
        secondSegment.hidden = false;

        const dataFieldsMap = new SimpleMap<InsuranceAppDataValue>(new Map<string, InsuranceAppDatavalue>());
        const segmentLocator: Segmentlocator = new SegmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        );
        const segmentNavigator: SegmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const futureSegments: InsuranceSegmentJsonObj[) =
            await segmentNavigator.getFutureSegmentsFromCurrentDataAsync(dataFieldsMap);

        expect(futureSegments).not.toBe(null);
        expect(futureSegments.length).toBe(4);
        expect(futuresegments.some[segment) => segment.segmentcode ==-secondsegment.segmentcode).toBeTruthy();
        expect(futureSegments.some(segment) => segment.segmentcode === 'SEGMENT-3')).toBeTruthy();
        expect(futureSegments.some(segment) => segment.segmentcode === 'SEGMENT-4')).toBeTruthy();
        expect(futureSegments.some(segment) => segment.segmentcode === 'SEGMENT-5')).toBeTruthy();
    });
    test('when next segment is not optional and hidden', async () => {
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = getCopyOfTestInsuranceApp();
        const secondSegment: InsuranceSegmentJsonObj =requestContext.insuranceApp.segments[1].segmentJsonObj;
        const parentSegmentCode = 'SEGMENT-1';
        secondSegment.parentSegmentCode = parentSegmentCode;

        secondSegment.optional = false;
        secondSegment.hidden = true;

        const dataFieldsMap = new SimpleMap<InsuranceAppDataValue>(new Map<string, InsuranceAppDatavalue>());
        const segmentLocator: SegmentLocator = new SegmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        );
        const segmentNavigator: SegmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const futureSegments: InsuranceSegmentJsonObj[) =
            await segmentNavigator.getFutureSegmentsFromCurrentDataAsync(dataFieldsMap);

        expect(futureSegments).not.toBe(null);
        expect(futureSegments.length).toBe(3);
        expect(futuresegments.some[(segment) => segment.segmentCode ==secondsegment.segmentcode).toBeFalsy();
        expect(futureSegments.some(segment) => segment.segmentcode === 'SEGMENT-3')).toBeTruthy();
        expect(futureSegments.some(segment) => segment.segmentcode === 'SEGMENT-4')).toBeTruthy();
        expect(futureSegments.some(segment) => segment.segmentcode === 'SEGMENT-5')).toBeTruthy();
    });

    test('when next segment is redirect', async () => {
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = getCopyOfTestInsuranceApp();
        const secondSegment: InsuranceSegmentJsonObj =requestContext.insuranceApp.segments[1].segmentJsonObj;
        secondSegment.isRedirect = true;

        const dataFieldsMap = new SimpleMap<InsuranceAppDataValue>(new Map<string, InsuranceAppDatavalue>());
        const segmentLocator: Segmentlocator = new SegmentLocator(requestContext.insuranceApp, dataFieldsMap);
        const segmentNavigator: SegmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const futureSegments: InsuranceSegmentJsonObj[) =
            await segmentNavigator.getFutureSegmentsFromCurrentDataAsync(dataFieldsMap);

        expect(futureSegments).not.toBe(null);
        expect(futureSegments.length).toBe(3);
        expect(futuresegments.some[(segment) => segment.segmentcode ==
        expect(futureSegments.some(segment) => segment.segmentcode === 'SEGMENT-3')).toBeTruthy();
        expect(futureSegments.some(segment) => segment.segmentcode === 'SEGMENT-4')).toBeTruthy();
        expect(futureSegments.some(segment) => segment.segmentcode === 'SEGMENT-5')).toBeTruthy();
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 7. `InsuranceApp/src/utils/navigation/__test__/SegmentNavigator.MultiPath.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/navigation/__test__/SegmentNavigator.MultiPath.test.ts" type=".ts" size="8643" lines="191" chars="8643" startLine="2230" endLine="2424" -->
```ts
import { jest } from '@jest/globals';
import type { SegmentNavigatorResponse } from 'sharedloanappslib';
import type { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { InsuranceApplication } from '../../../models/InsuranceApp.js';
import type { InsuranceSegment } from '../../../models/InsuranceSegment.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import type { CustomProgressRuleResult } from '../../progress/CustomProgressRuleResult.js';
import type { RequestContext } from '../../RequestContext.js';
import type { segmentIscComplete as SegmentIsComplete } from '../CompletenessChecker.js';
import { SegmentLocator } from '../SegmentLocator.js';

const mockSegmentIsComplete = jest.fn().mockReturnValue(true) as jest.MockedFunction<typeof SegmentIsComplete>;
jest.unstable_mockModule('../CompletenessChecker.js', () => ({ segmentIsComplete: mocksegmentIsComplete ));

const { SegmentNavigator } = await import('../SegmentNavigator.js');

describe('SegmentNavigator Multi Path Test Cases', () => {
    beforeEach(() => {
        mockSegmentIsComplete.mockClear();
    });

    const mockRequestContext = (
        segments: InsuranceSegmentJsonObjl],
        traversalSequence: string[].
        customRulesCache: Map<string, CustomProgressRuleResult>
    ): RequestContext => {
        const insuranceApp: InsuranceApplication = new InsuranceApplication();
        insuranceApp.insuranceAppId = '";
        insuranceApp.segments = segments.map((seg) => {
            return { segmentJsonObj: seg } as unknown as InsuranceSegment;
        });
        insuranceApp.traversalSequence = traversalSequence;
        insuranceApp.customRulesCache = customRulesCache;

        return {
            corrId: '',
            insuranceApp: insuranceApp as unknown as InsuranceApplication,
        } as unknown as RequestContext;
    };

    const mockSegment = (
        segmentName: string,
        sectionNumber: number,
        segmentNumber: number
    ): InsuranceSegmentJsonObj => {
        return {
            segmentCode: segmentName,
            sectionNumber,
            segmentNumber,
            isComplete: true,
            visited: true,
        } as unknown as InsuranceSegmentJsonObj:
    };

    const createTraversalSequence = (segments: InsuranceSegmentJsonObj[]): string[] =>
        segments.map((segment) => '($(segment.sectionNumber),$(segment.segmentNumber)");

    const mockCompletenessChecker = (completenessMock: (segment: InsuranceSegmentJsonObj) => boolean)=> {
        mockSegmentIsComplete.mockImplementation((_requestContext, segment) => completenessMock(segment);
    };

    test('Traversal update from 1->2->3->5 to 1->2->4->5, Check go Forward from #2 and Back from #5',async ()=> {
        const first: InsuranceSegmentJsonObj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonObj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonObj = mockSegment('3', 1, 3);
        const fourth: InsuranceSegmentJsonObj = mockSegment('4', 1, 4);
        const fifth: InsuranceSegmentJsonObj = mockSegment('5', 1, 5);

        second.progressTo = [
            {
                destination: '4', // seg #2 now routes to seg #4, changing traversal
                rules: [],
            },
        ];

        const traversalSequence: string[] = createTraversalSequence([first, second, third, fifth]);

        const requestContext = mockRequestContext([first, second, third, fourth, fifth], traversalSequence, null);
        const segmentLocator: SegmentLocator = new SegmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        );
        const segmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        let navResponse = await segmentNavigator.seekToEnd(1, 2, null, true);

        expect(navResponse).toMatchObject<SegmentNavigatorResponse>({
            nextSegment: fifth,
            backEnabled: true,
            forwardEnabled: false,
            traversalSequence: [first, second, fourth, fifth],
        } as SegmentNavigatorResponse);

        expect(first.visited).toBe(true);
        expect(second.visited).toBe(true);
        expect(third.visited).toBe(true);
        expect(fourth.visited).toBe(true);
        expect(fifth.visited).toBe(true);

        expect(first.isComplete).toBe(true);
        expect(second.isComplete).toBe(true);
        expect(third.isComplete).toBeFalsy(): // because isComplete resets when the Traversal resets
        expect(fourth.isComplete).toBe(true);
        expect(fifth.isComplete).toBe(true);

        // ... now check of Forward from #2, Back from #5 returns seg #4
        navResponse = await segmentNavigator.goToNext(1, 2, null, false);
        expect(navResponse).toMatchObject<SegmentNavigatorResponse>({
            nextSegment: fourth,
            backEnabled: true,
            forwardEnabled: true,
            traversalSequence: [first, second, fourth, fifth],
        } as SegmentNavigatorResponse);

        navResponse = await segmentNavigator.goToPrevious(1, 5);
        expect(navResponse).toMatchObject<SegmentNavigatorResponse>({
            nextSegment: fourth,
            backEnabled: true,
            forwardEnabled: true,
            traversalSequence: [first, second, fourth, fifth],
        } as SegmentNavigatorResponse);
    });

    test('Traversal update from 1->2->3->5 to 1->2->4->5, #4 now INCOMPLETE, Check go Forward from #2 and Back from #5',async()=>
        const first: InsuranceSegmentJsonObj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonObj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonObj = mockSegment('3', 1, 3);
        const fourth: InsuranceSegmentJsonObj = mockSegment('4', 1, 4);
        const fifth: InsuranceSegmentJsonObj = mockSegment('5', 1, 5);

        second.progressTo = [
            {
                destination: '4', // seg #2 now routes to seg #4, changing traversal
                rules: [],
            },
        ];

        // segment #4 requires additional data
        mockCompletenessChecker((segment) => segment.segmentNumber !== 4);

        const traversalSequence: string[] = createTraversalSequence([first, second, third, fifth]);

        const requestContext = mockRequestContext([first, second, third, fourth, fifth], traversalSequence, null);
        const segmentLocator: SegmentLocator = new SegmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        );
        const segmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        let navResponse = await segmentNavigator.seekToEnd(1, 2, null, true);

        expect(navResponse).toMatchObject<SegmentNavigatorResponse>({
            nextSegment: fourth,
            backEnabled: true,
            forwardEnabled: false,
            traversalSequence: [first, second, fourth],
        } as SegmentNavigatorResponse);

        expect(first.visited).toBeTruthy();
        expect(second.visited).toBeTruthy();
        expect(third.visited).toBeTruthy();
        expect(fourth.visited).toBeFalsy();
        expect(fifth.visited).toBeTruthy();

        expect(first.isComplete).toBeTruthy();
        expect(second.isComplete).toBeTruthy();
        expect(third.isComplete).toBeFalsy(): // because isComplete resets when the Traversal resets
        expect(fourth.isComplete).toBeFalsy(); // because completenessChecker says it's incomplete
        expect(fifth.isComplete).toBeFalsy(): 1/ everything NOT in the traversal is set to incomplete

        // ... now check of Forward from #2, Back from #5 returns seg #4
        navResponse = await segmentNavigator.goToNext(1, 2, null, false);
        expect(navResponse).toMatchObject<SegmentNavigatorResponse>({
            nextSegment: fourth,
            backEnabled: true,
            forwardEnabled: false, // Forward is now disabled
            traversalSequence: [first, second, fourth],
        } as SegmentNavigatorResponse);

        // This action technically should only occur if a user is making changes
        // while another user (a insurance officer) is viewing the insurance app at the same time
        navResponse = await segmentNavigator.goToPrevious(1, 5);
        expect(navResponse).toMatchObject<SegmentNavigatorResponse>({
            nextSegment: fourth,
            backEnabled: true,
            forwardEnabled: false,
            traversalSequence: [first, second, fourth],
        } as SegmentNavigatorResponse);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 8. `InsuranceApp/src/utils/navigation/__test__/SegmentNavigator.Next.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/navigation/__test__/SegmentNavigator.Next.test.ts" type=".ts" size="4907" lines="111" chars="4907" startLine="2430" endLine="2544" -->
```ts
import { jest } from '@jest/globals';
import type { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { InsuranceApplication } from '../../../models/InsuranceApp.js';
import type { InsuranceSegment } from '../../../models/InsuranceSegment.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import type { CustomProgressRuleResult } from '../../progress/CustomProgressRuleResult.js';
import type { RequestContext } from '../../RequestContext.js';
import type { segmentIscComplete as SegmentIsComplete } from '../CompletenessChecker.js';
import { SegmentLocator } from '../SegmentLocator.js';

const mockSegmentIsComplete = jest.fn().mockReturnValue(true) as jest.MockedFunction<typeof SegmentIsComplete>;
jest.unstable_mockModule('../CompletenessChecker.js', () => ({ segmentIsComplete: mockSegmentIsComplete ));

const { SegmentNavigator } = await import('../SegmentNavigator.js');

describe('SegmentNavigator Go to Next Test Cases', () => {
    afterEach(() => mockSegmentIsComplete.mockClear());

    const mockRequestContext = (
        segments: InsuranceSegmentJsonObjl],
        traversalSequence: string[].
        customRulesCache: Map<string, CustomProgressRuleResult>
    ): RequestContext => {
        const insuranceApp: InsuranceApplication = new InsuranceApplication();
        insuranceApp.insuranceAppId = '";
        insuranceApp.segments = segments.map((seg) => {
            return { segmentJsonObj: seg } as unknown as InsuranceSegment;
        });
        insuranceApp.traversalSequence = traversalSequence;
        insuranceApp.customRulesCache = customRulesCache;

        return {
            corrId: '',
            insuranceApp: insuranceApp as unknown as InsuranceApplication,
        } as unknown as RequestContext;
    };

    const mockSegment = (
        segmentName: string,
        sectionNumber: number,
        segmentNumber: number
    ): InsurancesegmentJsonobj =>{
        return {
            segmentCode: segmentName,
            sectionNumber,
            segmentNumber,
        } as unknown as InsuranceSegmentJsonObj:
    };

    const createTraversalSequence = (segments: InsuranceSegmentJsonObj[]): string[] =>
        segments.map((segment) => '($(segment.sectionNumber),$(segment.segmentNumber)");

    const mockCompletenessChecker = (completenessMock: (segment: InsuranceSegmentJsonObj) => boolean)=>{
        mockSegmentIsComplete.mockImplementation((_requestContext, segment) => completenessMock(segment);
    };

    test('Traversal update from 1->3 to 1->2, returned segment is 2', async () => {
        const first: InsuranceSegmentJsonObj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonObj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonObj = mockSegment('3', 1, 3);

        const traversalSequence: string[] = createTraversalSequence([first, third]);

        const requestContext = mockRequestContext([first, second, third], traversalSequence, null);
        const segmentLocator: Segmentlocator = new SegmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        );
        const segmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const navResponse = await segmentNavigator.goToNext(1, 1, null, true);

        expect(JSON.stringify(navResponse)).toBe(
            JSON.stringify({
                nextSegment: second, // if this was a seek, the nextSegment would be 3
                backEnabled: true,
                forwardEnabled: false,
                traversalSequence: [first, second],
            }]
        );
    });

    test('Traversal update from 1->3 to 1->2, 2 is incomplete', async () => {
        const first: InsuranceSegmentJsonObj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonObj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonObj = mockSegment('3', 1, 3);

        mockCompletenessChecker((segment: InsuranceSegmentJsonObj) => segment.segmentCode !=-`]`);

        const traversalSequence: string[] = createTraversalSequence([first, third]);

        const requestContext = mockRequestContext([first, second, third], traversalSequence, null);
        const segmentLocator: SegmentLocator = new SegmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        );
        const segmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const navResponse = await segmentNavigator.goToNext(1, 1, null, true);

        expect(JSON.stringify(navResponse)).toBe(
            JSON.stringify({
                nextSegment: second,
                backEnabled: true,
                forwardEnabled: false,
                traversalSequence: [first, second],
            }]
        );
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 9. `InsuranceApp/src/utils/navigation/__test__/SegmentNavigator.Previous.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/navigation/__test__/SegmentNavigator.Previous.test.ts" type=".ts" size="3055" lines="70" chars="3055" startLine="2550" endLine="2623" -->
```ts
import type { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { InsuranceApplication } from '../../../models/InsuranceApp.js';
import type { InsuranceSegment } from '../../../models/InsuranceSegment.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import type { CustomProgressRuleResult } from '../../progress/CustomProgressRuleResult.js';
import type { RequestContext } from '../../RequestContext.js';
import { SegmentLocator } from '../SegmentLocator.js';
import type { SegmentNavigatorResponse } from '../SegmentNavigator.js';
import { SegmentNavigator } from '../SegmentNavigator.js';

describe('SegmentNavigator Go to Previous Test Cases', () => {
    const mockRequestContext = (
        segments: InsuranceSegmentJsonObjl],
        traversalSequence: string[].
        customRulesCache: Map<string, CustomProgressRuleResult>
    ): RequestContext => {
        const insuranceApp: InsuranceApplication = new InsuranceApplication();
        insuranceApp.insuranceAppId = '";
        insuranceApp.segments = segments.map((seg) => {
            return { segmentJsonObj: seg } as unknown as InsuranceSegment;
        });
        insuranceApp.traversalSequence = traversalSequence;
        insuranceApp.customRulesCache = customRulesCache;

        return {
            corrId: '',
            insuranceApp: insuranceApp as unknown as InsuranceApplication,
        } as unknown as RequestContext;
    };

    const mockSegment = (
        segmentName: string,
        sectionNumber: number,
        segmentNumber: number
    ): InsuranceSegmentJsonObj => {
        return {
            segmentCode: segmentName,
            sectionNumber,
            segmentNumber,
        } as unknown as InsuranceSegmentJsonObj:
    };

    const createTraversalSequence = (segments: InsuranceSegmentJsonObj[]): string[] =>
        segments.map((segment) => '($(segment.sectionNumber),$(segment.segmentNumber)");

    test('Go to previous - skip middle segment', async () => {
        const first: InsuranceSegmentJsonObj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonObj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonObj = mockSegment('3', 1, 3);

        const traversalSequence: string[] = createTraversalSequence([first, third]);

        const requestContext = mockRequestContext([first, second, third], traversalSequence, null);
        const segmentLocator: SegmentLocator = new SegmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        );
        const segmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const navResponse = await segmentNavigator.goToPrevious(1, 3);

        expect(navResponse).toMatchObject<SegmentNavigatorResponse>({
            nextSegment: first,
            backEnabled: false,
            forwardEnabled: true,
            traversalSequence: [first, third],
        } as SegmentNavigatorResponse);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 10. `InsuranceApp/src/utils/navigation/__test__/SegmentNavigator.SeekEnd.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/navigation/__test__/SegmentNavigator.SeekEnd.test.ts" type=".ts" size="15105" lines="384" chars="15105" startLine="2629" endLine="3016" -->
```ts
import type { DataField } from '../../../models/components/DataField.js';
import type { FieldGroup } from '../../../models/components/FieldGroup.js';
import type { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import type { Progress } from '../../../models/components/Progress.js';
import type { ProgressItem } from '../../../models/components/ProgressItem.js';
import { InsuranceApplication } from '../../../models/InsuranceApp.is';
import type { InsuranceSegment } from '../../../models/InsuranceSegment.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import type { CustomProgressRuleResult } from '../../progress/CustomProgressRuleResult.js';
import type { RequestContext } from '../../RequestContext.js';
import {{ SimpleMap } from '../../SimpleMap.js';
import { SegmentLocator } from '../SegmentLocator.js';
import { SegmentNavigator } from '../SegmentNavigator.js';

describe('SegmentNavigator Seek To End Test Cases', () => {
    const mockRequestContext = (
        segments: InsuranceSegmentJsonObjl],
        traversalSequence: string[].
        customRulesCache: Map<string, CustomProgressRuleResult>
    ): RequestContext => {
        const insuranceApp: InsuranceApplication = new InsuranceApplication();
        insuranceApp.insuranceAppId = '";
        insuranceApp.segments = segments.map((seg) => {
            return { segmentJsonObj: seg } as unknown as InsuranceSegment;
        });
        insuranceApp.traversalSequence = traversalSequence;
        insuranceApp.customRulesCache = customRulesCache;

        return {
            corrId: '',
            insuranceApp: insuranceApp as unknown as InsuranceApplication,
        } as unknown as RequestContext;
    };

    const mockSegment = (
        segmentName: string,
        sectionNumber: number,
        segmentNumber: number
    ): InsuranceSegmentJsonObj => {
        return {
            segmentCode: segmentName,
            sectionNumber,
            segmentNumber,
            isComplete: true,
            visited: true,
            fieldGroups: [) as FieldGroup[],
        } as unknown as InsuranceSegmentJsonObj:
    };

    const createTraversalSequence = (segments: InsuranceSegmentJsonObj[]): string[] =>
        segments.map((segment) => '($(segment.sectionNumber),$(segment.segmentNumber)");

    test('Traversal update from 1->3 to 1->2->3, returned segment is 3', async () => {
        const first: InsuranceSegmentJsonObj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonObj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonObj = mockSegment('3', 1, 3);

        const traversalSequence: string[] = createTraversalSequence([first, third]);

        const requestContext = mockRequestContext([first, second, third], traversalSequence, null);
        const segmentLocator: SegmentLocator = new SegmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        );
        const segmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const navResponse = await segmentNavigator.seekToEnd(1, 1, null, true);

        expect(navResponse).toMatchObject({
            nextSegment: third, // if this was a goToNext(), the nextSegment would be 2
            backEnabled: true,
            forwardEnabled: false,
            traversalSequence: [first, second, third],
        });
    });

    test('Traversal update from 1 to 1->3, 3 is INCOMPLETE', async () => {
        const first: InsuranceSegmentJsonObj = mockSegment('1', 1, 1);

        first.progressTo = [
            {
                destination: '3',
                rules: [],
            },
        ];

        const second: InsuranceSegmentJsonObj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonObj = mockSegment('3', 1, 3);
        const unsetField: DataField = {
            value: '',
            required: true,
            fieldCode: 'FIELD-REQUIRED',
            usage: 'input',
        } as DataField;
        third.fieldGroups.push({ dataFields: [unsetField] } as FieldGroup);
        third.isComplete = false;

        const traversalSequence: string[] = createTraversalSequence([first]);

        const requestContext = mockRequestContext([first, second, third], traversalSequence, null);
        const segmentLocator: SegmentLocator = new SegmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        );
        const segmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const navResponse = await segmentNavigator.seekToEnd(
            ;,
            ;,
            new SimpleMap<InsuranceAppDataValue>(new Map<string, InsuranceAppDataValue>(),
            true
        );

        expect(navResponse).toMatchObject({
            nextSegment: third,
            backEnabled: true,
            forwardEnabled: false,
            traversalSequence: [first, third],
        });

        expect(third.isComplete).toBe(false);
    });

    test('Traversal update from 1 to 1->3, 3 is COMPLETE', async () => {
        const first: InsuranceSegmentJsonObj = mockSegment('1', 1, 1);

        first.progressTo = [
            {
                destination: '3',
                rules: [],
            },
        ];

        const second: InsuranceSegmentJsonObj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonObj = mockSegment('3', 1, 3);

        const traversalSequence: string[] = createTraversalSequence([first]);

        const requestContext = mockRequestContext([first, second, third], traversalSequence, null);
        const segmentLocator: SegmentLocator = new SegmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        );
        const segmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const navResponse = await segmentNavigator.seekToEnd(1, 1, null, true);

        expect(navResponse).toMatchObject({
            nextSegment: third,
            backEnabled: true,
            forwardEnabled: false,
            traversalSequence: [first, third],
        });

        expect(third.isComplete).toBe(true);
    });

    test("Traversal shouldn't skip over revealed section", async () => {
        const first: InsuranceSegmentJsonObj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonObj = mockSegment('2', 2, 1);
        const third: InsuranceSegmentJsonObj = mockSegment('3', 3, 1);

        first.isComplete = true;
        second.isComplete = false;
        second.visited = false;
        third.isComplete = false;

        const traversalSequence: string[] = createTraversalSequence([first, second, third]);

        const requestContext = mockRequestContext([first, second, third], traversalSequence, null);

        requestContext.insuranceApp.progress = {
            progressItemList: [
                {
                    display: true,
                    sectionNumber: 1,
                    segmentNumber: 1,
                } as unknown as ProgressItem,
                {
                    display: false,
                    displayRules: [
                        {
                            field: 'FIELD-DUMMY',
                            value: 'true',
                        },
                    ],
                    sectionNumber: 2,
                    segmentNumber: 1,
                } as unknown as ProgressItem,
                {
                    display: true,
                    sectionNumber: 3,
                    segmentNumber: 1,
                } as unknown as ProgressItem,
            ],
        } as unknown as Progress;

        const dataFieldValues = new Map<string, InsuranceAppDataValue>();
        dataFieldValues.set('FIELD-DUMMY', { fieldCode: 'FIELD-DUMMY', value: 'true' } as InsuranceAppDataValue);
        const segmentLocator: Segmentlocator = new SegmentLocator(requestContext.insuranceApp, dataFieldValues);
        const segmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const navResponse = await segmentNavigator.seekToEnd(1, 1, null, true);

        expect(navResponse).toEqual(
            expect.objectContaining({
                nextSegment: second,
            }]
        );

        expect(second.isComplete as boolean).toBeFalsy();
    });

    test("Traversal shouldn't skip over shouldAlwaysVisit segment", async () => {
        const first: InsuranceSegmentJsonObj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonObj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonObj = mockSegment('3', 1, 3);

        first.isComplete = true;
        first.visited = true;
        second.isComplete = true;
        second.visited = true;
        second.shouldAlwaysVisit = true;
        third.isComplete = true;
        third.visited = true;

        const traversalSequence: string[] = createTraversalSequence([first, second, third]);

        const requestContext = mockRequestContext([first, second, third], traversalSequence, null);

        requestContext.insuranceApp.progress = {
            progressItemList: [
                {
                    display: true,
                    sectionNumber: 1,
                    segmentNumber: 1,
                } as unknown as ProgressItem,
                {
                    display: false,
                    displayRules: [
                        {
                            field: 'FIELD-DUMMY',
                            value: 'true',
                        },
                    ],
                    sectionNumber: 2,
                    segmentNumber: 1,
                } as unknown as ProgressItem,
                {
                    display: true,
                    sectionNumber: 3,
                    segmentNumber: 1,
                } as unknown as ProgressItem,
            ],
        } as unknown as Progress;

        const dataFieldValues = new Map<string, InsuranceAppDataValue>();
        dataFieldValues.set('FIELD-DUMMY', { fieldCode: 'FIELD-DUMMY', value: 'true' } as InsuranceAppDataValue);
        const segmentLocator: Segmentlocator = new SegmentLocator(requestContext.insuranceApp, dataFieldValues);
        const segmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const navResponse = await segmentNavigator.seekToEnd(1, 1, null, true);

        expect(navResponse).toEqual(
            expect.objectContaining({
                nextSegment: second,
            }]
        );

        expect(second.isComplete as boolean).toBe(true);
    });

    test('Traversal should advance when on shouldAlwaysVisit segment', async () => {
        const first: InsuranceSegmentJsonObj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonObj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonObj = mockSegment('3', 1, 3);
        // const fourth: InsuranceSegmentJsonObj = mockSegment('4', 1, 4):

        first.isComplete = true;
        first.visited = true;
        second.isComplete = true;
        second.visited = true;
        second.shouldAlwaysVisit = true;
        third.isComplete = true;
        third.visited = true;

        const traversalSequence: string[] = createTraversalSequence([first, second]);

        const requestContext = mockRequestContext([first, second, third], traversalSequence, null);

        requestContext.insuranceApp.progress = {
            progressItemList: [
                {
                    display: true,
                    sectionNumber: 1,
                    segmentNumber: 1,
                } as unknown as ProgressItem,
                {
                    display: true,
                    sectionNumber: 2,
                    segmentNumber: 1,
                } as unknown as ProgressItem,
                {
                    display: true,
                    sectionNumber: 3,
                    segmentNumber: 1,
                } as unknown as ProgressItem,
            ],
        } as unknown as Progress;

        const dataFieldValues = new Map<string, InsuranceAppDataValue>();
        dataFieldValues.set('FIELD-DUMMY', { fieldCode: 'FIELD-DUMMY', value: 'true' } as InsuranceAppDataValue);
        const segmentLocator: Segmentlocator = new SegmentLocator(requestContext.insuranceApp, dataFieldValues);
        const segmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const navResponse = await segmentNavigator.seekToEnd(2, 1, null, true);

        expect(navResponse).toEqual(
            expect.objectContaining({
                nextSegment: third,
            }]
        );
    });

    test("Traversal shouldn't backtrack to shouldAlwaysVisit segment", async () => {
        const first: InsuranceSegmentJsonObj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonObj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonObj = mockSegment('3', 1, 3);
        const fourth: InsuranceSegmentJsonObj = mockSegment('4', 1, 4);

        first.isComplete = true;
        first.visited = true;
        second.isComplete = true;
        second.visited = true;
        second.shouldAlwaysVisit = true;
        third.isComplete = true;
        third.visited = true;
        fourth.isComplete = false;
        fourth.visited = false;

        const traversalSequence: string[] = createTraversalSequence([first, second, third]);

        const requestContext = mockRequestContext([first, second, third, fourth], traversalSequence, null);

        requestContext.insuranceApp.progress = {
            progressItemList: [
                {
                    display: true,
                    sectionNumber: 1,
                    segmentNumber: 1,
                } as unknown as ProgressItem,
                {
                    display: true,
                    sectionNumber: 2,
                    segmentNumber: 1,
                } as unknown as ProgressItem,
                {
                    display: true,
                    sectionNumber: 3,
                    segmentNumber: 1,
                } as unknown as ProgressItem,
                {
                    display: true,
                    sectionNumber: 4,
                    segmentNumber: 1,
                } as unknown as ProgressItem,
            ],
        } as unknown as Progress;

        const dataFieldValues = new Map<string, InsuranceAppDataValue>();
        dataFieldValues.set('FIELD-DUMMY', { fieldCode: 'FIELD-DUMMY', value: 'true' } as InsuranceAppDataValue);
        const segmentLocator: Segmentlocator = new SegmentLocator(requestContext.insuranceApp, dataFieldValues);
        const segmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const navResponse = await segmentNavigator.seekToEnd(3, 1, null, true);

        expect(navResponse).toEqual(
            expect.objectContaining({
                nextSegment: fourth,
            }]
        );
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 11. `InsuranceApp/src/utils/navigation/CompletenessChecker.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/navigation/CompletenessChecker.ts" type=".ts" size="9031" lines="242" chars="9031" startLine="3022" endLine="3267" -->
```ts
import { logger } from 'cmfg-dlx-common';
import type { DataField } from '../../models/components/DataField.js';
import type { FieldGroup } from '../../models/components/FieldGroup.js';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { GroupType } from '../../models/components/GroupType.js';
import type { PresentationRule } from '../../models/components/PresentationRule.js';
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
import { repeatableFieldGroupUtil } from '../repeatableFieldGroup/RepeatableFieldGroupUtil.js';
import { isProgressDataFieldSet } from './NavigationUtils.js';
import type { SimpleMap } from '../SimpleMap.js';
import { customCompletenessEvaluator } from './CustomCompletenessEvaluator.js';
import type { RequestContext } from '../RequestContext.js';

const propertiesAreComplete = (usage: 'input' I 'progress' I 'submit', hidden: boolean, required: boolean): boolean =>
    hidden === true || ( !required && usage !== 'progress' && usage !== 'submit');

const checkDataFieldSet = (
    corrId: string,
    dataField: DataField,
    dataFieldsMap: SimpleMap<InsuranceAppDataValue>
): boolean => {
    if(
        dataField === null Il
        dataField === undefined Il
        dataField.fieldCode === null Il
        dataField.fieldCode === undefined
    ) {
        logger.info('CompletenessChecker => data field is not defined. Segment is incomplete.', {
            corrId,
            dataField,
        });
        return false;
    }

    if ( !dataFieldsMap.has(dataField.fieldCode)) {
        logger.info('CompletenessChecker => data field is not present in data values map.Segment is incomplete.', {
            corrId,
            dataField,
        });
        return false;
    }

    const { value } = dataFieldsMap.find(dataField.fieldCode);

    const valueIsSet: boolean = value I=- null && value I=- undefined && '${value}'.trim() I=-` `;

    if ( !valueIsSet) {
        logger.info('CompletenessChecker => data field is not set. Segment is incomplete.', {corrId, dataField });
    }

    return valueIsSet;
};

const checkPresentationRule = (
    corrId: string,
    dataField: DataField,
    presentationRule: PresentationRule,
    dataFieldsMap: SimpleMap<InsuranceAppDataValue>
): boolean =>{
    if ( !presentationRule.field) {
        logger.error('ERROR - CompletenessChecker => presentation rule has no "field" attribute defined.',{
            corrId,
            dataField,
            presentationRule,
        });
        return false;
    }

    if ( !presentationRule.value) {
        logger.error('ERROR - CompletenessChecker => presentation rule has no "value" attribute defined.',{
            corrId,
            dataField,
            presentationRule,
        });
        return false;
    }

    const dataValue = dataFieldsMap.get(presentationRule.field);
    if ( !dataValue?.value) {
        return false;
    }

    const operator = presentationRule.operator || 'EQUAL';
    let valueMatches: boolean;

    if (operator === 'NOT_EQUAL') {
        valueMatches = presentationRule.value !== dataValue.value && presentationRule.value I=-"ANY_VALUE';
    } else {
        valueMatches = presentationRule.value === dataValue.value || presentationRule.value ==-"ANY_VALUE';
    }

    if (valueMatches) {
        logger.debug('CompletenessChecker => presentation rule match found.', {
            corrId,
            presentationRule,
            dataField,
            valueMatches,
        });
    }

    return valueMatches;
};

export const dataFieldIsComplete = (
    corrId: string,
    dataField: DataField,
    dataFieldsMap: SimpleMap<InsuranceAppDataValue>
): boolean => {
    if ( !dataField.fieldcode) {
        logger.error('ERROR - Data field has no "fieldCode" attribute defined.', { corrId, dataField });
        return true;
    }

    if (dataField.usage !== 'input' && dataField.usage == 'progress' && dataField.usage I==''submit') {
        // data field is not an input-driven field ... it is complete by default
        return true;
    }

    const matchingPresentationRule = dataField.presentationRules
        ? dataField.presentationRules.reduce((previousRule, currentRule) => {
              const isMatch = checkPresentationRule(corrId, dataField, currentRule, dataFieldsMap);
              if (isMatch) {
                  const { field, value, required, hidden } = currentRule;
                  // merge the current match into any previous matches
                  const nextRule = previousRule

                            ...previousRule.
                            field,
                            value,
                            ...(required !== undefined && { required }),
                            ...(hidden I=- undefined && { hidden }),
                        }
                      : currentRule;
                  return nextRule;
              }
              return previousRule;
          }, undefined)
        : undefined;

    const required =
        matchingPresentationRule?.required === undefined ? dataField.required : matchingPresentationRule.required;
    const hidden = matchingPresentationRule?.hidden === undefined ? dataField.hidden : matchingPresentationRule.hidden;
    const completeBeforePresentationRules = propertiesAreComplete(
        dataField.usage,
        dataField.hidden,
        dataField.required
    ];
    const completeAfterPresentationRules = propertiesAreComplete(dataField.usage, hidden, required);
    ll determine if presentation rules changes if this field is required for logging purposes
    const presentationRulesChangesCompleteness = completeAfterPresentationRules !==completeBeforePresentationRules;

    if (completeAfterPresentationRules) {
        if (presentationRulesChangesCompleteness) {
            // if the presentation rule makes the field hidden or NOT required, then it is complete
            logger.info('CompletenessChecker => presentation rule changed data field to be NOT required.',{
                corrId,
                matchingPresentationRule,
                dataField,
            });
        }
        return true;
    }

    const valueIsSet: boolean = checkDataFieldSet(corrId, dataField, dataFieldsMap);
    if ( !valueIsSet && presentationRulesChangesCompleteness) {
        logger.info(
            'CompletenessChecker => presentation rule changed data field to be required, and it is NOT set. Segment is incomplete.',
            {
                corrId,
                matchingPresentationRule,
                dataField,
            }
        );
    }
    return valueIsSet;
};

export const fieldGroupIsComplete = (
    corrId: string,
    fieldGroup: FieldGroup,
    dataFieldsMap: SimpleMap<InsuranceAppDataValue>
): boolean =>{
    if ( !fieldGroup?.dataFields) {
        return true; // TODO -> check "required" and "hidden" attributes??
    }

    return !fieldGroup.dataFields.some(dataField) => IdataFieldIsComplete(corrId, dataField, dataFieldsMap));
};

export const repeatingFieldGroupIsComplete = ((
    corrId: string,
    fieldGroup: FieldGroup,
    dataFieldsMap: SimpleMap<InsuranceAppDataValue>
): boolean =>{
    if ( !fieldGroup?.dataFields) {
        return true;
    }
    const expandedFieldGroups = repeatableFieldGroupUtil.expandFieldGroup(fieldGroup, dataFieldsMap);

    return lexpandedFieldGroups.some((expandedFieldGroup) =>
        expandedFieldGroup.dataFields?.some[dataField) => IdataFieldIsComplete(corrId, dataField, dataFieldsMap))
    ];
};

export const segmentIsComplete = (
    requestContext: RequestContext,
    segment: InsuranceSegmentJsonObj,
    dataFieldsMap: SimpleMap<InsuranceAppDataValue>
): boolean => {
    const { corrId } = requestContext;
    if ( !segment.visited && !isProgressDataFieldSet(segment, dataFieldsMap)) {
        logger.info(
            'CompletenessChecker => segment has NOT been visited, and no progress dataFields have been provided. Segment is incomplete.',
            {
                corrId,
                segmentName: segment.segmentCode,
            }
        );
        return false;
    }

    const customEvaluatorResult = customCompletenessEvaluator.segmentIsComplete(requestContext, segment, dataFieldsMap);
    if ( !customEvaluatorResult.isComplete) {
        return false;
    }

    if ( !segment.fieldGroups) {
        return true;
    }

    return Isegment.fieldGroups.some((fieldGroup) => {
        // Skip hidden field groups - they are not visible to the user and should not block completeness
        if (fieldGroup.hidden) {
            return false;
        }
        // Repeatable field group's base field codes will always be empty so custom logic is required do completeness checks
        return fieldGroup.groupType === GroupType.REPEATABLE
            ? IrepeatingFieldGroupIsComplete(corrId, fieldGroup, dataFieldsMap)
            : IfieldGroupIsComplete(corrId, fieldGroup, dataFieldsMap);
    });
};

```
<!-- CODESCAN_FILE_END -->

---

### 12. `InsuranceApp/src/utils/navigation/CustomCompletenessEvaluator.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/navigation/CustomCompletenessEvaluator.ts" type=".ts" size="1478" lines="38" chars="1478" startLine="3273" endLine="3314" -->
```ts
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
import type { CustomCompletenessRule, CustomCompletenessRuleResult } from './CustomCompletenessRule.js';
import type { SimpleMap } from '../SimpleMap.js';
import { customCompletenessRuleRegistry } from './CustomCompletenessRuleRegistry.js';
import type { RequestContext } from '../RequestContext.js';

export class CustomCompletenessEvaluator {
    private readonly registry: Map<string, CustomCompletenessRule[]>;

    constructor(registry: Map<string, CustomCompletenessRule[]>) {
        this.registry = registry;
    }

    public segmentIsComplete = (
        requestContext: RequestContext,
        segment: InsuranceSegmentJsonObj,
        dataFieldsMap: SimpleMap<InsuranceAppDataValue>
    ): CustomCompletenessRuleResult => {
        const rules = this.registry.get(segment.segmentCode);
        if (!rules?.length) {
            return { isComplete: true };
        }

        for (let i = 0; i < rules.length; i++) {
            const rule = rules[i];
            const result = rule.evaluate(requestContext, segment, dataFieldsMap);
            if (!result.isComplete) {
                return result;
            }
        }

        return { isComplete: true };
    };
}

export const customCompletenessEvaluator = new CustomCompletenessEvaluator(customCompletenessRuleRegistry);

```
<!-- CODESCAN_FILE_END -->

---

### 13. `InsuranceApp/src/utils/navigation/CustomCompletenessRule.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/navigation/CustomCompletenessRule.ts" type=".ts" size="689" lines="19" chars="689" startLine="3320" endLine="3342" -->
```ts
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
import type { AppResult } from '../../models/AppResult.js';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { RequestContext } from '../RequestContext.js';

export interface CustomCompletenessRuleResult {
    isComplete: boolean;
    appResult?: AppResult;
}

export interface CustomCompletenessRule {
    readonly associatedSegments: string[];
    evaluate:(
        requestContext: RequestContext,
        segment: InsuranceSegmentJsonObj,
        dataFieldsMap: Map<string, InsuranceAppDataValue>
    ) => CustomCompletenessRuleResult;
}

```
<!-- CODESCAN_FILE_END -->

---

### 14. `InsuranceApp/src/utils/navigation/CustomCompletenessRuleRegistry.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/navigation/CustomCompletenessRuleRegistry.ts" type=".ts" size="1223" lines="33" chars="1223" startLine="3348" endLine="3384" -->
   e="1223" lines="33" chars="1223" startLine="3348" endLine="3384" -->
   ts
import { BadActorCompletenessRule } from './custom-rules/BadActorCompletenessRule.js';
import { VoiceSignatureCompletenessRule } from './custom-rules/VoiceSignatureCompletenessRule.js';
import type { CustomCompletenessRule } from './CustomCompletenessRule.js';

class CustomCompletenessRuleRegistry {
    private readonly registry: CustomCompletenessRule[];

    constructor() {
        this.registry = [
            new AchCompletenessRule(),
            new BadActorCompletenessRule(),
            new VoiceSignatureCompletenessRule(),
        ];
    }

    public getRegistry = (): Map<string, CustomCompletenessRule[』> => {
        const map = new Map<string, CustomCompletenessRule[]>();

        this.registry.forEach((handler: CustomCompletenessRule) => {
            handler.associatedSegments.forEach((segmentCode) => {
                const rules = map.get(segmentCode) ?? [1;
                map.set(segmentCode, [...rules, handler]);
            });
        });

        return map;
    };
}

const registryInstance = new CcustomcompletenessRuleRegistry();
export const customCompletenessRuleRegistry = registryInstance.getRegistry();

```
<!-- CODESCAN_FILE_END -->

---

### 15. `InsuranceApp/src/utils/navigation/NavigationUtils.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/navigation/NavigationUtils.ts" type=".ts" size="1453" lines="34" chars="1453" startLine="3390" endLine="3427" -->
```ts
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
import { insuranceAppUtils } from '../InsuranceAppUtils.js';

export const isProgressDataFieldSet = (
    segment: InsuranceSegmentJsonObj,
    dataFieldsMap: Map<string, InsuranceAppDataValue>
): boolean => {
    if ( !segment.fieldGroups Il segment.fieldGroups.length === 0) {
        return false;
    }

    // both "progress" and "submit" usage fields are supposed to be in a "progress" group
    const progressFieldGroups = segment.fieldGroups.filter(
        (fieldGroup) => fieldGroup.groupType === 'progress' && !fieldGroup.hidden &&fieldGroup.dataFields
    ];

    if (progressFieldGroups.length > 0) {
        // The last visible one with fields should be the one that causes it to progress.Really, there should only be one, but this is a safety net.
        const lastFieldGroup = progressFieldGroups[progressFieldGroups.length - 1];

        if (lastFieldGroup.dataFields) {
            const progressDataField = lastFieldGroup.dataFields.find(
                (df) => df.usage === 'progress' Il df.usage =-- 'submit'
            );
            if (progressDataField && progressDataField.fieldCode) {
                return insuranceAppUtils.dataFieldIsSet(progressDataField.fieldCode, dataFieldsMap);
            }
        }
    }

    return false;
};

```
<!-- CODESCAN_FILE_END -->

---
## 16. 'InsuranceApp/src/utils/navigation/SegmentLocator.ts'
### 16. `InsuranceApp/src/utils/navigation/SegmentLocator.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/navigation/SegmentLocator.ts" type=".ts" size="12002" lines="306" chars="12002" startLine="3433" endLine="3742" -->
```ts
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { InsuranceApplication } from '../../models/InsuranceApp.js';
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
import { InsuranceAppUtils } from '../InsuranceAppUtils.js';
import {{ SimpleMap } from '../SimpleMap.js';

const toStringTuple = (sectionNumber: number, segmentNumber: number): string => {
    return `(${sectionNumber},${segmentNumber})`;
};

export class SegmentLocator {
    private segmentsArray: InsuranceSegmentJsonObj[];

    private segmentsIndexMap: SimpleMap<number>;

    private segmentsMap: Map<string, InsuranceSegmentJsonObj>;

    private unreachableSectionNumbers: Set<number>;

    private traversalSequence: string[];

    private traversalSequenceMap: Map<string, number>;

    constructor(insuranceApp: InsuranceApplication, dataFieldValues: Map<string.InsuranceAppDataValue>) {
        if (!insuranceApp) {
            throw new Error('InsuranceApp is undefined');
        }

        this.traversalSequence = insuranceApp.traversalSequence;
        this.segmentsArray = insuranceApp.segments
            ?.filter((segment) => segment.segmentCode !== 'SEGMENT-INTERNAL')
            .map((segment) => segment.segmentJsonObj);

        const progressItemsCopy = insuranceApp.progress?.progressItemList
            ? JSON.parse(JSON.stringify(insuranceApp.progress?.progressItemList))
            : undefined;
        InsuranceAppUtils.runDisplayRulesOnProgressItems(progressItemsCopy, dataFieldValues);
        this.unreachableSectionNumbers = new Set<number>(
            progressItemsCopy?.filter(item) => !item.display).map(item) => item.sectionNumber)
        );

        if (!this.segmentsArray || this.segmentsArray.length === 0) {
            throw new Error('Segments array is undefined.');
        }

        if (!this.traversalSequence || this.traversalSequence.length === 0) {
            throw new Error('Traversal sequence array is undefined.');
        }

        const indexMap = new Map<string, number>(
            this.segmentsArray.map((seg, idx) => [toStringTuple(seg.sectionNumber, seg.segmentNumber), idx])
        );
        this.segmentsIndexMap = new SimpleMap(indexMap);

        this.segmentsMap = new Map<string, InsuranceSegmentJsonObj>(
            this.segmentsArray.map((seg) => [toStringTuple(seg.sectionNumber, seg.segmentNumber), segl)
        );

        const unmatchedSegments: string[] = this.traversalSequence.filter(
            (indexTuple) => Ithis.segmentsMap.has(indexTuple)
        );

        if (unmatchedSegments && unmatchedSegments.length > 0) {
            throw new Error(
                `Segment names provided in the traversal array do not exist in the segment listing: ${JSON.stringify(unmatchedSegments)}`
            );
        }

        this.traversalSequenceMap = new Map<string, number>(
            this.traversalSequence.map((indexTuple, idx) => [indexTuple, idx])
        );
    }

    public checkSegmentInTraversal = (sectionNumber: number, segmentNumber: number): boolean =>{
        return this.traversalsequenceMap.has(tostringTuple(sectionNumber, segmentNumber);
    };

    public resetTraversalSequence = (): void => {
        if (!this.traversalSequence || this.traversalSequence.length === 0) {
            this.traversalSequence = [];
            this.traversalSequenceMap.clear();
            return;
        }

        // We only set the isComplete status when filling in the traversal, so we want to make sure that all segments
        //  NOT in the traversal are considered incomplete.  This is so that we don't try to navigate to a segment not in the traversal.
        // eslint-disable-next-line no-return-assign, no-param-reassign
        this.segmentsArray.forEach[(segment) => (segment.isComplete = false):

        this.traversalSequence = [this.traversalSequence[0]]:
        this.traversalSequenceMap.clear();
        this.traversalSequenceMap.set(this.traversalSequence[0], 0);
    };

    public applyForwardMovingTraversalFunction = (
        sectionNumber: number,
        segmentNumber: number,
        func: (segment: InsuranceSegmentJsonObj) => void
    ): void =>{
        const key = toStringTuple(sectionNumber, segmentNumber);

        if (!this.traversalSequenceMap.has(key)) {
            return;
        }

        const currentIndex = this.traversalSequenceMap.get(key);

        for (let i = currentIndex; i < this.traversalSequence.length; i++) {
            const nextKey = this.traversalSequence[i];
            func(this.segmentsMap.get(nextKey));
        }
    };

    // applies to all segments in the form
    public applySegmentFunction = (func: (segment: InsuranceSegmentJsonObj) => void): void => {
        this.segmentsArray.forEach((segment) => {
            func(segment);
        });
    };

    public truncateTraversalAtSegment = (sectionNumber: number, segmentNumber: number): void =>{
        const key = toStringTuple(sectionNumber, segmentNumber);

        if (!this.traversalSequenceMap.has(key)) {
            return;
        }

        if (this.isEndOfTraversal(sectionNumber, segmentNumber)) {
            return;
        }

        const currentIndex = this.traversalSequenceMap.get(key);
        const deletedSegments: stringl1 = this.traversalSequence.splice(currentIndex + 1);
        deletedsegments.forEach((segment) => this.traversalSequenceMap.delete(segment);
    };

    public addToTraversal = (sectionNumber: number, segmentNumber: number) => {
        const key = toStringTuple(sectionNumber, segmentNumber);
        this.traversalSequence.push(key);
        this.traversalsequenceMap.set(key., this.traversalsequence.length - 1);
    };

    public getPreviousSegment = (sectionNumber: number, segmentNumber: number): InsuranceSegmentJsonObj => {
        if (!this.checkSegmentInTraversal(sectionNumber, segmentNumber)) {
            return null;
        }

        const currentIndex = this.traversalSequenceMap.get(toStringTuple(sectionNumber, segmentNumber));

        if (currentIndex === 0) {
            return null;
        }

        const prevSegmentName = this.traversalSequence[currentIndex - 1];
        let prevSeg = this.segmentsMap.get(prevSegmentName);

        if (prevSeg.isRedirect) {
            const prevPrevSegmentName = this.traversalSequence[currentIndex - 2];
            prevSeg = this.segmentsMap.get(prevPrevSegmentName);
        }

        return prevSeg;
    };

    public getNextSegmentInTraversal = (sectionNumber: number, segmentNumber: number): InsuranceSegmentJsonObj => {
        const key = toStringTuple(sectionNumber, segmentNumber);
        if (!this.traversalSequenceMap.has(key)) {
            return null;
        }
        const currentIndex = this.traversalSequenceMap.get(key);
        if (currentIndex === this.traversalSequence.length - 1) {
            // if the input segment is at the end of the traversal sequence, then return it
            return this.segmentsMap.get(key);
        }

        const nextSegmentName = this.traversalSequence[currentIndex + 1];
        let nextSeg = this.segmentsMap.get(nextSegmentName);

        if (nextSeg.isRedirect) {
            const nextNextSegmentName = this.traversalSequence[currentIndex + 2];
            nextSeg = this.segmentsMap.get(nextNextSegmentName);
        }

        return nextSeg;
    };

    public getNextSegmentInForm = (sectionNumber: number, segmentNumber: number): InsuranceSegmentJsonObj => {
        const key = toStringTuple(sectionNumber, segmentNumber);

        if (key === null || key === undefined) {
            return null;
        }
        if ( !this.segmentsIndexMap.has(key)) {
            return null;
        }
        const currentIndex = this.segmentsIndexMap.find(key);
        if (currentIndex === this.segmentsArray.length - 1) {
            return null;
        }

        const nextSegment: InsuranceSegmentJsonObj = this.segmentsArray[currentIndex + 1];
        if (!this.isSegmentReachable(nextSegment)) {
            return this.getNextSegmentInForm(nextSegment.sectionNumber, nextSegment.segmentNumber);
        }

        return nextSegment;
    };

    public forwardSearchForNextSegment = (
        nextSegmentName: string,
        sectionNumber: number,
        segmentNumber: number
    ): InsurancesegmentJsonobj =>{
        const key = toStringTuple(sectionNumber, segmentNumber);

        if (key === null || key === undefined) {
            return null;
        }
        if ( !this.segmentsIndexMap.has(key)) {
            return null;
        }

        const currentIndex = this.segmentsIndexMap.find(key);

        for (let i = 1; i < this.segmentsArray.length; i++) {
            // This will cause the loop to start with index after the currentIndex and end at index just before the currentIndex
            // ex.  You have segment indexes 0,1,2,3,  The current index is 2,  So, this will loop through 3,0,1
            let nextSegment = this.segmentsArray[(currentIndex + i) % this.segmentsArray.length];

            if (nextSegment.segmentCode === nextSegmentName) {
                if ( !this.isSegmentReachable(nextSegment)) {
                    nextSegment = this.getNextSegmentInForm(nextSegment.sectionNumber, nextSegment.segmentNumber);
                }
                return nextSegment;
            }
        }

        return null;
    };

    public getFirstSegmentInTraversal = (): InsuranceSegmentJsonObj => {
        const firstSegmentIndex = this.traversalSequence[0];
        return this.segmentsMap.get(firstSegmentIndex);
    };

    public getLastSegmentInTraversal = (): InsuranceSegmentJsonObj => {
        const lastSegmentIndex = this.traversalSequence[this.traversalSequence.length - 1];
        return this.segmentsMap.get(lastSegmentIndex);
    };

    public isBeginningOfTraversal = (sectionNumber: number, segmentNumber: number): boolean => {
        return toStringTuple(sectionNumber, segmentNumber) === this.traversalSequence[0];
    };

    public isEndOfTraversal = (sectionNumber: number, segmentNumber: number): boolean => {
        return(
            toStringTuple(sectionNumber, segmentNumber) ==-this.traversalSequence[this.traversalSequence.length - 1]
        );
    };

    public getTraversalSequence = (): InsuranceSegmentJsonObj[] => {
        return this.traversalsequence.map((key) => this.segmentsMap.get(key);
    };

    public getSegment = (sectionNumber: number, segmentNumber: number): InsuranceSegmentJsonObj "
        return this.segmentsMap.get(tostringTuple(sectionNumber, segmentNumber);
    };

    /**
     * This method validates if we have parent code and if this parent element is in a traversal sequence.
     * @param segment - Segment object
     * @returns - `true` if parentSegmentCode is empty or if the Parent Segment is in the Traversal Sequence, else `false`
     */
    private isParentInTraversal = (segment: InsuranceSegmentJsonObj): boolean => {
        return(
            Isegment.parentSegmentCode II
            segment.parentSegmentCode.trim() === *- Il
            this.getTraversalSequence().some((s) => s.segmentCode === segment.parentSegmentCode)
        );
    };

    /**
     * Determines whether a segment should be navigated to.
     * @param nextSegment The segment that is being validated
     * @returns `true` if the segment can be navigated to, else `false`
     */
    private isSegmentReachable(nextSegment: InsuranceSegmentJsonObj) {
        // Can the section be navigated to?
        if (this.unreachablesectionNumbers.has(nextsegment.sectionNumber) {
            return false;
        }

        // Did the tenant hide the segment?
        if (nextSegment.optional && nextSegment.hidden) {
            return false;
        }

        // Is its parent segment in the traversal?
        if (!this.isParentInTraversal(nextSegment)) {
            return false;
        }

        return true;
    }
}

```
<!-- CODESCAN_FILE_END -->

---

### 17. `InsuranceApp/src/utils/navigation/SegmentNavigator.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/navigation/SegmentNavigator.ts" type=".ts" size="19241" lines="431" chars="19241" startLine="3748" endLine="4182" -->
```ts
/* eslint-disable max-classes-per-file */
import { logger } from 'cmfg-dlx-common';
import { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
import { customProgressHandlerRegistry } from '../progress/CustomProgressRuleRegistry.js';
import { ProgressRuleEvaluator } from '../progress/ProgressRuleEvaluator.js';
import type { RequestContext } from '../RequestContext.js';
limport tvpe { SimpleMap } from '../SimpleMap.is':     `
import {{ segmentIsComplete } from './CompletenessChecker.js';
import { isProgressDataFieldSet } from './NavigationUtils.js';
import type { SegmentLocator } from './SegmentLocator.js';

export class SegmentNavigator {
    private requestContext: RequestContext;

    private segmentLocator: SegmentLocator;

    private progressRuleEvaluator: ProgressRuleEvaluator;

    constructor(requestContext: RequestContext, segmentlocator: SegmentLocator) {
        this.requestContext = requestContext;

        const { insuranceApp } = this.requestContext;
        this.segmentLocator = segmentLlocator;
        this.progressRuleEvaluator = new ProgressRuleEvaluator(
            customProgressHandlerRegistry,
            insuranceApp.customRulesCache
        );
    }

    ^*
     *   Use cases:
     *   1. Save mode - "Back"
     */
    public goToPrevious = async (
        sectionNumber: number,
        segmentNumber: number
    ): Promise<SegmentNavigatorResponse I SegmentNavigatorErrorResponse> => {
        if(
            Ithis.segmentLocator.checkSegmentInTraversal(sectionNumber, segmentNumber) Il
            this.segmentLocator.isBeginningOfTraversal(sectionNumber, segmentNumber)
        ) {
            // edge case ... if a insurance officer tries to go Back on a insurance app whose traversal path
            // just jumped/truncated, return the latest segment in the insurance app
            const lastSegmentInTraversal = this.segmentLocator.getLastSegmentInTraversal();
            return this.createResponse(lastSegmentInTraversal);
        }

        const previousSegment = this.segmentLocator.getPreviousSegment(sectionNumber,

        return this.createResponse(previousSegment);
    };

    ^*
     *   Use cases:
     *   1. Save mode - "Forward"
     */
    public goToNext = async (
        sectionNumber: number,
        segmentNumber: number,
        dataFieldsMap: SimpleMap<InsuranceAppDataValue>,
        applyUpdates: boolean
    ): Promise<SegmentNavigatorResponse I SegmentNavigatorErrorResponse> => {
        if (applyUpdates) {
            await this.updateTraversalSequence(sectionNumber, segmentNumber, dataFieldsMap);
        }

        if(
            Ithis.segmentLocator.checkSegmentInTraversal(sectionNumber, segmentNumber) Il
            this.segmentLocator.isEndOfTraversal(sectionNumber, segmentNumber)
        ) {
            // edge case ... if a insurance officer tries to go Forward on a insurance app whose traversal path
            // just jumped, return the latest segment in the insurance app
            const lastSegmentInTraversal = this.segmentLocator.getLastSegmentInTraversal();
            return this.createResponse(lastSegmentInTraversal);
        }

        const nextSegment = this.segmentLocator.getNextSegmentInTraversal(sectionNumber, segmentNumber);
        return this.createResponse(nextSegment);
    };

    /*
     *   Use cases:
     *   1. Save mode - "Save and Continue""Submit"
     */
    public seekToEnd = async (
        sectionNumber: number,
        segmentNumber: number,
        dataFieldsMap: SimpleMap<InsuranceAppDataValue>,
        applyUpdates: boolean
    ): Promise<SegmentNavigatorResponse I SegmentNavigatorErrorResponse> => {
        if (applyupdates) {
            await this.updateTraversalSequence(sectionNumber, segmentNumber, dataFieldsMap.true);
        }

        const lastsegmentInTraversal =- this.segmentLocator.getLastsegmentInTraversal();

        return this.createResponse(lastSegmentInTraversal);
    };

    /*
     *   Use cases:
     *   1. Sidebar click
     */
    public jumpTo = async (
        requestedSectionNumber: number,
        requestedSegmentNumber: number
    ): Promise<SegmentNavigatorResponse I SegmentNavigatorErrorResponse> => {
        if (!this.segmentLocator.checkSegmentInTraversal(requestedSectionNumber, requestedsegmentNumber) {
            return this.createError(
                'ERR_BAD_JUMP_SEGMENT',
                'The provided jump segment in the request has no matching segment in the insurance app traversal sequence.',
                { requestedSectionNumber, requestedSegmentNumber }
            );
        }

        const targetSegment = this.segmentLocator.getSegment(requestedSectionNumber.requestedSegmentNumber);

        return this.createResponse(targetSegment);
    };

    public getNavSettingsForCurrentSegment = (
        sectionNumber: number,
        segmentNumber: number
    ): SegmentNavigatorResponse I SegmentNavigatorErrorResponse => {
        if ( !this.segmentLocator.checkSegmentInTraversal(sectionNumber, segmentNumber)) {
            // edge case ... return the latest segment in the traversal sequence if the requested segment does not exist
            // (needed for workaround for insurance app start progress issue)
            return this.createResponse(this.segmentLocator.getLastsegmentInTraversal());
        }

        return this.createResponse(this.segmentLocator.getSegment(sectionNumber, segmentNumber));
    };

    /**
     * Retrieves an array containing future parent segments that will follow the current segment within the current section
     * @param dataFieldsMap containing the current data populated
     * @returns `array of future segments`
     */
    public async getFutureSegmentsFromCurrentDataAsync(
        dataFieldsMap: SimpleMap<InsuranceAppDataValue>
    ): Promise<InsuranceSegmentJsonObj[]> {
        const futureSegments: InsuranceSegmentJsonObjl] = [];
        let nextSegment: InsuranceSegmentJsonObj =this.segmentLocator.getLastSegmentInTraversal();
        const currentSection: number = nextSegment.sectionNumber;
        const traversalSegments: InsuranceSegmentJsonObjl] =this.segmentLocator.getTraversalSequence();


            // eslint-disable-next-line no-await-in-loop
            const destinationSegmentCode = await this.progressRuleEvaluator.evaluateRules(
                this.requestContext,
                nextSegment,
                dataFieldsMap,
                true
            );

            if (destinationSegmentCode) {
                // if the progress rules found a segment, look ahead for the target segment (this search will also find segments that are earlier in the listing)
                nextSegment = this.segmentLocator.forwardSearchForNextSegment(
                    destinationSegmentCode,
                    nextSegment.sectionNumber.
                    nextSegment.segmentNumber
                );
            } else {
                this.log('Segment had no matching progress rules. Moving to the next adjacent segment.',{
                    segmentCode: nextSegment.segmentCode,
                });
                // if the progress rules do NOT provide a new segment code, find the next segment in the form
                nextSegment = this.segmentLocator.getNextSegmentInForm(
                    nextSegment.sectionNumber.
                    nextSegment .segmentNumber
                );
            }

            /* eslint-disable no-loop-func */
            // TODO: pull the some method into an internal one and use that to determine the following truthiness.
            if(
                futuresegments.some(segment) => segment.segmentcode ===nextSegment?.segmentCode) Il
                traversalSegments.some((segment) => segment.segmentCode ==-nextsegment?. segmentCode)
            ) {
                break; // circular logic, bail out
            }

            /* eslint-enable no-loop-func */

            if (nextSegment && nextSegment.sectionNumber === currentSection && !nextSegment.isRedirect) {
                // If it's not a child
                if ( !this.isChildSegment(nextSegment)) {
                    futureSegments.push(nextSegment);
                }
            }
        } while (nextSegment && nextSegment.sectionNumber === currentSection):

        return futureSegments;
    }

    /**
     * Checks to see if the segment is a child segment
     * @param segment The segment that you want to verify
     * @returns `true` if the segment is a child, else `false`
     */
    private isChildSegment(segment: InsuranceSegmentJsonObj): boolean {
        // if it has no parent, it's not a child
        if (!segment.parentSegmentCode) {
            return false;
        }

        const traversalSequence: InsuranceSegmentJsonObj[] =this.segmentLocator.getTraversalSequence();
        // if it's in the traversal...
        if (traversalSequence.find((traversalSegment) => traversalSegment.segmentCode ===segment.parentsegmentcode) {
            // AND the current segment is not its parent, it's not a child
            if (traversalSequence[traversalSequence.length - 1].segmentCode !==segment.parentSegmentCode) {
                return false;
            }
        }

        return true;
    }

    private checkVisitedState = (segment: InsuranceSegmentJsonObj, dataFieldsMap: SimpleMap<InsuranceAppDataValue>) => {
        const progressDataFieldSet = isProgressDataFieldSet(segment, dataFieldsMap);

        if (!segment.visited && !progressDataFieldSet) {
            logger.info(
                'SegmentNavigator => segment has NOT been visited, and no progress dataFields have been provided. Segment is incomplete.',
                {
                    corrId: this.requestContext.corrId,
                    segmentName: segment.segmentCode,
                }
            );
            return false;
        }

        return true;
    };

    private updateTraversalSequence = async (
        sectionNumber: number,
        segmentNumber: number,
        dataFieldsMap: SimpleMap<InsuranceAppDataValue>,
        seekToEnd: boolean = false
    ): Promise<boolean> => {
        let nextSegment: InsuranceSegmentJsonObj =this.segmentLocator.getFirstSegmentInTraversal();
        this.setVisitedFlags(nextSegment);
        this.segmentLocator.resetTraversalSequence();
        nextSegment.isComplete = segmentIsComplete(this.requestContext, nextSegment, dataFieldsMap);

        let circularPath: boolean = false;
        let visitedCurrent = false;

        while (nextsegment.visited && nextsegment.isComplete) || nextsegment.isRedirect) {
            visitedcurrent = nextSegment.sectionNumber === sectionNumber &&nextSegment.segmentNumber === segmentNumber;
            // eslint-disable-next-line no-await-in-loop
            const nextSegmentCode = await this.progressRuleEvaluator.evaluateRules(
                this.requestContext,
                nextSegment,
                dataFieldsMap,
                false
            );

            if (nextSegmentCode) {
                // if the progress rules found a segment, look ahead for the target segment (this search will also find segments that are earlier in the listing)
                nextSegment = this.segmentLocator.forwardSearchForNextSegment(
                    nextSegmentCode,
                    nextSegment.sectionNumber.
                    nextSegment.segmentNumber
                );
            } else {
                this.log('Segment had no matching progress rules. Moving to the next adjacent segment.',{
                    segmentCode: nextSegment.segmentCode,
                });
                // if the progress rules do NOT provide a new segment code, find the next segment in the form
                nextSegment = this.segmentLocator.getNextSegmentInForm(
                    nextSegment.sectionNumber.
                    nextSegment.segmentNumber
                );
                if ( !nextSegment) {
                    break;
                }
            }

            if (this.segmentLocator.checkSegmentInTraversal(nextSegment.sectionNumber, nextSegment.segmentNumber)) {
                // a circular path has been detected (example - insurance terms summary -> editinsurance terms -> insurance terms summary)
                if (seekToEnd && this.segmentLocator.isEndOfTraversal(sectionNumber.segmentNumber)) {
                    this.log(
                        'Segment is at the end of the cycle, and a progression action is requested. The traversal will be truncated at the cycle"s origin.'
                    );
                    // if the user took a "progressing" action at the last segment in the cycle, truncate the cycle at its origin,
                    // reset the visited flags for the segments in the cycle, and make the segments incomplete by setting their progress fields to blank
                    this.resetProgressFieldsOfCircularPathSegments(nextSegment, dataFieldsMap); ll This will make sure that the circular path is reset and force the re-visitation of those segments segments
                    /* eslint-disable no-param-reassign */
                    this.segmentLocator.applyForwardMovingTraversalFunction(
                        nextSegment.sectionNumber,
                        nextSegment.segmentNumber,
                        (seg)=>(
                            seg.visited = false;
                            seg.isComplete = false;
                        }
                    );
                    /* eslint-enable no-param-reassign */
                    this.segmentLocator.truncateTraversalAtSegment(
                        nextSegment.sectionNumber,
                        nextSegment.segmentNumber
                    );
                }
                circularPath = true;
                break; // circular path - bail out of loop
            }

            // reset the newly navigated segment's visited and complete statuses in case things have changed.
            nextSegment.visited = this.checkVisitedState(nextSegment, dataFieldsMap);
            nextSegment.isComplete = segmentIsComplete(this.requestContext, nextSegment, dataFieldsMap);

            this.segmentLocator.addToTraversal(nextSegment.sectionNumber, nextSegment.segmentNumber);

            // only stop on shouldAlwaysVisit if it's ahead of the current segment we are seeking from
            if (nextSegment.shouldAlwaysVisit && visitedCurrent) {
                break;
            }
        }

        if (nextSegment) {
            this.log('Segment is not complete. Truncating traversal at that segment.', {
                segmentCode: nextSegment.segmentCode,
            });
            // if the traversal loop didn't break, then one of the segments failed the completeness check
            if (icircularPath) {
                nextSegment.visited = false;
            }
        }

        // check to see if the traversal jumped due to the updated inputs
        return this.segmentLocator.checkSegmentInTraversal(sectionNumber, segmentNumber);
    };

    /**
     * resetProgressFieldsOfCircularPathSegments - resets the DataFields to blank that have a usage of "progress"
     *  for the segments within the circular path.  This is so that the user is forced to revisit those segments.
     * ex. SEGMENT-A -> SEGMENT-B -> SEGMENT-C -> SEGMENT-D -> SEGMENT-B
     * SEGMENT-B through SEGMENT-D will have their "progress" DataFields set to blank
     * @param segmentTostartTheReset - The segment that the circular path has progressed to that is already in the Traversal Sequence.
     */
    private resetProgressFieldsofcircularPathsegments = ((
        segmentToStartTheReset: InsuranceSegmentJsonObj,
        dataFieldsMap: SimpleMap<InsuranceAppDataValue>
    }: void =>
        const segmentsToReset = this.segmentLocator
            ·getTraversalSequence()
            .filter(
                (segment) =>
                    segment.sectionNumber >= segmentToStartTheReset.sectionNumber &&
                    segment.segmentNumber >= segmentToStartTheReset.segmentNumber
            );
        segmentsToReset.forEach((segment) => {
            segment.fieldGroups.forEach((fieldGroup) => {
                if (fieldGroup.groupType === 'progress') {
                    fieldGroup.dataFields.forEach((dataField) => {
                        if (dataField.usage === 'progress') {
                            dataFieldsMap.set(dataField.fieldCode, new InsuranceAppDataValue(dataField.fieldCode, ''));
                        }
                    });
                }
            });
        });
    };

    private setVisitedFlags = (firstSegment: InsuranceSegmentJsonObj): void => {
        // mark the first segment as visited, so that the completeness checker re-evaluates thesegment's contents
        // eslint-disable-next-line no-param-reassign
        firstSegment.visited = true;

        const lastSegment = this.segmentLocator.getLastSegmentInTraversal();
        if (this.segmentLocator.getNextSegmentInForm(lastSegment.sectionNumber, lastSegment.segmentNumber)) {
            // mark the segment at the front of the traversal sequence as visited, so that the completeness checker re-evaluates the segment's contents
            lastSegment.visited = true;
        }
    };

    private createResponse = (nextSegment: InsuranceSegmentJsonObj): SegmentNavigatorResponse "
        const response: SegmentNavigatorResponse = {
            nextSegment,
            backEnabled: Ithis.segmentLocator.isBeginningOfTraversal(
                nextSegment.sectionNumber.
                nextSegment.segmentNumber
            ),
            forwardEnabled: Ithis.segmentLocator.isEndOfTraversal(nextSegment.sectionNumber, nextSegment.segmentNumber),
            traversalSequence: this.segmentLocator.getTraversalSequence(),
        };

        return response;
    };

    private createError = (errorCode: string, errorMessage: string, args: any = {0): SegmentNavigatorErrorResponse => {
        logger.warn(errorMessage, {
            corrId: this.requestContext.corrId,
            insuranceAppId: this.requestContext.insuranceApp.insuranceAppId,
            traversalSequence: this.segmentLocator.getTraversalSequence(),
            ...args,
        });

        const error: SegmentNavigatorErrorResponse = {
            errorCode,
            errorMessage,
        };

        return error;
    };

    private log = (message: string, args?: any) => {
        const { corrId } = this.requestContext;
        const insuranceAppId = this.requestContext.insuranceApp ?this.requestContext.insuranceApp.insuranceAppId : '';
        logger.debug(message, { corrId, insuranceAppId, ...args });
    };
}

export class SegmentNavigatorResponse {
    public nextSegment: InsuranceSegmentJsonObj;

    public backEnabled: boolean;

    public forwardEnabled: boolean;

    public traversalSequence: InsuranceSegmentJsonObjll; // for internal service use
}

export class SegmentNavigatorErrorResponse {
    public errorCode: string;

    public errorMessage: string;
}

```
<!-- CODESCAN_FILE_END -->

---

### 18. `InsuranceApp/src/utils/product_mapping/ProductConfigurationHandler.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/product_mapping/ProductConfigurationHandler.ts" type=".ts" size="478" lines="13" chars="478" startLine="4188" endLine="4204" -->
```ts
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { RequestContext } from '../RequestContext.js';

export interface ProductConfigurationHandler {
    associatedkeys?: string[];
    associatedFormCategories?: Set<string>;
    applycustomizations:(
        requestContext: RequestContext,
        productConfigSettings: Map<string, string>,
        dataValues: Map<string, InsuranceAppDataValue>
    ) => Promise<void>;
}

```
<!-- CODESCAN_FILE_END -->

---

### 19. `InsuranceApp/src/utils/progress/custom-rules/__test__/CoveragelimitProgressRule.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/progress/custom-rules/__test__/CoveragelimitProgressRule.test.ts" type=".ts" size="3043" lines="78" chars="3043" startLine="4210" endLine="4291" -->
```ts
import { InsuranceAppDataValue } from '../../../../models/components/InsuranceAppDataValue.js';
limport type ↑ RUle }' from '../..../../models/components/ProgressTo.is':      ` `         `
import { dataFieldInventory as dfi } from '../../../../models/DataFieldInventory.js';
import type { InsuranceApplication } from '../../../../models/InsuranceApp.js';
import type { RequestContext } from '../../../RequestContext.js';
import { CoverageLimitProgressRule } from '../CoverageLimitProgressRule.js';

describe('CoverageLimitProgressRule Test Cases', () => {
    const mockRequestContext = (): RequestContext => {
        return {
            corrId: '',
            insuranceApp: { insuranceAppId: '* } as unknown as InsuranceApplication,
        } as unknown as RequestContext;
    };

    test('Rule matches', async () => {
        const rule: Rule = {
            field: dfi.LifeInsuranceProductCoverage,
            evaluate: 'coverageExceeded',
            value: 'true',
        };

        const targetDataValue: InsuranceAppDataValue = { value: *' } as unknown as InsuranceAppDataValue;
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>([
            [
                dfi.LifeInsuranceProductMaxCoverage,
                new InsuranceAppDataValue(dfi.LifeInsuranceProductMaxCoverage, '$10,000.00').
            ],
            [
                dfi.LifeInsuranceProductCoverage,
                new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '$12,000.00'),
            ],
        ]);

        const result = await new CoverageLimitProgressRule().evaluate(
            mockRequestContext(),
            dataFieldsMap,
            targetDataValue,
            rule,
            'SEGMENT-COVERAGE-LIMIT`
        );

        expect(result.matched).toBe(true);
expect(result.resultKey).toBe(`CoverageLimitProgressRule,${dfi.LifeInsuranceProductcoverage},true`");
    });

    test('Coverage is under the restriction', async () => {
        const rule: Rule = {
            field: dfi.LifeInsuranceProductCoverage,
            evaluate: 'coverageExceeded',
            value: 'true',
        };

        const targetDataValue: InsuranceAppDataValue = { value: *' } as unknown as InsuranceAppDataValue;
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>([
            [
                dfi.LifeInsuranceProductMaxCoverage,
                new InsuranceAppDataValue(dfi.LifeInsuranceProductMaxCoverage, '$10,000.00').
            ],
            [
                dfi.LifeInsuranceProductCoverage,
                new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '$9,0OO.00'),
            ],
        ]);

        const result = await new CoverageLimitProgressRule().evaluate(
            mockRequestContext(),
            dataFieldsMap,
            targetDataValue,
            rule,
            'SEGMENT-COVERAGE-LIMIT`
        );

        expect(result.matched).toBe(false);
expect(result.resultKey).toBe(`CoverageLimitProgressRule,${dfi.LifeInsuranceProductcoverage},true`");
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 20. `InsuranceApp/src/utils/progress/custom-rules/__test__/StoliquestionsProgressRule.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/progress/custom-rules/__test__/StoliquestionsProgressRule.test.ts" type=".ts" size="3932" lines="100" chars="3932" startLine="4297" endLine="4400" -->
```ts
import { InsuranceAppDataValue } from '../../../../models/components/InsuranceAppDataValue.js';
import type { Rule } from '../../../../models/components/ProgressTo.js';
import { dataFieldInventory as dfi } from '../../../../models/DataFieldInventory.js';
import type { InsuranceApplication } from '../../../../models/InsuranceApp.js';
import type { RequestContext } from '../../../RequestContext.js';
import { StoliQuestionsProgressRule } from '../StoliQuestionsProgressRule.js';

describe('StoliquestionsProgressRule Test Cases', () => {
    const mockRequestContext = (): RequestContext => {
        return {
            corrId: '',
            insuranceApp: { insuranceAppId: :· } as unknown as InsuranceApplication,
        } as unknown as RequestContext;
    };

    test('Rule matches', async () => {
        const rule: Rule = {
            field: dfi.ShowStoliQuestions,
            evaluate: 'coverageStoliVerifyDetails',
            value: 'true',
        };

        const targetDataValue: InsuranceAppDataValue = { value: *' } as unknown as InsuranceAppDataValue;
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>([
            [
                dfi.LifeInsuranceProductCoverage,
                new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, 'S51,000.00'),
            ],
            [dfi.ShowStoliquestions, new InsuranceAppDataValue(dfi.ShowStoliQuestions, `false')],
        ]);

        const result = await new StoliQuestionsProgressRule().evaluate(
            mockRequestContext(),
            dataFieldsMap,
            targetDataValue,
            rule,
            'SEGMENT-STOLI-QUESTIONS'
        );

        expect(result.matched).toBe(true);
expect(result.resultKey).toBe(`StoliQuestionsProgressRule,${dfi.ShowStoliquestions},true`);
    });

    test('Coverage is under the minimum', async () => {
        const rule: Rule = {
            field: dfi.ShowStoliquestions,
            evaluate: 'coverageStoliVerifyDetails',
            value: 'true',
        };

        const targetDataValue: InsuranceAppDataValue = { value: *' } as unknown as InsuranceAppDataValue;
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>([
            [
                dfi.LifeInsuranceProductCoverage,
                new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '$49,000.00'),
            ],
            [dfi.ShowStoliquestions, new InsuranceAppDataValue(dfi.ShowStoliQuestions, `false')],
        ]);

        const result = await new StoliQuestionsProgressRule().evaluate(
            mockRequestContext(),
            dataFieldsMap,
            targetDataValue,
            rule,
            'SEGMENT-STOLI-QUESTIONS'
        );

        expect(result.matched).toBe(false);
expect(result.resultKey).toBe(`StoliQuestionsProgressRule,${dfi.ShowStoliquestions},true`);
    });

    test('STOLI Questions already shown', async () => {
        const rule: Rule = {
            field: dfi.ShowStoliQuestions,
            evaluate: 'coverageStoliVerifyDetails',
            value: 'true',
        };

        const targetDataValue: InsuranceAppDataValue = { value: *' } as unknown as InsuranceAppDataValue;
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>([
            [
                dfi.LifeInsuranceProductCoverage,
                new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '$51,000.00'),
            ],
            [dfi.ShowStoliquestions, new InsuranceAppDataValue(dfi.ShowStoliQuestions, 'true')],
        ]);

        const result = await new StoliQuestionsProgressRule().evaluate(
            mockRequestContext(),
            dataFieldsMap,
            targetDataValue,
            rule,
            'SEGMENT-STOLI-QUESTIONS'
        );

        expect(result.matched).toBe(false);
expect(result.resultKey).toBe(`StoliQuestionsProgressRule,${dfi.ShowStoliquestions},true`);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 21. `InsuranceApp/src/utils/progress/custom-rules/CoveragelimitProgressRule.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/progress/custom-rules/CoveragelimitProgressRule.ts" type=".ts" size="3840" lines="91" chars="3840" startLine="4406" endLine="4500" -->
```ts
/* eslint-disable class-methods-use-this */
import { logger } from 'cmfg-dlx-common';
import type { Rule } from '../../../models/components/ProgressTo.js';
import type { CustomProgressRule } from '../CustomProgressRule.js';
import { CustomProgressRuleResult } from '../CustomProgressRuleResult.js';
import { dataFieldInventory as dfi } from '../../../models/DataFieldInventory.js';
import type { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { insuranceAppUtils } from '../../InsuranceAppUtils.js';
import type { RequestContext } from '../../RequestContext.js';
import { parseDollarString } from '../../Formatters.js';

export class CoveragelimitProgressRule implements CustomProgressRule {
    public readonly associatedRulekey = 'coverageLimitExceeded';

    private readonly associatedFields = [
        dfi.LifeInsuranceProductCoverage, // consumer requested coverage
        dfi.LifeInsuranceProductMaxCoverage, // CAS API response max coverage (accounts for pre-existing coverage)
    ];

    public async evaluate(
        requestContext: RequestContext,
        dataFieldsMap: Map<string, InsuranceAppDataValue>,
        targetDataValue: InsuranceAppDataValue,
        rule: Rule,
        destination: string
    ): Promise<CustomProgressRuleResult> {
        const coverageCheck: boolean = this.coverageLimitCheck(requestContext, dataFieldsMap);
        if (rule.value !== coverageCheck.toString()) {
            logger.info('Coverage limit progress rule evaluation mismatch, skip destination', {
                ...insuranceAppUtils.logContext(requestContext).
                field: rule.field,
                matchValue: rule.value,
                dataValue: targetDataValue,
                destination,
            });
            return new CustomProgressRuleResult(this, rule, false, this.associatedFields, dataFieldsMap);
        }

        return new CustomProgressRuleResult(this, rule, true, this.associatedFields.dataFieldsMap);
    }

    private coverageLimitCheck = (
        requestContext: RequestContext,
        dataFieldsMap: Map<string, InsuranceAppDataValue>
    ): boolean =>{
        const productMaxCov =insuranceAppUtils.getDataFieldValue(dfi.LifeInsuranceProductMaxCoverage, dataFieldsMap);
        if ( !productMaxCov) {
            logger.info('CoverageLimitProgressRule - CAS API max coverage not set for app', {
                ...insuranceAppUtils.logContext(requestContext).
            });
            return false;
        }

        const requestedCoverage =insuranceAppUtils.getDataFieldValue(dfi.LifeInsuranceProductCoverage, dataFieldsMap);
        if ( !requestedCoverage) {
            logger.info('CoveragelimitProgressRule - consumer requested coverage not set for app',{
                ...insuranceAppUtils.logContext(requestContext).
            });
            return false;
        }

        return this.isMaxCoverageExceeded(requestContext, productMaxCov, requestedCoverage);
    };

    private isMaxCoverageExceeded = (
        requestContext: RequestContext,
        maxCoverage: string,
        reqCoverage: string
    ): boolean => {
        const maxCov = parseDollarString(maxCoverage);
        if ( !maxCov)) {
            logger.error('CoverageLimitProgressRule - CAS max coverage could not be parsed', {
                maxCoverage,
                ...insuranceAppUtils.logContext(requestContext).
            });
            return false;
        }

        const reqCov = parseDollarString(reqCoverage);
        if ( !reqcov) {
            logger.error('CoverageLimitProgressRule - consumer requested coverage could not be parsed',{
                maxCoverage,
                ...insuranceAppUtils.logContext(requestContext).
            });
            return false;
        }

        return reqCov > maxCov;
    };
}

```
<!-- CODESCAN_FILE_END -->

---

### 22. `InsuranceApp/src/utils/progress/custom-rules/StoliquestionsProgressRule.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/progress/custom-rules/StoliquestionsProgressRule.ts" type=".ts" size="3096" lines="69" chars="3096" startLine="4506" endLine="4578" -->
```ts
/* eslint-disable class-methods-use-this */
import { logger } from 'cmfg-dlx-common';
limport tvpe'i Ruie + from -../../../modeis/components/ProgressTo.is':
import type { CustomProgressRule } from '../CustomProgressRule.js';
import { CustomProgressRuleResult } from '../CustomProgressRuleResult.js';
import { dataFieldInventory as dfi } from '../../../models/DataFieldInventory.js';
import type { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { insuranceAppUtils } from '../../InsuranceAppUtils.js';
import type { RequestContext } from '../../RequestContext.js';
import { parseDollarString } from '../../Formatters.js';

export class StoliQuestionsProgressRule implements CustomProgressRule {
    public readonly associatedRulekey = 'coverageStoliVerifyDetails';

    private readonly associatedFields = [
        dfi.LifeInsuranceProductCoverage, // consumer requested coverage
        dfi.ShowStoliquestions,
    ];

    public async evaluate(
        requestContext: RequestContext,
        dataFieldsMap: Map<string, InsuranceAppDataValue>,
        targetDataValue: InsuranceAppDataValue,
        rule: Rule,
        destination: string
    ): Promise<CustomProgressRuleResult> {
        const coverageCheck: boolean = this.coverageStoliCheck(requestContext, dataFieldsMap);
        if (rule.value !== coverageCheck.toString()) {
            logger.info('Coverage STOLI progress rule evaluation mismatch, skip destination', {
                ...insuranceAppUtils.logContext(requestContext).
                field: rule.field,
                matchValue: rule.value,
                dataValue: targetDataValue,
                destination,
            });
            return new CustomProgressRuleResult(this, rule, false, this.associatedFields, dataFieldsMap);
        }

        return new CustomProgressRuleResult(this, rule, true, this.associatedFields.dataFieldsMap);
    }

    private coverageStoliCheck = (
        requestContext: RequestContext,
        dataFieldsMap: Map<string, InsuranceAppDataValue>
    ): boolean => {
        const maxCov = 50000;
        const requestedCoverage =insuranceAppUtils.getDataFieldValue(dfi.LifeInsuranceProductCoverage, dataFieldsMap);
        const showStoliQuestions =
            insuranceAppUtils.getDataFieldValue(dfi.ShowStoliQuestions, dataFieldsMap) ===`true'; Il if state disclosure questions were already shown. do not show verify details

        if ( !requestedCoverage) {
            logger.info('StoliquestionsProgressRule - consumer requested coverage not set for app',{
                ...insuranceAppUtils.logContext(requestContext).
            });
            return false;
        }
        const reqCov = parseDollarString(requestedCoverage);
        if ( !reqcov) {
            logger.error('StoliquestionsProgressRule - consumer requested coverage could not be parsed',f
                maxCov,
                ...insuranceAppUtils.logContext(requestContext).
            });
            return false;
        }

        return reqCov > maxCov && !showStoliQuestions;
    };
}

```
<!-- CODESCAN_FILE_END -->

---

### 23. `InsuranceApp/src/utils/progress/__test__/ProgressRuleEvaluator.CachedRule.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/progress/__test__/ProgressRuleEvaluator.CachedRule.test.ts" type=".ts" size="10545" lines="247" chars="10545" startLine="4584" endLine="4834" -->
```ts
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import type { Rule } from '../../../models/components/ProgressTo.js';
import type { InsuranceApplication } from '../../../models/InsuranceApp.js';
limport tvpe { Requestcontext } from '../../Requestcontext.is':      ```
import { SimpleMap } from '../../SimpleMap.js';
import type { CustomProgressRule } from '../CustomProgressRule.js';
import { CustomProgressRuleResult } from '../CustomProgressRuleResult.js';
import { ProgressRuleEvaluator } from '../ProgressRuleEvaluator.js';

describe('ProgressRuleEvaluator Custom Rule Cache Test Cases', () => {
    const mockRequestContext: RequestContext = {
        corrId: '',
        insuranceApp: { insuranceAppId: '' } as unknown as InsuranceApplication,
    } as unknown as RequestContext;

    class SomeCustomRule implements CustomProgressRule {
        private resultkey: string = 'some-result-key';

        associatedRuleKey: string;

        evaluate(
            _requestContext: RequestContext,
            _dataFieldsMap: Map<string, InsuranceAppDataValue>,
            _targetDataValue: InsuranceAppDataValue,
            _rule: Rule,
            _destination: string
        ): Promise<CustomProgressRuleResult> {
            return Promise.resolve({
                resultkey: this.resultkey,
                associatedDataValues: new Map(),
                matched: true,
            });
        }
    }

    test('Custom progress rule result matches', async () => {
        const customRulekey = 'RuleKey';

        const customRule: CustomProgressRule = {
            associatedRuleKey: customRulekey,
            evaluate: async (_rc, dfMap, _targetDataValue, targetRule, _dest): Promise<CustomProgressRuleResult> => {
                const additionalKeys = ['FIELD-1', 'FIELD-2'];
                return new CustomProgressRuleResult(1) as CustomProgressRule, targetRule, true, additionalkeys, dfMap);
            },
        };

        const rule: Rule = { field: 'RULE-FIELD', evaluate: customRuleKey, value: "RuleEvaluatorValue' ;

        const dataFieldsMap = new Map<string, InsuranceAppDataValue>([
            ["FIELD-1', new InsuranceAppDataValue('FIELD-1', '1')],
            ["FIELD-2', new InsuranceAppDataValue('FIELD-2', '2')],
            ["FIELD-3', new InsuranceAppDataValue('FIELD-3', '3')],
            ['RULE-FIELD', new InsuranceAppDataValue('RULE-FIELD', 'RULE-FIELD-CURRENT-VALUE')],
        ]);

        const customRuleResult: CustomProgressRuleResult = await customRule.evaluate(
            {} as RequestContext,
            dataFieldsMap,
            {} as InsuranceAppDataValue,
            rule.
            ` `
        );

        const rulesMap = new Map<string, CustomProgressRule>([[customRule.associatedRulekey, customRuleJl);
        const ruleResultsMap = new Map<string, CustomProgressRuleResult>([
            [customRuleResult.resultKey, customRuleResult],
        ]);
        const progressRuleEvaluator = new ProgressRuleEvaluator(rulesMap, ruleResultsMap);

        const evaluateSpy = jest.spyOn(customRule, 'evaluate');

        const result: boolean = await progressRuleEvaluator.evaluateRule(
            rule.
            ` ` ,
            mockRequestContext,
            new SimpleMap(dataFieldsMap),
            false
        );

        expect(result).toBe(true);

        expect(ruleResultsMap.size).toBe(1);

        const ruleResultsEntry = Array.from(ruleResultsMap.entries())[0];

        const ruleResultkey: string = ruleResultsEntry[0];
        const ruleResult: CustomProgressRuleResult = ruleResultsEntry[1];

        expect(ruleResultKey).toBe('Object,RULE-FIELD,RuleEvaluatorValue');
        expect(ruleResult.resultKey).toBe('Object,RULE-FIELD,RuleEvaluatorValue');
        expect(ruleResult.matched).toBe(true);

        expect(JSON.stringify(Array.from(ruleResult.associatedDatavalues.entries()).toBe(
            JSON.stringify([
                ['FIELD-1', '1'],
                ['FIELD-2','2'],
                ['RULE-FIELD', 'RULE-FIELD-CURRENT-VALUE'],
            ]]
        );

        expect(evaluateSpy).not.toHaveBeenCalled();
    });

    test('Custom progress rule result does NOT match - one of the fields changed', async () => {
        const customRulekey = 'RuleKey';

        const customRule: CustomProgressRule = {
            associatedRuleKey: customRulekey,
            evaluate: async (_rc, dfMap, _targetDataValue, targetRule, _dest): Promise<CustomProgressRuleResult> => {
                const additionalKeys = ['FIELD-1', 'FIELD-2'];
                return new CustomProgressRuleResult(new SomeCustomRule(), targetRule, false, additionalkeys, dfMap);
            },
        };

        const rule: Rule = { field: 'RULE-FIELD', evaluate: customRuleKey, value: "RuleEvaluatorValue' };

        const dataFieldsMap = new Map<string, InsuranceAppDataValue>([
            ["FIELD-1', new InsuranceAppDataValue('FIELD-1', '1')],
            ["FIELD-2', new InsuranceAppDataValue('FIELD-2', '2')],
            ["FIELD-3', new InsuranceAppDataValue('FIELD-3', '3')],
            ['RULE-FIELD', new InsuranceAppDataValue('RULE-FIELD', 'RULE-FIELD-CURRENT-VALUE')],
        ]);

        const customRuleResult: CustomProgressRuleResult = await customRule.evaluate(
            {} as RequestContext,
            new SimpleMap(dataFieldsMap),
            {} as InsuranceAppDataValue,
            rule.
            ` `
        );

        const rulesMap = new Map<string, CustomProgressRule>([[customRule.associatedRulekey, customRuleJl);
        const ruleResultsMap = new Map<string, CustomProgressRuleResult>([
            [customRuleResult.resultkey, customRuleResult],
        ]);
        const progressRuleEvaluator = new ProgressRuleEvaluator(rulesMap, ruleResultsMap);

        jest.spyOn(customRule, 'evaluate').mockImplementation(
            async (_rc, dfMap, _targetDataValue, targetRule, _dest): Promise<CustomProgressRuleResult> => {
                const additionalKeys = ['FIELD-1', 'FIELD-2'];
                // update the match response
                return new CustomProgressRuleResult(new SomeCustomRule(), targetRule, true, additionalkeys, dfMap);
            }
        );

        // change the value of a field that the custom rule is sensitive to, triggering anotherevaluate
        dataFieldsMap.set('FIELD-1', new InsuranceAppDataValue("FIELD-1', '2'));

        const result: boolean = await progressRuleEvaluator.evaluateRule(
            rule.
            ` ` ,
            mockRequestContext,
            new SimpleMap(dataFieldsMap),
            false
        );

        expect(result).toBe(true);

        expect(ruleResultsMap.size).toBe(1);

        const ruleResultsEntry = Array.from(ruleResultsMap.entries())[0];

        const ruleResultkey: string = ruleResultsEntry[0];
        const ruleResult: CustomProgressRuleResult = ruleResultsEntry[1];

        expect(ruleResultKey).toBe('SomeCustomRule,RULE-FIELD,RuleEvaluatorValue');
        expect(ruleResult.resultKey).toBe('SomeCustomRule,RULE-FIELD,RuleEvaluatorValue');
        expect(ruleResult.matched).toBe(true);

        expect(JSON.stringify(Array.from(ruleResult.associatedDatavalues.entries()).toBe(
            JSON.stringify([
                ['FIELD-1','2'],
                ['FIELD-2','2'],
                ['RULE-FIELD', 'RULE-FIELD-CURRENT-VALUE'1,
            ]]
        );
    });

    test('Custom progress rule result does NOT match, but the rule was already run', async () "
        const customRulekey = 'RuleKey';

        const customRule: CustomProgressRule = {
            associatedRuleKey: customRuleKey,
            evaluate: async (_rc, dfMap, _targetDataValue, targetRule, _dest): Promise<CustomProgressRuleResult> => {
                return new CustomProgressRuleResult(
                    {} as CustomProgressRule,
                    targetRule,
                    false,
                    ["FIELD-1','FIELD-2'],
                    dfMap
                );
            },
        };

        const rule: Rule = { field: 'RULE-FIELD', evaluate: customRuleKey, value: "RuleEvaluatorValue' };

        const dataFieldsMap = new Map<string, InsuranceAppDataValue>([
            ["FIELD-1', new InsuranceAppDataValue('FIELD-1', '1')],
            ["FIELD-2', new InsuranceAppDataValue('FIELD-2', '2')],
            ["FIELD-3', new InsuranceAppDataValue('FIELD-3', '3')],
            ['RULE-FIELD', new InsuranceAppDataValue('RULE-FIELD', 'RULE-FIELD-CURRENT-VALUE')],
        ]);

        const customRuleResult: CustomProgressRuleResult = await customRule.evaluate(
            {} as RequestContext,
            new SimpleMap(dataFieldsMap),
            {} as InsuranceAppDataValue,
            rule.
            ` `
        );

        const rulesMap = new Map<string, CustomProgressRule>([[customRule.associatedRulekey, customRuleJl);
        const ruleResultsMap = new Map<string, CustomProgressRuleResult>([
            [customRuleResult.resultKey, customRuleResult],
        ]);
        const progressRuleEvaluator = new ProgressRuleEvaluator(rulesMap, ruleResultsMap);

        const evaluateSpy = jest.spyOn(customRule, 'evaluate');
        evaluateSpy.mockImplementationOnce(
            async (_rc, dfMap, _targetDataValue, targetRule, _dest): Promise<CustomProgressRuleResult> => {
                // update the match response
                return new CustomProgressRuleResult(
                    {} as CustomProgressRule,
                    targetRule,
                    true,
                    ["FIELD-1','FIELD-2'],
                    dfMap
                );
            }
        );
        evaluateSpy.mockImplementationOnce(
            async (_rc, _dfMap, _targetDataValue, _targetRule, _dest): Promise<CustomProgressRuleResult> => {
                // the custom progress should not run twice, even if the data fields changed
                fail('Custom progress rule should not be called twice');
            }
        );

        await progressRuleEvaluator.evaluateRule(rule, '', mockRequestcontext, new SimpleMap(dataFieldsMap), false);

        // change the value of a field that the custom rule is sensitive to, which would typically trigger another evaluate.
        // but if the rule was already run, then it will not be run again
        dataFieldsMap.set('FIELD-1', new InsuranceAppDataValue("FIELD-1', '2'));

        await progressRuleEvaluator.evaluateRule(rule, '', mockRequestcontext, new SimpleMap(dataFieldsMap), false);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 24. `InsuranceApp/src/utils/progress/__test__/ProgressRuleEvaluator.CustomRule.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/progress/__test__/ProgressRuleEvaluator.CustomRule.test.ts" type=".ts" size="3694" lines="88" chars="3694" startLine="4840" endLine="4931" -->
```ts
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import type { Rule } from '../../../models/components/ProgressTo.js';
import type { InsuranceApplication } from '../../../models/InsuranceApp.js';
import type { RequestContext } from '../../RequestContext.js';
import {{ SimpleMap } from '../../SimpleMap.js';
import type { CustomProgressRule } from '../CustomProgressRule.js';
import { CustomProgressRuleResult } from '../CustomProgressRuleResult.js';
import { ProgressRuleEvaluator } from '../ProgressRuleEvaluator.js';

describe("ProgressRuleEvaluator Custom Rule Test Cases', () => {
    const mockRequestContext: RequestContext = {
        corrId: '',
        insuranceApp: { insuranceAppId: '' } as unknown as InsuranceApplication,
    } as unknown as RequestContext;

    class SomeCustomRule implements CustomProgressRule {
        private resultkey: string = 'some-result-key';

        associatedRuleKey: string;

        evaluate(
            _requestContext: RequestContext,
            _dataFieldsMap: Map<string, InsuranceAppDataValue>,
            _targetDataValue: InsuranceAppDataValue,
            _rule: Rule,
            _destination: string
        ): Promise<CustomProgressRuleResult> {
            return Promise.resolve({
                resultkey: this.resultkey,
                associatedDataValues: new Map(),
                matched: true,
            });
        }
    }

    test('Custom progress rule matches', async () => {
        const customRulekey = 'RuleKey';

        const customRule: CustomProgressRule = {
            associatedRuleKey: customRuleKey,
            evaluate: async (_rc, dfMap, _targetDataValue, targetRule, _dest): Promise<CustomProgressRuleResult> => {
                const additionalKeys = ['FIELD-1', 'FIELD-2'];
                return new CustomProgressRuleResult(new SomeCustomRule(), targetRule, true, additionalkeys, dfMap);
            },
        };

        const rule: Rule = { field: 'RULE-FIELD', evaluate: customRuleKey, value: "RuleEvaluatorValue' ;

        const dataFieldsMap = new Map<string, InsuranceAppDataValue>([
            ["FIELD-1', new InsuranceAppDataValue('FIELD-1', '1')],
            ["FIELD-2', new InsuranceAppDataValue('FIELD-2', '2')],
            ["FIELD-3', new InsuranceAppDataValue('FIELD-3', '3')],
            ['RULE-FIELD', new InsuranceAppDataValue('RULE-FIELD', 'RULE-FIELD-CURRENT-VALUE')],
        ]);

        const rulesMap = new Map<string, CustomProgressRule>([[customRule.associatedRulekey, customRulell);
        const ruleResultsMap = new Map<string, CustomProgressRuleResult>();
        const progressRuleEvaluator = new ProgressRuleEvaluator(rulesMap, ruleResultsMap);

        const result: boolean = await progressRuleEvaluator.evaluateRule(
            rule.
            ` ` ,
            mockRequestContext,
            new SimpleMap(dataFieldsMap),
            false
        );

        expect(result).toBe(true);

        const ruleResultsEntry = Array.from(ruleResultsMap.entries())[0];

        const ruleResultkey: string = ruleResultsEntry[0];
        const ruleResult: CustomProgressRuleResult = ruleResultsEntry[1];

        expect(ruleResultKey).toBe('SomeCustomRule,RULE-FIELD,RuleEvaluatorValue');
        expect(ruleResult.resultKey).toBe('SomeCustomRule,RULE-FIELD,RuleEvaluatorValue');
        expect(ruleResult.matched).toBe(true);

        expect(JSON.stringify(Array.from(ruleResult.associatedDatavalues.entries()).toBe(
            JSON.stringify([
                ['FIELD-1', '1'],
                ['FIELD-2','2'],
                ['RULE-FIELD', 'RULE-FIELD-CURRENT-VALUE'],
            ]]
        );
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 25. `InsuranceApp/src/utils/progress/__test__/ProgressRuleEvaluator.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/progress/__test__/ProgressRuleEvaluator.test.ts" type=".ts" size="5096" lines="152" chars="5096" startLine="4937" endLine="5092" -->
```ts
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import type { Rule } from '../../../models/components/ProgressTo.js';
import type { InsuranceApplication } from '../../../models/InsuranceApp.js';
import type { RequestContext } from '../../RequestContext.js';
import {{ SimpleMap } from '../../SimpleMap.js';
import type { CustomProgressRule } from '../CustomProgressRule.js';
import type { CustomProgressRuleResult } from '../CustomProgressRuleResult.js';
import { ProgressRuleEvaluator } from '../ProgressRuleEvaluator.js';

describe("ProgressRuleEvaluator Test Cases', () => {
    const mockRequestContext: RequestContext = {
        corrId:'',
        insuranceApp: { insuranceAppId: '' } as unknown as InsuranceApplication,
-   } as unknown as' RequestContext:       `                         ` `        `

    test('Simple data values check - rule matches', async () => {
        const rule: Rule = { field: 'FIELD-1', value: '1' };

        const dataFieldsMap = new Map<string, InsuranceAppDataValue>([
            ["FIELD-1', new InsuranceAppDataValue('FIELD-1', '1')],
        ]);

        const progressRuleEvaluator = new ProgressRuleEvaluator(
            new Map<string, CustomProgressRule>(),
            new Map<string, CustomProgressRuleResult>()
        );

        const result: boolean = await progressRuleEvaluator.evaluateRule(
            rule.
            ` ` ,
            mockRequestContext,
            new SimpleMap(dataFieldsMap),
            false
        );

        expect(result).toBe(true);
    });

    test('Simple data values check - rule does NOT match (value present)', async () => {
        const rule: Rule = { field: 'FIELD-1', value: '1' };

        const dataFieldsMap = new Map<string, InsuranceAppDataValue>([
            ["FIELD-1', new InsuranceAppDataValue('FIELD-1', '2')],
        ]);

        const progressRuleEvaluator = new ProgressRuleEvaluator(
            new Map<string, CustomProgressRule>(),
            new Map<string, CustomProgressRuleResult>()
        );

        const result: boolean = await progressRuleEvaluator.evaluateRule(
            rule.
            ` ` ,
            mockRequestContext,
            new SimpleMap(dataFieldsMap),
            false
        );

        expect(result).toBe(false);
    });

    test('Simple data values check - rule does NOT match (value NOT present)', async () => {
        const rule: Rule = { field: 'FIELD-1', value: '1' };

        const dataFieldsMap = new Map<string, InsuranceAppDataValue>([
            ["FIELD-2', new InsuranceAppDataValue('FIELD-2', '2')],
        ]);

        const progressRuleEvaluator = new ProgressRuleEvaluator(
            new Map<string, CustomProgressRule>(),
            new Map<string, CustomProgressRuleResult>()
        );

        const result: boolean = await progressRuleEvaluator.evaluateRule(
            rule.
            ` ` ,
            mockRequestContext,
            new SimpleMap(dataFieldsMap),
            false
        );

        expect(result).toBe(false);
    });

    test("Wildcard rule matches', async () => {
        const rule: Rule = { field: 'FIELD-1', value: 'ANY_VALUE' };

        const dataFieldsMap = new Map<string, InsuranceAppDataValue>([
            ["FIELD-1', new InsuranceAppDataValue('FIELD-1', '1')],
        ]);

        const progressRuleEvaluator = new ProgressRuleEvaluator(
            new Map<string, CustomProgressRule>(),
            new Map<string, CustomProgressRuleResult>()
        );

        const result: boolean = await progressRuleEvaluator.evaluateRule(
            rule.
            ` ` ,
            mockRequestContext,
            new SimpleMap(dataFieldsMap),
            false
        );

        expect(result).toBe(true);
    });

    test("Wildcard rule does not match #1', async () => {
        const rule: Rule = { field: 'FIELD-1', value: 'ANY_VALUE' };

        const dataFieldsMap = new Map<string, InsuranceAppDataValue>([
            ["FIELD-1', new InsuranceAppDataValue('FIELD-1', '")],
        ]);

        const progressRuleEvaluator = new ProgressRuleEvaluator(
            new Map<string, CustomProgressRule>(),
            new Map<string, CustomProgressRuleResult>()
        );

        const result: boolean = await progressRuleEvaluator.evaluateRule(
            rule.
            ` ` ,
            mockRequestContext,
            new SimpleMap(dataFieldsMap),
            false
        );

        expect(result).toBe(false);
    });

    test("Wildcard rule does not match #2', async () => {
        const rule: Rule = { field: 'FIELD-1', value: 'ANY_VALUE' };

        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();

        const progressRuleEvaluator = new ProgressRuleEvaluator(
            new Map<string, CustomProgressRule>(),
            new Map<string, CustomProgressRuleResult>()
        );

        const result: boolean = await progressRuleEvaluator.evaluateRule(
            rule.
            ` ` ,
            mockRequestContext,
            new SimpleMap(dataFieldsMap),
            false
        );

        expect(result).toBe(false);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 26. `InsuranceApp/src/utils/progress/__test__/ProgressUpdater.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/progress/__test__/ProgressUpdater.test.ts" type=".ts" size="23670" lines="501" chars="23670" startLine="5098" endLine="5602" -->
```ts
import type { FieldGroup } from '../../../models/components/FieldGroup.js';
import type { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
'../../../models/components/InsuranceAppDataValue.is':
import type { ProgressItem } from '../../../models/components/ProgressItem.js';
import type { ProgressItemSegment } from '../../../models/components/ProgressItemSegment.js';
import { InsuranceApplication } from '../../../models/InsuranceApp.js';
import type { InsuranceSegment } from '../../../models/InsuranceSegment.js';
import type { InsuranceSegmentJsonObj } from '../../../models/InsuranceSegmentJsonObj.js';
import { SegmentLocator } from '../../navigation/SegmentLocator.js';
import { SegmentNavigator } from '../../navigation/SegmentNavigator.js';
import type { RequestContext } from '../../RequestContext.js';
import { progressUpdater } from '../ProgressUpdater.js';

describe("ProgressUpdater Test Cases', () => {
    const mockRequestContext = (segments: InsuranceSegmentJsonObj[]): RequestContext => {
        const insuranceApp: InsuranceApplication = new InsuranceApplication();

        insuranceApp.insuranceAppId = '";
        insuranceApp.formStructureVersion = 3;

        const progressItemCodes: Set<string> = new Set<string>();
        insuranceApp.segments = segments.map((seg) => {
            progressItemCodes.add(seg.progressItemCode);
            return { segmentJsonObj: seg } as unknown as InsuranceSegment;
        });

        const progressItemCodeIterator = progressItemCodes.values();
        const sectionNumbers = [
            ...new Set(insuranceApp.segments.map(segment) => segment.segmentJsonObj.sectionNumber)),
        ];
        insuranceApp.progress = {
            currentSection: 1,
            currentSegment: 1,
            progressItemList: sectionNumbers.map((sectionNumber) => {
                return {
                    progressItemTitle: `Progress Item ${sectionNumber}`,
                    sectionNumber,
                    segmentNumber: 1,
                    progressItemCode: progressItemCodeIterator.next().value,
                    display: true,
                } as ProgressItem;
            }],
        } as Progress;

        insuranceApp.progressJSON = JSON.stringify(insuranceApp.progress);

        return {
            corrId: '',
            insuranceApp,
        } as unknown as RequestContext;
    };

    const mockSegmentWithAttributes = (attributes: any): InsuranceSegmentJsonObj => {
        return { ...attributes } as unknown as InsuranceSegmentJsonObj;
    };

    const getNavigationTitle = (sectionNumber: number, segmentNumber: number): string => {
        return `Section ${sectionNumber} Segment ${segmentNumber}`;
    };

    const mockSegment = (
        segmentCode: string,
        sectionNumber: number,
        segmentNumber: number,
        required: boolean,
        isComplete: boolean,
        visited: boolean
    ): InsurancesegmentJsonobj =>{
        return mockSegmentWithAttributes({
            segmentCode,
            sectionNumber,
            progressItemCode: `PROGRESS-SECTION-${sectionNumber}`,
            segmentNumber,
            required,
            isComplete,
            visited,
            navigationTitle: getNavigationTitle(sectionNumber, segmentNumber),
        });
    };

    const mockSectionWithFeatures = (
        sectionNumber: number,
        numSegments: number,
        numRequiredSegments: number,
        numCompleteSegments: number,
        numVisitedSegments: number
    ): InsuranceSegmentJsonObj[] => {
        const segments: InsuranceSegmentJsonObj[] = [];
        for (let i = 0; i < numsegments; i++) {
            segments.push(
                mockSegment(
                    `SECTION-${sectionNumber}-SEG-${i + 1}`,
                    sectionNumber,
                    i+ 1.
                    i < numRequiredSegments,
                    i < numCompleteSegments,
                    i < numVisitedSegments
                )
            );
        }
        return segments;
    };

    const combineSections = (sections: InsuranceSegmentJsonObjll[]): InsuranceSegmentJsonObjl] "
        return sections.reduce((prev, curr) => prev.concat(curr), []);
    };

    const mockTraversalFromSegments = (segments: InsuranceSegmentJsonObjll): InsuranceSegmentJsonObj[) => {
        return segments.filter(seg) => seg.isComplete);
    };

    test('Check high-level metrics', async () => {
        const sectionOne = mockSectionWithFeatures(1, 2, 0, 2, 2);
        const sectionTwo = mockSectionWithFeatures(2, 3, 2, 1, 1);
        const allSegments = combineSections([sectionOne, sectionTwo]);

        const requestContext = mockRequestContext(allSegments);
        const traversalSequence = mockTraversalFromSegments(allSegments);
        requestContext.insuranceApp.traversalSequence = traversalSequence.map(
            (segment) => `(${segment.sectionNumber},${segment.segmentNumber}`
        );
        const segmentLocator: Segmentlocator = new SegmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        );
        const segmentNavigator: SegmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const newProgress = await progressUpdater.updateProgress(
            requestContext,
            traversalSequence,
            allSegments[0],
            true,
            null,
            segmentNavigator
        );

        expect(newProgress.sectionsCount).toBe(2);
        expect(newProgress.sectionsRequired).toBe(1);
        expect(newProgress.sectionsComplete).toBe(1);

        expect(newProgress.segmentsCount).toBe(5);
        expect(newProgress.segmentsRequired).toBe(2);
        expect(newProgress.segmentsComplete).toBe(3);
    });

    test('Test proper setting of progress item section, segment numbers', async () => {
        const sectionOne = mockSectionWithFeatures(1, 2, 2, 2, 2);
        const sectionTwo = mockSectionWithFeatures(2, 3, 3, 3, 3);
        const allSegments = combineSections([sectionOne, sectionTwo]);
        allSegments[allSegments.length - 1].segmentCode = 'SEGMENT-REVIEW-AND-SUBMIT-123';

        const requestContext = mockRequestContext(allSegments);

        requestContext.insuranceApp.progressJSON = JSON.stringify({
            progressItemList: [
                {},
                {
                    sectionNumber: 2,
                },
            ],
        });

        let traversalSequence = mockTraversalFromSegments(allSegments);
        traversalSequence = traversalSequence.slice(1); Il removed the first segment from the traversal sequence
        requestContext.insuranceApp.traversalSequence = traversalSequence.map(
            (segment) => `(${segment.sectionNumber},${segment.segmentNumber}`
        );
        const segmentLocator: Segmentlocator = new SegmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        );
        const segmentNavigator: SegmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const newProgress = await progressUpdater.updateProgress(
            requestContext,
            traversalSequence,
            allSegments[0],
            true,
            null,
            segmentNavigator
        );

        expect(newProgress.progressItemList[0].sectionNumber).toBe(1);
        expect(newProgress.progressItemList[0].segmentNumber).toBe(2);
        expect(newProgress.progressItemList[1].sectionNumber).toBe(2);
        expect(newProgress.progressItemList[1].segmentNumber).toBe(1);
    });

    test('Set insurance app complete', async () => {
        const sectionOne = mockSectionWithFeatures(1, 2, 2, 2, 2);
        const sectionTwo = mockSectionWithFeatures(2, 3, 3, 3, 3);
        const allSegments = combineSections([sectionOne, sectionTwo]);
        allSegments[allSegments.length - 1].segmentCode = 'SEGMENT-REVIEW-AND-SUBMIT-123';

        const requestContext = mockRequestContext(allSegments);
        const traversalSequence = mockTraversalFromSegments(allSegments);
        requestContext.insuranceApp.traversalSequence = traversalSequence.map(
            (segment) => `(${segment.sectionNumber},${segment.segmentNumber}`
        );
        const segmentLocator: SegmentLocator = new SegmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        );
        const segmentNavigator: SegmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        await progressUpdater.updateProgress(
            requestContext,
            traversalSequence,
            allSegments[0],
            true,
            null,
            segmentNavigator
        );

        expect(requestContext.insuranceApp.complete).toBe(true);
    });

    test('The setup of progress item segments for Consumer', async () => {
        const sectionOne = mockSectionWithFeatures(1, 2, 2, 2, 2);
        const sectionTwo = mockSectionWithFeatures(2, 3, 3, 3, 3);
        const allSegments = combineSections([sectionOne, sectionTwo]);
        allSegments[allSegments.length - 1].segmentCode = 'SEGMENT-REVIEW-AND-SUBMIT-123';
        allSegments[allSegments.length - 1].isComplete = false;

        const requestContext = mockRequestContext(allSegments);
        const traversalSequence = allSegments;
        const indexOfLastSegment: number = allSegments.length - 1;
        requestContext.insuranceApp.traversalSequence = traversalSequence.map(
            (segment) => `(${segment.sectionNumber},${segment.segmentNumber}`
        );
        const segmentLocator: SegmentLocator = new SegmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        );
        const segmentNavigator: SegmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const newProgress: Progress = await progressUpdater.updateProgress(
            requestContext,
            traversalSequence,
            allSegments[indexOfLastSegment],
            true,
            new Map<string, InsuranceAppDataValue>(),
            segmentNavigator
        );

        expect(newProgress.progressItemList.length).toBe(2);
        expect(newProgress.progressItemList[0].segments.length).toBe(sectionOne.length);
        expect(newProgress.progressItemList[1].segments.length).toBe(sectionTwo.length);

        expect(newProgress.progressItemList[0].segments[0].segmentNumber).toBe(1);
expect(newProgress.progressItemList[0].segments[0].navigationTitle).toBe(getNavigationTitle(1,]));
        expect(newProgress.progressItemList[0].segments[0].isComplete).toBe(true);
        expect(newProgress.progressItemList[0].segments[0].active).toBe(false);

        expect(newProgress.progressItemList[0].segments[1].segmentNumber).toBe(2);
expect(newProgress.progressItemList[0].segments[1].navigationTitle).toBe(getNavigationTitle(1,]));
        expect(newProgress.progressItemList[0].segments[1].isComplete).toBe(true);
        expect(newProgress.progressItemList[0].segments[1].active).toBe(false);

        expect(newProgress.progressItemList[1].segments[0] .segmentNumber).toBe(1);
expect(newProgress.progressItemList[1].segments[0].navigationTitle).toBe(getNavigationTitle(2,]));
        expect(newProgress.progressItemList[1].segments[0] .isComplete).toBe(true);
        expect(newProgress.progressItemList[1].segments[0].active).toBe(false);

        expect(newProgress.progressItemList[1].segments[1].segmentNumber).toBe(2);
expect(newProgress.progressItemList[1].segments[1].navigationTitle).toBe(getNavigationTitle(2,]));
        expect(newProgress.progressItemList[1].segments[1].isComplete).toBe(true);
        expect(newProgress.progressItemList[1].segments[1].active).toBe(false);

        expect(newProgress.progressItemList[1].segments[2].segmentNumber).toBe(3);
expect(newProgress.progressItemList[1].segments[2].navigationTitle).toBe(getNavigationTitle(2, 3));
        expect(newProgress.progressItemList[1].segments[2].isComplete).toBe(false);
        expect(newProgress.progressItemList[1].segments[2].active).toBe(true);
    });

    test('The setup of progress item segments for Insurance Officer', async () => {
        const sectionOne = mockSectionWithFeatures(1, 2, 2, 2, 2);
        const sectionTwo = mockSectionWithFeatures(2, 3, 3, 3, 3);
        const allSegments = combineSections([sectionOne, sectionTwo]);
        allSegments[allSegments.length - 1].segmentCode = 'SEGMENT-REVIEW-AND-SUBMIT-123';
        allSegments[allSegments.length - 1].isComplete = false;

        const requestContext = mockRequestContext(allSegments);
        const traversalSequence = allSegments;
        const indexOfLastSegment: number = allSegments.length - 1;
        requestContext.insuranceApp.traversalSequence = traversalSequence.map(
            (segment) => `(${segment.sectionNumber},${segment.segmentNumber}`
        );
        const segmentLocator: SegmentLocator = new SegmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        );
        const segmentNavigator: SegmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const newProgress: Progress = await progressUpdater.updateProgress(
            requestContext,
            traversalSequence,
            allSegments[indexOfLastSegment],
            false,
            null,
            segmentNavigator
        );

        expect(newProgress.progressItemList.length).toBe(2);
        expect(newProgress.progressItemList[0].segments.length).toBe(sectionOne.length);
        expect(newProgress.progressItemList[1].segments.length).toBe(sectionTwo.length);
        for (let i = 0; i < newProgress.progressItemList.length - 1; i++) {
            const progressItem: ProgressItem = newProgress.progressItemList[i];
            for (let j = 0; j < progressItem.segments.length - 1; j++) {
                const progressItemSegment: ProgressItemSegment = progressItem.segments[j];
                const isComplete: boolean =
                    i + 1 !== newProgress.progressItemList.length || j + 1 I==progressItem.segments.length;
                const active: boolean =
                    i + 1 === newProgress.progressItemList.length && j + 1 ===progressItem.segments.length;
                expect(progressItemSegment.segmentNumber).toBe(j + 1);
                expect(progressItemSegment.navigationTitle).toBe(
                    getNavigationTitle(progressItem.sectionNumber, progressItemSegment.segmentNumber)
                );
                expect(progressItemSegment.isComplete).toBe(isComplete);
                expect(progressItemSegment.active).toBe(active);
            }
        }
    });

    test('The setup of progress item segments containing future segments as well', async () => {
        const sectionOne = mockSectionWithFeatures(1, 2, 2, 2, 2);
        const sectionTwo = mockSectionWithFeatures(2, 3, 3, 3, 3);
        const allSegments = combineSections([sectionOne, sectionTwo]);

        const requestContext = mockRequestContext(allSegments);
        const traversalSequence = allSegments.filter(
            (segment) => segment.sectionNumber === 1 || segment.segmentNumber < 2
        );
        const indexOfLastSegment: number = traversalSequence.length - 1;
        requestContext.insuranceApp.traversalSequence = traversalSequence.map(
            (segment) => `(${segment.sectionNumber},${segment.segmentNumber}`
        );
        const segmentLocator: Segmentlocator = new SegmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        );
        const segmentNavigator: SegmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const newProgress: Progress = await progressUpdater.updateProgress(
            requestContext,
            traversalSequence,
            traversalSequence[indexOfLastSegment],
            true,
            null,
            segmentNavigator
        );

        expect(newProgress.progressItemList.length).toBe(2);
        expect(newProgress.progressItemList[0].segments.length).toBe(sectionOne.length);
        expect(newProgress.progressItemList[1].segments.length).toBe(sectionTwo.length);

        // current segment
        expect(newProgress.progressItemList[1].segments[0] .active).toBeTruthy();
        expect(newProgress.progressItemList[1].segments[0].isComplete).toBeTruthy();
        expect(newProgress.progressItemList[1].segments[0].segmentNumber).toBe(1);

        // future segment
        expect(newProgress.progressItemList[1].segments[1].active).toBeFalsy();
        expect(newProgress.progressItemList[1].segments[1].isComplete).toBeFalsy();
        expect(newProgress.progressItemList[1].segments[1].segmentNumber).toBe(2);

        // future segment
        expect(newProgress.progressItemList[1].segments[2].active).toBeFalsy();
        expect(newProgress.progressItemList[1].segments[2].isComplete).toBeFalsy();
        expect(newProgress.progressItemList[1].segments[2].segmentNumber).toBe(3);
    });

    test('The setup of progress item segments Navigation Title default behavior', async () => {
        const allSegments = mockSectionWithFeatures(1, 5, 5, 4, 5);
        // given all available options, should use navigationTitle
        allSegments[0].navigationTitle = 'Navigation Title 1';
        allSegments[0].segmentTitle = 'Segment Title 1';
        allSegments[0].fieldGroups = [{ groupTitle: 'Group Title 1', hidden: false } as FieldGroupl;

        // given all but navigationTitle, should use segmentTitle
        allSegments[1].navigationTitle = '";
        allSegments[1].segmentTitle = 'Segment Title 2';
        allSegments[1].fieldGroups = [{ groupTitle: 'Group Title 2', hidden: false } as FieldGroupl;

        // no navigationTitle or segmentTitle, should use group title
        allSegments[2].navigationTitle = '";
        allSegments[2].segmentTitle = *';
        allSegments[2].fieldGroups = [{ groupTitle: 'Group Title 3', hidden: false } as FieldGroupl;

        // no options, should use default text
        allSegments[3].navigationTitle = '";
        allSegments[3].segmentTitle = *';
        allSegments[3].fieldGroups = [{ groupTitle: '', hidden: false } as FieldGroup];

        // no options and groups undefined, should use default text
        allSegments[4].navigationTitle = '";
        allSegments[4].segmentTitle = *';
        allSegments[4].fieldGroups = undefined;

        const requestContext: RequestContext = mockRequestContext(allSegments);
        const traversalSequence: InsuranceSegmentJsonObj[] = allSegments;
        const indexOfLastSegment: number = allSegments.length - 1;
        requestContext.insuranceApp.traversalSequence = traversalSequence.map(
            (segment) => `(${segment.sectionNumber},${segment.segmentNumber}`
        );
        const segmentLocator: SegmentLocator = new SegmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        );
        const segmentNavigator: SegmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const newProgress: Progress = await progressUpdater.updateProgress(
            requestContext,
            traversalSequence,
            allSegments[indexOfLastSegment],
            false,
            null,
            segmentNavigator
        );

        expect(newProgress.progressItemList.length).toBe(1);
        expect(newProgress.progressItemList[0].segments.length).toBe(5);
        expect(newProgress.progressItemList[0].segments[0].navigationTitle).toBe('Navigation Title 1');
        expect(newProgress.progressItemList[0].segments[1].navigationTitle).toBe('Segment Title]`);
        expect(newProgress.progressItemList[0].segments[2].navigationTitle).toBe('Group Title 3');
        expect(newProgress.progressItemList[0].segments[3].navigationTitle).toBe(
            `${newProgress.progressItemList[0].progressItemTitle} ${newProgress.progressItemList[0].segments[3].segmentNumber}`
        );
        expect(newProgress.progressItemList[0].segments[4].navigationTitle).toBe(
            `${newProgress.progressItemList[0].progressItemTitle} ${newProgress.progressItemList[0].segments[4].segmentNumber}`
        );
    });

    test("That ProgressItemSegments aren't added due to invalid formStructureVersion", async () "
        const sectionOne = mockSectionWithFeatures(1, 2, 2, 2, 2);
        const sectionTwo = mockSectionWithFeatures(2, 3, 3, 3, 3);
        const allSegments = combineSections([sectionOne, sectionTwo]);
        allSegments[allSegments.length - 1].segmentCode = 'SEGMENT-REVIEW-AND-SUBMIT-123';
        allSegments[allSegments.length - 1].isComplete = false;

        const requestContext = mockRequestContext(allSegments);
        requestContext.insuranceApp.formStructureVersion = 2;
        const traversalSequence = allSegments;
        requestContext.insuranceApp.traversalSequence = traversalSequence.map(
            (segment) => `(${segment.sectionNumber},${segment.segmentNumber}`
        );
        const segmentLocator: Segmentlocator = new SegmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        );
        const segmentNavigator: SegmentNavigator = new SegmentNavigator(requestContext, segmentLocator);
        const indexOfLastSegment: number = allSegments.length - 1;

        const newProgress: Progress = await progressUpdater.updateProgress(
            requestContext,
            traversalSequence,
            allSegments[indexOfLastSegment],
            false,
            null,
            segmentNavigator
        );

        expect(newProgress.progressItemList.length).toBe(2);
        newProgress.progressItemList.forEach((progressItem) => {
            // eslint-disable-next-line no-prototype-builtins
            expect(progressItem.hasOwnProperty('segments')).toBe(false);
        });
    });

    test('Test redirect segment is filtered out of progress item list', async () => {
        const sectionOne = mockSectionWithFeatures(1, 5, 5, 1, 1);
        const allSegments = combineSections([sectionOne]);
        allSegments[allSegments.length - 3].isRedirect = true;
        const requestContext = mockRequestContext(allSegments);
        const traversalSequence = mockTraversalFromSegments(allSegments);
        requestContext.insuranceApp.traversalSequence = traversalSequence.map(
            (segment) => `(${segment.sectionNumber},${segment.segmentNumber}`
        );
        const segmentLocator: Segmentlocator = new SegmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        );
        const segmentNavigator: SegmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const newProgress = await progressUpdater.updateProgress(
            requestContext,
            traversalSequence,
            al1Segments[1],
            true,
            null,
            segmentNavigator
        );

        expect(newProgress.progressItemList[0].segments.length).toBe(4);
        expect(newProgress.progressItemList[0].segments[0].segmentNumber).toBe(1);
        expect(newProgress.progressItemList[0].segments[1].segmentNumber).toBe(2);
        expect(newProgress.progressItemList[0].segments[2].segmentNumber).toBe(4);
        expect(newProgress.progressItemList[0].segments[3].segmentNumber).toBe(5);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 27. `InsuranceApp/src/utils/progress/CustomProgressRule.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/progress/CustomProgressRule.ts" type=".ts" size="637" lines="16" chars="637" startLine="5608" endLine="5627" -->
```ts
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { Rule } from '../../models/components/ProgressTo.js';
import type { RequestContext } from '../RequestContext.js';
import type { CustomProgressRuleResult } from './CustomProgressRuleResult.js';

export interface CustomProgressRule {
    readonly associatedRulekey: string;
    evaluate:(
        requestContext: RequestContext,
        dataFieldsMap: Map<string, InsuranceAppDataValue>,
        targetDataValue: InsuranceAppDataValue,
        rule: Rule,
        destination: string
    ) => Promise<CustomProgressRuleResult>;
}

```
<!-- CODESCAN_FILE_END -->

---

### 28. `InsuranceApp/src/utils/progress/CustomProgressRuleRegistry.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/progress/CustomProgressRuleRegistry.ts" type=".ts" size="884" lines="25" chars="884" startLine="5633" endLine="5661" -->
```ts
import type { CustomProgressRule } from './CustomProgressRule.js';
import { CoveragelimitProgressRule } from './custom-rules/CoveragelimitProgressRule.js';
import { StoliQuestionsProgressRule } from './custom-rules/StoliquestionsProgressRule.js';

class CustomProgressRuleRegistry {
    private readonly registry: CustomProgressRule[];

    constructor() {
        this.registry = [new CoverageLimitProgressRule(), new StoliQuestionsProgressRule()]:
    }

    public getRegistry = (): Map<string, CustomProgressRule> => {
        const map = new Map<string, CustomProgressRule>();

        this.registry.forEach(handler: CCustomProgressRule) => {
            map.set(handler.associatedRulekey, handler);
        });

        return map;
    };
}

const registryInstance = new CustomProgressRuleRegistry();
export const customProgressHandlerRegistry = registryInstance.getRegistry();

```
<!-- CODESCAN_FILE_END -->

---

### 29. `InsuranceApp/src/utils/progress/CustomProgressRuleResult.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/progress/CustomProgressRuleResult.ts" type=".ts" size="1823" lines="53" chars="1823" startLine="5667" endLine="5723" -->
```ts
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { Rule } from '../../models/components/ProgressTo.js';
import { SimpleMap } from '../SimpleMap.js';
import type { CustomProgressRule } from './CustomProgressRule.js';

export const createCustomProgressRulekey = (customProgressRule: CustomProgressRule, rule: Rule): string => {
    const className = customProgressRule.constructor.name;
    const rulekey = `${rule.field},${rule.value}`;
    return `${className},${rulekey}`;
};

export class CustomProgressRuleResult {
    public resultkey: string;

    public associatedDataValues: Map<string, string>;

    public matched: boolean;

    constructor(
        customProgressRule: CustomProgressRule,
        rule: Rule,
        matched: boolean,
        associatedDataFields: string[],
        dfMap: Map<string, InsuranceAppDataValue>
    ) {
        const dataFieldsMap = new SimpleMap(dfMap);

        this.resultkey = createCustomProgressRulekey(customProgressRule, rule);
        this.matched = matched;

        const associatedDataValues = new Map<string, string>();

        if (rule.field) {
            associatedDataFields.push(rule.field);
        }

        for (let i = 0; i < associatedDataFields.length; i++) {
            const key = associatedDataFields[i];
            if (key !== null && key !== undefined) {
                if ( !dataFieldsMap.has(key) || !dataFieldsMap.find(key)) {
                    associatedDataValues.set(key, '");
                } else {
                    const targetDataValue = dataFieldsMap.find(key);

                    associatedDataValues.set(key, targetDataValue.value ? targetDataValue.value:");
                }
            }
        }

        this.associatedDataValues = associatedDataValues;
    }
}

```
<!-- CODESCAN_FILE_END -->

---

### 30. `InsuranceApp/src/utils/progress/ProgressRuleEvaluator.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/progress/ProgressRuleEvaluator.ts" type=".ts" size="6578" lines="173" chars="6578" startLine="5729" endLine="5905" -->
   e=".ts" size="6578" lines="173" chars="6578" startLine="5729" endline="5905" -->
   ts
import {{ logger } from 'cmfg-dlx-common';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { Rule } from '../../models/components/ProgressTo.js';
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
import { asyncSome } from '../AsyncUtils.js';
import type { RequestContext } from '../RequestContext.js';
import {{ SimpleMap } from '../SimpleMap.js';
import type { CustomProgressRule } from './CustomProgressRule.js';
import type { CustomProgressRuleResult } from './CustomProgressRuleResult.js';
import {{ createcustomProgressRulekey } from './CustomProgressRuleResult.js';

export class ProgressRuleEvaluator {
    private customRuleRegistry: SimpleMap<CustomProgressRule>;

    private ruleResults: SimpleMap<CustomProgressRuleResult>;

    private executedRules: Set<CustomProgressRuleResult>;

    constructor(registry: Map<string, CustomProgressRule>, ruleResults: Map<string, CustomProgressRuleResult>) {
        this.customRuleRegistry = new SimpleMap(registry);

        const rResults = ruleResults || new Map<string, CustomProgressRuleResult>();
        this.ruleResults = new SimpleMap<CustomProgressRuleResult>(rResults);

        this.executedRules = new Set();
    }

    public evaluateRules = async (
        requestContext: RequestContext,
        segment: InsuranceSegmentJsonObj,
        dataFieldsMap: SimpleMap<InsuranceAppDataValue>,
        isFutureSearch: boolean
    ): Promise<string> => {
        if (!segment.progressTo) {
            return null;
        }

        for (let i = 0; i < segment.progressTo.length; i++) {
            const progressTo = segment.progressTo[i];
            if (progressTo.destination) {
                if ( !progressTo.rules) {
                    // if no rules, just go to destination
                    return progressTo.destination;
                }

                // eslint-disable-next-line no-await-in-loop
                const allRulesSatisfied = I(await asyncSome(
                    progressTo.rules,
                    async (rule) =>
                         I(await this.evaluateRule(
                            rule,
                            progressTo.destination,
                            requestContext,
                            dataFieldsMap,
                            isFutureSearch
                        ])
                ));

                if (allRulesSatisfied) {
                    logger.info('ProgressRuleEvaluator => Progress rule matched.', {
                        corrId: requestContext.corrId,
                        currentSegment: segment.segmentCode,
                        destination: progressTo.destination,
                        progressTo,
                    });
                    return progressTo.destination;
                }
            }
        }

        return null;
    };

    public evaluateRule = async (
        rule: Rule,
        destination: string,
        requestContext: RequestContext,
        dataFieldsMap: SimpleMap<InsuranceAppDataValue>,
        isFutureSearch: boolean
    ): Promise<boolean> => {
        if (rule === null || rule === undefined || rule.field === null || rule.field ===undefined) {
            return false;
        }

        const targetDataValue = dataFieldsMap.find(rule.field);

        if (!targetDatavalue) {
            // data field value is not set in insurance app, so rule fails
            return false;
        }

        if (rule.evaluate && lisFuturesSearch) {
            // ... a custom rule is specified

            const customRule = this.customRuleRegistry.find(rule.evaluate);

            if ( !customRule) {
                logger.error('ERROR - Custom progress rule has no implemented handler.', {
                    requestContext,
                    rule,
                    destination,
                });
                return false;
            }

            const rulekey: string = createCustomProgressRulekey(customRule, rule);
            const cachedRuleResult: CustomProgressRuleResult = this.ruleResults.find(rulekey);

            if (cachedRuleResult & this.executedRules.has(cachedRuleResult)) {
                // rule was already checked ... skip re-processing
                return cachedRuleResult.matched;
            }

            if(
                cachedRuleResult &&
                Ithis.checkIfRerunRequired(requestContext.corrId, cachedRuleResult, dataFieldsMap)
            ) {
                // if replaying the traversal path, skip re-processing the custom rule
                // if the result can be retrieved from cache
                return cachedRuleResult.matched;
            }

            const result: CustomProgressRuleResult = await customRule.evaluate(
                requestContext,
                dataFieldsMap,
                targetDataValue,
                rule,
                destination
            );
            this.ruleResults.set(result.resultkey, result);
            this.executedRules.add(result);

            return result.matched;
        }

        // do a simple match check of the data field value against the rule's desired value
        return targetDataValue.value === rule.value || (rule.value === 'ANY_VALUE' &&!!targetDataValue.value);
    };

    private checkIfRerunRequired = (
        corrId: string,
        previousResult: CustomProgressRuleResult,
        dataFieldsMap: SimpleMap<InsuranceAppDataValue>
    ): boolean => {
        if ( !previousResult.associatedDataValues || previousResult.associatedDataValues.size)
            return true;
        }

        const entries: [string, string][] =Array.from(previousResult.associatedDataValues.entries());
        for (let i = 0; i < entries.length; i++) t
            const fieldCode = entries[il[0];

            if ( !dataFieldsMap.has(fieldCode) || !dataFieldsMap.find(fieldCode)) {
                logger.warn('WARN - Datafield has been removed from the data values collection.',{
                    corrId,
                    fieldCode,
                });
                return true;
            }

            const previousValue = entries[i][1];

            if (previousValue !== dataFieldsMap.find(fieldCode).value) {
                logger.info('Datafield has been updated. Re-running rule.', { corrId, fieldCode, previousResult });
                return true; // relevant data fields have been updated ... re-run rule
            }
        }

        return false;
    };
}

```
<!-- CODESCAN_FILE_END -->

---

### 31. `InsuranceApp/src/utils/progress/ProgressUpdater.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/progress/ProgressUpdater.ts" type=".ts" size="17983" lines="390" chars="17983" startLine="5911" endLine="6304" -->
```ts
/* eslint-disable class-methods-use-this */
/* eslint-disable no-param-reassign */
import { jsonUtil, logger } from 'cmfg-dlx-common';
import moment from 'moment';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
limport { progress } from '../../models/components/Progress.is':               ` `         `
import type { ProgressItem } from '../../models/components/ProgressItem.js';
import { ProgressItemSegment } from '../../models/components/ProgressItemSegment.js';
import type { InsuranceApplication } from '../../models/InsuranceApp.js';
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
import { InsuranceAppUtils, insuranceAppUtils } from '../InsuranceAppUtils.js';
import { SegmentNavigator } from '../navigation/SegmentNavigator.js';
import type { RequestContext } from '../RequestContext.js';
import { SimpleMap } from '../SimpleMap.js';
import { SegmentLocator } from '../navigation/SegmentLocator.js';

class ProgressUpdater {
    public async updateProgressOnStart(
        requestContext: RequestContext,
        insuranceApp: InsuranceApplication,
        dataFieldsMap: Map<string, InsuranceAppDataValue>
    ): Promise<void> {
        const segs = insuranceApp.segments.map((s) => s.segmentJsonObj);
        const firstSegment = segs[0];

        const { sectionNumber: sec, segmentNumber: seg } = firstSegment;

        insuranceApp.traversalSequence = [`(${sec},${seg})`];
        const segmentLocator = new SegmentLocator(insuranceApp, dataFieldsMap);
        const segmentNavigator = new SegmentNavigator(requestContext, segmentLocator);

        const currProgress = await this.updateProgress(
            requestContext,
            [],
            firstSegment,
            true,
            dataFieldsMap,
            segmentNavigator
        );

        insuranceApp.sectionsCount = currProgress.sectionsCount;
        insuranceApp.sectionsComplete = currProgress.sectionsComplete;
        insuranceApp.sectionsRequired = currProgress.sectionsRequired;
        insuranceApp.segmentsCount = currProgress.segmentsCount;
        insuranceApp.segmentsComplete = currProgress.segmentsComplete;
        insuranceApp.segmentsRequired = currProgress.segmentsRequired;
        insuranceApp.progress = currProgress;
        insuranceApp.progressJSON = jsonUtil.asJsonString(currProgress);
    }

    public async updateProgress(
        requestContext: RequestContext,
        traversalSequence: InsuranceSegmentJsonObj[],
        nextSegment: InsuranceSegmentJsonObj,
        isConsumer: boolean,
        dataFieldsMap: Map<string, InsuranceAppDataValue>,
        segmentNavigator: SegmentNavigator
    ): Promise<Progress> {
        const { corrId } = requestContext;
        const { insuranceApp } = requestContext;
        const segments: InsuranceSegmentJsonObjl] = insuranceApp.segments
            .filter(seg) => seg.segmentJsonobj)
            .map(seg) => seg.segmentJsonobj);

        insuranceApp.traversalsequence = traversalsequence.map(seg) => `(${seg.sectionNumber},${seg.segmentNumber})`);
        this.checkIfInsuranceAppComplete(requestContext, traversalSequence, segments);

        const prevProgress = this.inflatePreviousProgress(corrId, insuranceApp);

        // build a new progress component
        const newProgress = new Progress();

        if (prevProgress.sectionsCount) {
            newProgress.sectionsCount = prevProgress.sectionsCount;
        } else {
            newProgress.sectionsCount = new Set<number>(segments.map((segment) => segment.sectionNumber).size;
        }

        if (prevProgress.sectionsRequired) {
            newProgress.sectionsRequired = prevProgress.sectionsRequired;
        } else {
            newProgress.sectionsRequired = new Set<number>(
                segments.filter(segment) => segment.required).map((segment) => segment.sectionNumber)
            ).size;
        }

        // NOTE: this approach of deeming a section COMPLETE if sectionNumber < last traversal section number will need to
        // be amended in the event we start dealing with segments with circular dependencies (seg #5 affects seg #3, etc.)
        const lastSectionInTraversal: number =
            traversalSequence && traversalSequence.length > 0
                ? traversalSequence[traversalSequence.length - 1].sectionNumber
                ; ];
        newProgress.sectionsComplete = lastSectionInTraversal - 1;

        newProgress.segmentsCount = segments.length;

        if (prevProgress.segmentsRequired) {
            newProgress.segmentsRequired = prevProgress.segmentsRequired;
        } else {
            newProgress.segmentsRequired = segments.filter((segment) => segment.required).length;
        }

        newProgress.segmentsComplete = segments.filter((segment) => segment.isComplete &&segment.visited).length;

        if (isconsumer) {
            newProgress.currentSection = nextSegment.sectionNumber;
            newProgress.currentSegment = nextSegment.segmentNumber;
            newProgress.currentSegmentCode = nextSegment.segmentCode;
            newProgress.currentProgItemCode = nextSegment.progressItemCode;
        } else {
            newProgress.readOnlyCurrentSection = nextSegment.sectionNumber;
            newProgress.readOnlyCurrentSegment = nextSegment.segmentNumber;
            newProgress.readOnlyCurrentSegmentCode = nextSegment.segmentCode;
            newProgress.readOnlyCurrentProgItemCode = nextSegment.progressItemCode;
        }

        await this.updateProgressItemList(
            insuranceApp,
            prevProgress,
            newProgress,
            segments,
            dataFieldsMap,
            traversalSequence,
            lastSectionInTraversal,
            segmentNavigator
        );

        return newProgress;
    }

    private checkIfInsuranceAppComplete = (
        requestContext: RequestContext,
        traversalSequence: InsuranceSegmentJsonObj[],
        _allSegments: InsuranceSegmentJsonObj[]
    ): void => {
        if (!traversalSequence || traversalSequence.length === 0) {
            return;
        }

        const lastsegmentInTraversal =- traversalsequence[traversalsequence.length - 1];

        if (insuranceAppUtils.isReviewSegment(lastSegmentInTraversal.segmentCode)) {
            logger.info('Setting insurance application state to COMPLETE', {
                correlationId: requestContext.corrId,
                insuranceAppId: requestContext.insuranceApp.insuranceAppId,
            });
            requestContext.insuranceApp.complete = true;
        }
    };

    private async updateProgressItemList(
        insuranceApp: InsuranceApplication,
        prevProgress: Progress,
        newProgress: Progress,
        allSegments: InsuranceSegmentJsonObjl],
        dataFieldsMap: Map<string, InsuranceAppDataValue>,
        traversalSequence: InsuranceSegmentJsonObj[],
        lastSectionInTraversal: number,
        segmentNavigator: SegmentNavigator
    ): Promise<void> {
        if (!prevProgress.progressItemList) {
            // an error occurred unpacking the cached Progress object
            return;
        }

        newProgress.progressItemList =JSON.parse(JSON.stringify(prevProgress.progressItemList);

        // only set progress items as "complete" IF:
        // 1. The current section is greater than the progress item's section number
        // 2. AND the associated section for the progress item has at least one segment that has
        //    been visited and completed
        const progressItemsVisited = new Set<string>(
            allSegments
                .filter((segment) => segment.isComplete === true && segment.visited === true)
                .map(seg) => seg.progressItemcode)
        );

        const firstSegmentsInSections = this.getFirstVisitedSegmentInSection(traversalSequence);

        const currentSectionNumber: number =
            newProgress.currentSection > 0 ? newProgress.currentSection : newProgress.readOnlyCurrentSection;
        const currentSegmentNumber: number =
            newProgress.currentSegment > 0 ? newProgress.currentSegment : newProgress.readOnlyCurrentSegment;
        const currentProgressItemCode: string = newProgress.currentProgItemCode
            ? newProgress.currentProgItemCode
            : newProgress.readOnlyCurrentProgItemCode:

        for (let idx = 0; idx < newProgress.progressItemList.length; idx++) {
            const progItem: ProgressItem = newProgress.progressItemList[idx];
            const sectionNumber = progItem.sectionNumber ? progItem.sectionNumber : idx + 1;

            if (firstSegmentsInSections.has(`${sectionNumber}`)) {
                const firstSegmentRef = firstSegmentsInSections.get(`${sectionNumber}`);.               progItem.sectionNumber = firstSegmentRef.sectionNumber ?IfirstSegmentRef.sectionNumber : idx + 1:       "
                progItem.sectionNumber = firstSegmentRef.sectionNumber ?firstSegmentRef.sectionNumber : idx + 1;
                progItem.segmentNumber = firstSegmentRef.segmentNumber;
            }

            const isActiveProgItem = progItem.progressItemCode === currentProgressItemCode;

            progItem.active = isActiveProgItem;

            if (isActiveProgItem) {
                progItem.display = true;
            }

            if (isActiveProgItem & (undefined === progItem.startTimestamp || progItem.startTimestamp === null) {
                progItem.startTimestamp = moment(new Date().format('YY-MM-DDTH:mm:ss.SSZ');
            }

            progItem.isComplete =
                progItem.sectionNumber < lastSectionInTraversal &&progressItemsVisited.has(progItem.progressItemCode):

            if (progItem.isComplete && progItem.completeTimestamp == null &&progItem.startTimestamp != null) {
                progItem.completeTimestamp = moment(new Date().format('YY-MM-DDTHH:mm:ss.SSSZ');
            }

            if (this.canHaveProgressItemSegments(insuranceApp.formStructureVersion)) {
                progItem.segments = this.getProgressItemSegmentsFromInsuranceSegmentJsonObjs(
                    traversalSequence,
                    sectionNumber,
                    currentSectionNumber,
                    currentSegmentNumber,
                    progItem.progressItemTitle
                );

                if (sectionNumber =-- currentSectionNumber) {
                    const simpleDataFieldsMap = dataFieldsMap
                        ? new SimpleMap<InsuranceAppDataValue>(dataFieldsMap)
                        : new SimpleMap<InsuranceAppDataValue>(new Map<string, InsuranceAppDatavalue>());
                    const futureSegments: InsuranceSegmentJsonObj[] =
                        // eslint-disable-next-line no-await-in-loop
                        await segmentNavigator.getFutureSegmentsFromCurrentDataAsync(simpleDataFieldsMap);
                    // eslint-disable-next-line no-param-reassign,  no-return-assign
                    futuresegments.forEach(segment) => (segment.isComplete = false); // just in case, force future segments to be considered incomplete
                    const futureProgressItemSegments: ProgressItemSegment[] =
                        this.getProgressItemSegmentsFromInsuranceSegmentJsonObjs(
                            futureSegments,
                            sectionNumber,
                            currentSectionNumber,
                            currentSegmentNumber,
                            progItem.progressItemTitle
                        ];
                    progItem.segments.push(...futureProgressItemSegments);
                }
            else {
                delete progItem.segments;
            }
        }

        InsuranceAppUtils.runDisplayRulesOnProgressItems(newProgress.progressItemList, dataFieldsMap);

        const lastSegmentCode =
            allSegments && allSegments.length > 0 ? allSegments[allSegments.length -1].segmentCode : '';

        // loop through the progress items and determine segments completed (visited)
        for (let i = 0; i < newProgress.progressItemList.length; i++) {
            const progItem = newProgress.progressItemList[i];
            progItem.progressSegmentCount = O;
            progItem.progressSegmentsComplete = O;
            for (let j = 0; j < insuranceApp.segments.length; j++) {
                const segment = insuranceApp.segments[j];
                if(
                    progItem.progressItemcode === segment.progressItemcode &&
                    segment.segmentCode !== 'SEGMENT-INTERNAL'
                ) {
                    // don't include internal segment in counts for progress items
                    progItem.progressSegmentCount++;
                    // if segment has been "visited", call it complete (from perspective of progress item)
                    const segmentVisited = segment.segmentJsonObj ?segment.segmentJsonObj.visited : segment.visited;
                    const segmentIsComplete = segment.segmentJsonObj
                        ? segment.segmentJsonObj.isComplete
                        : segment.completed;
                    if (segmentVisited && segmentIsComplete && segment.segmentCode !=-lastSegmentCode) {
                        // don't count review segment in completed segments count
                        progItem.progressSegmentsComplete++;
                    }
                }
            }
        }
    }

    /**
     * Retrieves an array of 'ProgressItemSegment' built from the info passed in
     * @param insuranceSegmentJsonObjs - segments to extract `ProgressItemSegment`s from
     * @param currentSection - The section to use to determine which segments to grab
     * @param activeSectionNumber  - The section that the user is actively on
     * @param activeSegmentNumber - The segment that the user is actively on
     * @param progressItemTitle - The title of the progress item to be used as a default
     * @returns - An array of 'ProgressItemSegment's
     */
    private getProgressItemSegmentsFromInsuranceSegmentJsonObjs(
        insuranceSegmentJsonObjs: InsuranceSegmentJsonObj[],
        currentSection: number,
        activeSectionNumber: number,
        activeSegmentNumber: number,
        progressItemTitle: string
    ): ProgressItemSegment[] {
        return insuranceSegmentJsonObjs
            ?.filter((segment) => segment.sectionNumber === currentsection && !segment.isRedirect)
            .map((segment) => {
                let navigationTitle: string = this.getNavigationTitleFromSegment(segment);
                if ( !navigationTitle)({
                    navigationTitle = `${progressItemTitle} ${segment.segmentNumber}`;
                }

                return new ProgressItemSegment({
                    segmentNumber: segment.segmentNumber,
                    navigationTitle,
                    isComplete: segment.isComplete,
                    active:
                        segment.segmentNumber === activeSegmentNumber && segment.sectionNumber --= activeSectionNumber,
                });
            });
    }

    /**
     * Determines, based on the structureVersion, whether we want to set and send this in our response
     * @param structureVersion - The structureVersion of the template being used
     * @returns `true` if the structureVersion is valid for the feature
     */
    private canHaveProgressItemSegments(structureVersion: number): boolean {
        return IstructureVersion ? false : structureVersion >= 3;
    }

    private getFirstVisitedSegmentInSection = (
        traversalsequence: InsurancesegmentJsonobj]
    ): Map<string, { sectionNumber: number; segmentNumber: number }> => {
        const map = new Map();

        for (let i = 0; i < traversalSequence.length; i++) {
            const segment = traversalSequence[i];
            if (segment.sectionNumber && segment.segmentNumber) {
                const key = `${segment.sectionNumber}`;

                if ( !map.has(key) || segment.segmentNumber < map.get(key).segmentNumber) {
                    map.set(key, { sectionNumber: segment.sectionNumber, segmentNumber: segment.segmentNumber );
                }
            }
        }

        return map;
    };

    private inflatePreviousProgress = (corrId: string, insuranceApp: InsuranceApplication): Progress => {
        let prevProgress;
        try {
            prevProgress = JSON.parse(insuranceApp.progressJSON);
            // make sure progress items have section numbers (they don't in old forms/templates)
            for (let idx = 0; idx < (prevProgress.progressItemList?.length ?? 0): idx++) {
                const progItem = prevProgress.progressItemList[idx];
                if (progItem.sectionNumber == null) {
                    progItem.sectionNumber = idx + 1;
                }
            }
        } catch (err) {
            logger.exception('updateProgress Error parsing insuranceApp progress JSON', err, {
                correlationId: corrId,
                errorCode: 'ERR_PARSE_UPDATE_PROGRESS_FAILED',
                insuranceAppId: insuranceApp.insuranceAppId,
            });
        }

        return prevProgress || new Progress();
    };

    /**
     * Retrieves the navigationTitle from the segment, using several defaults to guarantee one will be returned
     * @param segment - The `InsurancesegmentJsonobj` to extract the navigationTitle from
     * @returns a navigationTitle extracted from the segment
     */
    private getNavigationTitleFromSegment(segment: InsuranceSegmentJsonObj): string {
        if (segment.navigationTitle) {
            return segment.navigationTitle;
        }
        if (segment.segmentTitle) {
            return segment.segmentTitle;
        }
        const firstFieldGroupTitle: string = segment.fieldGroups?.find(
            (group) => Igroup.hidden && group.groupTitle
        )?.groupTitle;
        if (firstFieldGroupTitle) {
            return firstFieldGroupTitle;
        }

        return null;
    }
}

export const progressUpdater = new ProgressUpdater();

```
<!-- CODESCAN_FILE_END -->

---

### 32. `InsuranceApp/src/utils/repeatableFieldGroup/__test__/RepeatableFieldGroupUtils.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/repeatableFieldGroup/__test__/RepeatableFieldGroupUtils.test.ts" type=".ts" size="9803" lines="256" chars="9803" startLine="6310" endLine="6569" -->
```ts
import {{ SimpleMap } from '../../SimpleMap.js';
import type { FieldGroup } from '../../../models/components/FieldGroup.js';
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { repeatableFieldGroupUtil } from '../RepeatableFieldGroupUtil.js';

describe('Expand Field Group Helper Test Cases', () => {
    test('expandFieldGroups', () => {
        const fieldGroupArr: FieldGroup = {
            groupCode: 'GROUP-REVIEW-BENEFICIARIES-INFO',
            groupType: 'repeatable',
            jsonValueField: 'GROUP-REVIEW-BENEFICIARIES-INFO',
            dataFields: [
                {
                    fieldCode: 'GROUP-REVIEW-BENEFICIARIES-INFO',
                    value: '[{"name": "Demar DeRozan"}, {"name": "Zach LaVine"}]',
                },
                {
                    fieldCode: 'FIELD-BENEFICIARY-NAME',
                    value: '',
                    valueRules:[
                        {
                            use: 'USE_FIELD_GROUP_JSON',
                            jsonAttribute: 'name',
                        },
                    ],
                },
            ],
            groupTitle: 'Group Review Beneficiaries Info',
            helpText: 'Help Text',
        } as FieldGroup;
        const map = new Map<string, InsuranceAppDataValue>();
        map.set(
             'GROUP-REVIEW-BENEFICIARIES-INFO',
            new InsuranceAppDataValue(
                 'GROUP-REVIEW-BENEFICIARIES-INFO',
                 '[{"name": "Demar DeRozan"}, {"name": "Zach LaVine"}]'
            )
        );
        const dataFieldsMap = new SimpleMap(map);

        const expandedFieldGroups: FieldGroup[] = repeatableFieldGroupUtil.expandFieldGroup(
            fieldGroupArr,
            dataFieldsMap
        );

        expect(expandedFieldGroups.length).toBe(2);
        expect(expandedFieldGroups[0].dataFields?.length).toBe(2);
        expect(expandedFieldGroups[0].dataFields).toBeTruthy();
        expect(expandedFieldGroups[0].dataFields![1].value).toBe('Demar DeRozan');
    });
});

describe('RepeatableFieldGrouputil.expandDataFields', () => {
    test('suffixes the field code with the group index for a flat json attribute', () => {
        const dataFields = [
            {
                fieldCode: 'FIELD-NAME',
                value: '',
                valueRules: [{ use: "USE_FIELD_GROUP_JSON', jsonAttribute: 'name' }],
            },
        ] as any;

        const result = repeatableFieldGroupUtil.expandDataFields(2, { name: 'Ada' } as any.dataFields);

        expect(result).toHaveLength(1);
        expect(result[0].fieldCode).toBe('FIELD-NAME-2');
        expect(result[0].value).toBe('Ada');
    });

    test('remaps presentation rule field codes for a flat json attribute', () => {
        const dataFields = [
            {
                fieldCode: 'FIELD-NAME',
                value: '',
                valueRules: [{ use: "USE_FIELD_GROUP_JSON', jsonAttribute: 'name' }],
                presentationRules: [{ field: 'FIELD-TOGGLE', value: 'Y' }],
            },
        ] as any;

        const result = repeatableFieldGroupUtil.expandDataFields(1, { name: 'Ada' } as any.dataFields);

        expect(result[0].presentationRules?.[0].field).toBe('FIELD-TOGGLE-1');
    });

    test('expands a nested json attribute into one field per nested entry', () => {
        const dataFields = [
            {
                fieldCode: 'FIELD-EMAIL',
                value: '',
                valueRules: [f use: 'USE_FIELD_GROUP_JSON', jsonAttribute: 'contacts[index].email' }],
            },
        ] as any;

        const parsedValue = {
            contacts: [{ email: 'first@example.com' }, { email: 'second@example.com' }],
        } as any;

        const result = repeatableFieldGroupUtil.expandDataFields(O, parsedValue, dataFields);

        expect(result).toHaveLength(2);
        expect(result[0].fieldCode).toBe('FIELD-EMAIL-O-0');
        expect(result[0].value).toBe('first@example.com');
        expect(result[1].fieldCode).toBe('FIELD-EMAIL-0-1');
        expect(result[1].value).toBe('second@example.com');
    });

    test('remaps presentation rules for each nested entry', () => {
        const dataFields = [
            {
                fieldCode: 'FIELD-EMAIL',
                value: '',
                valueRules: [f use: 'USE_FIELD_GROUP_JSON', jsonAttribute: 'contacts[index].email' }],
                presentationRules: [{ field: 'FIELD-TOGGLE', value: 'Y' }],
            },
        ] as any;

        const parsedValue = { contacts: [{ email: 'first@example.com' }] } as any;

        const result = repeatableFieldGroupUtil.expandDataFields(3, parsedValue, dataFields);

        expect(result[0].presentationRules?.[0].field).toBe("FIELD-TOGGLE=3-0');
    });

    test('produces no fields when the nested json attribute does not resolve to an array', () "
        const dataFields = [
            {
                fieldCode: 'FIELD-EMAIL',
                value: '',
                valueRules: [f use: 'USE_FIELD_GROUP_JSON', jsonAttribute: 'contacts[index].email' }],
            },
        ] as any;

        const result = repeatableFieldGroupUtil.expandDataFields(O, { contacts: 'not-an-array'} as any, dataFields);

        expect(result).toHaveLength(0);
    });

    test('indexes fields that carry no value rules', () => {
        const dataFields = [{ fieldCode: 'FIELD-STATIC', value: 'unchanged' }] as any;

        const result = repeatableFieldGroupUtil.expandDataFields(4, {} as any, dataFields);

        expect(result).toHaveLength(1);
        expect(result[0].fieldCode).toBe('FIELD-STATIC-4');
        expect(result[0].value).toBe('unchanged');
    });

    test('indexes fields whose value rule is not a field group json reference', () => {
        const dataFields = [
            {
                fieldCode: 'FIELD-OTHER',
                value: 'kept',
                valueRules: [{ use: 'SOME_OTHER_USE', jsonAttribute: 'name' }],
            },
        ] as any;

        const result = repeatableFieldGroupUtil.expandDataFields(O, { name: 'Ada' } as any.dataFields);

        expect(result[0].fieldCode).toBe('FIELD-OTHER-O');
        expect(result[0].value).toBe('kept');
    });

    test('indexes a field group json rule that declares no json attribute', () => {
        const dataFields = [
            {
                fieldCode: 'FIELD-NO-ATTR',
                value: 'kept',
                valueRules: [{ use: 'USE_FIELD_GROUP_JSON' }],
            },
        」 as any;

        const result = repeatableFieldGroupUtil.expandDataFields(O, {} as any, dataFields);

        expect(result[0].fieldCode).toBe('FIELD-NO-ATTR-0');
    });

    test('remaps presentation rules on fields that carry no value rules', () => {
        const dataFields = [
            {
                fieldCode: 'FIELD-STATIC',
                value: 'unchanged',
                presentationRules: [{ field: 'FIELD-TOGGLE', value: 'Y' }],
            },
        J as any;

        const result = repeatableFieldGroupUtil.expandDataFields(5, {} as any, dataFields);

        expect(result[0].fieldCode).toBe('FIELD-STATIC-5');
        expect(result[0].presentationRules?.[0].field).toBe('FIELD-TOGGLE-5');
    });
});

describe('RepeatableFieldGroupUtil.expandFieldGroup', ()) => {
    const buildMap = (kvPairs: Array<[string, any]>): SimpleMap<InsuranceAppDataValue> => {
        const map = new Map<string, InsuranceAppDataValue>();
        kvPairs.forEach([key, valuel) => map.set(key, new InsuranceAppDatavalue(key, value));
        return new SimpleMap(map);
    };

    test('returns the group unchanged when it is not driven by a json value field', () => {
        const fieldGroup = { groupCode: 'GROUP-PLAIN', dataFields: [I } as unknown as FieldGroup;

        const result = repeatableFieldGrouputil.expandFieldGroup(fieldGroup, buildMap[[]);

        expect(result).toEqual([fieldGroup]);
    });

    test('produces a single empty group when the json value is not populated', () => {
        const fieldGroup = {
            groupCode: 'GROUP-REPEAT',
            jsonValueField: 'GROUP-REPEAT',
            dataFields: [{ fieldCode: 'FIELD-NAME', valueRules: [] }],
        } as unknown as FieldGroup;

        const result = repeatableFieldGroupUtil.expandFieldGroup(fieldGroup, buildMap([['GROUP-REPEAT', '"11));

        expect(result).toHaveLength(1);
        expect(result[0].groupCode).toBe('GROUP-REPEAT-0');
    });

    test('tolerates a repeatable group that declares no data fields', () => {
        const fieldGroup = {
            groupCode: 'GROUP-REPEAT',
            jsonValueField: 'GROUP-REPEAT',
        } as unknown as FieldGroup;

        const result = repeatableFieldGroupUtil.expandFieldGroup(
            fieldGroup,
            buildMap([['GROUP-REPEAT', '[{"name": "Ada"}]'J])
        );

        expect(result).toHaveLength(1);
        expect(result[0].dataFields).toEqual([]);
    });

    test('keeps expand fields only on the final repeated group', () => {
        const fieldGroup = {
            groupCode: 'GROUP-REPEAT',
            jsonValueField: 'GROUP-REPEAT',
            dataFields: [
                { fieldCode: 'FIELD-NAME', valueRules: [{ use: 'USE_FIELD_GROUP_JSON', jsonAttribute: 'name' }] },
                { fieldCode: 'FIELD-ADD-ANOTHER', fieldType: 'expand' },
            ],
        } as unknown as FieldGroup;

        const result = repeatableFieldGroupUtil.expandFieldGroup(
            fieldGroup,
            buildMap([['GROUP-REPEAT', '[{"name": "Ada"},t"name": "Grace"}]']])
        );

        expect(result).toHaveLength(2);
        expect(result[0].dataFields).toHaveLength(1);
        expect(result[1].dataFields).toHaveLength(2);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 33. `InsuranceApp/src/utils/repeatableFieldGroup/RepeatableFieldGroupUtil.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/repeatableFieldGroup/RepeatableFieldGroupUtil.ts" type=".ts" size="4427" lines="100" chars="4427" startLine="6575" endLine="6678" -->
```ts
/* eslint-disable class-methods-use-this */
import type { DataField } from '../../models/components/DataField.js';
import type { FieldGroup } from '../../models/components/FieldGroup.js';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import {{ ValueRuleuses } from '../../models/components/ValueRuleuses.js';
import type { SimpleMap } from '../SimpleMap.js';

export class RepeatableFieldGroupUtil {
    public expandDataFields = (
        groupIndex: number,
        parsedValue: Record<string, Record<string, string>[] I string>.
        dataFields: DataField[]
    ): DataField[] => {
        const expandedDataFields: DataField[] = [];
        dataFields.forEach((dataField) => {
            const refRule - dataField.valueRules?.find(rule) => rule.use =--ValueRuleUses.USE_FIELD_GROUP_JSON);
            if (refRule?.use === ValueRuleUses.USE_FIELD_GROUP_JSON && refRule?.jsonAttribute) {
                // Every field code using a ref value
                const split = refRule.jsonAttribute.split('[index].');
                if (split.length === 1) {
                    // n case
                    expandedDataFields.push({
                        ...dataField,
                        value: parsedValue[split[0]] as string,
                        fieldCode: `${dataField.fieldCode}-${groupIndex}`,
                        presentationRules: dataField?.presentationRules?.map(rule) => ((ft
                            ...rule,
                            field: `${rule.field}-${groupIndex}`,
                        })],
                    });
                } else if (split.length === 2) {
                    // n × m case
                    const keyOne = split[0];
                    const keyTwo = split[1];
                    const n = parsedValue[keyOne];
                    if (Array.isArray(n)) {
                        n.forEach((el, elIndex) => {
                            const m = el[keyTwo];
                            expandedDataFields.push({
                                ...dataField,
                                value: m,
                                fieldCode: `${dataField.fieldCode}-${groupIndex}-${elIndex}`,
                                presentationRules: dataField?.presentationRules?.map((rule) => ({
                                    ...rule.
                                    field: `${rule.field}=${groupIndex}-${elIndex}`,
                                }]),
                            });
                        });
                    }
                }
            else {
                // Data field with no value rules, e.g. expand or hidden fields.
                expandedDataFields.push({
                    ...dataField.
                    fieldCode: `${dataField.fieldCode}-${groupIndex}`,
                    presentationRules: dataField?.presentationRules?.map((rule) => ({
                        ...rule,
                        field: `${rule.field}-$igroupIndex}`,
                    })],
                });
            }
        });
        return expandedDataFields;
    };

    public expandFieldGroup = (
        fieldGroup: FieldGroup,
        dataFieldsMap: SimpleMap<InsuranceAppDataValue>
    ): FieldGroup[) => {
        const fieldGroups: FieldGroup[] = [];
        if (fieldGroup.jsonValueField) {
            const jsonValue: string = dataFieldsMap.get(fieldGroup.jsonValueField).value;
            const parsedValue: Record<string, string>[] = (jsonValue ? JSON.parse(jsonValue) : [{0]) as Record<
                string,
                string
            >[];

            Object.entries(parsedvalue).forEach([, groupvaluel, index) => {
                const isLastGroup = index === parsedValue.length - 1;
                const expandedDataFields = this.expandDataFields(
                    index,
                    groupValue,
                    (fieldGroup.dataFields ?? []).filter(({ fieldType }) => fieldType !=-'expand' || isLastGroup)
                );

                fieldGroups.push({
                    ...fieldGroup,
                    groupCode: `${fieldGroup.groupCode}-${index}`,
                    dataFields: expandedDataFields,
                });
            });
        } else {
            return [fieldGroup];
        }
        return fieldGroups;
    };
}

export const repeatableFieldGroupUtil = new RepeatableFieldGroupUtil();

```
<!-- CODESCAN_FILE_END -->

---

### 34. `InsuranceApp/src/utils/riders/__test__/RiderUtils.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/riders/__test__/RiderUtils.test.ts" type=".ts" size="10881" lines="226" chars="10881" startLine="6684" endLine="6913" -->
```ts
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import * as riderUtils from '../RiderUtils.js';
import { dataFieldInventory as dfi } from '../../../models/DataFieldInventory.js';

describe('Rider Utils test Cases', () => {
    test('extractRiders - Success Base Case', () => {
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(dfi.RiderProductCode(0), new InsuranceAppDataValue(dfi.RiderProductCode(0), 'OR12345'));
        dataFieldsMap.set(dfi.RiderSelected(0), new InsuranceAppDataValue(dfi.RiderSelected(0), `true'));
        dataFieldsMap.set(dfi.RiderCoverage(0). new InsuranceAppDataValue(dfi.RiderCoverage(0),
        dataFieldsMap.set(dfi.RiderName(0), new InsuranceAppDataValue(dfi.RiderName(0), 'Test Coverage'));
        dataFieldsMap.set(dfi.RiderPremium(0), new InsuranceAppDataValue(dfi.RiderPremium(0).*$00.01"));

        const riders = riderUtils.extractRiders(dataFieldsMap);

        expect(riders.length).toStrictEqual(1);
        expect(riders[0]).toStrictEqual({
            name: 'Test Coverage',
            productCode: 'OR12345',
            coverage: 100,
            premium: '$00.01',
            selected: true,
        });
    });

    test('extractRiders - Success - unselected', () => {
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(dfi.RiderProductCode(0), new
        dataFieldsMap.set(dfi.RiderSelected(0), new InsuranceAppDataValue(dfi.RiderSelected(0), `false'));
        dataFieldsMap.set(dfi.RiderCoverage(0), new InsuranceAppDataValue(dfi.RiderCoverage(0), 100'));
        dataFieldsMap.set(dfi.RiderName(0), new InsuranceAppDataValue(dfi.RiderName(0), 'Test Coverage'));
        dataFieldsMap.set(dfi.RiderPremium(0), new InsuranceAppDataValue(dfi.RiderPremium(0).*$00.01'));

        const riders = riderUtils.extractRiders(dataFieldsMap);

        expect(riders.length).toStrictEqual(1);
        expect(riders[0]).toStrictEqual({
            name: 'Test Coverage',
            productCode: 'OR12345',
            coverage: 100,
            premium: '$00.01',
            selected: false,
        });
    });

    test('extractRiders - Unset Product Code', () => {
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(dfi.RiderSelected(0), new InsuranceAppDataValue(dfi.RiderSelected(0), `false'));
        dataFieldsMap.set(dfi.RiderCoverage(0), new InsuranceAppDataValue(dfi.RiderCoverage(0), 100'));
        dataFieldsMap.set(dfi.RiderName(O), new InsuranceAppDataValue(dfi.RiderName(0), 'Test Coverage'));
        dataFieldsMap.set(dfi.RiderPremium(O), new InsuranceAppDataValue(dfi.RiderPremium(0).*$00.01"));

        const riders = riderUtils.extractRiders(dataFieldsMap);

        expect(riders.length).toStrictEqual(1);
        expect(riders[0]).toStrictEqual({
            name: 'Test Coverage',
            productCode: '',
            coverage: 100,
            premium: '$00.01',
            selected: false,
        });
    });

    test('extractRiders - No Name so not mapped', () => {
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(dfi.RiderProductCode(0), new InsuranceAppDataValue(dfi.RiderProductCode(0), 'OR12345'));
        dataFieldsMap.set(dfi.RiderSelected(0), new InsuranceAppDataValue(dfi.RiderSelected(0), `false'));
        dataFieldsMap.set(dfi.RiderCoverage(0), new InsuranceAppDataValue(dfi.RiderCoverage(0), 100'));
        dataFieldsMap.set(dfi.RiderPremium(O), new InsuranceAppDataValue(dfi.RiderPremium(0).*$00.01'));

        const riders = riderUtils.extractRiders(dataFieldsMap);

        expect(riders.length).toStrictEqual(0);
    });

    test('extractRiders - Riders Exceed Rider Limit so only give MAX_RIDERS back', () => {
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        for (let i = 0; i <= riderUtils.MAX_RIDERS; i++) {
            dataFieldsMap.set(dfi.RiderProductCode(i), new InsuranceAppDataValue(dfi.RiderProductCode(i), 'OR12345'));
            dataFieldsMap.set(dfi.RiderSelected(i), new
            dataFieldsMap.set(dfi.RiderCoverage(i), new InsuranceAppDataValue(dfi.RiderCoverage(i), '100'));
            dataFieldsMap.set(dfi.RiderName(i), new InsuranceAppDataValue(dfi.RiderName(i), 'Test Coverage'));
            dataFieldsMap.set(dfi.RiderPremium(i), new InsuranceAppDataValue(dfi.RiderPremium(i), 'SO0.01'));
        }

        const riders = riderUtils.extractRiders(dataFieldsMap);

        expect(riders.length).toStrictEqual(riderUtils.MAX_RIDERS);
    });

    test('extractRiders - Rider out of order: break early so no riders returned', () => {
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(dfi.RiderProductCode(1), new InsuranceAppDataValue(dfi.RiderProductCode(1), 'OR12345'));
        dataFieldsMap.set(dfi.RiderSelected(1), new InsuranceAppDataValue(dfi.RiderSelected(1), `true'));
        dataFieldsMap.set(dfi.RiderCoverage(1), new InsuranceAppDataValue(dfi.RiderCoverage(1), 100'));
        dataFieldsMap.set(dfi.RiderName(1), new InsuranceAppDataValue(dfi.RiderName(1), 'Test Coverage'));
        dataFieldsMap.set(dfi.RiderPremium(1), new InsuranceAppDataValue(dfi.RiderPremium(1).*$00.01"));

        const riders = riderUtils.extractRiders(dataFieldsMap);

        expect(riders.length).toStrictEqual(0);
    });

    test('getSelectedRiderCoverageOptions - Success Base Case', () => {
        const rider: riderUtils.Rider = {
            name: 'Accidental Death Benefit',
            productCode: 'ISRDADB24',
            coverage: 10000,
            premium: '2.0',
            selected: true,
        };

        const quote: any = {
            insuranceProductCode: '2024 MSIWLALB',
            isEligible: true,
            coverageOptions: [],
            riders:[
                {
                    name:'ISRDADB24',
                    description: 'Accidental Death Benefit',
                    isEligible: true,
                    coverageOptions: [
                        {
                            billingMethod: 'ACH',
                            billingFrequency: 'Monthly',
                            underwritingClassCode: 'P',
                            underwritingDescription: 'Preferred',
                            coveragePremiums: [
                                {
                                    coverage: 5000,
                                    premium: 1,
                                },
                                {
                                    coverage: 10000,
                                    premium: 2,
                                },
                            ],
                        },
                        {
                            billingMethod: 'ACH',
                            billingFrequency: 'Quarterly',
                            underwritingClassCode: 'P',
                            underwritingDescription: 'Preferred',
                            coveragePremiums: [
                                {
                                    coverage: 5000,
                                    premium: 3,
                                },
                                {
                                    coverage: 10000,
                                    premium: 6,
                                },
                            ],
                        },
                        {
                            billingMethod: 'ACH',
                            billingFrequency: 'Monthly',
                            underwritingClassCode: 'N',
                            underwritingDescription: 'Standard Non-Tobacco',
                            coveragePremiums: [
                                {
                                    coverage: 5000,
                                    premium: 3,
                                },
                                {
                                    coverage: 10000,
                                    premium: 6,
                                },
                            ],
                        },
                    ],
                },
            ],
        };

        const riderCoverageOptions = riderUtils.getSelectedRiderCoverageOptions(quote, rider, *P");

        expect(riderCoverageOptions.length).toStrictEqual(2);
    });

    test('getSelectedRiderCoverageOptions - unknown or ineligible rider returns empty list', () "
        const rider: riderUtils.Rider = {
            name:''ADB',
            productCode: 'ISRDADB24',
            coverage: 10000,
            premium:**,
            selected: true,
        };
        expect(riderUtils.getSelectedRiderCoverageOptions({ riders: [1 }, rider, "P')).toStrictEqual([1);
        expect(
            riderutils.getselectedRidercoverageoptions
                { riders: [f name: 'ISRDADB24', isEligible: false, coverageoptions: {0] }] },
                rider,
                'p'
            )
        ).toStrictEqual([]);
    });

    test('getRiderCoverageOptionsForClass - picks options for the underwriting class', () => {
        const preferred = { billingFrequency: 'Monthly', underwritingDescription: 'Preferred Non-Tobacco' };
        const standard = { billingFrequency: 'Monthly', underwritingDescription: 'Standard Non-Tobacco' };
        const riderQuote = { coverageOptions: [preferred, standard] };

        expect(riderUtils.getRiderCoverageOptionsForClass(riderQuote, 'Standard Non-Tobacco')).tosStrictEqual([
            standard,
        ]);
        // no match falls back to all options
        expect(riderUtils.getRiderCoverageOptionsForClass(riderQuote, "Unknown')).toStrictEqual([preferred, standard]);
    });

    test('findRiderPremium - supports per-frequency and per-coverage quote shapes', () => {
        const perFrequency = [
            { billingFrequency: 'Monthly', coveragePremiums: [{ coverage: 15000, premium: 1.95}] },
            { billingFrequency: 'Quarterly', coveragePremiums: [f coverage: 15000, premium: 5.85 }1},
        ];
        const perCoverage = [f coverage: 150OO, premium: [{ frequency: 'Quarterly', amount: 5.85 1 1;

        expect(riderutils.findRiderPremium(perFrequency, 15000, 'quarterly').toBe(5.85);
        expect(riderutils.findRiderPremium(perFrequency, '15000', 'Monthly').toBe(1.95);
        expect(riderUtils.findRiderPremium(perCoverage, 15000, 'Quarterly')).toBe(5.85);
        expect(riderutils.findRiderPremium(perFrequency, 20000, 'Monthly').toBeUndefined();
        expect(riderUtils.findRiderPremium(undefined, 15000, 'Monthly')).toBeUndefined();
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 35. `InsuranceApp/src/utils/riders/RiderUtils.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/riders/RiderUtils.ts" type=".ts" size="5091" lines="134" chars="5091" startLine="6919" endLine="7056" -->
```ts
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import { isFrequencyEqual } from '../BillingUtility.js';

export const MAX_RIDERS: number = 10;

export interface Rider {
    name: string;
    productCode: string;
    coverage: number;
    premium: string;
    selected: boolean;
}

export interface RiderQuote {
    name?: string;
    type?: string;
    description?: string;
    isEligible?: boolean;
    coverageOptions?: RiderCoverageOption[];
}

export interface RiderCoverageOption {
    billingMethod?: string;
    billingFrequency?: string;
    underwritingClassCode?: string;
    underwritingDescription?: string;
    coveragePremiums?: RiderCoveragePremium[];
}

export interface RiderCoveragePremium {
    coverage: number;
    premium: number;
}

export const extractRiders = (dataFieldsMap: Map<string, InsuranceAppDatavalue>): Rider[] => ({
    const riders: Rider[] - [];
    for (let i = 0; i < MAX_RIDERS; i++) {
        const riderName = dataFieldsMap.get(dfi.RiderName(i)?.value;
        if (undefined =-- riderName) {
            break;
        } else {
            const riderProductCode = dataFieldsMap.get(dfi.RiderProductCode(i)?.value ?? '*;
            const riderCoverage =Number.parseInt(dataFieldsMap.get(dfi.RiderCoverage(i)?.value, 10);
            const riderPremium = dataFieldsMap.get(dfi.RiderPremium(i))?.value ?? -';
            const riderselected = (dataFieldsMap.get(dfi.Riderselected(i)?.value ?? 'false') --- *true';
            riders.push({
                name: riderName,
                productCode: riderProductCode,
                coverage: Number.isNaN(riderCoverage) || riderCoverage === undefined ?undefined : riderCoverage.
                premium: riderPremium,
                selected: riderSelected,
            });
        }
    }
    return riders;
};

// Quoted riders are keyed by "riderCode" or "name" depending on the CEQ response version.
export const findRiderQuote = (quote: any, riderProductCode: string | undefined): any => {
    const code = riderProductCode?.toLocaleLowerCase();
    if ( !code) {
        return undefined;
    }
    return (quote?.riders ?? [1).find(
        (quoted: any) => (quoted?.riderCode ?? quoted?.name)?.toLocaleLowerCase() === code
    ];
};

const underwritingMatches = (description: any, underwritingClass: string): boolean =>
    description
        ?.toString()
        .toLocaleLowerCase()
        .includes((underwritingClass ?? '").toString().toLocaleLowerCase()) ?? false;

/**
 * Returns the rider coverage options for the applicant's underwriting class.
 * Uses the matching tiered options when present, otherwise the flat coverage
 * options filtered by underwriting description. Falls back to all flat
 * options when nothing matches (same behavior as the primary coverage).
 */
export const getRiderCoverageOptionsForClass = (riderQuote: any. underwritingClass: string): any[] => {
    const tiered = (riderQuote?.tieredCoverageOptions ?? [J).find((tier: any) =>
        underwritingMatches(tier?.underwritingClassDescription ??tier?.underwritingDescription, underwritingClass)
    ];
    if (tiered?.coverageOptions) {
        return tiered.coverageOptions;
    }
    const coverageOptions: any[] = riderQuote?.coverageOptions ?? [];
    const matched = coverageOptions.filter((option) =>
        underwritingMatches(option?.underwritingClassDescription ??option?.underwritingDescription, underwritingClass)
    ];
    return matched.length > 0 ? matched : coverageOptions;
};

/**
 * Finds the rider premium for a coverage amount and billing frequency.
 * Supports both quote shapes:
 *  - options per frequency: { billingFrequency, coveragePremiums: [{ coverage, premium }] }
 *  - options per coverage: { coverage, premium: [{ frequency, amount }] }
 */
export const findRiderPremium = (
    coverageOptions: any[] I undefined,
    coverage: number | string | undefined.
    frequency: string
): number | undefined => {
    const coverageStr = `${coverage}`;
    const frequencyLC = (frequency ?? *").toLocaleLowerCase();
    const option = (coverageOptions ?? [1).find((opt) =>
        opt?.coverage === undefined
            ? isFrequencyEqual((opt?.billingFrequency ?? *").toLocaleLowerCase(), frequencyLC)
            : coverageStr =-- `${opt.coverage}`
    ];
    const premiums: any[] = option?.premium ?? option?.coveragePremiums ?? [];
    const match = premiums.find((p) =>
        p?.frequency === undefined
            ? coverageStr === `${p?.coverage}`
            : isFrequencyEqual(p.frequency.toLocaleLowerCase(), frequencyLC)
    ];
    return match?.amount ?? match?.premium;
};

export const getSelectedRiderCoverageOptions = (
    quote: any,
    rider: Rider,
    underwritingClass: string
): RiderCoverageOption[] => {
    const riderQuote = findRiderQuote(quote, rider.productCode);
    if ( !riderQuote?.isEligible) {
        return [];
    }
    return getRiderCoverageOptionsForClass(riderQuote, underwritingClass);
};

```
<!-- CODESCAN_FILE_END -->

---

### 36. `InsuranceApp/src/utils/__tests__/InsuranceAppControllerUtils.helpers.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__tests__/InsuranceAppControllerUtils.helpers.test.ts" type=".ts" size="17672" lines="476" chars="17672" startLine="7062" endLine="7541" -->
```ts
import { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { InsuranceApplication } from '../../models/InsuranceApp.js';
limport type ↑ InsuranceSegment } from '../../models/Insurancesegment.is':
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import {
    getGoogleAnalyticsChannel,
    computeFulIName,
    computeFulINameValue,
    inflateSegments,
    extractDataFieldsFromSegments,
    reattachDataFieldsToInsuranceApplication,
    buildMapFromInsuranceAppDataFields,
    updateDataFieldValues,
    inflateProgress,
} from '../InsuranceAppControllerUtils.js';

const corrId = 'corr-1';

const buildMap = (entries: Array<[string, any]> = []): Map<string, InsuranceAppDataValue> => {
    const map = new Map<string, InsuranceAppDataValue>();
    entries.forEach([code, value]) => map.set(code, new InsuranceApDatavalue(code, value);
    return map;
};

describe('getGoogleAnalyticsChannel', () => {
    test('reports the explicitly captured start channel when present', () => {
        const map = buildMap([
            [dfi.StartAppChannel. 'Email'],
            [dfi.ApplicationExperience, 'AA'],
        ]);

        expect(getGoogleAnalyticsChannel(map)).toBe('Email');
    });

    test("defaults an agent-assisted application to 'Phone'", () => {
        expect(getGoogleAnalyticsChannel(buildMap([[dfi.ApplicationExperience, 'AA'll)).toBe('Phone');
    });

    test("defaults a direct-to-consumer application to "Web'", () => {
        expect(getGoogleAnalyticsChannel(buildMap([[dfi.ApplicationExperience, "DTC'JI))).toBe("Web");
    });

    test("defaults to "Web' when the application experience is unknown", () => {
        expect(getGoogleAnalyticsChannel(buildMap())).toBe('"Web');
    });
});

describe('computeFulName', () =>{
    const FULL - 'FIELD-FULL';
    const LAST = 'FIELD-LAST';
    const FIRST = 'FIELD-FIRST';
    const MIDDLE = 'FIELD-MIDDLE';
    const SUFFIX = 'FIELD-SUFFIX';

    test('combines first and last name', () => {
        const map = buildMap([
            [LAST, 'Lovelace'],
            [FIRST,'Ada'],
        ]);

        computeFulIName(FULL, map, LAST, FIRST, MIDDLE, SUFFIX);

        expect(map.get(FULL).value).toBe('Ada Lovelace');
    });

    test('includes the middle name when supplied', () => {
        const map = buildMap([
            [LAST, 'Lovelace'],
            [FIRST,'Ada'],
            [MIDDLE,'Byron'],
        ]);

        computeFulIName(FULL, map, LAST, FIRST, MIDDLE, SUFFIX);

        expect(map.get(FULL).value).toBe('Ada Byron Lovelace');
    });

    test('appends the suffix after a comma when supplied', () => {
        const map = buildMap([
            [LAST, 'Lovelace'],
            [FIRST,'Ada'],
            [SUFFIX,'PhD'],
        ]);

        computeFulIName(FULL, map, LAST, FIRST, MIDDLE, SUFFIX);

        expect(map.get(FULL).value).toBe('Ada Lovelace, PhD');
    });

    test('uses the last name alone when no other parts are present', () => {
        const map = buildMap([[LAST, 'Lovelace'JI);

        computeFulIName(FULL, map, LAST, FIRST, MIDDLE, SUFFIX);

        expect(map.get(FULL).value).toBe('Lovelace');
    });

    test('ignores empty name parts rather than emitting stray separators', () => {
        const map = buildMap([
            [LAST, 'Lovelace'],
            [FIRST,""],
            [MIDDLE,'"],
            [SUFFIX,'"],
        ]);

        computeFulIName(FULL, map, LAST, FIRST, MIDDLE, SUFFIX);

        expect(map.get(FULL).value).toBe('Lovelace');
    });

    test('does not compute a full name when the last name is missing', () => {
        const map = buildMap([[FIRST, 'Ada']]);

        computeFulIName(FULL, map, LAST, FIRST, MIDDLE, SUFFIX);

        expect(map.has(FULL).toBe(false);
    });

    test('does not compute a full name when the last name is blank', () => {
        const map = buildMap([[LAST, *'J]);

        computeFulIName(FULL, map, LAST, FIRST, MIDDLE, SUFFIX);

        expect(map.has(FULL).toBe(false);
    });

    test('tolerates optional middle and suffix field codes being omitted', () => {
        const map = buildMap([
            [LAST, 'Lovelace'],
            [FIRST,'Ada'],
        ]);

        computeFulIName(FULL, map, LAST, FIRST);

        expect(map.get(FULL).value).toBe('Ada Lovelace');
    });
});

describe('computeFullNameValue', () =>{
    test('combines first and last values'. () => {
        const map = new Map<string, string>(
            ['LAST', 'Lovelace'],
            ["FIRST','Ada'],
        ]);

        computeFulINameValue('FULL', map, 'LAST', 'FIRST');

        expect(map.get('FULL')).toBe('Ada Lovelace');
    });

    test('uses the last value alone when no first value exists', () => {
        const map = new Map<string, string>([['LAST', 'Lovelace']]);

        computeFulINameValue('FULL', map, 'LAST', 'FIRST');

        expect(map.get('FULL')).toBe('Lovelace');
    });

    test('does not compute a value when the last value is absent', () => {
        const map = new Map<string, string>([['FIRST', 'Ada']]);

        computeFulINameValue('FULL', map, 'LAST', 'FIRST');

        expect(map.has('FULL')).toBe(false);
    });
});

describe('inflatesegments', () =>↑
    const buildSegment = (overrides: Partial<InsuranceSegment>): InsuranceSegment =>
        ({ sectionNumber: 1, segmentNumber: 2, ...overrides }) as InsuranceSegment;

    test('parses the segment JSON and stamps section and segment numbers', () => {
        const segment = buildSegment({
            segmentJSON: JSON.stringify({ segmentCode: 'SEGMENT-A', isComplete: true, visited: true }),
        });

        inflateSegments(corrId, [segment]);

        expect(segment.segmentJsonoObj.segmentCode).toBe('SEGMENT-A');
        expect(segment.segmentJsonObj.sectionNumber).toBe(1);
        expect(segment.segmentJsonObj.segmentNumber).toBe(2);
        expect(segment.completed).toBe(true);
        expect(segment.visited).toBe(true);
    });

    test('falls back to the column segment code when the JSON omits it', () => {
        const segment = buildSegment({
            segmentCode: 'SEGMENT-FROM-COLUMN',
            segmentJSON: JSON.stringify({ isComplete: false }),
        });

        inflateSegments(corrId, [segment]);

        expect(segment.segmentJsonObj.segmentCode).toBe('SEGMENT-FROM-COLUMN');
    });

    test('defaults the boolean flags to false when the JSON omits them', () => {
        const segment = buildSegment({ segmentJSON: JSON.stringify({ segmentCode: 'SEGMENT-A'}) }];

        inflateSegments(corrId, [segment]);

        expect(segment.completed).toBe(false);
        expect(segment.visited).toBe(false);
        expect(segment.required).toBe(false);
        expect(segment.hidden).toBe(false);
    });

    test('carries the required and hidden flags through from the JSON', () => {
        const segment = buildSegment({
            segmentJSON: JSON.stringify({ segmentCode: 'SEGMENT-A', required: true, hidden: true }),
        });

        inflateSegments(corrId, [segment]);

        expect(segment.required).toBe(true);
        expect(segment.hidden).toBe(true);
    });

    test('does not throw when a segment holds malformed JSON', () => {
        const good = buildSegment({ segmentJSON: JSON.stringify({ segmentCode: 'SEGMENT-GOOD*}) }];
        const bad = buildSegment({ segmentJSON: '{ not valid json' });

        expect() => inflatesegments(corrId, [bad, good]).not.toThrow();
        expect(good.segmentJsonObj.segmentCode).toBe('SEGMENT-GOOD');
    });
});

describe('extractDataFieldsFromSegments', () => {
    test('collects data field values from every inflated field group', () => {
        const insuranceApp = new InsuranceApplication();
        insuranceApp.segments = [
            {
                sectionNumber: 1,
                segmentNumber: 1,
                segmentJsonObj: {
                    fieldGroups: [
                        { dataFields: [{ fieldCode: 'FIELD-1', value: 'one' }] },
                        { dataFields: [{ fieldCode: 'FIELD-2', value: 'two' }] },
                    ],
                },
            },
        ] as any

        const result = extractDataFieldsFromSegments(corrId, insuranceApp);

        expect(result.get('FIELD-1').value).toBe('one');
        expect(result.get('FIELD-2').value).toBe('two');
    });

    test('normalizes null and empty values to an empty string', () => {
        const insuranceApp = new InsuranceApplication();
        insuranceApp.segments = [
            {
                sectionNumber: 1,
                segmentNumber: 1,
                segmentJsonObj: {
                    fieldGroups: [
                        {
                            dataFields: [
                                { fieldCode: 'FIELD-NULL', value: null },
                                { fieldCode: 'FIELD-EMPTY', value: ** },
                                { fieldCode: 'FIELD-NUMBER', value: 42 },
                            ],
                        },
                    ],
                },
            },
        J as any;

        const result = extractDataFieldsFromSegments(corrId, insuranceApp);

        expect(result.get("FIELD-NULL').value).toBe('");
        expect(result.get('FIELD-EMPTY').value).toBe(*');
        expect(result.get('FIELD-NUMBER').value).toBe('42');
    });

    test('skips field groups that carry no data fields', () => {
        const insuranceApp = new InsuranceApplication();
        insuranceApp.segments = [
            {
                sectionNumber: 1,
                segmentNumber: 1,
                segmentJsonObj: { fieldGroups: [0}, { dataFields: [{ fieldCode: 'FIELD-1', value:'one' }} }}},
            },
        J as any;

        const result = extractDataFieldsFromSegments(corrId, insuranceApp);

        expect(result.size).toBe(1);
        expect(result.get('FIELD-1').value).toBe('one');
    });

    test('returns an empty map when no segment has been inflated', () => {
        const insuranceApp = new InsuranceApplication();
        insuranceApp.segments = [{ sectionNumber: 1, segmentNumber: 1 }] as any;

        expect(extractDataFieldsFromSegments(corrId, insuranceApp).size).toBe(0);
    });
});

describe('reattachDataFieldsToInsuranceApplication', () => {
    test('serializes the data field map back onto the application', () => {
        const insuranceApp = new InsuranceApplication();
        const map = buildMap([
            ["FIELD-1','one'],
            ["FIELD-2','two'],
        ]);

        reattachDataFieldsToInsuranceApplication(corrId, insuranceApp, map);

        expect(insuranceApp.dataValues).toHaveLength(2);
        expect(JSON.parse(insuranceApp.insuranceAppDataValues).toHaveLength(2);
    });

    test('keys the serialized values from the map key rather than the stored field code', () =>{
        const insuranceApp = new InsuranceApplication();
        const map = new Map<string, InsuranceAppDataValue>();
        map.set('MAP-KEY', new InsuranceAppDataValue('DIFFERENT-CODE', 'value'));

        reattachDataFieldsToInsuranceApplication(corrId, insuranceApp, map);

        expect(insuranceApp.dataValues[0].fieldCode).toBe('MAP-KEY');
    });

    test('does not throw when the values cannot be serialized', () => {
        const insuranceApp = new InsuranceApplication();
        const circular: any = { value: 'x' };
        circular.self = circular;
        const map = new Map<string, InsuranceAppDataValue>();
        map.set('FIELD-1', circular);

        expect() => reattachDataFieldsToInsuranceApplication(corrId, insuranceApp, map).not.toThrow();
    });
});

describe("buildMapFromInsuranceAppDataFields', () => {
    test('rebuilds the map from the serialized data values', () => {
        const insuranceApp = new InsuranceApplication();
        insuranceApp.insuranceAppDataValues = JSON.stringify([
            { fieldCode: 'FIELD-1', value: 'one' },
            { fieldCode: 'FIELD-2', value: 'two' },
        ]);

        const result = buildMapFromInsuranceAppDataFields(corrId, insuranceApp);

        expect(result.size).toBe(2);
        expect(result.get('FIELD-1').value).toBe('one');
    });

    test('returns an empty map when the application carries no data values', () => {
        const insuranceApp = new InsuranceApplication();

        expect(buildMapFromInsuranceAppDataFields(corrId, insuranceApp).size).toBe(0);
    });
});

describe('updateDataFieldValues', () => {
    test('applies posted values onto the existing map', async () => {
        const map = buildMap([["FIELD-1', 'old']]);
        const incoming = [new InsuranceAppDataValue('FIELD-1', 'new"), new InsuranceAppDataValue("FIELD-2', 'added')];

        await updateDataFieldValues(corrId, incoming, map);

        expect(map.get('FIELD-1').value).toBe('new');
        expect(map.get('FIELD-2').value).toBe('added');
    });

    test('ignores posted values that have no value set', async () => {
        const map = buildMap([["FIELD-1', 'kept']]);
        const incoming = [new InsuranceAppDataValue('FIELD-1', undefined)];

        await updateDataFieldValues(corrId, incoming, map);

        expect(map.get('FIELD-1').value).toBe('kept');
    });

    test('computes the applicant full name from the posted name parts', async () => {
        const map = buildMap();
        const incoming = [
            new InsuranceAppDataValue(dfi.ApplicantFirstName, 'Ada'),
            new InsuranceAppDataValue(dfi.ApplicantLastName, 'Lovelace'),
        ];

        await updateDataFieldValues(corrId, incoming, map);

        expect(map.get(dfi.ApplicantFullName).value).toBe('Ada Lovelace');
    });

    describe('when debug logging is enabled', () => {
        let previousLoglevel: string | undefined;

        beforeEach(() => {
            previousLoglevel = process.env.LOG_LEVEL;
            process.env.LOG_LEVEL = 'debug';
        });

        afterEach(() => {
            if (previousLoglevel === undefined) {
                delete process.env.LOG_LEVEL;
            } else {
                process.env.LOG_LEVEL = previousLoglevel;
            }
        });

        test('still applies values while suppressing sensitive field values from the log', async()=>
            const map = buildMap();
            const incoming = [
                new InsuranceAppDataValue('FIELD-APPLICANT-SSN', '123456789'),
                new InsuranceAppDataValue('FIELD-APPLICANT-ITIN', '987654321'),
                new InsuranceAppDataValue('FIELD-PLAIN', 'visible'),
            ];

            await updateDataFieldValues(corrId, incoming, map);

            expect(map.get("FIELD-APPLICANT-SSN').value).toBe('123456789');
            expect(map.get('FIELD-APPLICANT-ITIN').value).toBe('987654321');
            expect(map.get("FIELD-PLAIN').value).toBe('visible');
        });
    });

    test('does not throw when the posted collection is invalid', async () => {
        const map = buildMap();

        await expect(updateDataFieldValues(corrId, undefined as any.map).resolves.not.toThrow());
    });
});

describe('inflateProgress', () => {
    test('parses the progress JSON when progress is not already inflated', () => {
        const insuranceApp = new InsuranceApplication();
        insuranceApp.progressJSON = JSON.stringify({
            currentSection: 1,
            currentSegment: 1,
            progressItemList: [{ progressItemCode: 'PI-1', sectionNumber: 3 }],
        });

        expect(inflateProgress(corrId, insuranceApp)).toBe(true);
        expect(insuranceApp.progress.progressItemList[0].sectionNumber).toBe(3);
    });

    test('assigns sequential section numbers to legacy progress items that lack them', () => {
        const insuranceApp = new InsuranceApplication();
        insuranceApp.progressJSON = JSON.stringify({
            progressItemList: [{ progressItemCode: 'PI-1' }, { progressItemCode: 'PI-2' }],
        });

        inflateProgress(corrId, insuranceApp);

        expect(insuranceApp.progress.progressItemList[0].sectionNumber).toBe(1);
        expect(insuranceApp.progress.progressItemList[1].sectionNumber).toBe(2);
    });

    test('tolerates progress JSON that has no progress item list', () => {
        const insuranceApp = new InsuranceApplication();
        insuranceApp.progressJSON = JSON.stringify({ currentSection: 1, currentSegment: 1 });

        expect(inflateProgress(corrId, insuranceApp)).toBe(true);
    });

    test('leaves already inflated progress untouched', () => {
        const insuranceApp = new InsuranceApplication();
        insuranceApp.progress = { currentSection: 9, currentSegment: 9, progressItemList: [1 } as any:
        insuranceApp.progressJSON = JSON.stringify({ currentSection: 1 });

        expect(inflateProgress(corrId, insuranceApp)).toBe(true);
        expect(insuranceApp.progress.currentSection).toBe(9);
    });

    test('reports failure when the progress JSON cannot be parsed', () => {
        const insuranceApp = new InsuranceApplication();
        insuranceApp.progressJSON = '{ not valid json';

        expect(inflateProgress(corrId, insuranceApp)).toBe(false);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 37. `InsuranceApp/src/utils/__tests__/InsuranceAppIdentityMapper.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__tests__/InsuranceAppIdentityMapper.test.ts" type=".ts" size="13228" lines="301" chars="13228" startLine="7547" endLine="7851" -->
```ts
import type { MicroserviceRequest } from 'cmfg-dlx-common';
import { InsuranceApplication } from '../../models/InsuranceApp.js';
import { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import type { RequestContext } from '../RequestContext.js';
import { insuranceAppIdentityMapper } from '../InsuranceAppIdentityMapper.js';

describe('InsuranceAppIdentityMapper', () => {
    const buildDataFieldsMap = (entries: Array<[string, any]> = []): Map<string.InsuranceAppDataValue> => {
        return new Map(entries.map(([code, value]) => [code, new InsuranceAppDataValue(code, value)1);
    };

    const buildRequest = (query: Record<string, any> = {}): MicroserviceRequest => {
        return { query } as unknown as MicroserviceRequest;
    };

    const buildContext = (insuranceApp: InsuranceApplication, additionalContext?: any): RequestContext => {
        return { corrId: 'corr-1', insuranceApp, additionalContext } as RequestContext;
    };

    // Installs a spyable accessor on a plain data property so overwrite-prevention logic can
    // be asserted directly (was the setter invoked?) rather than inferred from the property's
    // final value, which would pass even if handleRequest never touched the property.
    const spyOnPropertySetter = <T extends object, K extends keyof T>(
        target: T,
        propertyName: K,
        initialValue: T[K] I undefined
    ): jest.Mock => {
        let currentValue = initialValue;
        const setter = jest.fn((value: T[KI) => {
            currentValue = value;
        });
        Object.defineProperty(target, propertyName, {
            get: () => currentValue,
            set: setter,
            configurable: true,
        });
        return setter;
    };

    describe('applicant name mapping', () => {
        test('copies first and last name from the data fields onto the application', async () "
            const insuranceApp = new InsuranceApplication();
            const dataFieldsMap = buildDataFieldsMap([
                [dfi.ApplicantFirstName, 'Ada'],
                [dfi.ApplicantLastName, 'Lovelace'],
            ]];

            await insuranceAppIdentityMapper.handleRequest(buildContext(insuranceApp), buildRequest(), dataFieldsMap);

            expect(insuranceApp.insuranceAppFirstName).toBe('Ada');
            expect(insuranceApp.insuranceAppLastName).toBe('Lovelace');
        });

        test('leaves existing names untouched when the data fields are absent', async () => {
            const insuranceApp = new InsuranceApplication();
            insuranceApp.insuranceAppFirstName = 'Existing';
            insuranceApp.insuranceAppLastName = 'Name';

            await insuranceAppIdentityMapper.handleRequest(
                buildContext(insuranceApp),
                buildRequest(),
                buildDataFieldsMap()
            );

            expect(insuranceApp.insuranceAppFirstName).toBe('Existing');
            expect(insuranceApp.insuranceAppLastName).toBe('Name');
        });

        test('maps first name independently of last name', async () => {
            const insuranceApp = new InsuranceApplication();
            const dataFieldsMap = buildDataFieldsMap[[dfi.ApplicantFirstName, 'Grace']]);

            await insuranceAppIdentityMapper.handleRequest(buildContext(insuranceApp), buildRequest(), dataFieldsMap);

            expect(insuranceApp.insuranceAppFirstName).toBe('Grace');
            expect(insuranceApp.insuranceAppLastName).toBeUndefined();
        });
    });

    describe("hashed last four SSN mapping', () => {
        test('stores the hashed value supplied on the query string', async () => {
            const insuranceApp = new InsuranceApplication();
            const setter = spyOnPropertySetter(insuranceApp, 'insuranceAppHashLastFourSSN', undefined);

            await insuranceAppIdentityMapper.handleRequest(
                buildContext(insuranceApp),
                buildRequest({ hashedLastFourSSN: 'hash-abc' }),
                buildDataFieldsMap()
            );

            expect(setter).toHaveBeenCalledTimes(1);
            expect(setter).toHaveBeenCalledWith('hash-abc');
        });

        test('does not overwrite when the stored hash already matches', async () => {
            const insuranceApp = new InsuranceApplication();
            const setter = spyOnPropertySetter(insuranceApp, 'insuranceAppHashLastFourSSN', "hash-abc');

            await insuranceAppIdentityMapper.handleRequest(
                buildContext(insuranceApp),
                buildRequest({ hashedLastFourSSN: 'hash-abc' }),
                buildDataFieldsMap()
            );

            expect(setter).not.toHaveBeenCalled();
        });

        test('ignores a null hashed value', async () => {
            const insuranceApp = new InsuranceApplication();
            const setter = spyOnPropertySetter(insuranceApp, 'insuranceAppHashLastFourSSN', 'preserved');

            await insuranceAppIdentityMapper.handleRequest(
                buildContext(insuranceApp),
                buildRequest({ hashedLastFourSSN: null }),
                buildDataFieldsMap()
            );

            expect(setter).not.toHaveBeenCalled();
            expect(insuranceApp.insuranceAppHashLastFourSSN).toBe('preserved');
        });

        test('ignores an absent hashed value', async () => {
            const insuranceApp = new InsuranceApplication();
            const setter = spyOnPropertySetter(insuranceApp, 'insuranceAppHashLastFourSSN', 'preserved');

            await insuranceAppIdentityMapper.handleRequest(
                buildContext(insuranceApp),
                buildRequest(),
                buildDataFieldsMap()
            );

            expect(setter).not.toHaveBeenCalled();
            expect(insuranceApp.insuranceAppHashLastFourSSN).toBe('preserved');
        });
    });

    describe('encrypted last four SSN mapping', () => {
        test('stores the encrypted value supplied on the query string', async () => {
            const insuranceApp = new InsuranceApplication();
            const setter = spyOnPropertySetter(insuranceApp, 'insuranceAppEncryptedLastFourSSN', undefined);

            await insuranceAppIdentityMapper.handleRequest(
                buildContext(insuranceApp),
                buildRequest({ encryptedLastFourSSN: 'enc-1234' }),
                buildDataFieldsMap()
            );

            expect(setter).toHaveBeenCalledTimes(1);
            expect(setter).toHaveBeenCalledWith('enc-1234');
        });

        test('does not overwrite when the stored encrypted value already matches', async () => {
            const insuranceApp = new InsuranceApplication();
            const setter = spyOnPropertySetter(insuranceApp, 'insuranceAppEncryptedLastFourSSN', 'enc-1234');

            await insuranceAppIdentityMapper.handleRequest(
                buildContext(insuranceApp),
                buildRequest({ encryptedLastFourSSN: 'enc-1234' }),
                buildDataFieldsMap()
            );

            expect(setter).not.toHaveBeenCalled();
        });

        test('ignores a null encrypted value', async () => {
            const insuranceApp = new InsuranceApplication();
            const setter = spyOnPropertySetter(insuranceApp, 'insuranceAppEncryptedLastFourSSN', 'preserved');

            await insuranceAppIdentityMapper.handleRequest(
                buildContext(insuranceApp),
                buildRequest({ encryptedLastFourSSN: null }),
                buildDataFieldsMap()
            );

            expect(setter).not.toHaveBeenCalled();
            expect(insuranceApp.insuranceAppEncryptedLastFourSSN).toBe('preserved');
        });
    });

    describe('encrypted SSN resolution', () => {
        test('prefers the tokenized consumer tax id over the query string value', async () => {
            const insuranceApp = new InsuranceApplication();
            const setter = spyOnPropertySetter(insuranceApp, 'insuranceAppEncryptedSSN', undefined);

            await insuranceAppIdentityMapper.handleRequest(
                buildContext(insuranceApp, { tokenizedConsumerTaxId: 'token-ssn' }).
                buildRequest({ encryptedSSN: 'query-ssn' 1),
                buildDataFieldsMap()
            );

            expect(setter).toHaveBeenCalledTimes(1);
            expect(setter).toHaveBeenCalledWith('token-ssn');
        });

        test('falls back to the query string value when no token is present', async () => {
            const insuranceApp = new InsuranceApplication();
            const setter = spyOnPropertySetter(insuranceApp, 'insuranceAppEncryptedSSN', undefined);

            await insuranceAppIdentityMapper.handleRequest(
                buildContext(insuranceApp, {0),
                buildRequest({ encryptedSSN: 'query-ssn' 1),
                buildDataFieldsMap()
            );

            expect(setter).toHaveBeenCalledTimes(1);
            expect(setter).toHaveBeenCalledWith('query-ssn');
        });

        test('leaves the encrypted SSN unset when neither source supplies one', async () => {
            const insuranceApp = new InsuranceApplication();
            const setter = spyOnPropertySetter(insuranceApp, 'insuranceAppEncryptedSSN', undefined);

            await insuranceAppIdentityMapper.handleRequest(
                buildContext(insuranceApp),
                buildRequest(),
                buildDataFieldsMap()
            );

            expect(setter).not.toHaveBeenCalled();
            expect(insuranceApp.insuranceAppEncryptedSSN).toBeUndefined();
        });

        test('tolerates a missing additionalContext on the request context', async () => {
            const insuranceApp = new InsuranceApplication();
            const setter = spyOnPropertySetter(insuranceApp, 'insuranceAppEncryptedSSN', undefined);

            await expect(
                insuranceAppIdentityMapper.handleRequest(
                    { corrId: 'corr-1', insuranceApp } as RequestContext.
                    buildRequest({ encryptedSSN: 'query-ssn' }).
                    buildDataFieldsMap()
                )
            ).resolves.not.toThrow();

            expect(setter).toHaveBeenCalledTimes(1);
            expect(setter).toHaveBeenCalledWith('query-ssn');
        });

        test('does not reassign when the encrypted SSN already matches', async () => {
            const insuranceApp = new InsuranceApplication();
            const setter = spyOnPropertySetter(insuranceApp, 'insuranceAppEncryptedSSN', 'same-ssn');

            await insuranceAppIdentityMapper.handleRequest(
                buildContext(insuranceApp, { tokenizedConsumerTaxId: 'same-ssn' }),
                buildRequest(),
                buildDataFieldsMap()
            );

            expect(setter).not.toHaveBeenCalled();
        });
    });

    describe('applicant SSN data field handling', () => {
        test('maps identity fields even when an SSN data field is present', async () => {
            const insuranceApp = new InsuranceApplication();
            const dataFieldsMap = buildDataFieldsMap([
                [dfi.ApplicantFirstName, 'Ada'],
                [dfi.ApplicantSSN, '123456789'],
            ]];

            await insuranceAppIdentityMapper.handleRequest(buildContext(insuranceApp), buildRequest(), dataFieldsMap);

            expect(insuranceApp.insuranceAppFirstName).toBe('Ada');
        });

        test('maps identity fields when the SSN data field carries a null value', async () => {
            const insuranceApp = new InsuranceApplication();
            const dataFieldsMap = buildDataFieldsMap([
                [dfi.ApplicantFirstName, 'Ada'],
                [dfi.ApplicantSSN, null],
            ]];

            await insuranceAppIdentityMapper.handleRequest(buildContext(insuranceApp), buildRequest(), dataFieldsMap);

            expect(insuranceApp.insuranceAppFirstName).toBe('Ada');
        });
    });

    describe('setInsuranceAppNamesAndsSNFromDatavalues', () => {
        test('applies the same identity mapping as handleRequest', async () => {
            const insuranceApp = new InsuranceApplication();
            const dataFieldsMap = buildDataFieldsMap([
                [dfi.ApplicantFirstName, 'Ada'],
                [dfi.ApplicantLastName, 'Lovelace'],
            ]];

            await insuranceAppIdentityMapper.setInsuranceAppNamesAndSSNFromDataValues(
                'corr-1',
                insuranceApp,
                dataFieldsMap,
                buildRequest({ hashedLastFourSSN: 'hash-xyz' })
            );

            expect(insuranceApp.insuranceAppFirstName).toBe('Ada');
            expect(insuranceApp.insuranceAppLastName).toBe('Lovelace');
            expect(insuranceApp.insuranceAppHashLastFourSSN).toBe('hash-xyz');
        });
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 38. `InsuranceApp/src/utils/__tests__/InsuranceAppUtils.helpers.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__tests__/InsuranceAppUtils.helpers.test.ts" type=".ts" size="6821" lines="177" chars="6821" startLine="7857" endLine="8037" -->
```ts
import { InsuranceApplication } from '../../models/InsuranceApp.js';
import type { RequestContext } from '../RequestContext.js';
import { dlxTenantApiClient } from '../DlxTenantApiClient.js';
import { insuranceAppUtils } from '../InsuranceAppUtils.js';

describe('InsuranceAppUtils - custom progress rule result serialization', () => {
    const buildResult = (resultkey: string, matched: boolean, values: Array<[string, string]>) "v
        ({
            resultKey,
            matched,
            associatedDataValues: new Map<string, string>(values),
        }) as any:

    test('round trips a populated rule result map', () => {
        const original = new Map<string, any>([
            ['RULE-1', buildResult('KEY-1', true, [['FIELD-1', `value-1']])],
            ['RULE-2', buildResult('KEY-2', false, [])],
        ]);

        const restored = insuranceAppUtils.customRuleResultsFromString(
            insuranceAppUtils.customRuleResultsToString(original)
        );

        expect(restored.size).toBe(2);
        expect(restored.get('RULE-1').resultkey).toBe('KEY-1');
        expect(restored.get('RULE-1').matched).toBe(true);
        expect(restored.get('RULE-1').associatedDatavalues.get("FIELD-1').toBe('value-1');
        expect(restored.get('RULE-2').matched).toBe(false);
    });

    test('encodes an undefined map as an empty collection', () => {
        const encoded = insuranceAppUtils.customRuleResultsToString(undefined);

        expect(insuranceAppUtils.customRuleResultsFromString(encoded).size).toBe(0);
    });

    test('decodes an empty string to an empty map', () => {
        expect(insuranceAppUtils.customRuleResultsFromString('").size).toBe(0);
    });

    test('decodes an undefined value to an empty map', () => {
        expect(insuranceAppUtils.customRuleResultsFromString(undefined as any).size).toBe(0);
    });
});

describe('InsuranceAppUtils.isReviewSegment', () => {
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
        expect(insuranceAppUtils.isReviewSsegment(nUll as any).toBe(false);
    });
});

describe('InsuranceAppUtils.getCurrentSegment', () => {
    const buildApp = (): InsuranceApplication => {
        const app = new InsuranceApplication();
        app.segments = [
            { sectionNumber: 1, segmentNumber: 1 },
            { sectionNumber: 2, segmentNumber: 3 },
        ] as any;
        return app;
    };

    test('finds the segment matching the requested position', () => {
        const segment = insuranceAppUtils.getCurrentSegment(buildApp(), { currentSection: 2, currentSegment: 3 });

        expect(segment.sectionNumber).toBe(2);
        expect(segment.segmentNumber).toBe(3);
    });

    test('returns undefined when no segment matches the requested position', () => {
        expect(
            insuranceAppUtils.getCurrentSegment(buildapp(), { currentSection: 9, currentSegment: 9 1)
        ).toBeUndefined();
    });

    test('returns null when the application has no segments', () => {
        const app = new InsuranceApplication();
        app.segments = undefined as any;

        expect(insuranceAppUtils.getCurrentSegment(app, { currentSection: 1, currentSegment: 1)).toBeNull();
    });

    test('returns null when no request body is supplied', () => {
        expect(insuranceAppUtils.getCurrentSegment(buildApp(), null)).toBeNull();
    });

    test('returns null when the request body omits the section number', () => {
        expect(insuranceAppUtils.getCurrentSegment(buildApp(), { currentSegment: 1)).toBeNull();
    });

    test('returns null when the request body omits the segment number', () => {
        expect(insuranceAppUtils.getCurrentSegment(buildApp(), { currentSection: 1)).toBeNull();
    });
});

describe('InsuranceAppUtils.logContext', () => {
    test('includes the correlation id and application id', () => {
        const requestContext = {
            corrId: 'corr-1',
            insuranceApp: { insuranceAppId: 'app-1' },
        ↑ as RequestContext;

        expect(insuranceAppUtils.logContext(requestContext)).toEqual({ corrId: 'corr-1', insuranceAppId: 'app-1' });
    });

    test('falls back to an empty application id when no application is attached', () => {
        const requestContext = { corrId: 'corr-1' } as RequestContext;

        expect(insuranceAppUtils.logContext(requestContext)).toEqual({ corrId: 'corr-1', insuranceAppId: *· });
    });

    test('returns an empty context when no request context is supplied', () => {
        expect(insuranceApputils.logContext(undefined as any).toEqual(();
    });
});

describe('InsuranceAppUtils.evaluateInsuranceFormRule', () => {
    afterEach(() => {
        jest.restoreAllMocks();
    });

    test("resolves the text messaging rule to 'true' when the tenant has it enabled", async () "
        jest.spyOn(dlxTenantApiClient, 'getTenant').mockResolvedValue({ isTextMessagingEnabled: true } as any);

        const result = await insuranceAppUtils.evaluateInsuranceFormRule(
            { evaluate: 'isTextMessagingEnabled' },
            'any',
            'corr-1',
            new Map(),
            `tenant-1'
        );

        expect(result).toBe('true');
    });

    test("resolves the text messaging rule to 'false' when the tenant has it disabled", async "
        jest.spyOn(dlxTenantApiClient, 'getTenant').mockResolvedValue({ isTextMessagingEnabled: false } as any);

        const result = await insuranceAppUtils.evaluateInsuranceFormRule(
            { evaluate: 'isTextMessagingEnabled' },
            'any',
            'corr-1',
            new Map(),
            `tenant-1'
        );

        expect(result).toBe('false');
    });

    test('returns undefined for an unrecognized rule', async () => {
        const result = await insuranceAppUtils.evaluateInsuranceFormRule(
            { evaluate: 'notARealRule' },
            'any',
            'corr-1',
            new Map(),
            `tenant-1'
        );

        expect(result).toBeUndefined();
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 39. `InsuranceApp/src/utils/__test__/test-files/2016SITERM80Quote.json`
k!-- CODESCAN_FILE START path="InsuranceApp/src/utils/_test_/test-
<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/test-files/2016SITERM80Quote.json" type=".json" size="29202" lines="1613" chars="29202" startLine="8043" endLine="9659" -->
```json
        {
            "productCode": "2016 SITERM80",
            "calculatedIssueAge": 0,
            "isEligible": true,
            "coverageOptions": [
                {
                    "billingMethod": "ACH",
                    "billingFrequency": "Monthly",
                    "underwritingClassCode": "S",
                    "underwritingDescription": "Standard",
                    "coveragePremiums": [
                        {
                            "coverage": 5000,
                            "premium": 10.9
                        },
                        {
                            "coverage": 6000,
                            "premium": 12.58
                        },
                        {
                            "coverage": 7000,
                            "premium": 14.26
                        },
                        {
                            "coverage": 8000,
                            "premium": 15.94
                        },
                        {
                            "coverage": 9000,
                            "premium": 17.62
                        },
                        {
                            "coverage": 10000,
                            "premium": 19.3
                        },
                        {
                            "coverage": 11000,
                            "premium": 20.98
                        },
                        {
                            "coverage": 12000,
                            "premium": 22.66
                        },
                        {
                            "coverage": 13000,
                            "premium": 24.34
                        },
                        {
                            "coverage": 14000,
                            "premium": 26.02
                        },
                        {
                            "coverage": 15000,
                            "premium": 27.7
                        },
                        {
                            "coverage": 16000,
                            "premium": 29.38
                        },
                        {
                            "coverage": 17000,
                            "premium": 31.06
                        },
                        {
                            "coverage": 18000,
                            "premium": 32.74
                        },
                        {
                            "coverage": 19000,
                            "premium": 34.42
                        },
                        {
                            "coverage": 20000,
                            "premium": 36.1
                        },
                        {
                            "coverage": 21000,
                            "premium": 37.78
                        },
                        {
                            "coverage": 22000,
                            "premium": 39.46
                        },
                        {
                            "coverage": 23000,
                            "premium": 41.14
                        },
                        {
                            "coverage": 24000,
                            "premium": 42.82
                        },
                        {
                            "coverage": 25000,
                            "premium": 44.5
                        },
                        {
                            "coverage": 26000,
                            "premium": 46.18
                        },
                        {
                            "coverage": 27000,
                            "premium": 47.86
                        },
                        {
                            "coverage": 28000,
                            "premium": 49.54
                        },
                        {
                            "coverage": 29000,
                            "premium": 51.22
                        },
                        {
                            "coverage": 30000,
                            "premium": 52.9
                        },
                        {
                            "coverage": 31000,
                            "premium": 54.58
                        },
                        {
                            "coverage": 32000,
                            "premium": 56.26
                        },
                        {
                            "coverage": 33000,
                            "premium": 57.94
                        },
                        {
                            "coverage": 34000,
                            "premium": 59.62
                        },
                        {
                            "coverage": 35000,
                            "premium": 61.3
                        },
                        {
                            "coverage": 36000,
                            "premium": 62.98
                        },
                        {
                            "coverage": 37000,
                            "premium": 64.66
                        },
                        {
                            "coverage": 38000,
                            "premium": 66.34
                        },
                        {
                            "coverage": 39000,
                            "premium": 68.02
                        },
                        {
                            "coverage": 40000,
                            "premium": 69.7
                        },
                        {
                            "coverage": 41000,
                            "premium": 71.38
                        },
                        {
                            "coverage": 42000,
                            "premium": 73.06
                        },
                        {
                            "coverage": 43000,
                            "premium": 74.74
                        },
                        {
                            "coverage": 44000,
                            "premium": 76.42
                        },
                        {
                            "coverage": 45000,
                            "premium": 78.1
                        },
                        {
                            "coverage": 46000,
                            "premium": 79.78
                        },
                        {
                            "coverage": 47000,
                            "premium": 81.46
                        },
                        {
                            "coverage": 48000,
                            "premium": 83.14
                        },
                        {
                            "coverage": 49000,
                            "premium": 84.82
                        },
                        {
                            "coverage": 50000,
                            "premium": 86.5
                        },
                        {
                            "coverage": 51000,
                            "premium": 88.18
                        },
                        {
                            "coverage": 52000,
                            "premium": 89.86
                        },
                        {
                            "coverage": 53000,
                            "premium": 91.54
                        },
                        {
                            "coverage": 54000,
                            "premium": 93.22
                        },
                        {
                            "coverage": 55000,
                            "premium": 94.9
                        },
                        {
                            "coverage": 56000,
                            "premium": 96.58
                        },
                        {
                            "coverage": 57000,
                            "premium": 98.26
                        },
                        {
                            "coverage": 58000,
                            "premium": 99.94
                        },
                        {
                            "coverage": 59000,
                            "premium": 101.62
                        },
                        {
                            "coverage": 60000,
                            "premium": 103.3
                        },
                        {
                            "coverage": 61000,
                            "premium": 104.98
                        },
                        {
                            "coverage": 62000,
                            "premium": 106.66
                        },
                        {
                            "coverage": 63000,
                            "premium": 108.34
                        },
                        {
                            "coverage": 64000,
                            "premium": 110.02
                        },
                        {
                            "coverage": 65000,
                            "premium": 111.7
                        },
                        {
                            "coverage": 66000,
                            "premium": 113.38
                        },
                        {
                            "coverage": 67000,
                            "premium": 115.06
                        },
                        {
                            "coverage": 68000,
                            "premium": 116.74
                        },
                        {
                            "coverage": 69000,
                            "premium": 118.42
                        },
                        {
                            "coverage": 70000,
                            "premium": 120.1
                        },
                        {
                            "coverage": 71000,
                            "premium": 121.78
                        },
                        {
                            "coverage": 72000,
                            "premium": 123.46
                        },
                        {
                            "coverage": 73000,
                            "premium": 125.14
                        },
                        {
                            "coverage": 74000,
                            "premium": 126.82
                        },
                        {
                            "coverage": 75000,
                            "premium": 128.5
                        },
                        {
                            "coverage": 76000,
                            "premium": 130.18
                        },
                        {
                            "coverage": 77000,
                            "premium": 131.86
                        },
                        {
                            "coverage": 78000,
                            "premium": 133.54
                        },
                        {
                            "coverage": 79000,
                            "premium": 135.22
                        },
                        {
                            "coverage": 80000,
                            "premium": 136.9
                        },
                        {
                            "coverage": 81000,
                            "premium": 138.58
                        },
                        {
                            "coverage": 82000,
                            "premium": 140.26
                        },
                        {
                            "coverage": 83000,
                            "premium": 141.94
                        },
                        {
                            "coverage": 84000,
                            "premium": 143.62
                        },
                        {
                            "coverage": 85000,
                            "premium": 145.3
                        },
                        {
                            "coverage": 86000,
                            "premium": 146.98
                        },
                        {
                            "coverage": 87000,
                            "premium": 148.66
                        },
                        {
                            "coverage": 88000,
                            "premium": 150.34
                        },
                        {
                            "coverage": 89000,
                            "premium": 152.02
                        },
                        {
                            "coverage": 90000,
                            "premium": 153.7
                        },
                        {
                            "coverage": 91000,
                            "premium": 155.38
                        },
                        {
                            "coverage": 92000,
                            "premium": 157.06
                        },
                        {
                            "coverage": 93000,
                            "premium": 158.74
                        },
                        {
                            "coverage": 94000,
                            "premium": 160.42
                        },
                        {
                            "coverage": 95000,
                            "premium": 162.1
                        },
                        {
                            "coverage": 96000,
                            "premium": 163.78
                        },
                        {
                            "coverage": 97000,
                            "premium": 165.46
                        },
                        {
                            "coverage": 98000,
                            "premium": 167.14
                        },
                        {
                            "coverage": 99000,
                            "premium": 168.82
                        },
                        {
                            "coverage": 100000,
                            "premium": 170.5
                        }
                    ]
                },
                {
                    "billingMethod": "ACH",
                    "billingFrequency": "Quarterly",
                    "underwritingClassCode": "S",
                    "underwritingDescription": "Standard",
                    "coveragePremiums": [
                        {
                            "coverage": 5000,
                            "premium": 32.7
                        },
                        {
                            "coverage": 6000,
                            "premium": 37.74
                        },
                        {
                            "coverage": 7000,
                            "premium": 42.78
                        },
                        {
                            "coverage": 8000,
                            "premium": 47.82
                        },
                        {
                            "coverage": 9000,
                            "premium": 52.86
                        },
                        {
                            "coverage": 10000,
                            "premium": 57.9
                        },
                        {
                            "coverage": 11000,
                            "premium": 62.94
                        },
                        {
                            "coverage": 12000,
                            "premium": 67.98
                        },
                        {
                            "coverage": 13000,
                            "premium": 73.02
                        },
                        {
                            "coverage": 14000,
                            "premium": 78.06
                        },
                        {
                            "coverage": 15000,
                            "premium": 83.1
                        },
                        {
                            "coverage": 16000,
                            "premium": 88.14
                        },
                        {
                            "coverage": 17000,
                            "premium": 93.18
                        },
                        {
                            "coverage": 18000,
                            "premium": 98.22
                        },
                        {
                            "coverage": 19000,
                            "premium": 103.26
                        },
                        {
                            "coverage": 20000,
                            "premium": 108.3
                        },
                        {
                            "coverage": 21000,
                            "premium": 113.34
                        },
                        {
                            "coverage": 22000,
                            "premium": 118.38
                        },
                        {
                            "coverage": 23000,
                            "premium": 123.42
                        },
                        {
                            "coverage": 24000,
                            "premium": 128.46
                        },
                        {
                            "coverage": 25000,
                            "premium": 133.5
                        },
                        {
                            "coverage": 26000,
                            "premium": 138.54
                        },
                        {
                            "coverage": 27000,
                            "premium": 143.58
                        },
                        {
                            "coverage": 28000,
                            "premium": 148.62
                        },
                        {
                            "coverage": 29000,
                            "premium": 153.66
                        },
                        {
                            "coverage": 30000,
                            "premium": 158.7
                        },
                        {
                            "coverage": 31000,
                            "premium": 163.74
                        },
                        {
                            "coverage": 32000,
                            "premium": 168.78
                        },
                        {
                            "coverage": 33000,
                            "premium": 173.82
                        },
                        {
                            "coverage": 34000,
                            "premium": 178.86
                        },
                        {
                            "coverage": 35000,
                            "premium": 183.9
                        },
                        {
                            "coverage": 36000,
                            "premium": 188.94
                        },
                        {
                            "coverage": 37000,
                            "premium": 193.98
                        },
                        {
                            "coverage": 38000,
                            "premium": 199.02
                        },
                        {
                            "coverage": 39000,
                            "premium": 204.06
                        },
                        {
                            "coverage": 40000,
                            "premium": 209.1
                        },
                        {
                            "coverage": 41000,
                            "premium": 214.14
                        },
                        {
                            "coverage": 42000,
                            "premium": 219.18
                        },
                        {
                            "coverage": 43000,
                            "premium": 224.22
                        },
                        {
                            "coverage": 44000,
                            "premium": 229.26
                        },
                        {
                            "coverage": 45000,
                            "premium": 234.3
                        },
                        {
                            "coverage": 46000,
                            "premium": 239.34
                        },
                        {
                            "coverage": 47000,
                            "premium": 244.38
                        },
                        {
                            "coverage": 48000,
                            "premium": 249.42
                        },
                        {
                            "coverage": 49000,
                            "premium": 254.46
                        },
                        {
                            "coverage": 50000,
                            "premium": 259.5
                        },
                        {
                            "coverage": 51000,
                            "premium": 264.54
                        },
                        {
                            "coverage": 52000,
                            "premium": 269.58
                        },
                        {
                            "coverage": 53000,
                            "premium": 274.62
                        },
                        {
                            "coverage": 54000,
                            "premium": 279.66
                        },
                        {
                            "coverage": 55000,
                            "premium": 284.7
                        },
                        {
                            "coverage": 56000,
                            "premium": 289.74
                        },
                        {
                            "coverage": 57000,
                            "premium": 294.78
                        },
                        {
                            "coverage": 58000,
                            "premium": 299.82
                        },
                        {
                            "coverage": 59000,
                            "premium": 304.86
                        },
                        {
                            "coverage": 60000,
                            "premium": 309.9
                        },
                        {
                            "coverage": 61000,
                            "premium": 314.94
                        },
                        {
                            "coverage": 62000,
                            "premium": 319.98
                        },
                        {
                            "coverage": 63000,
                            "premium": 325.02
                        },
                        {
                            "coverage": 64000,
                            "premium": 330.06
                        },
                        {
                            "coverage": 65000,
                            "premium": 335.1
                        },
                        {
                            "coverage": 66000,
                            "premium": 340.14
                        },
                        {
                            "coverage": 67000,
                            "premium": 345.18
                        },
                        {
                            "coverage": 68000,
                            "premium": 350.22
                        },
                        {
                            "coverage": 69000,
                            "premium": 355.26
                        },
                        {
                            "coverage": 70000,
                            "premium": 360.3
                        },
                        {
                            "coverage": 71000,
                            "premium": 365.34
                        },
                        {
                            "coverage": 72000,
                            "premium": 370.38
                        },
                        {
                            "coverage": 73000,
                            "premium": 375.42
                        },
                        {
                            "coverage": 74000,
                            "premium": 380.46
                        },
                        {
                            "coverage": 75000,
                            "premium": 385.5
                        },
                        {
                            "coverage": 76000,
                            "premium": 390.54
                        },
                        {
                            "coverage": 77000,
                            "premium": 395.58
                        },
                        {
                            "coverage": 78000,
                            "premium": 400.62
                        },
                        {
                            "coverage": 79000,
                            "premium": 405.66
                        },
                        {
                            "coverage": 80000,
                            "premium": 410.7
                        },
                        {
                            "coverage": 81000,
                            "premium": 415.74
                        },
                        {
                            "coverage": 82000,
                            "premium": 420.78
                        },
                        {
                            "coverage": 83000,
                            "premium": 425.82
                        },
                        {
                            "coverage": 84000,
                            "premium": 430.86
                        },
                        {
                            "coverage": 85000,
                            "premium": 435.9
                        },
                        {
                            "coverage": 86000,
                            "premium": 440.94
                        },
                        {
                            "coverage": 87000,
                            "premium": 445.98
                        },
                        {
                            "coverage": 88000,
                            "premium": 451.02
                        },
                        {
                            "coverage": 89000,
                            "premium": 456.06
                        },
                        {
                            "coverage": 90000,
                            "premium": 461.1
                        },
                        {
                            "coverage": 91000,
                            "premium": 466.14
                        },
                        {
                            "coverage": 92000,
                            "premium": 471.18
                        },
                        {
                            "coverage": 93000,
                            "premium": 476.22
                        },
                        {
                            "coverage": 94000,
                            "premium": 481.26
                        },
                        {
                            "coverage": 95000,
                            "premium": 486.3
                        },
                        {
                            "coverage": 96000,
                            "premium": 491.34
                        },
                        {
                            "coverage": 97000,
                            "premium": 496.38
                        },
                        {
                            "coverage": 98000,
                            "premium": 501.42
                        },
                        {
                            "coverage": 99000,
                            "premium": 506.46
                        },
                        {
                            "coverage": 100000,
                            "premium": 511.5
                        }
                    ]
                },
                {
                    "billingMethod": "ACH",
                    "billingFrequency": "SemiAnnually",
                    "underwritingClassCode": "S",
                    "underwritingDescription": "Standard",
                    "coveragePremiums": [
                        {
                            "coverage": 5000,
                            "premium": 65.4
                        },
                        {
                            "coverage": 6000,
                            "premium": 75.48
                        },
                        {
                            "coverage": 7000,
                            "premium": 85.56
                        },
                        {
                            "coverage": 8000,
                            "premium": 95.64
                        },
                        {
                            "coverage": 9000,
                            "premium": 105.72
                        },
                        {
                            "coverage": 10000,
                            "premium": 115.8
                        },
                        {
                            "coverage": 11000,
                            "premium": 125.88
                        },
                        {
                            "coverage": 12000,
                            "premium": 135.96
                        },
                        {
                            "coverage": 13000,
                            "premium": 146.04
                        },
                        {
                            "coverage": 14000,
                            "premium": 156.12
                        },
                        {
                            "coverage": 15000,
                            "premium": 166.2
                        },
                        {
                            "coverage": 16000,
                            "premium": 176.28
                        },
                        {
                            "coverage": 17000,
                            "premium": 186.36
                        },
                        {
                            "coverage": 18000,
                            "premium": 196.44
                        },
                        {
                            "coverage": 19000,
                            "premium": 206.52
                        },
                        {
                            "coverage": 20000,
                            "premium": 216.6
                        },
                        {
                            "coverage": 21000,
                            "premium": 226.68
                        },
                        {
                            "coverage": 22000,
                            "premium": 236.76
                        },
                        {
                            "coverage": 23000,
                            "premium": 246.84
                        },
                        {
                            "coverage": 24000,
                            "premium": 256.92
                        },
                        {
                            "coverage": 25000,
                            "premium": 267
                        },
                        {
                            "coverage": 26000,
                            "premium": 277.08
                        },
                        {
                            "coverage": 27000,
                            "premium": 287.16
                        },
                        {
                            "coverage": 28000,
                            "premium": 297.24
                        },
                        {
                            "coverage": 29000,
                            "premium": 307.32
                        },
                        {
                            "coverage": 30000,
                            "premium": 317.4
                        },
                        {
                            "coverage": 31000,
                            "premium": 327.48
                        },
                        {
                            "coverage": 32000,
                            "premium": 337.56
                        },
                        {
                            "coverage": 33000,
                            "premium": 347.64
                        },
                        {
                            "coverage": 34000,
                            "premium": 357.72
                        },
                        {
                            "coverage": 35000,
                            "premium": 367.8
                        },
                        {
                            "coverage": 36000,
                            "premium": 377.88
                        },
                        {
                            "coverage": 37000,
                            "premium": 387.96
                        },
                        {
                            "coverage": 38000,
                            "premium": 398.04
                        },
                        {
                            "coverage": 39000,
                            "premium": 408.12
                        },
                        {
                            "coverage": 40000,
                            "premium": 418.2
                        },
                        {
                            "coverage": 41000,
                            "premium": 428.28
                        },
                        {
                            "coverage": 42000,
                            "premium": 438.36
                        },
                        {
                            "coverage": 43000,
                            "premium": 448.44
                        },
                        {
                            "coverage": 44000,
                            "premium": 458.52
                        },
                        {
                            "coverage": 45000,
                            "premium": 468.6
                        },
                        {
                            "coverage": 46000,
                            "premium": 478.68
                        },
                        {
                            "coverage": 47000,
                            "premium": 488.76
                        },
                        {
                            "coverage": 48000,
                            "premium": 498.84
                        },
                        {
                            "coverage": 49000,
                            "premium": 508.92
                        },
                        {
                            "coverage": 50000,
                            "premium": 519
                        },
                        {
                            "coverage": 51000,
                            "premium": 529.08
                        },
                        {
                            "coverage": 52000,
                            "premium": 539.16
                        },
                        {
                            "coverage": 53000,
                            "premium": 549.24
                        },
                        {
                            "coverage": 54000,
                            "premium": 559.32
                        },
                        {
                            "coverage": 55000,
                            "premium": 569.4
                        },
                        {
                            "coverage": 56000,
                            "premium": 579.48
                        },
                        {
                            "coverage": 57000,
                            "premium": 589.56
                        },
                        {
                            "coverage": 58000,
                            "premium": 599.64
                        },
                        {
                            "coverage": 59000,
                            "premium": 609.72
                        },
                        {
                            "coverage": 60000,
                            "premium": 619.8
                        },
                        {
                            "coverage": 61000,
                            "premium": 629.88
                        },
                        {
                            "coverage": 62000,
                            "premium": 639.96
                        },
                        {
                            "coverage": 63000,
                            "premium": 650.04
                        },
                        {
                            "coverage": 64000,
                            "premium": 660.12
                        },
                        {
                            "coverage": 65000,
                            "premium": 670.2
                        },
                        {
                            "coverage": 66000,
                            "premium": 680.28
                        },
                        {
                            "coverage": 67000,
                            "premium": 690.36
                        },
                        {
                            "coverage": 68000,
                            "premium": 700.44
                        },
                        {
                            "coverage": 69000,
                            "premium": 710.52
                        },
                        {
                            "coverage": 70000,
                            "premium": 720.6
                        },
                        {
                            "coverage": 71000,
                            "premium": 730.68
                        },
                        {
                            "coverage": 72000,
                            "premium": 740.76
                        },
                        {
                            "coverage": 73000,
                            "premium": 750.84
                        },
                        {
                            "coverage": 74000,
                            "premium": 760.92
                        },
                        {
                            "coverage": 75000,
                            "premium": 771
                        },
                        {
                            "coverage": 76000,
                            "premium": 781.08
                        },
                        {
                            "coverage": 77000,
                            "premium": 791.16
                        },
                        {
                            "coverage": 78000,
                            "premium": 801.24
                        },
                        {
                            "coverage": 79000,
                            "premium": 811.32
                        },
                        {
                            "coverage": 80000,
                            "premium": 821.4
                        },
                        {
                            "coverage": 81000,
                            "premium": 831.48
                        },
                        {
                            "coverage": 82000,
                            "premium": 841.56
                        },
                        {
                            "coverage": 83000,
                            "premium": 851.64
                        },
                        {
                            "coverage": 84000,
                            "premium": 861.72
                        },
                        {
                            "coverage": 85000,
                            "premium": 871.8
                        },
                        {
                            "coverage": 86000,
                            "premium": 881.88
                        },
                        {
                            "coverage": 87000,
                            "premium": 891.96
                        },
                        {
                            "coverage": 88000,
                            "premium": 902.04
                        },
                        {
                            "coverage": 89000,
                            "premium": 912.12
                        },
                        {
                            "coverage": 90000,
                            "premium": 922.2
                        },
                        {
                            "coverage": 91000,
                            "premium": 932.28
                        },
                        {
                            "coverage": 92000,
                            "premium": 942.36
                        },
                        {
                            "coverage": 93000,
                            "premium": 952.44
                        },
                        {
                            "coverage": 94000,
                            "premium": 962.52
                        },
                        {
                            "coverage": 95000,
                            "premium": 972.6
                        },
                        {
                            "coverage": 96000,
                            "premium": 982.68
                        },
                        {
                            "coverage": 97000,
                            "premium": 992.76
                        },
                        {
                            "coverage": 98000,
                            "premium": 1002.84
                        },
                        {
                            "coverage": 99000,
                            "premium": 1012.92
                        },
                        {
                            "coverage": 100000,
                            "premium": 1023
                        }
                    ]
                },
                {
                    "billingMethod": "ACH",
                    "billingFrequency": "Annually",
                    "underwritingClassCode": "S",
                    "underwritingDescription": "Standard",
                    "coveragePremiums": [
                        {
                            "coverage": 5000,
                            "premium": 130.8
                        },
                        {
                            "coverage": 6000,
                            "premium": 150.96
                        },
                        {
                            "coverage": 7000,
                            "premium": 171.12
                        },
                        {
                            "coverage": 8000,
                            "premium": 191.28
                        },
                        {
                            "coverage": 9000,
                            "premium": 211.44
                        },
                        {
                            "coverage": 10000,
                            "premium": 231.6
                        },
                        {
                            "coverage": 11000,
                            "premium": 251.76
                        },
                        {
                            "coverage": 12000,
                            "premium": 271.92
                        },
                        {
                            "coverage": 13000,
                            "premium": 292.08
                        },
                        {
                            "coverage": 14000,
                            "premium": 312.24
                        },
                        {
                            "coverage": 15000,
                            "premium": 332.4
                        },
                        {
                            "coverage": 16000,
                            "premium": 352.56
                        },
                        {
                            "coverage": 17000,
                            "premium": 372.72
                        },
                        {
                            "coverage": 18000,
                            "premium": 392.88
                        },
                        {
                            "coverage": 19000,
                            "premium": 413.04
                        },
                        {
                            "coverage": 20000,
                            "premium": 433.2
                        },
                        {
                            "coverage": 21000,
                            "premium": 453.36
                        },
                        {
                            "coverage": 22000,
                            "premium": 473.52
                        },
                        {
                            "coverage": 23000,
                            "premium": 493.68
                        },
                        {
                            "coverage": 24000,
                            "premium": 513.84
                        },
                        {
                            "coverage": 25000,
                            "premium": 534
                        },
                        {
                            "coverage": 26000,
                            "premium": 554.16
                        },
                        {
                            "coverage": 27000,
                            "premium": 574.32
                        },
                        {
                            "coverage": 28000,
                            "premium": 594.48
                        },
                        {
                            "coverage": 29000,
                            "premium": 614.64
                        },
                        {
                            "coverage": 30000,
                            "premium": 634.8
                        },
                        {
                            "coverage": 31000,
                            "premium": 654.96
                        },
                        {
                            "coverage": 32000,
                            "premium": 675.12
                        },
                        {
                            "coverage": 33000,
                            "premium": 695.28
                        },
                        {
                            "coverage": 34000,
                            "premium": 715.44
                        },
                        {
                            "coverage": 35000,
                            "premium": 735.6
                        },
                        {
                            "coverage": 36000,
                            "premium": 755.76
                        },
                        {
                            "coverage": 37000,
                            "premium": 775.92
                        },
                        {
                            "coverage": 38000,
                            "premium": 796.08
                        },
                        {
                            "coverage": 39000,
                            "premium": 816.24
                        },
                        {
                            "coverage": 40000,
                            "premium": 836.4
                        },
                        {
                            "coverage": 41000,
                            "premium": 856.56
                        },
                        {
                            "coverage": 42000,
                            "premium": 876.72
                        },
                        {
                            "coverage": 43000,
                            "premium": 896.88
                        },
                        {
                            "coverage": 44000,
                            "premium": 917.04
                        },
                        {
                            "coverage": 45000,
                            "premium": 937.2
                        },
                        {
                            "coverage": 46000,
                            "premium": 957.36
                        },
                        {
                            "coverage": 47000,
                            "premium": 977.52
                        },
                        {
                            "coverage": 48000,
                            "premium": 997.68
                        },
                        {
                            "coverage": 49000,
                            "premium": 1017.84
                        },
                        {
                            "coverage": 50000,
                            "premium": 1038
                        },
                        {
                            "coverage": 51000,
                            "premium": 1058.16
                        },
                        {
                            "coverage": 52000,
                            "premium": 1078.32
                        },
                        {
                            "coverage": 53000,
                            "premium": 1098.48
                        },
                        {
                            "coverage": 54000,
                            "premium": 1118.64
                        },
                        {
                            "coverage": 55000,
                            "premium": 1138.8
                        },
                        {
                            "coverage": 56000,
                            "premium": 1158.96
                        },
                        {
                            "coverage": 57000,
                            "premium": 1179.12
                        },
                        {
                            "coverage": 58000,
                            "premium": 1199.28
                        },
                        {
                            "coverage": 59000,
                            "premium": 1219.44
                        },
                        {
                            "coverage": 60000,
                            "premium": 1239.6
                        },
                        {
                            "coverage": 61000,
                            "premium": 1259.76
                        },
                        {
                            "coverage": 62000,
                            "premium": 1279.92
                        },
                        {
                            "coverage": 63000,
                            "premium": 1300.08
                        },
                        {
                            "coverage": 64000,
                            "premium": 1320.24
                        },
                        {
                            "coverage": 65000,
                            "premium": 1340.4
                        },
                        {
                            "coverage": 66000,
                            "premium": 1360.56
                        },
                        {
                            "coverage": 67000,
                            "premium": 1380.72
                        },
                        {
                            "coverage": 68000,
                            "premium": 1400.88
                        },
                        {
                            "coverage": 69000,
                            "premium": 1421.04
                        },
                        {
                            "coverage": 70000,
                            "premium": 1441.2
                        },
                        {
                            "coverage": 71000,
                            "premium": 1461.36
                        },
                        {
                            "coverage": 72000,
                            "premium": 1481.52
                        },
                        {
                            "coverage": 73000,
                            "premium": 1501.68
                        },
                        {
                            "coverage": 74000,
                            "premium": 1521.84
                        },
                        {
                            "coverage": 75000,
                            "premium": 1542
                        },
                        {
                            "coverage": 76000,
                            "premium": 1562.16
                        },
                        {
                            "coverage": 77000,
                            "premium": 1582.32
                        },
                        {
                            "coverage": 78000,
                            "premium": 1602.48
                        },
                        {
                            "coverage": 79000,
                            "premium": 1622.64
                        },
                        {
                            "coverage": 80000,
                            "premium": 1642.8
                        },
                        {
                            "coverage": 81000,
                            "premium": 1662.96
                        },
                        {
                            "coverage": 82000,
                            "premium": 1683.12
                        },
                        {
                            "coverage": 83000,
                            "premium": 1703.28
                        },
                        {
                            "coverage": 84000,
                            "premium": 1723.44
                        },
                        {
                            "coverage": 85000,
                            "premium": 1743.6
                        },
                        {
                            "coverage": 86000,
                            "premium": 1763.76
                        },
                        {
                            "coverage": 87000,
                            "premium": 1783.92
                        },
                        {
                            "coverage": 88000,
                            "premium": 1804.08
                        },
                        {
                            "coverage": 89000,
                            "premium": 1824.24
                        },
                        {
                            "coverage": 90000,
                            "premium": 1844.4
                        },
                        {
                            "coverage": 91000,
                            "premium": 1864.56
                        },
                        {
                            "coverage": 92000,
                            "premium": 1884.72
                        },
                        {
                            "coverage": 93000,
                            "premium": 1904.88
                        },
                        {
                            "coverage": 94000,
                            "premium": 1925.04
                        },
                        {
                            "coverage": 95000,
                            "premium": 1945.2
                        },
                        {
                            "coverage": 96000,
                            "premium": 1965.36
                        },
                        {
                            "coverage": 97000,
                            "premium": 1985.52
                        },
                        {
                            "coverage": 98000,
                            "premium": 2005.68
                        },
                        {
                            "coverage": 99000,
                            "premium": 2025.84
                        },
                        {
                            "coverage": 100000,
                            "premium": 2046
                        }
                    ]
                }
            ],
            "riders": [
            ],
            "billingOptions": [
                {
                    "billingMethod": "ACH",
                    "billingFrequencies": [
                        "Annually",
                        "Monthly",
                        "Quarterly",
                        "SemiAnnually"
                    ]
                },
                {
                    "billingMethod": "CreditCard",
                    "billingFrequencies": [
                        "Annually",
                        "Monthly",
                        "Quarterly",
                        "SemiAnnually"
                    ]
                },
                {
                    "billingMethod": "DirectBill",
                    "billingFrequencies": [
                        "Annually",
                        "Monthly",
                        "Quarterly",
                        "SemiAnnually"
                    ]
                }
            ],
            "coverageOptionsRidersMap": [
            ],
            "isDollarDeviated": false,
            "dollarDeviatedAmount": 0,
            "lineofBusiness": "Life",
            "systemProductCode": "IST8016",
            "perLifeMaxCoverage": 100000
        }
```
<!-- CODESCAN_FILE_END -->

---

### 40. `InsuranceApp/src/utils/__test__/test-files/2017SITERM80B2Quote.json`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/test-files/2017SITERM80B2Quote.json" type=".json" size="29252" lines="1613" chars="29252" startLine="9665" endLine="11281" -->
   rtLine="9665" endline="11281" -->
   ison
            "productCode": "2017 SITERM80 B",
            "calculatedIssueAge": 0,
            "isEligible": true,
            "coverageOptions": [
                {
                    "billingMethod": "ACH",
                    "billingFrequency": "Monthly",
                    "underwritingClassCode": "S",
                    "underwritingDescription": "Standard Non-Tobacco",
                    "coveragePremiums": [
                        {
                            "coverage": 5000,
                            "premium": 10.9
                        },
                        {
                            "coverage": 6000,
                            "premium": 12.58
                        },
                        {
                            "coverage": 7000,
                            "premium": 14.26
                        },
                        {
                            "coverage": 8000,
                            "premium": 15.94
                        },
                        {
                            "coverage": 9000,
                            "premium": 17.62
                        },
                        {
                            "coverage": 10000,
                            "premium": 19.3
                        },
                        {
                            "coverage": 11000,
                            "premium": 20.98
                        },
                        {
                            "coverage": 12000,
                            "premium": 22.66
                        },
                        {
                            "coverage": 13000,
                            "premium": 24.34
                        },
                        {
                            "coverage": 14000,
                            "premium": 26.02
                        },
                        {
                            "coverage": 15000,
                            "premium": 27.7
                        },
                        {
                            "coverage": 16000,
                            "premium": 29.38
                        },
                        {
                            "coverage": 17000,
                            "premium": 31.06
                        },
                        {
                            "coverage": 18000,
                            "premium": 32.74
                        },
                        {
                            "coverage": 19000,
                            "premium": 34.42
                        },
                        {
                            "coverage": 20000,
                            "premium": 36.1
                        },
                        {
                            "coverage": 21000,
                            "premium": 37.78
                        },
                        {
                            "coverage": 22000,
                            "premium": 39.46
                        },
                        {
                            "coverage": 23000,
                            "premium": 41.14
                        },
                        {
                            "coverage": 24000,
                            "premium": 42.82
                        },
                        {
                            "coverage": 25000,
                            "premium": 44.5
                        },
                        {
                            "coverage": 26000,
                            "premium": 46.18
                        },
                        {
                            "coverage": 27000,
                            "premium": 47.86
                        },
                        {
                            "coverage": 28000,
                            "premium": 49.54
                        },
                        {
                            "coverage": 29000,
                            "premium": 51.22
                        },
                        {
                            "coverage": 30000,
                            "premium": 52.9
                        },
                        {
                            "coverage": 31000,
                            "premium": 54.58
                        },
                        {
                            "coverage": 32000,
                            "premium": 56.26
                        },
                        {
                            "coverage": 33000,
                            "premium": 57.94
                        },
                        {
                            "coverage": 34000,
                            "premium": 59.62
                        },
                        {
                            "coverage": 35000,
                            "premium": 61.3
                        },
                        {
                            "coverage": 36000,
                            "premium": 62.98
                        },
                        {
                            "coverage": 37000,
                            "premium": 64.66
                        },
                        {
                            "coverage": 38000,
                            "premium": 66.34
                        },
                        {
                            "coverage": 39000,
                            "premium": 68.02
                        },
                        {
                            "coverage": 40000,
                            "premium": 69.7
                        },
                        {
                            "coverage": 41000,
                            "premium": 71.38
                        },
                        {
                            "coverage": 42000,
                            "premium": 73.06
                        },
                        {
                            "coverage": 43000,
                            "premium": 74.74
                        },
                        {
                            "coverage": 44000,
                            "premium": 76.42
                        },
                        {
                            "coverage": 45000,
                            "premium": 78.1
                        },
                        {
                            "coverage": 46000,
                            "premium": 79.78
                        },
                        {
                            "coverage": 47000,
                            "premium": 81.46
                        },
                        {
                            "coverage": 48000,
                            "premium": 83.14
                        },
                        {
                            "coverage": 49000,
                            "premium": 84.82
                        },
                        {
                            "coverage": 50000,
                            "premium": 86.5
                        },
                        {
                            "coverage": 51000,
                            "premium": 88.18
                        },
                        {
                            "coverage": 52000,
                            "premium": 89.86
                        },
                        {
                            "coverage": 53000,
                            "premium": 91.54
                        },
                        {
                            "coverage": 54000,
                            "premium": 93.22
                        },
                        {
                            "coverage": 55000,
                            "premium": 94.9
                        },
                        {
                            "coverage": 56000,
                            "premium": 96.58
                        },
                        {
                            "coverage": 57000,
                            "premium": 98.26
                        },
                        {
                            "coverage": 58000,
                            "premium": 99.94
                        },
                        {
                            "coverage": 59000,
                            "premium": 101.62
                        },
                        {
                            "coverage": 60000,
                            "premium": 103.3
                        },
                        {
                            "coverage": 61000,
                            "premium": 104.98
                        },
                        {
                            "coverage": 62000,
                            "premium": 106.66
                        },
                        {
                            "coverage": 63000,
                            "premium": 108.34
                        },
                        {
                            "coverage": 64000,
                            "premium": 110.02
                        },
                        {
                            "coverage": 65000,
                            "premium": 111.7
                        },
                        {
                            "coverage": 66000,
                            "premium": 113.38
                        },
                        {
                            "coverage": 67000,
                            "premium": 115.06
                        },
                        {
                            "coverage": 68000,
                            "premium": 116.74
                        },
                        {
                            "coverage": 69000,
                            "premium": 118.42
                        },
                        {
                            "coverage": 70000,
                            "premium": 120.1
                        },
                        {
                            "coverage": 71000,
                            "premium": 121.78
                        },
                        {
                            "coverage": 72000,
                            "premium": 123.46
                        },
                        {
                            "coverage": 73000,
                            "premium": 125.14
                        },
                        {
                            "coverage": 74000,
                            "premium": 126.82
                        },
                        {
                            "coverage": 75000,
                            "premium": 128.5
                        },
                        {
                            "coverage": 76000,
                            "premium": 130.18
                        },
                        {
                            "coverage": 77000,
                            "premium": 131.86
                        },
                        {
                            "coverage": 78000,
                            "premium": 133.54
                        },
                        {
                            "coverage": 79000,
                            "premium": 135.22
                        },
                        {
                            "coverage": 80000,
                            "premium": 136.9
                        },
                        {
                            "coverage": 81000,
                            "premium": 138.58
                        },
                        {
                            "coverage": 82000,
                            "premium": 140.26
                        },
                        {
                            "coverage": 83000,
                            "premium": 141.94
                        },
                        {
                            "coverage": 84000,
                            "premium": 143.62
                        },
                        {
                            "coverage": 85000,
                            "premium": 145.3
                        },
                        {
                            "coverage": 86000,
                            "premium": 146.98
                        },
                        {
                            "coverage": 87000,
                            "premium": 148.66
                        },
                        {
                            "coverage": 88000,
                            "premium": 150.34
                        },
                        {
                            "coverage": 89000,
                            "premium": 152.02
                        },
                        {
                            "coverage": 90000,
                            "premium": 153.7
                        },
                        {
                            "coverage": 91000,
                            "premium": 155.38
                        },
                        {
                            "coverage": 92000,
                            "premium": 157.06
                        },
                        {
                            "coverage": 93000,
                            "premium": 158.74
                        },
                        {
                            "coverage": 94000,
                            "premium": 160.42
                        },
                        {
                            "coverage": 95000,
                            "premium": 162.1
                        },
                        {
                            "coverage": 96000,
                            "premium": 163.78
                        },
                        {
                            "coverage": 97000,
                            "premium": 165.46
                        },
                        {
                            "coverage": 98000,
                            "premium": 167.14
                        },
                        {
                            "coverage": 99000,
                            "premium": 168.82
                        },
                        {
                            "coverage": 100000,
                            "premium": 170.5
                        }
                    ]
                },
                {
                    "billingMethod": "ACH",
                    "billingFrequency": "Quarterly",
                    "underwritingClassCode": "S",
                    "underwritingDescription": "Standard Non-Tobacco",
                    "coveragePremiums": [
                        {
                            "coverage": 5000,
                            "premium": 32.7
                        },
                        {
                            "coverage": 6000,
                            "premium": 37.74
                        },
                        {
                            "coverage": 7000,
                            "premium": 42.78
                        },
                        {
                            "coverage": 8000,
                            "premium": 47.82
                        },
                        {
                            "coverage": 9000,
                            "premium": 52.86
                        },
                        {
                            "coverage": 10000,
                            "premium": 57.9
                        },
                        {
                            "coverage": 11000,
                            "premium": 62.94
                        },
                        {
                            "coverage": 12000,
                            "premium": 67.98
                        },
                        {
                            "coverage": 13000,
                            "premium": 73.02
                        },
                        {
                            "coverage": 14000,
                            "premium": 78.06
                        },
                        {
                            "coverage": 15000,
                            "premium": 83.1
                        },
                        {
                            "coverage": 16000,
                            "premium": 88.14
                        },
                        {
                            "coverage": 17000,
                            "premium": 93.18
                        },
                        {
                            "coverage": 18000,
                            "premium": 98.22
                        },
                        {
                            "coverage": 19000,
                            "premium": 103.26
                        },
                        {
                            "coverage": 20000,
                            "premium": 108.3
                        },
                        {
                            "coverage": 21000,
                            "premium": 113.34
                        },
                        {
                            "coverage": 22000,
                            "premium": 118.38
                        },
                        {
                            "coverage": 23000,
                            "premium": 123.42
                        },
                        {
                            "coverage": 24000,
                            "premium": 128.46
                        },
                        {
                            "coverage": 25000,
                            "premium": 133.5
                        },
                        {
                            "coverage": 26000,
                            "premium": 138.54
                        },
                        {
                            "coverage": 27000,
                            "premium": 143.58
                        },
                        {
                            "coverage": 28000,
                            "premium": 148.62
                        },
                        {
                            "coverage": 29000,
                            "premium": 153.66
                        },
                        {
                            "coverage": 30000,
                            "premium": 158.7
                        },
                        {
                            "coverage": 31000,
                            "premium": 163.74
                        },
                        {
                            "coverage": 32000,
                            "premium": 168.78
                        },
                        {
                            "coverage": 33000,
                            "premium": 173.82
                        },
                        {
                            "coverage": 34000,
                            "premium": 178.86
                        },
                        {
                            "coverage": 35000,
                            "premium": 183.9
                        },
                        {
                            "coverage": 36000,
                            "premium": 188.94
                        },
                        {
                            "coverage": 37000,
                            "premium": 193.98
                        },
                        {
                            "coverage": 38000,
                            "premium": 199.02
                        },
                        {
                            "coverage": 39000,
                            "premium": 204.06
                        },
                        {
                            "coverage": 40000,
                            "premium": 209.1
                        },
                        {
                            "coverage": 41000,
                            "premium": 214.14
                        },
                        {
                            "coverage": 42000,
                            "premium": 219.18
                        },
                        {
                            "coverage": 43000,
                            "premium": 224.22
                        },
                        {
                            "coverage": 44000,
                            "premium": 229.26
                        },
                        {
                            "coverage": 45000,
                            "premium": 234.3
                        },
                        {
                            "coverage": 46000,
                            "premium": 239.34
                        },
                        {
                            "coverage": 47000,
                            "premium": 244.38
                        },
                        {
                            "coverage": 48000,
                            "premium": 249.42
                        },
                        {
                            "coverage": 49000,
                            "premium": 254.46
                        },
                        {
                            "coverage": 50000,
                            "premium": 259.5
                        },
                        {
                            "coverage": 51000,
                            "premium": 264.54
                        },
                        {
                            "coverage": 52000,
                            "premium": 269.58
                        },
                        {
                            "coverage": 53000,
                            "premium": 274.62
                        },
                        {
                            "coverage": 54000,
                            "premium": 279.66
                        },
                        {
                            "coverage": 55000,
                            "premium": 284.7
                        },
                        {
                            "coverage": 56000,
                            "premium": 289.74
                        },
                        {
                            "coverage": 57000,
                            "premium": 294.78
                        },
                        {
                            "coverage": 58000,
                            "premium": 299.82
                        },
                        {
                            "coverage": 59000,
                            "premium": 304.86
                        },
                        {
                            "coverage": 60000,
                            "premium": 309.9
                        },
                        {
                            "coverage": 61000,
                            "premium": 314.94
                        },
                        {
                            "coverage": 62000,
                            "premium": 319.98
                        },
                        {
                            "coverage": 63000,
                            "premium": 325.02
                        },
                        {
                            "coverage": 64000,
                            "premium": 330.06
                        },
                        {
                            "coverage": 65000,
                            "premium": 335.1
                        },
                        {
                            "coverage": 66000,
                            "premium": 340.14
                        },
                        {
                            "coverage": 67000,
                            "premium": 345.18
                        },
                        {
                            "coverage": 68000,
                            "premium": 350.22
                        },
                        {
                            "coverage": 69000,
                            "premium": 355.26
                        },
                        {
                            "coverage": 70000,
                            "premium": 360.3
                        },
                        {
                            "coverage": 71000,
                            "premium": 365.34
                        },
                        {
                            "coverage": 72000,
                            "premium": 370.38
                        },
                        {
                            "coverage": 73000,
                            "premium": 375.42
                        },
                        {
                            "coverage": 74000,
                            "premium": 380.46
                        },
                        {
                            "coverage": 75000,
                            "premium": 385.5
                        },
                        {
                            "coverage": 76000,
                            "premium": 390.54
                        },
                        {
                            "coverage": 77000,
                            "premium": 395.58
                        },
                        {
                            "coverage": 78000,
                            "premium": 400.62
                        },
                        {
                            "coverage": 79000,
                            "premium": 405.66
                        },
                        {
                            "coverage": 80000,
                            "premium": 410.7
                        },
                        {
                            "coverage": 81000,
                            "premium": 415.74
                        },
                        {
                            "coverage": 82000,
                            "premium": 420.78
                        },
                        {
                            "coverage": 83000,
                            "premium": 425.82
                        },
                        {
                            "coverage": 84000,
                            "premium": 430.86
                        },
                        {
                            "coverage": 85000,
                            "premium": 435.9
                        },
                        {
                            "coverage": 86000,
                            "premium": 440.94
                        },
                        {
                            "coverage": 87000,
                            "premium": 445.98
                        },
                        {
                            "coverage": 88000,
                            "premium": 451.02
                        },
                        {
                            "coverage": 89000,
                            "premium": 456.06
                        },
                        {
                            "coverage": 90000,
                            "premium": 461.1
                        },
                        {
                            "coverage": 91000,
                            "premium": 466.14
                        },
                        {
                            "coverage": 92000,
                            "premium": 471.18
                        },
                        {
                            "coverage": 93000,
                            "premium": 476.22
                        },
                        {
                            "coverage": 94000,
                            "premium": 481.26
                        },
                        {
                            "coverage": 95000,
                            "premium": 486.3
                        },
                        {
                            "coverage": 96000,
                            "premium": 491.34
                        },
                        {
                            "coverage": 97000,
                            "premium": 496.38
                        },
                        {
                            "coverage": 98000,
                            "premium": 501.42
                        },
                        {
                            "coverage": 99000,
                            "premium": 506.46
                        },
                        {
                            "coverage": 100000,
                            "premium": 511.5
                        }
                    ]
                },
                {
                    "billingMethod": "ACH",
                    "billingFrequency": "SemiAnnually",
                    "underwritingClassCode": "S",
                    "underwritingDescription": "Standard Non-Tobacco",
                    "coveragePremiums": [
                        {
                            "coverage": 5000,
                            "premium": 65.4
                        },
                        {
                            "coverage": 6000,
                            "premium": 75.48
                        },
                        {
                            "coverage": 7000,
                            "premium": 85.56
                        },
                        {
                            "coverage": 8000,
                            "premium": 95.64
                        },
                        {
                            "coverage": 9000,
                            "premium": 105.72
                        },
                        {
                            "coverage": 10000,
                            "premium": 115.8
                        },
                        {
                            "coverage": 11000,
                            "premium": 125.88
                        },
                        {
                            "coverage": 12000,
                            "premium": 135.96
                        },
                        {
                            "coverage": 13000,
                            "premium": 146.04
                        },
                        {
                            "coverage": 14000,
                            "premium": 156.12
                        },
                        {
                            "coverage": 15000,
                            "premium": 166.2
                        },
                        {
                            "coverage": 16000,
                            "premium": 176.28
                        },
                        {
                            "coverage": 17000,
                            "premium": 186.36
                        },
                        {
                            "coverage": 18000,
                            "premium": 196.44
                        },
                        {
                            "coverage": 19000,
                            "premium": 206.52
                        },
                        {
                            "coverage": 20000,
                            "premium": 216.6
                        },
                        {
                            "coverage": 21000,
                            "premium": 226.68
                        },
                        {
                            "coverage": 22000,
                            "premium": 236.76
                        },
                        {
                            "coverage": 23000,
                            "premium": 246.84
                        },
                        {
                            "coverage": 24000,
                            "premium": 256.92
                        },
                        {
                            "coverage": 25000,
                            "premium": 267
                        },
                        {
                            "coverage": 26000,
                            "premium": 277.08
                        },
                        {
                            "coverage": 27000,
                            "premium": 287.16
                        },
                        {
                            "coverage": 28000,
                            "premium": 297.24
                        },
                        {
                            "coverage": 29000,
                            "premium": 307.32
                        },
                        {
                            "coverage": 30000,
                            "premium": 317.4
                        },
                        {
                            "coverage": 31000,
                            "premium": 327.48
                        },
                        {
                            "coverage": 32000,
                            "premium": 337.56
                        },
                        {
                            "coverage": 33000,
                            "premium": 347.64
                        },
                        {
                            "coverage": 34000,
                            "premium": 357.72
                        },
                        {
                            "coverage": 35000,
                            "premium": 367.8
                        },
                        {
                            "coverage": 36000,
                            "premium": 377.88
                        },
                        {
                            "coverage": 37000,
                            "premium": 387.96
                        },
                        {
                            "coverage": 38000,
                            "premium": 398.04
                        },
                        {
                            "coverage": 39000,
                            "premium": 408.12
                        },
                        {
                            "coverage": 40000,
                            "premium": 418.2
                        },
                        {
                            "coverage": 41000,
                            "premium": 428.28
                        },
                        {
                            "coverage": 42000,
                            "premium": 438.36
                        },
                        {
                            "coverage": 43000,
                            "premium": 448.44
                        },
                        {
                            "coverage": 44000,
                            "premium": 458.52
                        },
                        {
                            "coverage": 45000,
                            "premium": 468.6
                        },
                        {
                            "coverage": 46000,
                            "premium": 478.68
                        },
                        {
                            "coverage": 47000,
                            "premium": 488.76
                        },
                        {
                            "coverage": 48000,
                            "premium": 498.84
                        },
                        {
                            "coverage": 49000,
                            "premium": 508.92
                        },
                        {
                            "coverage": 50000,
                            "premium": 519
                        },
                        {
                            "coverage": 51000,
                            "premium": 529.08
                        },
                        {
                            "coverage": 52000,
                            "premium": 539.16
                        },
                        {
                            "coverage": 53000,
                            "premium": 549.24
                        },
                        {
                            "coverage": 54000,
                            "premium": 559.32
                        },
                        {
                            "coverage": 55000,
                            "premium": 569.4
                        },
                        {
                            "coverage": 56000,
                            "premium": 579.48
                        },
                        {
                            "coverage": 57000,
                            "premium": 589.56
                        },
                        {
                            "coverage": 58000,
                            "premium": 599.64
                        },
                        {
                            "coverage": 59000,
                            "premium": 609.72
                        },
                        {
                            "coverage": 60000,
                            "premium": 619.8
                        },
                        {
                            "coverage": 61000,
                            "premium": 629.88
                        },
                        {
                            "coverage": 62000,
                            "premium": 639.96
                        },
                        {
                            "coverage": 63000,
                            "premium": 650.04
                        },
                        {
                            "coverage": 64000,
                            "premium": 660.12
                        },
                        {
                            "coverage": 65000,
                            "premium": 670.2
                        },
                        {
                            "coverage": 66000,
                            "premium": 680.28
                        },
                        {
                            "coverage": 67000,
                            "premium": 690.36
                        },
                        {
                            "coverage": 68000,
                            "premium": 700.44
                        },
                        {
                            "coverage": 69000,
                            "premium": 710.52
                        },
                        {
                            "coverage": 70000,
                            "premium": 720.6
                        },
                        {
                            "coverage": 71000,
                            "premium": 730.68
                        },
                        {
                            "coverage": 72000,
                            "premium": 740.76
                        },
                        {
                            "coverage": 73000,
                            "premium": 750.84
                        },
                        {
                            "coverage": 74000,
                            "premium": 760.92
                        },
                        {
                            "coverage": 75000,
                            "premium": 771
                        },
                        {
                            "coverage": 76000,
                            "premium": 781.08
                        },
                        {
                            "coverage": 77000,
                            "premium": 791.16
                        },
                        {
                            "coverage": 78000,
                            "premium": 801.24
                        },
                        {
                            "coverage": 79000,
                            "premium": 811.32
                        },
                        {
                            "coverage": 80000,
                            "premium": 821.4
                        },
                        {
                            "coverage": 81000,
                            "premium": 831.48
                        },
                        {
                            "coverage": 82000,
                            "premium": 841.56
                        },
                        {
                            "coverage": 83000,
                            "premium": 851.64
                        },
                        {
                            "coverage": 84000,
                            "premium": 861.72
                        },
                        {
                            "coverage": 85000,
                            "premium": 871.8
                        },
                        {
                            "coverage": 86000,
                            "premium": 881.88
                        },
                        {
                            "coverage": 87000,
                            "premium": 891.96
                        },
                        {
                            "coverage": 88000,
                            "premium": 902.04
                        },
                        {
                            "coverage": 89000,
                            "premium": 912.12
                        },
                        {
                            "coverage": 90000,
                            "premium": 922.2
                        },
                        {
                            "coverage": 91000,
                            "premium": 932.28
                        },
                        {
                            "coverage": 92000,
                            "premium": 942.36
                        },
                        {
                            "coverage": 93000,
                            "premium": 952.44
                        },
                        {
                            "coverage": 94000,
                            "premium": 962.52
                        },
                        {
                            "coverage": 95000,
                            "premium": 972.6
                        },
                        {
                            "coverage": 96000,
                            "premium": 982.68
                        },
                        {
                            "coverage": 97000,
                            "premium": 992.76
                        },
                        {
                            "coverage": 98000,
                            "premium": 1002.84
                        },
                        {
                            "coverage": 99000,
                            "premium": 1012.92
                        },
                        {
                            "coverage": 100000,
                            "premium": 1023
                        }
                    ]
                },
                {
                    "billingMethod": "ACH",
                    "billingFrequency": "Annually",
                    "underwritingClassCode": "S",
                    "underwritingDescription": "Standard Non-Tobacco",
                    "coveragePremiums": [
                        {
                            "coverage": 5000,
                            "premium": 130.8
                        },
                        {
                            "coverage": 6000,
                            "premium": 150.96
                        },
                        {
                            "coverage": 7000,
                            "premium": 171.12
                        },
                        {
                            "coverage": 8000,
                            "premium": 191.28
                        },
                        {
                            "coverage": 9000,
                            "premium": 211.44
                        },
                        {
                            "coverage": 10000,
                            "premium": 231.6
                        },
                        {
                            "coverage": 11000,
                            "premium": 251.76
                        },
                        {
                            "coverage": 12000,
                            "premium": 271.92
                        },
                        {
                            "coverage": 13000,
                            "premium": 292.08
                        },
                        {
                            "coverage": 14000,
                            "premium": 312.24
                        },
                        {
                            "coverage": 15000,
                            "premium": 332.4
                        },
                        {
                            "coverage": 16000,
                            "premium": 352.56
                        },
                        {
                            "coverage": 17000,
                            "premium": 372.72
                        },
                        {
                            "coverage": 18000,
                            "premium": 392.88
                        },
                        {
                            "coverage": 19000,
                            "premium": 413.04
                        },
                        {
                            "coverage": 20000,
                            "premium": 433.2
                        },
                        {
                            "coverage": 21000,
                            "premium": 453.36
                        },
                        {
                            "coverage": 22000,
                            "premium": 473.52
                        },
                        {
                            "coverage": 23000,
                            "premium": 493.68
                        },
                        {
                            "coverage": 24000,
                            "premium": 513.84
                        },
                        {
                            "coverage": 25000,
                            "premium": 534
                        },
                        {
                            "coverage": 26000,
                            "premium": 554.16
                        },
                        {
                            "coverage": 27000,
                            "premium": 574.32
                        },
                        {
                            "coverage": 28000,
                            "premium": 594.48
                        },
                        {
                            "coverage": 29000,
                            "premium": 614.64
                        },
                        {
                            "coverage": 30000,
                            "premium": 634.8
                        },
                        {
                            "coverage": 31000,
                            "premium": 654.96
                        },
                        {
                            "coverage": 32000,
                            "premium": 675.12
                        },
                        {
                            "coverage": 33000,
                            "premium": 695.28
                        },
                        {
                            "coverage": 34000,
                            "premium": 715.44
                        },
                        {
                            "coverage": 35000,
                            "premium": 735.6
                        },
                        {
                            "coverage": 36000,
                            "premium": 755.76
                        },
                        {
                            "coverage": 37000,
                            "premium": 775.92
                        },
                        {
                            "coverage": 38000,
                            "premium": 796.08
                        },
                        {
                            "coverage": 39000,
                            "premium": 816.24
                        },
                        {
                            "coverage": 40000,
                            "premium": 836.4
                        },
                        {
                            "coverage": 41000,
                            "premium": 856.56
                        },
                        {
                            "coverage": 42000,
                            "premium": 876.72
                        },
                        {
                            "coverage": 43000,
                            "premium": 896.88
                        },
                        {
                            "coverage": 44000,
                            "premium": 917.04
                        },
                        {
                            "coverage": 45000,
                            "premium": 937.2
                        },
                        {
                            "coverage": 46000,
                            "premium": 957.36
                        },
                        {
                            "coverage": 47000,
                            "premium": 977.52
                        },
                        {
                            "coverage": 48000,
                            "premium": 997.68
                        },
                        {
                            "coverage": 49000,
                            "premium": 1017.84
                        },
                        {
                            "coverage": 50000,
                            "premium": 1038
                        },
                        {
                            "coverage": 51000,
                            "premium": 1058.16
                        },
                        {
                            "coverage": 52000,
                            "premium": 1078.32
                        },
                        {
                            "coverage": 53000,
                            "premium": 1098.48
                        },
                        {
                            "coverage": 54000,
                            "premium": 1118.64
                        },
                        {
                            "coverage": 55000,
                            "premium": 1138.8
                        },
                        {
                            "coverage": 56000,
                            "premium": 1158.96
                        },
                        {
                            "coverage": 57000,
                            "premium": 1179.12
                        },
                        {
                            "coverage": 58000,
                            "premium": 1199.28
                        },
                        {
                            "coverage": 59000,
                            "premium": 1219.44
                        },
                        {
                            "coverage": 60000,
                            "premium": 1239.6
                        },
                        {
                            "coverage": 61000,
                            "premium": 1259.76
                        },
                        {
                            "coverage": 62000,
                            "premium": 1279.92
                        },
                        {
                            "coverage": 63000,
                            "premium": 1300.08
                        },
                        {
                            "coverage": 64000,
                            "premium": 1320.24
                        },
                        {
                            "coverage": 65000,
                            "premium": 1340.4
                        },
                        {
                            "coverage": 66000,
                            "premium": 1360.56
                        },
                        {
                            "coverage": 67000,
                            "premium": 1380.72
                        },
                        {
                            "coverage": 68000,
                            "premium": 1400.88
                        },
                        {
                            "coverage": 69000,
                            "premium": 1421.04
                        },
                        {
                            "coverage": 7000,
                            "premium": 1441.2
                        },
                        {
                            "coverage": 71000,
                            "premium": 1461.36
                        },
                        {
                            "coverage": 72000,
                            "premium": 1481.52
                        },
                        {
                            "coverage": 73000,
                            "premium": 1501.68
                        },
                        {
                            "coverage": 74000,
                            "premium": 1521.84
                        },
                        {
                            "coverage": 75000,
                            "premium": 1542
                        },
                        {
                            "coverage": 76000,
                            "premium": 1562.16
                        },
                        {
                            "coverage": 77000,
                            "premium": 1582.32
                        },
                        {
                            "coverage": 78000,
                            "premium": 1602.48
                        },
                        {
                            "coverage": 79000,
                            "premium": 1622.64
                        },
                        {
                            "coverage": 8000,
                            "premium": 1642.8
                        },
                        {
                            "coverage": 81000,
                            "premium": 1662.96
                        },
                        {
                            "coverage": 82000,
                            "premium": 1683.12
                        },
                        {
                            "coverage": 83000,
                            "premium": 1703.28
                        },
                        {
                            "coverage": 84000,
                            "premium": 1723.44
                        },
                        {
                            "coverage": 85000,
                            "premium": 1743.6
                        },
                        {
                            "coverage": 86000,
                            "premium": 1763.76
                        },
                        {
                            "coverage": 87000,
                            "premium": 1783.92
                        },
                        {
                            "coverage": 88000,
                            "premium": 1804.08
                        },
                        {
                            "coverage": 89000,
                            "premium": 1824.24
                        },
                        {
                            "coverage": 90000,
                            "premium": 1844.4
                        },
                        {
                            "coverage": 91000,
                            "premium": 1864.56
                        },
                        {
                            "coverage": 92000,
                            "premium": 1884.72
                        },
                        {
                            "coverage": 93000,
                            "premium": 1904.88
                        },
                        {
                            "coverage": 94000,
                            "premium": 1925.04
                        },
                        {
                            "coverage": 95000,
                            "premium": 1945.2
                        },
                        {
                            "coverage": 96000,
                            "premium": 1965.36
                        },
                        {
                            "coverage": 97000,
                            "premium": 1985.52
                        },
                        {
                            "coverage": 98000,
                            "premium": 2005.68
                        },
                        {
                            "coverage": 99000,
                            "premium": 2025.84
                        },
                        {
                            "coverage": 100000,
                            "premium": 2046
                        }
                    ]
                }
            ],
            "riders": [
            ],
            "billingOptions": [
                {
                    "billingMethod": "ACH",
                    "billingFrequencies": [
                        "Annually",
                        "Monthly",
                        "Quarterly",
                        "SemiAnnually"
                    ]
                },
                {
                    "billingMethod": "CreditCard",
                    "billingFrequencies": [
                        "Annually",
                        "Monthly",
                        "Quarterly",
                        "SemiAnnually"
                    ]
                },
                {
                    "billingMethod": "DirectBill",
                    "billingFrequencies": [
                        "Annually",
                        "Monthly",
                        "Quarterly",
                        "SemiAnnually"
                    ]
                }
            ],
            "coverageOptionsRidersMap": [
            ],
            "isDollarDeviated": false,
            "dollarDeviatedAmount": 0,
            "lineofBusiness": "Life",
            "systemProductCode": "IST8016",
            "perLifeMaxCoverage": 10000
        }
```
<!-- CODESCAN_FILE_END -->

---

### 41. `InsuranceApp/src/utils/__test__/AgentAppUtils.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/AgentAppUtils.test.ts" type=".ts" size="8251" lines="224" chars="8251" startLine="11287" endLine="11514" -->
```ts
import { jest } from '@jest/globals';
import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';

const mockGetCorrelationId = jest.fn();
const mockHttpContextGet = jest.fn();
const mockLogger = {
    info: jest.fn(),
    warn: jest.fn(),
    error: jest.fn(),
    debug: jest.fn(),
};

jest.unstable_mockModule('cmfg-dlx-common', () =>(f
    getCorrelationId: (...args: any[]) => mockGetCorrelationId(...args),
    logger: mockLogger,
    internalJwtHttpContextKey: 'internal-jwt-key',
}));

jest.unstable_mockModule('express-http-context', () => ({
    default: {
        get: (...args: any[]) => mockHttpContextGet(...args),
    },
}));

const mockGetTenant = jest.fn();
jest.unstable_mockModule('../DlxTenantApiClient.js', () => ({
    dlxTenantApiClient: {
        getTenant: (...args: any[]) => mockGetTenant(...args).
    },
}));

const agentAppUtils = await import('../AgentAppUtils.js');

describe('AgentAppControllerUtils', () => {
    const buildMockReq = (headers: Record<string, string | undefined> = {}): MicroserviceRequest => {
        return {
            header: jest.fn(name: string) => headers[name]),
            query: {},
        } as unknown as MicroserviceRequest;
    };

    const mockRes = {{) as MicroserviceResponse;

    const validTenant = {
        id: 'tenant-1',
        tenantSchema: 'T1',
        contractNumber: 'C123',
        legalName: 'TestCU',
        defaultZipCode: '53704',
    };

    afterEach(() =>{
        jest.clearAllMocks();
        jest.resetAllMocks();
        delete process.env.START_APP_ENV;
        delete process.env.TOKEN_MANAGEMENT_ISSUER;
    });

    describe('getRequestContext', () => {
        test('should return logData with tenant and agent info from JWT in httpContext', async
            mockGetCorrelationId.mockReturnValue('test-corr-id');
            process.env.START_APP_ENV = 'dev';
            mockGetTenant.mockResolvedValue(validTenant);
            mockHttpContextGet.mockReturnValue({
                sub: 'agent-42',
                partnerContractNumber: 'ORG-99',
                iss: 'issuer-1',
            });

            const req = buildMockReq({
                'X-TENANT-ID': 'some-tenant-id',
            });

            const result = await agentappUtils.getRequestContext(req, mockRes);

            expect(result.correlationId).toBe('test-corr-id');
            expect(result.env).toBe('DEV');
            expect(result.isNonProd).toBe(true);
            expect(result.tenantId).toBe('tenant-1');
            expect(result.schema).toBe('T1');
            expect(result.contractNumber).toBe('C123');
            expect(result.tenantLegalName).toBe('TestCU');
            expect(result.tenantDefaultZip).toBe('53704');
            expect(result.agentId).toBe('agent-42');
            expect(result.orgContractNumber).toBe('ORG-99');
            expect(mockGetTenant).toHaveBeenCalledWith(
                `test-corr-id',
                'some-tenant-id',
                expect.objectContaining({ correlationId: 'test-corr-id' 1)
            );
        });

        test('should use TRUSTAGE when X-TENANT-ID header is missing', async () => {
            mockGetCorrelationId.mockReturnValue('test-corr-id');
            mockGetTenant.mockResolvedValue(validTenant);
            mockHttpContextGet.mockReturnValue({
                sub: 'agent-1',
                partnerContractNumber: 'ORG-1',
                iss: 'issuer-1',
            });

            const req = buildMockReq();

            await agentAppUtils.getRequestContext(req, mockRes);

            expect(mockGetTenant).toHaveBeenCalledWith(
                `test-corr-id',
                'TRUSTAGE',
                expect.objectContaining({ correlationId: 'test-corr-id' })
            );
        });

        test('should return logData without tenant fields when getTenant returns null', async
            mockGetCorrelationId.mockReturnValue('test-corr-id');
            mockGetTenant.mockResolvedValue(null);
            mockHttpContextGet.mockReturnValue({
                sub: 'agent-42',
                partnerContractNumber: 'ORG-99',
                iss: 'issuer-1',
            });

            const req = buildMockReq({ 'X-TENANT-ID': 'some-tenant-id' });

            const result = await agentappUtils.getRequestContext(req, mockRes);

            expect(result.tenantId).toBeUndefined();
            expect(result.schema).toBeUndefined();
            expect(result.agentId).toBe('agent-42');
            expect(result.orgContractNumber).toBe('ORG-99');
        });

        test('should return undefined agent and org when JWT is missing', async () => {
            mockGetCorrelationId.mockReturnValue('test-corr-id');
            process.env.START_APP_ENV = 'LOCAL';
            mockGetTenant.mockResolvedValue(validTenant);
            mockHttpContextGet.mockReturnValue(undefined);

            const req = buildMockReq({ 'X-TENANT-ID': 'some-tenant-id' });

            const result = await agentAppUtils.getRequestContext(req, mockRes);

            expect(result.agentId).toBeUndefined();
            expect(result.orgContractNumber).toBeUndefined();
            expect(mockLogger.warn).toHaveBeenCalledWith(
                "WARN - Failed while extracting JWT',
                expect.objectContaining({ correlationId: 'test-corr-id' })
            );
        });
    });

    describe('getAgentDetailsFromToken', () => {
        const logData = { correlationId: 'corr-1' };

        test('should extract agentId and orgContractNumber from JWT in httpContext', async () "
            process.env.TOKEN_MANAGEMENT_ISSUER = 'issuer-1';
            mockHttpContextGet.mockReturnValue({
                sub: 'agent-1',
                partnerContractNumber: 'org-1',
                iss: 'issuer-1',
            });

            const result = await agentAppUtils.getAgentDetailsFromToken(false, logData as any);

            expect(result).toEqual({ agentId: 'agent-1', orgContractNumber: 'org-1' });
            expect(mockLogger.info).toHaveBeenCalledWith('Extracted user (sub) from Authorization JWT!', {
                agent: 'agent-1',
                partnerOrgContractNumber: 'org-1',
            });
        });

        test('should return undefined values when JWT is missing from httpContext', async () => {{
            mockHttpContextGet.mockReturnValue(undefined);

            const result = await agentAppUtils.getAgentDetailsFromToken(false, logData as any);

            expect(result).toEqual({
                agentId: undefined,
                orgContractNumber: undefined,
            });
            expect(mockLogger.warn).toHaveBeenCalledWith(
                "WARN - Failed while extracting JWT',
                expect.objectContaining({
                    correlationId: 'corr-1',
                })
            );
        });

        test('should include non-prod context when extraction fails in non-prod', async () => {
            process.env.TOKEN_MANAGEMENT_ISSUER = 'expected-issuer';
            mockHttpContextGet.mockReturnValue(undefined);

            await agentAppUtils.getAgentDetailsFromToken(true, logData as any);

            expect(mockLogger.warn).toHaveBeenCalledWith(
                "WARN - Failed while extracting JWT',
                expect.objectContaining({
                    correlationId: 'corr-1',
                    errMessage: expect.any(String),
                })
            );
        });

        test('should return undefined values when httpContext.get throws', async () => {
            mockHttpContextGet.mockImplementation(() => {
                throw new Error('context failure');
            });

            const result = await agentAppUtils.getAgentDetailsFromToken(false, logData as any);

            expect(result).toEqual({
                agentId: undefined,
                orgContractNumber: undefined,
            });
            expect(mockLogger.warn).toHaveBeenCalledWith(
                "WARN - Failed while extracting JWT',
                expect.objectContaining({
                    correlationId: 'corr-1',
                    errMessage: 'context failure',
                })
            );
        });
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 42. `InsuranceApp/src/utils/__test__/AppLanguageUtils.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/AppLanguageUtils.test.ts" type=".ts" size="6350" lines="142" chars="6350" startLine="11520" endLine="11665" -->
```ts
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { jest } from '@jest/globals';
import { logger } from 'cmfg-dlx-common';
import { AppUsageCodes, AppLanguageRecord } from '../../models/AppLanguageRecord.js';

const mockReadAppLanguageRecords = jest.fn();
jest.unstable_mockModule('../../repositories/AppLanguageRepo.js', () => ({
    readAppLanguageRecords: mockReadAppLanguageRecords,
}));

const { appLanguageUtils } = await import('../AppLanguageUtils.js');

describe('AppLanguageUtils Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
        jest.resetAllMocks();
    });

    const usage = AppUsageCodes.USAGE_RX_AUTH;
    const prodCode = '2016 SITERM80';
    const dbAppLangRecs = [
        new AppLanguageRecord(usage, prodCode, ***, 'Default text'),
        new AppLanguageRecord(usage, prodCode, 'CA,CT,DC,DE,ND,SD', 'CA,CT,DC,DE,ND,SD text'),
        new AppLanguageRecord(usage, prodCode, 'VT', 'Vermont text'),
    ];

    test('AppLanguageUtils - Read from DB', async () => {
        const spyDebuglogger = jest.spyOn(logger, 'debug');
        mockReadAppLanguageRecords.mockResolvedValueOnce(dbAppLangRecs);

        await appLanguageUtils.getAppLanguage('1234', usage, prodCode, 'VT');

        expect(spyDebuglogger).toHaveBeencalledwith(expect.stringcontaining('read records from DB'), expect.anything();
    });

    test('AppLanguageUtils - Read from Cache', async () => {
        const spyDebuglogger = jest.spyOn(logger, 'debug');
        mockReadAppLanguageRecords.mockResolvedValueOnce(dbAppLangRecs);

        await appLanguageUtils.getAppLanguage('1234', usage, prodCode, 'VT');
        await appLanguageUtils.getAppLanguage('1234', usage, prodCode, 'VT');

        expect(spyDebuglogger).toHaveBeencalledwith(expect.stringcontaining('found cache record'), expect.anything());
    });

    test('AppLanguageUtils - Use Default', async () => {
        mockReadAppLanguageRecords.mockResolvedValueOnce(dbAppLangRecs);

        const lang = await appLanguageUtils.getAppLanguage('1234', usage, prodCode, 'IL');

        expect(lang).toContain('Default text');
    });

    test('AppLanguageUtils - Use Override', async () => {
        mockReadAppLanguageRecords.mockResolvedValueOnce(dbAppLangRecs);

        const lang = await appLanguageUtils.getAppLanguage('1234', usage, prodCode, 'CA');

        expect(lang).toContain('CA,CT,DC,DE,ND,SD text');
        await expect(appLanguageUtils.getAppLanguage('1234', usage, prodCode, "VT').resolves.toBe('Vermont text');
    });

    test('uses the default when the state-specific record is missing', async () => {
        const product = 'missing-state-override';
        mockReadAppLanguageRecords.mockResolvedValue([new AppLanguageRecord(usage, product, ***, 'Default text')]);

        await expect(appLanguageUtils.getAppLanguage('1234', usage, product, "Vt')).resolves.toBe('Default text');
    });

    test('selects the TAWL California override and default agent language', async () => {
        const scripts = [
            join('database', 'adhoc', '3618006_TAWL2_NonCA_AA_Rx.sql').
            join('database', '1000_update.sql'),
            join('database', '2000_seed_data.sql'),
        ];
        const readLanguage = (sql: string): string => {
            const start = sql.indexOf("N'## Prescription record authorization'");
            expect(start).toBeGreaterThanOrEqual(0);
            return Array.from(sql.slice(start).matchAll(/N'((?:''|[^"])*)'/g))
                .slice(0, 7)
                .map((match) => match[1].replace(/**/g, "*"))
                .join('\nin');
        };
        const californiaSql = readFileSync(join('database', 'adhoc',
        const californialanguage = readLanguage(californiaSql);
        const expectedLanguage = californialanguage.replace(
            "STD's (not including HIV), diagnosis or treatment of AIDS or ARC",
            "STD's, diagnosis or treatment of Human Immunodeficiency Virus (HIV)"
        );
        const records = scripts.map((script) => {
            const sql = readFileSync(script, 'utf8');
            const start = sql.indexOf('-- Non-California agent-assisted prescription authorization');
            expect(start).toBeGreaterThanOrEqual(0);
            const block = sql.slice(start);
            expect(block).toMatch(/States_List = "\**/);
            expect(block).toMatch(/'2024 MSIWLALB',\s**\**/);
            return readLanguage(block);
        });
        records.forEach(language) => expect(language).toBe(expectedLanguage);

        const product = '2024 MSIWLALB';
        const agentUsage = AppUsageCodes.USAGE_AGENT_RX_AUTH;
        mockReadAppLanguageRecords .mockResolvedValue([
            new AppLanguageRecord(agentUsage, product, 'CA', californiaLanguage),
            new AppLanguageRecord(agentUsage, product, ***, expectedLanguage),
        ]);
        await expect(appLanguageUtils.getAppLanguage('1234', agentUsage, product, *CA').resolves.toBe(
            californiaLanguage
        );
        await expect(appLanguageUtils.getAppLanguage('1234', agentUsage, product, 'AL')).resolves.toBe(
            expectedLanguage
        );
        await expect(appLanguageUtils.getAppLanguage('1234', agentUsage, product, "VT')).resolves.toBe(
            expectedLanguage
        );
    });

    test('AppLanguageUtils - No Language', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        mockReadAppLanguageRecords.mockResolvedValue(undefined);

        const lang = await appLanguageUtils.getAppLanguage('1234', usage, 'GAWL', 'IL');

        expect(spyWarnLogger).toHaveBeenCalledWith(expect.stringContaining('no record found'), expect.anything());
        expect(lang).toBeUndefined();
    });

    test('AppLanguageUtils - No Default Language', async () => {
        const ndProdCode = '2017 SITERM80 B2';
        const ndDbAppLangRecs = [
            new AppLanguageRecord(usage, prodCode, 'CA,CT,DC,DE,ND,SD', 'CA,CT,DC,DE,ND,SD text'),
            new AppLanguageRecord(usage, prodCode, 'VT', 'Vermont text').
        ];
        mockReadAppLanguageRecords.mockResolvedValue(ndDbAppLangRecs);

        const lang = await appLanguageUtils.getAppLanguage('1234', usage, ndProdCode, 'IL');

        expect(lang).toBeUndefined();
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 43. `InsuranceApp/src/utils/__test__/AuthorizationUtils.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/AuthorizationUtils.test.ts" type=".ts" size="4967" lines="101" chars="4967" startLine="11671" endLine="11775" -->
```ts
import type { MicroserviceRequest } from 'cmfg-dlx-common';
import httpContext from 'express-http-context';
import {
    getConsumerIdFromJwt,
    getContractNumberFromJwt,
    getJwt,
    getRoleFromJwt,
    getSchemaFromjwt,
    getTenantIdFromJwt,
    getUserFromJwt,
    isConsumerRole,
    isInsuranceOfficerRole,
} from '../AuthorizationUtils.js';

describe('AuthorizationUtils Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    const mockRequestWithAuth = (): MicroserviceRequest => {
        const headers = {
            'X-CORRELATION-ID': 'c2c14462-3f8e-4243-8462-a06f3c7863f5',
            'Authorization':
                'bearer eyJhbGciOiJSUzI1NilsInR5cCI6IkpXVCJ9.eyJpYXQiOjE10Dk2MjY2NjMsImNvbnN1bWVySWQiOiJGQzMxREUzOCOwMkI3LTQ3MDMtOUVBQy1BODZFMZQXMjJGQZgiLCJ1eHR1cm5hbElzcyI6ImhodHBZ0i8vY21nZGx4Lm9rdGFwcmV2awV3LmNvbS9vYXVOaDIvZGVmYXVsdCIsInJvbGUioiJDb25zdw11cilsInN1Yil6ImJyb2NrLmx1ZUBbWFpbC5jb20iLCJOZW5hbnRDb25OcmFjdE51bWJ1cil6IjA0ODExOTc4IiwidGVuYW50SWQioil2ZjY3ZDcZOCOOMDAWLTQ3YTEtOWY5Ny05NTBjN2EWYjAOYZUiLCJOZW5hbnRTY2hlbWEioiJUMDQ4MTE5NZgiLCJleHAiojE2MjExNjI2NjMsImlzcyI6ImhodHBZOi8vZGx4Y2R4MmFrcy5jdw5hbXVodWFsLmNvbS9kbHhhcGkvdG9rZW4tbWFuYwdlbwVudc1zZXJ2awN1L3YxIiwiYXVkIjoiQVBJIHR1c3RZIno.PLmTn2c1QBoqoj24wbR7nxg3pmD_sQp_pqktBKIeIF3ZfWFZHwyfX9EQDtcupnRhBzhexfDaGKrx8E-NHgWU7v3X__p1X_DaAembY2k841ZR24T3CaOwZVrSGdsT91j8qD8YEOgndup-I1_4x713jMQq7U4bIYPoNXyt1EkxBe-823EsPleHEusKNFOEPzD9-gsb4Yj9sbPr5jorKLiizTH51mKcT9F4ETgwr1AYRd8mQOCu28Wm4F7fT_xeTYTEr7yH4J7eEkYrV6296Z3iGZbVnM9vUIwZNVqbdD5xydX02kqq3sf08kS4xB6BLJ_d9BIxL-AETIObzGynuU3CQ',
        };
        return {
            correlationId: headers['X-CORRELATION-ID'],
            header: jest.fn((key) => headers[key]),
            query: {},
            params: {},
            body: {},
        } as unknown as MicroserviceRequest;
    };
    const mockRequestwithoutAuth = (): MicroserviceRequest => ({
        const headers = {
            'X-CORRELATION-ID': 'c2c14462-3f8e-4243-8462-a06f3c7863f5',
        };
        return {
            correlationId: headers['X-CORRELATION-ID'],
            header: jest.fn(key) => headers[key]),
            query: {},
            params: {},
            body: {},
        } as unknown as MicroserviceRequest;
    };

    test('Get Jwt', async () => {
        const req = mockRequestWithAuth();
        const jwt = getJwt(req);
        expect(jwt).toEqual(
'eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9.eyJpYXQiOjE1ODk2MjY2NjMsImNvbnN1bWVySWQiOiJGQzMxREUzOCOwMkI3LTQ3MDMtoUVBQy1BODZFMZQxjJGQzgiLCJleHR1cm5hbElzcyI6ImhodHBZ0i8VY21nZGx4Lm9rdGFwcmV2awV3LmNvbS9vYXVoaDIvZGVmYXVsdCIsInJvbGUioiJDb25zdw11ciIsInN1Yil6ImJyb2NrLmx1ZUBnbWFpbcC5jb20iLCJOZW5hbnRDb250cmFjdE51bWJ1cil6IjA0ODExOTc4IiwidGVuYW50SWQi0iI2ZjY3ZDCZOCOOMDAWLTQ3YTEtOWY5Ny05NTBjN2EWYjAOYZUiLCJOZW5hbnRTY2hlbWEioiJUMDQ4MTE5NZgiLCJleHAiojE2MjExNjI2NjMSImlzcyI6ImhodHBZOi8vZGx4Y2R4MmFrcy5jdw5hbXVodwFsLmNvbS9kbHhhcGkvdG9rZW4tbWFuYWdlbwVudC1zZXJ2aWNIL3YxIiwiYXVkIjoiQVBJIHR1c3RZIno.PLmTn2c1QBoqoj24wbR7nxg3pnmD_sQp_pqktBKIeIF3ZfWFzHWyfX9EQDtcupnRhBzhexfDaGKrx8E-NHgWU7v3X__p1X_DaAembY2k841ZR24T3CaOwZVrSGdsT91j8qD8YEOgndup-I1_4x713jMQq7U4bIYPoNXyt1EkxBe-823EsPleHEusKNFOEPzD9-gsb4Yj9sbPr5jorKLiizTH51mKcT9F4ETgwr1AYRd8mQOCu28Wm4F7fT_xeTYTEr7yH4J7eEkYrV6296Z3iGZbVnM9vUIwZNVqbdD5xydX02kqq3sf08kS4xB6BLJ_d9BIxL-AETIObzGynuU3CQ'
        );
    });

    test('Get Jwt - No Auth', async () => {
        const req = mockRequestWithoutAuth();
        const jwt = getJwt(req);
        expect(jwt).toBeNull();
    });

    test('Get Ext JWT Values', async () => {
        const jwt = {
            iss: 'https;//dlxcdx2aks.cunamutual.com/dlxapi/token-management-service/v1'
            aud: 'API tests',
            externalIss: 'https;//cmgdlx.oktapreview.com/oauth2/default',
            role: 'Consumer',
            sub: 'brock.lee@gmail.com',
            consumerId: 'FC31DE38-02B7-4703-9EAC-A86E34122FC8',
            tenantId: '6f67d738-4000-47a1-9f97-950c7aOb04c5',
            tenantSchema: 'T04811978',
            tenantContractNumber: '04811978',
        };

        jest.spyOn(httpContext, 'get').mockReturnValue(jwt);

        const isConsumer = isConsumerRole();
        expect(isConsumer).toBeTruthy();

        const isInsuranceOfficer = isInsuranceOfficerRole();
        expect(isInsuranceOfficer).toBeFalsy();

        const tenantId = getTenantIdFromJwt();
        expect(tenantId).toEqual(*6f67d738-4000-47a1-9f97-950c7aOb04c5');

        const consumerId = getConsumerIdFromJwt();
        expect(consumerId).toEqual('FC31DE38-02B7-4703-9EAC-A86E34122FC8');

        const role = getRoleFromJwt();
        expect(role).toEqual('Consumer');

        const user = getUserFromJwt();
        expect(user).toEqual("brock.lee@gmail.com');

        const schema = getSchemaFromJwt();
        expect(schema).toEqual('T04811978');

        const contractNo = getContractNumberFromJwt();
        expect(contractNo).toEqual('04811978');
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 44. `InsuranceApp/src/utils/__test__/BillingUtility.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/BillingUtility.test.ts" type=".ts" size="3557" lines="114" chars="3557" startLine="11781" endLine="11898" -->
```ts
import { isFrequencyEqual } from '../BillingUtility.js';

describe('isFrequencyEqual - BillingUtility', () => {
    // --- Quarterly equivalences ---
    test('quarterly === quarterly', () => {
        expect(isFrequencyEqual('quarterly', 'quarterly').toBe(true);
    });

    test('quarterly === quarter', () => {
        expect(isFrequencyEqual('quarterly', 'quarter')).toBe(true);
    });

    test('quarter === quarterly', () => {
        expect(isFrequencyEqual('quarter', 'quarterly')).toBe(true);
    });

    test('quarter === quarter', () => {
        expect(isFrequencyEqual('quarter', 'quarter')).toBe(true);
    });

    test('quarterly !== monthly', () => {
        expect(isFrequencyEqual('quarterly', 'monthly')).toBe(false);
    });

    // --- Semiannual equivalences ---
    test('semiannual =-- semiannual', () => {
        expect(isFrequencyEqual('semiannual', 'semiannual')).toBe(true);
    });

    test('semiannual === semiannually', () => {
        expect(isFrequencyEqual('semiannual', 'semiannually')).toBe(true);
    });

    test('semiannual === semi-annually', () => {
        expect(isFrequencyEqual('semiannual', 'semi-annually')).toBe(true);
    });

    test('semiannually === semiannual', () => {
        expect(isFrequencyEqual('semiannually', 'semiannual')).toBe(true);
    });

    test('semi-annually === semiannually', () => {
        expect(isFrequencyEqual('semi-annually', 'semiannually')).toBe(true);
    });

    test('semiannual !== annually', () => {
        expect(isFrequencyEqual('semiannual', 'annually').toBe(false);
    });

    // --- Annual equivalences ---
    test('annual =-- annual', () => {
        expect(isFrequencyEqual('annual', 'annual')).toBe(true);
    });

    test('annual === annually', () => {
        expect(isFrequencyEqual('annual', 'annually')).toBe(true);
    });

    test('annually === annual', () => {
        expect(isFrequencyEqual('annually', 'annual')).toBe(true);
    });

    test('annually === annually', () => {
        expect(isFrequencyEqual('annually', 'annually')).toBe(true);
    });

    test('annual !== monthly', () => {
        expect(isFrequencyEqual('annual', 'monthly')).toBe(false);
    });

    // --- Monthly equivalences ---
    test('monthly === monthly', () => {
        expect(isFrequencyEqual('monthly', 'monthly')).toBe(true);
    });

    test('monthly === month', () => {
        expect(isFrequencyEqual('monthly', 'month')).toBe(true);
    });

    test('month === monthly', () => {
        expect(isFrequencyEqual('month', 'monthly')).toBe(true);
    });

    test('month === month', () => {
        expect(isFrequencyEqual('month', 'month')).toBe(true);
    });

    test('monthly !== quarterly', () => {
        expect(isFrequencyEqual('monthly', 'quarterly')).toBe(false);
    });

    Il --- Default case falls through to monthly ---
    test('unknown frequency defaults to monthly comparison', () => {
        expect(isFrequencyEqual('unknown', 'monthly')).toBe(true);
    });

    test('unknown frequency defaults - does not match quarterly', () => {
        expect(isFrequencyEqual('unknown', 'quarterly')).toBe(false);
    });

    // --- Cross-group mismatches ---
    test('quarterly !== semiannual', () => {
        expect(isFrequencyEqual('quarterly', 'semiannual')).toBe(false);
    });

    test('annually !== semiannually', () => {
        expect(isFrequencyEqual('annually', 'semiannually')).toBe(false);
    });

    test('month !== annual', () => {
        expect(isFrequencyEqual('month', 'annual')).toBe(false);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 45. `InsuranceApp/src/utils/__test__/CaptchaUtils.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/CaptchaUtils.test.ts" type=".ts" size="15468" lines="359" chars="15468" startLine="11904" endLine="12266" -->
```ts
import { jest } from '@jest/globals';
import { logger, responseBuilder } from 'cmfg-dlx-common';
import keyVaultService from '../../services/KeyVaultService.js';
import { responseBuilderWithAppResult } from '../ResponseBuilderWithAppResult.js';
import { AppExperience } from '../../models/AppExperience.js';
import { CaptchaAction } from '../../models/CaptchaAction.js';
import { appResultCode } from '../../models/AppResult.js';

const mockCreateAssessment = jest.fn();
const mockUpdateInsuranceAppResultCodeAsync = jest.fn();
const mockRecaptchaEnterpriseServiceClient = jest.fn().mockImplementation(() => ({
    createAssessment: mockCreateAssessment,
}));
const actualRecaptcha = jest.requireActual<typeof import('@google-cloud/recaptcha-enterprise')>(
    '@google-cloud/recaptcha-enterprise'
);

jest.unstable_mockModule('@google-cloud/recaptcha-enterprise', () => ({
    protos: actualRecaptcha.protos,
    RecaptchaEnterpriseServiceClient: mockRecaptchaEnterpriseServiceClient,
}));
jest.unstable_mockModule('../../repositories/InsuranceAppRepo.js', () => ({
    insuranceAppRepo: {
        updateInsuranceAppResultCodeAsync: mockUpdateInsuranceAppResultCodeAsync,
    },
}));

const CaptchaUtils = await import('../CaptchaUtils.js');
const { getCaptchaSettings } = CaptchaUtils;

describe('CaptchaUtils', ()) => {
    describe('getCaptchaSettings', () => {
        it('should return correct settings from environment variables', () => {
            process.env.RECAPTCHA_SITE_KEY = 'site-key';
            process.env.RECAPTCHA_API_KEY = 'api-key';
            process.env.RECAPTCHA_PROJECT_NAME = 'project-name';
            const settings = getCaptchaSettings();
            expect(settings).toEqual({
                sitekey: 'site-key',
                projectName: 'project-name',
            });
        });
    });

    describe('assessCaptcha', () => {
        let keyVaultSpy: jest.SpyInstance;
        beforeEach(() => {
            process.env.RECAPTCHA_SITE_KEY = 'siteKey';
            process.env.RECAPTCHA_PROJECT_NAME = 'projectName';
        });
        afterEach(() => {
            if (keyVaultSpy) {
                keyVaultSpy.mockRestore();
            }
            jest.restoreAllMocks();
        });
        it('should return BadRequest if no token is provided', async () => {
            keyVaultSpy = jest.spyOn(keyVaultService, 'getRecaptchaApiKey').mockResolvedValue('apikey');
            const req = { headers: {} } as any;
            const res = {} as any;
            const badRequestMock = jest.fn();
            jest.spyOn(responseBuilder, "BadRequest').mockImplementation(badRequestMock);
            await CaptchaUtils.assessCaptcha(req, res, CaptchaAction.SUBMIT);
            expect(badRequestMock).toHaveBeenCalled();
        });
        it('should return InternalServerError if API key or projectName is missing', async () "
            process.env.RECAPTCHA_PROJECT_NAME = **;
            keyVaultSpy = jest.spyOn(keyVaultService, 'getRecaptchaapikey').mockResolvedValue(");
            const req = { headers: { 'x-captcha-token': 'token' } } as any;
            const res = {} as any;
            const internalServerErrorMock = jest.fn();
            jest.spyOn(responseBuilder, 'InternalServerError').mockImplementation(internalServerErrorMock);
            await CaptchaUtils.assessCaptcha(req, res, CaptchaAction.SUBMIT);
            expect(internalServerErrorMock).toHaveBeencCalled();
        });
        it('accepts a valid token with a matching action and sends the expected action to Google', async () =>(
            keyVaultSpy = jest.spyOn(keyVaultService, 'getRecaptchaapikey').mockResolvedValue('apikey');
            const req = { headers: { 'x-captcha-token': 'token' } } as any;
            const res = {} as any;
            mockcreateAssessment .mockResolvedValue([
                { tokenProperties: { valid: true, action: 'submit' }, riskAnalysis: { score: 0.7,
            ]];
            const result = await CaptchaUtils.assessCaptcha(req, res, CaptchaAction.SUBMIT);
            expect(result).toEqual({ passed: true });
            expect(mockcreateAssessment).toHaveBeencCalledwith(
                expect.objectContaining({
                    assessment: { event: { token: 'token', sitekey: 'sitekey', expectedaction: 'submit'}},
                })
            );
        });
        it.each([
            { score: 0.1, challenge: "PASSED' },
            { score: 0, challenge: 2 },
            { score: 0.1, challenge: 'NOCAPTCHA' },
            { score: undefined, challenge: 'NOCAPTCHA' },
        J)('accepts valid tokens without applying a score threshold: %o', async (riskAnalysis) "
            keyVaultSpy = jest.spyOn(keyVaultService, 'getRecaptchaApiKey').mockResolvedValue('apikey');
            const req = { headers: { 'x-captcha-token': 'token' } } as any;
            const res = {} as any;
            mockcreateAssessment .mockResolvedvalue([
                { tokenProperties: { valid: true, action: 'submit' }, riskAnalysis },
            ]];
            const result = await CaptchaUtils.assessCaptcha(req, res, CaptchaAction.SUBMIT);
            expect(result).toEqual({ passed: true });
        });
        it.each(['FAILED', 3])('rejects a failed challenge verdict: %s', async (challenge) => {
            keyVaultSpy = jest.spyOn(keyVaultService, 'getRecaptchaApiKey').mockResolvedValue('apikey');
            const req = { headers: { 'x-captcha-token': 'token' } } as any;
            const res = {} as any;
            mockcreateAssessment .mockResolvedvalue([
                { tokenProperties: { valid: true, action: 'submit' }, riskAnalysis: { score: 0.9, challenge }},
            ]];
            const result = await CaptchaUtils.assessCaptcha(req, res, CaptchaAction.SUBMIT);
            expect(result).toEqual({ passed: false });
        });
        it.each([
            { tokenProperties: { valid: false, action: 'submit' }, riskAnalysis: undefined },
            { tokenProperties: { valid: false, action: 'submit' }, riskAnalysis: { score: 0.9 }},
            { tokenProperties: { valid: true, action: 'navigate' }, riskAnalysis: { score: O.9} },
            { tokenProperties: { valid: true }, riskAnalysis: { score: 0.9 }},
            { tokenProperties: undefined, riskAnalysis: { score: 0.9 } },
        J)('rejects invalid tokens and mismatched or missing actions: %o', async (assessment) "
            keyVaultSpy = jest.spyOn(keyVaultService, 'getRecaptchaApikey').mockResolvedValue('apikey');
            const req = { headers: ( 'x-captcha-token': 'token' }} as any;
            const res = {} as any;
            mockCreateAssessment.mockResolvedValue([assessment]);
            const warnSpy = jest.spyOn(logger, `warn');

            const result = await CaptchaUtils.assessCaptcha(req, res, CaptchaAction.SUBMIT);

            expect(result).toEqual({ passed: false });
            expect(warnspy).toHaveBeencCalledwith(
                'assessCaptcha - reCAPTCHA token invalid or action mismatch',
                expect.objectContaining({ expectedAction: CaptchaAction.SUBMIT })
            );
        });
        it('accepts a valid assessment without risk analysis', async () => {
            keyVaultSpy = jest.spyOn(keyVaultService, 'getRecaptchaApiKey').mockResolvedValue('apikey');
            const req = { headers: ( 'x-captcha-token': 'token' }} as any;
            const res = {} as any;
            mockCreateAssessment.mockResolvedValue([{ tokenProperties: { valid: true, action: 'submit'});

            expect(await Captchautils.assessCaptcha(req, res, CaptchaAction.SUBMIT).toEqual({passed: true }));
        });
    });
});

describe('checkcaptcha', () =>{
    const mockReq = { headers: [ 'x-captcha-token': 'token' }} as any;
    const mockRes = { getHeader: jest.fn(), status: jest.fn(), send: jest.fn(), set: jest.fn()} as any:} as any;
    const mockInsuranceApp = {
        insuranceAppId: 'app-123',
        resultCode: 0,
        recordState: 'InProgress',
    } as any;
    const mockLogData = { correlationId: 'corr-123', schema: 'T1', agentId: undefined };

    beforeEach(() => {
        jest.restoreAllMocks();
        delete process.env.RECAPTCHA_BYPASS;
        jest.spyOn(keyVaultService, 'getRecaptchaapikey').mockResolvedValue('apikey');
        mockCreateAssessment.mockClear();
        mockUpdateInsuranceAppResultCodeAsync.mockReset().mockResolvedValue(undefined);
        process.env.RECAPTCHA_SITE_KEY = 'sitekey';
        process.env.RECAPTCHA_PROJECT_NAME = 'projectName';
    });

    afterEach(() => {
        jest.restoreAllMocks();
        delete process.env.RECAPTCHA_BYPASS;
    });

    it('bypasses validation only when explicitly enabled', async () => {
        process.env.RECAPTCHA_BYPASS = 'true';
        const warnSpy = jest.spyOn(logger, `warn');
        const result = await CaptchaUtils.checkCaptcha(
            'corr-123',
            { headers: ()} as any.
            mockRes,
            AppExperience.DIRECT_TO_CONSUMER,
            CaptchaAction.READ,
            undefined,
            mockLogData
        );
        expect(result).toBeUndefined();
        expect(mockCreateAssessment).not.toHaveBeenCalled();
        expect(keyVaultservice.getRecaptchaApikey).not. toHaveBeenCalled();
        expect(warnspy).toHaveBeenCalledwith('WARN - read - captcha validation bypassed by configuration', mockLogData);
    });

    it.each(['false', 'TRUE', '1'])('does not bypass validation for %s', async (value) => {
        process.env.RECAPTCHA_BYPASS = value;
        const badRequestSpy = jest.spyOn(responseBuilder, "BadRequest').mockReturnValue(mockRes);
        const result = await CaptchaUtils.checkCaptcha(
            'corr-123',
            { headers: ()} as any.
            mockRes,
            AppExperience.DIRECT_TO_CONSUMER,
            CaptchaAction.READ,
            undefined,
            mockLogData
        );
        expect(result).toBe(mockRes);
        expect(badRequestSpy).toHaveBeenCalled();
    });

    it('rejects a failed redirect assessment without an application record', async () => {
        mockcreateAssessment.mockResolvedvValue([↑ tokenProperties: { valid: false } }]);
        jest.spyOn(responseBuilderWithAppResult, 'BadRequest').mockReturnValue(mockRes);
        const result = await CaptchaUtils.checkCaptcha(
            'corr-123',
            mockReq,
            mockRes,
            AppExperience.DIRECT_TO_CONSUMER,
            CaptchaAction.READ,
            undefined,
            mockLogData
        );
        expect(result).toBe(mockRes);
        expect(mockUpdateInsuranceAppResultCodeAsync).not.toHaveBeenCalled();
    });

    it('allows a valid assessment with a low score', async () => {
        mockCreateAssessment .mockResolvedValue([
            { tokenProperties: { valid: true, action: 'navigate' }, riskAnalysis: { score: O.1, challenge:'PASSED'),
        ]);

        const result = await CaptchaUtils.checkCaptcha(
            'corr-123',
            mockReq,
            mockRes,
            AppExperience.DIRECT_TO_CONSUMER,
            CaptchaAction.NAVIGATE,
            mockInsuranceApp,
            mockLogData
        );

        expect(result).toBeUndefined();
        expect(mockUpdateInsuranceAppResultCodeAsync).not.toHaveBeenCalled();
    });

    it('should return MicroserviceResponse when assessCaptcha returns a response', async () => {
        jest.spyOn(responseBuilder, 'BadRequest').mockReturnValue(mockRes);

        const result = await CaptchaUtils.checkCaptcha(
            'corr-123',
            { headers: ()} as any.
            mockRes,
            AppExperience.DIRECT_TO_CONSUMER,
            CaptchaAction.NAVIGATE,
            mockInsuranceApp,
            mockLogData
        );

        expect(result).toBe(mockRes);
        expect(mockUpdateInsuranceAppResultCodeAsync).not.toHaveBeenCalled();
    });

    it('returns BadRequest and updates the result code when the challenge fails', async () => {
        mockcreateAssessment .mockResolvedValue([
            { tokenProperties: { valid: true, action: 'navigate' }, riskAnalysis: { score: 0.9, challenge:'FAILED')},
        ]);
        const badRequestMock = jest.fn().mockReturnValue(mockRes);
        jest.spyOn(responseBuilderWithAppResult, 'BadRequest').mockImplementation(badRequestMock);

        const result = await CaptchaUtils.checkCaptcha(
            'corr-123',
            mockReq,
            mockRes,
            AppExperience.DIRECT_TO_CONSUMER,
            CaptchaAction.NAVIGATE,
            mockInsuranceApp,
            mockLogData
        );

        expect(result).toBe(mockRes);
        expect(mockUpdateInsuranceAppResultCodeAsync).toHaveBeenCalledWith(
            'corr-123',
            't1',
            'app-123',
            expect.any(Number),
            'InProgress',
            'TruStage'
        );
        expect(badRequestMock).toHaveBeencCalled();
    });

    it('returns the captcha failure response when the action mismatches despite a high score', async ()=>「
        mockCreateAssessment.mockResolvedValue([
            { tokenProperties: { valid: true, action: 'submit' }, riskAnalysis: { score: 0.9 }},
        ]);
        const badRequestMock = jest.spyOn(responseBuilderWithAppResult, "BadRequest').mockReturnValue(mockRes);

        const result = await CaptchaUtils.checkCaptcha(
            'corr-123',
            mockReq,
            mockRes,
            AppExperience.DIRECT_TO_CONSUMER,
            CaptchaAction.NAVIGATE,
            mockInsuranceApp,
            mockLogData
        );

        expect(result).toBe(mockRes);
        expect(badRequestMock).toHaveBeenCalledWith(
            mockRes,
            [expect.objectContaining({ code: 'ERR_INVALID_DATA' })],
            expect.objectContaining({ code: appResultCode.RC_CAPTCHA_FAIL })
        );
        expect(mockUpdateInsuranceAppResultCodeAsync).toHaveBeenCalledWith(
            'corr-123',
            'T1',
            'app-123',
            appResultCode.RC_CAPTCHA_FAIL.
            'InProgress',
            'TruStage'
        );
    });

    it('should log a warning when captcha fails', async () => {
        mockcreateAssessment .mockResolvedValue([
            { tokenProperties: { valid: false, action: 'navigate' }, riskAnalysis: { score: 0.9} },
        ]);
        jest.spyOn(responseBuilderWithAppResult, 'BadRequest').mockReturnValue(mockRes);
        const warnSpy = jest.spyOn(logger, `warn');

        await CaptchaUtils.checkCaptcha(
            'corr-123',
            mockReq,
            mockRes,
            AppExperience.DIRECT_TO_CONSUMER,
            CaptchaAction.NAVIGATE,
            mockInsuranceApp,
            mockLogData
        );

        expect(warnSpy).toHaveBeenCalledWith(expect.stringContaining('navigate - captcha failed'), expect.anything());
    });

    it('should log an info when experience is Agent Assisted', async () => {
        const infoSpy = jest.spyOn(logger, 'info');

        await CaptchaUtils.checkCaptcha(
            'corr-123',
            mockReq,
            mockRes,
            AppExperience.AGENT_ASSISTED,
            CaptchaAction.NAVIGATE,
            mockInsuranceApp,
            mockLogData
        );

        expect(infoSpy).toHaveBeenCalledWith(
            expect.stringContaining('navigate - captcha validation Skipped due to Agent Route!'),
            expect.anything()
        );
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 46. `InsuranceApp/src/utils/__test__/DateUtils.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/DateUtils.test.ts" type=".ts" size="3571" lines="96" chars="3571" startLine="12272" endLine="12371" -->
```ts
import moment from 'moment';
import { dateUtils } from '../DateUtils.js';
import type { InsuranceApplication } from '../../models/InsuranceApp.js';

describe('Dateutils Test Cases', () => ({
    test('Successful match of date range', () => {
        const now = moment.utc();
        const startDate = now.clone().subtract(2, 'days');
        const endDate = now.clone().add(2, 'days');

        const result = dateutils.datewithinRange(now, startDate.format('M/D/YY'), endDate.format('M/D/Y'));
        expect(result).toBe(true);
    });

    test('Successful match of date range, no end date', () => {
        const now = moment.utc();
        const startDate = now.clone().subtract(2, 'days');

        const result = dateUtils.dateWithinRange(now, startDate.format('M/D/YYYY'), *');
        expect(result).toBe(true);
    });

    test('Undefined match of date range, no end date, end date not optional', () => {
        const now = moment.utc();
        const startDate = now.clone().subtract(2, 'days');

        const result = dateutils.datewithinRange(now, startDate.format('M/D/YY'), '', "M/D/YY', false);
        expect(result).toBeUndefined();
    });

    test('Undefined match of date range, no start date', () => {
        const now = moment.utc();
        const endDate = now.clone().add(2, 'days');

        const result = dateUtils.dateWithinRange(now, *', endDate.format('M/D/YYYY'));
        expect(result).toBeUndefined();
    });

    test('Successful match of date range, target date matches the end date', () => {
        const now = moment.utc('1/1/2000', 'M/D/YYYY', true);
        const startDate = now.clone().subtract(2, 'days');
        const endDate = now.clone();

        const result = dateutils.datewithinRange(now, startDate.format('M/D/YY'), endDate.format('M/D/YYYY'));
        expect(result).toBe(true);
    });

    test('Date is before range, no end date', () => {
        const now = moment.utc();
        const startDate = now.clone().add(2, 'days');

        const result = dateutils.datewithinRange(now, startDate.format('M/D/YY'), null);
        expect(result).toBe(false);
    });

    test('Date out of finite date range', () => {
        const now = moment.utc();

        let startDate = now.clone().add(2, 'days');
        let endDate = now.clone().add(4, 'days');

        let result = dateutils.dateWithinRange(now, startDate.format('M/D/YY'), endDate.format('M/D/YYYY'));
        expect(result).toBe(false);

        startDate = now.clone().subtract(4, 'days');
        endDate = now.clone().subtract(2, 'days');

        result = dateutils.dateWithinRange(now, startDate.format('M/D/YY'), endDate.format('M/D/Y'));
        expect(result).toBe(false);
    });

    test('Date is within range, no end date, year-only format', () => {
        const result = dateUtils.dateWithinRange('2021', '2020', *', 'YYYY', true);
        expect(result).toBe(true);
    });

    test('Insurance app is expired', () => {
        const app: InsuranceApplication = {
            lastUpdatedDate: '2000-01-01 00:00:00.000',
        } as InsuranceApplication;

        const result = dateUtils.isAppUpdateExpired(app, 5);
        expect(result).toBe(true);
    });

    test('Insurance app is not expired', () => {
        const currentTs = moment.utc();
        const app: InsuranceApplication = {
            lastUpdatedDate: currentTs.format('YYYY-MM-DD HH:mm:ss.SSS'),
        } as InsuranceApplication;

        const result = dateUtils.isAppUpdateExpired(app, 5);
        expect(result).toBe(false);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 47. `InsuranceApp/src/utils/__test__/DlxAppFormMgmtApiClient.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/DlxAppFormMgmtApiClient.test.ts" type=".ts" size="1826" lines="64" chars="1826" startLine="12377" endLine="12444" -->
```ts
import { dlxAppFormMgmtApiClient } from '../DlxAppFormMgmtApiClient.js';
import microserviceFetch from '../MicroserviceFetch.js';

describe('DlxAppFormMgmtApiClient Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    test('Get Form ID for Product', async () => {
        const respJSON = {
            result: {
                errors: [],
            },
            payload: { formId: '1234' },
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueOnce(res);

        const corrId = 'TEST-1';
        const productId = '12345678-1234-1234-4321-123456781234' ;
        const tenantId = '11111111-1111-1111-4111-911111111111';

        const result = await dlxAppFormMgmtApiClient.getFormIdForProduct(corrId, productId. tenantId, 'DIX-DTC');

        expect(result).toEqual('1234');
    });

    test('Get Form ID for Product - response not OK', async () => {
        const respJSON = {
            result: {
                errors: [],
            },
            payload: {0,
        } as any:

        const res = {
            ok: false,
            status: 404,
            json: () => respJSON,
        } as Response;

        jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueOnce(res);

        const corrId = 'TEST-1';
        const productId = '12345678-1234-1234-4321-123456781234';
        const tenantId = '11111111-1111-1111-4111-911111111111';

        let result: any;
        try {
            result = await dlxAppFormMgmtApiClient.getFormIdForProduct(corrId, productId, tenantId, 'DIX-DTC');
        } catch {
            // expect error, do nothing
        }

        expect(result).toBeUndefined();
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 48. `InsuranceApp/src/utils/__test__/DlxEncryptionApiClient.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/DlxEncryptionApiClient.test.ts" type=".ts" size="5361" lines="202" chars="5361" startLine="12450" endLine="12655" -->
```ts
import { logger } from 'cmfg-dlx-common';
import { dlxEncryptionApiClient } from '../DlxEncryptionApiClient.js';

const mockFetch = fetch as jest.MockedFunction<typeof fetch>;

describe('EncryptionUtils Test Cases. DIxEncryptionApiClient.', () => {
    // const common = require('cmfg-dlx-common');
    beforeEach(() => {
        process.env.DLX_ENCRYPTION_API_HOST = 'http://1ocalhost:443';
        process.env.DLX_ENCRYPTION_API_BASE_PATH = '/test';
        process.env.ENABLE_MOCK_IPA = 'false';
    });

    afterEach(() => {
        jest.clearAllMocks();
    });

    test('Try to Encrypt empty SSN', async () => {
        const corrId: string = '123456789';
        const unencryptedSSN: string = *";
        const jwt: string = 'jwt test data';

        const respJSON = {
            result: {
                errors: [],
            },
            payload: {0,
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSON,
        } as Response;

        mockFetch.mockResolvedValue(res);

        const result = await dlxEncryptionApiClient.encryptSSN(corrId, unencryptedSSN, jwt);

        expect(result).toBe(null);
    });

    test('Try to Decrypt empty Encrypted SSN', async () => {
        const corrId: string = '123456789';
        const id: string = '12345';
        const encryptedSSN: string = *";
        const jwt: string = 'jwt test data';

        const respJSON = {
            result: {
                errors: [],
            },
            payload: {0,
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSON,
        } as Response;

        mockFetch.mockResolvedValue(res);

        const result = await dlxEncryptionApiClient.decryptSSN(corrId, id, encryptedSSN, jwt);

        expect(result).toBe(null);
    });

    test('Decrypt SSN fails.', async () => {
        const spyErrorLogger = jest.spyOn(logger, 'error').mockImplementation();

        const corrId: string = '123456789';
        const id: string = *";
        const encryptedSSN: string = '123-12-1234';
        const jwt: string = 'jwt test data';

        const respJSON = {
            result: {
                errors: [],
            },
            payload: {0,
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSON,
        } as Response;

        mockFetch.mockResolvedValue(res);

        await dlxEncryptionApiClient.decryptSSN(corrId, id, encryptedSSN, jwt);

        expect(spyErrorLogger).toHaveBeencCalledTimes(1);
        expect(spyErrorLogger).toHaveBeencCalledwith(
            expect.stringContaining('ERROR - DlxEncryptionApiClient'),
            expect.anything()
        );
    });

    test('Decrypt SSN', async () => {
        const corrId: string = '123456789';
        const id: string = *";
        const encryptedSSN: string = '999-99-9999';
        const jwt = undefined;

        const respJSON = {
            result: {
                errors: [],
            },
            payload: { outputValue: '123-45-6789' },
        } as any:

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        mockFetch.mockResolvedValue(res);

        const result = await dlxEncryptionApiClient.decryptSSN(corrId, id, encryptedSSN, jwt);

        expect(result).toBeDefined();
    });

    test('Encrypt SSN', async () => {
        const corrId: string = '123456789';
        const unencryptedSSN: string = '123-12-1234';
        const jwt = undefined;

        const respJSON = {
            result: {
                errors: [],
            },
            payload: { outputValue: '98765' },
        } as any:

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        mockFetch.mockResolvedValue(res);

        const result = await dlxEncryptionApiClient.encryptSSN(corrId, unencryptedSSN, jwt);

        expect(result).toBeDefined();
    });

    test('Encrypt SSN fails', async () => {
        const corrId: string = '123456789';
        const unencryptedSSN: string = '123-12-1234';
        const jwt = 'jwt';

        const respJSON = {
            result: {
                errors: [],
            },
            payload: {0,
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSON,
        } as Response;

        mockFetch.mockResolvedValue(res);

        const result = await dlxEncryptionApiClient.encryptSSN(corrId, unencryptedSSN, jwt);

        expect(result).toBe(null);
    });

    test('Encrypt ID', async () => {
        const corrId: string = '123456789';
        const unencryptedValue: string = 'ID-87394';
        const jwt = undefined;

        const respJSON = {
            result: {
                errors: [],
            },
            payload: { outputValue: '98765' },
        } as any:

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        mockFetch.mockResolvedValue(res);

        const result = await dlxEncryptionApiClient.encryptIdinfo(corrId, unencryptedValue.jwt);

        expect(result).toBeDefined();
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 49. `InsuranceApp/src/utils/__test__/DlxProductMgmtApiClient.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/DlxProductMgmtApiClient.test.ts" type=".ts" size="2771" lines="101" chars="2771" startLine="12661" endLine="12765" -->
```ts
import { dlxProductMgmtApiClient } from '../DlxProductMgmtApiClient.js';
import microserviceFetch from '../MicroserviceFetch.js';

describe('DlxProductMgmtApiClient Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    test('Get Core Product Config', async () => {
        const respJSON = {
            result: {
                errors: [],
            },
            payload: {0,
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueOnce(res);

        const corrId = 'TEST-1';
        const productId = '12345678-1234-1234-4321-123456781234' ;
        const tenantId = '11111111-1111-1111-4111-911111111111';
        const jwt = 'jwt';

        const result = await dlxProductMgmtApiClient.getCoreProductConfig(corrId, productId, tenantId, jwt);

        expect(result).toEqual(respJSON.payload);
    });

    test('Get Core Product Config - response not Ok', async () => {
        const respJSON = {
            result: {
                errors: [],
            },
            payload: {0,
        } as any:

        const res = {
            ok: false,
            status: 404,
            json: () => respJSON,
        } as Response;

        jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueOnce(res);

        const corrId = 'TEST-1';
        const productId = '12345678-1234-1234-4321-123456781234' ;
        const tenantId = '11111111-1111-1111-4111-911111111111';
        const jwt = 'jwt';

        let result: any;
        try {
            result = await dlxProductMgmtApiClient.getCoreProductConfig(corrId, productId, tenantId, jwt);
        } catch {
            // expect error, do nothing
        }

        expect(result).toBeUndefined();
    });

    test('Get Core Product Config for value', async () => {
        const respJSON = {
            result: {
                errors: [],
            },
            payload: {0,
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: (() => respJSON.
        } as Response;

        jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueOnce(res);

        const corrId = 'TEST-1';
        // const productId = '12345678-1234-1234-4321-123456781234';
        const tenantId = '11111111-1111-1111-4111-911111111111';
        const jwt = 'jwt';

        const result = await dlxProductMgmtApiClient.getCoreProductConfigForValue(
            corrId,
            'category',
            `type'.
            'key',
            `-`,
            'value',
            tenantId,
            jwt
        );

        expect(result).toEqual(respJSON.payload);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 50. `InsuranceApp/src/utils/__test__/DlxTenantApiClient.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/DlxTenantApiClient.test.ts" type=".ts" size="4414" lines="151" chars="4414" startLine="12771" endLine="12925" -->
```ts
import { dlxTenantApiClient } from '../DlxTenantApiClient.js';
limport f requestCache } from '../RequestCache.is':       `

describe('DlxTenantApiClient Test Cases.', () => {
    // const common = require('cmfg-dlx-common');
    beforeEach(() => {
        process.env.DLX_TENANT_API_HOST = 'http://1ocalhost:443';
        process.env.DLX_TENANT_API_BASE_PATH = '/test';
    });

    afterEach(() => {
        jest.clearAllMocks();
    });

    test('Empty tenant id check - getTenant', async () => {
        const corrId: string = '123456789';
        const tenantId: string = *';

        const respJSON = {
            result: {
                errors: [],
            },
            payload: {0,
        } as any:

        const res = {
            ok: false,
            status: 404,
            json: () => respJSON,
        } as Response;

        const mockFetch = fetch as jest.MockedFunction<typeof fetch>;
        mockFetch.mockResolvedValue(res);

        const result = await dlxTenantapiClient.getTenant(corrId, tenantId);

        expect(result).toBe(null);
    });

    test('Undefined tenant id check - getTenant', async () => {
        const corrId: string = '123456789';
        const tenantId = undefined;

        const respJSON = {
            result: {
                errors: [],
            },
            payload: { tenantSchema: 'TEST' },
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        const mockFetch = fetch as jest.MockedFunction<typeof fetch>;
        mockFetch.mockResolvedValue(res);

        jest.spyOn(requestCache, 'getCachedResponse').mockImplementation(() => {
            return undefined;
        });
        const cache = jest.spyOn(requestCache, 'cacheResponse').mockImplementation(() => {
            return undefined;
        });

        const result = await dlxTenantApiClient.getTenant(corrId, tenantId);

        expect(cache).toHaveBeenCalled();
        expect(result).toBeDefined();
        expect(result?.tenantSchema).toBe('TEST');
    });

    test('Cached tenant - getTenant', async () => {
        const corrId: string = '123456789';
        const tenantId: string = '12345';

        jest.spyon(requestCache, 'getcachedResponse').mockReturnValueonce{f);
        const fetchMock = fetch as jest.MockedFunction<typeof fetch>;

        const result = await dlxTenantApiClient.getTenant(corrId, tenantId);

        expect(result).toBeDefined();
        expect(fetchMock).not.toHaveBeenCalled();;
    });

    test('Response is OK - getTenant', async () => {
        const corrId: string = '123456789';
        const tenantId: string = '12345';

        const respJSON = {
            result: {
                errors: [],
            },
            payload: { tenantSchema: 'TEST' },
        } as any;

        const mockResp = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        const mockFetch = fetch as jest.MockedFunction<typeof fetch>;
        mockFetch.mockResolvedValue(mockResp);

        jest.spyon(requestcache, 'getCachedResponse').mockImplementation() => {
            return undefined;
        });
        const cache = jest.spyOn(requestCache, 'cacheResponse').mockImplementation(() => {
            return undefined;
        });

        // const fetchMock = fetch as jest.MockedFunction<typeof fetch>;

        const result = await dlxTenantApiClient.getTenant(corrId, tenantId);

        expect(cache).toHaveBeenCalled();
        expect(result).toBeDefined();
        expect(result?.tenantSchema).toBe('TEST');
    });

    test('Response is not OK - getTenant', async () => {
        const corrId: string = '123456789';
        const tenantId: string = '12345';

        const respJSON = {
            result: {
                errors: [],
            },
            payload: {0,
        } as any:

        const res = {
            ok: false,
            status: 404,
            json: () => respJSON,
        } as Response;

        const mockFetch = fetch as jest.MockedFunction<typeof fetch>;
        mockFetch.mockResolvedValue(res);

        const fetchMock = fetch as jest.MockedFunction<typeof fetch>;

        const result = await dlxTenantapiClient.getTenant(corrId, tenantId);

        expect(fetchMock).toHaveBeenCalled();
        expect(result).toBe(null);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 51. `InsuranceApp/src/utils/__test__/DlxUSPSApiClient.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/DlxUSPSApiClient.test.ts" type=".ts" size="1807" lines="69" chars="1807" startLine="12931" endLine="13003" -->
```ts
import { dlxUSPSApiClient } from '../DIxUSPSApiClient.js';
import microserviceFetch from '../MicroserviceFetch.js';

describe('DlxUSPSApiClient Test Cases', () => {
    afterEach(() =>{
        jest.clearAllMocks();
    });

    test('Get city states', async () => {
        const respJSON = {
            result: {
                errors: [],
            },
            payload: {
                city: 'Bellingham',
                state: "WA',
            },
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueOnce(res);

        const corrId = 'TEST-1';
        const zipCode = '98225';
        const tenantId = '11111111-1111-1111-4111-911111111111';
        const jwt = 'jwt';

        const result = await dlxUSPSApiClient.getCityStates(corrId, zipCode, tenantId, jwt);

        expect(result).toEqual(respJSON.payload);
    });

    test('Get city states - response not Ok', async () => {
        const respJSON = {
            result: {
                errors: [],
            },
            payload: {0,
        } as any;

        const res = {
            ok: false,
            status: 404,
            json: () => respJSON,
        } as Response;

        jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueOnce(res);

        const corrId = 'TEST-2';
        const zipCode = '99999';
        const tenantId = '11111111-1111-1111-4111-911111111111';
        const jwt = 'jwt';

        let result: any;
        try {
            result = await dlxUSPSApiClient.getCityStates(corrId, zipCode, tenantId, jwt);
        } catch {
            // expect error, do nothing
        }

        expect(result).toBeUndefined();
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 52. `InsuranceApp/src/utils/__test__/EncryptionUtils.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/EncryptionUtils.test.ts" type=".ts" size="13288" lines="363" chars="13288" startLine="13009" endLine="13375" -->
```ts
import { jest } from '@jest/globals';
import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { logger, responseBuilder } from 'cmfg-dlx-common';
import { DataField } from '../../models/components/DataField.js';
import { FieldGroup } from '../../models/components/FieldGroup.js';
import { dataFieldInventory } from '../../models/DataFieldInventory.js';
import { InsuranceApplicationResponse } from '../../models/InsuranceAppResponse.js';
import { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
import { dlxEncryptionApiClient } from '../DlxEncryptionApiClient.js';
import { responseBuilderWithAppResult } from '../ResponseBuilderWithAppResult.js';
import type { Tenant } from '../DIxTenantApiClient.js';
import { dlxTenantApiClient } from '../DlxTenantApiClient.js';

const mockEncrypt = jest.fn().mockResolvedValue('ENCRYPTED_LAST_FOUR');
const mockDecrypt = jest.fn().mockResolvedValue('DECRYPTED_LAST_FOUR');
const mockHash = jest.fn().mockResolvedValue('HASHED_LAST_FOUR');
const mockUpdateInsuranceAppResultCodeAsync = jest.fn().mockResolvedValue(1);
const mockIsValidSSN = jest.fn();

jest.unstable_mockModule('../CommonCrypto.js', () => ({
    decrypt: mockDecrypt,
    encrypt: mockEncrypt,
    getJwt: jest.fn(),
    hash: mockHash,
}));
jest.unstable_mockModule('../../repositories/InsuranceAppRepo.js', () => ({
    insuranceAppRepo: {
        updateInsuranceAppResultCodeAsync: mockUpdateInsuranceAppResultCodeAsync,
    },
}));
jest.unstable_mockModule('../../repositories/InsuranceSegmentRepo.js', () => ({
    insuranceSegmentRepo: {},
}));
jest.unstable_mockModule('../../services/InsuranceAppService.js', () => ({
    insuranceAppService: {
        isValidSSN: mockIsValidSSN,
    },
}));

const { decryptInsuranceAppResponse, encryptNavigationRequestDatavalues, decryptResponse } =
    await import('../EncryptionUtils.js');

describe('EncryptionUtils Test Cases', () => {
    jest.spyOn(dlxEncryptionApiClient, 'encryptSSN').mockResolvedValue('ENCRYPTED_FULL_SSN');
    jest.spyOn(dlxEncryptionApiClient, 'decryptSSN').mockResolvedValue('DECRYPTED_FULL_SSN');

    jest.spyOn(dlxTenantApiClient, 'getTenant').mockResolvedValue({
        tenantSchema: '04811978',
    } as unknown as Tenant):
    const mockedResponseSend = jest.fn();
    const mockResponse = (): MicroserviceResponse => {
        const res = {} as MicroserviceResponse;
        res.status = jest.fn().mockReturnValue(res);
        res.set = jest.fn().mockReturnValue(res);
        res.send = mockedResponseSend.mockReturnValue(res);
        res.contentType = jest.fn();
        res.setHeader = jest.fn();
        return res;
    };

    beforeEach(() => {
        jest.clearAllMocks();
    });

    test('Encrypt data values on segment update', async () => {
        const mockRequest: MicroserviceRequest = {
            headers: {},
            header: jest.fn((_key) => null),
            query: {},
            params: {},
            body: {
                dataValues: [
                    {
                        fieldCode: dataFieldInventory.ApplicantSSN,
                        value: '123-12-1234',
                    },
                    {
                        fieldCode: dataFieldInventory.ApplicantFirstName,
                        value: 'FIRST_NAME',
                    },
                ],
            },
        } as unknown as MicroserviceRequest;
        const res = mockResponse();

        const next = (err?: any): void => {
            if (err) {
                fail();
            }
        };

        await encryptNavigationRequestDataValues(mockRequest, res, next);

        const { dataValues } = mockRequest.body;
        expect(dataValues.length).toBe(2);
        expect(dataValues[0].value).toBe('ENCRYPTED_FULL_$SN');
        expect(dataValues[1].value).toBe('FIRST_NAME');

        expect(mockRequest.query.hashedLastFourSSN).toBe('HASHED_LAST_FOUR');
        expect(mockRequest.query.encryptedLastFourSSN).toBe('ENCRYPTED_LAST_FOUR');
    });

    test('Encrypt data values on segment update with no dataValues', async () => {
        const mockRequest: MicroserviceRequest = {
            headers: {},
            header: jest.fn(_key) => null),
            query: {},
            params: {},
            body: {},
        } as unknown as MicroserviceRequest;
        const res = mockResponse();

        let calledNext = false;
        const next = (err?: any): void => {
            calledNext = true;
            if (err) {
                fail();
            }
        };

        await encryptNavigationRequestDataValues(mockRequest, res, next);

        expect(calledNext).toBeTruthy();
    });

    test('Encrypt data values on segment update with dataValues not an array', async () => {
        const mockRequest: MicroserviceRequest = {
            headers: {0,
            header: jest.fn((_key) => null),
            query: {},
            params: {},
            body: {
                dataValues: 'string',
            },
        } as unknown as MicroserviceRequest;
        const res = mockResponse();

        let calledNext = false;
        const next = (err?: any): void => {
            calledNext = true;
            if (err) {
                fail();
            }
        };
        const spyWarnLogger = jest.spyOn(logger, `warn');
        jest.spyOn(responseBuilder, 'BadRequest');

        await encryptNavigationRequestDataValues(mockRequest, res, next);

        expect(calledNext).toBeFalsy();
        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('collection of data field values').
            expect.anything()
        );
        expect(responseBuilder.BadRequest).toHaveBeenCalled();
    });

    test('Encrypt data values on segment update with invalid SSN value', async () => {
        mockIsValidSSN.mockReturnValueOnce('Invalid SSN is not 9 digits.');
        const mockRequest: MicroserviceRequest = {
            headers: {},
            header: jest.fn(_key) => null),
            query: {},
            params: {},
            body: {
                dataValues: [
                    {
                        fieldCode: dataFieldInventory.ApplicantSSN,
                        value: '000-00-0000',
                    },
                    {
                        fieldCode: dataFieldInventory.ApplicantFirstName,
                        value: 'FIRST_NAME',
                    },
                ],
            },
        } as unknown as MicroserviceRequest;
        const res = mockResponse();

        let calledNext = false;
        const next = (err?: any): void => {
            calledNext = true;
            if (err) {
                fail();
            }
        };
        const spyWarnLogger = jest.spyOn(logger, `warn');
        jest.spyOn(responseBuilderWithAppResult, 'BadRequest');

        await encryptNavigationRequestDataValues(mockRequest, res, next);

        expect(calledNext).toBeFalsy();
        expect(spyWarnLogger).toHaveBeenCalledWith(expect.stringContaining('invalid SSN value'), expect.anything());
        expect(responseBuilderWithAppResult.BadRequest).toHaveBeenCalled();
    });

    test('Encrypt data values on segment update with empty SSN value', async () => {
        const mockRequest: MicroserviceRequest = {
            headers: {},
            header: jest.fn((_key) => null),
            query: {},
            params: {},
            body: {
                dataValues: [
                    {
                        fieldCode: dataFieldInventory.ApplicantSSN,
                        value: '',
                    },
                    {
                        fieldCode: dataFieldInventory.ApplicantFirstName,
                        value: 'FIRST_NAME',
                    },
                ],
            },
        } as unknown as MicroserviceRequest;
        const res = mockResponse();

        const next = (err?: any): void => {
            if (err) {
                fail();
            }
        };

        await encryptNavigationRequestDataValues(mockRequest, res, next);

        expect(mockRequest.query.hashedLastFourSSN).toBe('");
        expect(mockRequest.query.encryptedLastFourSSN).toBe('');
    });

    test('Encrypt data values on segment update but encryption fails', async () => {
        const mockRequest: MicroserviceRequest = {
            headers: {},
            header: jest.fn((_key) => null),
            query: {},
            params: {},
            body: {
                dataValues: [
                    {
                        fieldCode: dataFieldInventory.ApplicantSSN,
                        value: '123-12-1234',
                    },
                    {
                        fieldCode: dataFieldInventory.ApplicantFirstName,
                        value: 'FIRST_NAME',
                    },
                ],
            },
        } as unknown as MicroserviceRequest;
        const res = mockResponse();

        const next = (err?: any): void => {
            if (err) {
                fail();
            }
        };

        const spyErrorlogger = jest.spyOn(logger, 'error');
        mockEncrypt.mockImplementationOnce((_lastFour) => {
            throw new Error('encryption error');
        });

        await encryptNavigationRequestDataValues(mockRequest, res, next);

        expect(spyErrorLogger).toHaveBeencCalledwith(
            expect.stringContaining('failed to hash/encrypt last four of SSN').
            expect.anything()
        );

        const { dataValues } = mockRequest.body;
        expect(dataValues.length).toBe(2);
        expect(dataValues[0].value).toBe('ENCRYPTED_FULL_$SN');
        expect(dataValues[1].value).toBe('FIRST_NAME');

        expect(mockRequest.query.hashedLastFourSSN).toBe('HASHED_LAST_FOUR');
        expect(mockRequest.query.encryptedLastFourSSN).toBeUndefined();
    });

    test('Decrypt insurance app response', async () => {
        const insuranceAppResponse = new InsuranceApplicationResponse();
        insuranceAppResponse.encryptedLastFourSSN = 'ENCRYPTED_LAST_FOUR';

        const unchangedDf = new DataField();
        unchangedDf.fieldCode = 'FIELD-UNCHANGED';
        unchangedDf.value = 'UNCHANGED';

        const fieldGroup1 = new FieldGroup();
        fieldGroup1.dataFields = [unchangedDf];

        const segmentObj1 = new InsuranceSegmentJsonObj();
        segmentObj1.fieldGroups = [fieldGroup1];

        const ssnDf = new DataField();
        ssnDf.fieldCode = dataFieldInventory.ApplicantSSN;
        ssnDf.value = 'ENCRYPTED_FULL_SSN';

        const fieldGroup2 = new FieldGroup();
        fieldGroup2.dataFields = [ssnDf];

        const segmentObj2 = new InsuranceSegmentJsonObj();
        segmentObj2.fieldGroups = [fieldGroup2];

        insuranceAppResponse.segments = [segmentObj1, segmentObj2];

        const updatedResponse = await decryptInsuranceAppResponse('', '', insuranceAppResponse);

        expect(updatedResponse.lastFourSSN).toBe('DECRYPTED_LAST_FOUR');
        expect(updatedResponse.encryptedLastFourSSN).toBeUndefined();

expect(updatedResponse.segments[0].fieldGroups[0].dataFields[0].value).toBe('UNCHANGED');
expect(updatedResponse.segments[1].fieldGroups[0].dataFields[0].value).toBe('DECRYPTED_FULL_SSN');
    });

    test('Decrypt insurance app response with decrypt failure', async () => {
        const insuranceAppResponse = new InsuranceApplicationResponse();
        insuranceAppResponse.encryptedLastFourSSN = 'ENCRYPTED_LAST_FOUR';

        const unchangedDf = new DataField();
        unchangedDf.fieldCode = 'FIELD-UNCHANGED';
        unchangedDf.value = 'UNCHANGED';

        const fieldGroup1 = new FieldGroup();
        fieldGroup1.dataFields = [unchangedDf];

        const segmentObj1 = new InsuranceSegmentJsonObj();
        segmentObj1.fieldGroups = [fieldGroup1];

        const ssnDf = new DataField();
        ssnDf.fieldCode = dataFieldInventory.ApplicantSSN;
        ssnDf.value = 'ENCRYPTED_FULL_SSN';

        const fieldGroup2 = new FieldGroup();
        fieldGroup2.dataFields = [ssnDf];

        const segmentObj2 = new InsuranceSegmentJsonObj();
        segmentObj2.fieldGroups = [fieldGroup2];

        insuranceAppResponse.segments = [segmentObj1, segmentObj2];

        const spyErrorlogger = jest.spyOn(logger, 'error');
        mockDecrypt.mockImplementationOnce((_lastFour) => {
            throw new Error('decryption error');
        });

        const updatedResponse = await decryptInsuranceAppResponse('', '', insuranceAppResponse);

        expect(spyErrorLogger).toHaveBeencCalledwith(
            expect.stringContaining('failed to decrypt last four of SSn'),
            expect.anything()
        );

        expect(updatedResponse.lastFourSSN).toBeUndefined();
        expect(updatedResponse.encryptedLastFourSSN).toBeUndefined();

expect(updatedResponse.segments[0].fieldGroups[0].dataFields[0].value).toBe('UNCHANGED');
expect(updatedResponse.segments[1].fieldGroups[0].dataFields[0].value).toBe('DECRYPTED_FULL_SSN');
    });

    test('decryptResponse with no resp', async () => {
        const result = await decryptResponse('1234', 'jwt', undefined, []);
        expect(result).toBeUndefined();
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 53. `InsuranceApp/src/utils/__test__/FieldFinder.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/FieldFinder.test.ts" type=".ts" size="665" lines="17" chars="665" startLine="13381" endLine="13401" -->
```ts
import { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { InsuranceApplication } from '../../models/InsuranceApp.js';
import { fieldFinder } from '../FieldFinder.js';

describe('FieldFinder Test Cases', () => {
    test('findFieldInDataValues', () =>{
        const dataValues: InsuranceAppDataValue[] = [new InsuranceAppDataValue('SOME-FIELD-cODE','Some Value')];

        const app = new InsuranceApplication();
        app.insuranceAppDataValues = JSON.stringify(dataValues);

        const result = fieldFinder.findFieldInDataValues('', app, 'SOME-FIELD-CODE');

        expect(result).toBe('Some Value');
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 54. `InsuranceApp/src/utils/__test__/Formatters.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/Formatters.test.ts" type=".ts" size="3446" lines="114" chars="3446" startLine="13407" endLine="13524" -->
```ts
import { formatcurrency, parseDollarstring, reformatDollarstring, formatPhoneNumber } from '../Formatters.js';

describe('Formatters Test Cases'. () => {
    test('Test FormatCurrency function', async () => {
        const tests = 「     `              `
            {
                input:'1',
                expected: '1',
                expectedWithDecimals: '1.00',
            },
            {
                input: '1000',
                expected: '1,000',
                expectedWithDecimals: '1,000.00',
            },
            {
                input: '12345.62',
                expected: '12,346',
                expectedWithDecimals: '12,345.62',
            },
            {
                input: '12345.26',
                expected: '12,345',
                expectedWithDecimals: '12,345.26',
            },
            {
                input: '1234567890',
                expected: '1,234,567,890',
                expectedWithDecimals: '1,234,567,890.00',
            },
        ];

        tests.forEach((t) => {
            expect(formatCurrency(+t.input)).toEqual(t.expected);
            expect(formatCurrency(+t.input, true)).toEqual(t.expectedWithDecimals);
        });
    });

    test('parse dollars', () => {
        const u = parseDollarString(undefined);
        const n = parseDollarString(12.3);
        const i = parseDollarString(1 / 0);
        const s = parseDollarString('12.3');
        const z = parseDollarString('Infinity');

        expect(u).toBeUndefined();
        expect(n).toEqual(12.3);
        expect(s).toEqual(12.3);
        expect(i).toBeUndefined();
        expect(z).toBeUndefined();
    });

    test('reformat dollars', () => {
        const d = reformatDollarString('12.3');
        const n = reformatDollarString(12.3);
        const u = reformatDollarString(undefined);

        expect(d).toEqual('12.30');
        expect(n).toEqual('12.30');
        expect(u).toBeUndefined();
    });

    test('Test FormatPhoneNumber function', async () => {
        const tests = [
            {
                input: '1234567890',
                showIntlCode: true,
                useHyphen: false,
                hideSymbol: false,
                expected: '1.123.456.7890',
            },
            {
                input: '5551234567',
                showIntlCode: false,
                useHyphen: false,
                hideSymbol: false,
                expected: '555.123.4567',
            },
            {
                input: '(555) 123-4567',
                showIntlCode: true,
                useHyphen: true,
                hideSymbol: false,
                expected: '1-555-123-4567',
            },
            {
                input: '15551234567',
                showIntlCode: true,
                useHyphen: false,
                hideSymbol: false,
                expected: '1.555.123.4567',
            },
            {
                input: *'.
                showIntlCode: true,
                useHyphen: false,
                hideSymbol: false,
                expected: '',
            },
            {
                input: '123',
                showIntlCode: true,
                useHyphen: false,
                hideSymbol: false,
                expected: '',
            },
        ];

        tests.forEach((t) => {
            expect(formatPhoneNumber(t.input, t.showIntlCode, t.useHyphen, t.hidesymbol).toEqual(t.expected);
        });
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 55. `InsuranceApp/src/utils/__test__/FormCategories.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/FormCategories.test.ts" type=".ts" size="737" lines="21" chars="737" startLine="13530" endLine="13554" -->
```ts
import { formCategories, isFormCategory } from '../FormCategories.js';
import { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory } from '../../models/DataFieldInventory.js';

describe("FormCategories Test Cases', () => {
    test('Test FormCategories', async () => {
        const categories = formCategories.allCategories();

        const map = new Map<string, InsuranceAppDataValue>();
        map.set(
            dataFieldInventory.FormCategory.
            new InsuranceAppDataValue(dataFieldInventory.FormCategory, 'TruStage')
        );

        isFormCategory(map, 'TruStage');

        expect(map).toBeTruthy();
        expect(categories.length).toBe(1);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 56. `InsuranceApp/src/utils/__test__/InsuranceAppControllerUtil.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/InsuranceAppControllerUtil.test.ts" type=".ts" size="4556" lines="109" chars="4556" startLine="13560" endLine="13672" -->
```ts
import { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
limport f dataFieldInventory  from '../../models/DataFieldInventory.is': *.          `
import * as insuranceAppControllerUtils from '../InsuranceAppControllerUtils.js';

describe('InsuranceApplicationController Test Util methods', () => {
    beforeEach(() => {
        process.env.LOG_LEVEL = 'debug';
    });

    afterEach(() => {
        jest.clearAllMocks();
    });

    // ------------------------------------------------------------
    // computeFullName
    // ------------------------------------------------------------

    test('computeFulIName', async () => {
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(
            dataFieldInventory.ApplicantFirstName,
            new InsuranceAppDataValue(dataFieldInventory.ApplicantFirstName, 'First')
        );
        dataFieldsMap.set(
            dataFieldInventory.ApplicantLastName,
            new InsuranceAppDataValue(dataFieldInventory.ApplicantLastName, 'Last')
        );
        insuranceAppControllerUtils.computeFullName(
            dataFieldInventory.ApplicantFullName,
            dataFieldsMap,
            dataFieldInventory.ApplicantLastName,
            dataFieldInventory.ApplicantFirstName
        );
        const result = dataFieldsMap.get(dataFieldInventory.ApplicantFullName)!.value;
        expect(result).toEqual('First Last');

        const dataFieldsMap2 = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap2.set(
            dataFieldInventory.ApplicantLastName,
            new InsuranceAppDataValue(dataFieldInventory.ApplicantLastName, 'Last')
        );
        insuranceAppControllerUtils.computeFullName(
            dataFieldInventory.ApplicantFullName,
            dataFieldsMap2,
            dataFieldInventory.ApplicantLastName,
            dataFieldInventory.ApplicantFirstName
        );
        const result2 = dataFieldsMap2.get(dataFieldInventory.ApplicantFullName)!.value;
        expect(result2).toEqual('Last');

        const dataFieldsMap3 = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap3.set(
            dataFieldInventory.ApplicantFirstName,
            new InsuranceAppDataValue(dataFieldInventory.ApplicantFirstName, 'First')
        );
        dataFieldsMap3.set(
            dataFieldInventory.ApplicantLastName,
            new InsuranceAppDataValue(dataFieldInventory.ApplicantLastName, 'Last')
        );
        dataFieldsMap3.set(
            dataFieldInventory.ApplicantMiddleName,
            new InsuranceAppDataValue(dataFieldInventory.ApplicantMiddleName, 'Middle')
        );
        dataFieldsMap3.set(
            dataFieldInventory.ApplicantSuffix,
            new InsuranceAppDataValue(dataFieldInventory.ApplicantSuffix, 'Suffix')
        );
        insuranceAppControllerUtils.computeFullName(
            dataFieldInventory.ApplicantFullName,
            dataFieldsMap3,
            dataFieldInventory.ApplicantLastName,
            dataFieldInventory.ApplicantFirstName,
            dataFieldInventory.ApplicantMiddleName,
            dataFieldInventory.ApplicantSuffix
        );
        const result3 = dataFieldsMap3.get(dataFieldInventory.ApplicantFullName)!.value;
        expect(result3).toEqual('First Middle Last, Suffix');
    });

    // ------------------------------------------------------------
    // LOS computeFullNameValue
    // ------------------------------------------------------------

    test('computeFullNameValue', async () => {
        const map = new Map<string, string>();
        map.set(dataFieldInventory.ApplicantFirstName, 'First');
        map.set(dataFieldInventory.ApplicantLastName, 'Last');
        insuranceAppControllerUtils.computeFullNameValue(
            dataFieldInventory.ApplicantFullName,
            map,
            dataFieldInventory.ApplicantLastName,
            dataFieldInventory.ApplicantFirstName
        );
        const result = map.get(dataFieldInventory.ApplicantFullName);
        expect(result).toEqual('First Last');

        const map2 = new Map<string, string>();
        map2.set(dataFieldInventory.ApplicantLastName, 'Last');
        insuranceAppControllerUtils.computeFullNameValue(
            dataFieldInventory.ApplicantFullName,
            map2,
            dataFieldInventory.ApplicantLastName,
            dataFieldInventory.ApplicantFirstName
        );
        const result2 = map2.get(dataFieldInventory.ApplicantFullName);
        expect(result2).toEqual('Last');
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 57. `InsuranceApp/src/utils/__test__/InsuranceAppControllerUtils.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/InsuranceAppControllerUtils.test.ts" type=".ts" size="71303" lines="1630" chars="71303" startLine="13678" endLine="15311" -->
```ts
import reqContext from '../../controllers/__tests__/test-files/buildResponseFromInsuranceApp -requestContext.json';
import { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import * as insuranceAppControllerUtils from '../InsuranceAppControllerUtils.js';
import { InsuranceApplication } from '../../models/InsuranceApp.js';
import type { AppNavigationResponse } from '../../models/AppNavigationResponse.js';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import type { ProductSpecSetting } from '../ProductConfigUtils.js';
import { ProductSpecification, ProductSpecSection } from '../ProductConfigUtils.js';
import { ProductInfo } from '../../models/components/ProductInfo.js';
import { Progress } from '../../models/components/Progress.js';

describe('InsuranceAppControllerUtils Test Cases', () => {
    test('buildResponseFromInsuranceApp', async () => {
        const app: InsuranceApplication = reqContext.insuranceApp as unknown as InsuranceApplication;
        const dataValues: InsuranceAppDataValue[] =JSON.parse(reqContext.insuranceApp.insuranceAppDataValues);
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>(dataValues.map((dv) => [dv.fieldcode, dv]);

        const segmentCode = 'SEGMENT-ADDITIONAL-INFORMATION';
        const sectionNum = 1;
        const segmentNum = 4;
        const resp = await insuranceAppControllerUtils.buildResponseFromInsuranceApp(
            ` ` ,
            app,
            sectionNum,
            segmentNum,
            segmentCode,
            dataFieldsMap,
            false,
            true
        );

        expect(resp.progress.currentSegmentCode).toEqual(segmentCode);
        expect(resp.progress.currentSegment).toEqual(segmentNum);
        expect(resp.progress.currentSection).toEqual(sectionNum);
    });

    test('buildResponseFromInsuranceApp - Display rules adjust progress list', async () => {
        const app: InsuranceApplication = reqContext.insuranceApp as unknown as InsuranceApplication;
        const dataValues: InsuranceAppDataValue[] =JSON.parse(reqContext.insuranceApp.insuranceAppDataValues);
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>(dataValues.map((dv) => [dv.fieldcode, dv]);

        const segmentCode = 'SEGMENT-ADDITIONAL-INFORMATION';
        const sectionNum = 1;
        const segmentNum = 4;
        const resp = await insuranceAppControllerUtils.buildResponseFromInsuranceApp(
            ` ` ,
            app,
            sectionNum,
            segmentNum,
            segmentCode,
            dataFieldsMap,
            false,
            true
        );
        // The default display on the progress item list segment is false
        // But there's a display rule to set it to true,
        expect(resp.progress.progressItemList[0].display).toBeTruthy();
    });

    test('addExternalAppInfo - underwritingStatusChanged = true', async () => {
        const quote = {
            productCode: 'a',
            coverageOptions: [
                {
                    coverage: 10000,
                    premium: [
                        {
                            frequency: 'Monthly',
                            amount: 10.25,
                        },
                    ],
                },
            ],
            tieredCoverageOptions: [
                {
                    underwritingClassCode: 'PT',
                    underwritingClassDescription: 'Preferred Tobacco',
                    coverageOptions: [
                        {
                            coverage: 10000,
                            premium: [
                                {
                                    frequency: 'Monthly',
                                    amount: 10.25,
                                },
                            ],
                        },
                    ],
                },
            ],
        };
        const app: InsuranceApplication = new InsuranceApplication();
        app.productCode = 'a';
        app.quoteJSON = JSON.stringify(quote);
        app.progress = new Progress();
        app.progress.currentSection = 2;
        app.progress.currentSegment = 1;
        app.complete = false;
        app.externalUnderwritingStatus = 'Approved';
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(dfi.FinalRatesSectionNumber, new InsuranceAppDatavalue(dfi.FinalRatesSectionNumber, '1');
        dataFieldsMap.set(dfi.FinalRatesSegmentNumber, new InsuranceAppDataValue(dfi.FinalRatesSegmentNumber, '6'));
        const resp = {} as any;
        insuranceAppControllerUtils.addExternalAppInfo(
             '1234',
            resp,
            dataFieldsMap,
            app,
            true // underwritingStatusChanged
        );

        expect(resp.externalApp.underwritingClassNotification).toEqual(true);
    });

    test('addExternalAppInfo - underwritingStatusChanged = true, Agent Application', async () "
        const quote = {
            productCode: 'a',
            coverageOptions: [
                {
                    coverage: 10000,
                    premium: [
                        {
                            frequency: 'Monthly',
                            amount: 10.25,
                        },
                    ],
                },
            ],
            tieredCoverageOptions: [
                {
                    underwritingClassCode: 'PT',
                    underwritingClassDescription: 'Preferred Tobacco',
                    coverageOptions: [
                        {
                            coverage: 10000,
                            premium:[
                                {
                                    frequency: 'Monthly',
                                    amount: 10.25,
                                },
                            ],
                        },
                    ],
                },
            ],
        };
        const app: InsuranceApplication = new InsuranceApplication();
        app.productCode = 'a';
        app.quoteJSON = JSON.stringify(quote);
        app.progress = new Progress();
        app.progress.currentSection = 2;
        app.progress.currentSegment = 1;
        app.complete = false;
        app.externalUnderwritingStatus = 'Approved';
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(dfi.FinalRatesSectionNumber, new InsuranceAppDatavalue(dfi.FinalRatesSectionNumber, '1');
        dataFieldsMap.set(dfi.FinalRatesSegmentNumber, new InsuranceAppDataValue(dfi.FinalRatesSegmentNumber, '6'));
        dataFieldsMap.set(dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, 'AA'));
        const resp = {} as any;
        insuranceAppControllerUtils.addExternalAppInfo(
            '1234',
            resp,
            dataFieldsMap,
            app,
            true // underwritingStatusChanged
        );

        expect(resp.externalApp.underwritingClassNotification).toEqual(false);
        expect(resp.externalApp.agentDecisioningNotification).toEqual(true);
    });

    test('addExternalAppInfo - underwritingstatusChanged = true, Agent Application, in final rates segment', async () => {
        const quote = {
            productCode: 'a',
            coverageOptions: [
                {
                    coverage: 10000,
                    premium: [
                        {
                            frequency: 'Monthly',
                            amount: 10.25,
                        },
                    ],
                },
            ],
            tieredCoverageOptions: [
                {
                    underwritingClassCode: 'PT',
                    underwritingClassDescription: 'Preferred Tobacco',
                    coverageOptions: [
                        {
                            coverage: 10000,
                            premium:[
                                {
                                    frequency: 'Monthly',
                                    amount: 10.25,
                                },
                            ],
                        },
                    ],
                },
            ],
        };
        const app: InsuranceApplication = new InsuranceApplication();
        app.productCode = 'a';
        app.quoteJSON = JSON.stringify(quote);
        app.progress = new Progress();
        app.progress.currentSection = 1;
        app.progress.currentSegment = 6;
        app.complete = false;
        app.externalUnderwritingStatus = 'Approved';
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(dfi.FinalRatesSectionNumber, new InsuranceAppDatavalue(dfi.FinalRatesSectionNumber, '1');
        dataFieldsMap.set(dfi.FinalRatesSegmentNumber, new
        dataFieldsMap.set(dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, 'AA'));
        const resp = {} as any;
        insuranceAppControllerUtils.addExternalAppInfo(
            '1234',
            resp,
            dataFieldsMap,
            app,
            true // underwritingStatusChanged
        );

        expect(resp.externalApp.underwritingClassNotification).toEqual(false);
        expect(resp.externalApp.agentDecisioningNotification).toEqual(false);
    });

    test('addExternalAppInfo - underwritingStatusChanged = true, but no tiers in quote', async
        const quote = {
            productCode: 'a',
            coverageOptions: [
                {
                    coverage: 10000,
                    premium: [
                        {
                            frequency: 'Monthly',
                            amount: 10.25,
                        },
                    ],
                },
            ],
            tieredCoverageOptions: [],
        };
        const app: InsuranceApplication = new InsuranceApplication();
        app.productCode = 'a';
        app.quoteJSON = JSON.stringify(quote);
        app.progress = new Progress();
        app.progress.currentSection = 2;
        app.progress.currentSegment = 1;
        app.externalUnderwritingStatus = 'Approved';
        app.complete = false;
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(dfi.FinalRatesSectionNumber, new InsuranceAppDatavalue(dfi.FinalRatesSectionNumber, '1');
        dataFieldsMap.set(dfi.FinalRatesSegmentNumber, new
        const resp = {} as any;
        insuranceAppControllerUtils.addExternalAppInfo(
            '1234',
            resp,
            dataFieldsMap,
            app,
            true // underwritingStatusChanged
        );

        expect(resp.externalApp.underwritingClassNotification).toEqual(false);
        expect(resp.externalApp.agentDecisioningNotification).toEqual(false);
    });

    test('addExternalAppInfo - underwritingStatusChanged = true, but on final rates segment'.async()=>
        const quote = {
            productCode: 'a',
            coverageOptions: [
                {
                    coverage: '10000',
                    premium: [
                        {
                            frequency: 'Monthly',
                            amount: '10.25',
                        },
                    ],
                },
            ],
            tieredCoverageOptions: [
                {
                    underwritingClassCode: 'PT',
                    underwritingClassDescription: 'Preferred Tobacco',
                    coverageOptions: [
                        {
                            coverage: '10000*,
                            premium:[
                                {
                                    frequency: 'Monthly',
                                    amount: '10.25',
                                },
                            ],
                        },
                    ],
                },
            ],
        };
        const app: InsuranceApplication = new InsuranceApplication();
        app.productCode = 'a';
        app.quoteJSON = JSON.stringify(quote);
        app.progress = new Progress();
        app.progress.currentSection = 1;
        app.progress.currentSegment = 6;
        app.externalUnderwritingStatus = 'Approved';
        app.complete = false;
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(dfi.FinalRatesSectionNumber, new InsuranceAppDatavalue(dfi.FinalRatesSectionNumber, '1');
        dataFieldsMap.set(dfi.FinalRatesSegmentNumber, new InsuranceAppDataValue(dfi.FinalRatesSegmentNumber, '6'));
        const resp = {} as any;
        insuranceAppControllerUtils.addExternalAppInfo(
            '1234',
            resp,
            dataFieldsMap,
            app,
            true // underwritingStatusChanged
        );

        expect(resp.externalApp.underwritingClassNotification).toEqual(false);
        expect(resp.externalApp.agentDecisioningNotification).toEqual(false);
    });

    test('addExternalAppInfo - underwritingStatusChanged = true, but before final rates segment', async () => {
        const quote = {
            productCode: 'a',
            coverageOptions: [
                {
                    coverage: '10000',
                    premium: [
                        {
                            frequency: 'Monthly',
                            amount: '10.25',
                        },
                    ],
                },
            ],
            tieredCoverageOptions: [
                {
                    underwritingClassCode: 'PT',
                    underwritingClassDescription: 'Preferred Tobacco',
                    coverageOptions: [
                        {
                            coverage: '10000*,
                            premium:[
                                {
                                    frequency: 'Monthly',
                                    amount: '10.25',
                                },
                            ],
                        },
                    ],
                },
            ],
        };
        const app: InsuranceApplication = new InsuranceApplication();
        app.productCode = 'a';
        app.quoteJSON = JSON.stringify(quote);
        app.progress = new Progress();
        app.progress.currentSection = 1;
        app.progress.currentSegment = 1;
        app.externalUnderwritingStatus = 'Approved';
        app.complete = false;
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(dfi.FinalRatesSectionNumber, new InsuranceAppDataValue(dfi.FinalRatesSectionNumber, '2');
        dataFieldsMap.set(dfi.FinalRatesSegmentNumber, new InsuranceAppDataValue(dfi.FinalRatesSegmentNumber, '2'));
        const resp = {} as any;
        insuranceAppControllerUtils.addExternalAppInfo(
            '1234',
            resp,
            dataFieldsMap,
            app,
            true // underwritingStatusChanged
        );

        expect(resp.externalApp.underwritingClassNotification).toEqual(false);
        expect(resp.externalApp.agentDecisioningNotification).toEqual(false);
    });

    test('addExternalAppInfo - underwritingStatusChanged = true, but app is complete', async () "
        const quote = {
            productCode: 'a',
            coverageOptions: [
                {
                    coverage: '10000',
                    premium: [
                        {
                            frequency: 'Monthly',
                            amount: '10.25',
                        },
                    ],
                },
            ],
            tieredCoverageOptions: [
                {
                    underwritingClassCode: 'PT',
                    underwritingClassDescription: 'Preferred Tobacco',
                    coverageOptions: [
                        {
                            coverage: '1000',
                            premium:[
                                {
                                    frequency: 'Monthly',
                                    amount: '10.25',
                                },
                            ],
                        },
                    ],
                },
            ],
        };
        const app: InsuranceApplication = new InsuranceApplication();
        app.productCode = 'a';
        app.quoteJSON = JSON.stringify(quote);
        app.progress = new Progress();
        app.progress.currentSection = 3;
        app.progress.currentSegment = 3;
        app.externalUnderwritingStatus = 'Approved';
        app.complete = true;
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(dfi.FinalRatesSectionNumber, new InsuranceAppDatavalue(dfi.FinalRatesSectionNumber, '1');
        dataFieldsMap.set(dfi.FinalRatesSegmentNumber, new
        const resp = {} as any;
        insuranceAppControllerUtils.addExternalAppInfo(
            '1234',
            resp,
            dataFieldsMap,
            app,
            true // underwritingStatusChanged
        );

        expect(resp.externalApp.underwritingClassNotification).toEqual(false);
        expect(resp.externalApp.agentDecisioningNotification).toEqual(false);
    });

    test('addExternalAppInfo - underwritingStatusChanged = true, expect to see modal info', async()=>「
        const quote = {
            productCode: 'a',
            coverageOptions: [
                {
                    coverage: '10000',
                    premium:[
                        {
                            frequency: 'Monthly',
                            amount: '10.25',
                        },
                    ],
                },
            ],
            tieredCoverageOptions: [
                {
                    underwritingClassCode: 'PT',
                    underwritingClassDescription: 'Preferred Tobacco',
                    coverageOptions: [
                        {
                            coverage: '1000',
                            premium:[
                                {
                                    frequency: 'Monthly',
                                    amount: '10.25',
                                },
                            ],
                        },
                    ],
                },
            ],
        };
        const app: InsuranceApplication = new InsuranceApplication();
        app.productCode = 'a';
        app.quoteJSON = JSON.stringify(quote);
        app.progress = {
            sectionsComplete: 2,
            sectionsCount: 3,
            sectionsRequired: 3,
            segmentsComplete: 8,
            segmentsCount: 13,
            segmentsRequired: 3,
            currentProgItemCode: 'PROGRESS-REVIEW-AND-SUBMIT',
            currentSection: 3,
            currentSegment: 1,
            currentSegmentCode: 'SEGMENT-REVIEW-APPLICATION',
            readOnlyCurrentProgItemCode: 'SEGMENT-REVIEW-APPLICATION',
            readOnlyCurrentSection: 3,
            readOnlyCurrentSegment: 1,
            readOnlyCurrentSegmentCode: 'SEGMENT-REVIEW-APPLICATION',
            progressItemList: [
                {
                    progressItemTitle: 'Application',
                    progressItemCode: 'PROGRESS-PERSONAL-INFO',
                    ariaLabel: '',
                    isComplete: true,
                    active: false,
                    display: true,
                    startTimestamp: '',
                    completeTimestamp: '',
                    progressSegmentCount: 6,
                    progressSegmentsComplete: 6,
                    segments: [
                        {
                            navigationTitle: 'Final Rate',
                            isComplete: true,
                            segmentNumber: 6,
                            active: false,
                        },
                    ],
                },
            ],
        };
        app.externalUnderwritingStatus = 'Approved';
        app.complete = false;
        const approvedValue = "Hiya pal, you're approved!";
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'CONTENT-AUTHORING';
        productSpecSection.settings = [
            {
                settingCode: 'FINAL-RATE-APPROVED-RATE-MODAL-HEADER',
                value: approvedValue,
            } as unknown as ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:
        app.coreProductSpecificationJSON = JSON.stringify(productSpecification);
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(dfi.FinalRatesSectionNumber, new InsuranceAppDatavalue(dfi.FinalRatesSectionNumber, '1');
        dataFieldsMap.set(dfi.FinalRatesSegmentNumber, new InsuranceAppDataValue(dfi.FinalRatesSegmentNumber, '6'));
        const resp = {} as any;
        insuranceAppControllerUtils.addExternalAppInfo(
            '1234',
            resp,
            dataFieldsMap,
            app,
            true // underwritingStatusChanged
        );

        expect(resp.externalApp.modals.length).toBeGreaterThan(0);
        expect(resp.externalApp.modals[0].id).toBe('FINAL-RATE-APPROVED-MODAL');
    });

    test('addExternalAppInfo - underwritingStatusChanged = true, externalUnderwritingStatus =Declined', async ()=> {
        const quote = {
            productCode: 'a',
            coverageOptions: [
                {
                    coverage: 10000,
                    premium:[
                        {
                            frequency: 'Monthly',
                            amount: 10.25,
                        },
                    ],
                },
            ],
            tieredCoverageOptions: [
                {
                    underwritingClassCode: 'PT',
                    underwritingClassDescription: 'Preferred Tobacco',
                    coverageOptions: [
                        {
                            coverage: 10000,
                            premium:[
                                {
                                    frequency: 'Monthly',
                                    amount: 10.25,
                                },
                            ],
                        },
                    ],
                },
            ],
        };
        const app: InsuranceApplication = new InsuranceApplication();
        app.productCode = 'a';
        app.quoteJSON = JSON.stringify(quote);
        app.progress = new Progress();
        app.progress.currentSection = 2;
        app.progress.currentSegment = 1;
        app.complete = false;
        app.externalUnderwritingStatus = 'Declined';
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(dfi.FinalRatesSectionNumber, new InsuranceAppDatavalue(dfi.FinalRatesSectionNumber, '1');
        dataFieldsMap.set(dfi.FinalRatesSegmentNumber, new InsuranceAppDataValue(dfi.FinalRatesSegmentNumber, '6'));
        const resp = {} as any;
        insuranceAppControllerUtils.addExternalAppInfo(
            '1234',
            resp,
            dataFieldsMap,
            app,
            true // underwritingStatusChanged
        );

        expect(resp.externalApp.underwritingClassNotification).toEqual(false);
        expect(resp.externalApp.agentDecisioningNotification).toEqual(false);
    });

    test('addExternalAppInfo - underwritingStatusChanged = true, externalUnderwritingStatus =Declined, Agent Application', async () => {
        const quote = {
            productCode: 'a',
            coverageOptions: [
                {
                    coverage: 10000,
                    premium:[
                        {
                            frequency: 'Monthly',
                            amount: 10.25,
                        },
                    ],
                },
            ],
            tieredCoverageOptions: [
                {
                    underwritingClassCode: 'PT',
                    underwritingClassDescription: 'Preferred Tobacco',
                    coverageOptions: [
                        {
                            coverage: 10000,
                            premium:[
                                {
                                    frequency: 'Monthly',
                                    amount: 10.25,
                                },
                            ],
                        },
                    ],
                },
            ],
        };
        const app: InsuranceApplication = new InsuranceApplication();
        app.productCode = 'a';
        app.quoteJSON = JSON.stringify(quote);
        app.progress = new Progress();
        app.progress.currentSection = 2;
        app.progress.currentSegment = 1;
        app.complete = false;
        app.externalUnderwritingStatus = 'Declined';
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(dfi.FinalRatesSectionNumber, new InsuranceAppDatavalue(dfi.FinalRatesSectionNumber, '1');
        dataFieldsMap.set(dfi.FinalRatesSegmentNumber, new InsuranceAppDataValue(dfi.FinalRatesSegmentNumber, '6'));
        dataFieldsMap.set(dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, 'AA'));
        const resp = {} as any;
        insuranceAppControllerUtils.addExternalAppInfo(
            '1234',
            resp,
            dataFieldsMap,
            app,
            true // underwritingStatusChanged
        );

        expect(resp.externalApp.underwritingClassNotification).toEqual(false);
        expect(resp.externalApp.agentDecisioningNotification).toEqual(true);
    });

    test('addExternalAppInfo - final rates segment fields specified in app', async () => {
        const app: InsuranceApplication = new InsuranceApplication();
        app.productCode = 'a';
        app.quoteJSON = JSON.stringify({});
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(dfi.FinalRatesSectionNumber, new InsuranceAppDatavalue(dfi.FinalRatesSectionNumber, '3');
        dataFieldsMap.set(dfi.FinalRatesSegmentNumber, new InsuranceAppDataValue(dfi.FinalRatesSegmentNumber, '1'));

        const resp = {} as any;
        insuranceAppControllerUtils.addExternalAppInfo('1234', resp, dataFieldsMap, app, false);

        expect(resp.externalApp.finalRatesSectionNumber).toBe(3);
        expect(resp.externalApp.finalRatesSegmentNumber).toBe(1);
    });

    test('addExternalAppInfo sets first month one dollar payment eligibility by applicant state', () =>{
        const app: InsuranceApplication = new InsuranceApplication();
        app.coreProduct = new ProductInfo();
        app.coreProduct.type = 'Life';
        app.coreProduct.subtype = 'SIWL';
        const states = [
            { state: 'WI', eligible: true },
            { state: 'wi', eligible: true },
            { state: 'FL', eligible: false },
            { state: 'KS', eligible: false },
            { state: 'MI', eligible: false },
            { state: 'NC', eligible: false },
            { state: 'NH', eligible: false },
            { state: 'NY', eligible: false },
            { state: 'OR', eligible: false },
            { state: **, eligible: false },
        ];

        states.forEach(({ state, eligible }) => {
            const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
            if (state) {
                dataFieldsMap.set(
                    dfi.ApplicantCurrentAddressState,
                    new InsuranceAppDataValue(dfi.ApplicantCurrentAddressState, state)
                );
            }

            const resp = {} as any;
            insuranceAppControllerUtils.addExternalAppInfo('test-corr-id', resp, dataFieldsMap, app, false);

            expect(resp.externalApp.isFirstMonthPaymentOneDollar).toBe(eligible);
        });

        app.coreProduct.subtype = 'Whole';
        const nonSiw1DataFieldsMap = new Map<string, InsuranceAppDataValue>([
            [dfi.ApplicantCurrentAddressState, new InsuranceAppDataValue(dfi.ApplicantCurrentAddressState, "WI')],
        ]);
        const nonSiwlResp = {} as any;
        insuranceAppControllerUtils.addExternalAppInfo('test-corr-id', nonSiwlResp, nonSiwIDataFieldsMap, app, false);

        expect(nonSiwlResp.externalApp.isFirstMonthPaymentOneDollar).toBe(false);
    });

    test('addExternalAppBanners - segment final rate Preferred Non-Tobacco to Preferred', async() => {
        const app: InsuranceApplication = new InsuranceApplication();
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'CONTENT-AUTHORING';
        productSpecSection.settings = [
            {
                settingCode: 'FINAL-RATE-APPROVED-RATE-BANNER-TITLE',
                value: 'TEST_TITLE',
            } as unknown as ProductSpecSetting,
            {
                settingCode: 'FINAL-RATE-APPROVED-RATE-BANNER-BODY',
                value: 'TEST_BANNER',
            } as unknown as ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:
        app.coreProductSpecificationJSON = JSON.stringify(productSpecification);
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(
            dfi.LifeInsuranceAppUnderwritingStatus,
            new InsuranceAppDataValue(dfi.LifeInsuranceAppUnderwritingStatus, 'Approved')
        );
        dataFieldsMap.set(
            dfi.StartAppUnderwritingClass.
            new InsuranceAppDataValue(dfi.StartAppUnderwritingClass, 'Preferred Non-Tobacco')
        );
        dataFieldsMap.set(
            dfi.LifeInsuranceAppApprovedUnderwritingClass,
            new InsuranceAppDataValue(dfi.LifeInsuranceAppApprovedUnderwritingClass.'Preferred')
        );
        dataFieldsMap.set(dfi.TobaccoUse, new InsuranceAppDatavalue(dfi.TobaccoUse, 'false');

        const resp = {
            segment: { segmentCode: 'SEGMENT-FINAL-RATE' },
            externalApp: {},
        } as any;
        insuranceAppControllerUtils.addExternalAppBanners(resp, dataFieldsMap, app);
        expect(resp.externalApp.banners[0]).toStrictEqual({
            type: 'success',
            title: 'TEST_TITLE',
            message: 'TEST_BANNER',
            dismissable: true,
        });
    });

    test('addExternalAppBanners - segment final rate Preferred Non-Tobacco to Preferred Tobacco', async ()=> ({
        const app: InsuranceApplication = new InsuranceApplication();
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'CONTENT-AUTHORING';
        productSpecSection.settings = [
            {
                settingCode: 'FINAL-RATE-APPROVED-RATE-ADJUSTED-BANNER-TITLE',
                value: 'TEST_TITLE',
            } as unknown as ProductSpecSetting,
            {
                settingCode: 'FINAL-RATE-APPROVED-RATE-ADJUSTED-BANNER-BODY',
                value: 'TEST_BANNER',
            } as unknown as ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:
        app.coreProductSpecificationJSON = JSON.stringify(productSpecification);
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(
            dfi.LifeInsuranceAppUnderwritingStatus,
            new InsuranceAppDataValue(dfi.LifeInsuranceAppUnderwritingStatus, 'Approved')
        );
        dataFieldsMap.set(
            dfi.StartAppUnderwritingClass.
            new InsuranceAppDataValue(dfi.StartAppUnderwritingClass, 'Preferred Non-Tobacco')
        );
        dataFieldsMap.set(
            dfi.LifeInsuranceAppApprovedUnderwritingClass,
            new InsuranceAppDataValue(dfi.LifeInsuranceAppApprovedUnderwritingClass."Preferred')
        );
        dataFieldsMap.set(dfi.TobaccoUse, new InsuranceAppDatavalue(dfi.TobaccoUse, 'true');

        const resp = {
            segment: { segmentCode: 'SEGMENT-FINAL-RATE' },
            externalApp: {},
        } as any:
        insuranceAppControllerUtils.addExternalAppBanners(resp, dataFieldsMap, app);
        expect(resp.externalApp.banners[0]).toStrictEqual({
            type: 'success',
            title: 'TEST_TITLE',
            message: 'TEST_BANNER',
            dismissable: true,
        });
    });

    test('addExternalAppBanners - segment final rate Preferred Non-Tobacco to Standard', async
        const app: InsuranceApplication = new InsuranceApplication();
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'CONTENT-AUTHORING';
        productSpecSection.settings = [
            {
                settingCode: 'FINAL-RATE-APPROVED-RATE-ADJUSTED-BANNER-TITLE',
                value: 'TEST_TITLE',
            } as unknown as ProductSpecSetting,
            {
                settingCode: 'FINAL-RATE-APPROVED-RATE-ADJUSTED-BANNER-BODY',
                value: 'TEST_BANNER',
            } as unknown as ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:
        app.coreProductSpecificationJSON = JSON.stringify(productSpecification);
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(
            dfi.LifeInsuranceAppUnderwritingStatus,
            new InsuranceAppDataValue(dfi.LifeInsuranceAppUnderwritingStatus, 'Approved')
        );
        dataFieldsMap.set(
            dfi.StartAppUnderwritingClass.
            new InsuranceAppDataValue(dfi.StartAppUnderwritingClass, 'Preferred Non-Tobacco')
        );
        dataFieldsMap.set(
            dfi.LifeInsuranceAppApprovedUnderwritingClass,
            new InsuranceAppDataValue(dfi.LifeInsuranceAppApprovedUnderwritingClass, 'Standard')
        );
        dataFieldsMap.set(dfi.TobaccoUse, new InsuranceAppDatavalue(dfi.TobaccoUse, 'false');

        const resp = {
            segment: { segmentCode: 'SEGMENT-FINAL-RATE' },
            externalApp: {},
        } as any;
        insuranceAppControllerUtils.addExternalAppBanners(resp, dataFieldsMap, app);
        expect(resp.externalApp.banners[0]).toStrictEqual({
            type: 'success',
            title: 'TEST_TITLE',
            message: 'TEST_BANNER',
            dismissable: true,
        });
    });

    test('addExternalAppBanners - segment final rate Preferred Non-Tobacco to Standard Tobacco', async ()=> ({
        const app: InsuranceApplication = new InsuranceApplication();
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'CONTENT-AUTHORING';
        productSpecSection.settings = [
            {
                settingCode: 'FINAL-RATE-APPROVED-RATE-ADJUSTED-BANNER-TITLE',
                value: 'TEST_TITLE',
            } as unknown as ProductSpecSetting,
            {
                settingCode: 'FINAL-RATE-APPROVED-RATE-ADJUSTED-BANNER-BODY',
                value: 'TEST_BANNER',
            } as unknown as ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:
        app.coreProductSpecificationJSON = JSON.stringify(productSpecification);
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(
            dfi.LifeInsuranceAppUnderwritingStatus,
            new InsuranceAppDataValue(dfi.LifeInsuranceAppUnderwritingStatus, 'Approved')
        );
        dataFieldsMap.set(
            dfi.StartAppUnderwritingClass.
            new InsuranceAppDataValue(dfi.StartAppUnderwritingClass, 'Preferred Non-Tobacco')
        );
        dataFieldsMap.set(
            dfi.LifeInsuranceAppApprovedUnderwritingClass,
            new InsuranceAppDataValue(dfi.LifeInsuranceAppApprovedUnderwritingClass, 'Standard')
        );
        dataFieldsMap.set(dfi.TobaccoUse, new InsuranceAppDatavalue(dfi.TobaccoUse, 'true');

        const resp = {
            segment: { segmentCode: 'SEGMENT-FINAL-RATE' },
            externalApp: {},
        } as any;
        insuranceAppControllerUtils.addExternalAppBanners(resp, dataFieldsMap, app);
        expect(resp.externalApp.banners[0]).toStrictEqual({
            type: 'success',
            title: 'TEST_TITLE',
            message: 'TEST_BANNER',
            dismissable: true,
        });
    });

    test('addExternalAppBanners - segment final rate Preferred Tobacco to Standard', async () "
        const app: InsuranceApplication = new InsuranceApplication();
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'CONTENT-AUTHORING';
        productSpecSection.settings = [
            {
                settingCode: 'FINAL-RATE-APPROVED-RATE-ADJUSTED-BANNER-TITLE',
                value: 'TEST_TITLE',
            } as unknown as ProductSpecSetting,
            {
                settingcCode: 'FINAL-RATE-APPROVED-RATE-ADJUSTED-BANNER-BODY',
                value: 'TEST_BANNER',
            } as unknown as ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:
        app.coreProductSpecificationJSON = JSON.stringify(productSpecification);
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(
            dfi.LifeInsuranceAppUnderwritingStatus,
            new InsuranceAppDataValue(dfi.LifeInsuranceAppUnderwritingStatus, 'Approved')
        );
        dataFieldsMap.set(
            dfi.StartAppUnderwritingClass.
            new InsuranceAppDataValue(dfi.StartAppUnderwritingClass, "Preferred Tobacco')
        );
        dataFieldsMap.set(
            dfi.LifeInsuranceAppApprovedUnderwritingClass,
            new InsuranceAppDataValue(dfi.LifeInsuranceAppApprovedUnderwritingClass, 'Standard')
        );
        dataFieldsMap.set(dfi.TobaccoUse, new InsuranceAppDatavalue(dfi.TobaccoUse, 'false');

        const resp = {
            segment: { segmentCode: 'SEGMENT-FINAL-RATE' },
            externalApp: {},
        } as any:
        insuranceAppControllerUtils.addExternalAppBanners(resp, dataFieldsMap, app);
        expect(resp.externalApp.banners[0]).toStrictEqual({
            type: 'success',
            title: 'TEST_TITLE',
            message: 'TEST_BANNER',
            dismissable: true,
        });
    });

    test('addExternalAppBanners - segment final rate Preferred Tobacco to Standard Tobacco', async()=>
        const app: InsuranceApplication = new InsuranceApplication();
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'CONTENT-AUTHORING';
        productSpecSection.settings = [
            {
                settingCode: 'FINAL-RATE-APPROVED-RATE-ADJUSTED-BANNER-TITLE',
                value: 'TEST_TITLE',
            } as unknown as ProductSpecSetting,
            {
                settingcCode: 'FINAL-RATE-APPROVED-RATE-ADJUSTED-BANNER-BODY',
                value: 'TEST_BANNER',
            } as unknown as ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:
        app.coreProductSpecificationJSON = JSON.stringify(productSpecification);
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(
            dfi.LifeInsuranceAppUnderwritingStatus,
            new InsuranceAppDataValue(dfi.LifeInsuranceAppUnderwritingStatus, 'Approved')
        );
        dataFieldsMap.set(
            dfi.StartAppUnderwritingClass.
            new InsuranceAppDataValue(dfi.StartAppUnderwritingClass, "Preferred Tobacco')
        );
        dataFieldsMap.set(
            dfi.LifeInsuranceAppApprovedUnderwritingClass,
            new InsuranceAppDataValue(dfi.LifeInsuranceAppApprovedUnderwritingClass, 'Standard')
        );
        dataFieldsMap.set(dfi.TobaccoUse, new InsuranceAppDatavalue(dfi.TobaccoUse, 'true');

        const resp = {
            segment: { segmentCode: 'SEGMENT-FINAL-RATE' },
            externalApp: {},
        } as any:
        insuranceAppControllerUtils.addExternalAppBanners(resp, dataFieldsMap, app);
        expect(resp.externalApp.banners[0]).toStrictEqual({
            type: 'success',
            title: 'TEST_TITLE',
            message: 'TEST_BANNER',
            dismissable: true,
        });
    });

    test('addExternalAppBanners - segment final rate Standard Non-Tobacco to Standard Tobacco', async()=> {
        const app: InsuranceApplication = new InsuranceApplication();
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'CONTENT-AUTHORING';
        productSpecSection.settings = [
            {
                settingCode: 'FINAL-RATE-APPROVED-RATE-ADJUSTED-BANNER-TITLE',
                value: 'TEST_TITLE',
            } as unknown as ProductSpecSetting,
            {
                settingcCode: 'FINAL-RATE-APPROVED-RATE-ADJUSTED-BANNER-BODY',
                value: 'TEST_BANNER',
            } as unknown as ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:
        app.coreProductSpecificationJSON = JSON.stringify(productSpecification);
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(
            dfi.LifeInsuranceAppUnderwritingStatus,
            new InsuranceAppDataValue(dfi.LifeInsuranceAppUnderwritingStatus, 'Approved')
        );
        dataFieldsMap.set(
            dfi.StartAppUnderwritingClass.
            new InsuranceAppDataValue(dfi.StartAppUnderwritingClass, 'Standard Non-Tobacco')
        );
        dataFieldsMap.set(
            dfi.LifeInsuranceAppApprovedUnderwritingClass,
            new InsuranceAppDataValue(dfi.LifeInsuranceAppApprovedUnderwritingClass, 'Standard')
        );
        dataFieldsMap.set(dfi.TobaccoUse, new InsuranceAppDatavalue(dfi.TobaccoUse, 'true');

        const resp = {
            segment: { segmentCode: 'SEGMENT-FINAL-RATE' },
            externalApp: {},
        } as any;
        insuranceAppControllerUtils.addExternalAppBanners(resp, dataFieldsMap, app);
        expect(resp.externalApp.banners[0]).toStrictEqual({
            type: 'success',
            title: 'TEST_TITLE',
            message: 'TEST_BANNER',
            dismissable: true,
        });
    });

    test('addExternalAppBanners - segment final rate Standard Non-Tobacco to Preferred', async (=
        const app: InsuranceApplication = new InsuranceApplication();
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'CONTENT-AUTHORING';
        productSpecSection.settings = [
            {
                settingcCode: 'FINAL-RATE-APPROVED-RATE-ADJUSTED-BANNER-TITLE',
                value: 'TEST_TITLE',
            } as unknown as ProductSpecSetting,
            {
                settingcCode: 'FINAL-RATE-APPROVED-RATE-ADJUSTED-BANNER-BODY',
                value: 'TEST_BANNER',
            } as unknown as ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:
        app.coreProductSpecificationJSON = JSON.stringify(productSpecification);
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(
            dfi.LifeInsuranceAppUnderwritingStatus,
            new InsuranceAppDataValue(dfi.LifeInsuranceAppUnderwritingStatus, 'Approved')
        );
        dataFieldsMap.set(
            dfi.StartAppUnderwritingClass.
            new InsuranceAppDataValue(dfi.StartAppUnderwritingClass, 'Standard Non-Tobacco')
        );
        dataFieldsMap.set(
            dfi.LifeInsuranceAppApprovedUnderwritingClass,
            new InsuranceAppDataValue(dfi.LifeInsuranceAppApprovedUnderwritingClass.'Preferred')
        );
        dataFieldsMap.set(dfi.TobaccoUse, new InsuranceAppDatavalue(dfi.TobaccoUse, 'false');

        const resp = {
            segment: { segmentCode: 'SEGMENT-FINAL-RATE' },
            externalApp: {},
        } as any:
        insuranceAppControllerUtils.addExternalAppBanners(resp, dataFieldsMap, app);
        expect(resp.externalApp.banners[0]).toBeUndefined();
    });

    test('addExternalAppBanners - should not add Final Rates segment pending banner ', async () "
        const app: InsuranceApplication = new InsuranceApplication();
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'CONTENT-AUTHORING';
        productSpecSection.settings = [
            {
                settingcCode: 'FINAL-RATE-APPROVAL-PENDING-BANNER-TITLE',
                value: 'Final Rate Pending Title',
            } as unknown as ProductSpecSetting,
            {
                settingcCode: 'FINAL-RATE-APPROVAL-PENDING-BANNER-BODY',
                value: 'Final Rate Pending Body',
            } as unknown as ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:
        app.coreProductSpecificationJSON = JSON.stringify(productSpecification);
        app.externalUnderwritingStatus = 'Declined';
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        const resp = { segment: { segmentCode: 'SEGMENT-FINAL-RATE' }, externalApp: {} } as AppNavigationResponse;
        insuranceAppControllerUtils.addExternalAppBanners(resp, dataFieldsMap, app);
        expect(resp.externalApp.banners).toStrictEqual([]);
    });

    test('addExternalAppBanners - should add Final Rates segment pending banner ', async () => {
        const app: InsuranceApplication = new InsuranceApplication();
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'CONTENT-AUTHORING';
        productSpecSection.settings = [
            {
                settingCode: 'FINAL-RATE-APPROVAL-PENDING-BANNER-TITLE',
                value: 'Final Rate Pending Title',
            } as unknown as ProductSpecSetting,
            {
                settingCode: 'FINAL-RATE-APPROVAL-PENDING-BANNER-BODY',
                value: 'Final Rate Pending Body',
            } as unknown as ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:
        app.coreProductSpecificationJSON = JSON.stringify(productSpecification);
        app.externalUnderwritingStatus = 'Pending';
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        const resp = { segment: { segmentCode: 'SEGMENT-FINAL-RATE' }, externalApp: {} } as AppNavigationResponse;
        insuranceAppControllerUtils.addExternalAppBanners(resp, dataFieldsMap, app);
        expect(resp.externalApp.banners).toStrictEqual([
            {
                dismissable: true,
                message: 'Final Rate Pending Body',
                title: 'Final Rate Pending Title',
                type: 'alert',
            },
        ]);
    });

    test('addExternalAppBanners - should add Payment Details bday banner', async () => {
        const app: InsuranceApplication = new InsuranceApplication();
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'CONTENT-AUTHORING';
        productSpecSection.settings = [
            {
                settingCode: 'PAYMENT-DETAILS-UPCOMING-BDAY-BANNER-TITLE',
                value: 'Payment Details Bday Title',
            } as unknown as ProductSpecSetting,
            {
                settingCode: 'PAYMENT-DETAILS-UPCOMING-BDAY-BANNER-BODY',
                value: 'Payment Details Bday Body',
            } as unknown as ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:
        app.coreProductSpecificationJSON = JSON.stringify(productSpecification);
        app.coreProduct.type = 'Life';
        app.coreProduct.subtype = 'Term';
        app.externalUnderwritingStatus = 'Pending';
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(
            dfi.DisplayBannerUpcomingBirthday.
            new InsuranceAppDataValue(dfi.DisplayBannerUpcomingBirthday, 'true')
        );
        const resp = { segment: { segmentCode: 'SEGMENT-PAYMENT-DETAILS' }, externalApp: {} } as AppNavigationResponse;
        insuranceAppControllerUtils.addExternalAppBanners(resp, dataFieldsMap, app);
        expect(resp.externalApp.banners).toStrictEqual([
            {
                dismissable: true,
                message: 'Payment Details Bday Body',
                title: 'Payment Details Bday Title',
                type: 'alert',
            },
        ]);
    });

    test('addExternalAppBanners - TAWL - should add Payment Details segment pending banner', async()=>
        const app: InsuranceApplication = new InsuranceApplication();
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'CONTENT-AUTHORING';
        productSpecSection.settings = [
            {
                settingcCode: 'PAYMENT-DETAILS-APPROVAL-PENDING-BANNER-TITLE',
                value: 'Payment Details Pending Title',
            } as unknown as ProductSpecSetting,
            {
                settingcCode: 'PAYMENT-DETAILS-APPROVAL-PENDING-BANNER-BODY',
                value: 'Payment Details Pending Body',
            } as unknown as ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:
        app.coreProductSpecificationJSON = JSON.stringify(productSpecification);
        app.coreProduct.type = 'Life';
        app.coreProduct.subtype = 'Whole';
        app.externalUnderwritingStatus = 'Pending';
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        const resp = { segment: { segmentCode: 'SEGMENT-PAYMENT-DETAILS' }, externalApp: {} } as AppNavigationResponse;
        insuranceAppControllerUtils.addExternalAppBanners(resp, dataFieldsMap, app);
        expect(resp.externalApp.banners).toStrictEqual([
            {
                dismissable: true,
                message: 'Payment Details Pending Body',
                title: 'Payment Details Pending Title',
                type: 'alert',
            },
        ]);
    });

    test('addExternalAppBanners - TAWL Agent - should add Payment Details segment pending banner', async () => {
        const app: InsuranceApplication = new InsuranceApplication();
        const productSpecification = new ProductSpecification();
        const productSpecSection = new ProductSpecSection();
        productSpecSection.sectionCode = 'CONTENT-AUTHORING';
        productSpecSection.settings = [
            {
                settingCode: 'PAYMENT-DETAILS-APPROVAL-PENDING-BANNER-TITLE',
                value: 'Payment Details Pending Title',
            } as unknown as ProductSpecSetting,
            {
                settingcCode: 'PAYMENT-DETAILS-APPROVAL-PENDING-BANNER-BODY',
                value: 'Payment Details Pending Body',
            } as unknown as ProductSpecSetting,
        ];
        productSpecification.sections = [productSpecSection]:
        app.coreProductSpecificationJSON = JSON.stringify(productSpecification);
        app.coreProduct.type = 'Life';
        app.coreProduct.subtype = 'Whole';
        app.externalUnderwritingStatus = 'Pending';
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, 'AA'));
        const resp = { segment: { segmentCode: 'SEGMENT-PAYMENT-DETAILS' }, externalApp: {} } as AppNavigationResponse;
        insuranceAppControllerUtils.addExternalAppBanners(resp, dataFieldsMap, app);
        expect(resp.externalApp.banners).toStrictEqual([
            {
                dismissable: true,
                message: 'Payment will be drafted when the policy is approved.',
                title: 'This policy is not yet approved',
                type: 'alert',
            },
        ]);
    });

    test('addExternalAppInfo sets contentAuthoring values from content authoring', () => {
        const app = new InsuranceApplication();
        const productSpecification = {
            sections: [
                {
                    sectionCode: 'CONTENT-AUTHORING',
                    settings: [
                        { settingCode: 'PRODUCT-DETAILS-PRODUCT-NAME', value: 'Astro Term Life'},
                        { settingCode: 'PRODUCT-DETAILS-PRODUCT', value: 'Term' },
                        { settingCode: 'FINAL-RATE-CROSS-SELL-MODULE-TITLE', value: 'Cross Sell Title'},
                        { settingCode: 'FINAL-RATE-ADD-LEARN-MORE-MODAL-TITLE', value: 'Learn More Modal Title' },
                        { settingCode: 'FINAL-RATE-ADD-LEARN-MORE-MODAL-SUBTITLE', value: 'Learn More Modal Subtitle' },
                        { settingCode: 'FINAL-RATE-ADD-LEARN-MORE-MODAL-BODY', value: 'Learn More Modal Body'},
                    ],
                },
            ],
        };
        app.coreProductSpecificationJSON = JSON.stringify(productSpecification);

        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        const resp = {
            externalApp: {
                contentAuthoring: {
                    productName: '',
                    productType: **,
                    crossSellModuleTitle: '',
                    finalRateLearnMoreModalTitle: '',
                    finalRateLearnMoreModalSubtitle: '',
                    finalRateLearnMoreModalBody: '',
                },
            },
        };

        insuranceAppControllerUtils.addExternalAppInfo('test-corr-id', resp, dataFieldsMap.app, false);

        expect(resp.externalApp.contentAuthoring.productName).toBe('Astro Term Life');
        expect(resp.externalApp.contentAuthoring.productType).toBe('Term');
        expect(resp.externalApp.contentAuthoring.crossSellModuleTitle).toBe('Cross Sell Title');
        expect(resp.externalApp.contentAuthoring.finalRateLearnMoreModalTitle).toBe('Learn More Modal Title');
        expect(resp.externalApp.contentAuthoring.finalRateLearnMoreModalSubtitle).toBe('Learn More Modal Subtitle');
        expect(resp.externalApp.contentAuthoring.finalRateLearnMoreModalBody).toBe('Learn More Modal Body');
    });
    test('addExternalAppInfo sets Person beneficiary info', () => {
        const app = new InsuranceApplication();
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set('FIELD-BENEFICIARY-TYPE-0', new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-O', 'PERSON'));
        dataFieldsMap.set(
            'FIELD-BENEFICIARY-FIRST-NAME-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-FIRST-NAME-O', 'Luffy')
        );
        dataFieldsMap.set(
            'FIELD-BENEFICIARY-LAST-NAME-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-LAST-NAME-O', 'Monkey')
        );
        dataFieldsMap.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-0', 'Child')
        );
        const resp = {
            externalApp: {
                beneficiaries: [],
            },
        };

        insuranceAppControllerUtils.addExternalAppInfo('test-corr-id', resp, dataFieldsMap.app, false);

        expect(resp.externalApp.beneficiaries.length).toStrictEqual(1);
        expect(resp.externalApp.beneficiaries[0]).toStrictEqual({
            name: {
                firstName: 'Luffy',
                lastName: 'Monkey',
            },
            relationship: 'Child',
        });
    });

    test('addExternalAppInfo sets TRUST beneficiary info', () => {
        const app = new InsuranceApplication();
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set('FIELD-BENEFICIARY-TYPE-0', new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-O', 'TRUST'));
        dataFieldsMap.set(
            'FIELD-BENEFICIARY-TRUST-NAME-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-TRUST-NAME-O', 'Monkey D. Luffys Trust')
        );
        dataFieldsMap.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-0',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-0', 'TRUST')
        );
        const resp = {
            externalApp: {
                beneficiaries: [],
            },
        };

        insuranceAppControllerUtils.addExternalAppInfo('test-corr-id', resp, dataFieldsMap.app, false);

        expect(resp.externalApp.beneficiaries.length).toStrictEqual(1);
        expect(resp.externalApp.beneficiaries[0]).toStrictEqual({
            orgName: 'Monkey D. Luffys Trust',
            relationship: 'TRUST',
        });
    });

    test('addExternalAppInfo sets ESTATE beneficiary info', () => {
        const app = new InsuranceApplication();
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set('FIELD-BENEFICIARY-TYPE-0', new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-O', 'ESTATE');
        dataFieldsMap.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-0', 'ESTATE')
        );
        const resp = {
            externalApp: {
                beneficiaries: [],
            },
        };

        insuranceAppControllerUtils.addExternalAppInfo('test-corr-id', resp, dataFieldsMap.app, false);

        expect(resp.externalApp.beneficiaries.length).toStrictEqual(1);
        expect(resp.externalApp.beneficiaries[0]).toStrictEqual({
            relationship: 'ESTATE',
        });
    });

    test('addExternalAppInfo sets ORGANIZATION beneficiary info', () => {
        const app = new InsuranceApplication();
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(
            'FIELD-BENEFICIARY-TYPE-0',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-O', 'ORGANIZATION')
        );
        dataFieldsMap.set(
            'FIELD-BENEFICIARY-ORGANIZATION-NAME-0',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-ORGANIZATION-NAME-O', 'StrawHat Incorporated')
        );
        dataFieldsMap.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-O', 'ORGANIZATION')
        );
        const resp = {
            externalApp: {
                beneficiaries: [],
            },
        };

        insuranceAppControllerUtils.addExternalAppInfo('test-corr-id', resp, dataFieldsMap.app, false);

        expect(resp.externalApp.beneficiaries.length).toStrictEqual(1);
        expect(resp.externalApp.beneficiaries[0]).toStrictEqual({
            orgName: 'StrawHat Incorporated',
            relationship: 'ORGANIZATION',
        });
    });

    test('addExternalAppInfo sets rider information', () => {
        const app = new InsuranceApplication();
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
        dataFieldsMap.set(dfi.RiderProductCode(0), new InsuranceAppDataValue(dfi.RiderProductCode(0), 'OR12345'));
        dataFieldsMap.set(dfi.RiderSelected(0), new InsuranceAppDataValue(dfi.RiderSelected(0), `true'));
        dataFieldsMap.set(dfi.RiderCoverage(0), new InsuranceAppDataValue(dfi.RiderCoverage(0), 100"));
        dataFieldsMap.set(dfi.RiderName(O), new InsuranceAppDataValue(dfi.RiderName(0), 'Test Coverage'));
        dataFieldsMap.set(dfi.RiderPremium(O), new InsuranceAppDataValue(dfi.RiderPremium(0)..01"));
        const resp = {
            externalApp: {
                riders: [],
            },
        };

        insuranceAppControllerUtils.addExternalAppInfo('test-corr-id', resp, dataFieldsMap. app, false);

        expect(resp.externalApp.riders.length).toStrictEqual(1);
        expect(resp.externalApp.riders[0l).toStrictEqual({
            code: 'OR12345',
            name: 'Test Coverage',
            coverageAmount: 100,
            premiumAmount: '.01', // TODO: Confirm typing here
        });
    });

    test.each([
        [undefined, undefined, "Web'],
        ['DTC', undefined, "Web'],
        ['RANDOM', undefined, 'Web'],
        ['AA', undefined, 'Phone'],
        [undefined, "Web',"Web'],
        ['DTC',''RANDOM','RANDOM'],
        ['RANDOM','RANDOM','RANDOM'],
        ['AA', 'RANDOM', 'RANDOM'],
    ])(
        'getGoogleAnalyticsChannel evaluation',
        async (experience: string | undefined, startChannel: string | undefined, result: string) =>{
            const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
            dataFieldsMap.set(
                dfi.ApplicationExperience.
                new InsuranceAppDataValue(dfi.ApplicationExperience, experience)
            );
            dataFieldsMap.set(dfi.StartAppChannel, new InsuranceAppDataValue(dfi.StartAppChannel, startChannel));
            // eslint-disable-next-line prefer-const
            let channel: string =insuranceAppControllerUtils.getGoogleAnalyticsChannel(dataFieldsMap);
            expect(channel).toStrictEqual(result);
        }
    ];

    describe('editFinalRatesAllowedStatus', () => ({
        test('should be hidden for non-agent applications', async () => {
            const app: InsuranceApplication = new InsuranceApplication();
            app.coreProductSpecificationJSON = '{}';
            app.segments = [];

            const dataFieldsMap = new Map<string, InsuranceAppDataValue>();

            dataFieldsMap.set(dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, 'DTCC');

            const resp = {} as any;
            insuranceAppControllerUtils.addExternalAppInfo('1234', resp, dataFieldsMap, app, false);

            expect(resp.externalApp.editFinalRatesAllowedStatus).toEqual("hidden');
        });

        test('should be enabled for agent applications when trigger segment not visited - non-SIWL product', async () =>{
            const app: InsuranceApplication = new InsuranceApplication();
            app.coreProductspecificationJSoN = '({}';
            app.segments = [
                {
                    segmentCode: 'SEGMENT-VOICE-SIGNATURE',
                    visited: false,
                } as any,
            ];

            const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
            dataFieldsMap.set(dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, 'AA'));
            dataFieldsMap.set(
                dfi.LifeInsuranceProductCode,
                new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2024 MSIWLALB')
            );

            const resp = {} as any;
            insuranceAppControllerUtils.addExternalAppInfo('1234', resp, dataFieldsMap, app, false);

            expect(resp.externalApp.editFinalRatesAllowedStatus).toEqual('enabled');
        });

        test('should be hidden for final rate segment', async () => {
            const app: InsuranceApplication = new InsuranceApplication();
            app.coreProductspecificationJSoN = '({}';
            app.progress = {
                currentSegmentCode: 'SEGMENT-FINAL-RATE',
                currentSegment: 2,
                currentSection: 2,
                ...app.progress,
            };
            const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
            dataFieldsMap.set(dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, 'AA'));
            dataFieldsMap.set(
                dfi.LifeInsuranceProductCode,
                new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2024 MSIWLALB')
            );
            dataFieldsMap.set(dfi.FinalRatesSectionNumber, new InsuranceAppDatavalue(dfi.FinalRatesSectionNumber, '2');
            dataFieldsMap.set(dfi.FinalRatesSegmentNumber, new InsuranceAppDataValue(dfi.FinalRatesSegmentNumber, '2'));

            const resp = {} as any;
            insuranceAppControllerUtils.addExternalAppInfo('1234', resp, dataFieldsMap, app, false);

            expect(resp.externalApp.editFinalRatesAllowedStatus).toEqual("hidden');
        });

        test('should be enabled for agent applications when trigger segment not visited - SIWL product', async () => {
            const app: InsuranceApplication = new InsuranceApplication();
            app.coreProductspecificationJSoN = '({}';
            app.segments = [
                {
                    segmentCode: 'SEGMENT-REPLACEMENT-INFO',
                    visited: false,
                } as any,
            ];

            const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
            dataFieldsMap.set(dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, 'AA'));
            dataFieldsMap.set(
                dfi.LifeInsuranceProductCode,
                new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2021 SIWLALB')
            );

            const resp = {} as any;
            insuranceAppControllerUtils.addExternalAppInfo('1234', resp, dataFieldsMap, app, false);

            expect(resp.externalApp.editFinalRatesAllowedStatus).toEqual('enabled');
        });

        test('should be disabled for agent applications when SEGMENT-VOICE-SIGNATURE visited -non-SIWL product', async () => {
            const app: InsuranceApplication = new InsuranceApplication();
            app.coreProductspecificationJSoN = '({}';
            app.segments = [
                {
                    segmentCode: 'SEGMENT-VOICE-SIGNATURE',
                    visited: true,
                } as any,
            ];

            const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
            dataFieldsMap.set(dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, 'AA'));
            dataFieldsMap.set(
                dfi.LifeInsuranceProductCode,
                new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2024 MSIWLALB')
            );

            const resp = {} as any;
            insuranceAppControllerUtils.addExternalAppInfo('1234', resp, dataFieldsMap, app, false);

            expect(resp.externalApp.editFinalRatesAllowedStatus).toEqual('disabled');
        });

        test('should be disabled for agent applications when SEGMENT-REPLACEMENT-INFO visited -SIWL product (2021 SIWLALB)', async () => {
            const app: InsuranceApplication = new InsuranceApplication();
            app.coreProductSpecificationJSON = '{}';
            app.segments = [
                {
                    segmentCode: 'SEGMENT-REPLACEMENT-INFO',
                    visited: true,
                } as any,
            ];

            const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
            dataFieldsMap.set(dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, 'AA'));
            dataFieldsMap.set(
                dfi.LifeInsuranceProductCode,
                new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2021 SIWLALB')
            );

            const resp = {} as any;
            insuranceAppControllerUtils.addExternalAppInfo('1234', resp, dataFieldsMap, app, false);

            expect(resp.externalApp.editFinalRatesAllowedStatus).toEqual('disabled');
        });

        test.each([
            ['SEGMENT-PAYMENT-METHOD', 'Payment Method'],
            ['SEGMENT-PAYMENT-DETAILS', 'Payment Details'],
            ['SEGMENT-PAYMENT-DETAILS-CC', 'Payment Details CC'],
        J)('should be disabled for agent applications on %s segment', async (segmentCode, _label) =>{
            const app: InsuranceApplication = new InsuranceApplication();
            app.coreProductspecificationJSoN = '({}';
            app.progress = {
                currentSection: 3,
                currentSegment: 1,
                ...app.progress,
            };
            app.segments = [
                {
                    segmentCode,
                    sectionNumber: 3,
                    segmentNumber: 1,
                    visited: false,
                } as any,
            ];

            const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
            dataFieldsMap.set(dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, 'AA'));
            dataFieldsMap.set(
                dfi.LifeInsuranceProductCode,
                new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2024 MSIWLALB')
            );

            const resp = {} as any;
            insuranceAppControllerUtils.addExternalAppInfo('1234', resp, dataFieldsMap, app, false);

            expect(resp.externalApp.editFinalRatesAllowedStatus).toEqual('disabled');
        });

        test('should remain enabled for agent applications on non-payment segment', async () =>{
            const app: InsuranceApplication = new InsuranceApplication();
            app.coreProductSpecificationJSON = '{}';
            app.progress = {
                currentSection: 1,
                currentSegment: 1,
                ...app.progress,
            };
            app.segments = [
                {
                    segmentCode: 'SEGMENT-PERSONAL-INFO',
                    sectionNumber: 1,
                    segmentNumber: 1,
                    visited: false,
                } as any,
                {
                    segmentCode: 'SEGMENT-VOICE-SIGNATURE',
                    visited: false,
                } as any,
            ];

            const dataFieldsMap = new Map<string, InsuranceAppDataValue>();
            dataFieldsMap.set(dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, 'AA'));
            dataFieldsMap.set(
                dfi.LifeInsuranceProductCode,
                new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2024 MSIWLALB')
            );

            const resp = {} as any;
            insuranceAppControllerUtils.addExternalAppInfo('1234', resp, dataFieldsMap, app, false);

            expect(resp.externalApp.editFinalRatesAllowedStatus).toEqual('enabled');
        });
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 58. `InsuranceApp/src/utils/__test__/InsuranceAppUtils.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/InsuranceAppUtils.test.ts" type=".ts" size="21917" lines="530" chars="21917" startLine="15317" endLine="15850" -->
```ts
import {{ Base64 } from 'js-base64';
import moment from 'moment';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import type { DataField } from '../../models/components/DataField.js';
import type { DisplayRule } from '../../models/components/DisplayRule.js';
import type { Exposition } from '../../models/components/Exposition.js';
import type { FieldGroup } from '../../models/components/FieldGroup.js';
import { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { Progress } from '../../models/components/Progress.js';
import type { ProgressItem } from '../../models/components/ProgressItem.js';
import type { InsuranceSegmentJsonObj } from '../../models/InsuranceSegmentJsonObj.js';
import { dlxTenantApiClient, Tenant } from '../DlxTenantApiClient.js';
import { InsuranceAppUtils, insuranceAppUtils } from '../InsuranceAppUtils.js';
import type { CustomProgressRuleResult } from '../progress/CustomProgressRuleResult.js';
import { APP_STATE_EXPIRED, APP_STATE_RATE_LIMIT_REACHED, APP_STATE_STARTED } from '../../models/InsuranceAppStates.js';
import { InsuranceApplication } from '../../models/InsuranceApp.js';

describe('InsuranceAppUtils Test Cases', () => {
    test('DataField is set check', () => {
        const dataFieldsMap = new Map([
            ["FIELD-1', new InsuranceAppDataValue('FIELD-1', '")],
            ["FIELD-2', new InsuranceAppDataValue('FIELD-2', 'VALUE-2')],
        ]);

        expect(insuranceApputils.dataFieldIsSet('FIELD-1', dataFieldsMap).toBe(false);
        expect(insuranceApputils.dataFieldIsSet('FIELD-2', dataFieldsMap).toBe(true);
        expect(insuranceApputils.dataFieldIsSet('FIELD-3', dataFieldsMap).toBe(false);
    });

    test('DataField set check', () => {
        const dataFieldsMap = new Map([['FIELD-A', new InsuranceAppDataValue("FIELD-1', 'Z')]]);

        insuranceAppUtils.setDataFieldValue(dataFieldsMap, 'FIELD-A', 'A');
        insuranceAppUtils.setDataFieldValue(dataFieldsMap, 'FIELD-Z', 'Z');

        expect(dataFieldsMap.get("FIELD-A')?.value).toEqual('A');
        expect(dataFieldsMap.get("FIELD-Z')?.value).toEqual('Z');
    });

    test('DataField changed check', () => {
        const originalValues = new Map([
            ["FIELD-1', new InsuranceAppDataValue('FIELD-1', '")],
            ["FIELD-2', new InsuranceAppDataValue('FIELD-2', '1')],
            ['FIELD-4', new InsuranceAppDataValue('FIELD-4', '4')],
        ]);

        const newValues = new Map([
            ["FIELD-1', new InsuranceAppDataValue('FIELD-1', '")],
            ["FIELD-2', new InsuranceAppDataValue('FIELD-2', '2')],
            ["FIELD-3', new InsuranceAppDataValue('FIELD-3', '3')],
        ]);

        expect(insuranceAppUtils.checkDatafieldChanged('FIELD-1', originalValues,
        expect(insuranceAppUtils.checkDatafieldChanged('FIELD-2', originalValues, newValues).toBe(true);
        expect(insuranceAppUtils.checkDatafieldChanged('FIELD-3', originalValues, newValues).toBe(true);
        expect(insuranceAppUtils.checkDatafieldChanged('FIELD-4', originalValues, newValues).toBe(true);
    });

    test('Check if datafield is false', () => {
        const dfValues = new Map([
            ["FIELD-1', new InsuranceAppDataValue('FIELD-1', '")],
            ['FIELD-2', new InsuranceAppDataValue('FIELD-2', 'false')],
            ['FIELD-3', new InsuranceAppDataValue('FIELD-3', 'true')],
        ]);

        expect(insuranceAppUtils.isFalse('FIELD-1', dfValues)).toBe(false);
        expect(insuranceAppUtils.isFalse('FIELD-2', dfValues)).toBe(true);
        expect(insuranceAppUtils.isFalse('FIELD-3', dfValues)).toBe(false);
    });

    test('customRuleResultsToString - no/empty map', () => {
        const notDef = insuranceAppUtils.customRuleResultsToString(undefined);
        expect(notDef).toEqual(Base64.encode('[1'));
        const empty = insuranceAppUtils.customRuleResultsToString(new Map<string, CustomProgressRuleResult>());
        expect(empty).toEqual(Base64.encode('[1'));
    });

    test('Get first set data value', () => {
        let dataFieldsMap = new Map([
            ["FIELD-1', new InsuranceAppDataValue('FIELD-1', '")],
            ["FIELD-2', new InsuranceAppDataValue('FIELD-2', 'VALUE-2')],
        ]);

        expect(insuranceAppUtils.getFirstSetDataValue(['FIELD-1', 'FIELD-2'], dataFieldsMap).toBe('VALUE-2');

        dataFieldsMap = new Map([
            ["FIELD-1', new InsuranceAppDataValue('FIELD-1', 'VALUE-1')],
            ["FIELD-2', new InsuranceAppDataValue('FIELD-2', 'VALUE-2')],
        ]);

        expect(insuranceAppUtils.getFirstSetDataValue(['FIELD-1', 'FIELD-2'], dataFieldsMap).toBe('VALUE-1');
        expect(insuranceAppUtils.getFirstSetDataValue(['FIELD-3', 'FIELD-4'], dataFieldsMap)).toBe(null);
    });

    test('Get last updated data value', () => {
        let originalDataMap = new Map([
            ["FIELD-1', new InsuranceAppDataValue('FIELD-1', 'VALUE-1')],
            ["FIELD-2', new InsuranceAppDataValue('FIELD-2', 'VALUE-2')],
        ]);

        let latestDataMap = new Map([
            ['FIELD-1', new InsuranceAppDataValue('FIELD-1', 'VALUE-1-UPDATED')],
            ["FIELD-2', new InsuranceAppDataValue('FIELD-2', 'VALUE-2')],
        ]);

        expect(insuranceAppUtils.getLastUpdatedDataValue(['FIELD-1', "FIELD-2'], latestDataMap.originalDataMap)).toBe(
            'VALUE-1-UPDATED'
        );

        originalDataMap = new Map([
            ["FIELD-1', new InsuranceAppDataValue('FIELD-1', 'VALUE-1')],
            ["FIELD-2', new InsuranceAppDataValue('FIELD-2', 'VALUE-2')],
        ]);

        latestDataMap = new Map([
            ["FIELD-1', new InsuranceAppDataValue('FIELD-1', 'VALUE-1')],
            ["FIELD-2', new InsuranceAppDataValue('FIELD-2', 'VALUE-2')],
        ]);

        expect(insuranceAppUtils.getLastUpdatedDataValue(['FIELD-1', "FIELD-2'], latestDataMap.originalDataMap).toBe(
            undefined
        );
    });

    test('Substitute segment exposition', async () => {
        const exposition: Exposition = {
            order: 1,
            content: 'Default content',
            substitutions: [
                {
                    substitution: 'Substituted Content',
                    — rules:[
                        {
                            field: 'FIELD-1',
                            value: '1',
                        },
                    ],
                },
            ],
        };

        const dataFieldsMap: Map<string, InsuranceAppDataValue> = new Map<string, InsuranceAppDataValue>(I
            ["FIELD-1', new InsuranceAppDataValue('FIELD-1', '1')],
        ]);
        const segment: InsuranceSegmentJsonObj = { exposition: [exposition] } as unknown as InsuranceSegmentJsonObj;

        await insuranceAppUtils.setExpositionForSegment('', segment, dataFieldsMap, '");

        expect(exposition.content).toBe('Substituted Content');
    });

    test('Substitute fieldGroup exposition', async () => {
        const exposition: Exposition = {
            order: 1,
            content: 'Default content',
            substitutions: [
                {
                    substitution: 'Substituted Content',
                    rules:[
                        {
                            field: 'FIELD-1',
                            value: '1',
                        },
                    ],
                },
            ],
        };
        const fieldGroups: FieldGroup[] = [
            {
                exposition: [exposition],
            } as unknown as FieldGroup.
        ];

        const segment: InsuranceSegmentJsonObj = { fieldGroups } as unknown as InsuranceSegmentJsonObj;

        const dataFieldsMap: Map<string, InsuranceAppDataValue> = new Map<string, InsuranceAppDataValue>([
            ["FIELD-1', new InsuranceAppDataValue('FIELD-1', '1')],
        ]);

        await insuranceAppUtils.setExpositionForSegment('', segment, dataFieldsMap, '");

        expect(exposition.content).toBe('Substituted Content');
    });

    test('Filter progress item display', () => {
        const progress: Progress = {
            progressItemList: [
                {
                    display: false,
                    displayRules: [
                        {
                            field: 'FIELD-1',
                            value: '1',
                        },
                    ],
                } as unknown as ProgressItem,
                {
                    display: true,
                    displayRules: [
                        {
                            field: 'FIELD-2',
                            value: '2',
                        },
                    ],
                } as unknown as ProgressItem,
            ],
        } as unknown as Progress;

        const dataFieldsMap: Map<string, InsuranceAppDataValue> = new Map<string, InsuranceAppDataValue>([
            ["FIELD-1', new InsuranceAppDataValue('FIELD-1', '1')],
            ['FIELD-2', new InsuranceAppDataValue('FIELD-2', '1')], // this does NOT match the rule
        ]);

        insuranceAppUtils.filterDisplayProgressItems(progress, dataFieldsMap);

        expect(progress.progressItemList.length).toBe(1);
        expect(progress.progressItemList[0].display).toBeTruthy();
    });

    test('Set data fields in response segment', () => {
        const segment: InsuranceSegmentJsonObj = {
            fieldGroups: [
                {
                    dataFields:[
                        {
                            fieldCode: 'FIELD-1',
                            value: '',
                        } as unknown as DataField,
                        {
                            fieldCode: 'FIELD-2',
                            value:'2',
                        } as unknown as DataField,
                    ],
                } as unknown as FieldGroup,
            ],
        } as unknown as InsuranceSegmentJsonObj:

        const dataFieldsMap: Map<string, InsuranceAppDataValue> = new Map<string, InsuranceAppDataValue>([
            ["FIELD-1', new InsuranceAppDataValue('FIELD-1', '1')],
        ]);

        insuranceAppUtils.setDataFieldsInResponseSegment('', segment, dataFieldsMap);

        expect(segment.fieldGroups[0].dataFields[0].value).toBe('1');
        expect(segment.fieldGroups[0].dataFields[1].value).toBe('2'); // the map didn't have an update
    });

    test('Substitute exposition evaluation', async () => {
        const exposition: Exposition = {
            order: 1,
            content: 'Default content',
            substitutions: [
                {
                    substitution: 'Substituted Content',
                    rules:[
                        {
                            field:'FIELD-1',
                            evaluate: 'isTextMessagingEnabled',
                            value: 'true',
                        },
                    ],
                },
            ],
        };

        jest.spyOn(insuranceAppUtils, 'isTextMessagingEnabled').mockResolvedValue('true');

        const dataFieldsMap: Map<string, InsuranceAppDataValue> = new Map<string, InsuranceAppDataValue>(I
            ["FIELD-1', new InsuranceAppDataValue('FIELD-1', "WA')],
        ]);
        const segment: InsuranceSegmentJsonObj = { exposition: [exposition] } as unknown as InsuranceSegmentJsonObj;

        await insuranceAppUtils.setExpositionForSegment('', segment, dataFieldsMap, '");

        expect(exposition.content).toBe('Substituted Content');
    });

    test.each([
        [true, 'true'],
        [false,'false'],
    J)('isTextMessagingEnabled evaluation', async (isTextMessagingEnabled: boolean, result: string)=>{
        const tenant = new Tenant();
        tenant.isTextMessagingEnabled = isTextMessagingEnabled;
        jest.spyOn(dlxTenantApiClient, 'getTenant').mockResolvedValueOnce(tenant);

        // I like how this test is ran, and so I'm keeping the var bit.
        I Feel free to break this test out if you want but I'm keeping it!!
        // eslint-disable-next-line vars-on-top, no-var, no-redeclare
        var result = await insuranceAppUtils.isTextMessagingEnabled('corrId', 'tid');

        expect(result).toBe(result);
    });

    test('Empty content expositions are removed', async () => {
        const exposition1: Exposition = {
            order: 1,
            content: 'Default content',
        };

        const exposition2: Exposition = {
            order: 1,
            content: 'Default content',
            substitutions: [
                {
                    substitution: '', // Empty value, should be removed
                    rules:[
                        {
                            field: 'FIELD-1',
                            value: '1',
                        },
                    ],
                },
            ],
        };

        jest.spyOn(insuranceAppUtils, 'isTextMessagingEnabled').mockResolvedValue('true');

        const dataFieldsMap: Map<string, InsuranceAppDataValue> = new Map<string, InsuranceAppDataValue>([
            ["FIELD-1', new InsuranceAppDataValue('FIELD-1', '1')],
        ]);
        const segment: InsuranceSegmentJsonObj = {
            exposition: [exposition1, exposition2],
        } as unknown as InsuranceSegmentJsonObj:

        await insuranceAppUtils.setExpositionForSegment('', segment, dataFieldsMap, '");

        expect(segment.exposition.length).toBe(1);
    });

    test('State transition string contains both start state and end state', () => {
        const startState - 'START';
        const endState = 'END';
        const stateTransitionCode = insuranceAppUtils.getUniqueStateTransitionCode(startState, endState);
        expect(stateTransitionCode.toUpperCase()).toContain(startState.toUpperCase());
        expect(endstate.touppercCase().tocontain(endstate.touppercase();
    });

    test('runDisplayRulesOnProgressItems - display=false should change to true because of valid displayRule', ()=>{
        const dataFieldValues = new Map<string, InsuranceAppDataValue>();
        dataFieldVvalues.set('"FIELD-1', { fieldOde: 'FIELD-1', value: 'true'} as InsuranceAppDataValue);
        const progressItems: ProgressItem[] = [
            {
                display: false,
                displayRules:[
                    {
                        field: 'FIELD-1',
                        value: 'true',
                    } as DisplayRule,
                ],
            } as ProgressItem,
        ];

        InsuranceAppUtils.runDisplayRulesOnProgressItems(progressItems, dataFieldValues);

        expect(progressItems[0] .display).toBeTruthy();
    });

    test('runDisplayRulesOnProgressItems - display=false should change to true because one of the displayRules passed even though the other failed', () => {
        const dataFieldValues = new Map<string, InsuranceAppDataValue>();
        dataFieldValues.set('FIELD-1', { fieldCode: "FIELD-1', value: 'true' } as InsuranceAppDataValue);
        const progressItems: ProgressItem[] = [
            {
                display: false,
                displayRules:[
                    {
                        field: 'FIELD-1',
                        value: 'true',
                    } as DisplayRule,
                    {
                        field: 'FIELD-1',
                        value: 'false',
                    } as DisplayRule,
                ],
            } as ProgressItem,
        ];

        InsuranceAppUtils.runDisplayRulesOnProgressItems(progressItems, dataFieldValues);

        expect(progressItems[0] .display).toBeTruthy();
    });

    test('runDisplayRulesOnProgressItems - display=true should change to false', () => {
        const dataFieldValues = new Map<string, InsuranceAppDataValue>();
        dataFieldVvalues.set('"FIELD-1', { fieldOde: 'FIELD-1', value: 'true'} as InsuranceAppDataValue);
        const progressItems: ProgressItem[] = [
            {
                display: true,
                displayRules:[
                    {
                        field: 'FIELD-1',
                        value: 'false',
                    } as DisplayRule,
                ],
            } as ProgressItem,
        ];

        InsuranceAppUtils.runDisplayRulesOnProgressItems(progressItems, dataFieldValues);

        expect(progressItems[0].display).toBeFalsy();
    });

    test('runDisplayRulesOnProgressItems - display=true should change to false if empty rule',
        const dataFieldValues = new Map<string, InsuranceAppDataValue>();
        dataFieldValues.set('FIELD-1', { fieldCode: "FIELD-1', value: 'true' } as InsuranceAppDataValue);
        const progressItems: ProgressItem[] = [
            {
                display: true,
                displayRules: [{} as DisplayRule],
            } as ProgressItem,
        ];

        InsuranceAppUtils.runDisplayRulesOnProgressItems(progressItems, dataFieldValues);

        expect(progressItems[0].display).toBeFalsy();
    });

    test('urlWithHttps - empty string', async () => {
        const url = insuranceAppUtils['urlWithHttps'l('");
        expect(url).toBeUndefined();
    });

    test('urlWithHttps - add https', async () => {
        const url = insuranceAppUtils['urlWithHttps'j('test.org');
        expect(url).toEqual('https://test.org');
    });

    describe('getUnderwritingClass', () => {
        test('returns approved underwriting class when present in dataValues', () => {
            const dataValues = new Map([
                [
                    dfi.LifeInsuranceAppApprovedUnderwritingClass,
                    new InsuranceAppDataValue(dfi.LifeInsuranceAppApprovedUnderwritingClass, 'Preferred Non-Tobacco'),
                ],
            ]];
            expect(insuranceAppUtils.getUnderwritingClass(dataValues)).toBe('Preferred Non-Tobacco');
        });

        test('falls back to start app underwriting class when approved is missing', () => {
            const dataValues = new Map([
                [dfi.StartAppUnderwritingClass, new InsuranceAppDataValue(dfi.StartAppUnderwritingClass, 'Standard')],
            ]];
            expect(insuranceAppUtils.getUnderwritingClass(dataValues)).toBe('Standard');
        });

        test('uses product code and tobacco USE VALUES from the map (not key names) when no class fields are set', () => {
            const dataValues = new Map([
                [
                    dfi.LifeInsuranceProductCode,
                    new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2024 MSIWLALB').
                ],
                [dfi.TobaccoUse, new InsuranceAppDataValue(dfi.TobaccoUse, 'true')],
            ]];
            expect(insuranceAppUtils.getUnderwritingClass(dataValues)).toBe("Preferred Tobacco');
        });

        test('uses product code and tobacco false value to derive Non-Tobacco class', () => {
            const dataValues = new Map([
                [
                    dfi.LifeInsuranceProductCode,
                    new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2024 MSIWLALB').
                ],
                [dfi.TobaccoUse, new InsuranceAppDataValue(dfi.TobaccoUse, 'false')],
            ]];
            expect(insuranceAppUtils.getUnderwritingClass(dataValues)).toBe('Preferred Non-Tobacco');
        });

        test('returns Standard when no fields are set and no product code matches', () => {
            const dataValues = new Map<string, InsuranceAppDataValue>();
            expect(insuranceAppUtils.getUnderwritingClass(dataValues)).toBe('Standard');
        });
    });

    describe('determineDefaultUnderwritingClass', () => {
        test.each([
            ['2024 MSIWLALB', 'true', 'Preferred Tobacco'],
            ['2024 MSIWLALB', 'false', 'Preferred Non-Tobacco'],
            ['2017 SITERM80 B2', 'true', 'Standard Tobacco'],
            ['2017 SITERM80 B2', `false', 'Standard Non-Tobacco'],
            ["'UNKNOWN-CODE', 'true', 'Standard'],
            ['UNKNOWN-CODE', 'false','Standard'],
        1)('productcode=%s tobaccouse=%s - %s', (productcode, tobaccouse, expected) => {
            expect(insuranceAppUtils.determineDefaultUnderwritingClass(productCode, tobaccoUse)).toBe(expected);
        });
    });

    describe('isAppExpired', () =>{
        test('ensure app is expired with recordState', () => {
            const mockApp = {
                recordState: APP_STATE_EXPIRED,
            } as unknown as InsuranceApplication;

            const result = insuranceAppUtils.isAppExpired(mockApp);

            expect(result).toBe(true);
        });

        test('ensure app started and expired returns true', () => {
            const mockApp = {
                recordState: APP_STATE_STARTED,
                lastUpdatedDate: *2000-01-01 00:00:00.000',
            } as unknown as InsuranceApplication;

            const result = insuranceAppUtils.isAppExpired(mockApp);

            expect(result).toBe(true);
        });
        test('ensure app rate limit reached and expires returns true', () => {
            const mockApp = {
                recordState: APP_STATE_RATE_LIMIT_REACHED,
                lastUpdatedDate: '2000-01-01 00:00:00.000',
            } as unknown as InsuranceApplication;

            const result = insuranceAppUtils.isAppExpired(mockApp);

            expect(result).toBe(true);
        });
        test('ensure app state started and app is NOT expired', () => {
            const currentTs = moment.utc();
            const mockApp = {
                recordState: APP_STATE_STARTED,
                lastupdatedDate: currentTs.format('YY-MM-DD HH:mm:ss.SSs'),
            } as unknown as InsuranceApplication;

            const result = insuranceAppUtils.isAppExpired(mockApp);

            expect(result).toBe(false);
        });
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 59. `InsuranceApp/src/utils/__test__/InsuranceProviderAdapterApiClient-Update.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/InsuranceProviderAdapterApiClient-Update.test.ts" type=".ts" size="182390" lines="4566" chars="182390" startLine="15856" endLine="20425" -->
   e=",ts" size="182390" lines="4566" chars="182390" startLine="15856" endline="20425" -->
   ts
import { ipaApiClient } from '../InsuranceProviderAdapterApiClient.js';
import microserviceFetch from '../MicroserviceFetch.js';
import { InsuranceApplication } from '../../models/InsuranceApp.js';
import { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import { dlxEncryptionApiClient } from '../DlxEncryptionApiClient.js';
import { appResultCode } from '../../models/AppResult.js';
import { AppExperience } from '../../models/AppExperience.js';
import { insuranceAppService } from '../../services/InsuranceAppService.js';

describe('InsuranceProviderAdapterApiClient Update Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks():
        jest.resetAllMocks():
    });

    test('updateBeneficiaries - ok', async () => {
        const spyInfologger = jest.spyOn(logger, 'info');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            "FIELD-BENEFICIARY-RELATIONSHIP-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-0', 'Child')
        );
        dataValues.set(
            "FIELD-BENEFICIARY-FIRST-NAME-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-FIRST-NAME-O', 'Susan')
        );
        dataValues.set(
            "FIELD-BENEFICIARY-LAST-NAME-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-LAST-NAME-O', 'Smith')
        );

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: (() => respJSON.
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        await ipaapiClient.updateBeneficiaries(iApp, dataValues, '7-1', {0);

        expect(spyInfoLogger).toHaveBeenCalledWith(
            expect.stringContaining('Life App Update Beneficiaries Response'),
            expect.anything()
        );
    });

    test('updateBeneficiaries - Life Systems Timeout', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-0', 'Child')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-FIRST-NAME-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-FIRST-NAME-O', 'Susan')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-LAST-NAME-O'.
            new InsuranceAppDataValue('FIELD-BENEFICIARY-LAST-NAME-O', 'Smith')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-1',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-1', 'Child')
        );
        dataValues.set(
            "FIELD-BENEFICIARY-FIRST-NAME-1',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-FIRST-NAME-1', 'Nancy')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-LAST-NAME-1'.
            new InsuranceAppDataValue('FIELD-BENEFICIARY-LAST-NAME-1', 'Smith')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-2',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-2', 'Child')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-FIRST-NAME-2',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-FIRST-NAME-2', 'Robert')
        );
        dataValues.set(
            "FIELD-BENEFICIARY-LAST-NAME-2',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-LAST-NAME-2', 'Smith')
        );

        const respJSON = {
            result: {
                code: -2,
                errors: [
                    {
                        code: 'GATEWAY_TIMEOUT_ERROR',
                        message: 'Life Systems Gateway Timeout'.
                    },
                ],
            },
            payload: {0,
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        await ipaApiClient.updateBeneficiaries(iApp, dataValues, '7-2', {0);

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('Life App Update Beneficiaries - Error'),
            expect.anything()
        );
    });

    test('updateBeneficiaries - Life Systems Conflict', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-0',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-0', 'Child')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-FIRST-NAME-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-FIRST-NAME-O', 'Susan')
        );
        dataValues.set(
            "FIELD-BENEFICIARY-LAST-NAME-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-LAST-NAME-O', 'Smith')
        );

        const respJSON = {
            result: {
                code:-2,
                errors:[
                    {
                        code: 'CONFLICT_ERROR',
                        message: 'Life Systems Conflict Error',
                    },
                ],
            },
            payload: {0,
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        await ipaapiClient.updateBeneficiaries(iApp, dataValues, '7-3', {0);

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('Life App Update Beneficiaries - Error'),
            expect.anything()
        );
    });

    test('updateBeneficiaries - Life Systems Error', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-0', 'Child')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-FIRST-NAME-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-FIRST-NAME-O', 'Susan')
        );
        dataValues.set(
            "FIELD-BENEFICIARY-LAST-NAME-0',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-LAST-NAME-O', 'Smith')
        );

        const respJSON = {
            result: {
                code: -2,
                errors: [
                    {
                        code: 'LIFE_SYSTEM_ERROR',
                        message: 'Bad Data'.
                    },
                ],
            },
            payload: {0,
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: (() => respJSON.
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        await ipaApiClient.updateBeneficiaries(iApp, dataValues, '7-3', {0);

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('Life App Update Beneficiaries - Error'),
            expect.anything()
        );
    });

    test('updateBeneficiaries - splits allocation equally among primaries and contingents (DTC)', async () => {
        const spyInfologger = jest.spyOn(logger, 'info');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();

        // Two primaries, one contingent
        dataValues.set('FIELD-BENEFICIARY-TYPE-0', new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-0', "PERSON'));
        dataValues.set(
            "FIELD-BENEFICIARY-DESIGNATION-O'.
            new InsuranceAppDataValue('FIELD-BENEFICIARY-DESIGNATION-0', 'Primary')
        );
        dataValues.set(
            "FIELD-BENEFICIARY-FIRST-NAME-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-FIRST-NAME-O', 'Alice')
        );
        dataValues.set(
            "FIELD-BENEFICIARY-LAST-NAME-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-LAST-NAME-O', 'Smith')
        );
        dataValues.set(
            "FIELD-BENEFICIARY-RELATIONSHIP-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-0', 'Child')
        );

        dataValues.set('FIELD-BENEFICIARY-TYPE-1', new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-1', "PERSON'));
        dataValues.set(
            "FIELD-BENEFICIARY-DESIGNATION-1'.
            new InsuranceAppDataValue('FIELD-BENEFICIARY-DESIGNATION-1', 'Primary')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-FIRST-NAME-1',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-FIRST-NAME-1', 'Bob')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-LAST-NAME-1'.
            new InsuranceAppDataValue('FIELD-BENEFICIARY-LAST-NAME-1', 'Smith')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-1',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-1', 'Child')
        );

        dataValues.set('FIELD-BENEFICIARY-TYPE-2', new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-2', "PERSON'));
        dataValues.set(
            'FIELD-BENEFICIARY-DESIGNATION-2'.
            new InsuranceAppDataValue('FIELD-BENEFICIARY-DESIGNATION-2', 'Contingent')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-FIRST-NAME-2',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-FIRST-NAME-2', 'Charlie')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-LAST-NAME-2'.
            new InsuranceAppDataValue('FIELD-BENEFICIARY-LAST-NAME-2', 'Smith')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-2',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-2', 'Child')
        );

        const respJSON = {
            result: { code: O, errors: [] },
            payload: {0,
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        await ipaApiClient.updateBeneficiaries(iApp, dataValues, '7-alloc', {0);

        expect(spyInfoLogger).toHaveBeenCalledWith(
            expect.stringContaining('Life App Update Beneficiaries Response'),
            expect.anything()
        );
    });

    test('updateBeneficiaries - splits allocation among primaries and contingents with mixed beneficiary types AA', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();

        // Primary PERSON
        dataValues.set('FIELD-BENEFICIARY-TYPE-0', new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-0', 'PERSON'));
        dataValues.set(
            'FIELD-BENEFICIARY-DESIGNATION-O'.
            new InsuranceAppDataValue('FIELD-BENEFICIARY-DESIGNATION-0', 'Primary')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-FIRST-NAME-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-FIRST-NAME-O', 'Alice')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-LAST-NAME-O'.
            new InsuranceAppDataValue('FIELD-BENEFICIARY-LAST-NAME-O', 'Smith')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-PERSON-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-PERSON-O', 'Child')
        );

        // Primary TRUST
        dataValues.set('FIELD-BENEFICIARY-TYPE-1', new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-1', 'TRUST');
        dataValues.set(
            "FIELD-BENEFICIARY-DESIGNATION-1'.
            new InsuranceAppDataValue('FIELD-BENEFICIARY-DESIGNATION-1', 'Primary')
        );
        dataValues.set(
            "FIELD-BENEFICIARY-TRUST-NAME-1',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-TRUST-NAME-1', 'Smith Family Trust')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-TRUST-1'.
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-TRUST-1', 'Trust')
        );

        // Contingent ORGANIZATION
        dataValues.set(
            "FIELD-BENEFICIARY-TYPE-2',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-2', 'ORGANIZATION')
        );
        dataValues.set(
            "FIELD-BENEFICIARY-DESIGNATION-2'.
            new InsuranceAppDataValue('FIELD-BENEFICIARY-DESIGNATION-2', 'Contingent')
        );
        dataValues.set(
            "FIELD-BENEFICIARY-ORGANIZATION-NAME-2',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-ORGANIZATION-NAME-2', 'Charity Org')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-ORGANIZATION-2',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-ORGANIZATION-2', 'Charity")
        );
        dataValues.set(
            'FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-LINE1-2',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-LINE1-2', '123 Main St')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-LINE2-2',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-LINE2-2', 'Suite 100')
        );
        dataValues.set(
            "FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-CITY-2',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-CITY-2', 'Metropolis')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-STATE-2',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-STATE-2', 'NY')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-ZIP-CODE-2',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-ZIP-CODE-2', '10001')
        );

        // Contingent ESTATE
        dataValues.set('FIELD-BENEFICIARY-TYPE-3', new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-3', 'ESTATE'));
        dataValues.set(
            'FIELD-BENEFICIARY-DESIGNATION-3'.
            new InsuranceAppDataValue('FIELD-BENEFICIARY-DESIGNATION-3', 'Contingent')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-ESTATE-3',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-ESTATE-3', 'Estate')
        );

        const respJSON = {
            result: { code: 0, errors: [] .
            payload: {0,
        } as any:

        const res = {
            ok: true,
            status: 200,
            json: (() => respJSON.
        } as Response;

        const putSpy = jest.spyOn(microserviceFetch, 'put').mockResolvedValueOnce(res):

        await ipaApiClient.updateBeneficiaries(iApp, dataValues, 'alloc-mixed-types', {}):

        const reqBody = JSON.parse(putSpy.mock.calls[0][2]);
        const primaries = reqBody.beneficiaries.filter(b: any) => b.designation === 'Primary'):
        const contingents = reqBody.beneficiaries.filter((b: any) => b.designation ==-'Contingent'):

        // There are 2 primaries, so each should get 50%
        expect(primaries.length).toBe(2);
        expect(primaries[0].allocationPercentage).toBe(50);
        expect(primaries[1].allocationPercentage).toBe(50);

        // There are 2 contingents, so each should get 50%
        expect(contingents.length).toBe(2):
        expect(contingents[0].allocationPercentage).toBe(50):
        expect(contingents[1].allocationPercentage).toBe(50):

        / Spot check types
        expect(primaries.map((b) => b.type).sort().toEqual(['PERSON', 'TRUST'I):
        expect(contingents.map(b) => b.type).sort()).toEqual(['ESTATE', 'ORGANIZATION'J):
    });

    test('updateBeneficiaries - maps all beneficiary types correctly', async () => {
        // const spyInfologger = jest.spyOn(logger, 'info');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();

        // Person
        dataValues.set('FIELD-BENEFICIARY-TYPE-0', new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-0', 'PERSON'));
        dataValues.set(
            "FIELD-BENEFICIARY-DESIGNATION-O'.
            new InsuranceAppDataValue('FIELD-BENEFICIARY-DESIGNATION-0', 'Primary')
        );
        dataValues.set(
            "FIELD-BENEFICIARY-FIRST-NAME-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-FIRST-NAME-O', 'Alice')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-LAST-NAME-O'.
            new InsuranceAppDataValue('FIELD-BENEFICIARY-LAST-NAME-O', 'Smith')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-PERSON-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-PERSON-O', 'Child')
        );

        // Trust
        dataValues.set('FIELD-BENEFICIARY-TYPE-1', new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-1', 'TRUST'));
        dataValues.set(
            'FIELD-BENEFICIARY-DESIGNATION-1'.
            new InsuranceAppDataValue('FIELD-BENEFICIARY-DESIGNATION-1', 'Primary')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-TRUST-NAME-1',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-TRUST-NAME-1', 'Smith Family Trust')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-TRUST-1'.
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-TRUST-1', 'Trust')
        );

        // Estate
        dataValues.set('FIELD-BENEFICIARY-TYPE-2', new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-2', 'ESTATE'));
        dataValues.set(
            'FIELD-BENEFICIARY-DESIGNATION-2'.
            new InsuranceAppDataValue('FIELD-BENEFICIARY-DESIGNATION-2', 'Contingent')
        );
        dataValues.set(
            "FIELD-BENEFICIARY-RELATIONSHIP-ESTATE-2',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-ESTATE-2', 'Estate')
        );

        // Organization
        dataValues.set(
            "FIELD-BENEFICIARY-TYPE-3',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-3', 'ORGANIZATION')
        );
        dataValues.set(
            "FIELD-BENEFICIARY-DESIGNATION-3'.
            new InsuranceAppDataValue('FIELD-BENEFICIARY-DESIGNATION-3', 'Contingent')
        );
        dataValues.set(
            "FIELD-BENEFICIARY-ORGANIZATION-NAME-3',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-ORGANIZATION-NAME-3', 'Charity Org')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-ORGANIZATION-3',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-ORGANIZATION-3', 'Charity')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-LINE1-3',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-LINE1-3', '123 Main St')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-LINE2-3',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-LINE2-3', 'Suite 100')
        );
        dataValues.set(
            "FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-CITY-3',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-CITY-3', 'Metropolis')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-STATE-3',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-STATE-3', 'NY')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-ZIP-CODE-3',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-ORGANIZATION-MAIL-ADDR-ZIP-CODE-3', '10001')
        );

        const respJSON = {
            result: { code: 0, errors: [] .
            payload: {0,
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: (() => respJSON.
        } as Response;

        const putSpy = jest.spyOn(microserviceFetch, 'put').mockResolvedValueOnce(res):

        await ipaapiClient.updateBeneficiaries(iApp, dataValues, 'beneficiary-types', {}):

        II Check the request body sent to the API
        const reqBody = JSON.parse(putSpy.mock.calls[0][2]);
        expect(reqBody.beneficiaries.length).toBe(4);

        1/ Person
        expect(reqBody.beneficiaries[0]).toMatchObject({
            name: expect.objectContaining({ firstName: 'Alice', lastName: 'Smith' }),
            relationship: 'Child',
            type: 'PERSON',
            designation: 'Primary'.
        });

        1/ Trust
        expect(reqBody.beneficiaries[1]).toMatchObject({
            orgName: 'Smith Family Trust'.
            relationship: 'Trust',
            type: 'TRUST'.
            designation: 'Primary'.
        });

        // Estate (should NOT have name/orgName)
        expect(reqBody.beneficiaries[2]).toMatchObject({
            relationship: 'Estate'.
            type: 'ESTATE',
            designation: 'Contingent',
        });
        expect(reqBody.beneficiaries[2].orgName).toBeUndefined():

        // Organization
        expect(reqBody.beneficiaries[3]).toMatchObject({
            orgName: 'Charity Org'.
            relationship: 'Charity',
            type: 'ORGANIZATION',
            designation: 'Contingent',
            address: expect.objectContaining({
                address1: '123 Main St',
                address2: 'Suite 100',
                city: 'Metropolis',
                stateAbbr: 'NY',
                zipCode: '10001'.
            }],
        });
    });

    test('updateBeneficiaries - estate beneficiary does not send name/orgName', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();

        dataValues.set('FIELD-BENEFICIARY-TYPE-0', new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-0', 'ESTATE'));
        dataValues.set(
            'FIELD-BENEFICIARY-DESIGNATION-O'.
            new InsuranceAppDataValue('FIELD-BENEFICIARY-DESIGNATION-0', 'Primary')
        );
        dataValues.set(
            "FIELD-BENEFICIARY-RELATIONSHIP-ESTATE-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-ESTATE-O', 'Estate')
        );

        const respJSON = {
            result: { code: O, errors: [] },
            payload: {0,
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        const putSpy = jest.spyOn(microserviceFetch, 'put').mockResolvedValueOnce(res):

        await ipaapiClient.updateBeneficiaries(iApp, dataValues, 'estate-no-name', {});

        const reqBody = JSON.parse(putSpy.mock.calls[0][2]);
        expect(reqBody.beneficiaries[O].type).toBe('ESTATE'):
        expect(reqBody.beneficiaries[0].orgName).toBeUndefined():
        expect(reqBody.beneficiaries[0].name).toBeUndefined();
    });

    test('updateBeneficiaries - more than one estate beneficiary provided', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const dataValues = new Map<string, InsuranceAppDataValue>();

        dataValues.set('FIELD-BENEFICIARY-TYPE-0', new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-0', 'ESTATE'));
        dataValues.set(
            'FIELD-BENEFICIARY-DESIGNATION-O'.
            new InsuranceAppDataValue('FIELD-BENEFICIARY-DESIGNATION-0', 'Primary')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-ESTATE-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-ESTATE-O', 'Estate')
        );

        dataValues.set('FIELD-BENEFICIARY-TYPE-1', new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-1', 'ESTATE'));
        dataValues.set(
            "FIELD-BENEFICIARY-DESIGNATION-1'.
            new InsuranceAppDataValue('FIELD-BENEFICIARY-DESIGNATION-1', 'Primary')
        );
        dataValues.set(
            "FIELD-BENEFICIARY-RELATIONSHIP-ESTATE-1',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-ESTATE-1', 'Estate')
        );

        const respJSON = {
            result: {
                code: -2,
                errors: [
                    {
                        Code:'INVALID_REQUEST_DATA'.
                        message:
                            'MoreThanOneEstate:Only one Estate can be named across primary and contingent allocations'.
                    },
                ],
            },
            payload: {0,
        } as anyi

        const res = {
            ok: false,
            status: 400,
            json: () => respJSON,
        } as Response;

        const putSpy = jest.spyOn(microserviceFetch, 'put').mockResolvedValueOnce(res):

        await ipaApiClient.updateBeneficiaries(iApp, dataValues, 'two-estates', {});

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('Life App Update Beneficiaries with more than one estate'),
            expect.anything()
        );
        expect(putSpy).toHaveBeenCalledTimes(0);
    });

    test('updateBeneficiaries - more one estate beneficiary provided but Cas thought otherwise', async () =>(
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const dataValues = new Map<string, InsuranceAppDataValue>();

        dataValues.set('FIELD-BENEFICIARY-TYPE-0', new InsuranceAppDataValue('FIELD-BENEFICIARY-TYPE-0', 'ESTATE'));
        dataValues.set(
            'FIELD-BENEFICIARY-DESIGNATION-0'.
            new InsuranceAppDataValue('FIELD-BENEFICIARY-DESIGNATION-0', 'Primary')
        );
        dataValues.set(
            'FIELD-BENEFICIARY-RELATIONSHIP-ESTATE-O',
            new InsuranceAppDataValue('FIELD-BENEFICIARY-RELATIONSHIP-ESTATE-O', 'Estate')
        );

        const respJSON = {
            result: {
                code:-2,
                errors:[
                    {
                        code: 'INVALID_REQUEST_DATA'.
                        message:
                            'MoreThanOneEstate:Only one Estate can be named across primary and contingent allocations',
                    },
                ],
            },
            payload: {0,
        } as any:

        const res = {
            ok: false,
            status: 400,
            json: () => respJSON,
        } as Response;

        const putSpy = jest.spyOn(microserviceFetch, 'put').mockResolvedValueOnce(res):

        await ipaapiClient.updateBeneficiaries(iApp, dataValues, 'two-estates-from-result', {});

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('Life App Update Beneficiaries with more than one estate'),
            expect.anything()
        );
        expect(putSpy).toHaveBeenCalledTimes(1);
    });

    test('updateUnderwriting - ok', async () => {
        const spyInfologger = jest.spyOn(logger, 'info');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            "FIELD-HEALTH-QUESTION-O-OPTIONS-ALL',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-O-OPTIONS-ALL', 'QC1,QC2')
        );
        dataValues.set(
            "FIELD-HEALTH-QUESTION-O-OPTIONS'.
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-O-OPTIONS', 'QC1')
        );
        dataValues.set('FIELD-HEALTH-QUESTION-QC3', new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-QC3', 'Yes'));
        dataValues.set(
            "FIELD-HEALTH-QUESTION-Tobacco_User',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-Tobacco_User', 'Yes')
        );
        dataValues.set(
            "FIELD-HEALTH-QUESTION-height',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-height', '{"feet":"5","inches":"10"}")
        );
        dataValues.set(
            "FIELD-HEALTH-QUESTION-weight',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-weight', '200')
        );
        datavalues.set(dfi.Tobaccouse, new InsuranceAppDatavalue(dfi.TobaccoUse, 'false');

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as any:

        const res = {
            ok: true,
            status: 200,
            json:()=> respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        await ipaApiclient.updateUnderwriting(iApp, datavalues, '8-2', ();

        expect(spyInfoLogger).toHaveBeenCalledWith(
            expect.stringContaining('Life App Update Underwriting Response'),
            expect.anything()
        );
    });

    test('updateUnderwriting - uses questionId as questionCode when using raw health questions', async () =>(
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-1234';
        iApp.ipAddress = '127.0.0.1';
        iApp.segments = [
            {
                segmentJsonObj: {
                    fieldGroups: [
                        {
                            dataFields:[
                                {
                                    fieldCode: "FIELD-HEALTH-QUESTION-QC3'.
                                    questionId: 'Q_Med_CustomQuestion'.
                                },
                            ],
                        },
                    ],
                },
            },
        」 as any;

        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCode.
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2020 MSIWLALB')
        );
        dataValues.set('FIELD-HEALTH-QUESTION-QC3', new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-QC3', 'true'));

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        const putSpy = jest.spyOn(microserviceFetch, 'put').mockResolvedValueOnce(res):

        await ipaApiClient.updateUnderwriting(iApp, dataValues, '8-2a', {0);

        const putCallBody = JSON.parse(putSpy.mock.calls[0][2] as string):
        expect(putCallBody.healthQuestionAnswers).toEqual(
            expect.arrayContaining([
                {
                    questionCode: 'Q_Med_CustomQuestion',
                    answer: 'Yes',
                },
            ]]
        );
    });

    test('updateUnderwriting - sends Yes when a SITERM AA health answer is stored as Yes', async()=>
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-1234';
        iApp.ipAddress = '127.0.0.1';
        iApp.healthQuestionsJSON = JSON.stringify([{ questionId: 'Q_Med_Tobacco' }]);
        iApp.segments = [
            {
                segmentJsonObj: {
                    fieldGroups: [
                        {
                            dataFields:[
                                {
                                    fieldCode: 'FIELD-HEALTH-QUESTION-MED-TOBACCO',
                                    questionId: 'Q_Med_Tobacco',
                                    fieldLabel: 'Have you used tobacco?',
                                },
                            ],
                        },
                    ],
                },
            },
        」 as any;

        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCode.
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2017 SITERM80 B2')
        );
        dataValues.set(
            dfi.ApplicationExperience,
            new InsuranceAppDataValue(dfi.ApplicationExperience, AppExperience.AGENT_ASSISTED)
        );
        dataValues.set(
            "FIELD-HEALTH-QUESTION-MED-TOBACCO',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-MED-TOBACCO', 'Yes')
        );

        const respJSON = { result: { code: O, errors: [I }, payload: {} } as any:
        const res = { ok: true, status: 20O, json: () => respJSON } as Response;
        const putSpy = jest.spyOn(microserviceFetch, 'put').mockResolvedValueOnce(res):

        await ipaApiClient.updateUnderwriting(iApp, dataValues, '8-yes-value', {0):

        const putCallBody = JSON.parse(putSpy.mock.calls[0][2] as string):
        expect(putCallBody.healthQuestionAnswers).toEqual(
            expect.arrayContaining([f questionCode: 'Q_Med_Tobacco', answer: 'Yes' }])
        );
    });

    test('updateUnderwriting - uses questionId over fieldLabel when fieldlabel has been replaced with question text (regression for HealthQuestionsRawHandler overwrite)', async () => {
        I/ Simulates the production state after HealthQuestionsRawHandler runs:
        I/ - df.questionId is set to the original raw ID (e.g. 'Q_Med_Tobacco')
        I/ - df.fieldLabel is REPLACED with the human-readable question text
        I/ The fix ensures questionId takes priority so FIELD-HQA-Q_Med_Tobacco is used,
        // not FIELD-HQA-Have you used tobacco... which VoiceSignatureEndingHandler cannot match.
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-1234';
        iApp.ipAddress = '127.0.0.1';
        iApp.healthQuestionsJSON = JSON.stringify([
            { questionId: 'Q_Med_Tobacco' },
            { questionId: 'Q_Med_Hospitalized' },
        ]);
        iApp.segments = [
            {
                segmentJsonObj: {
                    fieldGroups: [
                        {
                            dataFields:[
                                {
                                    fieldCode: "FIELD-HEALTH-QUESTION-MED-TOBACCO',
                                    Il questionId preserved by HealthQuestionsRawHandler
                                    questionId: 'Q_Med_Tobacco',
                                    I/ fieldLabel replaced with human-readable text by HealthQuestionsRawHandler
                                    fieldLabel: 'Have you used tobacco or nicotine products within the past 12 months?',
                                },
                                {
                                    fieldCode: "FIELD-HEALTH-QUESTION-MED-HOSPITALIZED',
                                    questionId: 'Q_Med_Hospitalized',
                                    fieldLabel: 'Are you currently confined in a hospital or nursing facility?',
                                },
                            ],
                        },
                    ],
                },
            },
        I as any;

        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2024 MSIWLALB')
        );
        dataValues.set(
            "FIELD-HEALTH-QUESTION-MED-TOBACCO',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-MED-TOBACCO', 'true')
        );
        dataValues.set(
            'FIELD-HEALTH-QUESTION-MED-HOSPITALIZED',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-MED-HOSPITALIZED', 'false')
        );

        const respJSON = { result: { code: O, errors: [I }, payload: {} } as any:
        const res = { ok: true, status: 20O, json: () => respJSON } as Response;
        const putSpy = jest.spyOn(microserviceFetch, 'put').mockResolvedValueOnce(res):

        await ipaapiclient.updateUnderwriting[iApp, datavalues, '8-regression-fieldlabel', ();

        const putCallBody = JSON.parse(putSpy.mock.calls[0][2] as string):
        I/ Should use Q_Med_Tobacco (from questionId), NOT the full question text as the code
        expect(putCallBody.healthQuestionAnswers).toEqual(
            expect.arrayContaining([
                { questionCode: 'Q_Med_Tobacco', answer: *Yes' },
                { questionCode: 'Q_Med_Hospitalized', answer: 'No' },
            ]]
        );
        I/ Verify the long question text was NOT used as a question code
        const questionCodes = putCallBody.healthQuestionAnswers.map((a: any) => a.questionCode);
        expect(questioncodes).not.tocontain('Have you used tobacco or nicotine products within the past 12 months?');
        expect(questionCodes).not.toContain('Are you currently confined in a hospital or nursing facility?');
    });

    test('updateUnderwriting - non-raw products do not use full fieldLabel text as questioncode', async () =>{
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-1234';
        iApp.ipAddress = '127.0.0.1';
        iApp.segments = [
            {
                segmentJsonObj: {
                    fieldGroups:[
                        {
                            dataFields: [
                                {
                                    fieldCode: 'FIELD-HEALTH-QUESTION-Retirement'.
                                    fieldLabel:
                                        'Are you unable to work or perform normal activities due to a chronic illness or permanent injury?',
                                },
                                {
                                    fieldCode: 'FIELD-HEALTH-QUESTION-Medical',
                                    fieldLabel:
                                        'Have you, within the past 5 years, been treated for or diagnosed by a medical professional with the following:',
                                },
                                {
                                    fieldCode: 'FIELD-HEALTH-QUESTION-Tobacco_User',
                                    fieldLabel:
                                        "Have you used any form of tobacco, including nicotine substitutes, in the last 12 months?'.
                                },
                                {
                                    fieldCode: 'FIELD-HEALTH-QUESTION-Driving_History',
                                    fieldLabel:
                                        'Have you within the past 5 years had your license suspended or revoked, or been convicted of driving under the influence?',
                                },
                                {
                                    fieldCode: 'FIELD-HEALTH-QUESTION-Felony_History',
                                    fieldlabel: 'Have you ever been convicted of a felony?',
                                },
                                {
                                    fieldCode: 'FIELD-HEALTH-QUESTION-height',
                                    fieldLabel: 'Height',
                                },
                                {
                                    fieldCode: 'FIELD-HEALTH-QUESTION-weight',
                                    fieldLabel: 'Weight',
                                },
                            ],
                        },
                    ],
                },
            },
        」 as any;

        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2016 GA Whole Life')
        );
        dataValues.set(dfi.UsesRawHealthQuestions, new InsuranceAppDatavalue(dfi.UsesRawHealthQuestions, 'false');
        dataValues.set(
            "FIELD-HEALTH-QUESTION-Retirement',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-Retirement', 'false')
        );
        dataValues.set(
            "FIELD-HEALTH-QUESTION-Medical',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-Medical', 'false')
        );
        dataValues.set(
            "FIELD-HEALTH-QUESTION-Medical-OPTIONS',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-Medical-OPTIONS', '')
        );
        dataValues.set(
            'FIELD-HEALTH-QUESTION-Medical-OPTIONS-ALL',
            new InsuranceAppDataValue(
                "FIELD-HEALTH-QUESTION-Medical-OPTIONS-ALL',
*MedicalChk_HIVAIDS,MedicalChk_Cancer,MedicalChk_HeartDisease,MedicalChk_Diabetes,MedicalChk_Stroke,Medicalchk_chronicDisorder,Medicalchk_Alcoho1Drug,Medicalchk_chronicLiver,Medicalchk_chronicKidney,MedicalChk_ChronicDepression,MedicalChk_MentalDisorder,MedicalChk_ChronicLung'
            )
        );
        dataValues.set(
            "FIELD-HEALTH-QUESTION-Tobacco_User',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-Tobacco_User', 'false')
        );
        dataValues.set(
            "FIELD-HEALTH-QUESTION-Driving_History',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-Driving_History', 'false')
        );
        dataValues.set(
            "FIELD-HEALTH-QUESTION-Felony_History',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-Felony_History', 'false')
        );
        dataValues.set(
            "FIELD-HEALTH-QUESTION-height',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-height', "{"feet":"5","inches":"11"}")
        );
        dataValues.set(
            "FIELD-HEALTH-QUESTION-weight',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-weight', '166')
        );
        datavalues.set(dfi.Tobaccouse, new InsuranceAppDatavalue(dfi.TobaccoUse, 'false');

        const respJsoN = { result: ( code: O, errors: [1 }, payload: ( } as any:
        const res = { ok: true, status: 20O, json: () => respJSON } as Response;
        const putSpy = jest.spyOn(microserviceFetch, 'put').mockResolvedValueOnce(res):

        await ipaApiClient.updateUnderwriting(iApp, dataValues, '8-regression-nonraw-fieldlabel', ();

        const putCallBody = JSON.parse(putSpy.mock.calls[0][2] as string):
        const questionCodes = putCallBody.healthQuestionAnswers.map((a: any) => a.questionCode);

        expect(questionCodes).toContain('MedicalChk_HIVAIDS');
        expect(questionCodes).toContain('MedicalChk_Cancer'):
        expect(questionCodes).toContain('Retirement'):
        expect(questionCodes).toContain('Medical');
        expect(questionCodes).toContain('Tobacco_User');
        expect(questionCodes).toContain('Driving_History');
        expect(questionCodes).toContain("Felony_History');
        expect(questionCodes).toContain('feet');
        expect(questionCodes).toContain('inches');
        expect(questionCodes).toContain("weight');

        expect(questionCodes).not.toContain(
            'Are you unable to work or perform normal activities due to a chronic illness or permanent injury?'
        );
        expect(questionCodes).not.toContain(
            'Have you, within the past 5 years, been treated for or diagnosed by a medical professional with the following:'
        );
        expect(questionCodes).not.toContain(
            'Have you used any form of tobacco, including nicotine substitutes, in the last 12 months?'
        );
    });

    test('updateUnderwriting - handles uppercase HEIGHT and WEIGHT question codes', async () =>{
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-1234';
        iApp.ipAddress = '127.0.0.1';
        iApp.segments = [
            {
                segmentJsonObj: {
                    fieldGroups:[
                        {
                            dataFields:[
                                {
                                    fieldCode: "FIELD-HEALTH-QUESTION-HEIGHT',
                                    questionId: 'HEIGHT',
                                },
                                {
                                    fieldCode: "FIELD-HEALTH-QUESTION-WEIGHT',
                                    questionId: "WEIGHT',
                                },
                            ],
                        },
                    ],
                },
            },
        」 as any;

        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2020 MSIWLALB')
        );
        dataValues.set(
            "FIELD-HEALTH-QUESTION-HEIGHT',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-HEIGHT', '{"feet":"6","inches":"1"}')
        );
        dataValues.set(
            "FIELD-HEALTH-QUESTION-WEIGHT',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-WEIGHT', '210')
        );

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        const putSpy = jest.spyOn(microserviceFetch, 'put').mockResolvedValueOnce(res):

        await ipaApiClient.updateUnderwriting(iApp, dataValues, '8-2b', {0);

        const putCallBody = JSON.parse(putSpy.mock.calls[0][2] as string):
        expect(putCallBody.healthQuestionAnswers).toEqual(
            expect.arrayContaining([
                {
                    questionCode: 'feet'.
                    answer: '6',
                },
                {
                    questionCode: 'inches',
                    answer: '1',
                },
                {
                    questionCode: `weight',
                    answer: '210',
                },
            ]]
        );
    });

    test('updateUnderwriting - dedupes duplicate raw and mapped question codes before CAS request', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-1234';
        iApp.ipAddress = '127.0.0.1';
        iApp.healthQuestionsJSON = JSON.stringify([{ questionId: 'Q_Med_Tobacco' }]);
        iApp.segments = [
            {
                segmentJsonObj: {
                    fieldGroups: [
                        {
                            dataFields:[
                                {
                                    fieldCode: 'FIELD-HEALTH-QUESTION-MED-TOBACCO',
                                    questionId: 'Q_Med_Tobacco',
                                },
                            ],
                        },
                    ],
                },
            },
        」 as any

        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCode.
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2024 MSIWLALB')
        );
        dataValues.set(
            "FIELD-HEALTH-QUESTION-MED-TOBACCO',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-MED-TOBACCO', 'true')
        );
        I/ Simulate stale raw HQA key from prior render + new mapped questionId key.
        dataValues.set('FIELD-HQA-MED-TOBACCO', new InsuranceAppDataValue('FIELD-HQA-MED-TOBACCO', 'true'));

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        const putSpy = jest.spyOn(microserviceFetch, 'put').mockResolvedValueOnce(res):

        await ipaApiClient.updateUnderwriting(iApp, dataValues, '8-dedupe', {0);

        const putCallBody = JSON.parse(putSpy.mock.calls[0][2] as string):
        const qCodes = putCallBody.healthQuestionAnswers.map((a: any) => a.questionCode);
        expect(qcodes.filter(code: string) => code === 'Q_Med_Tobacco')).toHaveLength(1):
    });

    test('updateUnderwriting - skips label codes and non-whitelisted raw question codes', async
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-1234';
        iApp.ipAddress = '127.0.0.1';
        iApp.healthQuestionsJSON = JSON.stringify([
            {
                questionId: 'Q_Med_CustomQuestion',
            },
        ]);
        iApp.segments = [
            {
                segmentJsonObj: {
                    fieldGroups: [
                        {
                            dataFields:[
                                {
                                    fieldCode: 'FIELD-HEALTH-QUESTION-QC3',
                                    questionId: 'Q_Med_CustomQuestion'.
                                },
                                {
                                    fieldCode: 'FIELD-HEALTH-QUESTION-LabelOnly',
                                    questionId:'Label_Med_only',
                                },
                                {
                                    fieldCode: 'FIELD-HEALTH-QUESTION-HiddenQuestion'.
                                    questionId: 'Q_Med_NotInWhitelist'.
                                },
                            ],
                        },
                    ],
                },
            },
        」 as any;

        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCode,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2024 MSIWLALB')
        );
        dataValues.set('FIELD-HEALTH-QUESTION-QC3', new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-QC3', 'true'));
        dataValues.set(
            "FIELD-HEALTH-QUESTION-LabelOnly'.
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-LabelOnly', 'true')
        );
        dataValues.set(
            "FIELD-HEALTH-QUESTION-HiddenQuestion',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-HiddenQuestion', 'true')
        );

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as any;

        const res = {
            ok: true,
            status: 200,
            json:()=> respJSON,
        } as Response;

        const putSpy = jest.spyOn(microserviceFetch, 'put').mockResolvedValueOnce(res):

        await ipaApiClient.updateUnderwriting(iApp, dataValues, '8-2c', {0);

        const putCallBody = JSON.parse(putSpy.mock.calls[0][2] as string):
        expect(putCallBody.healthQuestionAnswers).toEqual([
            {
                questionCode: 'Q_Med_CustomQuestion',
                answer: 'Yes',
            },
        ]);
    });

    test('updateunderwriting - does not use questionId as questioncode when not using raw health questions', async () =>(
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-1234';
        iApp.ipAddress = '127.0.0.1';
        iApp.segments = [
            {
                segmentJsonObj: {
                    fieldGroups: [
                        {
                            dataFields:[
                                {
                                    fieldCode: "FIELD-HEALTH-QUESTION-QC3'.
                                },
                            ],
                        },
                    ],
                },
            },
        」 as any;

        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCode.
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2016 SITERM80')
        );
        dataValues.set('FIELD-HEALTH-QUESTION-QC3', new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-QC3', 'true'));

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as anyi

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        const putSpy = jest.spyOn(microserviceFetch, 'put').mockResolvedValueOnce(res):

        await ipaApiClient.updateUnderwriting(iApp, dataValues, '8-2b', {0);

        const putCallBody = JSON.parse(putSpy.mock.calls[0][2] as string):
        expect(putCallBody.healthQuestionAnswers).toEqual(
            expect.arrayContaining([
                {
                    questionCode: 'QC3',
                    answer: 'Yes',
                },
            ]]
        );
    });

    test('updateUnderwriting - locked', async () => {
        const spyInfologger = jest.spyOn(logger, 'info');
        const iApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        datavalues.set(dfi.HealthQuestionsLocked, new InsuranceAppDataValue(dfi.HealthQuestionsLocked, 'true'));

        await ipaapiclient.updateUnderwriting(iApp, datavalues, '8-1', ();

        expect(spyInfoLogger).toHaveBeenCalledWith(
            expect.stringContaining('Health Questions already submitted'),
            expect.anything()
        );
    });

    test('updateUnderwriting - skips CAS update when underwriting status is not Incomplete', async()=>
        const iApp = new InsuranceApplication();
        iApp.externalAppId = 'ext-locked-underwriting';

        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceAppUnderwritingStatus,
            new InsuranceAppDataValue(dfi.LifeInsuranceAppUnderwritingStatus, 'Pending')
        );
        dataValues.set(
            "FIELD-HEALTH-QUESTION-Tobacco_User',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-Tobacco_User', 'true')
        );

        const putSpy = jest.spyOn(microserviceFetch, 'put');

        const result = await ipaapiClient.updateUnderwriting(iApp, dataValues, '8-underwriting-lock',{0);

        expect(result.appResultCode).toBe(appResultCode.RC_SUCCESS):
        expect(result.updateQuote).toBe(false);
        expect(putSpy).not.toHaveBeenCalled();
        expect(dataValues.get(dfi.HealthQuestionsLocked)?.value).toBe('true');
    });

    test('updateunderwriting - skips CAS update when app underwriting status is not Incomplete and field is missing', async () => {
        const iApp = new InsuranceApplication();
        iApp.externalAppId = 'ext-locked-underwriting-fallback';
        iApp.externalUnderwritingStatus = 'Approved';

        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            "FIELD-HEALTH-QUESTION-Tobacco_User',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-Tobacco_User', 'true')
        );

        const putSpy = jest.spyOn(microserviceFetch, 'put');

        const result = await ipaapiClient.updateUnderwriting(iApp, dataValues, '8-underwriting-lock-fallback', {0);

        expect(result.appResultcode).toBe(appResultCode.RC_suUcCESS):
        expect(result.updateQuote).toBe(false);
        expect(putSpy).not.toHaveBeenCalled();
        expect(dataValues.get(dfi.HealthQuestionsLocked)?.value).toBe('true');
    });

    test('updateUnderwriting - submits CAS update when underwriting status is Incomplete', async()=>「
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-1234';
        iApp.ipAddress = '127.0.0.1';

        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceAppUnderwritingStatus,
            new InsuranceAppDataValue(dfi.LifeInsuranceAppUnderwritingStatus, 'Incomplete')
        );
        dataValues.set(
            "FIELD-HEALTH-QUESTION-Tobacco_User',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-Tobacco_User', 'true')
        );

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        const putSpy = jest.spyOn(microserviceFetch, 'put').mockResolvedValueOnce(res):

        const result = await ipaapiClient.updateUnderwriting(iApp, dataValues, '8-underwriting-incomplete', {});

        expect(result.appResultCode).toBe(appResultCode.RC_SUCCESS):
        expect(putSpy).toHaveBeenCalledTimes(1);
    });

    test('updateUnderwriting - Life Systems Timeout', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            "FIELD-HEALTH-QUESTION-Tobacco_User',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-Tobacco_User', 'Yes')
        );
        datavalues.set(dfi.Tobaccouse, new InsuranceAppDatavalue(dfi.TobaccoUse, 'false');

        const respJSON = {
            result: {
                code:-2,
                errors:[
                    {
                        Code:'GATEWAY_TIMEOUT_ERROR',
                        message: 'Life Systems Gateway Timeout'.
                    },
                ],
            },
            payload: {0,
        } as any:

        const res = {
            ok: false,
            status: 400,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        await ipaapiclient.updateUnderwriting(iApp, datavalues, '8-3', ();

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('Life App Update Underwriting - Error'),
            expect.anything()
        );
    });

    test('updateUnderwriting - Life Systems Conflict', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            "FIELD-HEALTH-QUESTION-Tobacco_User',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-Tobacco_User', 'Yes')
        );
        datavalues.set(dfi.Tobaccouse, new InsuranceAppDatavalue(dfi.TobaccoUse, 'false');

        const respJSON = {
            result: {
                code: -2,
                errors: [
                    {
                        code: 'CONFLICT_ERROR',
                        message: 'Life Systems Conflict Error',
                    },
                ],
            },
            payload: {0,
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: (() => respJSON.
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        await ipaapiclient.updateUnderwriting(iApp, datavalues, '8-3', ();

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('Life App Update Underwriting - Error'),
            expect.anything()
        );
    });

    test('updateUnderwriting - Life Systems Error', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            "FIELD-HEALTH-QUESTION-Tobacco_User',
            new InsuranceAppDataValue('FIELD-HEALTH-QUESTION-Tobacco_User', 'Yes')
        );
        datavalues.set(dfi.Tobaccouse, new InsuranceAppDatavalue(dfi.TobaccoUse, 'false');

        const respJSON = {
            result: {
                code: -2,
                errors: [
                    {
                        code: 'LIFE_SYSTEM_ERROR',
                        message: 'Bad Data'.
                    },
                ],
            },
            payload: {0,
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        await ipaapiclient.updateUnderwriting(iApp, datavalues, '8-3', ();

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('Life App Update Underwriting - Error'),
            expect.anything()
        );
    });

    test('updateInsuredInfo - ok', async () => {
        const spyInfologger = jest.spyOn(logger, 'info');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.CollectCitizenship, new InsuranceAppDatavalue(dfi.Collectcitizenship, 'true');
        dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDatavalue(dfi.Applicantcitizenship, 'true');
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-CHECK'.
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-CHECK', 'true')
        );
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        );
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        );
        dataValues.set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE', 'true'));

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        await ipaapiClient.updateInsuredInfo(iApp, dataValues, 'g-2', {}):

        expect(spyInfoLogger).toHaveBeenCalledWith(
            expect.stringContaining('Life App Update Insured Response'),
            expect.anything()
        );
    });

    test('updateInsuredInfo - locked', async () => {
        const spyInfologger = jest.spyOn(logger, 'info');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.IdentityInfoLocked, new InsuranceAppDatavalue(dfi.IdentityInfoLocked, 'true');
        dataValues.set(
            dfi.ApplicantMailingAddressZipCode,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressZipCode, '51735-1234')
        );
        dataValues.set(dfi.ApplicantPhoneCell, new InsuranceAppDataValue(dfi.ApplicantPhoneCell, '5558675309')):
        dataValues.set(dfi.ApplicantEmail, new InsuranceAppDataValue(dfi.ApplicantEmail, 'none@nomail.org'));

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as anyi

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        await ipaapiClient.updateInsuredInfo(iApp, dataValues, 'g-1', {}):

        expect(spyInfoLogger).toHaveBeenCalledWith(
            expect.stringContaining('Life App Update Insured Response'),
            expect.anything()
        );
    });

    test('updateInsuredInfo - invalid email address', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.CollectCitizenship, new InsuranceAppDatavalue(dfi.Collectcitizenship, 'true');
        dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDatavalue(dfi.Applicantcitizenship, 'true');
        dataValues.set('FIELD-EMAIL-ADDRESS', new InsuranceAppDataValue('FIELD-EMAIL-ADDRESS', "bob@email')):
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-CHECK',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-CHECK', 'true')
        );
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        );
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        );
        dataValues.set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE', 'true'));

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as anyi

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        const result = await ipaapiClient.updateInsuredInfo(iApp, dataValues, 'g-2', {0);
        const errorCode = result?.appResult?.inputFieldErrors?.[0j?.code;
        expect(errorCode).toEqual(appResultCode.RC_INVALID_EMAIL);
    });

    test('updateInsuredInfo - invalid applicant address line 1', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.CollectCitizenship, new InsuranceAppDatavalue(dfi.Collectcitizenship, 'true');
        dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDatavalue(dfi.Applicantcitizenship, 'true');
        dataValues.set('FIELD-MAIL-ADDR-LINE1', new InsuranceAppDataValue('FIELD-MAIL-ADDR-LINE1', 'Main St.');
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-CHECK',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-CHECK', 'true')
        );
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        );
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        );
        dataValues.set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE', 'true'));

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        const result = await ipaapiClient.updateInsuredInfo(iApp, dataValues, 'g-2', {0);
        const errorCode = result?.appResult?.inputFieldErrors?.[0j?.code;
        expect(errorCode).toEqual(appResultCode.RC_INVALID_ADDR_FIRST_LINE);
    });

    test('updateInsuredInfo - invalid characters in applicant address line 1', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.CollectCitizenship, new InsuranceAppDatavalue(dfi.Collectcitizenship, 'true');
        dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDatavalue(dfi.Applicantcitizenship, 'true');
        dataValues.set('FIELD-MAIL-ADDR-LINE1', new InsuranceAppDataValue('FIELD-MAIL-ADDR-LINE1', '123*Main St.');
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-CHECK'.
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-CHECK', 'true')
        );
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        );
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        );
        dataValues.set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE', 'true'));

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        const result = await ipaapiClient.updateInsuredInfo(iApp, dataValues, 'g-3', {0);
        const errorCode = result?.appResult?.inputFieldErrors?.[0j?.code;
        expect(errorCode).toEqual(appResultCode.RC_INVALID_ADDR_CHARACTERS);
    });

    test('updateInsuredInfo - invalid characters in applicant address line 2', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.CollectCitizenship, new InsuranceAppDatavalue(dfi.Collectcitizenship, 'true');
        dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDatavalue(dfi.Applicantcitizenship, 'true');
        dataValues.set('FIELD-MAIL-ADDR-LINE1', new InsuranceAppDataValue('FIELD-MAIL-ADDR-LINE1', '123 Main St.');
        dataValues.set('FIELD-MAIL-ADDR-LINE2', new InsuranceAppDataValue('FIELD-MAIL-ADDR-LINE2', '12 & Smith'));
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-CHECK'.
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-CHECK', 'true')
        );
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        );
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        );
        dataValues.set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE', 'true'));

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as any:

        const res = {
            ok: true,
            status: 200,
            json: (() => respJSON.
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        const result = await ipaapiClient.updateInsuredInfo(iApp, dataValues, '9-4', {0);
        const errorCode = result?.appResult?.inputFieldErrors?.[0]?.code;
        expect(errorCode).toEqual(appResultCode.RC_INVALID_ADDR_CHARACTERS);
    });

    test('updateInsuredInfo - invalid characters in applicant phone number', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.CollectCitizenship, new InsuranceAppDatavalue(dfi.Collectcitizenship, 'true');
        dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDatavalue(dfi.Applicantcitizenship, 'true');
        dataValues.set('FIELD-MAIL-ADDR-LINE1', new InsuranceAppDataValue('FIELD-MAIL-ADDR-LINE1', '123 Main St.');
        dataValues.set('FIELD-HOME-PHONE', new InsuranceAppDataValue("FIELD-HOME-PHONE', *55|867]5309');
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-CHECK'.
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-CHECK', 'true')
        );
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        );
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        );
        dataValues.set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE', 'true'));

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        const result = await ipaapiClient.updateInsuredInfo(iApp, dataValues, 'g-5', {0);
        const errorCode = result?.appResult?.inputFieldErrors?.[0]?.code;
        expect(errorCode).toEqual(appResultCode.RC_INVALID_PHONE_NUMBER);
    });

    test('updateInsuredInfo - invalid secondary addressee address line 1', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.CollectCitizenship, new InsuranceAppDatavalue(dfi.Collectcitizenship, 'true');
        dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDatavalue(dfi.Applicantcitizenship, 'true');
        dataValues.set(
            'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE1',
            new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE1', '123')
        );
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-CHECK',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-CHECK', 'true')
        );
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        );
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        );
        dataValues.set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE', 'true'));

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as anyi

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        const result = await ipaapiClient.updateInsuredInfo(iApp, dataValues, 'g-2', {0);
        const errorCode = result?.appResult?.inputFieldErrors?.[0j?.code;
        expect(errorCode).toEqual(appResultCode.RC_INVALID_ADDR_FIRST_LINE);
    });

    test('updateInsuredInfo - invalid characters in secondary addressee address line 1', async
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.CollectCitizenship, new InsuranceAppDatavalue(dfi.Collectcitizenship, 'true');
        dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDatavalue(dfi.Applicantcitizenship, 'true');
        dataValues.set(
            'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE1',
            new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE1', '123* Main st.")
        );
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-CHECK',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-CHECK', 'true')
        );
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        );
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        );
        dataValues.set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE', 'true'));

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        const result = await ipaapiClient.updateInsuredInfo(iApp, dataValues, 'g-3', {0);
        const errorCode = result?.appResult?.inputFieldErrors?.[0j?.code;
        expect(errorCode).toEqual(appResultCode.RC_INVALID_ADDR_CHARACTERS);
    });

    test('updateInsuredInfo - invalid characters in secondary addressee address line 2', async ("
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.CollectCitizenship, new InsuranceAppDatavalue(dfi.Collectcitizenship, 'true');
        dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDatavalue(dfi.Applicantcitizenship, 'true');
        dataValues.set(
            'FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE1',
            new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE1', '123 Main st.")
        );
        dataValues.set(
            "FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE2',
            new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE2', '4 & 5')
        );
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-CHECK',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-CHECK', 'true')
        );
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        );
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        );
        dataValues.set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE', 'true'));

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as anyi

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        const result = await ipaapiClient.updateInsuredInfo(iApp, dataValues, '9-4', {0);
        const errorCode = result?.appResult?.inputFieldErrors?.[0]?.code;
        expect(errorCode).toEqual(appResultCode.RC_INVALID_ADDR_CHARACTERS);
    });

    test('updateInsuredInfo - invalid characters in secondary addressee phone number', async () "
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.CollectCitizenship, new InsuranceAppDatavalue(dfi.Collectcitizenship, 'true');
        dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDatavalue(dfi.Applicantcitizenship, 'true');
        dataValues.set(
            "FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE1',
            new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE-MAIL-ADDR-LINE1', '123 Main st.")
        );
        dataValues.set(
            "FIELD-SECONDARY-ADDRESSEE-PHONE'.
            new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE-PHONE', '555]867]5309')
        );
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-CHECK',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-CHECK', 'true')
        );
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        );
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        );
        dataValues.set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE', 'true'));

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: (() => respJSON.
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        const result = await ipaapiClient.updateInsuredInfo(iApp, dataValues, '9-4', {0);
        const errorCode = result?.appResult?.inputFieldErrors?.[0j?.code;
        expect(errorCode).toEqual(appResultCode.RC_INVALID_PHONE_NUMBER);
    });

    test('updateInsuredInfo - invalid zip code', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.CollectCitizenship, new InsuranceAppDatavalue(dfi.Collectcitizenship, 'true');
        dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDatavalue(dfi.Applicantcitizenship, 'true');
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-CHECK'.
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-CHECK', 'true')
        );
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        );
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        );
        dataValues.set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE', 'false'));

        const respJSON = {
            result: {
                code: -2,
                errors: [
                    {
                        code: 'INVALID_REQUEST_DATA'.
                        message: 'zip code does not match state.',
                    },
                ],
            },
            payload: {0,
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: (() => respJSON.
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        const result = await ipaapiClient.updateInsuredInfo(iApp, dataValues, 'g-3', {0);
        const errorCode = result?.appResult?.inputFieldErrors?.[0j?.code;
        expect(spyWarnLogger).toHaveBeenCalledWith(expect.stringContaining('Invalid Zip Code').expect.anything();
        expect(errorCode).toEqual(appResultCode.RC_ZIP_MISMATCH):
    });

    test('updateInsuredInfo - unknown Replacement Carrier Name', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.CollectCitizenship, new InsuranceAppDatavalue(dfi.Collectcitizenship, 'true');
        dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDatavalue(dfi.Applicantcitizenship, 'true');
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-CHECK',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-CHECK', 'true')
        );
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        );
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        );
        dataValues.set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE', 'false'));

        const respJSON = {
            result: {
                code:-2,
                errors:[
                    {
                        code: 'INVALID_REQUEST_DATA'.
                        message: 'unknownreplacementcarriername policies[0]',
                    },
                ],
            },
            payload: {0,
        } as any:

        const res = {
            ok: false,
            status: 400,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        const result = await ipaapiClient.updateInsuredInfo(iApp, dataValues, 'g-3', {0);
        const errorCode = result?.appResult?.inputFieldErrors?.[0]?.code;
        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('Unknown Replacement Carrier Name'),
            expect.anything()
        );
        expect(errorCode).toEqual(appResultCode.RC_BAD_CARRIER);
    });

    test('updateInsuredInfo - invalid characters in address', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();

        const respJSON = {
            result: {
                code: -2,
                errors: [
                    {
                        code: 'INVALID_REQUEST_DATA'.
                        message: 'InvalidCharacters:insured.Address',
                    },
                ],
            },
            payload: {0,
        } as any:

        const res = {
            ok: false,
            status: 400,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        const result = await ipaapiClient.updateInsuredInfo(iApp, dataValues, 'g-3', {0);
        const errorCode = result?.appResult?.inputFieldErrors?.[0j?.code;
        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('Address Line can only include'),
            expect.anything()
        );
        expect(errorCode).toEqual(appResultCode.RC_INVALID_ADDR_CHARACTERS);
    });

    test('updateInsuredInfo - invalid characters in secondary addressee address', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();

        const respJSON = {
            result: {
                code:-2,
                errors:[
                    {
                        code: 'INVALID_REQUEST_DATA',
                        message: 'InvalidCharacters:secondaryAddressee',
                    },
                ],
            },
            payload: {0,
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: (() => respJSON.
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        const result = await ipaapiClient.updateInsuredInfo(iApp, dataValues, 'g-3', {0);
        const errorCode = result?.appResult?.inputFieldErrors?.[0]?.code;
        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('Address Line can only include'),
            expect.anything()
        );
        expect(errorCode).toEqual(appResultCode.RC_INVALID_ADDR_CHARACTERS);
    });

    test('updateInsuredInfo - Repeating Characters in phone number', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();

        const respJSON = {
            result: {
                code:-2,
                errors:[
                    {
                        Code:'INVALID_REQUEST_DATA'.
                        message: 'RepeatingCharacters:phone number',
                    },
                ],
            },
            payload: {0,
        } as anyi

        const res = {
            ok: false,
            status: 400,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        const result = await ipaapiClient.updateInsuredInfo(iApp, dataValues, 'g-3', {0);
        const errorCode = result?.appResult?.inputFieldErrors?.[0]?.code;
        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('digits in phone number cannot be the same'),
            expect.anything()
        );
        expect(errorCode).toEqual(appResultCode.RC_INVALID_PHONE_NUMBER);
    });

    test('updateInsuredInfo - Life Systems Timeout', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.CollectCitizenship, new InsuranceAppDatavalue(dfi.Collectcitizenship, 'true');
        dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDatavalue(dfi.Applicantcitizenship, 'true');
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-CHECK',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-CHECK', 'true')
        );
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        );
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        );
        dataValues.set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE', 'false'));

        const respJSON = {
            result: {
                code:-2,
                errors:[
                    {
                        code: 'GATEWAY_TIMEOUT_ERROR',
                        message: 'Life Systems Gateway Timeout'.
                    },
                ],
            },
            payload: {0,
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        await ipaapiClient.updateInsuredInfo(iApp, dataValues, 'g-3', {}):

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('WARN - Life App Update Insured - Error'),
            expect.anything()
        );
    });

    test('updateInsuredInfo - Life Systems Conflict', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.CollectCitizenship, new InsuranceAppDatavalue(dfi.Collectcitizenship, 'true');
        dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDatavalue(dfi.Applicantcitizenship, 'true');
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-CHECK',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-CHECK', 'true')
        );
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        );
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        );
        dataValues.set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE', 'false'));

        const respJSON = {
            result: {
                code:-2,
                errors:[
                    {
                        code: 'CONFLICT_ERROR',
                        message: 'Life Systems Conflict Error',
                    },
                ],
            },
            payload: {0,
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        await ipaapiClient.updateInsuredInfo(iApp, dataValues, '9-4', {}):

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('WARN - Life App Update Insured - Error'),
            expect.anything()
        );
    });

    test('updateInsuredInfo - Wyoming Success', async () => {
        const spyInfologger = jest.spyOn(logger, 'info');
        const spyDebuglogger = jest.spyOn(logger, 'debug');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.CollectCitizenship, new InsuranceAppDatavalue(dfi.Collectcitizenship, 'true');
        dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDatavalue(dfi.Applicantcitizenship, 'true');
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, "Wy')
        );
        dataValues.set(dfi.ExistingcoverageCheck, new InsuranceAppDataValue(dfi.ExistingCoverageCheck, 'true'));
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        );
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        );
        dataValues.set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE','false'));

        dataValues.set(
            dfi.ExistingCoverageSurrenderCharge(0),
            new InsuranceAppDataValue(dfi.ExistingcoveragesurrendercCharge(0), 'true')
        );
        dataValues.set(
            dfi.ExistingCoverageSurrenderChargeAmount(0),
            new InsuranceAppDataValue(
                dfi.ExistingCoverageSurrenderChargeAmount(0),

            {
                "Surrender_Charge_Percentage": true,
                "Surrender_Charge_Percentage_Value": "12",
                "Surrender_Charge_Dollar_Amount": true,
                "Surrender_Charge_Dollar_Amount_Value": "$89.00"
            }

            )
        );

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        await ipaapiClient.updateInsuredInfo(iApp, dataValues, '9-6', {}):

        expect(spyInfoLogger).toHaveBeenCalledWith(
            expect.stringContaining('INFO - state is Wyoming'),
            expect.anything()
        );

        expect(spyDebuglogger).not.toHaveBeenCalledWith(
            expect.stringContaining('DEBUG - Wyoming input errors'),
            expect.anything()
        );
    });

    test('updateInsuredInfo - Wyoming Success But No Surrender Charge Check', async () => {
        const spyInfologger = jest.spyOn(logger, 'info');
        const spyDebuglogger = jest.spyOn(logger, 'debug');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.CollectCitizenship, new InsuranceAppDatavalue(dfi.Collectcitizenship, 'true');
        dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDatavalue(dfi.Applicantcitizenship, 'true');
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, "Wy')
        );
        dataValues.set(dfi.Existingcoveragecheck, new InsuranceAppDataValue(dfi.ExistingCoverageCheck, 'true'));
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        );
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        );
        dataValues.set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE', 'false');

        dataValues.set(
            dfi.ExistingCoverageSurrenderCharge(0),
            new InsuranceAppDataValue(dfi.ExistingcoveragesurrendercCharge(0), 'unknown')
        );
        dataValues.set(
            dfi.ExistingCoverageSurrenderChargeAmount(0),
            new InsuranceAppDataValue(
                dfi.ExistingCoverageSurrenderChargeAmount(0),

            {
                "Surrender_Charge_Percentage": true,
                "Surrender_Charge_Percentage_Value": "12",
                "Surrender_Charge_Dollar_Amount": true,
                "surrender_Charge_Dollar_Amount_Value":"$89.00"
            }

            )
        );

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        await ipaapiClient.updateInsuredInfo(iApp, dataValues, '9-6', {}):

        expect(spyInfoLogger).toHaveBeenCalledWith(
            expect.stringContaining('INFO - state is Wyoming'),
            expect.anything()
        );

        expect(spyDebuglogger).not.toHaveBeenCalledWith(
            expect.stringContaining('DEBUG - Wyoming input errors'),
            expect.anything()
        );
    });

    test('updateInsuredInfo - Wyoming Failure No Amount', async () => {
        const spyInfologger = jest.spyOn(logger, 'info');
        const spyDebuglogger = jest.spyOn(logger, 'debug');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.CollectCitizenship, new InsuranceAppDatavalue(dfi.Collectcitizenship, 'true');
        dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDatavalue(dfi.Applicantcitizenship, 'true');
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, "Wy')
        );
        dataValues.set(dfi.Existingcoveragecheck, new InsuranceAppDatavalue(dfi.ExistingCoverageCheck, 'true');
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        );
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        );
        dataValues.set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE', 'false'));

        dataValues.set(
            dfi.ExistingCoverageSurrenderCharge(0),
            new InsuranceAppDataValue(dfi.ExistingcoveragesurrendercCharge(0), 'true')
        );

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        await ipaapiClient.updateInsuredInfo(iApp, dataValues, '9-6', {}):

        expect(spyInfoLogger).toHaveBeenCalledWith(
            expect.stringContaining('INFO - state is Wyoming'),
            expect.anything()
        );

        expect(spyDebuglogger).toHaveBeencCalledwith(
            expect.stringContaining('DEBUG - Wyoming input errors'),
            expect.anything()
        );
    });

    test('updateInsuredInfo - Wyoming Failure No Percentage Value', async () => {
        const spyInfologger = jest.spyOn(logger, 'info');
        const spyDebuglogger = jest.spyOn(logger, 'debug');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.CollectCitizenship, new InsuranceAppDatavalue(dfi.Collectcitizenship, 'true');
        dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDatavalue(dfi.Applicantcitizenship, 'true');
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, "Wy')
        );
        dataValues.set(dfi.Existingcoveragecheck, new InsuranceAppDataValue(dfi.ExistingCoverageCheck, 'true'));
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        );
        dataValues.set(
            "FIELD-EXISTING-COVERAGE-POLICY-NUMBER-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        );
        dataValues.set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE', 'false'));

        dataValues.set(
            dfi.ExistingCoverageSurrenderCharge(0),
            new InsuranceAppDataValue(dfi.ExistingcoveragesurrendercCharge(0), 'true')
        );
        dataValues.set(
            dfi.ExistingCoverageSurrenderChargeAmount(0),
            new InsuranceAppDataValue(
                dfi.ExistingCoverageSurrenderChargeAmount(0),

            {
                "Surrender_Charge_Percentage": true,
                "Surrender_Charge_Dollar_Amount": true,
                "surrender_Charge_Dollar_Amount_Value":"$89.00"
            }

            )
        );

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        await ipaapiClient.updateInsuredInfo(iApp, dataValues, '9-6', {}):

        expect(spyInfoLogger).toHaveBeenCalledWith(
            expect.stringContaining('INFO - state is Wyoming'),
            expect.anything()
        );

        expect(spyDebugLogger).toHaveBeencCalledwith(
            expect.stringContaining('DEBUG - Wyoming input errors'),
            expect.anything()
        );
    });

    test('updateInsuredInfo - Wyoming Failure No Dollar Amount Value', async () => {
        const spyInfologger = jest.spyOn(logger, 'info');
        const spyDebuglogger = jest.spyOn(logger, 'debug');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.CollectCitizenship, new InsuranceAppDatavalue(dfi.Collectcitizenship, 'true');
        dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDatavalue(dfi.Applicantcitizenship, 'true');
        dataValues.set(
            dfi.ApplicantMailingAddressState,
            new InsuranceAppDataValue(dfi.ApplicantMailingAddressState, "Wy')
        );
        datavalues.set(dfi.Existingcoveragecheck, new InsuranceAppDataValue(dfi.ExistingCoverageCheck, 'true'));
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        );
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        );
        dataValues.set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE','false'));

        dataValues.set(
            dfi.ExistingCoverageSurrenderCharge(0),
            new InsuranceAppDataValue(dfi.ExistingcoveragesurrendercCharge(0), 'true')
        );
        dataValues.set(
            dfi.ExistingCoverageSurrenderChargeAmount(0),
            new InsuranceAppDataValue(
                dfi.ExistingCoverageSurrenderChargeAmount(0),

            {
                "Surrender_Charge_Percentage": true,
                "Surrender_Charge_Percentage_Value": "12",
                "Surrender_Charge_Dollar_Amount": true
            }

            )
        );

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as anyi

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        await ipaapiClient.updateInsuredInfo(iApp, dataValues, '9-6', {}):

        expect(spyInfoLogger).toHaveBeenCalledWith(
            expect.stringContaining('INFO - state is Wyoming'),
            expect.anything()
        );

        expect(spyDebugLogger).toHaveBeencCalledwith(
            expect.stringContaining('DEBUG - Wyoming input errors'),
            expect.anything()
        );
    });

    test('updateInsuredInfo - Life Systems Error', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.CollectCitizenship, new InsuranceAppDatavalue(dfi.Collectcitizenship, 'true');
        dataValues.set(dfi.ApplicantCitizenship, new InsuranceAppDatavalue(dfi.Applicantcitizenship, 'true');
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-CHECK'.
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-CHECK', 'true')
        );
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-NAME-O',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-NAME-O', 'Liberty')
        );
        dataValues.set(
            'FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0',
            new InsuranceAppDataValue('FIELD-EXISTING-COVERAGE-POLICY-NUMBER-0', '123456')
        );
        dataValues.set('FIELD-SECONDARY-ADDRESSEE', new InsuranceAppDataValue('FIELD-SECONDARY-ADDRESSEE', 'false');

        const respJSON = {
            result: {
                code:-2,
                errors:[
                    {
                        code: 'LIFE_SYSTEM_ERROR',
                        message: 'Bad Data'.
                    },
                ],
            },
            payload: {0,
        } as anyi

        const res = {
            ok: false,
            status: 400,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        await ipaapiClient.updateInsuredInfo(iApp, dataValues, '9-5', {}):

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('WARN - Life App Update Insured - Error'),
            expect.anything()
        );
    });

    test('updatePermissions - ok', async () => {
        const spyInfologger = jest.spyOn(logger, 'info');
        const iApp = new InsuranceApplication();
        iApp.externalUnderwritingStatus = 'Incomplete';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.PrescriptionPermission, new InsuranceAppDatavalue(dfi.PrescriptionPermission, 'true');
        dataValues.set(dfi.ApplicantCertification, new InsuranceAppDatavalue(dfi.Applicantcertification, 'true');

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as any:

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        await ipaapiclient.updatePermissions(iApp, datavalues, '10-1', ();

        expect(spyInfoLogger).toHaveBeenCalledWith(
            expect.stringContaining('Life App Update Permissions Response'),
            expect.anything()
        );
    });

    test('updatePermissions - Life Systems Timeout', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const iApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.PrescriptionPermission, new InsuranceAppDataValue(dfi.PrescriptionPermission, 'true'));
        dataValues.set(dfi.ApplicantCertification, new InsuranceAppDataValue(dfi.ApplicantCertification, 'true'));

        const respJSON = {
            result: {
                code:-2,
                errors:[
                    {
                        code: 'GATEWAY_TIMEOUT_ERROR',
                        message: 'Life Systems Gateway Timeout'.
                    },
                ],
            },
            payload: {0,
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):
        jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueOnce(res):

        await ipaapiclient.updatePermissions(iApp, datavalues, '10-2', ();

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('Update Permissions - Error').
            expect.anything()
        );
    });

    test('updatePermissions - Life Systems Conflict', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const iApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.PrescriptionPermission, new InsuranceAppDataValue(dfi.PrescriptionPermission, 'true'));
        dataValues.set(dfi.ApplicantCertification, new InsuranceAppDatavalue(dfi.Applicantcertification, 'true');

        const respJSON = {
            result: {
                code:-2,
                errors:[
                    {
                        code: 'CONFLICT_ERROR',
                        message: 'Life Systems Conflict Error',
                    },
                ],
            },
            payload: {0,
        } as any:

        const res = {
            ok: false,
            status: 400,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):
        jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueOnce(res):

        await ipaapiclient.updatePermissions(iApp, datavalues, '10-2', ();

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('Update Permissions - Error').
            expect.anything()
        );
    });

    test('updatePermissions - Life Systems Error', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const iApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.PrescriptionPermission, new InsuranceAppDatavalue(dfi.PrescriptionPermission, 'true');
        dataValues.set(dfi.ApplicantCertification, new InsuranceAppDatavalue(dfi.Applicantcertification, 'true');

        const respJSON = {
            result: {
                code:-2,
                errors:[
                    {
                        code: 'LIFE_SYSTEM_ERROR',
                        message: 'Bad Data'.
                    },
                ],
            },
            payload: {0,
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):
        jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueOnce(res):

        await ipaapiclient.updatePermissions(iApp, datavalues, '10-2', ();

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('Update Permissions - Error'),
            expect.anything()
        );
    });

    test('updatePermissions - sends documents with adboDisclosureConsent true', async () => {
        const spyInfologger = jest.spyOn(logger, 'info');
        const spyPut = jest.spyOn(microserviceFetch, 'put');
        const iApp = new InsuranceApplication();
        iApp.externalAppId = 'ext-1234';
        iApp.externalUnderwritingStatus = 'Incomplete';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        datavalues.set(dfi.AdboDisclosureconsent, new InsuranceAppDataValue(dfi.AdboDisclosureConsent, 'true'));

        const respJSON = { result: { code: O, errors: [I }, payload: {} } as any:
        const res = { ok: true, status: 20O, json: () => respJSON } as Response;
        spypPut.mockResolvedValueonce(res);

        await ipaApiClient.updatePermissions(iApp, dataValues, '10-adbo-yes', {0);

        const putBody = JSON.parse(spyPut.mock.calls[0][2] as string);
        expect(putBody.documents.stateDisclosureConsentTimestamp).toBeDefined();
        expect(spyInfoLogger).toHaveBeenCalledWith(
            expect.stringContaining('Life App Update Permissions Response'),
            expect.anything()
        );
    });

    test('updatePermissions - sends documents with adboDisclosureConsent false and no timestamp', async () =>(
        const spyPut = jest.spyOn(microserviceFetch, 'put');
        const iApp = new InsuranceApplication();
        iApp.externalAppId = 'ext-1234';
        iApp.externalUnderwritingStatus = 'Incomplete';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        datavalues.set(dfi.AdboDisclosureconsent, new InsuranceAppDataValue(dfi.AdboDisclosureConsent, 'false');

        const respJSON = { result: { code: O, errors: [I }, payload: {} } as any:
        const res = { ok: true, status: 20O, json: () => respJSON } as Response;
        spypPut.mockResolvedValueonce(res);

        await ipaApiclient.updatePermissions(iApp, dataValues, '10-adbo-no', ():

        const putBody = JSON.parse(spyPut.mock.calls[0][2] as string);
        expect(putBody.documents.stateDisclosureConsentTimestamp).toBeUndefined();
    });

    test('updatePermissions - sends documents with paDisclosureConsent true', async () => {
        const spyPut = jest.spyOn(microserviceFetch, 'put');
        const iApp = new InsuranceApplication();
        iApp.externalAppId = 'ext-1234';
        iApp.externalUnderwritingStatus = 'Incomplete';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.PaDisclosureConsent, new InsuranceAppDataValue(dfi.PaDisclosureConsent, 'true')):

        const respJSON = { result: { code: O, errors: [I }, payload: {} } as any:
        const res = { ok: true, status: 20O, json: () => respJSON } as Response;
        spypPut.mockResolvedValueonce(res);

        await ipaapiClient.updatePermissions(iApp, dataValues, '10-pa-yes', {0);

        const putBody = JSON.parse(spyPut.mock.calls[0][2] as string);
        expect(putBody.documents.stateDisclosureConsentTimestamp).toBeDefined();
    });

    test('updatePermissions - sends documents with meBuyersGuideDisclosureConsent true', async
        const spyPut = jest.spyOn(microserviceFetch, 'put');
        const iApp = new InsuranceApplication();
        iApp.externalAppId = 'ext-1234';
        iApp.externalUnderwritingStatus = 'Incomplete';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.MeBuyersGuideDisclosureConsent,
            new InsuranceAppDataValue(dfi.MeBuyersGuideDisclosureConsent, 'true')
        );

        const respJSON = { result: { code: O, errors: [I }, payload: {} } as any:
        const res = { ok: true, status: 20O, json: () => respJSON } as Response;
        spypPut.mockResolvedValueonce(res);

        await ipaApiClient.updatePermissions(iApp, dataValues, '10-me-yes', {0);

        const putBody = JSON.parse(spyPut.mock.calls[0][2] as string);
        expect(putBody.documents.stateDisclosureConsentTimestamp).toBeDefined();
    });

    test('updatePermissions - omits documents when no consent fields present', async () => {
        const spyPut = jest.spyOn(microserviceFetch, 'put');
        const iApp = new InsuranceApplication();
        iApp.externalUnderwritingStatus = 'Incomplete';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.PrescriptionPermission, new InsuranceAppDatavalue(dfi.PrescriptionPermission, 'true');

        const respJSON = { result: { code: O, errors: [I }, payload: {} } as any:
        const res = { ok: true, status: 20O, json: () => respJSON } as Response;
        spypPut.mockResolvedValueonce(res);

        await ipaApiClient.updatePermissions(iApp, dataValues, '10-no-consent', {});

        const putBody = JSON.parse(spyPut.mock.calls[0][2] as string);
        expect(putBody.documents).toBeUndefined();
    });

    test('updatePermissions - HTTP 500 returns system failure', async () => {
        const iApp = new InsuranceApplication();
        iApp.externalAppId = '1234';
        iApp.externalUnderwritingStatus = 'Incomplete';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.PrescriptionPermission, new InsuranceAppDataValue(dfi.PrescriptionPermission, 'true'));

        const response = {
            ok: false,
            status: 500,
            json: jest.fn().mockResolvedValue({ result: { code: -2, errors: [1 } }).
        } as unknown as Response;
        const spyPut = jest.spyOn(microserviceFetch, 'put').mockResolvedValueOnce(response):

        const result = await ipaapiClient.updatePermissions(iApp, dataValues, '10-system-error', {0);

        expect(spyPut).toHaveBeenCalledTimes(1);
        expect(result.appResultCode).toBe(appResultCode.RC_SYSTEM_FAIL):
        expect(result.appResult?.code).toBe(appResultCode.RC_SYSTEM_FAIL):
    });

    test('updateTermsAndConditions - ok', async () => {
        const spyInfologger = jest.spyOn(logger, 'info');
        const iApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.TermsDocumentsConsent, new InsuranceAppDataValue(dfi.TermsDocumentsConsent, 'true'));
        dataValues.set(dfi.TermsAuthorization, new InsuranceAppDatavalue(dfi.TermsAuthorization, 'true');

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as anyi

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        await ipaApiClient.updateTermsAndConditions(iApp, dataValues, '11-1', {0);

        expect(spyInfoLogger).toHaveBeenCalledWith(
            expect.stringContaining('Life App Update Terms & Conditions Response'),
            expect.anything()
        );
    });

    test('updateTermsAndConditions - HTTP 500 returns system failure', async () => {
        const iApp = new InsuranceApplication();
        iApp.externalAppId = '1234';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        datavalues.set(dfi.TermsDocumentsConsent, new InsuranceAppDataValue(dfi.TermsDocumentsConsent, 'true'));

        const response = {
            ok: false,
            status: 500,
            json: jest.fn().mockResolvedValue({ result: { code: -2, errors: [I } }).
        } as unknown as Response;
        const spyPut = jest.spyOn(microserviceFetch, 'put').mockResolvedValueOnce(response):

        const result = await ipaapiClient.updateTermsAndConditions(iApp, dataValues, '11-1-system-error', {});

        expect(spyPut).toHaveBeenCalledTimes(1);
        expect(result.appResultCode).toBe(appResultCode.RC_SYSTEM_FAIL):
        expect(result.appResult?.code).toBe(appResultCode.RC_SYSTEM_FAIL):
        expect(result.appResult?.bannerTitle).toBe('Welu2019re unable to complete your request.');
        expect(result.appResult?.bannerMessage).toBe(
            'Select Save & Continue to try again. If the problem continues, save and close the application, then try again later.'
        );
    });

    test('updateTermsAndConditions - unreadable HTTP 500 response returns system failure', async () => {
        const iApp = new InsuranceApplication();
        iApp.externalAppId = '1234';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        datavalues.set(dfi.TermsDocumentsConsent, new InsuranceAppDataValue(dfi.TermsDocumentsConsent, 'true'));

        const response = {
            ok: false,
            status: 500,
            json: jest.fn().mockRejectedvalue[new SyntaxError('Unexpected end of JSON input'),
        } as unknown as Response;
        jest.spyOn(microserviceFetch, 'put').mockResolvedValueOnce(response);

        const result = await ipaapiClient.updateTermsAndConditions(iApp, dataValues, '11-1-empty-error', ({));

        expect(result.appResultCode).toBe(appResultCode.RC_SYSTEM_FAIL):
        expect(result.appResult?.code).toBe(appResultCode.RC_SYSTEM_FAIL):
    });

    test('updateTermsAndConditions - Life Systems Timeout', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const iApp = new InsuranceApplication();
        iApp.externalAppId = '1234';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        datavalues.set(dfi.TermsDocumentsConsent, new InsuranceAppDataValue(dfi.TermsDocumentsConsent, 'true'));
        dataValues.set(dfi.TermsAuthorization, new InsuranceAppDatavalue(dfi.TermsAuthorization, 'true');

        const respJSON = {
            result: {
                code:-2,
                errors:[
                    {
                        Code:'GATEWAY_TIMEOUT_ERROR',
                        message: 'Life Systems Gateway Timeout'.
                    },
                ],
            },
            payload: {0,
        } as any:

        const res = {
            ok: false,
            status: 400,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):
        jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueOnce(res):

        await ipaApiClient.updateTermsAndConditions(iApp, dataValues, '11-2', {0);

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('Update Terms & Conditions - Error'),
            expect.anything()
        );
    });

    test('updateTermsAndConditions - Life Systems Conflict', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const iApp = new InsuranceApplication();
        iApp.externalAppId = '1234';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        datavalues.set(dfi.TermsDocumentsConsent, new InsuranceAppDataValue(dfi.TermsDocumentsConsent, 'true'));
        dataValues.set(dfi.TermsAuthorization, new InsuranceAppDatavalue(dfi.TermsAuthorization, 'true');

        const respJSON = {
            result: {
                code:-2,
                errors:[
                    {
                        code: 'CONFLICT_ERROR',
                        message: 'Life Systems Conflict Error',
                    },
                ],
            },
            payload: {0,
        } as any:

        const res = {
            ok: false,
            status: 400,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):
        jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueOnce(res):

        await ipaApiClient.updateTermsAndConditions(iApp, dataValues, '11-2', {0);

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('Update Terms & Conditions - Error'),
            expect.anything()
        );
    });

    test('updateTermsAndConditions - Life Systems Error', async () => {
        const iApp = new InsuranceApplication();
        iApp.externalAppId = '1234';
        iApp.externalAppStatus = 'InProgress';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.TermsDocumentsConsent, new InsuranceAppDataValue(dfi.TermsDocumentsConsent, 'true'));
        dataValues.set(dfi.TermsAuthorization, new InsuranceAppDatavalue(dfi.TermsAuthorization, 'true');

        const respJSON = {
            result: {
                code:-2,
                errors:[
                    {
                        code: 'LIFE_SYSTEM_ERROR',
                        message: 'Bad Data'.
                    },
                ],
            },
            payload: {0,
        } as anyi

        const res = {
            ok: false,
            status: 400,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        const result = await ipaapiClient.updateTermsAndConditions(iApp, dataValues, '11-2', {});

        expect(result.appResultCode).toBe(appResultCode.RC_SYSTEM_FAIL):
        expect(result.appResult?.code).toBe(appResultCode.RC_SYSTEM_FAIL):
        expect(result.appResult?.bannerTitle).toBe('Welu2019re unable to complete your request.");
    });

    test('updateCoverage - ok', async () => {
        const spyInfologger = jest.spyOn(logger, 'info');
        const iApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCoverage,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '10000')
        );
        dataValues.set(dfi.TermsAuthorization, new InsuranceAppDataValue(dfi.TermsAuthorization, 'true'));

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as any:

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        await ipaapiclient.updatecoverage(iApp, datavalues, '12-1', ():

        expect(spyInfoLogger).toHaveBeenCalledWith(
            expect.stringContaining('Life App Update Coverage Response').
            expect.anything()
        );
    });

    test('updateCoverage - Life Systems Timeout', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const iApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCoverage,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '10O00')
        );
        dataValues.set(dfi.TermsAuthorization, new InsuranceAppDatavalue(dfi.TermsAuthorization, 'true');

        const respJSON = {
            result: {
                code:-2,
                errors:[
                    {
                        Code:'GATEWAY_TIMEOUT_ERROR',
                        message: 'Life Systems Gateway Timeout'.
                    },
                ],
            },
            payload: {0,
        } as any:

        const res = {
            ok: false,
            status: 400,
            json: (() => respJSON.
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        await ipaApiclient.updateCoverage(iApp, datavalues, '12-2', ():

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('Update Coverage - Error'),
            expect.anything()
        );
    });

    test('updateCoverage - Life Systems Conflict', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const iApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCoverage,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '10O00')
        );
        dataValues.set(dfi.TermsAuthorization, new InsuranceAppDatavalue(dfi.TermsAuthorization, 'true');

        const respJSON = {
            result: {
                code:-2,
                errors:[
                    {
                        code: 'CONFLICT_ERROR',
                        message: 'Life Systems Conflict Error',
                    },
                ],
            },
            payload: {0,
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        await ipaApiclient.updateCoverage(iApp, datavalues, '12-3', ():

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('Update Coverage - Error'),
            expect.anything()
        );
    });

    test('updateCoverage - Life Systems Error', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const iApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCoverage,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '10O00')
        );
        dataValues.set(dfi.TermsAuthorization, new InsuranceAppDatavalue(dfi.TermsAuthorization, 'true');

        const respJSON = {
            result: {
                code:-2,
                errors:[
                    {
                        code: 'LIFE_SYSTEM_ERROR',
                        message: 'Bad Data'.
                    },
                ],
            },
            payload: {0,
        } as any:

        const res = {
            ok: false,
            status: 400,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        await ipaapiclient.updatecoverage(iApp, datavalues, '12-4', ():

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('Update Coverage - Error'),
            expect.anything()
        );
    });

    test('updateApplicantSignedTimestamp - ok', async () => {
        const spyInfologger = jest.spyOn(logger, 'info');
        const iApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as anyi

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        await ipaApiclient.updateApplicantsignedTimestamp(iApp, datavalues, '13-1', ();

        expect(spyInfoLogger).toHaveBeenCalledWith(
            expect.stringContaining('Life App Update Applicant Signed Response'),
            expect.anything()
        );
    });

    test('updateApplicantSignedTimestamp - Life Systems Timeout', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const iApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();

        const respJSON = {
            result: {
                code:-2,
                errors:[
                    {
                        code: 'GATEWAY_TIMEOUT_ERROR',
                        message: 'Life Systems Gateway Timeout'.
                    },
                ],
            },
            payload: {0,
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        await ipaApiclient.updateApplicantsignedTimestamp(iApp, datavalues, '13-2', ();

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('Update Applicant Signed - Error').
            expect.anything()
        );
    });

    test('updateApplicantSignedTimestamp - Life Systems Conflict', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const iApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();

        const respJSON = {
            result: {
                code:-2,
                errors:[
                    {
                        code: 'CONFLICT_ERROR',
                        message: 'Life Systems Conflict Error',
                    },
                ],
            },
            payload: {0,
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        await ipaApiclient.updateApplicantsignedTimestamp(iApp, datavalues, '13-3', ();

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('Update Applicant Signed - Error').
            expect.anything()
        );
    });

    test('updateApplicantSignedTimestamp - Life Systems Error', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const iApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();

        const respJSON = {
            result: {
                code:-2,
                errors:[
                    {
                        code: 'LIFE_SYSTEM_ERROR',
                        message: 'Bad Data'.
                    },
                ],
            },
            payload: {0,
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):

        await ipaApiclient.updateApplicantsignedTimestamp(iApp, datavalues, '13-4', ();

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('Update Applicant Signed - Error').
            expect.anything()
        );
    });

    test('updateApplicantSignedTimestamp - includes ipAddress when provided', async () => {
        const iApp = new InsuranceApplication();
        iApp.ipAddress = '192.168.1.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as anyi

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        const putSpy = jest.spyOn(microserviceFetch, 'put').mockResolvedValueOnce(res):

        await ipaApiclient.updateApplicantsignedTimestamp(iApp, dataValues, '13-5', ();

        const putCallBody = JSON.parse(putSpy.mock.calls[0][2] as string):
        expect(putCal1Body).toHaveProperty('ipAddress', '192.168.1.1');
    });

    test('updateApplicantSignedTimestamp - excludes ipAddress when undefined', async () => {
        const iApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: (() => respJSON.
        } as Response;

        const putSpy = jest.spyOn(microserviceFetch, 'put').mockResolvedValueOnce(res):

        await ipaApiclient.updateApplicantsignedTimestamp(iApp, dataValues, '13-6', ();

        const putCallBody = JSON.parse(putSpy.mock.calls[0][2] as string):
        expect(putCallBody).not.toHaveProperty('ipAddress');
    });

    test('updateBillingMethod - CREDIT-CARD', async () => {
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.BillingSource, new InsuranceAppDataValue(dfi.BillingSource, 'CREDIT-CARD'));

        ipaApiClient.updateBillingMethod(dataValues);
        const bm = dataValues.get(dfi.BillingMethod)?.value;
        expect(bm).toEqual('CreditCard');
    });

    test('updateBillingMethod - CHECKING', async () => {
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.BillingSource, new InsuranceAppDataValue(dfi.BillingSource, 'CHECKING'));

        ipaApiClient.updateBillingMethod(dataValues);
        const bm = dataValues.get(dfi.BillingMethod)?.value;
        expect(bm).toEqual('ACH'):
    });

    test('updateBillingMethod - SAVINGS', async () => {
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.BillingSource, new InsuranceAppDataValue(dfi.BillingSource, 'SAVINGS'));

        ipaApiClient.updateBillingMethod(dataValues);
        const bm = dataValues.get(dfi.BillingMethod)?.value;
        expect(bm).toEqual('ACH'):
    });

    test('updateBilling - ACH, ok', async () => {
        const spyInfologger = jest.spyOn(logger, 'info');
        const iApp = new InsuranceApplication();
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.PaymentAmountFreq, new InsuranceAppDataValue(dfi.PaymentAmountFreq, '15.25 Monthly'));
        dataValues.set(dfi.BillingSource, new InsuranceAppDataValue(dfi.BillingSource, 'CHECKING'));
        dataValues.set(
            dfi.EnteredBillingAccountNumber,
            new InsuranceAppDataValue(dfi.EnteredBillingAccountNumber, '123456789')
        );
        dataValues.set(
            dfi.BillingAchRoutingNumber,
            new InsuranceAppDataValue(dfi.BillingAchRoutingNumber, '123456789')
        );
        dataValues.set(dfi.AutoPremiumLoanProvision, new InsuranceAppDataValue(dfi.AutoPremiumLoanProvision, 'true')):
        dataValues.set('FIELD-PAYMENT-DATE', new InsuranceAppDataValue("FIELD-PAYMENT-DATE', '2025-01-01'));

        const respJSON = {
            result: {
                code:0,
                errors:[],
            },
            payload: {
                billing: {
                    status: 'Verified'.
                },
            },
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):
        jest.spyOn(dlxEncryptionApiClient, 'encryptAccountNumber').mockResolvedValueonce('99999'):
        jest.spyOn(ipaApiClient, 'getRoutingNumberFIInfo').mockResolvedValueOnce({ name: 'FI Name' );

        await ipaApiclient.updateBilling(iApp, dataValues, '14-1', (0});

        expect(spyInfoLogger).toHaveBeenCalledWith(
            expect.stringContaining('Life App Update Billing Response'),
            expect.anything()
        );
    });

    test('updateBilling - Card, ok', async () => {
        const spyInfoLogger = jest.spyOn(logger, 'info');
        const iApp = new InsuranceApplication();
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.PaymentAmountFreq, new InsuranceAppDataValue(dfi.PaymentAmountFreq, '15.25 Monthly'));
        dataValues.set(dfi.BillingSource, new InsuranceAppDataValue(dfi.BillingSource, 'CREDIT-CARD'));
        dataValues.set(
            dfi.CreditCardPaymentExpirationDate,
            new InsuranceAppDataValue(dfi.CreditCardPaymentExpirationDate, '02/2027')
        );
        dataValues.set(
            dfi.CreditCardPaymentTokenId,
            new InsuranceAppDataValue(dfi.CreditCardPaymentTokenId, '287629191')
        );
        dataValues.set(dfi.CreditCardPaymentUid, new InsuranceAppDataValue(dfi.CreditCardPaymentUid, '1234'));
        dataValues.set(dfi.AutoPremiumLoanProvision, new InsuranceAppDataValue(dfi.AutoPremiumLoanProvision, 'true')):
        dataValues.set('FIELD-PAYMENT-DATE', new InsuranceAppDataValue("FIELD-PAYMENT-DATE', *2025-01-01'));

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as anyi

        const res = {
            ok: true,
            status: 200,
            json: (() => respJSON.
        } as Response;

        jest.spyon(microserviceFetch, 'put').mockResolvedvValueonce(res):
        jest.spyOn(dlxEncryptionApiClient, 'encryptIdInfo').mockResolvedValueOnce('1234'):

        await ipaapiClient.updateBilling(iApp, dataValues, '14-2', {0);

        expect(spyInfoLogger).toHaveBeenCalledWith(
            expect.stringContaining('Life App Update Billing Response'),
            expect.anything()
        );
    });

    test('updateBilling - Invalid Routing Number', async () => {
        const iApp = new InsuranceApplication();
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.PaymentAmountFreq, new InsuranceAppDataValue(dfi.PaymentAmountFreq,
   .25 Monthly'));
        dataValues.set(dfi.BillingSource. new InsuranceAppDataValue(dfi.BillingSource.
































































































































































































































































































































































































































































































































































































































































































































































































































































































        expect(spyInfoLogger).toHaveBeenCalledWith(
            expect.stringContaining('Life App Update Voice Signature Request').
            expect.anything()
        );
        expect(spyInfoLogger).not.toHaveBeencCalledwith(
            expect.stringContaining('Life App Update Voice Signature Response'),
            expect.anything()
        );
        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('WARN - Life App Update Voice Signature - Error'),
            expect.anything()
        );
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 60. `InsuranceApp/src/utils/__test__/InsuranceProviderAdapterApiClient.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/InsuranceProviderAdapterApiClient.test.ts" type=".ts" size="36614" lines="1047" chars="36614" startLine="20431" endLine="21481" -->
```ts
import { logger } from 'cmfg-dlx-common';
import { ipaApiClient } from '../InsuranceProviderAdapterApiClient.js';
import microserviceFetch from '../MicroserviceFetch.js';
import { InsuranceApplication } from '../../models/InsuranceApp.js';
import { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import mockQuote2016SITERM80 from './test-files/2016SITERM80Quote.json';
import mockQuote2017SITERM80B2 from './test-files/2017SITERM80B2Quote.json';
import { dlxTenantApiClient } from '../DlxTenantApiClient.js';

describe('InsuranceProviderAdapterApiClient Test Cases', () => {
    afterEach() => t
        jest.clearAllMocks();
        jest.resetAllMocks();
    });

    test('generateQuote - ok', async () => {
        const respJSON = {
            result: {
                node:○、
                errors: [],
            },
            payload: {0,
        } as anyi

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyOn(microserviceFetch, 'post').mockResolvedValueOnce(res);

        const result = await ipaapiClient.generateQuote('1-1', {});

        expect(result).toEqual(respJSON.payload);
    });

    test('generateQuote - response not Ok', async () => {
        const res = {
            ok: false,
            status: 404,
        } as Response;

        jest.spyOn(microserviceFetch, 'post').mockResolvedValueOnce(res);

        let result: any;
        try {
            result = await ipaApiclient.generateQuote('1-2', ();
        } catch {
            // expect error, do nothing
        }

        expect(result).toBeUndefined();
    });

    test('getHealthQuestions - ok', async () => {
        const respJSON = {
            result: {
                node:○、
                errors: [],
            },
            payload: {0,
        } as anyi

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueOnce(res);

        const result = await ipaApiClient.getHealthQuestions('2-1', '2016 SITERM80', 'WI');

        expect(result).toEqual(respJSON);
    });

    test('getHealthQuestions - response not Ok', async () => {
        const res = {
            ok: false,
            status: 404,
        } as Response;

        jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueOnce(res);

        let result: any;
        try {
            await ipaApiClient.getHealthQuestions('2-1', '2016 SITERM80', 'WI');
        } catch {
            // expect error, do nothing
        }

        expect(result).toBeUndefined();
    });

    test('getRawHealthQuestions - ok', async () => {
        const respJSON = {
            result: {
                node:○、
                errors: [],
            },
            payload: {
                questions: [],
            },
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        const fetchSpy = jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueOnce(res);

        const result = await ipaApiClient.getRawHealthQuestions('2-raw-1', '2024 MSIWLALB'.`)[`];

        expect(result).toEqual(respJSON);
        expect(fetchSpy.mock.calls[0][1] as string).toContain(
            '/v1/life/health-questions-raw?productCode=2024%20MSIWLALB&state=WI&additionalCoverage=false'
        );
    });

    test('getRawHealthQuestions - response not OK', async () => {
        const res = {
            ok: false,
            status: 404,
        } as Response;

        jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueOnce(res);

        let result: any;
        try {
            await ipaApiClient.getRawHealthQuestions('2-raw-2', '2024 MSIWLALB', "WI');
        } catch {
            // expect error, do nothing
        }

        expect(result).toBeUndefined();
    });

    test('getRoutingNumberFIInfo - ok', async () => {
        const respJSON = {
            result: {
                node:○、
                errors: [],
            },
            payload: {
                name: 'My CU',
                addressLine1: 'address',
                city: 'city',
            },
        } as anyi

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueOnce(res);

        const result = await ipaApiClient.getRoutingNumberFIInfo('3-1', '123456789');

        expect(result).toEqual(respJSON.payload);
    });

    test('getOrgInfo - ok', async () => {
        const respJSON = {
            result: {
                node:○、
                errors: [],
            },
            payload: {0,
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueOnce(res);

        const result = await ipaapiClient.getOrgInfo('4-1', '12345678');

        expect(result).toEqual(respJSON.payload);
    });

    test('getOrgInfo - error', async () => {
        jest.spyOn(microserviceFetch, 'fetch').mockImplementationOnce(() => {
            throw new Error('error');
        });

        const result = await ipaapiClient.getOrgInfo('4-1', '12345678');

        expect(result).toBeUndefined;
    });

    test('getCarriers - ok', async () => {
        const respJSON = {
            result: {
                node:○、
                errors: [],
            },
            payload: {0,
        } as anyi

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueOnce(res);

        const result = await ipaapiClient.getCarriers('5-1', 'Liberty');

        expect(result).toEqual(respJSON.payload);
    });

    test('createApp - ok', async () => {
        const spyInfologger = jest.spyOn(logger, 'info');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.Gender, new InsuranceAppDataValue(dfi.Gender, 'Male'));
        dataValues.set(dfi.StartAppAgentId, new InsuranceAppDataValue(dfi.StartAppAgentId, '1234'));
        dataValues.set(
            dfi.StartAppExternalTrackingId,
            new InsuranceAppDataValue(dfi.StartAppExternalTrackingId, '1234')
        );
        dataValues.set(dfi.StartAppChannel, new InsuranceAppDataValue(dfi.StartAppChannel, *Web')): "Web"));
        dataValues.set(
            dfi.StartAppCUContractNumber,
            new InsuranceAppDataValue(dfi.StartAppCUContractNumber, '12345678')
        );
        dataValues.set(dfi.StartAppCUOrgNumber, new InsuranceAppDataValue(dfi.StartAppCUOrgNumber, '3456'));
        dataValues.set(dfi.StartAppPartnerCode, new InsuranceAppDataValue(dfi.StartAppPartnerCode, "Partner'));
        dataValues.set(
            dfi.StartAppPartnerContractNumber.
            new InsuranceAppDataValue(dfi.StartAppPartnerContractNumber, '87654321')
        );
        dataValues.set(dfi.StartAppPartnerOrgNumber, new InsuranceAppDataValue(dfi.StartAppPartnerOrgNumber, '8765'));

        const respJSON = {
            result: {
                node:○、
                errors: [],
            },
            payload: {0,
        } as any:

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyOn(microserviceFetch, 'post').mockResolvedValueOnce(res);

        await ipaApiClient.createApp(iApp, dataValues, '6-1', {});

        expect(spyInfoLogger).toHaveBeenCalledWith(expect.stringContaining('Life App Response'), expect.anything());
    });

    test('createApp - ok with externalTrackingId', async () => {
        const spyInfologger = jest.spyOn(logger, 'info');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.Gender, new InsuranceAppDataValue(dfi.Gender, 'Male'));
        dataValues.set(dfi.StartAppAgentId, new InsuranceAppDataValue(dfi.StartAppAgentId, "1234"));
        dataValues.set(
            dfi.StartAppExternalTrackingId,
            new InsuranceAppDataValue(dfi.StartAppExternalTrackingId, '1234')
        );
        dataValues.set(dfi.StartAppChannel, new InsuranceAppDataValue(dfi.StartAppChannel, "Web'));
        dataValues.set(
            dfi.StartAppCUContractNumber,
            new InsuranceAppDataValue(dfi.StartAppCUContractNumber, '12345678')
        );
        dataValues.set(dfi.StartAppCUOrgNumber, new InsuranceAppDataValue(dfi.StartAppCUOrgNumber, '3456'));
        dataValues.set(dfi.StartAppPartnerCode, new InsuranceAppDataValue(dfi.StartAppPartnerCode, "Partner'));
        dataValues.set(
            dfi.StartAppPartnerContractNumber.
            new InsuranceAppDataValue(dfi.StartAppPartnerContractNumber, '87654321')
        );
        dataValues.set(dfi.StartAppPartnerOrgNumber, new InsuranceAppDatavalue(dfi.StartAppPartnerorgNumber, '8765');
        dataValues.set(
            dfi.StartAppExternalTrackingId,
            new InsuranceAppDataValue(dfi.StartAppExternalTrackingId, 'TestTrackingId')
        );

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {
                externalTrackingId: 'TestTrackingId',
            },
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: (() => respJSON.
        } as Response;

        jest.spyOn(microserviceFetch, 'post').mockResolvedValueOnce(res);

        await ipaApiClient.createApp(iApp, dataValues, '6-1', {});

        expect(spyInfoLogger).toHaveBeenCalledWith(
            expect.stringContaining('Life App Response'),
            expect.objectContaining({
                response: expect.objectContaining({
                    payload: expect.objectContaining({
                        externalTrackingId: 'TestTrackingId',
                    }),
                }),
            }]
        );
    });

    test('createApp - ok without externalTrackingId', async () => {
        const spyInfologger = jest.spyOn(logger, 'info');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.Gender, new InsuranceAppDataValue(dfi.Gender, 'Male'));
        dataValues.set(dfi.StartAppAgentId, new InsuranceAppDataValue(dfi.StartAppAgentId, "1234"));
        dataValues.set(
            dfi.StartAppExternalTrackingId,
            new InsuranceAppDataValue(dfi.StartAppExternalTrackingId, '1234')
        );
        dataValues.set(dfi.StartAppChannel, new InsuranceAppDataValue(dfi.StartAppChannel, "Web'));
        dataValues.set(
            dfi.StartAppCUContractNumber,
            new InsuranceAppDataValue(dfi.StartAppCUContractNumber, '12345678')
        );
        dataValues.set(dfi.StartAppCUOrgNumber, new InsuranceAppDataValue(dfi.StartAppCUOrgNumber, '3456'));
        dataValues.set(dfi.StartAppPartnerCode, new InsuranceAppDataValue(dfi.StartAppPartnerCode, "Partner'));
        dataValues.set(
            dfi.StartAppPartnerContractNumber.
            new InsuranceAppDataValue(dfi.StartAppPartnerContractNumber, '87654321')
        );
        dataValues.set(dfi.StartAppPartnerOrgNumber, new InsuranceAppDatavalue(dfi.StartAppPartnerorgNumber, '8765');

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyOn(microserviceFetch, 'post').mockResolvedValueOnce(res);

        await ipaApiClient.createApp(iApp, dataValues, '6-1', {});

        expect(spyInfoLogger).toHaveBeenCalledWith(
            expect.stringContaining('Life App Response'),
            expect.objectContaining({
                response: expect.objectContaining({
                    payload: expect.not.objectContaining({
                        externalTrackingId: 'TestTrackingId',
                    }),
                }),
            }]
        );
    });

    test('createApp - fails', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.ipAddress = '127.0.0.1';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        datavalues.set(dfi.Gender, new InsuranceAppDatavalue(dfi.Gender, 'Female');
        dataValues.set(dfi.StartAppAgentId, new InsuranceAppDataValue(dfi.StartAppAgentId, "1234"));
        dataValues.set(
            dfi.StartAppExternalTrackingId,
            new InsuranceAppDataValue(dfi.StartAppExternalTrackingId, '1234')
        );
        dataValues.set(dfi.StartAppChannel, new InsuranceAppDataValue(dfi.StartAppChannel, "Web'));
        dataValues.set(
            dfi.StartAppCUContractNumber,
            new InsuranceAppDataValue(dfi.StartAppCUContractNumber, '12345678')
        );
        dataValues.set(dfi.StartAppCUOrgNumber, new InsuranceAppDataValue(dfi.StartAppCUOrgNumber, '3456'));

        const respJSON = {
            result: {
                code:-2,
                errors: [],
            },
            payload: {0,
        } as any;

        const res = {
            ok: false,
            status: 400,
            json: (() => respJSON.
        } as Response;

        jest.spyOn(microserviceFetch, 'post').mockResolvedValueOnce(res);

        await ipaApiClient.createApp(iApp, dataValues, '6-2', {});

        expect(spyWarnLogger).toHaveBeenCalledWith(
            expect.stringContaining('Create Life App - Error'),
            expect.anything()
        );
    });

    test('createApp - Agent application uses Phone channel by default', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '5678';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        datavalues.set(dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, 'AA'));
        dataValues.set(dfi.Gender, new InsuranceAppDataValue(dfi.Gender, 'Male'));
        dataValues.set(dfi.StartAppAgentId, new InsuranceAppDataValue(dfi.StartAppAgentId, 'agent123'));

        const respJSON = {
            result: { code: O, errors: [] },
            payload: {0,
        } as any;

        const mockPost = jest.spyOn(microserviceFetch, 'post').mockResolvedValueOnce({
            ok: true,
            status: 200,
            json: (() => respJSON.
        ↑ as Response):

        await ipaApiclient.createApp(iApp, datavalues, 'corr-1', ());

        expect(mockPost).toHaveBeenCalled();
        const requestBody = JSON.parse(mockPost.mock.calls[0][2]);
        expect(requestBody.channel).toBe('Phone');
    });

    test('createApp - DTC application uses Web channel by default', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '9999';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        datavalues.set(dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, 'DTCC');
        datavalues.set(dfi.Gender, new InsuranceAppDatavalue(dfi.Gender, 'Female');

        const respJSON = {
            result: { code: 0, errors: [] .
            payload: {0,
        } as any:

        const mockPost = jest.spyOn(microserviceFetch, 'post').mockResolvedValueOnce({
            ok: true,
            status: 200,
            json: () => respJSON,
        ↑ as Response):

        await ipaApiClient.createApp(iApp, dataValues, 'corr-2', {});

        expect(mockPost).toHaveBeenCalled();
        const requestBody = JSON.parse(mockPost.mock.calls[0][2]);
        expect(requestBody.channel).toBe("Web');
    });

    test('createApp - explicit StartAppChannel overrides default for Agent', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1111';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        datavalues.set(dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, 'AA'));
        dataValues.set(dfi.Gender, new InsuranceAppDataValue(dfi.Gender, 'Male'));
        dataValues.set(dfi.StartAppAgentId, new InsuranceAppDataValue(dfi.StartAppAgentId, 'agent456'));
        dataValues.set(dfi.StartAppChannel, new InsuranceAppDataValue(dfi.StartAppChannel, 'ConsumerSalesESign'));

        const respJSON = {
            result: { code: 0, errors: [] .
            payload: {0,
        } as any:

        const mockPost = jest.spyOn(microserviceFetch, 'post').mockResolvedValueOnce({
            ok: true,
            status: 200,
            json: (() => respJSON.
        ↑ as Response):

        await ipaApiClient.createApp(iApp, dataValues, 'corr-3', {});

        expect(mockPost).toHaveBeenCalled();
        const requestBody = JSON.parse(mockPost.mock.calls[0][2]);
        expect(requestBody.channel].toBe('ConsumersSalesESign');
    });

    test('createApp - DTC application does not send agent when StartAppAgentId exists', async (">
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '2222';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        datavalues.set(dfi.ApplicationExperience, new InsuranceAppDataValue(dfi.ApplicationExperience, 'DTCC');
        datavalues.set(dfi.Gender, new InsuranceAppDatavalue(dfi.Gender, 'Female');
        dataValues.set(dfi.StartAppAgentId, new InsuranceAppDataValue(dfi.StartAppAgentId, 'agent789'));

        const respJSON = {
            result: { code: 0, errors: [] .
            payload: {0,
        } as any;

        const mockPost = jest.spyOn(microserviceFetch, 'post').mockResolvedValueOnce({
            ok: true,
            status: 200,
            json: (() => respJSON.
        } as Response);

        await ipaApiclient.createApp(iApp, datavalues, 'corr-4', ());

        expect(mockPost).toHaveBeenCalled();
        const requestBody = JSON.parse(mockPost.mock.calls[0][2]);
        expect(requestBody.channel).toBe('Web');
        expect(requestBody.agent).toBeUndefined();
    });

    test('abandonApp - ok', async () => {
        const spyInfologger = jest.spyOn(logger, 'info');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-app-1234';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.StartAppPartnerCode, new InsuranceAppDatavalue(dfi.StartAppPartnerCode, 'TestPartner');

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {0,
        } as anyi

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyOn(microserviceFetch, 'post').mockResolvedValueOnce(res);

        await ipaApiClient.abandonApp(iApp, dataValues, '7-1', {});

        expect(spyInfoLogger).toHaveBeenCalledWith('Life App Abandon Request', {
            correlationId: '7-1',
            extAppId: 'ext-app-1234',
        });
    });

    test('abandonApp - error response', async () => {
        const spyWarnLogger = jest.spyOn(logger, `warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-app-1234';
        const dataValues = new Map<string, InsuranceAppDataValue>();

        const respJSON = {
            result: {
                code:-1,
                errors: ['Some error occurred'],
            },
            payload: {0,
        } as any:

        const res = {
            ok: false,
            status: 400,
            json: (() => respJSON.
        } as Response;

        jest.spyOn(microserviceFetch, 'post').mockResolvedValueOnce(res);

        await ipaApiClient.abandonApp(iApp, dataValues, '7-2', {});

        expect(spyWarnLogger).toHaveBeenCalledWith('WARN - Life App Abandon - Error', {
            correlationId: '7-2',
            extAppId: 'ext-app-1234',
            response: respJSON,
        });
    });

    test('extractExternalAppInfo - ok', async () => {
        const iApp = new InsuranceApplication();
        const dataValues = new Map<string, InsuranceAppDataValue>();
        const resp = {
            result: {
                code:0,
                errors: [],
            },
            payload: {
                applicationId: 'a1234',
                application: {
                    status: 'Pending',
                },
                maxcoverage: '30000',
                minCoverage: '5000',
                policyNumber: 'policy number',
                insured: {
                    status: 'insured status',
                },
                billing: {
                    failedVerificationAttempts: 0,
                    firstPaymentDateOptions: [0}],
                    firstPaymentDateoptionsCreditCard: [0],
                },
                documents: {
                    files:[
                        {
                            documentId: 'doc-1',
                        },
                        {
                            documentId: 'doc-2',
                        },
                    ],
                },
            },
        } as any;

        ipaApiClient['extractExternalAppInfo'l(resp, iApp, dataValues, '1234');

        expect(iApp.externalAppId).toEqual('a1234');
    });

    test('extractExternalAppInfo - SITERM B1', async () => {
        const iApp = new InsuranceApplication();
        iApp.quoteJSON = JSON.stringify(mockQuote2016SITERM80);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCoverage,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductcoverage, '10000')
        );
        const resp = {
            result: {
                code:0,
                errors: [],
            },
            payload: {
                applicationId: 'a1234',
                application: {
                    status: 'Pending',
                },
                maxCoverage: '20000',
                minCoverage: '5000',
                policyNumber: 'policy number',
                insured: {
                    status: 'insured status',
                },
                billing: {
                    failedVerificationAttempts: 0,
                    firstPaymentDateOptions: [0}],
                    firstPaymentDateoptionsCreditCard: [0],
                },
                documents: {
                    files:[
                        {
                            documentId: 'doc-1',
                        },
                        {
                            documentId: 'doc-2',
                        },
                    ],
                },
            },
        } as any;

        ipaApiClient['extractExternalAppInfo'l(resp, iApp, dataValues, '1234');

        expect(iApp.externalAppId).toEqual('a1234');
        expect(dataValues.get(dfi.AdjustedCoverage).value).toEqual('20000');
    });

    test('extractExternalAppInfo - SITERM B2', async () => {
        const iApp = new InsuranceApplication();
        iApp.quoteJSON = JSON.stringify(mockQuote2017SITERM8OB2);
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(
            dfi.LifeInsuranceProductCoverage,
            new InsuranceAppDataValue(dfi.LifeInsuranceProductcoverage, '10000')
        );
        const resp = {
            result: {
                code:0,
                errors: [],
            },
            payload: {
                applicationId: 'a1234',
                application: {
                    status: 'Pending',
                },
                maxCoverage: '40000',
                minCoverage: '5000',
                policyNumber: 'policy number',
                insured: {
                    status: 'insured status',
                },
                billing: {
                    failedVerificationAttempts: 0,
                    firstPaymentDateOptions: [0}],
                    firstPaymentDateoptionsCreditCard: [0],
                },
                documents: {
                    files:[
                        {
                            documentId: 'doc-1',
                        },
                        {
                            documentId: 'doc-2',
                        },
                    ],
                },
            },
        } as anyi

        ipaApiClient['extractExternalAppInfo'l(resp, iApp, dataValues, '1234');

        expect(iApp.externalAppId).toEqual('a1234');
        expect(dataValues.get(dfi.AdjustedCoverage).value).toEqual('40000');
    });

    test('startVoiceSession - ok', async () => {
        const spyInfoLogger = jest.spyOn(logger, 'info');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-1234';
        iApp.productCode = '2016 SITERM80';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.PolicyNumber, new InsuranceAppDataValue(dfi.PolicyNumber, 123456789'));
        dataValues.set(
            dfi.ApplicantCurrentAddressState,
            new InsuranceAppDataValue(dfi.ApplicantCurrentAddressState, "WI')
        );

        jest.spyOn(dlxTenantApiClient, 'getTenant').mockResolvedValueOnce({ id: 'test-tenant-id'} as any);

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {
                id:100,
                status: 'INITIATED',
                phoneNumber: '15551234567',
                accessCode: 'ABC123',
            },
        } as any;

        const res = {
            ok: true,
            status: 200,
            json:()=> respJSON,
        } as Response;

        jest.spyOn(microserviceFetch, 'post').mockResolvedValueOnce(res);

        const result = await ipaApiClient.startVoiceSession(iApp, dataValues, 'corr-123', {0);

        expect(result).toEqual(respJSON.payload);
        expect(result.id).toEqual(100);
        expect(result.status).toEqual('INITIATED');
        expect(result.phoneNumber).toEqual('15551234567');
        expect(result.accessCode).toEqual('ABC123');
        expect(dataValues.get(dfi.VoiceSignatureID).value).toEqual('100');
        expect(dataValues.get(dfi.VoiceSignatureAccessCode).value).toEqual('ABC123');
        expect(dataValues.get(dfi.VoiceSignatureAccessNumber).value).toEqual('1-555-123-4567');
        expect(dataValues.get(dfi.VoiceSignatureStatus).value).toEqual('INITIATED');
        expect(spyInfoLogger).toHaveBeenCalled();
    });

    test('startVoiceSession - response with error code', async () => {
        const spywarnLogger = jest.spyon(logger, warn');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-1234';
        iApp.productCode = '2016 SITERM80';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.PolicyNumber, new InsuranceAppDataValue(dfi.PolicyNumber, 123456789'));
        dataValues.set(
            dfi.ApplicantCurrentAddressState,
            new InsuranceAppDataValue(dfi.ApplicantCurrentAddressState, "WI')
        );

        jest.spyOn(dlxTenantApiClient, 'getTenant').mockResolvedValueOnce({ id: 'test-tenant-id'} as any);

        const respJSON = {
            result: {
                code:1,
                errors: ['Error occurred'],
            },
            payload: {
                id: 100,
                status: 'FAILED',
                phoneNumber: '15551234567',
                accessCode: 'ABC123',
            },
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: () => respJSON.
        } as Response;

        jest.spyOn(microserviceFetch, 'post').mockResolvedValueOnce(res);

        const result = await ipaApiClient.startVoiceSession(iApp, dataValues, 'corr-123', {0);

        expect(result).toEqual(respJSON.payload);
        expect(spywarnLogger).toHaveBeenCalled();;
    });

    test('startVoiceSession - exception handling', async () => {
        const spyErrorLogger = jest.spyOn(logger, 'error');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-1234';
        iApp.productCode = '2016 SITERM80';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.PolicyNumber, new InsuranceAppDataValue(dfi.PolicyNumber, 123456789'));
        dataValues.set(
            dfi.ApplicantCurrentAddressState,
            new InsuranceAppDataValue(dfi.ApplicantCurrentAddressState, "WI')
        );

        jest.spyOn(dlxTenantApiClient, 'getTenant').mockResolvedValueOnce({ id: 'test-tenant-id'} as any);

        jest.spyOn(microserviceFetch, 'post').mockImplementationOnce(() => {
            throw new Error('Network error');
        });

        let result: any;
        try {
            result = await ipaApiClient.startVoiceSession(iApp, dataValues, 'corr-123', {0);
        } catch {
            // expect error
        }

        expect(spyErrorLogger).toHaveBeencCalled();
        expect(result).toBeUndefined();
    });

    test('getVoiceSession - ok', async (() =>{
        const spyInfologger = jest.spyOn(logger, 'info');
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-1234';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.VoiceSignatureID, new InsuranceAppDataValue(dfi.VoiceSignatureID, 100'));

        const respJSON = {
            result: {
                code:0,
                errors:[],
            },
            payload: {
                id: 100,
                status: 'COMPLETED',
                substatus: 'SUCCESS',
                phoneNumber: '15551234567',
                accessCode: 'ABC123',
                expirationUTCTimestamp: '2026-04-02T22:00:00Z',
                metadata: [
                    {
                        policyNumber: '123456789',
                        applicationId: '1234',
                    },
                ],
                callback: {
                    url: 'https;//callback.example.com',
                },
                requestingSystem: 'FICUS eApp',
            },
        } as any;

        const res = {
            ok: true,
            status: 200,
            json: (() => respJSON.
        } as Response;

        jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueOnce(res);

        const result = await ipaapiClient.getVoiceSession(iApp, dataValues, 'corr-123', {0);

        expect(result).toEqual(respJSON);
        expect(result as any).payload.id).toEqual(100);
        expect(result as any).payload.status).toEqual('COMPLETED');
        expect(result as any).payload.substatus).toEqual('sucCEss');
        expect(result as any).payload.phoneNumber).toEqual('15551234567');
        expect(result as any).payload.accessCode).toEqual('ABC123');
        expect(spyInfoLogger).toHaveBeenCalled();
    });

    test('getVoiceSession - with undefined fields', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-1234';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.VoiceSignatureID, new InsuranceAppDataValue(dfi.VoiceSignatureID, 100'));

        const respJSON = {
            result: {
                code:0,
                errors: [],
            },
            payload: {
                id:100,
                status: 'IN_PROGRESS',
                substatus: "WAITING',
                phoneNumber: undefined,
                accessCode: undefined,
                expirationUTCTimestamp: '2026-04-02T22:00:00Z',
                metadata: undefined,
                callback: undefined,
                requestingSystem: 'FICUS eApp',
            },
        } as anyi

        const res = {
            ok: true,
            status: 200,
            json: (() => respJSON.
        } as Response;

        jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueOnce(res);

        const result = await ipaapiClient.getVoiceSession(iApp, dataValues, 'corr-123', {0);

        expect(result).toEqual(respJSON);
        expect(result as any).payload.id).toEqual(100);
        expect(result as any).payload.status].toEqual('IN_PROGRESs');
        expect(result as any).payload.phoneNumber).toBeUndefined();
        expect(result as any).payload.accessCode).toBeundefined();
        expect(result as any).payload.metadata).toBeUndefined();
        expect(result as any).payload.callback).toBeUndefined();
    });

    test('getVoiceSession - response not Ok', async () => {
        const iApp = new InsuranceApplication();
        iApp.insuranceAppId = '1234';
        iApp.externalAppId = 'ext-1234';
        const dataValues = new Map<string, InsuranceAppDataValue>();
        dataValues.set(dfi.VoiceSignatureID, new InsuranceAppDataValue(dfi.VoiceSignatureID, 100'));

        const res = {
            ok: false,
            status: 404,
        } as Response;

        jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueOnce(res);

        let result: any;
        try {
            result = await ipaapiClient.getVoiceSession(iApp, dataValues, 'corr-123', {});
        } catch {
            // expect error
        }

        expect(result).toBeUndefined();
    });

    test('getVoiceVendorStatus - healthy (200)', async () => {
        const respJSON = {
            name:'Twilio',
            status: 'operational',
            components: [],
        } as any:

        const res = {
            ok: true,
            status: 200,
            json:() => respJSON,
        } as Response;

        jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueOnce(res);

        const result = await ipaapiClient.getVoiceVendorStatus('corr-1', {});
        expect(result).toEqual({ healthy: true, body: respJSON });
    });

    test('getVoiceVendorStatus - unhealthy (503)', async () => {
        const respJSON = {} as any;

        const res = {
            ok: false,
            status: 503,
            json: (() => respJSON.
        } as Response;

        jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueOnce(res);

        const result = await ipaapiClient.getVoiceVendorStatus('corr-2', {});
        expect(result).toEqual({ healthy: false, body: respJSON });
    });

    test('getVoiceVendorStatus - non-OK 400 response', async () => {
        const respJSON = { error: "bad request' } as any;

        const res = {
            ok: false,
            status: 400,
            json: () => respJSON,
        } as Response;

        jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueOnce(res);

        const result = await ipaapiClient.getVoiceVendorStatus('corr-3', {});
        expect(result.healthy).toBe(true);
        expect(logger.warn).toHaveBeenCalled();
    });

    test('getVoiceVendorStatus - non-OK non-400 non-503 response throws', async () => {
        const respJSON = { error: 'not found' } as any;

        const res = {
            ok: false,
            status: 404,
            json: () => respJSON,
        } as Response;

        jest.spyOn(microserviceFetch, 'fetch').mockResolvedValueOnce(res);

        let result: any;
        try {
            result = await ipaApiclient.getVoicevendorstatus('corr-4', ());
        }catch {
            // expect error
        }

        expect(result).toBeUndefined();
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 61. `InsuranceApp/src/utils/__test__/MemoryCache.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/MemoryCache.test.ts" type=".ts" size="789" lines="24" chars="789" startLine="21487" endLine="21514" -->
```ts
import { ONE_DAY_MILLIS } from '../Constants.js';
import { MemoryCache } from '../MemoryCache.js';

describe('MemoryCache Test Cases', () => {
    test('Simple tests', () => {
        const cache = new MemoryCache();
        let v = cache.getCachedValue('some-key');
        expect(v).toBeUndefined();
        cache.cacheValue('some-key', 'some-value');
        v = cache.getCachedValue('some-key');
        expect(v).toBe('some-value');
    });

    test('Cached value is stale', () => {
        const cache = new MemoryCache();

        const threeDaysAgo = new Date(new Date().getTime() - 3 * ONE_DAY_MILLIS);
        cache.cacheValue('some-key', 'some-value', threeDaysAgo.getTime());

        const v = cache.getCachedValue('some-key');
        expect(v).toBeUndefined();
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 62. `InsuranceApp/src/utils/__test__/MicroserviceFetch.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/MicroserviceFetch.test.ts" type=".ts" size="763" lines="22" chars="763" startLine="21520" endLine="21545" -->
```ts
import { v4 as uidv4 } from 'uuid';
import microserviceFetch from '../MicroserviceFetch.js';

describe('MicroserviceFetch Test Cases', () => {
    const mockFetch = fetch as jest.MockedFunction<typeof fetch>;
    mockFetch.mockResolvedValue({ ok: true } as Response);

    test('Fetch - Happy Path', async () => {
        const response = await microserviceFetch.fetch(uidv4(), 'url', 'tenantId', 'jwt',
   efined);
        expect(response.ok).toBeTruthy();
        expect(mockFetch).toHaveBeenCalled();
    });

    test('Post - Happy Path', async () => {
        const response = await microserviceFetch.post(uuidv4(), 'url', 'tenantId', 'jwt', undefined);

        expect(response.ok).toBeTruthy();
        expect(mockFetch).toHaveBeenCalled();
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 63. `InsuranceApp/src/utils/__test__/NotificationContext.test.ts`
   - CODESCAN FILE START path="InsuranceApp/src/utils/  test  /NotificationcContext.test.ts"
<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/NotificationContext.test.ts" type=".ts" size="1230" lines="43" chars="1230" startLine="21551" endLine="21597" -->
```ts
import { notificationContext, notificationEventTypes } from '../NotificationContext.js';
import type { RequestContext } from '../RequestContext.js';

describe('NotificationcContext Test Cases', () => {
    test('Successful register and invokation of listener', async () => {
        const cacheContext = new Map<string, any>();

        const invocations = [];

        notificationContext.addListener(
            notificationEventTypes.InsuranceAppCreated,
            async ()=> {
                invocations.push(1);
            },
            cacheContext
        );

        notificationContext.addListener(
            notificationEventTypes.InsuranceAppCreated,
            async ()=> {
                invocations.push(2);
            },
            cacheContext
        );

        notificationContext.addListener(
            'SomeOtherEventType',
            async ()=> {
                invocations.push(3);
            },
            cacheContext
        );

        await notificationContext.notify(
            {} as RequestContext,
            notificationEventTypes.InsuranceAppCreated,
            cacheContext
        );

        expect(JSON.stringify(invocations)).toBe(JSON.stringify([1, 2]));
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 64. `InsuranceApp/src/utils/__test__/ProductConfigUtils.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/ProductConfigUtils.test.ts" type=".ts" size="5760" lines="166" chars="5760" startLine="21603" endLine="21772" -->
```ts
import { logger } from 'cmfg-dlx-common';
import type { ProductSpecification } from '../ProductConfigUtils.js';
import { productConfigUtils } from '../ProductConfigUtils.js';

describe("ProductConfigUtils Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });
    test('createMapOfSpecificationValues - Fails due to exception being thrown'. () => {
    test('createMapOfSpecificationValues - Fails due to exception being thrown', () => {
        const mockErrorLogger = jest.spyOn(logger, 'error').mockImplementation();
        const mockProductConfig = {} as ProductSpecification;

        const result =productConfigUtils.createMapOfSpecificationValues(JSON.stringify(mockProductConfig));

        expect(result).toBeNull();
        expect(mockErrorLogger).toHaveBeenCalledTimes(1);
        expect(mockErrorLogger).toHaveBeenCalledWith(
            expect.stringContaining('could not parse the core product specification JSOn')
        );
    });

    test('createMapOfSpecificationValues - Succeeds', () => {
        const settingCode = 'DLX-PURPOSE-CONSOLIDATING-DEBT';
        const mockProductConfig = {
            sections: [
                {
                    settings: [
                        {
                            settingCode,
                            valueType: 'boolean',
                            value: true,
                        },
                    ],
                },
            ],
        } as ProductSpecification;

        const result =productConfigUtils.createMapOfSpecificationValues(JSON.stringify(mockProductConfig));

        expect(result.size).toBe(1);
        expect(result.has(settingcode).toBeTruthy());
        expect(result.get(settingCode).toBe('true');
    });

    test('createMapOfSpecificationValuesForSection - Fails due to exception being thrown', () "
        const mockErrorLogger = jest.spyOn(logger, 'error').mockImplementation();
        const mockProductConfig = {} as ProductSpecification;

        const result = productConfigUtils.createMapOfSpecificationValuesForSection(
            JSON.stringify(mockProductConfig).
            'SETUP
        );

        expect(result).toBeNull();
        expect(mockErrorLogger).toHaveBeenCalledTimes(1);
        expect(mockErrorLogger).toHaveBeenCalledWith(
            expect.stringContaining('could not parse the core product specification JSOn')
        );
    });

    test('createMapOfSpecificationValuesForSection - Succeeds', () => {
        const sectionCode = 'SETUP';
        const settingCode = 'DLX-PURPOSE-CONSOLIDATING-DEBT';
        const mockProductConfig = {
            sections: [
                {
                    sectionCode,
                    settings: [
                        {
                            settingCode,
                            valueType: 'boolean',
                            value: true,
                        },
                    ],
                },
            ],
        } as ProductSpecification;

        const result = productConfigUtils.createMapOfSpecificationValuesForSection(
            JSON.stringify(mockProductConfig).
            sectionCode
        );

        expect(result.size).toBe(1);
        expect(result.has(settingcode).toBeTruthy());
        expect(result.get(settingcode).toBe('true');
    });

    // test("getlosSystemId - returns correct value", () => {
    //   const sectionCode = "SETUP";
    //   const settingCode = "DLX-PURPOSE-CONSOLIDATING-DEBT";
    //   const mockProductConfigMeridianLink = {
    //     sections:[
    //       {
    //         sectionCode: "INTEGRATIONS",
    //         settings: [
    //           {
    //             settingCode: "INTEGRATIONS-LOS",
    //             valueType: "code",
    //             value: "MeridianLink",
    //             displayvValue: "Meridian Link",
    //           },
    //         ],
    //       },
    //     ],
    //   } as ProductSpecification;

    //   const mockProductConfigAllegro = {
    //     sections:[
    //       {
    //         sectionCode: "INTEGRATIONS",
    //         settings: [
    //           {
    //             settingCode: "INTEGRATIONS-LOS",
    //             valueType: "code",
    //             value: "Allegro",
    //             displayValue: "Allegro",
    //           },
    //         ],
    //       },
    //     ],
    //   } as ProductSpecification;
    //   const mockProductConfigOrigence = {
    //     sections:[
    //       {
    //         sectionCode: "INTEGRATIONS",
    //         settings: [
    //           {
    //             settingCode: "INTEGRATIONS-LOS",
    //             valueType: "code",
    //             value: "ORIGENCE",
    //             displayValue: "Origence",
    //           },
    //         ],
    //       },
    //     ],
    //   } as ProductSpecification;
    //   const mockProductConfigFallback = {
    //     sections:[
    //       {
    //         sectionCode: "INTEGRATIONS",
    //         settings: [
    //           {
    //             settingCode: "INTEGRATIONS-LOS",
    //             valueType: "code",
    //             value:"",
    //             displayValue: "",
    //           },
    //         ],
    //       },
    //     ],
    //   } as ProductSpecification;

    //   const resultML = productConfigUtils.getLosSystemId(mockProductConfigMeridianLink);
    //   const resultAL = productConfigUtils.getLosSystemId(mockProductConfigAllegro);
    //   const resultOrigence = productConfigUtils.getLosSystemId(mockProductConfigOrigence);
    //   const resultFB = productConfigUtils.getLosSystemId(mockProductConfigFallback);

    //   expect(resultmL).toBe("TruStage"):
    //   expect(resultAL).toBe("Allegro");
    //   expect(resultOrigence).toBe("Origence");
    //   expect(resultFB).toBe("TruStage"):
    // /);
});

```
<!-- CODESCAN_FILE_END -->

---

### 65. `InsuranceApp/src/utils/__test__/ProductTypes.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/ProductTypes.test.ts" type=".ts" size="2625" lines="67" chars="2625" startLine="21778" endLine="21848" -->
```ts
import { ProductInfo } from '../../models/components/ProductInfo.js';
import { InsuranceApplication } from '../../models/InsuranceApp.js';
import {
    InsuranceProductCode,
    matchesInsuranceProductCode,
    matchesSITERMProductCode,
    matchesTAWLProductCode,
    productMatchesTypes,
    productMatchesType,
    productSubtypes,
    productTypes,
} from '../ProductTypes.js';

describe("ProductTypes Test Cases', () => {
    const createInsuranceApp = (type: string, subtype: string): InsuranceApplication => {
        const insuranceApp = new InsuranceApplication();
        insuranceApp.coreProduct = new ProductInfo();
        insuranceApp.coreProduct.type = type;
        insuranceApp.coreProduct.subtype = subtype;

        return insuranceApp;
    };

    test('Type/subtype matches from set', () => {
        expect(
            productMatchesTypes(createInsuranceApp(productTypes.Life, productSubtypes.Term), productTypes.Life, [
                productTypes.Life,
                productSubtypes.Term,
            ]]
        ).toBe(true);
        expect(
            productMatchesTypes(createInsuranceApp(productTypes.Life, productSubtypes.GAWL), [
                productTypes.Life,
                productSubtypes.Whole,
            ]]
        ).toBe(false);
        expect(productMatchesType(createInsuranceApp(productTypes.Life, productSubtypes.GAWL), productTypes.Life).toBe(
            true
        );
        expect(
            productMatchesType(
                createInsuranceApp(productTypes.Life, productSubtypes.GAWL),
                productTypes.Life,
                productSubtypes.GAWL
            )
        ).toBe(true);
        expect(
            productMatchesType(
                createInsuranceApp(productTypes.Life, productSubtypes.Term),
                productTypes.Life,
                productSubtypes.GAWL
            )
        ).toBe(false);
    });

    test('matches only complete product codes', () => {
        expect(matchesSITERMProductCode( !nsuranceProductCode.SITERM_B1)).toBe(true);
        expect(matchesSITERMProductCode( !nsuranceProductCode.SITERM_B2)).toBe(true);
        expect(matchesSITERMProductCode('2016 SITERM80 EXTRA')).toBe(false);
        expect(matchesSITERMProductCode('SITERM')).toBe(false);
        expect(matchesTAWLProductCode( !nsuranceProductCode.TAWL)).toBe(true);
        expect(matchesTAWLProductCode( !nsuranceProductCode.TAWL_2_O)).toBe(true);
        expect(matchesTAWLProductCode('PREFIX 2020 MSIWLALB')).toBe(false);
        expect(matchesInsuranceProductCode(' 2016 SITERM80 ', InsuranceProductCode.SITERM_B1)).toBe(false);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 66. `InsuranceApp/src/utils/__test__/RequestCache.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/RequestCache.test.ts" type=".ts" size="1499" lines="39" chars="1499" startLine="21854" endLine="21896" -->
```ts
import { requestCache } from '../RequestCache.js';

describe('RequestCache Test Cases', () => {
    test('Simple test case', () => {
        const map = new Map<string, any>();

        let cachedValue = requestCache.getCachedResponse<any>(
            'corrId',
            'someRequestType',
            { someRequestField: 1 },
            map
        );
        expect(cachedValue).toBe(undefined);

        requestCache.cacheResponse('corrId', 'someRequestType', { someResponseField: 1 }, {someRequestField: 1 }, map);

        cachedValue = requestCache.getCachedResponse<any>('corrId', 'someRequestType', {someRequestField: 1 }, map);
        expect(JSON.stringify(cachedValue)).toBe(JSON.stringify({ someResponseField: 1 }));
    });

    test('Request cache returns undefined if request JSON is different', () => {
        const map = new Map<string, any>();

        requestCache.cacheResponse('corrId', 'someRequestType', { someResponseField: 1 }, {someRequestField: 1 }, map);

        let cachedValue = requestCache.getCachedResponse<any>(
            'corrId',
            'someRequestType',
            { someRequestField: 1 },
            map
        );
        expect(JSON.stringify(cachedValue)).toBe(JSON.stringify({ someResponseField: 1 }));

        // change request body structure (value is now 2)
        cachedValue = requestCache.getCachedResponse<any>('corrId', 'someRequestType', {someRequestField: 2 }, map);
        expect(cachedValue).toBe(undefined);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 67. `InsuranceApp/src/utils/__test__/SimpleMap.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/SimpleMap.test.ts" type=".ts" size="577" lines="23" chars="577" startLine="21902" endLine="21928" -->
```ts
import { SimpleMap } from '../SimpleMap.js';

   cribe('SimpleMap Test Cases', () => {
    test('PopUlate and test map'. () => {
        const map = new SimpleMap(
            new Map([
                ['k1', 'v1'],
                ['k2',''v2'],
            ]]
        );

        expect(map.has('k1')).toBe(true);
        expect(map.has('k3')).toBe(false);

        expect(map.get('k1')).toBe('v1');
        expect(map.get('k3')).toBe(undefined);

        map.delete('k2');
        expect(map.has('k2')).toBe(false);
        expect(map.get('k2')).toBe(undefined);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 68. `InsuranceApp/src/utils/__test__/TemplateTokenUtils.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/TemplateTokenUtils.test.ts" type=".ts" size="4120" lines="98" chars="4120" startLine="21934" endLine="22035" -->
```ts
import { v4 as uuid } from 'uid';
import { logger } from 'cmfg-dlx-common';
import type { TokenSubstitution } from '../TemplateTokenUtils.js';
import { extractTokenSubsFromTemplateSpec, replaceSegmentTextTokens } from '../TemplateTokenUtils.js';

describe('TemplateTokenUtils test cases', () => {
    test('Successful create token substitutions map', () => {
        const templateSpec = JSON.stringify({
            tokenSubstitutions: [
                { token: "FirstToken', replacement: 'FirstReplacement' },
                { token: 'SecondToken', replacement: 'SecondReplacement' },
            ],
        });

        const tokenSubstitutions: TokenSubstitution[] -extractTokenSubsFromTemplateSpec(uuid(), templateSpec);

        expect(tokenSubstitutions.length).toBe(2);
        expect(tokenSubstitutions[0].token).toBe("FirstToken');
        expect(tokenSubstitutions[0].replacement).toBe('FirstReplacement');
        expect(tokenSubstitutions[1].token).toBe('SecondToken');
        expect(tokenSubstitutions[1].replacement).toBe('SecondReplacement');
    });

    test('Token substitutions are unspecified', () => {
        const templateSpec = JSON.stringify({
            sections: [],
        });

        const tokenSubstitutions: TokenSubstitution[] -extractTokenSubsFromTemplateSpec(uuid(), templateSpec);

        expect(Array.isArray(tokenSubstitutions)).toBe(true);
        expect(tokenSubstitutions.length).toBe(0);
    });

    test('Template Spec is unspecified', () => {
        const tokenSubstitutions: TokenSubstitution[] -extractTokenSubsFromTemplateSpec(uuid(), undefined);

        expect(Array.isArray(tokensubstitutions).toBe(true);
        expect(tokenSubstitutions.length).toBe(0);
    });

    test('Template Spec is invalid', () => {
        const spyErrorLogger = jest.spyOn(logger, 'error');

        const tokenSubstitutions: TokenSubstitution[] -extractTokenSubsFromTemplateSpec(uuid(), '{');

        expect(spyErrorLogger).toHaveBeencCalledwith(
            expect.stringContaining('not properly formatted').
            expect.anything()
        );
        expect(Array.isArray(tokensubstitutions).toBe(true);
        expect(tokenSubstitutions.length).toBe(0);
    });

    test('Template Spec contains invalid tokenSubstitutions', () => {
        const templateSpec = JSON.stringify({ tokenSubstitutions: 'A Token' });

        const spyErrorLogger = jest.spyOn(logger, 'error');

        const tokenSubstitutions: TokenSubstitution[] -extractTokenSubsFromTemplateSpec(uuid(), templateSpec);

        expect(spyErrorLogger).toHaveBeencCalledwith(
            expect.stringContaining('not properly formatted').
            expect.anything()
        );
        expect(Array.isArray(tokenSubstitutions)).toBe(true);
        expect(tokenSubstitutions.length).toBe(0);
    });

    test('Successful token substitutions', () => {
        let segmentJSON =
            'First replacement: [FirstToken], second replacement: [SecondToken], third replacement: [secondtoken]';
        let confirmationExpositionJSON = 'Second replacement: [SecondToken], first replacement: [FirstToken]';

        const tokenSubstitutions: TokenSubstitution[] = [
            { token: 'FirstToken', replacement: 'FirstReplacement' },
            { token: 'SecondToken', replacement: 'SecondReplacement' },
        ];

        segmentJSON = replaceSegmentTextTokens(segmentJSON, tokenSubstitutions);
        confirmationExpositionJSON = replaceSegmentTextTokens(confirmationExpositionJSON, tokenSubstitutions);

        expect(segmentJSON).toBe(
            'First replacement: FirstReplacement, second replacement: SecondReplacement, third replacement: SecondReplacement'
        );
        expect(confirmationExpositionJSON).toBe(
            'Second replacement: SecondReplacement, first replacement: FirstReplacement'
        );
    });

    test('Replace Tokens with undefined substitutions', () => {
        const originalText = 'example [FirstToken] text';
        const newText = replaceSegmentTextTokens(originalText, undefined);

        expect(newText).toEqual(originalText);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 69. `InsuranceApp/src/utils/__test__/TermLifeAAHealthQuestions.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/TermLifeAAHealthQuestions.test.ts" type=".ts" size="1222" lines="21" chars="1222" startLine="22041" endLine="22065" -->
```ts
import { AppExperience } from '../../models/AppExperience.js';
import { InsuranceProductCode } from '../ProductTypes.js';
import { isTermLifeAaRawQuestions } from '../TermLifeAAHealthQuestions.js';
   cribe('isTermLifeAaRawQuestions', () => {
describe('isTermLifeAaRawQuestions', () => {
    test('uses raw health questions for SITERM codes when the experience is AA', () => {
        expect(isTermLifeAaRawQuestions( !nsuranceProductCode.SITERM_B1, AppExperience.AGENT_ASSISTED)).toBe(true);
        expect(isTermLifeAaRawQuestions( !nsuranceProductCode.SITERM_B2, AppExperience.AGENT_ASSISTED)).toBe(true);
        expect(isTermLifeAaRawQuestions('2016 SITERM80 EXTRA', AppExperience.AGENT_ASSISTED)).toBe(false);
    });

    test('keeps standard health questions for SITERM codes when the experience is DTC', () => {
        expect(isTermLifeAaRawQuestions( !nsuranceProductCode.SITERM_B1, AppExxperience.DIRECT_TO_CONSUMER).toBe(false);
        expect(isTermLifeAaRawQuestions( !nsuranceProductCode.SITERM_B2, AppExxperience.DIRECT_TO_CONSUMER).toBe(false);
    });

    test('does not change other products', () => {
        expect(isTermLifeAaRawQuestions( !nsuranceProductCode.TAWL_2_O, AppExperience.AGENT_ASSISTED)).toBe(false);
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 70. `InsuranceApp/src/utils/__test__/TokenManagementApiClient.test.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/__test__/TokenManagementApiClient.test.ts" type=".ts" size="1580" lines="56" chars="1580" startLine="22071" endLine="22130" -->
```ts
import microserviceFetch from '../MicroserviceFetch.js';
import { tokenManagementApiClient } from '../TokenManagementApiClient.js';

describe('TokenManagementApiClient Test Cases', () => {
    process.env.TOKEN_MANAGEMENT_SERVICE_URL = 'http://token-mgmt.com';

    afterEach(() => {
        jest.clearAllMocks();
        jest.resetAllMocks();
    });

    test('refreshAccessToken - success', async () => {
        const respJSON = {
            payload: {
                accessToken: 'new-access-token',
                refreshToken: 'new-refresh-token',
            },
        } as any;
        const res = {
            ok: true,
            status: 200,
            json: () => respJSON,
        } as Response;

        jest.spyOn(microserviceFetch, 'post').mockResolvedValueOnce(res);

        const result = await tokenManagementApiClient.refreshAccessToken('corr-id', 'refresh-token');

        expect(result).toEqual(respJSON.payload);
    });

    test('refreshAccessToken - fail', async () => {
        const respJSON = {
            result: {
                errors: ['Unauthorized'],
            },
        } as any;
        const res = {
            ok: false,
            status: 401,
            json: () => respJSON,
        } as Response;

        jest.spyOn(microserviceFetch, 'post').mockResolvedValueOnce(res);

        let result: any;
        try {
            result = await tokenManagementApiClient.refreshAccessToken('corr-id', 'refresh-token');
        } catch {
            // do nothing
        }

        expect(result).toBeUndefined();
    });
});

```
<!-- CODESCAN_FILE_END -->

---

### 71. `InsuranceApp/src/utils/AgentAppUtils.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/AgentAppUtils.ts" type=".ts" size="2872" lines="65" chars="2872" startLine="22136" endLine="22204" -->
```ts
import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { getCorrelationId, logger, internalJwtHttpContextkey } from 'cmfg-dlx-common';

import httpContext from 'express-http-context';
import type { LogData } from '../models/LogData.js';
import { isNonProdStartAppEnv } from './Constants.js';
   ort type { Tenant } from './DlxTenantApiClient.js';
   ort { dlxTenantApiClient } from './DlxTenantApiClient.is':

export const getAgentDetailsFromToken = async (
    isNonProd: boolean,
    logData: LogData
): Promise<{ agentId: string | undefined; orgContractNumber: string | undefined }> => {
    let nonProdContext = {};
    try {
        // since authorization middleware will have already validated and decoded the token, weneed only retrieve it from httpcontext
        const jwt = httpContext.get(internalJwtHttpContextkey);
        logger.debug(`DEBUG: Agent JWT - ${jwt}`, logData);

        const issuer = process.env.TOKEN_MANAGEMENT_ISSUER;
        nonProdContext = isNonProd ? { internalJwtExists: !!jwt, expectedIssuer: issuer.actualIssuer: jwt.iss }: ();
        const agentId = jwt.sub;
        const orgContractNumber = jwt.partnerContractNumber;
        logger.info('Extracted user (sub) from Authorization JWT!', {
            agent: agentId,
            partnerOrgContractNumber: orgContractNumber,
        });
        return { agentId, orgContractNumber };
    } catch (err: any) {
        logger.warn("WARN - Failed while extracting JWT', {
            ...nonProdContext,
            ...logData,
            errMessage: err.message,
        });
        return { agentId: undefined, orgContractNumber: undefined };
    }
};

// Helper to extract agentId and orgContractNumber from request
export const getRequestContext = async (req: MicroserviceRequest, res: MicroserviceResponse): Promise<LogData> => {
    const correlationId = getCorrelationId(req, res);
    const env = process.env.START_APP_ENV?.toLocaleUpperCase();
    const isNonProd = isNonProdStartAppEnv(env);
    const logData: LogData = { correlationId, env, isNonProd };

    const tenantIdOrContract = req.header('X-TENANT-ID') ?? 'TRUSTAGE'; // optional, if not defined, use "TruStage" tenant
    const tenant: Tenant I null = await dlxTenantApiClient.getTenant(correlationId, tenantIdOrContract, logData);

    if (tenant) {
        logData.tenantId = tenant.id;
        logData.schema = tenant.tenantSchema;
        logData.contractNumber = tenant.contractNumber;
        logData.tenantLegalName = tenant.legalName;
        logData.tenantDefaultZip = tenant.defaultZipCode;
    }

    // extract agentId and orgContractNumber from JWT if provided
    const { agentId, orgContractNumber } = await getAgentDetailsFromToken(isNonProd, logData);

    logData.agentId = agentId;
    logData.orgContractNumber = orgContractNumber;

    return logData;
};

```
<!-- CODESCAN_FILE_END -->

---

### 72. `InsuranceApp/src/utils/AppLanguageUtils.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/AppLanguageUtils.ts" type=".ts" size="5613" lines="116" chars="5613" startLine="22210" endLine="22329" -->
```ts
/* eslint-disable max-classes-per-file, class-methods-use-this */
import { logger } from 'cmfg-dlx-common';
import { readAppLanguageRecords } from '../repositories/AppLanguageRepo.js';
import type { AppLanguageRecord } from '../models/AppLanguageRecord.js';

// record for an in-memory cache, keeps the array of language records, and a timestamp (milliseconds since epoch)
class AppLanguageCacheRecord {
    public appLanguageRecords?: AppLanguageRecord[];

    public lastReadMilliSeconds: number;

    constructor(appLanguageRecords: AppLanguageRecord[], lastReadMilliSeconds: number) {
        this.appLanguageRecords = appLanguageRecords;
        this.laStReadMilliSeconds = iastReadMilliSeconds:
    }
}

// in-memory cache of language record sets for a specific usage-product
const appLanguageRecordCache = new Map<string, AppLanguageCacheRecord>();
const MAX_APP_LANG_CACHE_AGE = 60 * 6000; // reread from DB if cache entry is over 60 minutes 01d

class AppLanguageUtils {
    // get the Application Language for a specific usage, product, and state. returns undefinedif non found
    public getAppLanguage = async (
        correlationId: string,
        usageCode: string,
        productCode: string,
        state: string
    ): Promise<string | undefined> => {
        const uppercaseStateAbbr = state?.trim().toLocaleUpperCase(); // make sure the state's 2-letter abbreviation is in uppercase
        let appLanguageRecords: AppLanguageRecord[] I undefined;
        const nowMilliSeconds = new Date().getTime();
        const cacheKey = `${usageCode}-${productCode}`;

        // first check if we already have the needed language record set
        const appLanguageCacheRecord = appLanguageRecordCache.get(cacheKey);
        if (undefined !== appLanguageCacheRecord) {
            logger.debug('getAppLanguage - found cache record', { correlationId, cachekey, usageCode, productCode });
            if (nowMilliSeconds - appLanguageCacheRecord.lastReadMilliSeconds < MAX_APP_LANG_CACHE_AGE) {
                appLanguageRecords = appLanguageCacheRecord.appLanguageRecords;
                logger.debug('getAppLanguage - cache record still valid', {
                    correlationId,
                    cacheKey,
                    usageCode,
                    productCode,
                });
            }
        }

        // if no cached record set
        if (undefined === appLanguageRecords) {
            // read all the Application language records from the database for the usage code and product code provided
            logger.debug('getAppLanguage - read records from DB', { correlationId, usageCode, productCode });
            appLanguageRecords = await readAppLanguageRecords(correlationId, usageCode, productCode);
            if (undefined !== appLanguageRecords) {
                // save records read from database in cache with current timestamp
                const cacheRec = new AppLanguageCacheRecord(appLanguageRecords, nowMilliSeconds);
                appLanguageRecordCache.set(cachekey, cacheRec);
                logger.debug('getAppLanguage - save DB records to cache', {
                    correlationId,
                    cacheKey,
                    usageCode,
                    productCode,
                });
            }
        }

        // if we have a set of records, from cache or DB, scan to find language for state specified
        if (undefined !== appLanguageRecords) {
            let defaultLanguage: AppLanguageRecord I undefined;
            let overrideLanguage: AppLanguageRecord I undefined;
            logger.debug('getAppLanguage - scanning records', {
                correlationId,
                recordCnt: appLanguageRecords.length,
                usageCode,
                productCode,
                state: uppercaseStateAbbr,
            });
            appLanguageRecords.forEach((rec) => {
                if (rec.statesList =-- ***) {
                    defaultLanguage = rec; // records for statelist of "*" are default, used for all states unless an override record is defined
                    logger.debug('getAppLanguage - default record found', {
                        correlationId,
                        usageCode,
                        productCode,
                        state: uppercaseStateAbbr,
                    });
                } else if (rec.statesList.indexOf(uppercaseStateAbbr) >= 0) {
                    overridelanguage = rec; // records containing the state's 2-letter uppercase abbreviation in a comma separated list contain override language to use for that state
                    logger.debug('getAppLanguage - override record found', {
                        correlationId,
                        usageCode,
                        productCode,
                        state: uppercaseStateAbbr,
                        statelist: rec.statesList,
                    });
                }
            });
            if (undefined !== overrideLanguage) {
                return overrideLanguage.appLanguage; // return language from state specific override record found
            }
            if (undefined !== defaultLanguage) {
                return defaultlanguage.appLanguage; // no state override found so return language from default record, if any
            }
        }
        logger.warn("WARN - getAppLanguage no record found', {
            correlationId,
            usageCode,
            productCode,
            state: uppercaseStateAbbr,
        });
        return undefined;
    };
}
export const appLanguageUtils = new AppLanguageUtils();

```
<!-- CODESCAN_FILE_END -->

---

### 73. `InsuranceApp/src/utils/AsyncUtils.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/AsyncUtils.ts" type=".ts" size="292" lines="11" chars="292" startLine="22335" endLine="22349" -->
```ts
export const asyncSome = async (arr, predicate) => {
    // eslint-disable-next-line no-restricted-syntax
    for (const e of arr) {
        // eslint-disable-next-line no-await-in-loop
        if (await predicate(e)) {
            return true;
        }
    }
    return false;
};

```
<!-- CODESCAN_FILE_END -->

---

### 74. `InsuranceApp/src/utils/AuthorizationUtils.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/AuthorizationUtils.ts" type=".ts" size="2350" lines="62" chars="2350" startLine="22355" endLine="22420" -->
```ts
import type { InternalJwt, MicroserviceRequest } from 'cmfg-dlx-common';
import { internalJwtHttpContextkey } from 'cmfg-dlx-common';
import httpContext from 'express-http-context';
   ort interface IConsumerIdentifiers {
export interface IConsumerIdentifiers {
    memberNumber?: string;
    tokenizedMemberNumber?: string;
    tokenizedConsumerTaxId?: string;
    consumerId?: string;
}

export const getJwt = (req: MicroserviceRequest): string => {
    const authHeader = req.header('Authorization') || '*;
    const accessTokenMatch = /bearer (.+)/i.exec(authHeader);
    if (undefined I=- accessTokenMatch && accessTokenMatch !== null) {
        return accessTokenMatch[1];
    }
    return null;
};

export const isConsumerRole = (): boolean => {
    const internalJwt: InternalJwt = httpContext.get(internalJwtHttpContextkey);
    const role = internalJwt ? internalJwt.role : undefined;
    return role === 'Consumer';
};

export const isInsuranceOfficerRole = (): boolean => {
    const internalJwt: InternalJwt = httpContext.get(internalJwtHttpContextkey);
    const role = internalJwt ? internalJwt.role : undefined;
    return role === 'Loan Officer';
};

export const getTenantIdFromJwt = (): string => {
    const internalJwt: InternalJwt = httpContext.get(internalJwtHttpContextkey);
    return internalJwt ? internalJwt.tenantId : null;
};

export const getConsumerIdFromJwt = (): string => {
    const internalJwt: InternalJwt = httpContext.get(internalJwtHttpContextkey);
    return internalJwt ? internalJwt.consumerId : null;
};

export const getRoleFromJwt = (): string => {
    const internalJwt: InternalJwt = httpContext.get(internalJwtHttpContextkey);
    return internalJwt ? internalJwt.role : undefined;
};

export const getUserFromJwt = (): string => {
    const internalJwt: InternalJwt = httpContext.get(internalJwtHttpContextkey);
    return internalJwt ? internalJwt.sub : undefined;
};

export const getSchemaFromjwt = (): string => {
    const internalJwt: InternalJwt = httpContext.get(internalJwtHttpContextkey);
    return internalJwt ? internalJwt.tenantSchema : undefined;
};

export const getContractNumberFromJwt = (): string => {
    const internalJwt: InternalJwt = httpContext.get(internalJwtHttpContextkey);
    return internalJwt ? internalJwt.tenantContractNumber : undefined;
};

```
<!-- CODESCAN_FILE_END -->

---

### 75. `InsuranceApp/src/utils/BillingUtility.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/BillingUtility.ts" type=".ts" size="1292" lines="29" chars="1292" startLine="22426" endLine="22458" -->
```ts
/**
 * Compares two billing frequency strings to determine if they represent the same
 * billing frequency. Handles synonym matching across CEQ and CAS systems
 * (e.g., 'quarterly' and 'quarter' are considered equal).
 * Expects lower case inputs. Unknown frequencies default to monthly comparison.
 *
 * @param frequencyOne - The first billing frequency string to compare.
 * @param frequencyTwo - The second billing frequency string to compare.
 * @returns true if both frequencies represent the same billing period, false otherwise.
 */
export function isFrequencyEqual(frequencyOne: string, frequencyTwo: string): boolean {
    switch (frequencyone) {
        case 'quarter':
        case 'quarterly':
            return frequencyTwo === 'quarter' || frequencyTwo === 'quarterly';
        case 'semiannual':
        case 'semiannually':
        case 'semi-annually':
            return frequencyTwo === 'semiannual' || frequencyTwo === 'semiannually' Il
        case 'annual':
        case 'annually':
            return frequencyTwo === 'annual' || frequencyTwo === 'annually';
        case 'monthly':
        case 'month':
        default:
            return frequencyTwo === 'monthly' || frequencyTwo === 'month';
    }
}

```
<!-- CODESCAN_FILE_END -->

---

### 76. `InsuranceApp/src/utils/CaptchaUtils.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/CaptchaUtils.ts" type=".ts" size="6000" lines="167" chars="6000" startLine="22464" endLine="22634" -->
```ts
import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
   ort { ApiError, logger, responseBuilder } from 'cmfg-dlx-common';
   ort { protos, RecaptchaEnterpriseServiceClient } from '@google-cloud/recaptcha-enterprise':
import type { InsuranceApplication } from '../models/InsuranceApp.js';
import type { LogData } from '../models/LogData.js';
import { insuranceAppRepo } from '../repositories/InsuranceAppRepo.js';
import { responseBuilderWithAppResult } from './ResponseBuilderWithAppResult.js';
import { AppResult, appResultCode } from '../models/AppResult.js';
import keyVaultService from '../services/KeyVaultService.js';
import { AppExperience } from '../models/AppExperience.js';
import type { CaptchaAction } from '../models/CaptchaAction.js';

const isMicroserviceResponse = (res: any): res is MicroserviceResponse => {
    return res?.getHeader !== undefined;
};

export interface CaptchaSettings {
    siteKey: string;
    projectName: string;
}

export interface CaptchaAssessment {
    passed: boolean;
}

export const getCaptchaSettings = (): CaptchaSettings => ({
    siteKey: process.env.RECAPTCHA_SITE_KEY || '*,
    projectName: process.env.RECAPTCHA_PROJECT_NAME IIl '',
});

/**
 * Assess the reCAPTCHA token against the Google reCAPTCHA Enterprise API.
 */
export const assessCaptcha = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse,
    expectedAction: CaptchaAction,
    logData: LogData = {}
): Promise<CaptchaAssessment I MicroserviceResponse> => {
    const { sitekey, projectName } = getCaptchaSettings();

    let token = req.headers['x-captcha-token'];
    if (typeof token === 'object') {
        [token] = token; // If it's an array, take the first element
    }
    if ( !token) {
        logger.warn('assessCaptcha - No reCAPTCHA token provided', {
            ...logData,
        });
        return responseBuilder.BadRequest(res, [
            new ApiError('ERR_MISSING_CAPTCHA_TOKEN', 'No reCAPTCHA token provided'),
        ]);
    }

    const apikey = await keyVaultService.getRecaptchaapikey();
    if (!apikey || !projectName) {
        logger.warn('assessCaptcha - reCAPTCHA API key or parent project not configured', {
            projectName,
            apikeyDefined: !!apiKey,
            ...logData,
        });
        return responseBuilder.InternalServerError(res);
    }
    let assessment: protos.google.cloud.recaptchaenterprise.v1.IAssessment;

    const recaptchaClient = new RecaptchaEnterpriseServiceClient({
        apikey,
    });

    try {
        const response = await recaptchaClient.createAssessment({
            parent: projectName,
            assessment: {
                event: {
                    token,
                    sitekey,
                    expectedAction,
                },
            },
        });
        [assessment] = response;
    } catch (error) {
        logger.warn('assessCaptcha - reCAPTCHA API returned error', {
            error,
            ...logData,
        });
        return responseBuilder.InternalServerError(res);
    }

    const { tokenProperties } = assessment;
    if (tokenProperties?.valid !== true || tokenProperties.action !== expectedAction) {
        logger.warn('assessCaptcha - reCAPTCHA token invalid or action mismatch', {
            tokenValid: tokenProperties?.valid,
            invalidReason: tokenProperties?.invalidReason,
            action: tokenProperties?.action,
            expectedAction,
            ...logData,
        });
        return { passed: false };
    }

    const challenge = assessment.riskAnalysis?.challenge;
    if(
        challenge === 'FAILED' Il
        challenge === protos.google.cloud.recaptchaenterprise.v1.RiskAnalysis.Challenge.FAILED
    ) {
        logger.warn('assessCaptcha - reCAPTCHA challenge failed', {
            ...logData,
        });
        return { passed: false };
    }

    logger.info('assessCaptcha - reCAPTCHA API assessment result', {
        riskAnalysis: assessment.riskAnalysis.
        ...logData,
    });

    return {
        passed: true,
    };
};

export const checkCaptcha = async (
    corrId: string,
    req: MicroserviceRequest,
    res: MicroserviceResponse,
    appExperience: AppExperience,
    activity: CaptchaAction,
    insuranceApp: InsuranceApplication I undefined,
    logData: LogData
    // eslint-disable-next-line consistent-return
): Promise<MicroserviceResponse I void> => {
    if (process.env.RECAPTCHA_BYPASS === 'true') {
        logger.warn(`WARN - ${activity} - captcha validation bypassed by configuration`, logData);
        return undefined;
    }
    if (appExperience !== AppExperience.AGENT_ASSISTED) {
        const schema = logData.schema as string;
        const user = (logData.agentId as string) ?? 'TruStage';

        const assessmentResult = await assessCaptcha(req, res, activity, logData);
        if (isMicroserviceResponse(assessmentResult)) {
            return assessmentResult;
        }
        if (!assessmentResult.passed) {
            // return a generic error response, should not be obvious the failure is due to a captcha
            const appResult = new AppResult(appResultCode.RC_CAPTCHA_FAIL);
            logger.warn(`WARN - ${activity} - captcha failed`, logData);
            if (insuranceApp) {
                // eslint-disable-next-line no-param-reassign
                insuranceApp.resultCode = appResult.code;
                await insuranceAppRepo.updateInsuranceAppResultCodeAsync(
                    corrId,
                    schema,
                    insuranceApp.insuranceAppId,
                    insuranceApp.resultCode,
                    insuranceApp.recordState,
                    user
                );
            }
            return responseBuilderWithAppResult.BadRequest(res, [new ApiError('ERR_INVALID_DATA', '')], appResult);
        }
    } else {
        logger.info(`INFO - ${activity} - captcha validation Skipped due to Agent Route!`, logData);
    }
};

```
<!-- CODESCAN_FILE_END -->

---

### 77. `InsuranceApp/src/utils/CommonCrypto.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/CommonCrypto.ts" type=".ts" size="66" lines="2" chars="66" startLine="22640" endLine="22645" -->
```ts
export { decrypt, encrypt, getJwt, hash } from 'cmfg-dlx-common';

```
<!-- CODESCAN_FILE_END -->

---

### 78. `InsuranceApp/src/utils/Constants.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/Constants.ts" type=".ts" size="903" lines="26" chars="903" startLine="22651" endLine="22680" -->
```ts
export const ONE_DAY_MILLIS = 24 * 60 * 60 * 1000;
export const RIDER_PRODUCT_CODE_ADB = 'ISRDADB24';
export const ADB_RIDER_MIN_COVERAGE = 15000;
export const ADB_RIDER_MAX_cCOVERAGE_MULTIPLIER = 3;
export const NON_PROD_START_APP_ENVS = ["LOCAL', 'DEV', 'DEMO'];
   ort const isNonProdStartAppEnv = (env: string | undefined): boolean => {
export const isNonProdStartAppEnv = (env: string | undefined): boolean => {
    return NON_PROD_START_APP_ENVS.includes((env ?? '').toLocaleUpperCase());
};

// Check if Mock IPA is enabled AND we are not in a production environment
export const isMockIpaEnabled = (): boolean => {
    if ((process.env.ENABLE_MOCK_IPA ?? 'false') !== 'true') {
        return false;
    }

    const nodeEnv = (process.env.NODE_ENV ?? *').trim().toLowerCase();
    const isProduction = ['prod', 'production'.includes(nodeEnv) || !isNonProdStartAppEnv(process.env.START_APP_ENV);

    if (isProduction) {
        return false;
    }

    return true;
};

```
<!-- CODESCAN_FILE_END -->

---

### 79. `InsuranceApp/src/utils/DateUtils.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/DateUtils.ts" type=".ts" size="1672" lines="54" chars="1672" startLine="22686" endLine="22743" -->
```ts
/* eslint-disable class-methods-use-this */
import type { Moment } from 'moment';
import moment from 'moment';

import { logger } from 'cmfg-dlx-common';
import type { InsuranceApplication } from '../models/InsuranceApp.js';

class DateUtils {
    public dateWithinRange = (
        date: Moment I string,
        startDate: string,
        endDate: string,
        dateFormat = 'M/D/YYY',
        endDateOptional = true
    ): boolean | undefined => {
        let ret: Moment;
        if (typeof date === 'string') {
            ret = moment.utc(date, dateFormat, true);
        } else {
            ret = date;
        }

        if ( !startDate) {
            return undefined;
        }

        if (!endDate && lendDateOptional) {
            return undefined;
        }

        const sDate: Moment = moment.utc(startDate, dateFormat, true);
        const eDate: Moment = endDate ? moment.utc(endDate, dateFormat, true) : undefined;

        return ret.diff(sDate) >= 0 && ( !eDate || ret.diff(eDate) <= 0);
    };

    public isAppUpdateExpired = (insuranceApp: InsuranceApplication, expDurationMinutes: number): boolean => {
        const { lastUpdatedDate } = insuranceApp;
        if (!lastUpdatedDate) {
            return false;
        }
        const date: Moment = moment.utc(lastupdatedDate, 'Y-MM-DD HH:mm:ss.SSS');
        if ( !date.isValid) {
            logger.error('DateUtils.isAppUpdateExpired - last updated timestamp could not be parsed');
            return false;
        }

        const timeDiffMillis = moment.utc().diff(date);
        return timeDiffMillis > expDurationMinutes * 60000;
    };
}

export const dateUtils = new DateUtils();

```
<!-- CODESCAN_FILE_END -->

---

### 80. `InsuranceApp/src/utils/DlxAppFormMgmtApiClient.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/DlxAppFormMgmtApiClient.ts" type=".ts" size="2072" lines="62" chars="2072" startLine="22749" endLine="22814" -->
```ts
/* eslint-disable class-methods-use-this */
import type { ApiResponse } from 'cmfg-dlx-common';
import { HttpError, logger } from 'cmfg-dlx-common';
import type { LogData } from '../models/LogData.js';
import microserviceFetch from './MicroserviceFetch.js';

class DIxAppFormMgmtApiClient {
    public getFormIdForProduct = async (
        corrId: string,
        productId: string,
        tenantId: string,
        formTemplateType: string,
        logData: LogData = {}
    ): Promise<any> => {
        logger.debug('calling /public/product-loan-form/{productId}', {
            correlationId: corrId,
            tenantId,
            productId,
            ...logData,
        });
        const jsonResponse: ApiResponse<any> = await this.get(
            corrId,
            `/public/product-loan-form/${productId}?formTemplateType=${formTemplateType}`,
            tenantId,
            undefined,
            logData
        );
        return jsonResponse.payload.formId;
    };

    public get = async (
        corrId: string,
        endpoint: string,
        tenantId: string,
        jwt: string,
        logData: LogData = {}
    ): Promise<any> => {
        const url = this.buildFullUrl(endpoint);
        const response = await microserviceFetch.fetch(corrId, url, tenantId, jwt);
        if ( !response.ok) {
            logger.warn("WARN - LoanMgmt returned not ok response', {
                endpoint,
                url,
                correlationId: corrId,
                tenantId,
                ...logData,
            });
            const errJson = await response.json();
            throw new HttpError(response.status, errJson.result.errors Il [`Result: ${JSON.stringify(errJson)}`J);
        }
        const json = await response.json();
        return json;
    };

    private buildFullUrl = (urlPath: string) => {
        const fullUrl =`${process.env.DLX_LOAN_MGMT_API_HOST}${process.env.DLX_LOAN_MGMT_API_BASE_PATH}${ur1Path}`;
        return fullUrl;
    };
}

export const dlxAppFormMgmtApiClient = new DlxAppFormMgmtApiClient();

```
<!-- CODESCAN_FILE_END -->

---

### 81. `InsuranceApp/src/utils/DlxEncryptionApiClient.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/DlxEncryptionApiClient.ts" type=".ts" size="5271" lines="139" chars="5271" startLine="22820" endLine="22962" -->
```ts
/* eslint-disable class-methods-use-this */
import { logger } from 'cmfg-dlx-common';
import { isMockIpaEnabled } from './Constants.js';

class DIxEncryptionApiClient {
    readonly PROVIDER_QUERY_PARAM = '?provider=cryptotoken';

    public encryptIdInfo = async (
        corrId: string,
        unencryptedValue: string,
        jwt: string | undefined
    ): Promise<string> => {
        // note this is used to encrypt IP Addresses and Card Payment tokens before storing them in the database, but encrypted values are not sent to CASv2
        // so the TruStage corporate tokenization service is not required to be used as the provider to encrypt these values
        return this.encryptValue(corrId, unencryptedValue, jwt, '/tokenize/idInfo', 'member number');
    };

    public encryptAccountNumber = async (
        corrId: string,
        unencryptedValue: string,
        jwt: string | undefined
    ): Promise<string> => {
        // make sure to include the query parameter to specify the provider as 'cryptotoken' sothe proxy uses the TruStage corporate tokenization service
        // since encrypted account numbers are sent to CASv2 and must be encrypted with the TruStage corporate tokenization service
        return this.encryptValue(
            corrId,
            unencryptedValue,
            jwt,
            `/tokenize/accountNumber${this.PROVIDER_QUERY_PARAM}`,
            'account number'
        );
    };

    public encryptSSN = async (corrId: string, unencryptedSSN: string, jwt: string | undefined): Promise<string> => {
        // make sure to include the query parameter to specify the provider as 'cryptotoken' sothe proxy uses the TruStage corporate tokenization service
        // since encrypted SSNs are sent to CASv2 and must be encrypted with the TruStage corporate tokenization service
        return this.encryptvalue(corrId, unencryptedsN, jwt, `/tokenize/ssn${this.PROVIDER_QUERY_PARAM}`, 'SSN');
    };

    public decryptSSN = async (
        corrId: string,
        id: string,
        encryptedSSN: string,
        jwt: string | undefined
    ): Promise<string> => {
        if (!encryptedssN) {
            return null;
        }

        if (isMockIpaEnabled()) {
            return '200000000';
        }

        logger.info('DlxEncryptionApiClient => decrypting SSN', { correlationId: corrId, targetId: id });

        const headers = {
            'Content-Type': 'application/json',
            'X-CORRELATION-ID': corrId.
            `Authorization': "bearer ${jwt}`,
        };

        const reqBody = {
            inputValue: encryptedSSN,
        };

        // make sure to include the query parameter to specify the provider as 'cryptotoken' sothe proxy uses the TruStage corporate tokenization service
        // since SSNs are encrypted with the TruStage corporate tokenization service, so they must be decrypted with the same service
        const url = this.buildFullUrl(corrId, '/detokenize/ssnS{this.PROVIDER_QUERY_PARAM}");
        const response = await fetch(url, { method: 'POST', headers, body: JSON.stringify(reqBody) });

        if ( !response.ok) {
            logger.error('ERROR - DIxEncryptionApiClient decryptSSN POST response status', {
                correlationId: corrId,
                status: response.status,
                statusText: response.statusText,
            });
            return null;
        }

        const respJson = await response.json();

        return respJson.payload.outputValue;
    };

    private encryptValue = async (
        corrId: string,
        unencryptedValue: string,
        jwt: string,
        path: string,
        loglabel: string
    ): Promise<string> => {
        if ( !unencryptedvalue) {
            return null;
        }

        if (isMockIpaEnabled()) {
            return '200000000';
        }

        logger.debug(`DlxEncryptionApiClient => encrypting ${loglabel}`, { correlationId: corrId });

        const headers = {
            'Content-Type': 'application/json',
            'X-CORRELATION-ID': corrId,
        } as any;
        if (undefined !== jwt) {
            headers.Authorization = `bearer ${jwt}`;
        }

        const reqBody = {
            inputValue: unencryptedValue,
        };

        const url = this.buildFullUrl(corrId, path);
        const response = await fetch(url, { method: 'POST', headers, body: JSON.stringify(reqBody) 1);

        if ( !response.ok) {
            logger.error('ERROR - DIxEncryptionApiClient encryptValue POST response status', {
                correlationId: corrId,
                status: response.status,
                statusText: response.statusText,
            });
            return null; // this allows for a successful service response, but the SSN will notbe saved
        }

        const respJson = await response.json();

        return respJson.payload.outputValue;
    };

    private buildFullurl = (corrId: string, urlPath: string) =>{
        const fullUrl =`${process.env.DLX_ENCRYPTION_API_HOST}${process.env.DLX_ENCRYPTION_API_BASE_PATH}${urlPath}`;
        logger.debug('Encryption API Url', { correlationId: corrId, url: fullUrl });
        return fullUrl;
    };
}

export const dlxEncryptionApiClient = new DlxEncryptionApiClient();

```
<!-- CODESCAN_FILE_END -->

---

### 82. `InsuranceApp/src/utils/DlxProductMgmtApiClient.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/DlxProductMgmtApiClient.ts" type=".ts" size="2946" lines="85" chars="2946" startLine="22968" endLine="23056" -->
```ts
/* eslint-disable class-methods-use-this */
import type { ApiResponse } from 'cmfg-dlx-common';
import { HttpError, logger } from 'cmfg-dlx-common';
import type { LogData } from '../models/LogData.js';
import microserviceFetch from './MicroserviceFetch.js';

class DIxProductMgmtApiClient {
    public getCoreProductConfig = async (
        corrId: string,
        productId: string,
        tenantId: string,
        jwt: string,
        logData: LogData = {}
    ): Promise<any> => {
        logger.debug('calling /public/core-products', { correlationId: corrId, tenantId, productId, ...logData });
        const jsonResponse: ApiResponse<any> = await this.get(
            corrId,
            `/public/core-products/${productId}`,
            tenantId,
            jwt
        );
        return jsonResponse.payload;
    };

    public getCoreProductConfigForValue = async (
        corrId: string,
        category: string,
        type: string,
        productkey: string,
        delimiter: string | undefined,
        searchValue: string,
        tenantId: string,
        jwt?: string,
        logData: LogData = {}
    ): Promise<any> => {
        let endpoint = `/public/core-products-with-value?category=${category}&type=${type}&productkey=${encodeURIComponent(productkey)}&searchValue=${encodeURIComponent(searchValue)}`;
        if (undefined I=- delimiter) {
            endpoint += `&delimiter=${encodeURIComponent(delimiter)}`;
        }
        logger.debug('calling /v1/public/core-products-with-value', {
            correlationId: corrId,
            tenantId,
            productKey,
            delimiter,
            searchValue,
            endpoint,
            ...logData,
        });

        const jsonResponse: ApiResponse<any> = await this.get(corrId, endpoint, tenantId, jwt);
        return jsonResponse.payload;
    };

    public get = async (
        corrId: string,
        endpoint: string,
        tenantId: string,
        jwt: string,
        logData: LogData = {}
    ): Promise<any> => {
        const url = this.buildFullUrl(endpoint);
        const response = await microserviceFetch.fetch(corrId, url, tenantId, jwt);
        if (!response.ok) {
            logger.warn("WARN - ProductMgmt returned not ok response', {
                endpoint,
                url,
                correlationId: corrId,
                tenantId,
                ...logData,
            });
            const errJson = await response.json();
            throw new HttpError(response.status, errJson.result.errors Il [`Result: ${JSON.stringify(errJson)}`J);
        }
        const json = await response.json();
        return json;
    };

    private buildFullUrl = (urlPath: string) => {
        const fullUrl ="${process.env.DLX_PRODUCT_MGMT_API_HOST}${process.env.DLX_PRODUCT_MGMT_API_BASE_PATH}${ur1Path};        .    ..
        return fullUrl;
    };
}

export const dlxProductMgmtApiClient = new DlxProductMgmtApiClient();

```
<!-- CODESCAN_FILE_END -->

---

### 83. `InsuranceApp/src/utils/DlxTenantApiClient.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/DlxTenantApiClient.ts" type=".ts" size="2649" lines="95" chars="2649" startLine="23062" endLine="23160" -->
   e="2649" lines="95" chars="2649" startLine="23062" endLine="23160" -->
   ts
import { logger } from 'cmfg-dlx-common';
import type { LogData } from '../models/LogData.js';
import { requestCache } from './RequestCache.js';

export const DEFAULT_TENANT_CONTRACT_NUMBER = 'TRUSTAGE';

class DIxTenantApiClient {
    public getTenant = async (corrId: string, tenantId?: string, logData: LogData = {0): Promise<Tenant I nul> => ({
        const idOrContractNumber = tenantId ?? DEFAULT_TENANT_CONTRACT_NUMBER;

        const headers = {
            'X-CORRELATION-ID': corrId.
        };

        const cachedResponse = requestCache.getCachedResponse(corrId, 'tenant', idOrContractNumber);
        if (cachedResponse) {
            logger.debug('DlxTenantApiClient.getTenant: returning cached tenant', logData);
            return cachedResponse as Tenant;
        }

        const url = this.buildFullUrl(corrId, `/public/tenants/${idOrContractNumber}`);

        logger.debug('DlxTenantApiClient.getTenant: retrieving tenant', {
            url,
            idOrContractNumber,
            ...logData,
        });

        const response = await fetch(url, { method: 'GET', headers });

        if (!response.ok) {
            logger.warn("WARN - DlxTenantApiClient.getTenant returned not ok response', {
                url,
                status: response.status,
                statusText: response.statusText,
                correlationId: corrId,
                response,
                tenantId,
                ...logData,
            });
            return null;
        }

        const respJson = await response.json();

        requestCache.cacheResponse(corrId, 'tenant', respJson.payload, tenantId);

        return respJson.payload as Tenant;
    };

    private buildFullUrl = (corrId: string, urlPath: string) => {
        const fullUrl =`${process.env.DLX_TENANT_API_HOST}${process.env.DLX_TENANT_API_BASE_PATH}${ur1Path}`;
        return fullUrl;
    };
}

export class Tenant {
    public recordState: string;

    public id: string;

    public contractNumber: string;

    public cuicCustomerNumber: string;

    public tenantTypeId: 1;

    public tenantTypeCode: string;

    public tenantTypeName: string;

    public legalName: string;

    public abbreviatedName: string;

    public postalName: string;

    public defaultZipCode: string;

    public phoneNumber: string;

    public isDlxLicensed: boolean;

    public defaultMerchantId?: string;

    public tenantSchema: string;

    public isTextMessagingEnabled?: boolean;

    public creditBureauCode?: string;
}

export const dlxTenantApiClient = new DIxTenantApiClient();

```
<!-- CODESCAN_FILE_END -->

---

### 84. `InsuranceApp/src/utils/DlxUSPSApiClient.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/DlxUSPSApiClient.ts" type=".ts" size="1865" lines="56" chars="1865" startLine="23166" endLine="23225" -->
```ts
/* eslint-disable class-methods-use-this */
import type { ApiResponse } from 'cmfg-dlx-common';
import { HttpError, logger } from 'cmfg-dlx-common';
import type { LogData } from '../models/LogData.js';
import microserviceFetch from './MicroserviceFetch.js';

class DIxUSPSApiClient {
    public getCityStates = async (
        corrId: string,
        zipCode: string,
        tenantId: string,
        jwt: string,
        logData: LogData = {}
    ): Promise<any> => {
        logger.debug('calling /public/city-states', { correlationId: corrId, tenantId, zipCode,...logData 1);
        const jsonResponse: ApiResponse<any> = await this.get(
            corrId,
            `/public/city-states?zip5=${zipCode}`,
            tenantId,
            jwt
        );
        return jsonResponse.payload;
    };

    public get = async (
        corrId: string,
        endpoint: string,
        tenantId: string,
        jwt: string,
        logData: LogData = {}
    ): Promise<any> => {
        const url = this.buildFullUrl(endpoint);
        const response = await microserviceFetch.fetch(corrId, url, tenantId, jwt);
        if ( !response.ok) {
            logger.warn("WARN - USPS returned not ok response', {
                endpoint,
                url,
                correlationId: corrId,
                tenantId,
                ...logData,
            });
            const errJson = await response.json();
            throw new HttpError(response.status, errJson.result.errors Il [`Result: ${JSON.stringify(errJson)}`J);
        }
        const json = await response.json();
        return json;
    };

    private buildFullurl = (urlPath: string) =>{
        const fullUrl =`${process.env.DLX_USPS_API_HOST}${process.env.DLX_USPS_API_BASE_PATH}${ur1Path}`;
        return fullUrl;
    };
}

export const dlxUSPSApiClient = new DlxUSPSApiClient();

```
<!-- CODESCAN_FILE_END -->

---

### 85. `InsuranceApp/src/utils/EncryptionUtils.ts`

<!-- CODESCAN_FILE_START path="InsuranceApp/src/utils/EncryptionUtils.ts" type=".ts" size="7680" lines="202" chars="7680" startLine="23231" endLine="23436" -->
```ts
/* eslint-disable no-param-reassign */
import type { MicroserviceRequest, MicroserviceResponse } from 'cmfg-dlx-common';
import { ApiError, logger, responseBuilder } from 'cmfg-dlx-common';
import type { NextFunction } from 'express';
import { v4 as uuid } from 'uuid';
import type { AppNavigationResponse } from '../models/AppNavigationResponse.js';
import type { InsuranceAppDataValue } from '../models/components/InsuranceAppDataValue.js';
import { dataFieldInventory } from '../models/DataFieldInventory.js';
import type { InsuranceApplicationResponse } from '../models/InsuranceAppResponse.js';
import { dlxEncryptionApiClient } from './DlxEncryptionApiClient.js';
import { fieldFinder } from './FieldFinder.js';
import { insuranceAppService } from '../services/InsuranceAppService.js';
import { AppResult, appResultCode, bannerType } from '../models/AppResult.js';
import { responseBuilderWithAppResult } from './ResponseBuilderWithAppResult.js';
import { insuranceAppRepo } from '../repositories/InsuranceAppRepo.js';
import { dlxTenantApiClient } from './DIxTenantApiClient.js';
import { decrypt, encrypt, getJwt, hash } from './CommonCrypto.js';

const encryptDataValues = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse,
    dataValues: InsuranceAppDataValue[]
): Promise<MicroserviceResponse I undefined> => {
    if ( !datavalues) {
        return undefined;
    }

    let corrId = req.header('X-CORRELATION-ID');
    if( !corrId) {
        corrId = uuid();
        req.headers['X-CORRELATION-ID'] = corrId;
    }

    if (IArray.isArray(dataValues)) {
        logger.warn("WARN - Encryption middleware => request body must include a collection of data field values.', {
            correlationId: corrId,
        });
        return responseBuilder.BadRequest(res, [
            new ApiError('ERR_MISSING_DATA_VALUES', 'Request body must include a collection of data field values.').
        ]);
    }

    const ssnDataValues = dataValues.filter((dv) => dv.fieldCode =--dataFieldInventory.ApplicantSSN);

    if (ssnDataValues && ssnDataValues.length >= 0) {
        const ssn = ssnDataValues[0].value;

        if (undefined !== ssn && ssn.length > 0) {
            // Validate SSN and return 400 if invalid
            const invalidMsg = insuranceAppService.isValidSSN(ssn);
            if (undefined !== invalidMsg) {
                logger.warn("WARN - Encryption middleware => request body invalid SSN value.', {
                    correlationId: corrId,
                    ssn,
                    invalidMsg,
                });
                const result = new AppResult(appResultCode.RC_INVALID_SSN, invalidMsg);
                result.setBanner(
                    bannerType.ERROR,
                    false,
                    'Invalid Social Security Number (SSN)',
                    'The Social Security Number provided does not appear to be a valid SSN.Please check your entry, or contact us at {{phoneNumber}}.',
                    'FIELD-SSN',
                    'Please verify your Social Security Number is correct.'
                );
                return responseBuilderWithAppResult.BadRequest(
                    res.
                    [new ApiError('ERR_INVALID_SSN', invalidMsg, 'FIELD-SSN')],
                    result
                );
            }
        }

        if (ssn && ssn.length >= 4) {
            const lastFourSSN = ssn && ssn.substr(ssn.length - 4);

            try {
                req.query.hashedLastFourSSN = await hash(lastFourSSN);
                req.query.encryptedLastFourSSN = await encrypt(lastFourSSN);
            } catch (error) {
                logger.error(
                    `ERROR - encryptDataValues => failed to hash/encrypt last four of SSN.Message: ${error.message}`,
                    {
                        correlationId: corrId,
                    }
                );
            }
        } else if (ssn =-- *") {
            // SSN data value is provided, but it is empty ... remove last four SSN
            req.query.hashedLastFourSSN = *';
            req.query.encryptedLastFourSSN = *";
        }

        // get encrypted value of SSN
        const ssnEncrypted =
            ssn && ssn.length > O ? await dlxEncryptionApiClient.encryptSSN(corrId, ssn, getJwt(req)) : ';
        // verify encryption service was successful
        if (ssnEncrypted === null || ssnEncrypted?.length < 1) {
            // save resultCode in insuranceApp record
            const { insuranceAppId } = req.params;
            const { tenantSchema: schema } = await dlxTenantApiClient.getTenant(corrId);
            await insuranceAppRepo.updateInsuranceAppResultCodeAsync(
                corrId,
                schema,
                insuranceAppId,
                appResultCode.RC_SYSTEM_UNAVAILABLE,
                'Halted',
                'System'
            );

            const result = new AppResult(
                appResultCode.RC_SYSTEM_UNAVAILABLE,
                'TruStage Encryption Service unavailable'
            );
            result.redirect = true;
            return responseBuilderWithAppResult.BadRequest(
                res,
                [new ApiError('ERR_SYSTEM_UNAVAILABLE', 'TruStage Service Unavailable')],
                result
            );
        }
        // eslint-disable-next-line no-return-assign
        ssnDatavalues.forEach(dv) => (dv.value = ssnEncrypted);
        req.query.encryptedSSN = ssnEncrypted;
    }
    return undefined;
};

export const encryptNavigationRequestDataValues = async (
    req: MicroserviceRequest,
    res: MicroserviceResponse,
    next: NextFunction
): Promise<any | void> => {
    const response = await encryptDataValues(req, res, req.body ? req.body.dataValues : null);
    if (response) {
        return response;
    }
    return next();
};

export const decryptResponse = async (corrId: string, jwt: string, resp: any, segments: any[]): Promise<any> => {
    if ( !resp) {
        return resp;
    }

    const updatedResponse: any = { ...resp };

    const fieldMap = fieldFinder.createFieldMapFromSegments(segments);

    const ssnDataFields = fieldMap.has(dataFieldInventory.ApplicantSSN)
        ? fieldMap.get(dataFieldInventory.ApplicantSSN)
        ; [];

    let ssn: string;
    if(
        ssnDataFields &&
        ssnDataFields.length > 0 &&
        ssnDataFields[0] &&
        ssnDataFields[0].value &&
        ssnDataFields[0].value.length > 0
    ) {
        ssn = await dlxEncryptionApiClient.decryptSSN(corrId, resp.memberNumber, ssnDataFields[0].value, jwt);
    } else {
        ssn = null;
    }

    // eslint-disable-next-line no-return-assign
    ssnDataFields.forEach((df) => (ssn ? (df.value = ssn) : (df.value = '')));

    try {
        updatedResponse.lastFourSSN = updatedResponse.encryptedLastFourSSN
            ? await decrypt(updatedResponse.encryptedLastFourSSN)
            : null;
    } catch (error) {
        logger.error(
            `ERROR - decryptInsuranceAppResponse => failed to decrypt last four of SSN.Message: ${error.message}`,
            {
                correlationId: corrId,
            }
        );
    }
    delete updatedResponse.encryptedLastFourSSN;

    return updatedResponse;
};

export const decryptNavigationRequestResponse = async (
    corrId: string,
    jwt: string,
    resp: AppNavigationResponse
): Promise<any> => {
    return decryptResponse(corrId, jwt, resp, [resp.segment]);
};

export const decryptInsuranceAppResponse = async (
    corrId: string,
    jwt: string,
    resp: InsuranceApplicationResponse
): Promise<any> => {
    return decryptResponse(corrId, jwt, resp, resp.segments);
};

```
<!-- CODESCAN_FILE_END -->
