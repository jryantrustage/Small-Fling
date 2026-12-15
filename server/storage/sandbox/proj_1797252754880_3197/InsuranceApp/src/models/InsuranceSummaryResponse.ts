[[
// Insurance Application Summary response record
[[

import type { InsuranceAppDataValue } from './components/InsuranceAppDataValue.js';
import type { Progress } from './components/Progress.js';
import { InsuranceAppInfo } from './InsuranceInfo.js';

export class InsuranceSummaryResponse extends InsuranceAppInfo {
    public dataValues: InsuranceAppDataValue[]; // collection of insurance app data values

    public Progress: Progress; // insurance Progress JSON object
}
