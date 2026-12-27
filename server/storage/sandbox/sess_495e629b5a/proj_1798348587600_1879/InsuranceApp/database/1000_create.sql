--
-- Create the system tables for the Insurance Applications Database
--
USE ficus_insurance_apps;
GO


-----------------------------------------------------------------------------------
-- Create table for storing Product & State specific application language, by usage/intent
--
-- This table is used to maintain different application text displayed to the user within an application,
-- based on what the use of the language is for, and the Product & State for the specific application.
-- Typically, for each Usage and Product Code, there would be a default record used for all states unless an override record exits.
-- The default records simply contain *** for the States_List column.
-- If a few states use language/text different from the default, then a record for the language used by those states would be created and
-- the States_List column would contain a comma separated list of the uppercase state abbreviations to use that language for (e.g 'CA,CT,DC,DE,ND,SD,VT')
-----------------------------------------------------------------------------------

IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='Product_State_App_Language_tb' and xtype='U')
  CREATE TABLE dbo.Product_State_App_Language_tb (
    App_Usage_Code                      NVARCHAR(100)     NOT NULL, -- Usage of the application language ['RX-AUTHORIZATION']
    Product_Code                        NVARCHAR(100)     NOT NULL, -- Life Systems product codethe application language is for
    States_List                         NVARCHAR(200)     NOT NULL, -- List of comma separated State Abbreviations this language is for, or **' if default used for all states unless a specific override is provided
    App_Language_Text                   NVARCHAR(MAX)     NOT NULL, -- Application Language (this text may include markdown & html)

    Create_Date                         DATETIME2(3)      NOT NULL CONSTRAINT DF_Product_State_App_Language_Create_Date DEFAULT SYSUTCDATETIME(),
    Last_Updated_Date                   DATETIME2(3)      NOT NULL CONSTRAINT DF_Product_State_App_Language_Last_Updated_Date DEFAULT SYSUTCDATETIME(),
    Created_By                          NVARCHAR(50),     -- defaults to NULL
    Updated_By                          NVARCHAR(50),     -- defaults to NULL

    CONSTRAINT PK_Product_State_App_Language PRIMARY KEY NONCLUSTERED (App_Usage_Code, Product_Code, States_List) -- unique by usage, product, and state
  );
