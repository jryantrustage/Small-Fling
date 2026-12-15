import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { InsuranceSegmentJsonobj } from '. ../../models/InsuranceSegmentJsonobj.js';
import { insuranceApputils } from '../InsuranceApputils.js';

export const isProgressDataFieldSet = (
    segment: InsuranceSegmentJsonobj,
    dataFieldsMap: Map<string, InsuranceAppDataValue>
): boolean => {
    if (!segment.fieldGroups || segment.fieldGroups.length === 0) {
        return false;
    }

    // both "progress" and "submit" usage fields are supposed to be in a "progress" group
    const progressFieldGroups = segment.fieldGroups.filter(
(fieldGroup) => fieldGroup.groupType === 'progress' && !fieldGroup.hidden && fieldGroup.dataFields
    );

    if (progressFieldGroups.length > 0) {
// The last visible one with fields should be the one that causes it to Progress. Really, there should only be one, but this is a safety net.
        const lastFieldGroup = progressFieldGroups[progressFieldGroups.length - 1l;

        if (lastFieldGroup.dataFields){
            const progressDataField = lastFieldGroup.dataFields.find(
                (df) => df.usage === 'progress' || df.usage === 'submit'
            };
            if ((progressDataField && progressDataField.fieldCode) {
return insuranceAppUtils.dataFieldIsSet(progressDataField.fieldCode, dataFieldsMap);
            }
        }
    }

    return false;
};
