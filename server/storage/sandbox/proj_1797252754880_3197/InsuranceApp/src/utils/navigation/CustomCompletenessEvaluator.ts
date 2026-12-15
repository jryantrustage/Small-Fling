import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { InsuranceSegmentJsonobj } from '../../models/InsuranceSegmentJsonobj.js';
import type { CustomCompletenessRule, CustomCompletenessRuleResult } from'./CustomCompletenessRule.js';
import type { SimpleMap } from '../SimpleMap.js';
oo import { customCompletenessRuleRegistry } from './CustomCompletenessRuleRegistry.js';
import type { RequestContext } from '../RequestContext.js';

export class CustomCompletenessEvaluator {
    private readonly registry: Map<string, CustomCompletenessRule[j>;

    constructor(registry: Map<string, CustomCompletenessRule[j>) {
        this.registry = registry;
    }

    public segmentIsComplete = (
        requestContext: RequestContext,
        segment: InsuranceSegmentJsonobj,
        dataFieldsMap: SimpleMap<InsuranceAppDataValue>
    ): CustomCompletenessRuleResult => {
        const rules = this.registry.get(segment.segmentCode);
        if (!rules?.length) {
            return { isComplete: true };
        }

        for ((let i = 0; i < rules.length; i++) {
            const rule = rules[i];
            const result = rule.evaluate(requestContext, segment, dataFieldsMap);
            if (!result.isComplete){
                return result;
            }
        }

        return { isComplete: true };
    };
}

export const customCompletenessEvaluator = new CustomCompletenessEvaluator(customCompletenessRuleRegistry);
