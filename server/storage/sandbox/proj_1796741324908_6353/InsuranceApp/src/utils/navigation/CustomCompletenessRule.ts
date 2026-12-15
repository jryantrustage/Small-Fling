import type { InsuranceSegmentJsonobj } from '../../models/InsuranceSegmentJsonobj.js';
import type { AppResult } from '../../models/AppResult.js';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { RequestContext } from '../RequestContext.js';

export interface CustomCompletenessRuleResult {
    isComplete: boolean;
    appResult?: AppResult;
}

export interface CustomCompletenessRule
    readonly associatedSegments: string[];
    evaluate:(
        requestContext: RequestContext,
        segment: InsuranceSegmentJsonobj,
        dataFieldsMap: Map<string, InsuranceAppDataValue>
     ) => CustomCompletenessRuleResult;
}
