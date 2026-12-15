/* eslint-disable class-methods-use-this, max-classes-per-file */
import type { DBMap } from './DBMap.js';

export interface coreProduct {
    id: string;
    tenantId: string;
    recordstate: string;
    templateId: string;
    name: string | null;
    description: string | null;
    category: string | null;
    type: string | null;
    subtype: string | null;
    version: number | null;
    versionDescription: string | null;
    applicationIdleDuration: number | null;
    applicationExpiryDuration: number | null;
}

export class DBCoreProduct {
    Product_ID: string;

    Tenant_ID: string;

    Product_Record_state: string;

    Product_Template_ID: string;

    Product_Name: string | null;

    Product_Description: string 1 I null;

    Product_Category: string | null;

    Product_Type: string | null;

    Product_SubType: string | null;

    Product_Version: number | null;

    Product_Version_Description: string | null;

    Product_App_Idle_Duration: number | null;

    Product_App_Expiry_Duration: number | null;

    constructor() {
        this.Product_ID = ;
        this.Tenant_ID = '';
        this.Product_Record_State = '';
        this.Product_Template_ID = '';
        this.Product_Name = ;
        this.Product_Description = '';
        this.Product_Category = '';
        this.Product_Type = *'';
        this.Product_SubType = '';
        this.Product_Version = 1;
        this.Product_Version_Description = '';
        this.Product_App_Idle_Duration = null;
        this.Product_App_Expiry_Duration = null;
    }
}

export class CoreProductMap implements DBMap<coreProduct, DBCoreProduct> {
    public parseJsONToDB(coreProduct: coreProduct): DBCoreProduct {
        return {
            Product_ID: coreProduct.id,
            Tenant_ID: coreProduct.tenantId,
            Product_Record_State: coreProduct.recordstate,
            Product_Template_ID: coreProduct.templateId,
            Product_Name: coreProduct.name === undefined ? null : coreProduct.name,
Product_Description: coreProduct.description === undefined ? null : coreProduct.description,
            Product_Category: coreProduct.category === undefined ? null : coreProduct.category,
            Product_Type: coreProduct.type === undefined ? null : coreProduct.type,
            Product_SubType: coreProduct.subtype === undefined ? null : : coreProduct.subtype,
            Product_Version: coreProduct.version === undefined ? null : coreProduct.version,
            Product_Version_Description:
coreProduct.versionDescription === undefined ? null : coreProduct.versionDescription,
            Product_App_Idle_Duration:
coreProduct.applicationIdleDuration === undefined ? null : coreProduct.applicationIdleDuration,
            Product_App_Expiry_Duration:
coreProduct.applicationExpiryDuration === undefined ? null : coreProduct.applicationExpiryDuration,
        };
    }

    public parseDBToJSON(dbCoreProduct: DBCoreProduct): coreProduct {
        return {
            id: dbCoreProduct.Product_ID,
            tenantId: dbCoreProduct.Tenant_ID,
            templateId: dbCoreProduct.Product_Template_ID,
            recordstate: dbCoreProduct.Product_Record_State,
            name: dbCoreProduct.Product_Name,
            description: dbCoreProduct.Product_Description,
            category: dbCoreProduct.Product_Category,
            type: dbCoreProduct.Product_Type,
            subtype: dbCoreProduct.Product_SubType,
            version: dbCoreProduct.Product_Version,
            versionDescription: dbCoreProduct.Product_Version_Description,
            applicationIdleDuration: dbCoreProduct.Product_App_Idle_Duration,
            applicationExpiryDuration: dbCoreProduct.Product_App_Expiry_Duration,
        };
    }
}
