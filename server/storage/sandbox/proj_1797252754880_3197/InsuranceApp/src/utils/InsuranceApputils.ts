/* eslint-disable class-methods-use-this, no-param-reassign */
import { logger } from 'cmfg-dlx-common';
import { Base64 } from 'js-base64';
import moment from 'moment';
import type { InsuranceAppDataValue } from '../models/components/InsuranceAppDataValue.js';
import type { Exposition } from '../models/components/Exposition.js';
import type { Progress } from '../models/components/Progress.js';
import type { ProgressItem } from '../models/components/ProgressItem.js';
import type { InsuranceApplication } from '../models/InsuranceApp.js';
import type { InsuranceSegment } from '../models/InsuranceSegment.js';
import type { InsuranceSegmentJsonobj } from '../models/InsuranceSegmentJsonobj.js';
import { dlxTenantApiclient } from './DlxTenantApiclient.js';
import { findInMap } from './Maputils.js';
import type { CustomProgressRuleResult } from './progress/CustomProgressRuleResult.js';
import type { RequestContext } from './RequestContext.js';
import { SimpleMap } from './SimpleMap.js';
import {
    APP_STATE_STARTED,
    APP_STATE_IN_PROGRESS,
    APP_STATE_EXPIRED,
    APP_STATE_RATE_LIMIT_REACHED,
} from '../models/InsuranceAppstates.js';
import { dateutils } from './Dateutils.js';
import { dataFieldInventory as dfi } from '../models/DataFieldInventory.js';

const configExpireTime = process.env.APP_EXPIRE_TIME_MINUTES;
export const APP_EXPIRE_TIME_MINUTES = configExpireTime ? +configExpireTime : 5;

// ToDo: Transform this class into a list of constants instead of a class itself.
export class InsuranceApputils {
    /**
* Runs through the 'ProgressItem[j' and updates the display value based on the'DisplayRule[]'
      @param progressItems The ''ProgressItem[j' to update
       @param dataFieldsMap The map of current InsuranceAppDataValues
     */
    public static runDisplayRulesOnProgressItems = (
        progressItems: ProgressItem[],
        dataFieldsMap: Map<string, InsuranceAppDataValue>
    ): void => {
        progressItems?.forEach((progItem) => {
            // No displayRules, leave display as is
            if (!progItem.displayRules || progItem.displayRules.length === 0) {
                return;
            }

            // if at least 1 rule passes, display it
            progItem.display = progItem.displayRules.some((rule) => {
                // no field or data fields to lookup yet, then don't display
                if (!rule.field || !dataFieldsMap) {
                    return false;
                }

                const fieldItem = dataFieldsMap.get(rule.field);
                return fieldItem ? fieldItem.value === rule.value : false;
            });
        });
    };

public dataFieldIsSet = (fieldCode: string, dataFieldsMap: Map<string, InsuranceAppDataValue>): boolean => {
        if (!dataFieldsMap.has(fieldCode)){
            return false;
        }

        const dataValue = findInMap(dataFieldsMap, fieldCode);

        if (dataValue === null || dataValue === undefined) {
            return false;
        }

        if (dataValue.value === null || dataValue.value === undefined) {
            return false;
        }

        return `${dataValue.value}`.trim() !== ';
    };

public getDataFieldValue = (fieldCode: string, dataFieldsMap: Map<string, InsuranceAppDataValue>): string => {
        if (!dataFieldsMap?.has(fieldCode)){
            return null;
        }

        const dataValue = dataFieldsMap.get(fieldCode);

        if (dataValue === null || dataValue === undefined) {
            return null;
        }

        return dataValue.value;
    };

    public setDataFieldValue = (
        dataFieldsMap: Map<string, InsuranceAppDataValue>,
        fieldCode: string,
        value: string
    ): void => {
        const df = dataFieldsMap.get(fieldCode);
        if(df){
            df.value = value;
            return;
        }
        dataFieldsMap.set(fieldCode, {
            fieldCode,
            value,
        });
    };

