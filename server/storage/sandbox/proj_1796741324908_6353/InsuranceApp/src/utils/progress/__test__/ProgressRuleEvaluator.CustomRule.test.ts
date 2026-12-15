import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import type { Rule } from '../../../models/components/ProgressTo.js';
import type { InsuranceApplication } from '../../../models/InsuranceApp.js';
import type { RequestContext } from '.. ./../RequestContext.js';
import { SimpleMap } from '../../simpleMap.js';
import type { CustomProgressRule } from '../CustomProgressRule.js';
import { CustomProgressRuleResult } from '../CustomProgressRuleResult.js';
import { ProgressRuleEvaluator } from '../ProgressRuleEvaluator.js';

describe('ProgressRuleEvaluator Custom Rule Test Cases', () => {
    const mockRequestContext: RequestContext = {
        corrId: '',
        insuranceApp: { insuranceAppId: - } as unknown as InsuranceApplication,
    } as unknown as RequestContext;

    class SomeCustomRule implements CustomProgressRule {
        private resultKey: string = 'some-result-key';

        associatedRuleKey: string;

        evaluate(
            _requestContext: RequestContext,
            _dataFieldsMap: Map<string, InsuranceAppDataValue>,
            _targetDataValue: InsuranceAppDataValue,
            _rule: Rule,
             _destination: string
        ): Promise<CustomProgressRuleResult> {
            return Promise.resolve({
                resultKey: this.resultKey,
                associatedDataValues: new Map(),
                matched: true,
            });
        }
    }

    test('Custom progress rule matches', async (() => {
        const customRuleKey = 'RuleKey';

        const customRule: CustomProgressRule = {
            associatedRuleKey: customRuleKey,
evaluate: async (_rc, dfMap,_targetDataValue, targetRule,_dest): Promise<CustomProgressRuleResult> => {
                const additionalKeys = ['FIELD-1', 'FIELD-2'];
return new CustomProgressRuleResult(new SomeCustomRule(), targetRule, true, additionalKeys, dfMap);
            },
        };

const rule: Rule = { field: 'RULE-FIELD', evaluate: customRuleKey, value: 'RuleEvaluatorValue'};

        const dataFieldsMap = new Map<string, InsuranceAppDataValue>([
            ['FIELD-1', new InsuranceAppDataValue('FIELD-1','1')],
            ['FIELD-2', new InsuranceAppDataValue('FIELD-2','2')],
            ['FIELD-3',new InsuranceAppDataValue('FIELD-3','3')],
            ['RULE-FIELD', new InsuranceAppDataValue('RULE-FIELD', 'RULE-FIELD-CURRENT-VALUE')],
        ]);

const rulesMap = new Map<string, CustomProgressRule>([[customRule.associatedRuleKey, customRuleJJ);
        const ruleResultsMap = new Map<string, CustomProgressRuleResult>();
        const progressRuleEvaluator = new progressRuleEvaluator(rulesMap, ruleResultsMap);

        const result: boolean = await progressRuleEvaluator.evaluateRule(
            rule,
            ` ` ,
            mockRequestContext,
            new SimpleMap(dataFieldsMap),
            false
        };

        expect(result).toBe(true);

        const ruleResultsEntry = Array.from(ruleResultsMap.entries())[o];

        const ruleResultKey: string = ruleResultsEntry[o];
        const ruleResult: CustomProgressRuleResult = ruleResultsEntry[1l;

        expect(ruleResultKey).toBe('SomeCustomRule,RULE-FIELD,RuleEvaluatorValue'):
        expect(ruleResult.resultKey).toBe('SomeCustomRule,RULE-FIELD,RuleEvaluatorValue'):
        expect(ruleResult.matched).toBe(true);

        expect(JSON.stringify(Array.from(ruleResult.associatedDataValues.entries()))).toBe(
            JSON.stringify([
                ['FIELD-1','1'],
                ['FIELD-2','2'].
                 ['RULE-FIELD', 'RULE-FIELD-CURRENT-VALUE'],
            ]]
        };
    });
});
