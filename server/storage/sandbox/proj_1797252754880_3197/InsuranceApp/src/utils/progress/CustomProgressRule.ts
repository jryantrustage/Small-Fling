import type { InsuranceAppDataValue } from '. /../models/components/InsuranceAppDataValue.js';
import type { Rule } from '../../models/components/ProgressTo.js';
import type { RequestContext } from '../RequestContext.js';
import type { CustomProgressRuleResult } from './CustomProgressRuleResult.js';

export interface CustomProgressRule {
    readonly associatedRuleKey: string;
    evaluate:(
        requestContext: RequestContext,
        dataFieldsMap: Map<string, InsuranceAppDataValue>,
        targetDataValue: InsuranceAppDataValue,
        rule: Rule,
        destination: string
     ) => Promise<CustomProgressRuleResult>;
}
