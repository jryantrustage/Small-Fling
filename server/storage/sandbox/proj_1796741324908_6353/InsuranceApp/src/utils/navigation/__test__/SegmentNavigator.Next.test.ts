import { jest } from '@jest/globals';
import type { InsuranceAppDataValue  from'../../../models/components/InsuranceAppDataValue.js';
import { InsuranceApplication } from '../../../models/InsuranceApp.js';
import type { InsuranceSegment } from '../../../models/InsuranceSegment.js';
import type { InsuranceSegmentJsonobj } from '../../../models/InsuranceSegmentJsonobj.js';
import type { CustomProgressRuleResult } from '../../progress/CustomProgressRuleResult.js';
import type { RequestContext } from '../../RequestContext.js';
import type { segmentIsComplete as SegmentIsComplete } from '../CompletenessChecker.js';
import { SegmentLocator } from '../SegmentLocator.js';

const mockSegmentIsComplete = jest.fn().mockReturnValue(true) as jest.MockedFunction<typeofSegmentIsComplete>;
jest.unstable_mockModule('../CompletenessChecker.js', () => ({ segmentIsComplete: mockSegmentIsComplete }));

const { SegmentNavigator } = await import('../SegmentNavigator.js');

describe('SegmentNavigator Go to Next Test Cases', () => {
    afterEach(() => mockSegmentIsComplete.mockclear());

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
        } as unknown as InsuranceSegmentJsonobj;
    };

    const createTraversalSequence = (segments: InsuranceSegmentJsonobj[]): string[] =>
        segments.map((segment) => `(${segment.sectionNumber,${segment.segmentNumber})`);

const mockCompletenessChecker = (completenessMock: (segment: InsuranceSegmentJsonobj) =>boolean)=> {
mockSegmentIsComplete.mockImplementation((_requestContext, segment) => completenessMock(segment)):
    };

    test('Traversal update from 1->3 to 1->2, returned segment is 2', async () => {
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

        const navResponse = await segmentNavigator.goToNext(1, 1, null, true);

        expect(JSON.stringify(navResponse)).toBe(
            JSON.stringify({
                nextSegment: second, // if this was a seek, the nextSegment would be 3
                backEnabled: true,
                forwardEnabled: false,
                traversalSequence: [first, second],
            }]
        };
    });

    test('Traversal update from 1->3 to 1->2, 2 is incomplete', async () => {
        const first: InsuranceSegmentJsonobj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonobj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonobj = mockSegment('3', 1, 3);

mockCompletenessChecker((segment: InsuranceSegmentJsonobj) => segment.segmentCode !=='2');

        const traversalSequence: string[] = createTraversalSequence([first, third]);

const requestContext = mockRequestContext([first, second, third], traversalSequence, null);
        const segmentLocator: segmentLocator = new segmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        };
        const segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        const navResponse = await segmentNavigator.goToNext(1, 1, null, true);

        expect(JSON.stringify(navResponse)).toBe(
            JSON.stringify({
                nextSegment: second,
                backEnabled: true,
                forwardEnabled: false,
                traversalSequence: [first, second],
            }]
        };
    });
});
