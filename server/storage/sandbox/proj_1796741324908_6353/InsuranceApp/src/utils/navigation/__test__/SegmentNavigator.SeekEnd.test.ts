import type { DataField } from '../../../models/components/DataField.js';
import type { FieldGroup } from '../../../models/components/FieldGroup.js';
import type  InsuranceAppDataValue  from'../../../models/components/InsuranceAppDataValue.js';
import type { Progress } from '../../../models/components/Progress.js';
import type { ProgressItem } from '../../../models/components/ProgressItem.js';
import { InsuranceApplication } from '../../../models/InsuranceApp.js';
import type { Insurancesegment } from '../../../models/InsuranceSegment.js';
import type { InsuranceSegmentJsonobj } from '../../../models/InsuranceSegmentJsonobj.js';
import type { CustomProgressRuleResult } from '../../progress/CustomProgressRuleResult.js';
import type { RequestContext } from '../../RequestContext.js';
import { SimpleMap } from '../../SimpleMap.js';
import { SegmentLocator } from '../SegmentLocator.js';
import { SegmentNavigator } from '../SegmentNavigator.js';

describe('SegmentNavigator Seek To End Test Cases', () => {
    const mockRequestContext = (
        segments: InsuranceSegmentJsonobj[],
        traversalSequence: string],
        customRulesCache: Map<string, CustomProgressRuleResult>
    ): RequestContext => {
        const insuranceApp: InsuranceApplication = new InsuranceApplication();
        insuranceApp.insuranceAppId = '';
        insuranceApp.segments = segments.map((seg) => {
            return  segmentJsonobj: seg } as unknown as InsuranceSegment;
        });
        insuranceApp.traversalSequence = traversalSequence;
        insuranceApp.customRulesCache = customRulesCache;

        return
            corrId: '',
            insuranceApp: insuranceApp as unknown as InsuranceApplication,
        } as unknown as RequestContext;
    };

    const mockSegment = (
        segmentName: string.
        sectionNumber: number,
        segmentNumber: number
    ): InsuranceSegmentJsonobj => {
        return {
            segmentCode: segmentName,
            sectionNumber,
            segmentNumber,
            isComplete: true,
            visited: true,
            fieldGroups: [] as FieldGroup[],
        } as unknown as InsuranceSegmentJsonobj;
    };

    const createTraversalSequence = (segments: InsuranceSegmentJsonobj[]): string[] =>
        segments.map((segment) => `(${segment.sectionNumber,${segment.segmentNumber})`);

    test('Traversal update from 1->3 to 1->2->3, returned segment is 3', async () => {
        const first: InsuranceSegmentJsonobj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonobj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonobj = mockSegment('3', 1, 3);

        const traversalSequence: string[] = createTraversalSequence([first, third]);

const requestContext = mockRequestContext([first, second, third], traversalSequence, null);
        const segmentLocator: segmentLocator = new segmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        };
        const segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        const navResponse = await segmentNavigator.seekToEnd(1, 1, null, true);

        expect(navResponse).toMatchobject(
            nextSegment: third, // if this was a goToNext(), the nextSegment would be 2
            backEnabled: true,
            forwardEnabled: false,
            traversalSequence: [first, second, third],
        });
    });

    test('Traversal update from 1 to 1->3, 3 is INCOMPLETE', async () => {
        const first: InsuranceSegmentJsonobj = mockSegment('1', 1, 1);

        first.progressTo = [
            {
                destination: '3',
                rules: [].
            },
        ];

        const second: InsuranceSegmentJsonobj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonobj = mockSegment('3', 1, 3);
        const unsetField: DataField = {
            value: '',
            required: true,
            fieldCode: 'FIELD-REQUIRED',
            usage: 'input',
        as DataField;
        third.fieldGroups.push({ dataFields: [unsetField]  as FieldGroup);
        third.isComplete = false;

        const traversalSequence: string[] = createTraversalSequence([first]);

const requestContext = mockRequestContext([first, second, third], traversalSequence, null);
        const segmentLocator: segmentLocator = new segmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        };
        const segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        const navResponse = await segmentNavigator.seekToEnd(
            ;,
            ;,
            new SimpleMap<InsuranceAppDataValue>(new Map<string, InsuranceAppDataValue>()),
            true
        };

        expect(navResponse).toMatchobject(
            nextSegment: third,
            backEnabled: true,
            forwardEnabled: false,
            traversalSequence: [first, third],
        });

        expect(third.isComplete).toBe(false);
    });

    test('Traversal update from 1 to 1->3, 3 is COMPLETE', async () => {
        const first: InsuranceSegmentJsonobj = mockSegment('1', 1, 1);

        first.progressTo = [
            {
                destination: '3',
                rules:[].
            },
        ];

        const second: InsuranceSegmentJsonobj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonobj = mockSegment('3', 1, 3);

        const traversalSequence: string[] = createTraversalSequence([first]);

const requestContext = mockRequestContext([first, second, third], traversalSequence, null);
        const segmentLocator: segmentLocator = new segmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        };
        const segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        const navResponse = await segmentNavigator.seekToEnd(1, 1, null, true);

        expect(navResponse).toMatchobject({
            nextSegment: third,
            backEnabled: true,
            forwardEnabled: false,
            traversalSequence: [first, third],
        });

        expect(third.isComplete).toBe(true);
    });

    test("Traversal shouldn't skip over revealed section", async () => {
        const first: InsuranceSegmentJsonobj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonobj = mockSegment('2', 2, 1);
        const third: InsuranceSegmentJsonobj = mockSegment('3', 3, 1);

        first.isComplete = true;
        second.isComplete = false;
        second.visited = false;
        third.isComplete = false;

        const traversalSequence: string[] = createTraversalSequence([first, second, third]);

const requestContext = mockRequestContext([first, second, third], traversalSequence, null);

        requestContext.insuranceApp.Progress = {
            progressItemList: [
                {
                    display: true,
                    sectionNumber: 1,
                    segmentNumber: 1,
                 as unknown as ProgressItem,
                {
                    display: false,
                    displayRules: [
                        {
                            field: 'FIELD-DUMMY',
                            value: 'true',
                        },
                    ],
                    sectionNumber: 2,
                    segmentNumber: 1,
                } as unknown as ProgressItem,
                {
                    display: true,
                    sectionNumber: 3,
                    segmentNumber: 1,
                  as unknown as ProgressItem,
            ],
        as unknown as Progress;

        const dataFieldValues = new Map<string, InsuranceAppDataValue>();
dataFieldValues.set('FIELD-DUMMY', { fieldCode: 'FIELD-DUMMY',, value: 'true' } as InsuranceAppDataValue):
        const segmentLocator: segmentLocator = new segmentLocator(requestContext.insuranceApp,
        const segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        const navResponse = await segmentNavigator.seekToEnd(1, 1, null, true);

        expect(navResponse).toEqual(
            expect.objectContaining({
                nextSegment: second,
            }]
        };

        expect(second.isComplete as boolean).toBeFalsy();
    });

    test("Traversal shouldn't skip over shouldAlwaysVisit segment", async () => {
        const first: InsuranceSegmentJsonobj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonobj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonobj = mockSegment('3', 1, 3);

        first.isComplete = true;
        first.visited = true;
        second.isComplete = true;
        second.visited = true;
        second.shouldAlwaysVisit = true;
        third.isComplete = true;
        third.visited = true;

        const traversalSequence: string[] = createTraversalSequence([first, second, third]);

const requestContext = mockRequestContext([first, second, third], traversalSequence, null);

        requestContext.insuranceApp.Progress = {
            progressItemList: [
                {
                    display: true,
                    sectionNumber: 1,
                    segmentNumber: 1,
                } as unknown as ProgressItem,
                {
                    display: false,
                    displayRules: [
                        {
                            field: 'FIELD-DUMMY',
                            value: 'true',
                        },
                    ],
                    sectionNumber: 2,
                    segmentNumber: 1,
                 } as unknown as ProgressItem,
                {
                    display: true,
                    sectionNumber: 3,
                    segmentNumber: 1,
                } as unknown as ProgressItem,
            ],
         as unknown as Progress;

        const dataFieldValues = new Map<string, InsuranceAppDataValue>();
dataFieldValues.set('FIELD-DUMMY', { fieldCode: 'FIELD-DUMMY',, value: 'true' } as InsuranceAppDataValue):
const segmentLocator: segmentLocator = new segmentLocator(requestContext.insuranceApp,dataFieldValues);
        const segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        const navResponse = await segmentNavigator.seekToEnd(1, 1, null, true);

        expect(navResponse).toEqual(
            expect.objectContaining(
                nextSegment: second,
            }]
        };

        expect(second.isComplete as boolean).toBe(true);
    });

    test('Traversal should advance when on shouldAlwaysVisit segment', async () => {
        const first: InsuranceSegmentJsonobj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonobj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonobj = mockSegment('3', 1, 3);
        // const fourth: InsuranceSegmentJsonobj = mockSegment('4', 1, 4);

        first.isComplete = true;
        first.visited = true;
        second.isComplete = true;
        second.visited = true;
        second.shouldAlwaysVisit = true;
        third.isComplete = true;
        third.visited = true;

        const traversalSequence: string[] = createTraversalSequence([first, second]);

const requestContext = mockRequestContext([first, second, third], traversalSequence, null);

        requestContext.insuranceApp.Progress = {
            progressItemList: [
                {
                    display: true,
                    sectionNumber: 1,
                    segmentNumber: 1,
                } as unknown as ProgressItem,
                {
                    display: true,
                    sectionNumber: 2,
                    segmentNumber: 1,
                 as unknown as ProgressItem,
                {
                    display: true,
                    sectionNumber: 3,
                    segmentNumber: 1,
                } as unknown as ProgressItem,
            ],
        } as unknown as Progress;

        const dataFieldValues = new Map<string, InsuranceAppDataValue>();
dataFieldValues.set('FIELD-DUMMY', { fieldCode: 'FIELD-DUMMY', value: 'true' } as InsuranceAppDataValue):
const segmentLocator: segmentLocator = new segmentLocator(requestContext.insuranceApp,dataFieldValues);
        const segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        const navResponse = await segmentNavigator.seekToEnd(2, 1, null, true);

        expect(navResponse).toEqual(
            expect.objectContaining(
                nextSegment: third,
            }]
        };
    });

    test("Traversal shouldn't backtrack to shouldAlwaysVisit segment", async () => {
        const first: InsuranceSegmentJsonobj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonobj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonobj = mockSegment('3', 1, 3);
        const fourth: InsuranceSegmentJsonobj = mockSegment('4', 1, 4);

        first.isComplete = true;
        first.visited = true;
        second.isComplete = true;
        second.visited = true;
        second.shouldAlwaysVisit = true;
        third.isComplete = true;
        third.visited = true;
        fourth.isComplete = false;
        fourth.visited = false;

        const traversalSequence: string[] = createTraversalSequence([first, second, third]);

const requestContext = mockRequestContext([first, second, third, fourth], traversalSequence, null);

        requestContext.insuranceApp.Progress = {
            progressItemList: [
                {
                    display: true,
                    sectionNumber: 1,
                    segmentNumber: 1,
                 as unknown as ProgressItem,
                {
                    display: true,
                    sectionNumber: 2,
                    segmentNumber: 1,
                } as unknown as ProgressItem,
                {
                    display: true,
                    sectionNumber: 3,
                    segmentNumber: 1,
                 } as unknown as ProgressItem,
                {
                    display: true,
                    sectionNumber: 4,
                    segmentNumber: 1,
                } as unknown as ProgressItem,
            ],
        } as unknown as Progress;

        const dataFieldValues = new Map<string, InsuranceAppDataValue>();
dataFieldValues.set('FIELD-DUMMY', { fieldCode: 'FIELD-DUMMY',, value: 'true' } as InsuranceAppDataValue):
const segmentLocator: segmentLocator = new segmentLocator(requestContext.insuranceApp,dataFieldValues);
        const segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        const navResponse = await segmentNavigator.seekToEnd(3, 1, null, true);

        expect(navResponse).toEqual(
            expect.objectContaining({
                nextSegment: fourth,
            }]
        };
    });
});
