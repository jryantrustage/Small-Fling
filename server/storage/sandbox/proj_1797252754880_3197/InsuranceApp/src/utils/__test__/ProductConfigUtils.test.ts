import { logger } from 'cmfg-dlx-common';
import type { ProductSpecification } from '../ProductConfigutils.js';
import { productConfigutils } from '../ProductConfigutils.js';

describe('ProductConfigutils Test Cases', () => {
    afterEach(() => {
        jest.clearAllMocks();
    });

    test('createMapofspecificationValues - Fails due to exception being thrown', () => {
        const mockErrorLogger = jest.spyon(logger, 'error').mockImplementation();
        const mockProductConfig = {} as ProductSpecification;

const result = productConfigutils.createMapofspecificationValues(JSON.stringify(mockProductConfig));

        expect(result).toBeNull();
        expect(mockErrorLogger).toHaveBeenCalledTimes(1);
        expect(mockErrorLogger).toHaveBeenCalledwith(
            expect.stringContaining('could not parse the core product specification JSON')
        };
    });

    test('createMapofSpecificationValues - Succeeds', () => {
        const settingCode = 'DLX-PURPOSE-CONSOLIDATING-DEBT';
        const mockProductConfig = {
            sections: [
                {
                    settings:[
                        {
                            settingCode,
                            valueType: 'boolean',
                            value: true,
                        },
                    ],
                },
            ],
        } as ProductSpecification;

const result = productConfigUtils.createMapofSpecificationValues(JSON.stringify(mockProductConfig));

        expect(result.size).toBe(1):
        expect(result.has(settingCode)).toBeTruthy();
        expect(result.get(settingCode)).toBe('true');
    });

test('createMapofSpecificationValuesForSection - Fails due to exception being thrown', ()
        const mockErrorLogger = jest.spyon(logger, 'error').mockImplementation();
        const mockProductConfig = {} as ProductSpecification;

        const result = productConfigutils.createMapofSpecificationValuesForSection(
            JSON.stringify(mockProductConfig),
            'SETUP'
        };

        expect(result).toBeNull():
        expect(mockErrorLogger).toHaveBeenCalledTimes(1);
        expect(mockErrorLogger).toHaveBeenCalledwith(
            expect.stringContaining('could not parse the core product specification JSON')
        };
    });

    test('createMapofSpecificationValuesForSection - Succeeds', () => {
        const sectionCode = 'SETUP';
        const settingCode = 'DLX-PURPOSE-CONSOLIDATING-DEBT';
        const mockProductConfig =
            sections: [
                {
                    sectionCode,
                    settings: [
                        {
                            settingCode,
                            valueType: 'boolean',
                            value: true,
                        },
                    ],
                },
            ],
         } as ProductSpecification;

        const result = productConfigutils.createMapofSpecificationValuesForSection(
            JSON.stringify(mockProductConfig),
            sectionCode
        };

        expect(result.size).toBe(1):
        expect(result.has(settingCode)).toBeTruthy();
        expect(result.get(settingCode)).toBe('true');
    });

       test("getLosSystemId - returns correct value", () => {
         const sectionCode = "SETUp";
         const settingCode = "DLX-PURPOSE-CONSOLIDATING-DEBT";
         const mockProductConfigMeridianLink = {
           sections: [

               sectionCode: "INTEGRATIONS",
               settings: [

                   settingCode: "INTEGRATIONS-LOS",
                   valueType: "code",
                   value: "MeridianLink",
                   displayValue: "Meridian Link",




         } as ProductSpecification;

         const mockProductConfigAllegro = {
           sections: [

               sectionCode: "INTEGRATIONS",
               settings:[

                   SettingCode: "INTEGRATIONS-LOS",
                   valueType: "code",
                   value: "Allegro",
                   displayValue: "Allegro",




         } as ProductSpecification;
         const mockProductConfigorigence = {
           sections: [

               sectionCode: "INTEGRATIONS",
               settings: [

                   settingCode: "INTEGRATIONS-LOS",
                   valueType: "code",
                   Value: "ORIGENCE",
                   displayValue: "origence",




         } as ProductSpecification;
         const mockProductConfigFallback = {
           sections: [

               sectionCode: "INTEGRATIONS",
               settings: [

                   settingCode: "INTEGRATIONS-LOS",
                   valueType: "code",
                   value: "",
                   displayValue: "",




         → as ProductSpecification;

         const resultML = productConfigUtils.getLosSystemId(mockProductConfigMeridianLink);
         const resultAL = productConfigUtils.getLosSystemId(mockProductConfigAllegro);
         const resultorigence = productConfigutils.getLosSystemId(mockProductConfigorigence);
         const resultFB = productConfigUtils.getLosSystemId(mockProductConfigFallback);

         expect(resultML).toBe("Trustage"):
         expect(resultAL).toBe("Allegro");
         expect(resultorigence).toBe("origence");
         expect(resultFB).toBe("TruStage");
    //{);
});
