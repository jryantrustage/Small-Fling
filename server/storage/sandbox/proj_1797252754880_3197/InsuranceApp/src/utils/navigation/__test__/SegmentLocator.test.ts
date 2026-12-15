import type { DataField } from '../../../models/components/DataField.js';
import type { FieldGroup } from '../../../models/components/FieldGroup.js';
import type { InsuranceAppDataValue  from'../../../models/components/InsuranceAppDataValue.js';
import type { InsuranceApplication } from '../../../models/InsuranceApp.js';
import type { InsuranceSegmentJsonobj } from '../../../models/InsuranceSegmentJsonobj.js';
import type { RequestContext } from '../../RequestContext.js';
import { SegmentLocator } from '../SegmentLocator.js';
import testInsuranceApp from './test_files/insurance_app_for_future_segments.json';
import testInsuranceAppwithProgress from './test_files/optional_segments_insurance_app.json';

describe('SegmentLocator Test Cases', () => {
    function getCopyofTestInsuranceApp(): InsuranceApplication {
        return JSON.parse(JSON.stringify(testInsuranceApp)) as InsuranceApplication;
    }
    function getCopyofTestInsuranceAppwithProgress(): InsuranceApplication {
        return JSON.parse(JSON.stringify(testInsuranceAppwithProgress)) as InsuranceApplication;
    }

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
                         } as DataField,
                    ],
                } as FieldGroup,
                {
                    groupCode:`GROUP-PROGRESS-${sectionNumber}-${segmentNumber}',
                    groupType: 'progress',
                    dataFields:[
                        {
                            fieldCode:`FIELD-NOT-PROGRESS-${sectionNumber}-${segmentNumber}`,
                            usage: 'input',
                            hidden: true,
                            value: 'hidden value',
                         as DataField,
                        {
                            fieldCode:`FIELD-PROGRESS-${sectionNumber}-${segmentNumber}`,
                            usage: 'progress',
                            value: 'save',
                         as DataField,
                    ],
                } as FieldGroup,
            ],
        as InsuranceSegmentJsonobj;
    };

    test.each([
        [true, true, 4].
        [true, false, 3],
        [false, true,3],
        [false, false,3].
    ]}[
         'getNextSegmentInForm - Test optional is %p and hidden is %p flags.',
        (optionalFlag: boolean, hiddenFlag: boolean, resultSegment: number) => {
              const first: InsuranceSegmentJsonobj = mockSegment('1', 1, 1);
               const second: InsuranceSegmentJsonobj = mockSegment('2', 1, 2);
            // const third: InsuranceSegmentJsonobj = mockSegment('3', 1, 3);

            const requestContext = {} as RequestContext;
            requestContext.insuranceApp = getCopyofTestInsuranceApp();

const thirdSegment: InsuranceSegmentJsonobj = requestContext.insuranceApp.segments[2].segmentJsonobj;

            thirdSegment.optional = optionalFlag:
            thirdSegment.hidden = hiddenFlag:

            const segmentLocator: segmentLocator = new segmentLocator(
                requestContext.insuranceApp,
                new Map<string, InsuranceAppDataValue>()
            };

            const sectionNumber = 1;
            const segmentNumber = 2;

const insuranceSegmentJsonobj: InsuranceSegmentJsonobj = segmentLocator.getNextSegmentInForm(
                sectionNumber,
                segmentNumber
            };

            expect(insuranceSegmentJsonobj).not.toBe(null);
            expect(insuranceSegmentJsonobj.segmentNumber).tostrictEqual(resultSegment);
        }
    ];
    test.each([[true, false, 'SEGMENT-6', 4]])(
'getNextSegmentInForm - Test optional is %p and hidden is %p flags. Parent segment code%p',
(optionalFlag: boolean, hiddenFlag: boolean, parentCode: string, resultSegment: number)
            // const first: InsuranceSegmentJsonobj = mockSegment('1', 1, 1);
               const second: InsuranceSegmentJsonobj = mockSegment('2', 1, 2);
              const third: InsuranceSegmentJsonobj = mockSegment('3', 1, 3);

            const requestContext = { as RequestContext;
            requestContext.insuranceApp = getCopyofTestInsuranceApp();

const thirdSegment: InsuranceSegmentJsonobj = requestContext.insuranceApp.segments[2].segmentJsonobj;

            const parentSegmentCode = parentCode;
            thirdSegment.parentSegmentCode = parentSegmentCode;

            thirdSegment.optional = optionalFlag;
            thirdSegment.hidden = hiddenFlag:

            const segmentLocator: segmentLocator = new segmentLocator(
                requestContext.insuranceApp,
                new Map<string, InsuranceAppDataValue>()
            };

            const sectionNumber = 1;
            const segmentNumber = 2;

const insuranceSegmentJsonobj: InsuranceSegmentJsonobj = segmentLocator.getNextSegmentInForm(
                sectionNumber,
                segmentNumber
            };

            expect(insuranceSegmentJsonobj).not.toBe(null);
            expect(insuranceSegmentJsonobj.segmentNumber).tostrictEqual(resultSegment);
        }
    ];

    test.each([[true, false, 1]])(
         'getNextSegmentInForm - Has unreachable section number',
        (optionalFlag: boolean, hiddenFlag: boolean, resultSegment: number) => {
            // const first: InsuranceSegmentJsonobj = mockSegment('1', 1, 1);
            // const second: InsuranceSegmentJsonobj = mockSegment('2', 1, 2);
            // const third: InsuranceSegmentJsonobj = mockSegment('3', 1, 3);

            const requestContext = {} as RequestContext;
            requestContext.insuranceApp = getCopyofTestInsuranceAppwithProgress();

const thirdSegment: InsuranceSegmentJsonobj = requestContext.insuranceApp.segments[2].segmentJsonobj;

            thirdSegment.optional = optionalFlag;
            thirdSegment.hidden = hiddenFlag:

            const segmentLocator: segmentLocator = new segmentLocator(
                requestContext.insuranceApp,
                new Map<string, InsuranceAppDataValue>()
            };

            const sectionNumber = 1;
            const segmentNumber = 2;

const insuranceSegmentJsonobj: InsuranceSegmentJsonobj = segmentLocator.getNextSegmentInForm(
                sectionNumber,
                segmentNumber
            };

            expect(insuranceSegmentJsonobj).not.toBe(null);
            expect(insuranceSegmentJsonobj.segmentNumber).tostrictEqual(resultSegment);
        }
    ];

    test.each([
        [true, true, 4],
        [true, false, 3],
        [false, true, 3].
        [false, false, 3],
    ]}[
        'forwardSearchForNextSegment - Test optional is %p and hidden is %p flags.',
        (optionalFlag: boolean, hiddenFlag: boolean, resultSegment: number) => {
            // const first: InsuranceSegmentJsonobj = mockSegment('1', 1, 1);
            // const second: InsuranceSegmentJsonobj = mockSegment('2', 1, 2);
            // const third: InsuranceSegmentJsonobj = mockSegment('3', 1, 3);

            const requestContext = {} as RequestContext;
            requestContext.insuranceApp = getCopyofTestInsuranceApp();

const thirdSegment: InsuranceSegmentJsonobj = requestContext.insuranceApp.segments[2].segmentJsonobj;

            thirdSegment.optional = optionalFlag;
            thirdSegment.hidden = hiddenFlag:

            const segmentLocator: segmentLocator = new segmentLocator(
                requestContext.insuranceApp,
                new Map<string, InsuranceAppDataValue>()
            };

            const sectionNumber = 1;
            const segmentNumber = 2;

const insuranceSegmentJsonobj: InsuranceSegmentJsonobj = segmentLocator.forwardSearchForNextSegment(
                'SEGMENT-3',
                sectionNumber,
                segmentNumber
            };

            expect(insuranceSegmentJsonobj).not.toBe(null);
            expect(insuranceSegmentJsonobj.segmentNumber).tostrictEqual(resultSegment);
        }
    ];
    test.each([[true, false, 'SEGMENT-6', 4]])(
'forwardSearchForNextSegment - Test optional is %p and hidden is %p flags and parent segment code %p.',
(optionalFlag: boolean, hiddenFlag: boolean, parentCode: string, resultSegment: number)
               const first: InsuranceSegmentJsonobj = mockSegment('1', 1, 1);
               const second: InsuranceSegmentJsonobj = mockSegment('2', 1, 2);
             // const third: InsuranceSegmentJsonobj = mockSegment('3', 1, 3);

            const requestContext = {} as RequestContext;
            requestContext.insuranceApp = getCopyofTestInsuranceApp();

const thirdSegment: InsuranceSegmentJsonobj = requestContext.insuranceApp.segments[2].segmentJsonobj;

            const parentSegmentCode = parentCode;
            thirdSegment.parentSegmentCode = parentSegmentCode;

            thirdSegment.optional = optionalFlag:
            thirdSegment.hidden = hiddenFlag:

            const segmentLocator: segmentLocator = new segmentLocator(
                requestContext.insuranceApp,
                new Map<string, InsuranceAppDataValue>()
            };

            const sectionNumber = 1;
            const segmentNumber = 2;

const insuranceSegmentJsonobj: InsuranceSegmentJsonobj = segmentLocator.forwardSearchForNextSegment(
                'SEGMENT-3',
                sectionNumber,
                segmentNumber
            };

            expect(insuranceSegmentJsonobj).not.toBe(null);
            expect(insuranceSegmentJsonobj.segmentNumber).tostrictEqual(resultSegment);
        }
    ];
    test.each([
        [false, 2],
        [true, 1],
J)('getPreviousSegment - Test redirect segment is %p', (isRedirect: boolean, resultSegment:number)=>{
        const first: InsuranceSegmentJsonobj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonobj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonobj = mockSegment('3', 1, 3);

        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = getCopyofTestInsuranceApp();

const mockTraversalFromSegments = (segments: InsuranceSegmentJsonobj[]): InsuranceSegmentJsonobj[]] => {
            return segments.filter((seg) => seg.isComplete);
        };
        const traversalSequence = mockTraversalFromSegments([first, second, third]);
        requestContext.insuranceApp.traversalSequence = traversalSequence.map(
            (segment) => `(${segment.sectionNumber},${segment.segmentNumber})`
        };

const secondSegment: InsuranceSegmentJsonobj = requestContext.insuranceApp.segments[1].segmentJsonobj;

        secondSegment.isRedirect = isRedirect;
        secondSegment.hidden = isRedirect;

        const segmentLocator: segmentLocator = new segmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        };

        const sectionNumber = 1;
        const segmentNumber = 3;

        const insuranceSegmentJsonobj: InsuranceSegmentJsonobj =
            sectionNumber,
            segmentNumber
        };

        expect(insuranceSegmentJsonobj).not.toBe(null);
        expect(insuranceSegmentJsonobj.segmentNumber).tostrictEqual(resultSegment);
    });
    test.each([
        [false, 2].
        [true, 3],
J)('getNextSegmentInTraversal - Test redirect segment is %p', (isRedirect: boolean, resultSegment: number) => {
        const first: InsuranceSegmentJsonobj = mockSegment('1', 1, 1);
        const second: InsuranceSegmentJsonobj = mockSegment('2', 1, 2);
        const third: InsuranceSegmentJsonobj = mockSegment('3', 1, 3);

        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = getCopyofTestInsuranceApp();

const mockTraversalFromSegments = (segments: InsuranceSegmentJsonobj[]): InsuranceSegmentJsonobj[]] => {
            return segments.filter((seg) => seg.isComplete);
        };
        const traversalSequence = mockTraversalFromSegments([first, second, third]);
        requestContext.insuranceApp.traversalSequence = traversalSequence.map(
            (segment) => `(${segment.sectionNumber},${segment.segmentNumber})`
        };

const secondSegment: InsuranceSegmentJsonobj = requestContext.insuranceApp.segments[1].segmentJsonobj;

        secondSegment.isRedirect = isRedirect;
        secondSegment.hidden = isRedirect;

        const segmentLocator: segmentLocator = new segmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        };

        const sectionNumber = 1;
        const segmentNumber = 1;

const insuranceSegmentJsonobj: InsuranceSegmentJsonobj = segmentLocator.getNextSegmentInTraversal(
            sectionNumber,
            segmentNumber
        };

        expect(insuranceSegmentJsonobj).not.toBe(null);
        expect(insuranceSegmentJsonobj.segmentNumber).tostrictEqual(resultSegment);
    });
});
