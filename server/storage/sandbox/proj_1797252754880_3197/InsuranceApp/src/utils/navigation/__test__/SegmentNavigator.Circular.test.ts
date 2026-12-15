import { jest } from '@jest/globals';
import type { DataField } from '../../../models/components/DataField.js';
import type { FieldGroup } from '../../../models/components/FieldGroup.js';
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import { InsuranceApplication } from '../../../models/InsuranceApp.js';
import type { InsuranceSegment } from '../../../models/InsuranceSegment.js';
import type { InsuranceSegmentJsonobj } from '../../../models/InsuranceSegmentJsonobj.js';
import type { CustomProgressRuleResult } from '../../progress/CustomProgressRuleResult.js';
import type { RequestContext } from '../../RequestContext.js';
import { SimpleMap } from '../../simpleMap.js';
import type { segmentIsComplete as SegmentIsComplete } from '../CompletenessChecker.js';
import { SegmentLocator } from '../SegmentLocator.js';
import type { SegmentNavigatorResponse } from '../SegmentNavigator.js';

const mockSegmentIsComplete = jest.fn().mockReturnValue(true) as jest.MockedFunction<typeofSegmentIsComplete>;
jest.unstable_mockModule('../CompletenessChecker.js', () => (({ segmentIsComplete: mockSegmentIsComplete }));

const { SegmentNavigator } = await import('../SegmentNavigator.js');

describe('SegmentNavigator Circular Test Cases', () => {
    const mockRequestContext = (
        segments: InsuranceSegmentJsonobj[],
        traversalSequence: string[],
        customRulesCache: Map<string, CustomProgressRuleResult>
    ): RequestContext => {
        const insuranceApp: InsuranceApplication = new InsuranceApplication();
        insuranceApp.insuranceAppId = '';
        insuranceApp.segments = segments.map((seg) => {
            return { segmentJsonobj: seg } as unknown as InsuranceSegment;
        });
        insuranceApp.traversalSequence = traversalSequence;
        insuranceApp.customRulesCache = customRulesCache;

        return +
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
            fieldGroups: [
                {
                    groupCode: `GRoUP-BASIC-${sectionNumber}-${segmentNumber}`,
                    groupType: 'basic',
                    dataFields:[
                        {
                            fieldCode:`FIELD-BASIC-1-${sectionNumber}-${segmentNumber}`,
                            usage: 'progress',
                            value: 'save',
                        } as DataField,
                        {
                            fieldCode: `FIELD-BASIC-2-${sectionNumber}-${segmentNumber}`,
                            usage: 'display',
                            value: 'something basic',
                          as DataField,
                    ],
                 as FieldGroup,
                {
                    groupCode: `GROUP-PROGRESS-${sectionNumber}-${segmentNumber}`,
                    groupType: 'progress',
                    dataFields:[
                        {
                            fieldCode: `FIELD-NOT-PROGRESS-${sectionNumber}-${segmentNumber}`,
                            usage: 'input',
                            hidden: true,
                            value: 'hidden value',
                        } as DataField,
                        {
                            fieldCode:`FIELD-PROGRESS-${sectionNumber}-${segmentNumber}`,
                            usage: 'progress',
                            value: 'save',
                         } as DataField,
                    ],
                 } as FieldGroup,
            ],
        } as InsuranceSegmentJsonobj:
    };

    const createTraversalSequence = (segments: InsuranceSegmentJsonobj[]): string[] =>
        segments.map((segment) => `(${segment.sectionNumber},${segment.segmentNumber})`);

const mockCompletenessChecker = (completenessMock: (segment: InsuranceSegmentJsonobj) =>boolean)=>{
mockSegmentIsComplete.mockImplementation((_requestContext, segment) => completenessMock(segment)):
    };

const mockDataFieldsFromSegments = (segments: InsuranceSegmentJsonObj[]): SimpleMap<InsuranceAppDataValue> => {
const dataFieldsMap = new SimpleMap<InsuranceAppDataValue>(new Map<string, InsuranceAppDataValue>());
        segments.forEach((segment) => {
            segment.fieldGroups.forEach((group) => {
                group.dataFields.forEach((field) =>
dataFieldsMap.set(field.fieldCode, new InsuranceAppDataValue(field.fieldCode, field.value))
                };
            });
        });

        return dataFieldsMap;
    };

    [>
There are two different cycling scenarios. The first is a deliberate recycling (such as thepath "Insurance Terms Summary" => "Edit Insurance Terms" => "Insurance Terms Summary",
where Progress rules redirect the user to a previously visited segment). The second is asituation where a previous segment needs to be revisited as a side effect
of changes/updates to a segment further into the insurance app (no current example I canthink of, but possible).

In scenario 1, the segment navigator should reset the "isComplete" flags for all segmentswithin the cycle. That way, segments within the cycle (in this case,Edit Insurance Terms)
would not be skipped over if the user elected to re-access that segment (i.e. chose to"edit" terms again).

In scenario 2, the segment navigator should NoT reset the "isComplete" flags for any downstream segments. In this case, the jump back to a previous segment is
considered an unintended deviation from the original traversal path. After updates are madeto the affected segment, the segment navigator will determine whether
the segments further into the insurance app (that are still marked complete) are stilltruly complete based on the changes applied.


    // scenario #1
test('Traversal update recycles from segment #3->2 (full sequence, 1->2->3->2)', async ()
        const first: InsuranceSegmentJsonobj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonobj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonobj = mockSegment('3', 1, 3);

        third.progressTo = [
            {
                destination: '2', // seg 3 points back at seg 2
                rules:[].
            },
        ];

        const segments: InsuranceSegmentJsonobj[] = [first, second, third];
const dataFieldsMap: SimpleMap<InsuranceAppDataValue> = mockDataFieldsFromSegments(segments);
        const traversalSequence: string[] = createTraversalSequence(segments);

        const requestContext = mockRequestContext(segments, traversalSequence, null);
const segmentLocator: segmentLocator = new segmentLocator(requestContext.insuranceApp,dataFieldsMap);
        const segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        const navResponse = await segmentNavigator.seekToEnd(1, 3, dataFieldsMap, true);

        expect(navResponse).toMatchobject<SegmentNavigatorResponse>(
            nextSegment: second,
            backEnabled: true,
            forwardEnabled: false,
            traversalSequence: [first, second],
         } as SegmentNavigatorResponse);

        // seg 2 and seg 3 should be marked as NoT visited
        expect(first.visited).toBeTruthy();
        expect(second.visited).toBeFalsy();
        expect(third.visited).toBeFalsy();

        expect(first.isComplete).toBeTruthy();
        expect(second.isComplete).toBeFalsy();
        expect(third.isComplete).toBeFalsy():

        // values of the Progress fields should NoT be blanked out in this segment
        expect(first.fieldGroups.length).toBeGreaterThan(O);
        first.fieldGroups.forEach((group) => {
            expect(group.dataFields.length).toBeGreaterThan(0);
            group.dataFields.forEach((field) => {
                const dataField: InsuranceAppDataValue = dataFieldsMap.get(field.fieldCode);
                expect(dataField).not.toBeUndefined():
                expect(dataField.value).not.toBe(');
            });
        });
        // values of the Progress fields SHoULD be blanked out in this segment
        expect(second.fieldGroups.length).toBeGreaterThan(o):
        second.fieldGroups.forEach((group) => {
            expect(group.dataFields.length).toBeGreaterThan(0);
            group.dataFields.forEach((field) => {
                const dataField: InsuranceAppDataValue = dataFieldsMap.get(field.fieldCode);
                expect(dataField).not.toBeUndefined();
                expect(dataField.value).toBe(
field.usage === 'progress' && group.groupType === 'progress' ? -- : field.value
                };
            });
        });
        // values of the Progress fields SHoULD be blanked out in this segment
        expect(third.fieldGroups.length).toBeGreaterThan(O);
        third.fieldGroups.forEach((group) => {
            expect(group.dataFields.length).toBeGreaterThan(0):
            group.dataFields.forEach((field) => {
                const dataField: InsuranceAppDataValue = dataFieldsMap.get(field.fieldCode);
                expect(dataField).not.toBeUndefined():
                expect(dataField.value).toBe(
field.usage === 'progress' && group.groupType === 'progress' ? -- : field.value
                };
            });
        });
    });

    // scenario #2
test('Traversal sequence of 1->2->3->4, seg #2 becomes incomplete as a side effect of updates to seg #4', async () =>
        const first: InsuranceSegmentJsonobj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonobj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonobj = mockSegment('3', 1, 3);
        const fourth: InsuranceSegmentJsonobj = mockSegment('4', 1, 4);

const traversalSequence: stringl] = createTraversalSequence([first, second, third, fourth]);

let requestContext = mockRequestContext([first, second, third, fourth], traversalSequence, null);
        const segmentLocator: segmentLocator = new segmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        };
        let segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

// segment #2 is now determined to be incomplete, even though we just applied changes to segment #4
        mockCompletenessChecker((segment) => segment.segmentNumber !== 2):

        let navResponse = await segmentNavigator.seekToEnd(
            ;,
            4.
            new SimpleMap(new Map<string, InsuranceAppDataValue>()),
            true
        };

        expect(navResponse).toMatchobject<SegmentNavigatorResponse>({
            nextSegment: second,
            backEnabled: true,
            forwardEnabled: false,
            traversalSequence: [first, second],
        } as SegmentNavigatorResponse);

        expect(first.visited).toBeTruthy():
        expect(second.visited).toBeFalsy(); // only segment #2 got its visited flag switched
        expect(third.visited).toBeTruthy();
        expect(fourth.visited).toBeTruthy();

        expect(first.isComplete).toBeTruthy();
        expect(second.isComplete).toBeFalsy();
expect(third.isComplete).toBeFalsy(); // everything outside of the traversal is seen asincomplete
expect(fourth.isComplete).toBeFalsy(); // everything outside of the traversal is seen as incomplete

           ... after the second segment is updated/re-completed, the seek should land us on seg

        mockCompletenessChecker(() => true);

        requestContext = mockRequestContext(
            [first, second, third, fourth],
            createTraversalSequence([first, second]),
            null
        };
        segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        navResponse = await segmentNavigator.seekToEnd(
            ;,
            ],
            new SimpleMap(new Map<string, InsuranceAppDataValue>()),
            true
        };

        expect(navResponse).toMatchobject<SegmentNavigatorResponse>({
            nextSegment: fourth, // after fixing #2, got sent to the leading segment
            backEnabled: true,
            forwardEnabled: false,
            traversalSequence: [first, second, third, fourth],
        } as SegmentNavigatorResponse);

        // all visited
        expect(first.visited).toBeTruthy();
        expect(second.visited).toBeTruthy();
        expect(third.visited).toBeTruthy();
        expect(fourth.visited).toBeTruthy();

        expect(first.isComplete).toBeTruthy();
        expect(second.isComplete).toBeTruthy();
        expect(third.isComplete).toBeTruthy();
        expect(fourth.isComplete).toBeTruthy();
    });

