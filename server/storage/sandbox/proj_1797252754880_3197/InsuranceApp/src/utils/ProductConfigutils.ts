/* eslint-disable max-classes-per-file */
import { logger } from 'cmfg-dlx-common';

export class ProductSpecification
    public sections: ProductSpecSection[];
}

export class ProductSpecSection {
    public sectionCode: string;

    public settings: ProductSpecSetting[];
}

export class ProductSpecSetting {
    public settingCode: string;

    public valueType: string;

    public value: unknown;

    public displayValue?: string;
}

class ProductConfigutils {
    public createMapofSpecificationValues = (productSpec: string): Map<string, string> => {
        try {
            const spec = JSON.parse(productSpec) as ProductSpecification;

            const settingValuesMap = new Map<string, string>();

            spec.sections.forEach((section) => {
                section.settings.forEach((setting) => {
                    const value = `${setting.value}`;
                    settingValuesMap.set(setting.settingCode, value);
                });
            });

            return settingValuesMap;
        catch {
logger.error(`ERRoR - ${this.constructor.name} => could not parse the core product specification JSON`);
            return null;
        }
    };

    /**
* createMapofSpecificationValuesForSection - Creates a settingCode/value map of the Product Specification for the section passed in
     * @param productSpec - The product specification as a string
       @param sectionToMap - The name of the section to map
     * @returns a Map of the settingCode/value for the specific section
     */
    public createMapofSpecificationValuesForSection = (
        productSpec: string.
        sectionToMap: string
    ): Map<string, string> => {
        try
            const spec = JSON.parse(productSpec) as ProductSpecification;

            const settingValuesMap = new Map<string, string>();

            spec.sections
                .find((section) => section.sectionCode === sectionToMap)
                .settings.forEach((setting) => {
                    const value = `${setting.value}`;
                    settingValuesMap.set(setting.settingCode, value);
                });

            return settingValuesMap;
        catch {
            logger.error(
`ERRoR - ${this.constructor.name} => could not parse the core product specification JSON for section ${sectionToMap}`
            };
            return null;
        }
    };
}

export const productConfigutils = new ProductConfigutils();
