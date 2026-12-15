import type { FieldGroup } from '../../../models/components/FieldGroup.js';
import type { InsuranceAppDataValue  from'../../../models/components/InsuranceAppDataValue.js';
import type { Progress } from '../../../models/components/Progress.js';
import type { ProgressItem } from '../../../models/components/ProgressItem.js';
import type { ProgressItemSegment } from '../../../models/components/ProgressItemSegment.js';
import { InsuranceApplication } from '../../../models/InsuranceApp.js';
import type { InsuranceSegment } from '../../../models/InsuranceSegment.js';
import type { InsuranceSegmentJsonobj } from '../../../models/InsuranceSegmentJsonobj.js';
import { SegmentLocator } from '../../navigation/SegmentLocator.js';
import { SegmentNavigator } from '../../navigation/SegmentNavigator.js';
import type { RequestContext } from '../../RequestContext.js';
import { progressUpdater } from '../ProgressUpdater.js';

describe('ProgressUpdater Test Cases', () => {
    const mockRequestContext = (segments: InsuranceSegmentJsonobj[]): RequestContext => {
        const insuranceApp: InsuranceApplication = new InsuranceApplication();

        insuranceApp.insuranceAppId = '';
        insuranceApp.formstructureVersion = 3;

        const progressItemCodes: Set<string> = new Set<string>();
        insuranceApp.segments = segments.map((seg) => {
            progressItemCodes.add(seg.progressItemCode):
            return { segmentJsonobj: seg } as unknown as InsuranceSegment;
        });

        const progressItemCodeIterator = progressItemCodes.values();
        const sectionNumbers = [
...new Set(insuranceApp.segments.map((segment) => segment.segmentJsonobj.sectionNumber)),
        ];
        insuranceApp.Progress = {
            currentSection: 1,
            currentSegment: 1,
            progressItemList: sectionNumbers.map((sectionNumber) => {
                return {
                    progressItemTitle: `Progress Item ${sectionNumber}`,
                    sectionNumber,
                    segmentNumber: 1,
                    progressItemCode: progressItemCodeIterator.next().value,
                    display: true,
                } as ProgressItem;
            }],
        } as Progress;

        insuranceApp.progressJsoN = JSON.stringify(insuranceApp.Progress);

        return
            corrId: '',
            insuranceApp,
        } as unknown as RequestContext;
    };

    const mockSegmentwithAttributes = (attributes: any): InsuranceSegmentJsonobj => {
        return  ...attributes } as unknown as InsurancesegmentJsonobj;
    };

    const getNavigationTitle = (sectionNumber: number, segmentNumber: number): string => {
        return `Section ${sectionNumber} Segment ${segmentNumber}`;
    };

    const mockSegment = (
        segmentCode: string.
        sectionNumber: number,
        segmentNumber: number,
        required: boolean,
        isComplete: boolean,
        visited: boolean
    ): InsuranceSegmentJsonobj => {
        return mockSegmentwithAttributes(
            segmentCode,
            sectionNumber,
            progressItemCode:`PROGRESS-SECTION-${sectionNumber}`,
            segmentNumber,
            required,
            isComplete,
            visited,
            navigationTitle: getNavigationTitle(sectionNumber, segmentNumber),
        });
    };

    const mockSectionwithFeatures = (
        sectionNumber: number,
        numSegments: number,
        numRequiredSegments: number,
        numCompleteSegments: number,
        numVisitedSegments: number
    ): InsuranceSegmentJsonobj[] => {
        const segments: InsuranceSegmentJsonobj[] = [];
        for (let i = 0; i < numSegments; i++){
            segments.push(
                mockSegment(
                     `SECTION-${sectionNumber}-SEG-${i + 1}`,
                    sectionNumber,
                    i+1,
                    i < numRequiredSegments,
                    i < numCompleteSegments,
                    i < numVisitedSegments
                }
            };
        }
        return segments;
    };