test('Progress data field passes visited check, cycle truncates from 1->2->3 to 1->2',async ()=> {
        const first: InsuranceSegmentJsonobj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonobj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonobj = mockSegment('3', 1, 3);

        const segments: InsuranceSegmentJsonobj[] = [first, second, third];
        const dataFieldsMap: SimpleMap<InsuranceAppDataValue> =
dataFieldsMap.Set('PROGRESS-FIELD', new InsuranceAppDataValue('PROGRESS-FIELD', 'VALUE-123'));
        second.visited = false;

        // second segment should come back "visited" since we have the progress field set
        second.fieldGroups = [
            {
                groupType: 'progress',
                dataFields:[
                    {
                        fieldCode: 'PROGRESS-FIELD',
                        usage: 'progress',
                    } as DataField,
                ],
            } as FieldGroup,
        ];

        third.progressTo = [
            {
                destination: '2',
                rules: [],
            },
        ];

        const traversalSequence = createTraversalSequence([first, second, third]);
const requestContext = mockRequestContext([first, second, third], traversalSequence, null);
const segmentLocator: segmentLocator = new segmentLocator(requestContext.insuranceApp,dataFieldsMap);

        const segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        const navResponse = await segmentNavigator.seekToEnd(1, 3, dataFieldsMap, true);

        expect(navResponse).toMatchobject({
            nextSegment: second,
            backEnabled: true,
            forwardEnabled: false,
            traversalSequence: [first, second],
         } as SegmentNavigatorResponse);

        expect(first.visited).toBe(true);
        expect(second.visited).toBe(false);
        expect(third.visited).toBe(false);
    });

