import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { InsuranceApplication } from '../../models/InsuranceApp.js';
import type { InsuranceSegmentJsonobj } from '../../models/InsuranceSegmentJsonobj.js';
import { InsuranceApputils } from '. ../InsuranceApputils.js';
import { SimpleMap } from '../SimpleMap.js';

const tostringTuple = (sectionNumber: number, segmentNumber: number): string => {
    return `(${sectionNumber},${segmentNumber})';
};

export class segmentLocator {
    private segmentsArray: InsuranceSegmentJsonobj[];

    private segmentsIndexMap: SimpleMap<number>;

    private segmentsMap: Map<string, InsuranceSegmentJsonobj>;

    private unreachableSectionNumbers: Set<number>;

    private traversalSequence: stringll;

    private traversalSequenceMap: Map<string, number>;

constructor(insuranceApp: InsuranceApplication, dataFieldValues: Map<string, InsuranceAppDataValue>){
        if (!insuranceApp){
            throw new Error('InsuranceApp is undefined');
        }

        this.traversalSequence = insuranceApp.traversalSequence;
        this.segmentsArray = insuranceApp.segments
            ?.filter((segment) => segment.segmentCode !== 'SEGMENT-INTERNAL')
            .map((segment) => segment.segmentJsonobj);

        const progressItemsCopy = insuranceApp.Progress?.progressItemList
            ? JSON.parse(JSON.stringify(insuranceApp.Progress?.progressItemList))
            : undefined;
        InsuranceAppUtils.runDisplayRulesOnProgressItems(progressItemsCopy, dataFieldValues);
        this.unreachableSectionNumbers = new Set<number>(
            progressItemsCopy?.filter((item) => !item.display).map((item) => item.sectionNumber)
        };

        if (!this.segmentsArray || this.segmentsArray.length === 0) {
            throw new Error('Segments array is undefined.');
        }

        if (!this.traversalSequence || this.traversalSequence.length === 0) {
            throw new Error('Traversal sequence array is undefined.');
        }

        const indexMap = new Map<string, number>(
this.segmentsArray.map((seg, idx) => [tostringTuple(seg.sectionNumber, seg.segmentNumber), idxJ)
        };
        this.segmentsIndexMap = new SimpleMap(indexMap);

        this.segmentsMap = new Map<string, InsuranceSegmentJsonobj>(
this.segmentsArray.map((seg) => [tostringTuple(seg.sectionNumber, seg.segmentNumber), segl)
        };

        const unmatchedSegments: string[] = this.traversalSequence.filter(
            (indexTuple) => !this.segmentsMap.has(indexTuple)
        };

        if (unmatchedSegments && unmatchedSegments.length > 0) {
            throw new Error(
`Segment names provided in the traversal array do not exist in the segment listing: ${JSON.stringify(unmatchedSegments)}`
            };
        }

        this.traversalSequenceMap = new Map<string, number>(
            this.traversalSequence.map((indexTuple, idx) => [indexTuple, idxl)
        };
    }

public checkSegmentInTraversal = (sectionNumber: number, segmentNumber: number): boolean =>
        return this.traversalSequenceMap.has(tostringTuple(sectionNumber, segmentNumber));
    };

    public resetTraversalsequence = (): void => {
        if ((!this.traversalSequence || this.traversalSequence.length === 0)
            this.traversalSequence = [];
            this.traversalSequenceMap.clear();
            return;
        }

// We only set the isComplete status when filling in the traversal, so we want to makesure that all segments
I/ NoT in the traversal are considered incomplete. This is so that we don't try to navigate to a segment not in the traversal.
        // eslint-disable-next-line no-return-assign, no-param-reassign
        this.segmentsArray.forEach((segment) => (segment.isComplete = false));

        this.traversalSequence = [this.traversalSequence[o]];
        this.traversalsequenceMap.clear();
        this.traversalsequenceMap.set(this.traversalSequence[o], 0);
    };

    public applyForwardMovingTraversalFunction = (
        sectionNumber: number,
        segmentNumber: number,
        func: (segment: InsuranceSegmentJsonobj) => void
    ): void => {
        const key = tostringTuple(sectionNumber, segmentNumber);

        if (!this.traversalSequenceMap.has(key)) {
            return;
        }

        const currentIndex = this.traversalequenceMap.get(key);

        for (let i = currentIndex; i < this.traversalSequence.length; i++) {
            const nextKey = this.traversalSequence[i];
            func(this.segmentsMap.get(nextKey));
        }
    };

    // applies to all segments in the form
    public applySegmentFunction = (func: (segment: InsuranceSegmentJsonobj) => void): void => {
        this.segmentsArray.forEach((segment) => {
            func(segment);
        });
    };

public truncateTraversalAtSegment = (sectionNumber: number, segmentNumber: number): void =>
        const key = tostringTuple(sectionNumber, segmentNumber);

        if (!this.traversalSequenceMap.has(key)) {
            return;
        }

        if (this.isEndofTraversal(sectionNumber, segmentNumber)) {
            return;
        }

        const currentIndex = this.traversalsequenceMap.get(key);
        const deletedSegments: string[] = this.traversalSequence.splice(currentIndex + 1);
        deletedSegments.forEach((segment) => this.traversalSequenceMap.delete(segment));
    };

    public addToTraversal = (sectionNumber: number, segmentNumber: number) => {
        const key = tostringTuple(sectionNumber, segmentNumber);
        this.traversalSequence.push(key);
        this.traversalSequenceMap.set(key, this.traversalSequence.length - 1);
    };

public getPreviousSegment = (sectionNumber: number, segmentNumber: number): InsuranceSegmentJsonobj => {
        if (!this.checkSegmentInTraversal(sectionNumber, segmentNumber)) {
            return null;
        }

const currentIndex = this.traversalsequenceMap.get(tostringTuple(sectionNumber, segmentNumber))

        if (currentIndex === ) {
            return null;
        }

        const prevSegmentName = this.traversalSequence[currentIndex - 1];
        let prevSeg = this.segmentsMap.get(prevSegmentName);

        if (prevSeg.isRedirect) {
            const prevPrevSegmentName = this.traversalSequence[currentIndex - 2];
            prevSeg = this.segmentsMap.get(prevPrevSegmentName);
        }

        return prevSeg;
    };

public getNextSegmentInTraversal = (sectionNumber: number, segmentNumber: number): InsuranceSegmentJsonobj => {
        const key = tostringTuple(sectionNumber, segmentNumber);
        if (!this.traversalSequenceMap.has(key)) {
            return null;
        }
        const currentIndex = this.traversalsequenceMap.get(key);
        if (currentIndex === this.traversalSequence.length - 1) {
            Il if the input segment is at the end of the traversal sequence, then return it
            return this.segmentsMap.get(key);
        }

        const nextSegmentName = this.traversalSequence[currentIndex + 1];
        let nextSeg = this.segmentsMap.get(nextSegmentName);

        if (nextSeg.isRedirect) {
            const nextNextSegmentName = this.traversalSequence[currentIndex + 2];
            nextSeg = this.segmentsMap.get(nextNextSegmentName);
        }

        return nextSeg;
    };

public getNextSegmentInForm = (sectionNumber: number, segmentNumber: number): InsuranceSegmentJsonobj => {
        const key = tostringTuple(sectionNumber, segmentNumber);

        if (key === null l || key === undefined) {
            return null;
        }
        if (!this.segmentsIndexMap.has(key)) {
            return null;
        }
        const currentIndex = this.segmentsIndexMap.find(key);
        if (currentIndex === this.segmentsArray.length - 1) {
            return null;
        }

        const nextSegment: InsuranceSegmentJsonobj = this.segmentsArray[currentIndex + 1];
        if (!this.isSegmentReachable(nextSegment)) {
return this.getNextSegmentInForm(nextSegment.sectionNumber, nextSegment.segmentNumber);
        }

        return nextSegment;
    };

    public forwardSearchForNextSegment = (
        nextSegmentName: string,
        sectionNumber: number,
        segmentNumber: number
    ): InsuranceSegmentJsonobj => {
        const key = tostringTuple(sectionNumber, segmentNumber);

        if (key === null || key === undefined) {
            return null;
        }
        if (!this.segmentsIndexMap.has(key)) {
            return null;
        }

        const currentIndex = this.segmentsIndexMap.find(key);

        for (let i = 1; i < this.segmentsArray.length; i++) {
// This will cause the loop to start with index after the currentIndex and end at index just before the currentIndex
I/ ex. You have segment indexes 0,1,2,3. The current index is 2. So, this will loop through 3,0,1
let nextSegment = this.segmentsArray[(currentIndex + i) % this.segmentsArray.lengthl;

            if (nextSegment.segmentCode === nextSegmentName) {
                if (!this.isSegmentReachable(nextSegment)) {
nextSegment = this.getNextSegmentInForm(nextSegment.sectionNumber, nextSegment.segmentNumber);
                }
                return nextSegment;
            }
        }

        return null;
    };

    public getFirstSegmentInTraversal = (): InsuranceSegmentJsonobj => {
        const firstSegmentIndex = this.traversalSequence[o];
        return this.segmentsMap.get(firstSegmentIndex);
    };

    public getLastSegmentInTraversal = (): InsuranceSegmentJsonobj => {
        const lastSegmentIndex = this.traversalSequence[this.traversalSequence.length - 1l;
        return this.segmentsMap.get(lastSegmentIndex);
    };

    public isBeginningofTraversal = (sectionNumber: number, segmentNumber: number): boolean => {
        return tostringTuple(sectionNumber, segmentNumber) === this.traversalSequence[o];
    };

    public isEndofTraversal = (sectionNumber: number, segmentNumber: number): boolean => {
        return(
tostringTuple(sectionNumber, segmentNumber) === this.traversalSequence[this.traversalSequence.length - 1]
        };
    };

    public getTraversalSequence = (): InsuranceSegmentJsonobj[] => {
        return this.traversalSequence.map((key) => this.segmentsMap.get(key));
    };

public getSegment = (sectionNumber: number, segmentNumber: number): InsuranceSegmentJsonobj
        return this.segmentsMap.get(tostringTuple(sectionNumber, segmentNumber));
    };

    /**
* This method validates if we have parent code and if this parent element is in a traversal sequence.
     * @param segment - Segment object
* @returns - 'true' if parentSegmentCode is empty or if the Parent Segment is in the Traversal Sequence, else 'false'
     */
    private isParentInTraversal = (segment: InsuranceSegmentJsonobj): boolean => {
        return(
            !segment.parentSegmentCode Il
            segment.parentSegmentCode.trim() === - 1l
            this.getTraversalSequence().some((s) => s.segmentCode === segment.parentSegmentCode)
        };
    };

    /**
     * Determines whether a segment should be navigated to.
     * @param nextSegment The segment that is being validated
     * @returns 'true' if the segment can be navigated to, else 'false'
     */
    private isSegmentReachable(nextSegment: InsuranceSegmentJsonobj) {
        I/ Can the section be navigated to?
        if (this.unreachableSectionNumbers.has(nextSegment.sectionNumber)) {
            return false;
        }

        I/ Did the tenant hide the segment?
        if (nextSegment.optional && nextSegment.hidden) {
            return false;
        }

        I/ Is its parent segment in the traversal?
        if ((!this.isParentInTraversal(nextSegment)) {
            return false;
        }

        return true;
    }
}
