import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import type { Rule } from '../../../models/components/ProgressTo.js';
import type { InsuranceApplication } from '../../../models/InsuranceApp.js';
import type { RequestContext } from '../../RequestContext.js';
import { SimpleMap } from '../../SimpleMap.js';
import type { CustomProgressRule } from '../CustomProgressRule.js';
import { CustomProgressRuleResult } from '../CustomProgressRuleResult.js';
import { ProgressRuleEvaluator } from '../ProgressRuleEvaluator.js';

describe('ProgressRuleEvaluator Custom Rule Cache Test Cases', () => {
    const mockRequestContext: RequestContext = {
        corrId: '',
        insuranceApp: { insuranceAppId:   as unknown as InsuranceApplication,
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

    test('Custom progress rule result matches', async () => {
        const customRuleKey = 'RuleKey';

        const customRule: CustomProgressRule = {
            associatedRuleKey: customRuleKey,
evaluate: async (_rc, dfMap,_targetDataValue, targetRule,_dest): Promise<CustomProgressRuleResult> => {
                const additionalKeys = ['FIELD-1', 'FIELD-2'];
return new CustomProgressRuleResult({} as CustomProgressRule, targetRule, true, additionalKeys, dfMap);
            },
        };

const rule: Rule = { field: 'RULE-FIELD', evaluate: customRuleKey, value: 'RuleEvaluatorValue'};

        const dataFieldsMap = new Map<string, InsuranceAppDataValue>([
            ['FIELD-1', new InsuranceAppDataValue('FIELD-1','1')],
            ['FIELD-2', new InsuranceAppDataValue('FIELD-2','2')],
            ['FIELD-3',new InsuranceAppDataValue('FIELD-3','3')],
            ['RULE-FIELD', new InsuranceAppDataValue('RULE-FIELD','RULE-FIELD-CURRENT-VALUE')],
        ]];

        const customRuleResult: CustomProgressRuleResult = await customRule.evaluate(
            {} as RequestContext,
            dataFieldsMap,
            {} as InsuranceAppDataValue,
            rule,
            ` `
        };

const rulesMap = new Map<string, CustomProgressRule>([[customRule.associatedRuleKey, customRulejJ);
        const ruleResultsMap = new Map<string, CustomProgressRuleResult>([
            [customRuleResult.resultKey, customRuleResult],
        ]];
        const progressRuleEvaluator = new progressRuleEvaluator(rulesMap, ruleResultsMap);

        const evaluateSpy = jest.spyon(customRule, 'evaluate');

        const result: boolean = await progressRuleEvaluator.evaluateRule(
            rule,
            ` ` ,
            mockRequestContext,
            new SimpleMap(dataFieldsMap),
            false
        };

        expect(result).toBe(true):

        expect(ruleResultsMap.size).toBe(1);

        const ruleResultsEntry = Array.from(ruleResultsMap.entries())[o];

        const ruleResultKey: string = ruleResultsEntry[o];
        const ruleResult: CustomProgressRuleResult = ruleResultsEntry[1];

        expect(ruleResultKey).toBe('Object,RULE-FIELD,RuleEvaluatorValue');
        expect(ruleResult.resultKey).toBe('Object,RULE-FIELD,RuleEvaluatorValue');
        expect(ruleResult.matched).toBe(true);

        expect(JSON.stringify(Array.from(ruleResult.associatedDataValues.entries()))).toBe(
            JSON.stringify([
                ['FIELD-1','1'],
                ['FIELD-2','2'].
                 ['RULE-FIELD', 'RULE-FIELD-CURRENT-VALUE'],
            ]]
        };

        expect(evaluateSpy).not.toHaveBeenCalled();
    });

    test('Custom progress rule result does NoT match - one of the fields changed', async () => {
        const customRuleKey = 'RuleKey';

        const customRule: CustomProgressRule = {
            associatedRuleKey: customRuleKey,
evaluate: async (_rc, dfMap,_targetDataValue, targetRule,_dest): Promise<CustomProgressRuleResult> => {
                const additionalKeys = ['FIELD-1','FIELD-2'];
return new CustomProgressRuleResult(new SomeCustomRule(), targetRule, false, additionalKeys, dfMap);
            },
        };

const rule: Rule = { field: 'RULE-FIELD', evaluate: customRuleKey, value: 'RuleEvaluatorValue' };

        const dataFieldsMap = new Map<string, InsuranceAppDataValue>([
            ['FIELD-1', new InsuranceAppDataValue('FIELD-1','1')],
            ['FIELD-2', new InsuranceAppDataValue('FIELD-2','2')],
            ['FIELD-3',new InsuranceAppDataValue('FIELD-3','3')],
            ['RULE-FIELD', new InsuranceAppDataValue('RULE-FIELD', 'RULE-FIELD-CURRENT-VALUE')],
        ]];

        const customRuleResult: CustomProgressRuleResult = await customRule.evaluate(
            {} as RequestContext,
            new SimpleMap(dataFieldsMap),
            { as InsuranceAppDataValue,
            rule,
            ` `
        };

const rulesMap = new Map<string, CustomProgressRule>([[customRule.associatedRuleKey, customRuleJJ);
        const ruleResultsMap = new Map<string, CustomProgressRuleResult>([
            [customRuleResult.resultKey, customRuleResult],
        ]];
        const progressRuleEvaluator = new progressRuleEvaluator(rulesMap, ruleResultsMap);

        jest.spyOn(customRule, 'evaluate').mockImplementation(
async (_rc, dfMap, _targetDataValue, targetRule,_dest): Promise<CustomProgressRuleResult> => {
                const additionalKeys = ['FIELD-1', 'FIELD-2'];
                // update the match response
return new CustomProgressRuleResult(new SomeCustomRule(), targetRule, true, additionalKeys, dfMap);
            }
        };

// change the value of a field that the custom rule is sensitive to, triggering anotherevaluate
        dataFieldsMap.set('FIELD-1', new InsuranceAppDataValue('FIELD-1','2'));

        const result: boolean = await progressRuleEvaluator.evaluateRule(
            rule,
            ` ` ,
            mockRequestContext,
            new SimpleMap(dataFieldsMap),
            false
        };

        expect(result).toBe(true);

        expect(ruleResultsMap.size).toBe(1);

        const ruleResultsEntry = Array.from(ruleResultsMap.entries())[o];

        const ruleResultKey: string = ruleResultsEntry[o];
        const ruleResult: CustomProgressRuleResult = ruleResultsEntry[1];

        expect(ruleResultKey).toBe('SomeCustomRule,RULE-FIELD,RuleEvaluatorValue');
        expect(ruleResult.resultKey).toBe('SomeCustomRule,RULE-FIELD,RuleEvaluatorValue');
        expect(ruleResult.matched).toBe(true);

        expect(JSON.stringify(Array.from(ruleResult.associatedDataValues.entries()))).toBe(
            JSON.stringify([
                 ['FIELD-1','2'],
                 ['FIELD-2','2'],
                 ['RULE-FIELD', 'RULE-FIELD-CURRENT-VALUE'],
            ]]
        };
    });

test('Custom progress rule result does NoT match, but the rule was already run', async ()
        const customRuleKey = 'RuleKey';

        const customRule: CustomProgressRule = {
            associatedRuleKey: customRuleKey,
evaluate: async (_rc, dfMap,_targetDataValue, targetRule, _dest): Promise<CustomProgressRuleResult> => {
                return new CustomProgressRuleResult(
                    {} as CustomProgressRule,
                    targetRule,
                    false,
                     ['FIELD-1','FIELD-2'],
                    dfMap
                };
            },
        };

const rule: Rule = { field: 'RULE-FIELD', evaluate: customRuleKey, value: 'RuleEvaluatorValue' };

        const dataFieldsMap = new Map<string, InsuranceAppDataValue>([
            ['FIELD-1', new InsuranceAppDataValue('FIELD-1', '1')],
            ['FIELD-2', new InsuranceAppDataValue('FIELD-2','2')],
            ['FIELD-3', new InsuranceAppDataValue('FIELD-3','3')],
            ['RULE-FIELD', new InsuranceAppDataValue('RULE-FIELD','RULE-FIELD-CURRENT-VALUE')],
        ]];

        const customRuleResult: CustomProgressRuleResult = await customRule.evaluate(
            {} as RequestContext,
            new SimpleMap(dataFieldsMap),
            {} as InsuranceAppDataValue,
            rule,
            ` `
        };

const rulesMap = new Map<string, CustomProgressRule>([[customRule.associatedRuleKey, customRulejJ);
        const ruleResultsMap = new Map<string, CustomProgressRuleResult>([
            [customRuleResult.resultKey, customRuleResult],
        ]];
        const progressRuleEvaluator = new progressRuleEvaluator(rulesMap, ruleResultsMap);

        const evaluateSpy = jest.spyon(customRule, 'evaluate');
        evaluateSpy.mockImplementationonce(
async (_rc, dfMap,_targetDataValue, targetRule,_dest): Promise<CustomProgressRuleResult> => {
                // update the match response
                return new CustomProgressRuleResult(
                    { as CustomProgressRule,
                    targetRule,
                    true,
                     ['FIELD-1','FIELD-2'],
                    dfMap
                };
            }
        };
        evaluateSpy.mockImplementationonce(
async (_rc,_dfMap,_targetDataValue,_targetRule,_dest): Promise<CustomProgressRuleResult> => {
                // the custom Progress should not run twice, even if the data fields changed
                fail('Custom progress rule should not be called twice'):
            }
        };

await progressRuleEvaluator.evaluateRule(rule, '', mockRequestContext, new SimpleMap(dataFieldsMap), false);

// change the value of a field that the custom rule is sensitive to, which would typically trigger another evaluate,
        // but if the rule was already run, then it will not be run again
        dataFieldsMap.set('FIELD-1', new InsuranceAppDataValue('FIELD-1','2'));

await progressRuleEvaluator.evaluateRule(rule, '', mockRequestContext, new SimpleMap(dataFieldsMap), false);
    });
});