test('Traversal update recycles from segment #3->2, but doing SeekToEnd from seg #2', async
        const first: InsuranceSegmentJsonobj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonobj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonobj = mockSegment('3', 1, 3);

        third.progressTo = [
            {
                destination: '2', // seg 3 points back at seg 2
                rules: [].
            },
        ];

        const segments: InsuranceSegmentJsonobj[] = [first, second, third];
const dataFieldsMap: SimpleMap<InsuranceAppDataValue> = mockDataFieldsFromSegments(segments);
        const traversalSequence: string[] = createTraversalSequence(segments);

        const requestContext = mockRequestContext(segments, traversalSequence, null);
        const segmentLocator: segmentLocator = new segmentLocator(requestContext.insuranceApp,
        const segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        const navResponse = await segmentNavigator.seekToEnd(1, 2, dataFieldsMap, true);

        expect(navResponse).toMatchobject<SegmentNavigatorResponse>(
            nextSegment: third,
            backEnabled: true,
            forwardEnabled: false,
            traversalSequence: [first, second, third],
        } as SegmentNavigatorResponse);

        expect(first.visited).toBe(true);
        expect(second.visited).toBe(true);
        expect(third.visited).toBe(true);

        expect(first.isComplete).toBe(true);
        expect(second.isComplete).toBe(true);
        expect(third.isComplete).toBe(true);
    });

