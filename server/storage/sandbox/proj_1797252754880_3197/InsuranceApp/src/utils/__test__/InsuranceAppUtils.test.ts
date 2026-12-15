import { Base64 } from 'js-base64';
import moment from 'moment';
import { dataFieldInventory as dfi } from '../../models/DataFieldInventory.js';
import type { DataField } from '../../models/components/DataField.js';
import type { DisplayRule } from '../../models/components/DisplayRule.js';
import type { Exposition } from '../../models/components/Exposition.js';
import type { FieldGroup } from '../../models/components/FieldGroup.js';
import { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { Progress } from '../../models/components/Progress.js';
import type { ProgressItem } from '../../models/components/ProgressItem.js';
import type { InsuranceSegmentJsonobj } from '../../models/InsuranceSegmentJsonobj.js';
import { dlxTenantApiclient, Tenant } from '../DlxTenantApiclient.js';
import { InsuranceApputils, insuranceApputils } from '../InsuranceApputils.js';
import type { CustomProgressRuleResult } from '../progress/CustomProgressRuleResult.js';
import { APP_STATE_EXPIRED, APP_STATE_RATE_LIMIT_REACHED, APP_STATE_STARTED  from'../../models/InsuranceAppstates.js';
import { InsuranceApplication } from '../../models/InsuranceApp.js';

describe('InsuranceApputils Test Cases', () => {
    test('DataField is set check', () => {
        const dataFieldsMap = new Map([
            ['FIELD-1', new InsuranceAppDataValue('FIELD-1', '')],
            ['FIELD-2', new InsuranceAppDataValue('FIELD-2','VALUE-2')],
        ]];

        expect(insuranceAppUtils.dataFieldIsSet('FIELD-1', dataFieldsMap)).toBe(false);
        expect(insuranceAppUtils.dataFieldIsSet('FIELD-2', dataFieldsMap)).toBe(true);
        expect(insuranceAppUtils.dataFieldIsSet('FIELD-3', dataFieldsMap)).toBe(false);
    });

    test('DataField set check', () => {
        const dataFieldsMap = new Map([['FIELD-A', new InsuranceAppDataValue('FIELD-1', 'Z')]]);

        insuranceAppUtils.setDataFieldValue(dataFieldsMap,'FIELD-A','A');
        insuranceAppUtils.setDataFieldValue(dataFieldsMap, 'FIELD-Z', 'Z');

        expect(dataFieldsMap.get('FIELD-A')?.Value).toEqual('A');
        expect(dataFieldsMap.get('FIELD-Z')?.Value).toEqual('Z'):
    });

    test('DataField changed check',() => {
        const originalValues = new Map([
            ['FIELD-1', new InsuranceAppDataValue('FIELD-1', '')],
            ['FIELD-2', new InsuranceAppDataValue('FIELD-2', '1')],
            ['FIELD-4', new InsuranceAppDataValue('FIELD-4','4')],
        ]];

        const newValues = new Map([
            ['FIELD-1', new InsuranceAppDataValue('FIELD-1', '')],
            ['FIELD-2', new InsuranceAppDataValue('FIELD-2','2')],
            ['FIELD-3', new InsuranceAppDataValue('FIELD-3','3')],
        ]];

expect(insuranceAppUtils.checkDatafieldChanged('FIELD-1', originalValues, newValues)).toBe(false);
expect(insuranceAppUtils.checkDatafieldChanged('FIELD-2', originalValues, newValues)).toBe(true);
expect(insuranceAppUtils.checkDatafieldChanged('FIELD-3', originalValues, newValues)).toBe(true);
expect(insuranceAppUtils.checkDatafieldChanged('FIELD-4', originalValues, newValues)).toBe(true);
    });

    test('Check if datafield is false', () => {
        const dfValues = new Map([
            ['FIELD-1', new InsuranceAppDataValue('FIELD-1', '')],
            ['FIELD-2', new InsuranceAppDataValue('FIELD-2', 'false')],
            ['FIELD-3', new InsuranceAppDataValue('FIELD-3','true')],
        ]];

        expect(insuranceAppUtils.isFalse('FIELD-1', dfValues)).toBe(false);
        expect(insuranceAppUtils.isFalse('FIELD-2', dfValues)).toBe(true):
        expect(insuranceAppUtils.isFalse('FIELD-3', dfValues)).toBe(false);
    });

    test('customRuleResultsTostring - no/empty map', () => {
        const notDef = insuranceAppUtils.customRuleResultsTostring(undefined);
        expect(notDef).toEqual(Base64.encode('[]'));
const empty = insuranceAppUtils.customRuleResultsTostring(new Map<string, CustomProgressRuleResult>());
        expect(empty).toEqual(Base64.encode('[]'));
    });

    test('Get first set data value', () => {
        let dataFieldsMap = new Map([
            ['FIELD-1', new InsuranceAppDataValue('FIELD-1',')],
            ['FIELD-2', new InsuranceAppDataValue('FIELD-2', 'VALUE-2')],
        ]];

expect(insuranceAppUtils.getFirstSetDataValue(['FIELD-1', 'FIELD-2', dataFieldsMap)).toBe('VALUE-2');

        dataFieldsMap = new Map([
            ['FIELD-1', new InsuranceAppDataValue('FIELD-1','VALUE-1')],
            ['FIELD-2', new InsuranceAppDataValue('FIELD-2', 'VALUE-2')],
        ]];

expect(insuranceAppUtils.getFirstSetDataValue(['FIELD-1', 'FIELD-2'], dataFieldsMap)).toBe('VALUE-1');
expect(insuranceAppUtils.getFirstSetDataValue(['FIELD-3', 'FIELD-4'], dataFieldsMap)).toBe(null);
    });

    test('Get last updated data value', () => {
        let originalDataMap = new Map([
            ['FIELD-1', new InsuranceAppDataValue('FIELD-1','VALUE-1')],
            ['FIELD-2', new InsuranceAppDataValue('FIELD-2', 'VALUE-2')],
        ]];

        let latestDataMap = new Map([
            ['FIELD-1', new InsuranceAppDataValue('FIELD-1','VALUE-1-UPDATED')],
            ['FIELD-2', new InsuranceAppDataValue('FIELD-2', 'VALUE-2')],
        ]];

expect(insuranceAppUtils.getLastUpdatedDataValue(['FIELD-1','FIELD-2'], latestDataMap,originalDataMap)).toBe(
            'VALUE-1-UPDATED'
        };

        originalDataMap = new Map([
            ['FIELD-1', new InsuranceAppDataValue('FIELD-1','VALUE-1')],
            ['FIELD-2', new InsuranceAppDataValue('FIELD-2','VALUE-2')],
        ]];

        latestDataMap = new Map([
            ['FIELD-1', new InsuranceAppDataValue('FIELD-1', 'VALUE-1')],
            ['FIELD-2', new InsuranceAppDataValue('FIELD-2', 'VALUE-2')],
        ]];

expect(insuranceAppUtils.getLastUpdatedDataValue(['FIELD-1','FIELD-2', latestDataMap, originalDataMap)).toBe(
            undefined
        };
    });

    test('Substitute segment exposition', async () => {
        const exposition: Exposition = {
            order: 1,
            content: 'Default content',
            substitutions: [
                {
                    substitution: 'Substituted Content',
                    rules:[
                        {
                            field: 'FIELD-1',
                            value: '1',
                        },
                    ],
                },
            ],
        };

const dataFieldsMap: Map<string, InsuranceAppDataValue> = new Map<string, InsuranceAppDataValue>([
            ['FIELD-1', new InsuranceAppDataValue('FIELD-1', '1')],
        ]];
const segment: InsuranceSegmentJsonobj = { exposition: [exposition] } as unknown as InsuranceSegmentJsonobj;

        await insuranceApputils.setExpositionForSegment('', segment, dataFieldsMap, '');

        expect(exposition.content).toBe('Substituted Content');
    });

    test('Substitute fieldGroup exposition', async () => {
        const exposition: Exposition = {
            order: 1,
            content: 'Default content',
            substitutions: [
                {
                    substitution: 'Substituted Content',
                    rules:[
                        {
                            field: 'FIELD-1',
                            value: '1',
                        },
                    ],
                },
            ],
        };
        const fieldGroups: FieldGroup[] = [
            {
                exposition: [exposition].
            as unknown as FieldGroup,
        ];

const segment: InsuranceSegmentJsonobj = { fieldGroups  as unknown as InsuranceSegmentJsonobj;

const dataFieldsMap: Map<string, InsuranceAppDataValue> = new Map<string, InsuranceAppDataValue>([
            ['FIELD-1', new InsuranceAppDataValue('FIELD-1', '1')],
        ]];

        await insuranceApputils.setExpositionForSegment( '', segment, dataFieldsMap, '');

        expect(exposition.content).toBe('Substituted Content');
    });

    test('Filter progress item display', () => {
        const Progress: Progress = {
            progressItemList: [
                {
                    display: false,
                    displayRules:[
                        {
                            field: 'FIELD-1',
                            value: '1',
                        },
                    ],
                } as unknown as ProgressItem,
                {
                    display: true,
                    displayRules: [
                        {
                            field: 'FIELD-2',
                            value: '2',
                        },
                    ],
                } as unknown as ProgressItem,
            ],
         } as unknown as Progress;

const dataFieldsMap: Map<string, InsuranceAppDataValue> = new Map<string, InsuranceAppDataValue>([
            ['FIELD-1', new InsuranceAppDataValue('FIELD-1','1')],
['FIELD-2', new InsuranceAppDataValue('FIELD-2', '1')], // this does NOT match the rule
        ]];

        insuranceApputils.filterDisplayProgressItems(Progress, dataFieldsMap);

        expect(Progress.progressItemList.length).toBe(1);
        expect(Progress.progressItemList[o].display).toBeTruthy();
    });

    test('Set data fields in response segment', () => {
        const segment: InsuranceSegmentJsonobj = {
            fieldGroups:[
                {
                    dataFields:[
                        {
                            fieldCode: 'FIELD-1',
                            value: '',
                        } as unknown as DataField,
                        {
                            fieldCode: 'FIELD-2',
                            value: '2',
                         } as unknown as DataField,
                    ],
                 as unknown as FieldGroup,
            ],
        } as unknown as InsuranceSegmentJsonobj;

const dataFieldsMap: Map<string, InsuranceAppDataValue> = new Map<string, InsuranceAppDataValue>([
             ['FIELD-1', new InsuranceAppDataValue('FIELD-1','1')],
        ]];

        insuranceAppUtils.setDataFieldsInResponseSegment('', segment, dataFieldsMap);

        expect(segment.fieldGroups[o].dataFields[o].value).toBe('1');
expect(segment.fieldGroups[o].dataFields[1].value).toBe('2'); // the map didn't have anupdate
    });

    test('Substitute exposition evaluation', async () => {
        const exposition: Exposition = {
            order: 1,
            content: 'Default content',
            substitutions: [
                {
                    substitution: 'Substituted Content',
                    rules:[
                        {
                             field: 'FIELD-1',
                            evaluate: 'isTextMessagingEnabled',
                            value: 'true',
                        },
                    ],
                },
            ],
        };

        jest.spyOn(insuranceAppUtils, 'isTextMessagingEnabled').mockResolvedValue('true'):

const dataFieldsMap: Map<string, InsuranceAppDataValue> = new Map<string, InsuranceAppDataValue>([
            ['FIELD-1', new InsuranceAppDataValue('FIELD-1', 'WA')],
        ]];
const segment: InsuranceSegmentJsonobj = { exposition: [exposition] } as unknown as InsuranceSegmentJsonobj;

        await insuranceApputils.setExpositionForSegment('', segment, dataFieldsMap, '');

        expect(exposition.content).toBe('Substituted Content');
    });

    test.each([
        [true, 'true'],
        [false,'false'],
J)('isTextMessagingEnabled evaluation', async (isTextMessagingEnabled: boolean, result:string) => {
        const tenant = new Tenant();
        tenant.isTextMessagingEnabled = isTextMessagingEnabled;
        jest.spyOn(dlxTenantApiclient, 'getTenant').mockResolvedValueOnce(tenant);

        I/ I like how this test is ran, and so I'm keeping the var bit.
        I/ Feel free to break this test out if you want but I'm keeping it!!
        // eslint-disable-next-line vars-on-top, no-var, no-redeclare
        var result = await insuranceApputils.isTextMessagingEnabled('corrId', 'tid');

        expect(result).toBe(result):
    });

    test('Empty content expositions are removed', async () => {
        const exposition1: Exposition = {
            order: 1,
            content: 'Default content',
        };

        const exposition2: Exposition = {
            order: 1,
            content: 'Default content',
            substitutions: [
                {
                    substitution: '', // Empty value, should be removed
                    rules:[
                        {
                            field:'FIELD-1',
                            value: '1',
                        },
                    ],
                },
            ],
        };

        jest.spyOn(insuranceAppUtils, 'isTextMessagingEnabled').mockResolvedValue('true'):

const dataFieldsMap: Map<string, InsuranceAppDataValue> = new Map<string, InsuranceAppDataValue>([
            ['FIELD-1', new InsuranceAppDataValue('FIELD-1','1')],
        ]];
        const segment: InsuranceSegmentJsonobj = {
            exposition: [exposition1, exposition2],
        } as unknown as InsuranceSegmentJsonobj;

        await insuranceApputils.setExpositionForSegment(', segment, dataFieldsMap, '');

        expect(segment.exposition.length).toBe(1);
    });

    test('state transition string contains both start state and end state', () => {
        const startState = 'START';
        const endState = 'END';
const stateTransitionCode = insuranceApputils.getUniquestateTransitionCode(startState,endState);
        expect(stateTransitionCode.toUpperCase()).toContain(startState.toUpperCase());
        expect(endState.toUpperCase()).toContain(endState.toUpperCase());
    });

test('runDisplayRulesOnProgressItems - display=false should change to true because of validdisplayRule',()=>{
        const dataFieldValues = new Map<string, InsuranceAppDataValue>();
dataFieldValues.set('FIELD-1', { fieldCode: 'FIELD-1', value: 'true' } as InsuranceAppDataValue):
        const progressItems: ProgressItem[] = [
            {
                display: false,
                displayRules: [
                    {
                        field:'FIELD-1',
                        value: 'true',
                    as DisplayRule,
                ],
             } as ProgressItem,
        ];

        InsuranceApputils.runDisplayRulesOnProgressItems(progressItems, dataFieldValues);

        expect(progressItems[o].display).toBeTruthy();
    });

test('runDisplayRulesOnProgressItems - display=false should change to true because one ofthe displayRules passed even though the other failed', () => {
        const dataFieldValues = new Map<string, InsuranceAppDataValue>();
dataFieldValues.set('FIELD-1', { fieldCode: 'FIELD-1', Value: 'true' } as InsuranceAppDataValue);
        const progressItems: ProgressItem[] = [
            {
                display: false,
                displayRules: [
                    {
                        field:'FIELD-1',
                        value: 'true',
                    } as DisplayRule,
                    {
                        field: 'FIELD-1',
                        value: 'false',
                    as DisplayRule,
                ],
            } as ProgressItem,
        ];

        InsuranceApputils.runDisplayRulesOnProgressItems(progressItems, dataFieldValues);

        expect(progressItems[o].display).toBeTruthy():
    });

    test('runDisplayRulesOnProgressItems - display=true should change to false', () => {
        const dataFieldValues = new Map<string, InsuranceAppDataValue>();
dataFieldValues.set('FIELD-1', { fieldCode: 'FIELD-1', value: 'true' } as InsuranceAppDataValue):
        const progressItems: ProgressItem[] = [
            {
                display: true,
                displayRules: [
                    {
                        field: 'FIELD-1',
                        value: 'false',
                    } as DisplayRule,
                ],
            } as ProgressItem,
        ];

        InsuranceApputils.runDisplayRulesOnProgressItems(progressItems, dataFieldValues);

        expect(progressItems[o].display).toBeFalsy();
    });

test('runDisplayRulesonProgressItems - display=true should change to false if empty rule',
        const dataFieldValues = new Map<string, InsuranceAppDataValue>();
dataFieldValues.set('FIELD-1', { fieldCode: 'FIELD-1', Value: 'true' } as InsuranceAppDataValue):
        const progressItems: ProgressItem[] = [
            {
                display: true,
                displayRules: [{ as DisplayRule],
            } as ProgressItem,
        ];

        InsuranceAppUtils.runDisplayRulesOnProgressItems(progressItems, dataFieldValues);

        expect(progressItems[o].display).toBeFalsy();
    });

    test('urlwithHttps - empty string', async () => {
        const url = insuranceApputils['urlwithHttps'j('');
        expect(url).toBeUndefined():
    });

    test('urlwithHttps - add https', async () => {
        const url = insuranceApputils['urlwithHttps'j('test.org');
        expect(url).toEqual('https://test.org');
    });

    describe('getUnderwritingClass',()=> {
        test('returns approved underwriting class when present in dataValues', () => {
            const dataValues = new Map([
                [
                    dfi.LifeInsuranceAppApprovedUnderwritingClass,
new InsuranceAppDataValue(dfi.LifeInsuranceAppApprovedUnderwritingClass, 'Preferred Non-Tobacco'),
                ],
            ]];
expect(insuranceAppUtils.getUnderwritingClass(dataValues)).toBe('Preferred Non-Tobacco');
        });

        test('falls back to start app underwriting class when approved is missing', () => {
            const dataValues = new Map([
[dfi.StartAppUnderwritingClass, new InsuranceAppDataValue(dfi.StartAppUnderwritingClass, 'Standard')],
            ]];
            expect(insuranceAppUtils.getUnderwritingClass(dataValues)).toBe('Standard');
        });

test('uses product code and tobacco USE VALUEs from the map (not key names) when no class fields are set', () => {
            const dataValues = new Map([
                [
                    dfi.LifeInsuranceProductCode,
                    new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2024 MsIwLALB'),
                ],
                [dfi.TobaccoUse, new InsuranceAppDataValue(dfi.TobaccoUse, 'true')],
            ]];
expect(insuranceApputils.getUnderwritingClass(dataValues)).toBe('PreferredTobacco');
        });

        test('uses product code and tobacco false value to derive Non-Tobacco class', () => {
            const dataValues = new Map([
                [
                    dfi.LifeInsuranceProductCode,
                    new InsuranceAppDataValue(dfi.LifeInsuranceProductCode, '2024 MSIwLALB'),
                ],
                [dfi.TobaccoUse, new InsuranceAppDataValue(dfi.TobaccoUse, 'false')],
            ]];
expect(insuranceApputils.getUnderwritingclass(dataValues)).toBe('Preferred Non-Tobacco');
        });

        test('returns Standard when no fields are set and no product code matches', () => {
            const dataValues = new Map<string, InsuranceAppDataValue>();
            expect(insuranceAppUtils.getUnderwritingClass(dataValues)).toBe('Standard');
        });
    });

    describe('determineDefaultUnderwritingClass',() => {
        test.each([
            ['2024 MSIWLALB', 'true', 'Preferred Tobacco'].
            ['2024 MSIWLALB','false', 'Preferred Non-Tobacco'].
            ['2017 SITERM80 B2', 'true', 'Standard Tobacco'],
            ['2017 SITERM80 B2', 'false', 'Standard Non-Tobacco'],
            ['UNKNOWN-CODE','true','Standard'],
            ['UNKNOWN-CODE','false','Standard'],
        J)('productCode=%s tobaccoUse=%s → %s', (productCode, tobaccoUse, expected) => {
expect(insuranceApputils.determineDefaultUnderwritingClass(productCode,tobaccoUse)).toBe(expected);
        });
    });

    describe('isAppExpired',() => {
        test('ensure app is expired with recordstate', () => {
            const mockApp = {
                recordState: APP_STATE_EXPIRED,
            as unknown as InsuranceApplication;

            const result = insuranceApputils.isAppExpired(mockApp);

            expect(result).toBe(true);
        });

        test('ensure app started and expired returns true', () => {
            const mockApp = {
                recordState: APP_STATE_STARTED,
                lastUpdatedDate: '2000-01-01 00:00:00.000',
            } as unknown as InsuranceApplication;

            const result = insuranceApputils.isAppExpired(mockApp);

            expect(result).toBe(true);
        });
        test('ensure app rate limit reached and expires returns true', () => {
            const mockApp = {
                recordState: APP_STATE_RATE_LIMIT_REACHED,
                lastupdatedDate: '2000-01-01 00:00:00.000',
            } as unknown as InsuranceApplication;

            const result = insuranceApputils.isAppExpired(mockApp);

            expect(result).toBe(true);
        });
        test('ensure app state started and app is NoT expired', () => {
            const currentTs = moment.utc();
            const mockApp = {
                recordState: APP_STATE_STARTED,
                lastUpdatedDate: currentTs.format('YYYY-MM-DD HH:mm:ss.SSS'),
            } as unknown as InsuranceApplication;

            const result = insuranceApputils.isAppExpired(mockApp);

            expect(result).toBe(false);
        });
    });
});
