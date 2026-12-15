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

export class CoverageLimitProgressRule implements CustomProgressRule
    public readonly associatedRuleKey = 'coverageLimitExceeded';

    private readonly associatedFields = [
        dfi.LifeInsuranceProductCoverage, // consumer requested coverage
dfi.LifeInsuranceProductMaxCoverage, // CAs API response max coverage (accounts for pre-existing coverage)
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
                   .insuranceApputils.logContext(requestContext),
                field: rule.field,
                matchValue: rule.value,
                dataValue: targetDataValue,
                destination,
            });
return new CustomProgressRuleResult(this, rule, false, this.associatedFields, dataFieldsMap);
        }

return new CustomProgressRuleResult(this, rule, true, this.associatedFields, dataFieldsMap);
    }

    private coverageLimitCheck = (
        requestContext: RequestContext,
        dataFieldsMap: Map<string, InsuranceAppDataValue>
    ): boolean => {
const productMaxCov = insuranceApputils.getDataFieldValue(dfi.LifeInsuranceProductMaxCoverage, dataFieldsMap);
        if(!productMaxCov){
            logger.info('CoverageLimitProgressRule - CAs API max coverage not set for app', {
                   ,insuranceApputils.logContext(requestContext),
            });
            return false;
        }

const requestedCoverage = insuranceApputils.getDataFieldValue(dfi.LifeInsuranceProductCoverage, dataFieldsMap);
        if (!requestedCoverage){
logger.info('CoverageLimitProgressRule - consumer requested coverage not set for app',{
                   ,insuranceApputils.logContext(requestContext),
            });
            return false;
        }

        return this.isMaxCoverageExceeded(requestContext, productMaxCov, requestedCoverage);
    };

    private isMaxCoverageExceeded = (
        requestContext: RequestContext,
        maxCoverage: string.
        reqCoverage: string
    ): boolean => {
        const maxCov = parseDollarString(maxCoverage);
        if (!maxCov){
            logger.error('CoverageLimitProgressRule - CAs max coverage could not be parsed', {
                maxCoverage,
                        ranceApputils.logContext(requestContext),
            });
            return false;
        }

        const reqCov = parseDollarString(reqCoverage);
        if (!reqCov){
logger.error('CoverageLimitProgressRule - consumer requested coverage could not be parsed',{
                maxCoverage,
                   , insuranceApputils.logContext(requestContext),
            });
            return false;
        }

        return reqCov > maxCov;
    };
}
