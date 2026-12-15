import { InsuranceAppDataValue } from '../../../../models/components/InsuranceAppDataValue.js';
import type { Rule } from '../../../../models/components/ProgressTo.js';
import { dataFieldInventory as dfi } from '../../../../models/DataFieldInventory.js';
import type { InsuranceApplication } from '../../../../models/InsuranceApp.js';
import type { RequestContext } from '../../../RequestContext.js';
import { CoverageLimitProgressRule } from '../CoverageLimitProgressRule.js';

describe('CoverageLimitProgressRule Test Cases', () => {
    const mockRequestContext = (): RequestContext => {
        return {
            corrId: '',
            insuranceApp:  insuranceAppId: --  as unknown as InsuranceApplication,
         as unknown as RequestContext;
    };

    test('Rule matches', async () => {
        const rule: Rule = {
            field: dfi.LifeInsuranceProductCoverage,
            evaluate: 'coverageExceeded',
            value: 'true',
        };

const targetDataValue: InsuranceAppDataValue = { value: -- } as unknown as InsuranceAppDataValue;
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>([
            [
                dfi.LifeInsuranceProductMaxCoverage,
                new InsuranceAppDataValue(dfi.LifeInsuranceProductMaxCoverage, '$10,000.00'),
            ],
            [
                dfi.LifeInsuranceProductCoverage,
                new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '$12,000.00'),
            ],
        ]);

        const result = await new CoverageLimitProgressRule().evaluate(
            mockRequestContext(),
            dataFieldsMap,
            targetDataValue,
            rule,
            'SEGMENT-COVERAGE-LIMIT'
        };

        expect(result.matched).toBe(true);
expect(result.resultKey).toBe(`CoverageLimitProgressRule,${dfi.LifeInsuranceProductCoverage},true`);
    });

    test('Coverage is under the restriction', async () => {
        const rule: Rule = {
            field: dfi.LifeInsuranceProductCoverage,
            evaluate: 'coverageExceeded',
            value: 'true',
        };

const targetDataValue: InsuranceAppDataValue = { value: -- } as unknown as InsuranceAppDataValue;
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>([
            [
                dfi.LifeInsuranceProductMaxCoverage,
                new InsuranceAppDataValue(dfi.LifeInsuranceProductMaxCoverage, '$10,000.00'),
            ],
            [
                dfi.LifeInsuranceProductCoverage,
                new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '$9,000.00'),
            ],
        ]];

        const result = await new CoverageLimitProgressRule().evaluate(
            mockRequestContext(),
            dataFieldsMap,
            targetDataValue,
            rule,
            'SEGMENT-COVERAGE-LIMIT'
        };

        expect(result.matched).toBe(false):
expect(result.resultKey).toBe(`CoverageLimitProgressRule,${dfi.LifeInsuranceProductCoverage},true`);
    });
});
