/* eslint-disable class-methods-use-this */
import { logger } from 'cmfg-dlx-common';
import type { Rule } from '../../../models/components/ProgressTo.js';
import type { CustomProgressRule } from '../CustomProgressRule.js';
import { CustomProgressRuleResult } from '../CustomProgressRuleResult.js';
import { dataFieldInventory as dfi } from '../../../models/DataFieldInventory.js';
import type { InsuranceAppDataValue  from'../../../models/components/InsuranceAppDataValue.js';
import { insuranceApputils } from '../../InsuranceApputils.js';
import type { RequestContext } from '../../RequestContext.js';
import { parseDollarstring } from '../../Formatters.js';

export class StoliQuestionsProgressRule implements CustomProgressRule {
    public readonly associatedRuleKey = 'coveragestoliVerifyDetails';

    private readonly associatedFields = [
        dfi.LifeInsuranceProductCoverage, // consumer requested coverage
        dfi.showStoliQuestions,
    ];

    public async evaluate(
        requestContext: RequestContext,
        dataFieldsMap: Map<string, InsuranceAppDataValue>,
        targetDataValue: InsuranceAppDataValue,
        rule: Rule,
        destination: string
    ): Promise<CustomProgressRuleResult> {
        const coverageCheck: boolean = this.coveragestoliCheck(requestContext, dataFieldsMap);
        if (rule.value !== coverageCheck.toString()) {
            logger.info('Coverage sToLI progress rule evaluation mismatch, skip destination', {
                  .insuranceApputils.logContext(requestContext),
                field: rule.field,
                matchValue: rule.value,
                dataValue: targetDataValue,
                destination,
            });
            return new CustomProgressRuleResult(this, rule, false, this.associatedFields,
        }

return new CustomProgressRuleResult(this, rule, true, this.associatedFields, dataFieldsMap);
    }

    private coveragestoliCheck = (
        requestContext: RequestContext,
        dataFieldsMap: Map<string, InsuranceAppDataValue>
    ): boolean => {
        const maxCov = 50000;
const requestedCoverage = insuranceApputils.getDataFieldValue(dfi.LifeInsuranceProductCoverage, dataFieldsMap);
        const showStoliQuestions =
insuranceAppUtils.getDataFieldValue(dfi.ShowStoliQuestions, dataFieldsMap) ==='true'; // if state disclosure questions were already shown. do not show verify details

        if (!requestedCoverage){
logger.info('stoliQuestionsProgressRule - consumer requested coverage not set for app',{
                    insuranceApputils.logContext(requestContext),
            });
            return false;
        }
        const reqCov = parseDollarString(requestedCoverage);
        if (!reqCov){
logger.error('stoliQuestionsProgressRule - consumer requested coverage could not be parsed',{
                maxCov,
                   insuranceApputils.logContext(requestContext),
            });
            return false;
        }

        return reqCov > maxCov && !showStoliQuestions;
    };
}
