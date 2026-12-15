/* eslint-disable class-methods-use-this */
import { logger } from 'cmfg-dlx-common';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { Rule } from '../../models/components/ProgressTo.js';
import type { InsuranceSegmentJsonobj } from '../../models/InsuranceSegmentJsonobj.js';
import { asyncSome } from '../Asyncutils.js';
import type { RequestContext } from '../RequestContext.js';
import { SimpleMap } from '../simpleMap.js';
import type { CustomProgressRule } from './CustomProgressRule.js';
import type { CustomProgressRuleResult } from './CustomProgressRuleResult.js';
import { createCustomProgressRuleKey } from './CustomProgressRuleResult.js';

export class progressRuleEvaluator {
    private customRuleRegistry: SimpleMap<CustomProgressRule>;

    private ruleResults: SimpleMap<CustomProgressRuleResult>;

    private executedRules: Set<CustomProgressRuleResult>;

constructor(registry: Map<string, CustomProgressRule>, ruleResults: Map<string, CustomProgressRuleResult>){
        this.customRuleRegistry = new SimpleMap(registry);

        const rResults = ruleResults || new Map<string, CustomProgressRuleResult>();
        this.ruleResults = new SimpleMap<CustomProgressRuleResult>(rResults);

        this.executedRules = new Set();
    }

    public evaluateRules = async ((
        requestContext: RequestContext,
        segment: InsuranceSegmentJsonobj,
        dataFieldsMap: SimpleMap<InsuranceAppDataValue>,
        isFutureSearch: boolean
    ): Promise<string> => {
        if (!segment.progressTo) {
            return null;
        }

        for (let i = 0; i < segment.progressTo.length; i++) {
            const progressTo = segment.progressTo[il;
            if (progressTo.destination) {
                if (!progressTo.rules) {
                    // if no rules, just go to destination
                    return progressTo.destination;
                }

                // eslint-disable-next-line no-await-in-loop
                const allRulesSatisfied = !(await asyncSome(
                    progressTo.rules,
                    async (rule) =>
                         !(await this.evaluateRule(
                             rule,
                            progressTo.destination,
                             requestContext,
                            dataFieldsMap,
                            isFutureSearch
                        ]}
                });

                if (allRulesSatisfied){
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

    public evaluateRule = async ((
        rule: Rule,
        destination: string,.
        requestContext: RequestContext,
        dataFieldsMap: SimpleMap<InsuranceAppDataValue>,
        isFutureSearch: boolean
    ): Promise<boolean> => {
if (rule === null l rule === undefined l rule.field === null || rule.field === undefined){
            return false;
        }

        const targetDataValue = dataFieldsMap.find(rule.field);

        if(!targetDataValue){
            // data field value is not set in insurance app, so rule fails
            return false;
        }

        if (rule.evaluate && !isFutureSearch) {
                 .. a custom rule is specified

            const customRule = this.customRuleRegistry.find(rule.evaluate);

            if (!customRule){
                logger.error('ERRoR - Custom progress rule has no implemented handler.', {
                    requestContext,
                    rule,
                    destination,
                });
                return false;
            }

            const ruleKey: string = createCustomProgressRuleKey(customRule, rule);
            const cachedRuleResult: CustomProgressRuleResult = this.ruleResults.find(ruleKey);

            if (cachedRuleResult && this.executedRules.has(cachedRuleResult)) {
                // rule was already checked ... skip re-processing
                return cachedRuleResult.matched;
            }

            if(
                cachedRuleResult &&
!this.checkIfRerunRequired(requestContext.corrId, cachedRuleResult, dataFieldsMap)
            } {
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
            };
            this.ruleResults.set(result.resultKey, result);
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
if (!previousResult.associatedDataValues || previousResult.associatedDataValues.size
            return true;
        }

const entries: [string, stringl[] = Array.from(previousResult.associatedDataValues.entries());
        for (let i = 0; i < entries.length; i++) {
            const fieldCode = entries[i][o];

            if (!dataFieldsMap.has(fieldCode) l !dataFieldsMap.find(fieldCode)) {
logger.warn('wARN - Datafield has been removed from the data values collection.',{
                    corrId,
                    fieldCode,
                });
                return true;
            }

            const previousValue = entries[i][1];

            if (previousValue !== dataFieldsMap.find(fieldCode).value) {
logger.info('Datafield has been updated. Re-running rule.', { corrId, fieldCode, previousResult });
                return true; /l relevant data fields have been updated ... re-run rule
            }
        }

        return false;
    };
}
