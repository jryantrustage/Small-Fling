import { logger } from 'cmfg-dlx-common';
import type { DataField } from '../../models/components/DataField.js';
import type { FieldGroup } from '../../models/components/FieldGroup.js';
import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import { GroupType } from '../../models/components/GroupType.js';
import type { PresentationRule } from '../../models/components/PresentationRule.js';
import type { InsuranceSegmentJsonobj } from '../../models/InsuranceSegmentJsonobj.js';
import { repeatableFieldGroupUtil } from '../repeatableFieldGroup/RepeatableFieldGroupUtil.js';
import { isProgressDataFieldSet } from './Navigationutils.js';
import type { SimpleMap } from '../SimpleMap.js';
import { customCompletenessEvaluator } from './CustomCompletenessEvaluator.js';
import type { RequestContext } from '../RequestContext.js';

const propertiesAreComplete = (usage: 'input' I 'progress' I 'submit', hidden: boolean,required: boolean): boolean =>
    hidden === true || (!required && usage !== 'progress' && usage !== 'submit');

const checkDataFieldSet = (
    corrId: string,
    dataField: DataField,
    dataFieldsMap: SimpleMap<InsuranceAppDataValue>
): boolean => {
    if(
        dataField === null ll
        dataField === undefined ll
        dataField.fieldCode === null ll
        dataField.fieldCode === undefined
    ) {
logger.info('CompletenessChecker => data field is not defined. Segment is incomplete.',
            corrId,
            dataField,
        });
        return false;
    }

    if ((!dataFieldsMap.has(dataField.fieldCode)) {
logger.info('CompletenessChecker => data field is not present in data values map. Segment is incomplete.', {
            corrId,
            dataField,
        });
        return false;
    }

    const { value } = dataFieldsMap.find(dataField.fieldCode);

const valueIsSet: boolean = value !== null && value !== undefined && `${value}`.trim() !==

    if (!valueIsSet){
logger.info('CompletenessChecker => data field is not set. Segment is incomplete.', corrId, dataField });
    }

    return valueIsSet;
};

const checkPresentationRule = (
    corrId: string,
    dataField: DataField,
    PresentationRule: PresentationRule,
    dataFieldsMap: SimpleMap<InsuranceAppDataValue>
): boolean => {
    if (!PresentationRule.field){
logger.error('ERRoR - CompletenessChecker => presentation rule has no "field" attributedefined.',
            corrId,
            dataField,
            PresentationRule,
        });
        return false;
    }

    if (!PresentationRule.value) {
logger.error('ERRoR - CompletenessChecker => presentation rule has no "value" attributedefined.',{
            corrId,
            dataField,
            PresentationRule,
        });
        return false;
    }

    const dataValue = dataFieldsMap.get(PresentationRule.field);
    if (!dataValue?.value){
        return false;
    }

    const operator = presentationRule.operator l 'EQUAL';
    let valueMatches: boolean;

    if (operator === 'NOT_EQUAL') {
valueMatches = presentationRule.value !== dataValue.value && presentationRule.value !=='ANY_VALUE';
    } else {
valueMatches = presentationRule.value === dataValue.value l presentationRule.value ==='ANY_VALUE';
    }

    if (valueMatches){
        logger.debug('CompletenessChecker => presentation rule match found.', {
            corrId,
            PresentationRule,
            dataField,
            valueMatches,
        });
    }

    return valueMatches;
};

