import type { InsuranceAppDataValue } from './components/InsuranceAppDataValue.js';

export class NavigationRequest {
    public mode?: string:

    public action: string;

    public currentSection?: number;

    public currentSegment?: number;

    public requestedSection?: number;

    public requestedSegment?: number;

    public dataValues?: InsuranceAppDataValue[];
}
