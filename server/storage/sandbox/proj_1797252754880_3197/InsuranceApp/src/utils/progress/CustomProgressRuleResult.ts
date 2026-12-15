import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { Rule } from '../../models/components/ProgressTo.js';
import { SimpleMap } from '../SimpleMap.js';
import type { CustomProgressRule } from './CustomProgressRule.js';

export const createCustomProgressRuleKey = (CustomProgressRule: CustomProgressRule, rule:Rule): string => {
    const className = CustomProgressRule.constructor.name;
    const ruleKey = `${rule.field},${rule.value}`;
    return `${className},${ruleKey}`;
};

export class CustomProgressRuleResult
    public resultKey: string;

    public associatedDataValues: Map<string, string>;

    public matched: boolean;

    constructor(
        CustomProgressRule: CustomProgressRule,
        rule: Rule,
        matched: boolean,
        associatedDataFields: string[],
        dfMap: Map<string, InsuranceAppDataValue>
    ) {
        const dataFieldsMap = new SimpleMap(dfMap);

        this.resultKey = createCustomProgressRuleKey(CustomProgressRule, rule);
        this.matched = matched;

        const associatedDataValues = new Map<string, string>();

        if (rule.field){
            associatedDataFields.push(rule.field);
        }

        for (let i = 0; i < associatedDataFields.length; i++) {
            const key = associatedDataFields[i];
            if (key !== null && key !== undefined) {
                if (!dataFieldsMap.has(key) || !dataFieldsMap.find(key)) {
                    associatedDataValues.set(key, '');
                f else
                    const targetDataValue = dataFieldsMap.find(key);

associatedDataValues.set(key, targetDataValue.value ? targetDataValue.value:-);
                }
            }
        }

        this.associatedDataValues = associatedDataValues;
    }
}