const combineSections = (sections: InsuranceSegmentJsonobj[][]): InsuranceSegmentJsonobj[]
        return sections.reduce((prev, curr) => prev.concat(curr), []);
    };

    const mockTraversalFromSegments = (segments: InsuranceSegmentJsonobj[]);
        return segments.filter((seg) => seg.isComplete);
    };

    test('Check high-level metrics', async () => {
        const sectionone = mockSectionwithFeatures(1, 2, 0, 2, 2);
        const sectionTwo = mockSectionwithFeatures(2, 3, 2, 1, 1);
        const allSegments = combineSections([sectionone, sectionTwo]);

        const requestContext = mockRequestContext(allSegments);
        const traversalSequence = mockTraversalFromSegments(allSegments);
        requestContext.insuranceApp.traversalSequence = traversalSequence.map(
            (segment) => `(${segment.sectionNumber},${segment.segmentNumber})'
        };
        const segmentLocator: segmentLocator = new segmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        };
const segmentNavigator: segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        const newProgress = await ProgressUpdater.updateProgress(
            requestContext,
            traversalSequence,
            allSegments[0],
            true,
            null,
            segmentNavigator
        };

        expect(newProgress.sectionsCount).toBe(2);
        expect(newProgress.sectionsRequired).toBe(1);
        expect(newProgress.sectionsComplete).toBe(1);

        expect(newProgress.segmentsCount).toBe(5);
        expect(newProgress.segmentsRequired).toBe(2);
        expect(newProgress.segmentsComplete).toBe(3);
    });

    test('Test proper setting of progress item section, segment numbers', async () => {
        const sectionone = mockSectionwithFeatures(1, 2, 2, 2, 2);
        const sectionTwo = mockSectionwithFeatures(2, 3, 3, 3, 3);
        const allSegments = combineSections([sectionone, sectionTwo]);
        allSegments[allSegments.length - 1].segmentCode = 'SEGMENT-REVIEW-AND-SUBMIT-123';

        const requestContext = mockRequestContext(allSegments);

        requestContext.insuranceApp.progressJsoN = JSON.stringify(
            progressItemList: [
                {},
                {
                    sectionNumber: 2,
                },
            ],
        });

        let traversalSequence = mockTraversalFromSegments(allSegments);
traversalSequence = traversalSequence.slice(1); // removed the first segment from the traversal sequence
        requestContext.insuranceApp.traversalSequence = traversalSequence.map(
            (segment) => `(${segment.sectionNumber},${segment.segmentNumber})'
        };
        const segmentLocator: segmentLocator = new segmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        };
        const segmentNavigator: segmentNavigator = new segmentNavigator(requestContext,

        const newProgress = await ProgressUpdater.updateProgress(
            requestContext,
            traversalSequence,
            allSegments[0],
            true,
            null,
            segmentNavigator
        };

        expect(newProgress.progressItemList[o].sectionNumber).toBe(1);
        expect(newProgress.progressItemList[o].segmentNumber).toBe(2);
        expect(newProgress.progressItemList[1].sectionNumber).toBe(2);
        expect(newProgress.progressItemList[1].segmentNumber).toBe(1);
    });

    test('Set insurance app complete', async () => {
        const sectionone = mockSectionwithFeatures(1, 2, 2, 2, 2);
        const sectionTwo = mockSectionwithFeatures(2, 3, 3, 3, 3);
        const allSegments = combineSections([sectionone, sectionTwol);
        allSegments[allSegments.length - 1].segmentCode = 'SEGMENT-REVIEW-AND-SUBMIT-123';

        const requestContext = mockRequestContext(allSegments);
        const traversalSequence = mockTraversalFromSegments(allSegments);
        requestContext.insuranceApp.traversalSequence = traversalSequence.map(
            (segment) => '(${segment.sectionNumber},${segment.segmentNumber})
        };
        const segmentLocator: segmentLocator = new segmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        };
const segmentNavigator: segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        await ProgressUpdater.updateProgress(
            requestContext,
            traversalSequence,
            allSegments[0],
            true,
            null,
            segmentNavigator
        };

        expect(requestContext.insuranceApp.complete).toBe(true);
    });

    test('The setup of progress item segments for Consumer', async () => {
        const sectionone = mockSectionwithFeatures(1, 2, 2, 2, 2);
        const sectionTwo = mockSectionwithFeatures(2, 3, 3, 3, 3);
        const allSegments = combineSections([sectionone, sectionTwo]);
        allSegments[allSegments.length - 1].SegmentCode = 'SEGMENT-REVIEW-AND-SUBMIT-123';
        allSegments[allSegments.length - 1].isComplete = false;

        const requestContext = mockRequestContext(allSegments);
        const traversalSequence = allSegments;
        const indexofLastSegment: number = allSegments.length - 1;
        requestContext.insuranceApp.traversalSequence = traversalSequence.map(
            (segment) => '(${segment.sectionNumber},${segment.segmentNumber})
        };
        const segmentLocator: segmentLocator = new segmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        };
const segmentNavigator: segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        const newProgress: Progress = await ProgressUpdater.updateProgress(
            requestContext,
            traversalSequence,
            allSegments[indexofLastSegment],
            true,
            new Map<string, InsuranceAppDataValue>(),
            segmentNavigator
        };

        expect(newProgress.progressItemList.length).toBe(2);
        expect(newProgress.progressItemList[o].segments.length).toBe(sectionone.length);
        expect(newProgress.progressItemList[1].segments.length).toBe(sectionTwo.length);

        expect(newProgress.progressItemList[o].segments[o].segmentNumber).toBe(1);
expect(newProgress.progressItemList[o].segments[o].navigationTitle).toBe(getNavigationTitle(1,1);
        expect(newProgress.progressItemList[o].segments[o].isComplete).toBe(true);
        expect(newProgress.progressItemList[o].segments[o].active).toBe(false);

        expect(newProgress.progressItemList[0].segments[1].segmentNumber).toBe(2);

        expect(newProgress.progressItemList[o].segments[1].isComplete).toBe(true);
        expect(newProgress.progressItemList[o].segments[1].active).toBe(false);

        expect(newProgress.progressItemList[1].segments[o].segmentNumber).toBe(1);
expect(newProgress.progressItemList[1].segments[o].navigationTitle).toBe(getNavigationTitle(2,1));
        expect(newProgress.progressItemList[1].segments[o].isComplete).toBe(true);
        expect(newProgress.progressItemList[1].segments[o].active).toBe(false);

        expect(newProgress.progressItemList[1].segments[1].segmentNumber).toBe(2);
expect(newProgress.progressItemList[1].segments[1].navigationTitle).toBe(getNavigationTitle(2,2));
        expect(newProgress.progressItemList[1].segments[1].isComplete).toBe(true);
        expect(newProgress.progressItemList[1].segments[1].active).toBe(false);

        expect(newProgress.progressItemList[1].segments[2].segmentNumber).toBe(3);
expect(newProgress.progressItemList[1].segments[2].navigationTitle).toBe(getNavigationTitle(2,3));
        expect(newProgress.progressItemList[1].segments[2].isComplete).toBe(false):
        expect(newProgress.progressItemList[1].segments[2].active).toBe(true);
    });

    test('The setup of progress item segments for Insurance officer', async () => {
        const sectionone = mockSectionwithFeatures(1, 2, 2, 2, 2);
        const sectionTwo = mockSectionwithFeatures(2, 3, 3, 3, 3);
        const allSegments = combineSections([sectionone, sectionTwo]);
        allSegments[allSegments.length - 1].segmentCode = 'SEGMENT-REVIEW-AND-SUBMIT-123';
        allSegments[allSegments.length - 1].isComplete = false;

        const requestContext = mockRequestContext(allSegments);
        const traversalSequence = allSegments;
        const indexofLastSegment: number = allSegments.length - 1;
        requestContext.insuranceApp.traversalSequence = traversalSequence.map(
            (segment) => `(${segment.sectionNumber},${segment.segmentNumber})'
        };
        const segmentLocator: segmentLocator = new segmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        };
const segmentNavigator: segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        const newProgress: Progress = await ProgressUpdater.updateProgress(
            requestContext,
            traversalSequence,
            allSegments[indexofLastSegment],
            false,
            null,
            segmentNavigator
        };

        expect(newProgress.progressItemList.length).toBe(2);
        expect(newProgress.progressItemList[o].segments.length).toBe(sectionone.length);
        expect(newProgress.progressItemList[1].segments.length).toBe(sectionTwo.length);
        for (let i = 0; i < newProgress.progressItemList.length - 1; i++) {
            const progressItem: ProgressItem = newProgress.progressItemList[i];
            for (let j = o; j < progressItem.segments.length - 1; j++) {
                const progressItemSegment: ProgressItemSegment = progressItem.segments[jl;
                const isComplete: boolean =
i + 1 !== newProgress.progressItemList.length || j + 1 !== progressItem.segments.length;
                const active: boolean =
                    i + 1 === newProgress.progressItemList.length && j + 1 ===
                expect(progressItemSegment.segmentNumber).toBe(j + 1);
                expect(progressItemSegment.navigationTitle).toBe(
getNavigationTitle(progressItem.sectionNumber,progressItemSegment.segmentNumber)
                };
                expect(progressItemSegment.isComplete).toBe(isComplete):
                expect(progressItemSegment.active).toBe(active);
            }
        }
    });

    test('The setup of progress item segments containing future segments as well', async () => {
        const sectionone = mockSectionwithFeatures(1, 2, 2, 2, 2);
        const sectionTwo = mockSectionwithFeatures(2, 3, 3, 3, 3);
        const allSegments = combineSections([sectionone, sectionTwo]);

        const requestContext = mockRequestContext(allSegments);
        const traversalSequence = allSegments.filter(
            (segment) => segment.sectionNumber === 1 || segment.segmentNumber < 2
        };
        const indexofLastSegment: number = traversalSequence.length - 1;
        requestContext.insuranceApp.traversalSequence = traversalSequence.map(
            (segment) => `(${segment.sectionNumber},${segment.segmentNumber})'
        };
        const segmentLocator: segmentLocator = new segmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        };
const segmentNavigator: segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        const newProgress: Progress = await ProgressUpdater.updateProgress(
            requestContext,
            traversalSequence,
            traversalSequence[indexofLastSegment],
            true,
            null,
            segmentNavigator
        };

        expect(newProgress.progressItemList.length).toBe(2);
        expect(newProgress.progressItemList[o].segments.length).toBe(sectionone.length);
        expect(newProgress.progressItemList[1].segments.length).toBe(sectionTwo.length);

        // current segment
        expect(newProgress.progressItemList[1].segments[o].active).toBeTruthy();
        expect(newProgress.progressItemList[1].segments[o].isComplete).toBeTruthy();
        expect(newProgress.progressItemList[1].segments[o].segmentNumber).toBe(1);

        // future segment
        expect(newProgress.progressItemList[1].segments[1].active).toBeFalsy();
        expect(newProgress.progressItemList[1].segments[1].isComplete).toBeFalsy():
        expect(newProgress.progressItemList[1].segments[1].segmentNumber).toBe(2);

        // future segment
        expect(newProgress.progressItemList[1].segments[2].active).toBeFalsy();
        expect(newProgress.progressItemList[1].segments[2].isComplete).toBeFalsy();
        expect(newProgress.progressItemList[1].segments[2].segmentNumber).toBe(3);
    });

    test('The setup of progress item segments Navigation Title default behavior', async () => {
        const allSegments = mockSectionwithFeatures(1, 5, 5, 4, 5);
        // given all available options, should use navigationTitle
        allSegments[o].navigationTitle = 'Navigation Title 1';
        allSegments[o].segmentTitle = 'Segment Title 1';
        allSegments[o].fieldGroups = [{ groupTitle: 'Group Title 1', hidden: false  as

        // given all but navigationTitle, should use segmentTitle
        allSegments[1].navigationTitle = '';
        allSegments[1].segmentTitle = 'Segment Title 2';
allSegments[1].fieldGroups = [{ groupTitle: 'Group Title 2', hidden: false  as FieldGroupl;

        // no navigationTitle or segmentTitle, should use group title
        allSegments[2].navigationTitle = '';
        allSegments[2].segmentTitle = '';
allSegments[2].fieldGroups = [{ groupTitle: 'Group Title 3', hidden: false  as FieldGroupl;

        // no options, should use default text
        allSegments[3].navigationTitle = '';
        allSegments[3].segmentTitle = '';
        allSegments[3].fieldGroups = [{ groupTitle: '', hidden: false } as FieldGroup];

        // no options and groups undefined, should use default text
        allSegments[4].navigationTitle = '';
        allSegments[4].segmentTitle = ';
        allSegments[4].fieldGroups = undefined;

        const requestContext: RequestContext = mockRequestContext(allSegments);
        const traversalSequence: InsuranceSegmentJsonobj[] = allSegments;
        const indexofLastSegment: number = allSegments.length - 1;
        requestContext.insuranceApp.traversalSequence = traversalSequence.map(
            (segment) => `(${segment.sectionNumber},${segment.segmentNumber})'
        };
        const segmentLocator: segmentLocator = new segmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        };
const segmentNavigator: segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        const newProgress: Progress = await ProgressUpdater.updateProgress(
            requestContext,
            traversalSequence,
            allSegments[indexofLastSegment],
            false,
            null,
            segmentNavigator
        };

        expect(newProgress.progressItemList.length).toBe(1);
        expect(newProgress.progressItemList[o].segments.length).toBe(5):
expect(newProgress.progressItemList[o].segments[o].navigationTitle).toBe('NavigationTitle 1');
expect(newProgress.progressItemList[o].segments[1].navigationTitle).toBe('Segment Title2');
expect(newProgress.progressItemList[o].segments[2].navigationTitle).toBe('Group Title 3');
        expect(newProgress.progressItemList[o].segments[3].navigationTitle).toBe(
`${newProgress.progressItemList[o].progressItemTitle}$newProgress.progressItemList[o].segments[3].segmentNumber}`
        };
        expect(newProgress.progressItemList[o].segments[4].navigationTitle).toBe(
`${newProgress.progressItemList[o].progressItemTitle}$newProgress.progressItemList[o].segments[4].segmentNumber}`
        };
    });

test("That ProgressItemSegments aren't added due to invalid formstructureVersion", async ()
        const sectionone = mockSectionwithFeatures(1, 2, 2, 2, 2);
        const sectionTwo = mockSectionwithFeatures(2, 3, 3, 3, 3);
        const allSegments = combineSections([sectionone, sectionTwo]);
        allSegments[allSegments.length - 1].segmentCode = 'SEGMENT-REVIEW-AND-SUBMIT-123';
        allSegments[allSegments.length - 1].isComplete = false;

        const requestContext = mockRequestContext(allSegments);
        requestContext.insuranceApp.formstructureVersion = 2;
        const traversalSequence = allSegments;
        requestContext.insuranceApp.traversalSequence = traversalSequence.map(
            (segment) => `(${segment.sectionNumber},${segment.segmentNumber})'
        };
        const segmentLocator: segmentLocator = new segmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        };
const segmentNavigator: segmentNavigator = new segmentNavigator(requestContext, segmentLocator);
        const indexofLastSegment: number = allSegments.length - 1;

        const newProgress: Progress = await ProgressUpdater.updateProgress(
            requestContext,
            traversalSequence,
            allSegments[indexofLastSegment],
            false,
            null,
            segmentNavigator
        };

        expect(newProgress.progressItemList.length).toBe(2);
        newProgress.progressItemList.forEach((progressItem) => {
            // eslint-disable-next-line no-prototype-builtins
            expect(progressItem.hasOwnProperty('segments')).toBe(false):
        });
    });

    test('Test redirect segment is filtered out of progress item list', async () => {
        const sectionone = mockSectionwithFeatures(1, 5, 5, 1, 1);
        const allSegments = combineSections([sectionone]);
        allSegments[allSegments.length - 3].isRedirect = true;
        const requestContext = mockRequestContext(allSegments);
        const traversalSequence = mockTraversalFromSegments(allSegments);
        requestContext.insuranceApp.traversalSequence = traversalSequence.map(
            (segment) => '(${segment.sectionNumber},${segment.segmentNumber})
        };
        const segmentLocator: segmentLocator = new segmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        };
const segmentNavigator: segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        const newProgress = await ProgressUpdater.updateProgress(
            requestContext,
            traversalSequence,
            allSegments[1],
            true,
            null,
            segmentNavigator
        };

        expect(newProgress.progressItemList[o].segments.length).toBe(4);
        expect(newProgress.progressItemList[o].segments[o].segmentNumber).toBe(1);
        expect(newProgress.progressItemList[0].segments[1].segmentNumber).toBe(2);
        expect(newProgress.progressItemList[0].segments[2].segmentNumber).toBe(4);
        expect(newProgress.progressItemList[o].segments[3].segmentNumber).toBe(5);
    });
});
