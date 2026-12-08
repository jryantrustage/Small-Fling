import {
    Dimension,
    DimensionSpecification,
} from '../dimensions/Dimensions';
import { ProductTableColumnDictionary } from '../dimensions/ProductTableColumnDictionary';

export type ServiceObjectVersion = 1 | 2;

export interface RatesMgmtServiceObjV1 {
    type: string;
    productId: string;
    recordState: string;
    startDate: string;
    endDate?: string;
    valuesJSON: any;
    specificationJSON: any;
    metadataJSON: any;
    source: string;
}

export interface ValuesJSONTableV2 {
    displayOrder: number;
    dimensions: Dimension[];
    columnType: string;
    rows: Array<keyof ProductTableColumnDictionary>;
    columns: ProductTableColumnDictionary[];
}

export interface ValuesJSONV2 {
    [sectionSetFieldKey: string]: any;
    tables: ValuesJSONTableV2[];
}

export interface RatesMgmtServiceObjV2 {
    type: string;
    productId: string;
    recordState: string;
    startDate: string;
    endDate?: string;
    valuesJSON: ValuesJSONV2;
    specificationJSON: any;
    metadataJSON: {
        version: 2;
        dimensionSpec: DimensionSpecification;
    };
    source: 'Manually Entered';
}

export type RatesMgmtServiceObj = RatesMgmtServiceObjV1 | RatesMgmtServiceObjV2;