export const dataFieldIsComplete = (
    corrId: string,
    dataField: DataField,
    dataFieldsMap: SimpleMap<InsuranceAppDataValue>
): boolean => {
    if (!dataField.fieldCode){
logger.error('ERRoR - Data field has no "fieldCode" attribute defined.', { corrId, dataField );
        return true;
    }

if (dataField.usage !== 'input' && dataField.usage !== 'progress' && dataField.usage !=='submit'){
        // data field is not an input-driven field ... it is complete by default
        return true;
    }

    const matchingPresentationRule = dataField.presentationRules
        ? dataField.presentationRules.reduce((previousRule, currentRule) => {
const isMatch = checkPresentationRule(corrId, dataField, currentRule, dataFieldsMap);
              if(isMatch){
                  const { field, value, required, hidden } = currentRule;
                  // merge the current match into any previous matches
                  const nextRule = previousRule

                             ...previousRule,
                            field,
                            value,
                               .(required !== undefined && { required ),
                              ..(hidden !== undefined && { hidden }),
                        }
                        currentRule;
                  return nextRule;
              }
              return previousRule;
          }, undefined)
        : undefined;

    const required =
matchingPresentationRule?.required === undefined ? dataField.required : matchingPresentationRule.required;
const hidden = matchingPresentationRule?.hidden === undefined ? dataField.hidden : matchingPresentationRule.hidden;
    const completeBeforePresentationRules = propertiesAreComplete(
        dataField.usage,
        dataField.hidden,
        dataField.required
    ];
const completeAfterPresentationRules = propertiesAreComplete(dataField.usage, hidden, required);
    // determine if presentation rules changes if this field is required for logging purposes
const presentationRulesChangesCompleteness = completeAfterPresentationRules !== completeBeforePresentationRules;

    if (completeAfterPresentationRules) {
        if (presentationRulesChangesCompleteness){
// if the presentation rule makes the field hidden or NoT required, then it is complete
logger.info('CompletenessChecker => presentation rule changed data field to be NoT required.',{
                corrId,
                matchingPresentationRule,
                dataField,
            });
        }
        return true;
    }

    const valueIsSet: boolean = checkDataFieldSet(corrId, dataField, dataFieldsMap);
    if (!valueIsSet && presentationRulesChangesCompleteness) {
        logger.info(
'CompletenessChecker => presentation rule changed data field to be required, and it is NoT set. Segment is incomplete.',
            {
                corrId,
                matchingPresentationRule,
                dataField,
            }
        };
    }
    return valueIsSet;
};

export const fieldGroupIsComplete = (
    corrId: string,
    fieldGroup: FieldGroup,
    dataFieldsMap: SimpleMap<InsuranceAppDataValue>
): boolean => {
    if (!fieldGroup?.dataFields){
        return true; // ToDo -> check "required" and "hidden" attributes??
    }

return !fieldGroup.dataFields.some((dataField) => !dataFieldIsComplete(corrId, dataField,dataFieldsMap));
};

export const repeatingFieldGroupIsComplete = (
    corrId: string,
    fieldGroup: FieldGroup,
    dataFieldsMap: SimpleMap<InsuranceAppDataValue>
): boolean => {
    if (!fieldGroup?.dataFields){
        return true;
    }
const expandedFieldGroups = repeatableFieldGroupUtil.expandFieldGroup(fieldGroup, dataFieldsMap);

    return !expandedFieldGroups.some((expandedFieldGroup) =>
expandedFieldGroup.dataFields?.some((dataField) => !dataFieldIsComplete(corrId, dataField,dataFieldsMap))
    ];
};

export const segmentIsComplete = (
    requestContext: RequestContext,
    segment: InsuranceSegmentJsonobj.
    dataFieldsMap: SimpleMap<InsuranceAppDataValue>
): boolean => {
    const { corrId } = requestContext;
    if (!segment.visited && !isProgressDataFieldSet(segment, dataFieldsMap)) {
        logger.info(
'CompletenessChecker => segment has NoT been visited, and no progress dataFields have been provided. Segment is incomplete.',
            {
                corrId,
                segmentName: segment.segmentCode,
            }
        };
        return false;
    }

const customEvaluatorResult = customCompletenessEvaluator.segmentIsComplete(requestContext,segment, dataFieldsMap);
    if (!customEvaluatorResult.isComplete){
        return false;
    }

    if (!segment.fieldGroups) {
        return true;
    }

    return !segment.fieldGroups.some((fieldGroup) => {
// Skip hidden field groups - they are not visible to the user and should not block completeness
        if (fieldGroup.hidden){
            return false;
        }
// Repeatable field group's base field codes will always be empty so custom logic is required do completeness checks
        return fieldGroup.groupType === GroupType.REPEATABLE
            ? !repeatingFieldGroupIsComplete(corrId, fieldGroup, dataFieldsMap)
            : !fieldGroupIsComplete(corrId, fieldGroup, dataFieldsMap);
    });
};
