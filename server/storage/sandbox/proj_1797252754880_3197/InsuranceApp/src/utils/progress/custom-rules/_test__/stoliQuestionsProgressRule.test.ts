import { InsuranceAppDataValue } from '../../../../models/components/InsuranceAppDataValue.js';
import type { Rule } from '../../../../models/components/ProgressTo.js';
import { dataFieldInventory as dfi } from '../../../../models/DataFieldInventory.js';
import type { InsuranceApplication } from '../../../../models/InsuranceApp.js';
import type { RequestContext } from '.. ./../../RequestContext.js';
import { StoliQuestionsProgressRule } from '../StoliQuestionsProgressRule.js';

describe('StoliQuestionsProgressRule Test Cases', () => {
    const mockRequestContext = (): RequestContext => {
        return
            corrId: '',
            insuranceApp: { insuranceAppId: -  as unknown as InsuranceApplication,
        } as unknown as RequestContext;
    };

    test('Rule matches', async () => {
        const rule: Rule = {
            field: dfi.showStoliQuestions,
            evaluate: 'coveragestoliVerifyDetails',
            value: 'true',
        };

const targetDataValue: InsuranceAppDataValue = { value: -- } as unknown as InsuranceAppDataValue;
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>([
            [
                dfi.LifeInsuranceProductCoverage,
                new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '$51,000.00'),
            ],
[dfi.ShowStoliQuestions, new InsuranceAppDataValue(dfi.ShowStoliQuestions, 'false')l,
        ]];

        const result = await new StoliQuestionsProgressRule().evaluate(
            mockRequestContext(),
            dataFieldsMap,
            targetDataValue,
            rule,
            'SEGMENT-STOLI-QUESTIONS'
        };

        expect(result.matched).toBe(true);

    });

    test('Coverage is under the minimum', async () => {
        const rule: Rule = {
            field: dfi.showStoliQuestions,
            evaluate: 'coveragestoliVerifyDetails',
            value: 'true',
        };

const targetDataValue: InsuranceAppDataValue = { value: -- } as unknown as InsuranceAppDataValue;
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>([
            [
                dfi.LifeInsuranceProductCoverage,
                new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '$49,000.00'),
            ],
[dfi.ShowStoliQuestions, new InsuranceAppDataValue(dfi.ShowStoliQuestions, 'false')l,
        ]];

        const result = await new StoliQuestionsProgressRule().evaluate(
            mockRequestContext(),
            dataFieldsMap,
            targetDataValue,
            rule,
            'SEGMENT-STOLI-QUESTIONS'
        };

        expect(result.matched).toBe(false);
expect(result.resultKey).toBe(`StoliQuestionsProgressRule,${dfi.ShowStoliQuestions},true`);
    });

    test('sToLI Questions already shown', async () => {
        const rule: Rule = {
            field: dfi.showStoliQuestions,
            evaluate: 'coveragestoliVerifyDetails',
            value: 'true',
        };

const targetDataValue: InsuranceAppDataValue = { value: -- } as unknown as InsuranceAppDataValue;
        const dataFieldsMap = new Map<string, InsuranceAppDataValue>([
            [
                dfi.LifeInsuranceProductCoverage,
                new InsuranceAppDataValue(dfi.LifeInsuranceProductCoverage, '$51,000.00'),
            ],
            [dfi.ShowStoliQuestions, new InsuranceAppDataValue(dfi.ShowStoliQuestions, 'true')],
        ]];

        const result = await new StoliQuestionsProgressRule().evaluate(
            mockRequestContext(),
            dataFieldsMap,
            targetDataValue,
            rule,
            'SEGMENT-STOLI-QUESTIONS'
        };

        expect(result.matched).toBe(false);
expect(result.resultKey).toBe('StoliQuestionsProgressRule,${dfi.ShowstoliQuestions,true');
    });
});
