import type { DisplayRule } from './DisplayRule.js';
import type { ProgressItemSegment } from './ProgressItemSegment.js';

export class ProgressItem {
    public progressItemTitle: string;

    public arialabel: string;

    public progressItemCode: string;

    public isComplete: boolean = false;

    public active: boolean = false;

    public display: boolean = false;

    public startTimestamp: string = null;

    public completeTimestamp: string = null;

    public progressSegmentCount: number = O;

    public progressSegmentsComplete: number = O;

    public displayRules?: DisplayRule[] = []; // we don't show these to CDX/LoX

public sectionNumber?: number = null; // we don't show this to CDx/Lox (confusing becausemissing numbers when optional segments are hidden)

public segmentNumber?: number = null; // first segment in the section that is included inthe traversal sequence (changes with updates)

    public segments: ProgressItemSegment[] = [];
}
