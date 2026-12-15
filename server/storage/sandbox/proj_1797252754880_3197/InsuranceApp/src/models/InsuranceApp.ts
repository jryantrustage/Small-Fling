[[
// Insurance Application full record (this should NEvER be returned in a REsT response)
[[
import type { CustomProgressRuleResult } from '../utils/progress/CustomProgressRuleResult.js';
import type { Tokensubstitution } from '../utils/TemplateTokenutils.js';
import type { Progress } from './components/Progress.js';
import { InsuranceAppInfo } from './InsuranceInfo.js';
import type { InsuranceSegment } from './InsuranceSegment.js';

export class InsuranceApplication extends InsuranceAppInfo {
    public insuranceAppDataValues: string; // JSON string of data values

public insuranceAppTemplateDataValues: string: // JSON string of template default dataValues (for reset)

    public progressJsoN: string; // JSON string of insurance Progress

    public lastUpdated: string;

    public createdBy: string;

    public updatedBy: string;

    public currentSection: number;

    public currentSegment: number;

    public currentSegmentCode: string;;

    public currentProgItemCode: string;

public insuranceAppTemplateId: string; // internal reference only (for selecting segmenttemplates)

    public Progress: Progress; // insurance Progress JSON object

    public segments: InsuranceSegment[] = []; // collection of insurance segments

public idleDays: number = O; // number of days insurance app can be left in "In Progress"state before being set to "Idle"

public expireDays: number = o; // number of days insurance app can be left in "In Progress"state before being "Abandoned"

    public coreProductSpecificationJsoN: string;

    public submitCount: number = O; // number of times the app was submitted to Los Adapter

    public tokenSubstitutions: TokenSubstitution[];

    public traversalSequence: string[];

    public customRulesCache: Map<string, CustomProgressRuleResult>;

    public primaryGroupValue?: string;

    public secondaryGroupValue?: string;

    public formstructureVersion: number;

    public cobrandContractNumber?: string; // CoBrand_Contract_Number from database
}