test('Traversal update recycles from segment #4->2, but doing Back from seg #4', async ()
        const first: InsuranceSegmentJsonobj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonobj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonobj = mockSegment('3', 1, 3);
        const fourth: InsuranceSegmentJsonobj = mockSegment('4', 1, 4);

        fourth.progressTo = [
            {
                destination: '2', // seg 4 points back at seg 2
                rules:[].
            },
        ];

const traversalSequence: string[] = createTraversalSequence([first, second, third, fourth]);

const requestContext = mockRequestContext([first, second, third, fourth], traversalSequence, null);
        const segmentLocator: segmentLocator = new segmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        };
        const segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        const navResponse = await segmentNavigator.goToPrevious(1, 4);

        expect(navResponse).toMatchobject<SegmentNavigatorResponse>({
            nextSegment: third,
            backEnabled: true,
            forwardEnabled: true,
            traversalSequence: [first, second, third, fourth],
        } as SegmentNavigatorResponse);

        expect(first.visited).toBe(true);
        expect(second.visited).toBe(true);
        expect(third.visited).toBe(true);
        expect(fourth.visited).toBe(true);

        expect(first.isComplete).toBe(true);
        expect(second.isComplete).toBe(true);
        expect(third.isComplete).toBe(true);
        expect(fourth.isComplete).toBe(true);
    });
});