    public getDataFieldValues = (
        dataFieldsMap: Map<string, InsuranceAppDataValue>,
          ..fieldCodes: stringl]
    ):(string | undefined)[] => {
        return fieldCodes.map((fc) => this.getDataFieldValue(fc, dataFieldsMap));
    };

    public checkDatafieldChanged = (
        fieldCode: string,
        originalDataValues: Map<string, InsuranceAppDataValue>,
        dataValues: Map<string, InsuranceAppDataValue>
    ): boolean => {
        if (originalDataValues.has(fieldCode) && !dataValues.has(fieldCode)) {
            return true;
        }

        if (!originalDataValues.has(fieldCode) && dataValues.has(fieldCode)) {
            return true;
        }

        const originalValue = originalDataValues.get(fieldCode);
        const newValue = dataValues.get(fieldCode);

        const originalValueSet: boolean = originalValue !== null && originalValue !== undefined;
        const newValueSet: boolean = newValue !== null && newValue !== undefined;

return (originalValueSet ? originalValue.value : null) !== (newValueSet ? newValue.value : null):
    };

public isTrue = (fieldCode: string, dataValues: Map<string, InsuranceAppDataValue>): boolean => {
        return this.checkSetValue(fieldCode, dataValues, 'true');
    };

public isFalse = (fieldCode: string, dataValues: Map<string, InsuranceAppDataValue>): boolean => {
        return this.checkSetValue(fieldCode, dataValues, 'false');
    };

