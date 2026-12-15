import type { DataField } from '../../../models/components/DataField.js';
import { InsuranceAppDataValue } from '../../../models/components/InsuranceAppDataValue.js';
import type { ProgressTo, Rule } from '../../../models/components/ProgressTo.js';

import type { InsuranceApplication } from '../../../models/InsuranceApp.js';
import type { InsuranceSegmentJsonobj } from '../../../models/InsuranceSegmentJsonobj.js';
import { SimpleMap } from '../../SimpleMap.js';
import type { RequestContext } from '../../RequestContext.js';
import { SegmentLocator } from '../SegmentLocator.js';
import { SegmentNavigator } from '../SegmentNavigator.js';
import testInsuranceApp from './test_files/insurance_app_for_future_segments.json';

/**
* Get a copy of the testInsuranceApp.
* Every test will need its own copy and this avoids having to read it in multiple times
* @returns a copy of the test 'InsuranceApplication'
*/
function getCopyofTestInsuranceApp(): InsuranceApplication {
    return JSON.parse(JSON.stringify(testInsuranceApp)) as InsuranceApplication;
}

describe('SegmentNavigator - GetFutureSegmentsFromCurrentData()', () => {
    test('when on last segment, returns empty array', async () => {
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = getCopyofTestInsuranceApp();
requestContext.insuranceApp.traversalSequence.push('(1,5)'); // just need to set the last traversal to the last segment in section

const dataFieldsMap = new SimpleMap<InsuranceAppDataValue>(new Map<string, InsuranceAppDataValue>());
        const segmentLocator: segmentLocator = new segmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        };
const segmentNavigator: segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        const futureSegments: InsuranceSegmentJsonobj[] =
            await segmentNavigator.getFutureSegmentsFromCurrentDataAsync(dataFieldsMap);

        expect(futureSegments).tostrictEqual([]);
    });

test('when all following segments are parents, with no rules, all should be returned',async ()=> {
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = getCopyofTestInsuranceApp();

const dataFieldsMap = new SimpleMap<InsuranceAppDataValue>(new Map<string, InsuranceAppDataValue>());
const segmentLocator: segmentLocator = new segmentLocator(requestContext.insuranceApp,dataFieldsMap);
const segmentNavigator: segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        const futureSegments: InsuranceSegmentJsonobj[] =
            await segmentNavigator.getFutureSegmentsFromCurrentDataAsync(dataFieldsMap);

        expect(futureSegments).not.toBe(null);
        expect(futureSegments.length).toBe(4);
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-2')).toBeTruthy();
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-3')).toBeTruthy();
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-4')).toBeTruthy();
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-5')).toBeTruthy();
    });

    test('when next segment is child, skip and return all parents', async () => {
        const requestContext = { as RequestContext;
        requestContext.insuranceApp = getCopyofTestInsuranceApp();
        const secondSegment: InsuranceSegmentJsonobj =
        const parentSegmentCode = 'SEGMENT-1';
        secondSegment.parentSegmentCode = parentSegmentCode;

const dataFieldsMap = new SimpleMap<InsuranceAppDataValue>(new Map<string, InsuranceAppDataValue>());
        const segmentLocator: segmentLocator = new segmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        };
const segmentNavigator: segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        const futureSegments: InsuranceSegmentJsonobj[] =
            await segmentNavigator.getFutureSegmentsFromCurrentDataAsync(dataFieldsMap);

        expect(futureSegments).not.toBe(null);
        expect(futureSegments.length).toBe(3);
expect(futureSegments.some((segment) => segment.segmentCode === secondSegment.segmentCode)).toBeFalsy(); // child segment
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-3')).toBeTruthy();
        expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-5')).toBeTruthy();
    });

    test('when child becomes a parent, return it with other parents', async () => {
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = getCopyofTestInsuranceApp();
        requestContext.insuranceApp.traversalSequence.push('(1,2)');
        const parentSegmentCode = 'SEGMENT-1';
const secondSegment: InsuranceSegmentJsonobj = requestContext.insuranceApp.segments[1].segmentJsonobj;
        secondSegment.parentSegmentCode = parentSegmentCode;
const thirdSegment: InsuranceSegmentJsonobj = requestContext.insuranceApp.segments[2].segmentJsonobj;
        thirdSegment.parentSegmentCode = parentSegmentCode;

const dataFieldsMap = new SimpleMap<InsuranceAppDataValue>(new Map<string, InsuranceAppDataValue>());
        const segmentLocator: segmentLocator = new segmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        };
const segmentNavigator: segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        const futureSegments: InsuranceSegmentJsonobj[] =
            await segmentNavigator.getFutureSegmentsFromCurrentDataAsync(dataFieldsMap);

        expect(futureSegments).not.toBe(null);
        expect(futureSegments.length).toBe(3);
expect(futureSegments.some((segment) => segment.segmentCode === thirdSegment.segmentCode)).toBeTruthy(); // child became a parent
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-4')).toBeTruthy();
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-5')).toBeTruthy();
    });

