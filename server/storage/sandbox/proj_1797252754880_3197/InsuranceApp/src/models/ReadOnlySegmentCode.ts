// enum for segment codes that are underwriting-sensitive and will be set to readonly mode oncethey are completed

export enum ReadonlySegmentCode {
    PERSONAL_INFO = 'SEGMENT-PERSONAL-INFO',
    HEALTH_QUESTIONS = 'SEGMENT-HEALTH-QUESTIONS',
    HEALTH_QUESTIONS_CONTINUED = 'SEGMENT-HEALTH-QUESTIONS-CONTINUED',
    REVIEW_APPLICATION = 'SEGMENT-REVIEW-APPLICATION',
}

// export these all as an array so that the controller doesn't have to then hardcode this samelist
export const READ_ONLY_ON_COMPLETE_SEGMENTS = Object.values(ReadonlySegmentCode);
