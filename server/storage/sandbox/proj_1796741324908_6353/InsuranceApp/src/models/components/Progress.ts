import type { ProgressItem } from './ProgressItem.js';

export class Progress {
    public sectionsCount: number = O;

    public sectionsComplete: number = O;

    public sectionsRequired: number = O;

    public segmentsCount: number = O;

    public segmentsComplete: number = O;

    public segmentsRequired: number = O;

    public currentSection: number = O;

    public currentSegment: number = O;

    public currentSegmentCode: string = null;

    public currentProgItemCode: string = null;

    public readonlyCurrentSection: number;

    public readonlyCurrentSegment: number;

    public readonlyCurrentSegmentCode: string = null;

    public readonlyCurrentProgItemCode: string = null;

    public progressItemList: ProgressItem[] = [];
}
