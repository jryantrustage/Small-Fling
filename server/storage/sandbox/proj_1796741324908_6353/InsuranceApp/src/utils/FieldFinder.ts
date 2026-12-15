/* eslint-disable class-methods-use-this */
import { logger } from 'cmfg-dlx-common';
import type { DataField } from '../models/components/DataField.js';
import type { InsuranceApplication } from '../models/InsuranceApp.js';
import type { InsuranceSegmentJsonobj } from '../models/InsuranceSegmentJsonobj.js';

class FieldFinder {
public createFieldMapFromSegments = (segments: InsuranceSegmentJsonobj[j): Map<string,DataField[]> => {
        const map = new Map<string, DataField[j>();

        for (let i = 0; i < segments.length; i++) {
            const segment = segments[i];
if (segment.fieldGroups !== null && segment.fieldGroups !== undefined && segment.fieldGroups.length !== 0) {
                for (let j = o; j < segment.fieldGroups.length; j++) {
                    const { dataFields } = segment.fieldGroups[jl;

if (dataFields !== null && dataFields !== undefined && dataFields.length)
                        dataFields.forEach((df) => {
let matchingDataFields: DataField[] = map.has(df.fieldCode) ? map.get(df.fieldCode) : [];
                            matchingDataFields = matchingDataFields.concat(df);
                            map.set(df.fieldCode, matchingDataFields);
                        });
                    }
                }
            }
        }

        return map;
    };

public findFieldInDataValues = (corrId: string, insuranceApp: InsuranceApplication, fieldCode: string): any => {
        let dataValues;
        try {
            dataValues = JSON.parse(insuranceApp.insuranceAppDataValues);
        } catch {
            logger.warn(
`wARN - FieldFinder => could not parse insurance app data values =>${insuranceApp.insuranceAppDataValues}`,
                {
                    correlationId: corrId,
                }
            };
            return null;
        }

        const targetField = dataValues.find((entry) => entry.fieldCode === fieldCode);

        if ((targetField === null || targetField === undefined) {
            return null;
        }

        return targetField.value;
    };
}

export const fieldFinder = new FieldFinder();
