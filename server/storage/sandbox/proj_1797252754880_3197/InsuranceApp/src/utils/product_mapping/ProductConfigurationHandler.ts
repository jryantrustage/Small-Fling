import type { InsuranceAppDataValue } from '../../models/components/InsuranceAppDataValue.js';
import type { RequestContext } from '../RequestContext.js';

export interface ProductConfigurationHandler
    associatedKeys?: string[];
    associatedFormCategories?: Set<string>;
    applyCustomizations:(
        requestContext: RequestContext,
        productConfigSettings: Map<string, string>,
        dataValues: Map<string, InsuranceAppDataValue>
    ) => Promise<void>;
}
