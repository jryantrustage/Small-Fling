import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import type { Rule } from '../../../models/components/ProgressTo.js';
import type { InsuranceApplication } from '../../../models/InsuranceApp.js';
import type { RequestContext } from '../../RequestContext.js';
import { SimpleMap } from '../../SimpleMap.js';
import type { CustomProgressRule } from '../CustomProgressRule.js';
import type { CustomProgressRuleResult } from '../CustomProgressRuleResult.js';
import { ProgressRuleEvaluator } from '../ProgressRuleEvaluator.js';

describe('ProgressRuleEvaluator Test Cases', () => {
    const mockRequestContext: RequestContext = {
        corrId: '',
        insuranceApp: { insuranceAppId: -- } as unknown as InsuranceApplication,
    } as unknown as RequestContext;

    test('Simple data values check - rule matches', async () => {
        const rule: Rule = { field: 'FIELD-1', value: '1' };

        const dataFieldsMap = new Map<string, InsuranceAppDataValue>([
            ['FIELD-1', new InsuranceAppDataValue('FIELD-1','1')],
        ]);

        const progressRuleEvaluator = new progressRuleEvaluator(
            new Map<string, CustomProgressRule>(),
            new Map<string, CustomProgressRuleResult>()
        };

        const result: boolean = await progressRuleEvaluator.evaluateRule(
            rule,
            ` ` ,
            mockRequestContext,
            new SimpleMap(dataFieldsMap),
            false
        };

        expect(result).toBe(true):
    });

    test('Simple data values check - rule does NoT match (value present)', async () => {
        const rule: Rule = { field: 'FIELD-1', value: '1' };

        const dataFieldsMap = new Map<string, InsuranceAppDataValue>([
            ['FIELD-1', new InsuranceAppDataValue('FIELD-1','2')],
        ]];

        const progressRuleEvaluator = new progressRuleEvaluator(
            new Map<string, CustomProgressRule>(),
            new Map<string, CustomProgressRuleResult>()
        };

        const result: boolean = await progressRuleEvaluator.evaluateRule(
            rule,
            ` ` ,
            mockRequestContext,
            new SimpleMap(dataFieldsMap),
            false
        };

        expect(result).toBe(false);
    });

    test('Simple data values check - rule does NoT match (value NoT present)', async () => {
        const rule: Rule = { field: 'FIELD-1', value: '1' };

        const dataFieldsMap = new Map<string, InsuranceAppDataValue>([
            ['FIELD-2', new InsuranceAppDataValue('FIELD-2','2')],
        ]];

        const progressRuleEvaluator = new progressRuleEvaluator(
            new Map<string, CustomProgressRule>(),
            new Map<string, CustomProgressRuleResult>()
        };

        const result: boolean = await progressRuleEvaluator.evaluateRule(
            rule,
            ` ` ,
            mockRequestContext,
            new SimpleMap(dataFieldsMap),
            false
        };

        expect(result).toBe(false);
    });

    test('wildcard rule matches', async () => {
        const rule: Rule = { field: 'FIELD-1', value: 'ANY_VALUE' };

        const dataFieldsMap = new Map<string, InsuranceAppDataValue>([
            ['FIELD-1', new InsuranceAppDataValue('FIELD-1','1')],
        ]];

        const progressRuleEvaluator = new progressRuleEvaluator(
            new Map<string, CustomProgressRule>(),
            new Map<string, CustomProgressRuleResult>()
        };

        const result: boolean = await progressRuleEvaluator.evaluateRule(
            rule,
            ` ` ,
            mockRequestContext,
            new SimpleMap(dataFieldsMap),
            false
        };

        expect(result).toBe(true):
    });

    test('wildcard rule does not match #1', async () => {
        const rule: Rule = { field: 'FIELD-1', Value: 'ANY_VALUE' };

        const dataFieldsMap = new Map<string, InsuranceAppDataValue>([
            ['FIELD-1', new InsuranceAppDataValue('FIELD-1',')],
        ]];

        const progressRuleEvaluator = new progressRuleEvaluator(
            new Map<string, CustomProgressRule>(),
            new Map<string, CustomProgressRuleResult>()
        };

        const result: boolean = await progressRuleEvaluator.evaluateRule(
            rule,
            ` ` ,
            mockRequestContext,
            new SimpleMap(dataFieldsMap),
            false
        };

        expect(result).toBe(false);
    });

    test('wildcard rule does not match #2', async () => {
        const rule: Rule = { field: 'FIELD-1', Value: 'ANY_VALUE' };

        const dataFieldsMap = new Map<string, InsuranceAppDataValue>();

        const progressRuleEvaluator = new progressRuleEvaluator(
            new Map<string, CustomProgressRule>(),
            new Map<string, CustomProgressRuleResult>()
        };

        const result: boolean = await progressRuleEvaluator.evaluateRule(
            rule,
            ` ` ,
            mockRequestContext,
            new SimpleMap(dataFieldsMap),
            false
        };

        expect(result).toBe(false);
    });
});
