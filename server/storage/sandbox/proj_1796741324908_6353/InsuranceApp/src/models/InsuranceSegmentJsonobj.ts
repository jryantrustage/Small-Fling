[[
// Insurance Segment JSON Object
[[

import type { Exposition } from './components/Exposition.js';
import type { FieldGroup } from './components/FieldGroup.js';
import type { ProgressTo } from './components/ProgressTo.js';

export class InsuranceSegmentJsonobj {
    public segmentId: string;

    public insuranceAppId: string;

    public sectionNumber: number;

    public segmentNumber: number;

    public segmentCode: string;

    public progressItemCode: string;

    public segmentTitle: string;

    public navigationTitle: string;

    public parentSegmentCode: string;

    public hidden: boolean; // set true if segment should NoT be displayed to the consumer user

public required: boolean; // set true if segment is required to be complete for applicationto be complete

    public isComplete: boolean; // set true if all required data fields in segment have values

    public readonly: boolean = false;

    public visited: boolean = false; // set true after segment has been displayed to the user

public isRedirect: boolean = false; // set true if segment is for redirecting only (NoTdisplayed to the consumer but evaluates Progress rules)

public shouldAlwaysVisit: boolean = false; // set to true if seekToEnd navigation shouldstop on this segment

    public prefilled: boolean = false;

    public prefillsources: string = null;

    public segmentJSON: string;

    public confirmationExpositionJsoN: string = null;

    public lastUpdated: string;

    public createdBy: string = null;

    public updatedBy: string = null;

    public exposition: Exposition[];

    public progressTo: ProgressTo[];

    public fieldGroups: FieldGroup[];

    public optional: boolean = false;

    public captchaRequired: boolean; // Indicates if this segment is protected by a CApTCHA
}
