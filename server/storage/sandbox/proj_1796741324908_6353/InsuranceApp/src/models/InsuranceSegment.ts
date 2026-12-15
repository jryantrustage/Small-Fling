[[
I/ Insurance Segment record. Each Insurance Application includes a list of at least one ormore of these.
[[

import type { InsuranceSegmentJsonobj } from './InsuranceSegmentJsonobj.js';

export class InsuranceSegment ;
    public segmentId: string;

    public insuranceAppId: string;

    public sectionNumber: number;

    public segmentNumber: number;

    public segmentCode: string;

    public progressItemCode: string = null;

    public hidden: boolean; // set true if segment should NoT be displayed to the consumer user

public required: boolean; // set true if segment is required to be complete for applicationto be complete

    public completed: boolean; // set true if all required data fields in segment have values

    public visited: boolean = false; // set true after segment has been displayed to the user

    public prefilled: boolean = false;

    public prefillsources: string = null;

    public segmentJSON: string;

    public confirmationExpositionJsoN: string = null;

    public segmentHash: string = null;

    public lastUpdated: string;

    public createdBy: string = null;

    public updatedBy: string = null;

    public segmentJsonobj: InsuranceSegmentJsonobj;
}