public getFirstSetDataValue = (fieldCodes: string[], dataValues: Map<string, InsuranceAppDataValue>): string => {
const setField = fieldCodes.find((fieldCode) => this.dataFieldIsSet(fieldCode, dataValues));

        if (!setField) {
            return null;
        }

        return findInMap(dataValues, setField).value;
    };

    /**
     * This method assumes at most one of the provided fields was updated
     * and returns the field code associated with that updated field.
      @param fieldCodes
     * @param latestDataValues
      @param originalDataValues
     */
    public getLastUpdatedDataValue = (
        fieldCodes: string[],
        latestDataValues: Map<string, InsuranceAppDataValue>,
        originalDataValues: Map<string, InsuranceAppDataValue>
    ): string => {
        let updatedDataValue: string;
        // eslint-disable-next-line no-restricted-syntax
        for (const fieldCode of fieldCodes) {
            const [originalFieldValue] = this.getDataFieldValues(originalDataValues, fieldCode);
            const [latestFieldValue] = this.getDataFieldValues(latestDataValues, fieldCode);
            if ((latestFieldValue !== originalFieldValue) {
                updatedDataValue = latestFieldValue;
                break;
            }
        }
        return updatedDataValue;
    };

    /**
     * This method sets the exposition for the segment and the fieldGroups
      * within the segment (exposition substitution)
      @param corrId
       @param segment
       @param postExpoJson
       @param dfMap
       @param tenantId
     */
    public async setExpositionForSegment(
        corrId: string,
        segment: InsuranceSegmentJsonobj,
        dfMap: Map<string, InsuranceAppDataValue>,
        tenantId: string
    ) {
        const dataFieldsMap = new SimpleMap(dfMap);

// If we have exposition substitutions, replace exposition text of current segment withit. Do this before any post-exposition replacements.
await this.checkAndSubstituteExposition(segment.exposition, dataFieldsMap, corrId, tenantId);

        // If an expositions content is an empty string remove it here so we do not
        // render empty exposition components
        if (segment.exposition) {
            segment.exposition = segment.exposition.filter((expo) => {
                return expo.content !== '';
            });
        }

        delete segment.progressTo; // don't include "progressTo" in what we send to CDx
// loop through expositions and remove any substitutions so they won't be included in what we sent to CDX
        const exposArray = segment.exposition;
        if (undefined !== exposArray && exposArray !== null) {
            // eslint-disable-next-line no-restricted-syntax
            for (const expo of exposArray) {
                delete expo.substitutions;
            }
        }

        if (!Array.isArray(segment.fieldGroups)) {
            return;
        }

        // substitute exposition for fieldGroups within the segment
        await Promise.all(
            segment.fieldGroups.map(async (fieldGroup) => {
await this.checkAndSubstituteExposition(fieldGroup.exposition, dataFieldsMap, corrId, tenantId);

                // If an expositions content is an empty string remove it here so we do not
                // render empty exposition components
                if (fieldGroup.exposition){
                    fieldGroup.exposition = fieldGroup.exposition.filter((expo) => {
                        return expo.content !== '';
                    });
                }

// loop through expositions and remove any substitutions so they won't be included in what we send back
                const exposArray = fieldGroup.exposition;
                if (undefined !== exposArray && exposArray !== null) {
                    // eslint-disable-next-line no-restricted-syntax
                    for (const expo of exposArray) {
                        delete expo.substitutions;
                    }
                }
            }]
        };
    }

    public setDataFieldsInResponseSegment(
        corrId: string,
        segment: InsuranceSegmentJsonobj,
        dfMap: Map<string, InsuranceAppDataValue>
    ) {
        const dataFieldsMap = new SimpleMap(dfMap);

        if (!segment.fieldGroups){
            return;
        }

        segment.fieldGroups.map((fieldGroup) => {
            // create a map of the datafields in each fieldGroup, and process each one
            if ((fieldGroup.dataFields != null) {
                fieldGroup.dataFields.forEach((dataField) => {
                    if(
                        dataField === null ll
                        dataField === undefined Il
                        dataField.fieldCode === null ll
                        dataField.fieldCode === undefined
                    ) {
                        return;
                    }
                    const df = dataFieldsMap.find(dataField.fieldCode);
                    if (undefined !== df){
                        dataField.value = df.value;
                    }
                });
            }
            return undefined; // used for linting
        });
    }

public filterDisplayProgressItems(responseProgress: Progress, dataFieldsMap: Map<string,InsuranceAppDataValue>){
        if (!responseProgress?.progressItemList) {
            return;
        }

        // rule the DisplayRules to update the display value
InsuranceApputils.runDisplayRulesOnProgressItems(responseProgress.progressItemList,dataFieldsMap);

        // now filter out only the ones we are displaying
responseProgress.progressItemlist = responseProgress.progressItemList.filter((progItem)
            if (progItem.display){
                delete progItem.displayRules; // don't include display rules in response
                return true;
            }

            return false;
        });
    }

public customRuleResultsTostring = (map: Map<string, CustomProgressRuleResult> undefined): string => {
        if(!map){
            return Base64.encode('[]');
        }

        const entries = Array.from(map.entries());
        const entriesFormatted = entries.map((entry) => {
            return[
                entry[o].
                {
                    resultKey: entry[1].resultKey.
                    matched: entry[1].matched,
                    associatedDataValues: Array.from(entry[1].associatedDataValues.entries()),
                },
            ];
        });

        return Base64.encode(JSON.stringify(entriesFormatted));
    };

public customRuleResultsFromString = (base64: string): Map<string, CustomProgressRuleResult> => {
        if(!base64){
            return new Map<string, CustomProgressRuleResult>();
        }

        const entries = JSON.parse(Base64.decode(base64));
        const entriesFormatted = entries.map((entry) => {
            const key: string = entry[o];
            const unpackedResult = entry[1];

            const result = {
                resultKey: unpackedResult.resultKey,
                matched: unpackedResult.matched,
associatedDataValues: new Map<string, string>(unpackedResult.associatedDataValues),
            } as CustomProgressRuleResult;

            return [key, result];
        });

        return new Map<string, CustomProgressRuleResult>(entriesFormatted);
    };

    public isReviewSegment(segmentCode: string) {
const submitSegments: string[] = ['SEGMENT-REVIEW-AND-SUBMIT', 'SEGMENT-VOICE-SIGNATURE'J;
        if (segmentCode != null){
return submitSegments.some((submitSegment) => segmentCode.startsWith(submitSegment));
        }
        return false;
    }

public getCurrentSegment = (insuranceApp: InsuranceApplication, requestBody: any): InsuranceSegment => {
        if (insuranceApp.segments === null || insuranceApp.segments === undefined) {
            return null;
        }

        if ((requestBody === null || requestBody === undefined) {
            return null;
        }

        const sectionNumber: number = requestBody.currentSection;
        const segmentNumber: number = requestBody.currentSegment;

        if(
            sectionNumber === null ll
            sectionNumber === undefined |l
            segmentNumber === null |l
            segmentNumber === undefined
        } {
            return null;
        }

        return insuranceApp.segments.find(
(segment) => segment.sectionNumber === sectionNumber && segment.segmentNumber === segmentNumber
        };
    };

    public logContext = (requestContext: RequestContext): any => {
        if (!requestContext){
            return {};
        }
const insuranceAppId = requestContext.insuranceApp ? requestContext.insuranceApp.insuranceAppId : '';
        return
            corrId: requestContext.corrId,
            insuranceAppId,
        };
    };

    public evaluateInsuranceFormRule = async (
        rule: any,
        fieldValue: string,
        corrId: string,
        dataFieldsMap: Map<string, InsuranceAppDataValue>,
        tenantId?: string
    ] => {
        switch ((rule.evaluate){
            case 'isTextMessagingEnabled':
                return this.isTextMessagingEnabled(corrId, tenantId);
            default:
                logger.error('ERRoR - Unexpected "evaluate" attribute on rule', {
                    correlationId: corrId,
                    rule: JSON.stringify(rule),
                    fieldValue,
                });
                return undefined;
        }
    };

    public async isTextMessagingEnabled(corrId: string, tenantId: string): Promise<string> {
        const tenant = await dlxTenantApiclient.getTenant(corrId, tenantId);
        return tenant.isTextMessagingEnabled ? 'true' : 'false';
    }

    public getUniquestateTransitionCode(startState: string, finalstate: string): string {
        return `${startstate.toUpperCase()}-->${finalstate.toupperCase()}';
    }

    public makeSubmittedDate = (): string => {
        return moment(new Date()).format('YYYY-MM-DD HH:mm:ss');
    };

    private checkSetValue = (
        fieldCode: string.
        dataValues: Map<string, InsuranceAppDataValue>,
        result: string
    ): boolean => {
        const currentlySet: boolean =
dataValues.has(fieldCode) && dataValues.get(fieldCode) !== null && dataValues.get(fieldCode) !== undefined;

        if (!currentlySet){
            return result === null || result === undefined;
        }

        return dataValues.get(fieldCode).value === result;
    };

    public async checkAndSubstituteExposition(
        expositionArray: Exposition[],
        dataFieldsMap: SimpleMap<InsuranceAppDataValue>,
        corrId: string,
        tenantId: string
    ): Promise<void> {
        if (undefined !== expositionArray && expositionArray != null) {
            // eslint-disable-next-line no-restricted-syntax
            for (const expo of expositionArray) {
                if (undefined !== expo.substitutions) {
                    // Use the first substitution that passes all its rules
                    // eslint-disable-next-line no-restricted-syntax
                    for (const subst of expo.substitutions) {
                        // loop through rules, if any fail, skip this substitution
                        if (undefined !== subst.rules) {
                            let passed = true;
                            // eslint-disable-next-line no-restricted-syntax
                            for (const rule of subst.rules) {
                                if (rule === undefined || rule === null) {
                                     // eslint-disable-next-line no-continue
                                    continue;
                                 }
if (rule.field !== null && undefined !== rule.field && dataFieldsMap !== null){
                                     // if data field value != rule.value, skip expo
                                    const item = dataFieldsMap.find(rule.field);
if (rule.evaluate && item.value !== undefined && item !== undefined){
                                         // eslint-disable-next-line no-await-in-loop
                                         const result = await this.evaluateInsuranceFormRule(
                                             rule,
                                             item.value,
                                             corrId,
                                             dataFieldsMap,
                                             tenantId
                                         ];
                                         if (result === undefined) {
                                             passed = false;
                                             break;
                                         }
                                         if (result !== rule.value) {
                                             passed = false;
                                             logger.debug(
`insurance app ${rule.field}, evaluate${rule.evaluate} != ${rule.value}, set to ${item.value}, skip substitution: ${expo.content}`,
                                                 { correlationId: corrId }
                                             ];
                                             break;
                                         }
                                     } else if (undefined === item) {
                                         // value not set in insurance app, so rule fails
                                         passed = false;
                                         logger.debug(
`insurance app ${rule.field} not set, skip substitution: ${expo.content}`,
                                             {
                                                 correlationId: corrId,
                                             }
                                         ];
                                         break;
                                     } else if (item.value !== rule.value) {
                                         // value set in insurance app != rule value, so fail
                                         passed = false;
                                         logger.debug(
`insurance app ${rule.field} != ${rule.value}, set to ${item.value}, skip postExpo: ${expo.content}`,
                                             {
                                                 correlationId: corrId,
                                             }
                                         ];
                                         break;
                                     }
                                 } else {
                                    logger.error(
'ERROR - dataFieldsMap is null or substitution rule missing "field" attribute',
                                         {
                                             correlationId: corrId,
                                             SubstitutionRule: subst,
                                         }
                                     ];
                                 }
                            }
// if all rules passed, make the substitution and we"re done with this exposition.
                            if(passed){
                                expo.content = subst.substitution;
logger.debug('we passed all the rules, so make the substitution: $expo.content}', {
                                    correlationId: corrId,
                                 });
                                break;
                            }
                        else {
                            // no rules, so something is wrong. Substitutions must have rules.
                            logger.debug(
`no rules, so something is wrong and we do not make the substitution: ${expo.content}`,
                                {
                                    correlationId: corrId,
                                 }
                             };
                        }
                    }
                else
logger.debug(`no content substitutions, using unaltered content: ${expo.content}`, {
                        correlationId: corrId,
                    });
                }
            }
        }
    }

    public isAppExpired = (insuranceApp: InsuranceApplication): boolean => {
        const { recordstate: rs  = insuranceApp;
        if (rs === APP_STATE_EXPIRED){
            return true;
        }
        return(
(rs === APP_STATE_STARTED  rs === APP_STATE_IN_PROGRESS |] rS === APP_STATE_RATE_LIMIT_REACHED) &&
            dateUtils.isAppUpdateExpired(insuranceApp, APP_EXPIRE_TIME_MINUTES)
        };
    };

public urlwithHttps(url: string | undefined, defaultUrl: string | undefined = undefined):string | undefined {
        let urlstr = url || defaultUrl;
        if (undefined !== urlstr && urlstr !== null && urlstr.length > 0) {
            if (!urlstr?.startsWith('http')){
                urlstr = `https://${urlstr}';
            }
            return urlstr;
        }
        return undefined;
    }

    public getUnderwritingclass(dataValues: Map<string, InsuranceAppDataValue>): string {
        let underwritingClass =
            dataValues.get(dfi.LifeInsuranceAppApprovedUnderwritingClass)?.value ??
            dataValues.get(dfi.startAppUnderwritingClass)?.value ??
            undefined;
        if(!underwritingClass){
            underwritingClass = this.determineDefaultUnderwritingClass(
                dataValues.get(dfi.LifeInsuranceProductCode)?.value ?? '',
                dataValues.get(dfi.TobaccoUse)?.value ?? '
            };
        }
        return underwritingClass;
    }

    public determineDefaultUnderwritingclass(productCode: string, tobaccoUse: string): string {
        let normalizedTobaccoUse: boolean;
        let underwritingClass: string;
        switch (tobaccoUse?.toString()) {
            case 'true':
                normalizedTobaccoUse = true;
                break;
            case 'false':
                normalizedTobaccoUse = false;
                break;
            default:
                normalizedTobaccoUse = false;
        }
        if (normalizedTobaccoUse){
            switch ((productCode?.toString()) {
                case '2024 MSIWLALB':
                    underwritingClass = 'Preferred Tobacco';
                    break;
                case '2017 SITERM80 B2':
                    underwritingclass = 'Standard Tobacco';
                    break;
                default:
                    underwritingclass = 'Standard';
            }
        else {
            switch (productCode?.toString()) {
                case '2024 MSIWLALB':
                    underwritingClass = 'Preferred Non-Tobacco';
                    break;
                case '2017 SITERM80 B2':
                    underwritingClass = 'Standard Non-Tobacco';
                    break;
                default:
                    underwritingClass = 'Standard';
            }
        }
        return underwritingClass;
    }
}

export const insuranceApputils = new InsuranceApputils();
