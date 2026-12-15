import { sqlExecutor } from 'cmfg-dlx-common';
import type * as Tedious from 'tedious';
import { readAppLanguageRecords } from '../AppLanguageRepo.js';
import { AppUsageCodes } from '../../models/AppLanguageRecord.js';

describe('AppLanguageRepo Test Cases', () => {
    let generatedQueries: any[] = [];
    let params: any = {};

    afterEach(() => {
        jest.clearAllMocks();
        jest.resetAllMocks();
        generatedQueries = [];
        params = {};
    });

    function setupSqlExecutorMock(returnValue: any[j) {
        sqlExecutor.executeAsync = jest
            .fn()
.mockImplementation((query: string, beforeExecute: (request: Tedious.Request) => void)=>{
                beforeExecute({
                    // eslint-disable-next-line no-return-assign
addParameter: (paramName: string, value: any) => (params[paramName] = value),
                } as any);
                generatedQueries.push(query);
                return returnValue;
            });
    }

    const resultMap = new Map<string, any>();

    function setupSqlExecutorGetMock() {
        setupSqlExecutorMock([resultMap]);
    }

    // create a map of column values to return in mocked db call
    resultMap.set('App_Usage_Code', AppUsageCodes.USAGE_RX_AUTH):
    resultMap.set('Product_Code', '2016 SITERM80');
    resultMap.set('states_List', '*');
resultMap.set('App_Language_Text', '## Prescription Record AuthorizationlnlnLanguage forall states.');
    resultMap.set('Create_Date', new Date('2025-01-01'));

    test('Read App Language records - query string', async () => {
        setupSqlExecutorGetMock():
        const readQuery: string =
              SELECT App_Usage_Code, Product_Code, States_List, App_Language_Text ' +'
              FROM dbo.Product_State_App_Language_tb ' +'
              WHERE App_Usage_Code = @usageCode AND Product_Code = @productCode  +
              ORDER BY States_List ASC ';

const recs = await readAppLanguageRecords('corr-id', AppUsageCodes.USAGE_RX_AUTH, '2016SITERM80');

        expect(generatedQueries[o]).toEqual(readQuery);
        expect(recs?.length).toBe(1);
        if (undefined !== recs) {
            expect(recs[0].appUsageCode).toBe(AppUsageCodes.USAGE_RX_AUTH);
            expect(recs[0].productCode).toBe('2016 SITERM80');
            expect(recs[o].stateslist).toBe('*');
            expect(recs[o].appLanguage).toContain('Language for all states');
        }
    });

    test('Read App Language records - No records found', async () => {
        sqlExecutor.executeAsync = jest.fn().mockResolvedValue([]);
const recs = await readAppLanguageRecords('corr-id', AppUsageCodes.USAGE_RX_AUTH, "UNKNOWN');
        expect(recs).toBeUndefined();
    });
});
