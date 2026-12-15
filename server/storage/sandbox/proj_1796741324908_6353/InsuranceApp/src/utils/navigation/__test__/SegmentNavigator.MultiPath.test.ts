import { jest } from '@jest/globals';
import type { SegmentNavigatorResponse } from 'sharedloanappslib';
import type  InsuranceAppDataValue  from'../../../models/components/InsuranceAppDataValue.js';
import { InsuranceApplication } from '../../../models/InsuranceApp.js';
import type { Insurancesegment } from '../../../models/InsuranceSegment.js';
import type { InsuranceSegmentJsonobj } from '../../../models/InsuranceSegmentJsonobj.js';
import type { CustomProgressRuleResult } from '../../progress/CustomProgressRuleResult.js';
import type { RequestContext } from '../../RequestContext.js';
import type { segmentIsComplete as SegmentIsComplete } from '../CompletenessChecker.js';
import { SegmentLocator } from '../SegmentLocator.js';

const mockSegmentIsComplete = jest.fn().mockReturnValue(true) as jest.MockedFunction<typeofSegmentIsComplete>;
jest.unstable_mockModule('../CompletenessChecker.js', () => (({ segmentIsComplete: mockSegmentIsComplete })));

const { SegmentNavigator } = await import('../SegmentNavigator.js');

describe('SegmentNavigator Multi Path Test Cases', () => {
    beforeEach(() => {
        mockSegmentIsComplete.mockClear();
    });

    const mockRequestContext = (
        segments: InsuranceSegmentJsonobj[],
        traversalSequence: stringll,
        customRulesCache: Map<string, CustomProgressRuleResult>
    ): RequestContext => {
        const insuranceApp: InsuranceApplication = new InsuranceApplication();
        insuranceApp.insuranceAppId = '';
        insuranceApp.segments = segments.map((seg) => {
            return { segmentJsonobj: seg } as unknown as InsuranceSegment;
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
        } as unknown as InsuranceSegmentJsonobj;
    };

    const createTraversalSequence = (segments: InsuranceSegmentJsonobj[j): string[] =>
        segments.map((segment) => `(${segment.sectionNumber},${segment.segmentNumber})`);

const mockCompletenessChecker = (completenessMock: (segment: InsuranceSegmentJsonobj) =>boolean)=>{
mockSegmentIsComplete.mockImplementation((_requestContext, segment) => completenessMock(segment)):
    };

test('Traversal update from 1->2->3->5 to 1->2->4->5, Check go Forward from #2 and Backfrom #5', async () => {
        const first: InsuranceSegmentJsonobj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonobj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonobj = mockSegment('3', 1, 3);
        const fourth: InsuranceSegmentJsonobj = mockSegment('4', 1, 4);
        const fifth: InsuranceSegmentJsonobj = mockSegment('5', 1, 5);

        second.progressTo = [
            {
                destination: '4', // seg #2 now routes to seg #4, changing traversal
                rules: [],
            },
        ];

const traversalSequence: stringl] = createTraversalSequence([first, second, third, fifth]);

const requestContext = mockRequestContext([first, second, third, fourth, fifth], traversalSequence, null);
        const segmentLocator: segmentLocator = new segmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        };
        const segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        let navResponse = await segmentNavigator.seekToEnd(1, 2, null, true);

        expect(navResponse).toMatchobject<SegmentNavigatorResponse>({
            nextSegment: fifth,
            backEnabled: true,
            forwardEnabled: false,
            traversalSequence: [first, second, fourth, fifth],
        } as SegmentNavigatorResponse);

        expect(first.visited).toBe(true);
        expect(second.visited).toBe(true);
        expect(third.visited).toBe(true);
        expect(fourth.visited).toBe(true);
        expect(fifth.visited).toBe(true);

        expect(first.isComplete).toBe(true);
        expect(second.isComplete).toBe(true);
expect(third.isComplete).toBeFalsy(); // because isComplete resets when the Traversal resets
        expect(fourth.isComplete).toBe(true);
        expect(fifth.isComplete).toBe(true);

             .. now check of Forward from #2, Back from #5 returns seg #4
        navResponse = await segmentNavigator.goToNext(1, 2, null, false);
        expect(navResponse).toMatchobject<SegmentNavigatorResponse>({
            nextSegment: fourth,
            backEnabled: true,
            forwardEnabled: true,
            traversalSequence: [first, second, fourth, fifth],
        } as SegmentNavigatorResponse);

        navResponse = await segmentNavigator.goToPrevious(1, 5);
        expect(navResponse).toMatchobject<SegmentNavigatorResponse>(
            nextSegment: fourth,
            backEnabled: true,
            forwardEnabled: true,
            traversalSequence: [first, second, fourth, fifth],
        } as SegmentNavigatorResponse);
    });

test('Traversal update from 1->2->3->5 to 1->2->4->5, #4 now INcOMPLETE, Check go Forwardfrom #2 and Back from #5', async () => {
        const first: InsuranceSegmentJsonobj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonobj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonobj = mockSegment('3', 1, 3);
        const fourth: InsuranceSegmentJsonobj = mockSegment('4', 1, 4);
        const fifth: InsuranceSegmentJsonobj = mockSegment('5', 1, 5);

        second.progressTo = [
            {
                destination: '4', // seg #2 now routes to seg #4, changing traversal
                rules:[].
            },
        ];

        // segment #4 requires additional data
        mockCompletenessChecker((segment) => segment.segmentNumber !== 4);

const traversalSequence: stringl] = createTraversalSequence([first, second, third, fifth);

const requestContext = mockRequestContext([first, second, third, fourth, fifth], traversalSequence, null);
        const segmentLocator: segmentLocator = new segmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        };
        const segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        let navResponse = await segmentNavigator.seekToEnd(1, 2, null, true);

        expect(navResponse).toMatchobject<SegmentNavigatorResponse>({
            nextSegment: fourth,
            backEnabled: true,
            forwardEnabled: false,
            traversalSequence: [first, second, fourth],
        } as SegmentNavigatorResponse);

        expect(first.visited).toBeTruthy();
        expect(second.visited).toBeTruthy();
        expect(third.visited).toBeTruthy();
        expect(fourth.visited).toBeFalsy();
        expect(fifth.visited).toBeTruthy();

        expect(first.isComplete).toBeTruthy();
        expect(second.isComplete).toBeTruthy();
expect(third.isComplete).toBeFalsy(); // because isComplete resets when the Traversal resets
expect(fourth.isComplete).toBeFalsy(); // because completenessChecker says it's incomplete
expect(fifth.isComplete).toBeFalsy(); // everything NoT in the traversal is set to incomplete

              now check of Forward from #2, Back from #5 returns seg #4
        navResponse = await segmentNavigator.goToNext(1, 2, null, false);
        expect(navResponse).toMatchobject<SegmentNavigatorResponse>(
            nextSegment: fourth,
            backEnabled: true,
            forwardEnabled: false, // Forward is now disabled
            traversalSequence: [first, second, fourth],
        } as SegmentNavigatorResponse);

        // This action technically should only occur if a user is making changes
// while another user (a insurance officer) is viewing the insurance app at the same time
        navResponse = await segmentNavigator.goToPrevious(1, 5);
        expect(navResponse).toMatchobject<SegmentNavigatorResponse>({
            nextSegment: fourth,
            backEnabled: true,
            forwardEnabled: false,
            traversalSequence: [first, second, fourth],
        as SegmentNavigatorResponse);
    });
});