test('when parent segment progressTo rule succeeds to navigate passed another parent, skipparent and return others', async () => {
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = getCopyofTestInsuranceApp();
        requestContext.insuranceApp.traversalSequence.push('(1,2)');
        const parentSegment: InsuranceSegmentJsonobj =
        const parentSegmentCode: string = parentSegment.segmentCode;
        const dataField1: DataField = parentSegment.fieldGroups[o].dataFields[o];
const dataFieldsMap: Map<string, InsuranceAppDataValue> = new Map<string, InsuranceAppDataValue>();
        const valuel: string = 'true';
dataFieldsMap.set(dataField1.fieldCode, new InsuranceAppDataValue(dataField1.fieldCode,value1));
        const segmentCode4: string = requestContext.insuranceApp.segments[3].segmentCode;
const secondSegment: InsuranceSegmentJsonobj = requestContext.insuranceApp.segments[1].segmentJsonobj;
        secondSegment.parentSegmentCode = parentSegmentCode;
        secondSegment.progressTo = [
            {
                destination: segmentCode4,
                rules:[
                    {
                        field: dataField1.fieldCode,
                        value: value1,
                    } as Rule,
                ],
             as ProgressTo,
        ];
const thirdSegment: InsuranceSegmentJsonobj = requestContext.insuranceApp.segments[2].segmentJsonobj;
        thirdSegment.parentSegmentCode = parentSegmentCode;

        const simpleDataFieldsMap = new SimpleMap<InsuranceAppDataValue>(dataFieldsMap);
const segmentLocator: segmentLocator = new segmentLocator(requestContext.insuranceApp,dataFieldsMap);
const segmentNavigator: segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        const futureSegments: InsuranceSegmentJsonobj[] =
            await segmentNavigator.getFutureSegmentsFromCurrentDataAsync(simpleDataFieldsMap);

        expect(futureSegments).not.toBe(null);
        expect(futureSegments.length).toBe(2);
expect(futureSegments.some((segment) => segment.segmentCode === thirdSegment.segmentCode)).toBeFalsy(); // child became a parent, but navigated passed
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-4')).toBeTruthy();
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-5')).toBeTruthy();
    });

test('when parent segment progressTo rule fails to navigate passed another parent, displayall parents', async () => {
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = getCopyofTestInsuranceApp();
        requestContext.insuranceApp.traversalSequence.push('(1,2)');
const parentSegment: InsuranceSegmentJsonobj = requestContext.insuranceApp.segments[o].segmentJsonobj;
        const parentSegmentCode: string = parentSegment.segmentCode;
        const dataField1: DataField = parentSegment.fieldGroups[o].dataFields[o];
const dataFieldsMap: Map<string, InsuranceAppDataValue> = new Map<string, InsuranceAppDataValue>();
        const valuel: string = 'true';
dataFieldsMap.set(dataField1.fieldCode, new InsuranceAppDataValue(dataField1.fieldCode,value1));
        const segmentCode4: string = requestContext.insuranceApp.segments[3].segmentCode;
const secondSegment: InsuranceSegmentJsonobj = requestContext.insuranceApp.segments[1].segmentJsonobj;
        secondSegment.parentSegmentCode = parentSegmentCode;
        secondSegment.progressTo = [
            {
                destination: segmentCode4,
                rules:[
                    {
                        field: dataField1.fieldCode,
                        value: 'false',
                     as Rule,
                ],
            } as ProgressTo,
        ];
const thirdSegment: InsuranceSegmentJsonobj = requestContext.insuranceApp.segments[2].segmentJsonobj;
        thirdSegment.parentSegmentCode = parentSegmentCode;

        const simpleDataFieldsMap = new SimpleMap<InsuranceAppDataValue>(dataFieldsMap);
const segmentLocator: segmentLocator = new segmentLocator(requestContext.insuranceApp,dataFieldsMap);
const segmentNavigator: segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        const futureSegments: InsuranceSegmentJsonobj[] =
            await segmentNavigator.getFutureSegmentsFromCurrentDataAsync(simpleDataFieldsMap);

        expect(futureSegments).not.toBe(null);
        expect(futureSegments.length).toBe(3);
expect(futureSegments.some((segment) => segment.segmentCode === thirdSegment.segmentCode)).toBeTruthy(); // failed to navigate passed this
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-4')).toBeTruthy();
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-5')).toBeTruthy();
    });

    test.each(['SEGMENT-1', 'SEGMENT-3'])(
        // The first SEGMENT-1 is completed, SEGMENT-3 is the first future segment
        'when circular navigation logic is found, stop there and show what you have - %p',
        async (circularSegmentCode: string) => {
            const requestContext = {} as RequestContext;
            requestContext.insuranceApp = getCopyofTestInsuranceApp();
            requestContext.insuranceApp.traversalsequence.push('(1,2)'):
const fourthSegment: InsuranceSegmentJsonobj = requestContext.insuranceApp.segments[3].segmentJsonobj;
            fourthSegment.progressTo = [ destination: circularSegmentCode } as ProgressTo];

const simpleDataFieldsMap = new SimpleMap<InsuranceAppDataValue>(new Map<string, InsuranceAppDataValue>());
            const segmentLocator: segmentLocator = new segmentLocator(
                requestContext.insuranceApp,
                new Map<string, InsuranceAppDataValue>()
            };
const segmentNavigator: segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

            const futureSegments: InsuranceSegmentJsonobj[] =
awaitsegmentNavigator.getFutureSegmentsFromCurrentDataAsync(simpleDataFieldsMap);

            expect(futureSegments).not.toBe(null);
            expect(futureSegments.length).toBe(2);
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-3')).toBeTruthy();
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-4')).toBeTruthy(); // stop here since destination brings you back to 1
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-5')).toBeFalsy();
        }
    ];

    test('when navigates to next section, stop there and show what you have', async () => {
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = getCopyofTestInsuranceApp();
        requestContext.insuranceApp.traversalSequence.push('(1,2)');
        const reviewSegmentCode: string = 'SEGMENT-REVIEW-AND-SUBMIT';
const fourthSegment: InsuranceSegmentJsonobj = requestContext.insuranceApp.segments[3].segmentJsonobj;
        fourthSegment.progressTo = [{ destination: reviewSegmentCode } as ProgressTo];

const simpleDataFieldsMap = new SimpleMap<InsuranceAppDataValue>(new Map<string, InsuranceAppDataValue>());
        const segmentLocator: segmentLocator = new segmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        };
const segmentNavigator: segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        const futureSegments: InsuranceSegmentJsonobj[] =
            await segmentNavigator.getFutureSegmentsFromCurrentDataAsync(simpleDataFieldsMap);

        expect(futureSegments).not.toBe(null);
        expect(futureSegments.length).toBe(2);
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-3')).toBeTruthy();
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-4')).toBeTruthy(); // stops here since destination is another section
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-5')).toBeFalsy();
    });

    test('when next segment is optional and hidden, skip and return all other', async () => {
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = getCopyofTestInsuranceApp();
const secondSegment: InsuranceSegmentJsonobj = requestContext.insuranceApp.segments[1].segmentJsonobj;
        const parentSegmentCode = 'SEGMENT-1';
        secondSegment.parentSegmentCode = parentSegmentCode;
        secondSegment.optional = true;
        secondSegment.hidden = true;

const dataFieldsMap = new SimpleMap<InsuranceAppDataValue>(new Map<string, InsuranceAppDataValue>());
        const segmentLocator: segmentLocator = new segmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        };
const segmentNavigator: segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        const futureSegments: InsuranceSegmentJsonobj[] =
            await segmentNavigator.getFutureSegmentsFromCurrentDataAsync(dataFieldsMap);

        expect(futureSegments).not.toBe(null);
        expect(futureSegments.length).toBe(3);
expect(futureSegments.some((segment) => segment.segmentCode === secondSegment.segmentCode)).toBeFalsy();
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-3')).toBeTruthy();
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-4')).toBeTruthy();
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-5')).toBeTruthy();
    });

    test('when next segment is optional and not hidden', async () => {
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = getCopyofTestInsuranceApp();
const secondSegment: InsuranceSegmentJsonobj = requestContext.insuranceApp.segments[1].segmentJsonobj;
        secondSegment.optional = true;
        secondSegment.hidden = false;

const dataFieldsMap = new SimpleMap<InsuranceAppDataValue>(new Map<string, InsuranceAppDataValue>());
        const segmentLocator: segmentLocator = new segmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        };
const segmentNavigator: segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        const futureSegments: InsuranceSegmentJsonobj[] =
            await segmentNavigator.getFutureSegmentsFromCurrentDataAsync(dataFieldsMap);

        expect(futureSegments).not.toBe(null);
        expect(futureSegments.length).toBe(4);
        expect(futureSegments.some((segment) => segment.segmentCode ===
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-3')).toBeTruthy();
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-4')).toBeTruthy();
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-5')).toBeTruthy();
    });
    test('when next segment is not optional and not hidden', async () => {
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = getCopyofTestInsuranceApp();
const secondSegment: InsuranceSegmentJsonobj = requestContext.insuranceApp.segments[1].segmentJsonobj;
        secondSegment.optional = false;
        secondSegment.hidden = false;

const dataFieldsMap = new SimpleMap<InsuranceAppDataValue>(new Map<string, InsuranceAppDataValue>());
        const segmentLocator: segmentLocator = new segmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        };
        const segmentNavigator: segmentNavigator = new segmentNavigator(requestContext,

        const futureSegments: InsuranceSegmentJsonobj[] =
            await segmentNavigator.getFutureSegmentsFromCurrentDataAsync(dataFieldsMap);

        expect(futureSegments).not.toBe(null);
        expect(futureSegments.length).toBe(4);
expect(futureSegments.some((segment) => segment.segmentCode === secondSegment.segmentCode)).toBeTruthy();
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-3')).toBeTruthy();
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-4')).toBeTruthy();
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-5')).toBeTruthy();
    });
    test('when next segment is not optional and hidden', async () => {
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = getCopyofTestInsuranceApp();
const secondSegment: InsuranceSegmentJsonobj = requestContext.insuranceApp.segments[1].segmentJsonobj;
        const parentSegmentCode = 'SEGMENT-1';
        secondSegment.parentSegmentCode = parentSegmentCode;

        secondSegment.optional = false;
        secondSegment.hidden = true;

const dataFieldsMap = new SimpleMap<InsuranceAppDataValue>(new Map<string, InsuranceAppDataValue>());
        const segmentLocator: segmentLocator = new segmentLocator(
            requestContext.insuranceApp,
            new Map<string, InsuranceAppDataValue>()
        };
const segmentNavigator: segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        const futureSegments: InsuranceSegmentJsonobj[] =
            await segmentNavigator.getFutureSegmentsFromCurrentDataAsync(dataFieldsMap);

        expect(futureSegments).not.toBe(null);
        expect(futureSegments.length).toBe(3);
expect(futureSegments.some((segment) => segment.segmentCode === secondSegment.segmentCode)).toBeFalsy();
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-3')).toBeTruthy();
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-4')).toBeTruthy();
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-5')).toBeTruthy();
    });

    test('when next segment is redirect', async () => {
        const requestContext = {} as RequestContext;
        requestContext.insuranceApp = getCopyofTestInsuranceApp();
const secondSegment: InsuranceSegmentJsonobj = requestContext.insuranceApp.segments[1].segmentJsonobj;
        secondSegment.isRedirect = true;

const dataFieldsMap = new SimpleMap<InsuranceAppDataValue>(new Map<string, InsuranceAppDataValue>());
const segmentLocator: segmentLocator = new segmentLocator(requestContext.insuranceApp,dataFieldsMap);
const segmentNavigator: segmentNavigator = new segmentNavigator(requestContext, segmentLocator);

        const futureSegments: InsuranceSegmentJsonobj[] =
            await segmentNavigator.getFutureSegmentsFromCurrentDataAsync(dataFieldsMap);

        expect(futureSegments).not.toBe(null);
        expect(futureSegments.length).toBe(3);
expect(futureSegments.some((segment) => segment.segmentCode === secondSegment.segmentCode)).toBeFalsy();
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-3')).toBeTruthy();
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-4')).toBeTruthy();
expect(futureSegments.some((segment) => segment.segmentCode === 'SEGMENT-5')).toBeTruthy();
    });
});
