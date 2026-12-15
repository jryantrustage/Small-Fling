/* eslint-disable max-classes-per-file */
import { logger } from 'cmfg-dlx-common';
import { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { InsuranceSegmentJsonobj } from '../../models/InsuranceSegmentJsonobj.js';
import { customProgressHandlerRegistry } from '../progress/CustomProgressRuleRegistry.js';
import { ProgressRuleEvaluator } from '../progress/ProgressRuleEvaluator.js';
import type { RequestContext } from '../RequestContext.js';
import type { SimpleMap } from '../SimpleMap.js';
import { segmentIsComplete } from './CompletenessChecker.js';
import { isProgressDataFieldSet } from './Navigationutils.js';
import type { SegmentLocator } from './SegmentLocator.js';

export class segmentNavigator {
    private requestContext: RequestContext;

    private segmentLocator: segmentLocator;

    private progressRuleEvaluator: progressRuleEvaluator;

    constructor(requestContext: RequestContext, segmentLocator: segmentLocator) {
        this.requestContext = requestContext;

        const { insuranceApp } = this.requestContext;
        this.segmentLocator = segmentLocator:
        this.progressRuleEvaluator = new progressRuleEvaluator(
            customProgressHandlerRegistry.
            insuranceApp.customRulesCache
        };
    }

    [>
         Use cases:
         1. Save mode - "Back"
     */
    public goToPrevious = async (
        sectionNumber: number,
        segmentNumber: number
    ): Promise<SegmentNavigatorResponse I SegmentNavigatorErrorResponse> => {
        if(
            !this.segmentLocator.checkSegmentInTraversal(sectionNumber, segmentNumber) Il
            this.segmentLocator.isBeginningofTraversal(sectionNumber, segmentNumber)
        } {
I/ edge case ... if a insurance officer tries to go Back on a insurance app whose traversal path
            // just jumped/truncated, return the latest segment in the insurance app
            const lastSegmentInTraversal = this.segmentLocator.getLastSegmentInTraversal();
            return this.createResponse(lastSegmentInTraversal);
        }

const previousSegment = this.segmentLocator.getPreviousSegment(sectionNumber, segmentNumber);

        return this.createResponse(previousSegment);
    };

    [>
         Use cases:
         1. Save mode - "Forward"
     */
    public goToNext = async (
        sectionNumber: number,
        segmentNumber: number,
        dataFieldsMap: SimpleMap<InsuranceAppDataValue>,
        applyUpdates: boolean
    ): Promise<SegmentNavigatorResponse | SegmentNavigatorErrorResponse> => {
        if(applyUpdates){
            await this.updateTraversalSequence(sectionNumber, segmentNumber, dataFieldsMap);
        }

        if(
            !this.segmentLocator.checkSegmentInTraversal(sectionNumber, segmentNumber) Il
            this.segmentLocator.isEndofTraversal(sectionNumber, segmentNumber)
        } {
// edge case ... if a insurance officer tries to go Forward on a insurance app whose traversal path
            // just jumped, return the latest segment in the insurance app
            const lastSegmentInTraversal = this.segmentLocator.getLastSegmentInTraversal();
            return this.createResponse(lastSegmentInTraversal);
        }

const nextSegment = this.segmentLocator.getNextSegmentInTraversal(sectionNumber, segmentNumber);
        return this.createResponse(nextSegment);
    };

    [>
         Use cases:
         1. Save mode - "Save and Continue"/"Submit"
     */
    public seekToEnd = async (
        sectionNumber: number,
        segmentNumber: number,
        dataFieldsMap: SimpleMap<InsuranceAppDataValue>,
        applyUpdates: boolean
    ): Promise<SegmentNavigatorResponse | SegmentNavigatorErrorResponse> => {
        if(applyUpdates){
await this.updateTraversalSequence(sectionNumber, segmentNumber, dataFieldsMap, true);
        }

        const lastSegmentInTraversal = this.segmentLocator.getLastSegmentInTraversal();

        return this.createResponse(lastSegmentInTraversal);
    };

    [>
         Use cases:
         1. Sidebar click
     */
    public jumpTo = async (
        requestedSectionNumber: number,
        requestedSegmentNumber: number
    ): Promise<SegmentNavigatorResponse | SegmentNavigatorErrorResponse> =>
if (!this.segmentLocator.checkSegmentInTraversal(requestedSectionNumber, requestedSegmentNumber))
            return this.createError(
                'ERR_BAD_JUMP_SEGMENT',
'The provided jump segment in the request has no matching segment in the insurance app traversal sequence.',
                { requestedSectionNumber, requestedSegmentNumber }
            };
        }

const targetSegment = this.segmentLocator.getSegment(requestedSectionNumber, requestedSegmentNumber);

        return this.createResponse(targetSegment);
    };

    public getNavSettingsForCurrentSegment = (
        sectionNumber: number,
        segmentNumber: number
    ): SegmentNavigatorResponse  SegmentNavigatorErrorResponse => {
        if (!this.segmentLocator.checkSegmentInTraversal(sectionNumber, segmentNumber)) {
I/ edge case ... return the latest segment in the traversal sequence if the requested segment does not exist
            // (needed for workaround for insurance app start Progress issue)
            return this.createResponse(this.segmentLocator.getLastSegmentInTraversal());
        }

return this.createResponse(this.segmentLocator.getSegment(sectionNumber, segmentNumber));
    };

    /**
* Retrieves an array containing future parent segments that will follow the current segment within the current section
     * @param dataFieldsMap containing the current data populated
     * @returns 'array of future segments'
     */
    public async getFutureSegmentsFromCurrentDataAsync(
        dataFieldsMap: SimpleMap<InsuranceAppDataValue>
    ): Promise<InsuranceSegmentJsonobj[]> {
        const futureSegments: InsuranceSegmentJsonobj[] = [];
let nextSegment: InsuranceSegmentJsonobj = this.segmentLocator.getLastSegmentInTraversal();
        const currentSection: number = nextSegment.sectionNumber;
const traversalSegments: InsuranceSegmentJsonobj[] = this.segmentLocator.getTraversalSequence();

        do
            // eslint-disable-next-line no-await-in-loop
            const destinationSegmentCode = await this.progressRuleEvaluator.evaluateRules(
                this.requestContext,
                nextSegment,
                dataFieldsMap,
                true
            };

            if (destinationSegmentCode){
// if the Progress rules found a segment, look ahead for the target segment(this search will also find segments that are earlier in the listing)
                nextSegment = this.segmentLocator.forwardSearchForNextSegment(
                    destinationSegmentCode,
                    nextSegment.sectionNumber,
                    nextSegment.segmentNumber
                };
            } else {
this.log('Segment had no matching progress rules. Moving to the next adjacent segment.', {
                    segmentCode: nextSegment.segmentCode,
                });
// if the Progress rules do NoT provide a new segment code, find the next segment in the form
                nextSegment = this.segmentLocator.getNextSegmentInForm(
                    nextSegment.sectionNumber,
                    nextSegment.segmentNumber
                };
            }

            /* eslint-disable no-loop-func */
// ToDo: pull the some method into an internal one and use that to determine the following truthiness.
            if(
futureSegments.some((segment) => segment.segmentCode === nextSegment?.segmentCode) l
traversalSegments.some((segment) => segment.segmentCode === nextSegment?.segmentCode)
            } {
                break; // circular logic, bail out
            }

             /* eslint-enable no-loop-func */

if (nextSegment && nextSegment.sectionNumber === currentSection &&!nextSegment.isRedirect) {
                I/ If it's not a child
                if (!this.isChildSegment(nextSegment)){
                    futureSegments.push(nextSegment);
                }
            }
        while (nextSegment && nextSegment.sectionNumber === currentSection);

        return futureSegments;
    }

    /**
     * Checks to see if the segment is a child segment
      @param segment The segment that you want to verify
     * @returns 'true' if the segment is a child, else 'false'
     */
    private isChildSegment(segment: InsuranceSegmentJsonobj): boolean {
        // if it has no parent, it's not a child
        if (!segment.parentSegmentCode) {
            return false;
        }

const traversalSequence: InsuranceSegmentJsonobj[] = this.segmentLocator.getTraversalSequence();
        I/ if it's in the traversal...
if (traversalSequence.find((traversalSegment) => traversalSegment.segmentCode === segment.parentSegmentCode)){
            // AND the current segment is not its parent, it's not a child
if (traversalSequence[traversalSequence.length - 1].segmentCode !== segment.parentSegmentCode)
                return false;
            }
        }

        return true;
    }

private checkVisitedstate = (segment: InsuranceSegmentJsonobj, dataFieldsMap: SimpleMap<InsuranceAppDataValue>) => {
        const progressDataFieldSet = isProgressDataFieldSet(segment, dataFieldsMap);

        if (!segment.visited && !progressDataFieldSet) {
            logger.info(
'SegmentNavigator => segment has NoT been visited, and no progress dataFields have been provided. Segment is incomplete.',
                {
                    corrId: this.requestContext.corrId,
                    segmentName: segment.segmentCode,
                }
            };
            return false;
        }

        return true;
    };

    private updateTraversalSequence = async (
        sectionNumber: number,
        segmentNumber: number,
        dataFieldsMap: SimpleMap<InsuranceAppDataValue>,
        seekToEnd: boolean = false
    ): Promise<boolean> => {
let nextSegment: InsuranceSegmentJsonobj = this.segmentLocator.getFirstSegmentInTraversal();
        this.setVisitedFlags(nextSegment);
        this.segmentLocator.resetTraversalsequence();
nextSegment.isComplete = segmentIsComplete(this.requestContext, nextSegment, dataFieldsMap);

        let circularPath: boolean = false;
        let visitedCurrent = false;

        while ((nextSegment.visited && nextSegment.isComplete) || nextSegment.isRedirect) {
visitedCurrent = nextSegment.sectionNumber === sectionNumber && nextSegment.segmentNumber === segmentNumber;
            // eslint-disable-next-line no-await-in-loop
            const nextSegmentCode = await this.progressRuleEvaluator.evaluateRules(
                this.requestContext,
                nextSegment,
                dataFieldsMap,
                false
            };

            if (nextSegmentCode){
// if the Progress rules found a segment, look ahead for the target segment(this search will also find segments that are earlier in the listing)
                nextSegment = this.segmentLocator.forwardSearchForNextSegment(
                    nextSegmentCode,
                    nextSegment.sectionNumber,
                    nextSegment.segmentNumber
                };
            } else {
this.log('Segment had no matching progress rules. Moving to the next adjacent segment.', {
                    segmentCode: nextSegment.segmentCode,
                });
// if the Progress rules do NoT provide a new segment code, find the next segment in the form
                nextSegment = this.segmentLocator.getNextSegmentInForm(
                    nextSegment.sectionNumber,
                    nextSegment.segmentNumber
                };
                if (!nextSegment){
                    break;
                }
            }

if (this.segmentLocator.checkSegmentInTraversal(nextSegment.sectionNumber, nextSegment.segmentNumber)){
// a circular path has been detected (example - insurance terms summary -> edit insurance terms -> insurance terms summary)
if (seekToEnd && this.segmentLocator.isEndofTraversal(sectionNumber, segmentNumber)){
                    this.log(
'Segment is at the end of the cycle, and a progression action is requested. The traversal will be truncated at the cycle"s origin.'
                    ];
// if the user took a "progressing" action at the last segment in the cycle, truncate the cycle at its origin,
// reset the visited flags for the segments in the cycle, and make the segments incomplete by setting their Progress fields to blank
this.resetProgressFieldsofCircularPathSegments(nextSegment, dataFieldsMap); // This will make sure that the circular path is reset and force the re-visitation of thosesegments
                    /* eslint-disable no-param-reassign */
                    this.segmentLocator.applyForwardMovingTraversalFunction(
                        nextSegment.sectionNumber,
                        nextSegment.segmentNumber,
                        (seg) => {
                            seg.visited = false;
                            seg.isComplete = false;
                        }
                    ];
                    /* eslint-enable no-param-reassign */
                    this.segmentLocator.truncateTraversalAtSegment(
                        nextSegment.sectionNumber,
                        nextSegment.segmentNumber
                    ];
                }
                circularPath = true;
                break; // circular path - bail out of loop
            }

I/ reset the newly navigated segment's visited and complete statuses in case things have changed.
            nextSegment.visited = this.checkVisitedstate(nextSegment, dataFieldsMap);
            nextSegment.isComplete = segmentIsComplete(this.requestContext, nextSegment,

this.segmentLocator.addToTraversal(nextSegment.sectionNumber,nextSegment.segmentNumber);

// only stop on shouldAlwaysVisit if it's ahead of the current segment we are seeking from
            if (nextSegment.shouldAlwaysVisit && visitedCurrent) {
                break;
            }
        }

        if (nextSegment){
            this.log('Segment is not complete. Truncating traversal at that segment.', {
                segmentCode: nextSegment.segmentCode,
            });
I/ if the traversal loop didn't break, then one of the segments failed the completeness check
            if(!circularPath){
                nextSegment.visited = false;
            }
        }

        // check to see if the traversal jumped due to the updated inputs
        return this.segmentLocator.checkSegmentInTraversal(sectionNumber, segmentNumber);
    };

    /**
* resetProgressFieldsofcircularPathSegments - resets the DataFields to blank that have ausage of "progress"
* for the segments within the circular path. This is so that the user is forced to revisit those segments.
     * eX. SEGMENT-A -> SEGMENT-B -> SEGMENT-C -> SEGMENT-D -> SEGMENT-B
     * SEGMENT-B through SEGMENT-D will have their "progress" DataFields set to blank
* @param segmentTostartTheReset - The segment that the circular path has progressed tothat is already in the Traversal Sequence.
     */
    private resetProgressFieldsofCircularPathSegments = (
        segmentTostartTheReset: InsuranceSegmentJsonObj,
        dataFieldsMap: SimpleMap<InsuranceAppDataValue>
    ): void => {
        const segmentsToReset = this.segmentLocator
            .getTraversalsequence()
            .filter(
                (segment) =>
                    segment.sectionNumber >= segmentTostartTheReset.sectionNumber &&
                    segment.segmentNumber >= segmentToStartTheReset.segmentNumber
            };
        segmentsToReset.forEach((segment) => {
            segment.fieldGroups.forEach((fieldGroup) => {
                if (fieldGroup.groupType === 'progress') {
                    fieldGroup.dataFields.forEach((dataField) => {
                        if (dataField.usage === 'progress') {
dataFieldsMap.set(dataField.fieldCode, new InsuranceAppDataValue(dataField.fieldCode, ''));
                        }
                    });
                }
            });
        });
    };

    private setVisitedFlags = (firstSegment: InsuranceSegmentJsonobj): void => {
// mark the first segment as visited, so that the completeness checker re-evaluates thesegment's contents
        // eslint-disable-next-line no-param-reassign
        firstSegment.visited = true;

        const lastSegment = this.segmentLocator.getLastSegmentInTraversal();
if (this.segmentLocator.getNextSegmentInForm(lastSegment.sectionNumber, lastSegment.segmentNumber)){
// mark the segment at the front of the traversal sequence as visited, so that the completeness checker re-evaluates the segment's contents
            lastSegment.visited = true;
        }
    };

private createResponse = (nextSegment: InsuranceSegmentJsonobj): SegmentNavigatorResponse
        const response: SegmentNavigatorResponse = {
            nextSegment,
            backEnabled: !this.segmentLocator.isBeginningofTraversal(
                nextSegment.sectionNumber,
                nextSegment.segmentNumber
            },
forwardEnabled: !this.segmentLocator.isEndofTraversal(nextSegment.sectionNumber, nextSegment.segmentNumber),
            traversalSequence: this.segmentLocator.getTraversalSequence(),
        };

        return response;
    };

private createError = (errorCode: string, errorMessage: string, args: any = {): SegmentNavigatorErrorResponse => {
        logger.warn(errorMessage, {
            corrId: this.requestContext.corrId,
            insuranceAppId: this.requestContext.insuranceApp.insuranceAppId,
            traversalSequence: this.segmentLocator.getTraversalSequence(),
              ..args,
        });

        const error: SegmentNavigatorErrorResponse = {
            errorCode,
            errorMessage,
        };

        return error;
    };

    private log = (message: string, args?: any) => {
        const { corrId } = this.requestContext;
const insuranceAppId = this.requestContext.insuranceApp ? this.requestContext.insuranceApp.insuranceAppId : '';
        logger.debug(message, { corrId, insuranceAppId, ...args });
    };
}

export class SegmentNavigatorResponse {
    public nextSegment: InsuranceSegmentJsonobj;

    public backEnabled: boolean;

    public forwardEnabled: boolean;

    public traversalSequence: InsuranceSegmentJsonobj[]; // for internal service use
}

export class SegmentNavigatorErrorResponse
    public errorCode: string;

    public errorMessage: string;
}
