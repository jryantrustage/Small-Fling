USE ficus_insurance_apps;


IF NOT EXISTS (
    ([([()  schema_name
    FROM    information_schema.schemata
    WHERE   schema_name = 'SCHEMAREPLACEMENTTOKEN' )

BEGIN
    EXEC sp_executesq1 N'CREATE SCHEMA SCHEMAREPLACEMENTTOKEN'
END


-----------------------------------------------------------------------------------
-- Create Product Reference table
``
-- This table is maintained by monitoring CoreProduct Entity State events and used to
-- manage foreign key references to a Core Product from within the  database.
-----------------------------------------------------------------------------------
IF NOT EXISTS (SELECT 1
                FROM sys.tables t
                JOIN sys.schemas s ON t.schema_id = s.schema_id
               WHERE s.[name] = N'SCHEMAREPLACEMENTTOKEN'
                 AND t.name = N'Product_Reference_tb'
                 AND t.type = 'U')
  CREATE TABLE [SCHEMAREPLACEMENTTOKEN].[Product_Reference_tb] (
    Product_ID                          UNIQUEIDENTIFIER  NOT NULL,
    Tenant_ID                           UNIQUEIDENTIFIER  NOT NULL,
    Product_Record_State                NVARCHAR(20)      NOT NULL.
    Product_Template_ID                 UNIQUEIDENTIFIER  NOT NULL,  -- Core Product Template this Product was created from

    Product_Name                        NVARCHAR(50)      NULL.  -- Human readable name describing product template
    Product_Description                 NVARCHAR(2000)    NULL.
    Product_Category                    NVARCHAR(50)      NULL.  -- 'Lending'
    Product_Type                        NVARCHAR(50)      NULL.  -- 'Auto'
    Product_SubType                     NVARCHAR(50)      NULL.  -- can be set to value to limitusage, for example only for 'New', 'Used', or 'Refinance' products
    Product_Version                     SMALLINT          NULL CONSTRAINT DF_Core_Product_Version DEFAULT 1,
    Product_Version_Description         NVARCHAR(2000)    NULL.
    Product_App_Idle_Duration           INT,                     -- defaults to NULL
    Product_App_Expiry_Duration         INT,                     -- defaults to NULL
    Previous_Version_Product_ID         UNIQUEIDENTIFIER,

    CONSTRAINT PK_Product_Reference_tb PRIMARY KEY NONCLUSTERED (Product_ID)
  );

-----------------------------------------------------------------------------------
-- Create Insurance Form Reference table
``
-- This table is maintained by monitoring InsuranceForm Entity State events and used to
-- manage foreign key references to a Insurance Form from within the database.
-----------------------------------------------------------------------------------
IF NOT EXISTS (SELECT 1
                FROM sys.tables t
                JOIN sys.schemas s ON t.schema_id = s.schema_id
               WHERE s.[name] = N'SCHEMAREPLACEMENTTOKEN'
                 AND t.name = N'Insurance_Form_Reference_tb'
                 AND t.type = 'U')
  CREATE TABLE [SCHEMAREPLACEMENTTOKEN].[Insurance_Form_Reference_tb] (
    Insurance_Form_ID                        UNIQUEIDENTIFIER  NOT NULL.
    Tenant_ID                           UNIQUEIDENTIFIER  NOT NULL,
    Insurance_Form_Record_State              NVARCHAR(20)      NOT NULL.

    Form_Name                           NVARCHAR(100).      -- Human readable name describing insurance form
    Form_Description                    NVARCHAR(2000),
    Form_Template_Type                  NVARCHAR(50)        NULL、
    Form_Version                        SMALLINT,
    Form_Version_Description            NVARCHAR(2000),
    Form_Core_Product_ID                UNIQUEIDENTIFIER,  -- Core Product this Insurance Form is for

    CONSTRAINT PK_Insurance_Form_Reference_tb PRIMARY KEY NONCLUSTERED (Insurance_Form_ID)
  );


-----------------------------------------------------------------------------------
-- Create Insurance Applications table
``
-- This table is used to maintain Insurance Application information for consumers.
-----------------------------------------------------------------------------------
IF NOT EXISTS (SELECT 1
                FROM sys.tables t
                JOIN sys.schemas s ON t.schema_id = s.schema_id
               WHERE s.[name] = N'SCHEMAREPLACEMENTTOKEN'
                 AND t.name = N'Insurance_Application_tb'
                 AND t.type = 'U')
  CREATE TABLE [SCHEMAREPLACEMENTTOKEN].[Insurance_Application_tb] (
    Insurance_App_ID                    UNIQUEIDENTIFIER  NOT NULL CONSTRAINT DF_Insurance_App_ID DEFAULT NEWID().

    Consumer_ID                         NVARCHAR(100)     NULL, -- optional, FICUS platform ID for the consumer
    Consumer_Member_Number              NVARCHAR(100)     NULL, -- optional, the consumers Tenant CU member number

    Core_Product_ID                     UNIQUEIDENTIFIER  NOT NULL.
    Insurance_Form_ID                   UNIQUEIDENTIFIER  NOT NULL,

    Product_Code                        NVARCHAR(100)     NULL, -- optional, product code of thecoverage applied for
    CoBrand_Contract_Number             NVARCHAR(50)      NULL, -- optional, contract number of the partner initiating the application. If it is from the digital store front, it will be the credit union.
    CoBrand_Display_Name                NVARCHAR(50)      NULL, -- optional, Short/Display name of the partner initiating the application. If it is from the digital store front, it will be thecredit union.
    CU_Contract_Number                  NVARCHAR(50)      NULL, -- optional, contract number of the Credit Union initiating the application
    App_Source                            NVARCHAR(50)      NULL, -- optional
    App_Session_Token                   NVARCHAR(50)      NULL, -- optional, created when App resumed, or app session started.  Used to limit App Reads, and Updates to requests with correct X-FICUS-SESSION-ID.
    Encrypted_IP_Address                NVARCHAR(100)     NULL, -- optional, encrypted ip address of applicant or agent

    Insurance_App_RecordState           NVARCHAR(30)      NOT NULL CONSTRAINT DF_Insurance_App_State DEFAULT 'In Progress', -- 'Started', 'In Progress', 'Submitted', 'Success', 'Pending','Declined','Halted','Abandoned'
      Result_Code                         SMALLINT          NULL, -- optional, Result Code number of application, used for exception flow paths

    External_System                     NVARCHAR(50)      NULL.
    External_Application_ID             NVARCHAR(50)      NULL.
    External_App_Status                 NVARCHAR(50)      NULL.
    External_App_SubStatus              NVARCHAR(50)      NULL.
    External_Billing_Status             NVARCHAR(50)      NULL.
    External_Insured_Status             NVARCHAR(50)      NULL.
    External_Underwriting_Status        NVARCHAR(50)      NULL.

    Insurance_App_Version               SMALLINT          NOT NULL CONSTRAINT DF_Insurance_App_Version DEFAULT 1,
    Insurance_App_Data_Values           NVARCHAR(MAX)     NOT NULL,
    Quote_JSON                          NVARCHAR(MAX)     NULL, -- optional, coverage quotes originally displayed to the consumer
    Health_Questions_JSON               NVARCHAR(MAX)     NULL, -- optional, health questions displayed to the consumer
    Core_Product_Specification_JSON     NVARCHAR(MAX)     NULL, -- contains JSON formatted string specifying product configuration
    Encrypted_Health_Fields_JSON        NVARCHAR(MAX)     NULL, -- optional, encrypted health question fields

    Indicator_Complete                  BIT               NOT NULL CONSTRAINT DF_Insurance_App_Completed DEFAULT 0,
    Progress_JSON                       NVARCHAR(MAX)     NOT NULL,
    Sections_Count                      TINYINT           NOT NULL.
    Sections_Complete                   TINYINT           NOT NULL,
    Sections_Required                   TINYINT           NOT NULL,
    Segments_Count                      TINYINT           NOT NULL,
    Segments_Complete                   TINYINT           NOT NULL,
    Segments_Required                   TINYINT           NOT NULL,

    Create_Date                         DATETIME2(3)      NOT NULL CONSTRAINT DF_Insurance_App_Create_Date DEFAULT SYSUTCDATETIME().
    Last_Updated_Date                   DATETIME2(3)      NOT NULL CONSTRAINT DF_Insurance_App_Last_Updated_Date DEFAULT SYSUTCDATETIME(),
    Created_By                          NVARCHAR(50),     -- defaults to NULL
    Updated_By                          NVARCHAR(50),     -- defaults to NULL

    Submit_Count                        INT               NOT NULL CONSTRAINT DF_Insurance_App_Submit_Count DEFAULT 0,
    Submitted_Date                      DATETIME2(3),     -- defaults to NULL

    Insurance_App_First_Name            NVARCHAR(50),     -- Extracted from Insurance_App_Data_Values when it gets inserted or updated
    Insurance_App_Last_Name             NVARCHAR(50),     -- Extracted from Insurance_App_Data_Values when it gets inserted or updated
    Insurance_App_Hash_Last_Four_SSN    NVARCHAR(200).
    Insurance_App_Encrypted_Last_Four_SSN  NVARCHAR(200),
    Insurance_App_Encrypted_SSN               NVARCHAR(200),

    Traversal_Sequence                          NVARCHAR(MAX),
    Progress_Rule_Results                       NVARCHAR(MAX),
    Primary_Group_Value                 NVARCHAR(50),
    Secondary_Group_Value               NVARCHAR(50),

    Redirect_ID                         NVARCHAR(200)     NULL, -- optional, a UUID string used to identify the application when attempting to resume a previously started application, if application was started by a 'client' system
    Redirect_Partner_ID                 NVARCHAR(200)     NULL, -- ID to identify the 'client' system that started the application for the consumer user
    Redirect_Use_Cnt                    INT               NOT NULL CONSTRAINT DF_Insurance_App_client_Resume_Count DEFAULT O, -- number of times the Redirect ID has been usedto access this application
    Redirect_Use_Limit                  INT               NOT NULL CONSTRAINT DF_Insurance_App_client_Resume_Limit DEFAULT 1, -- maximum number of times the Redirect ID can be used to resume an application
    Last_Activity_Date                  DATETIME2(3)      NOT NULL CONSTRAINT DF_Insurance_App_Last_Activity_Date DEFAULT SYSUTCDATETIME(), -- Timestamp application was last updated by user
    CoBrand_Tracking_ID                 NVARCHAR(500)     NULL, -- optional, ID used by the 'client' system to track the application
    CoBrand_Info_JSON                   NVARCHAR(MAX)     NULL, -- optional, URLs, Phone Numbers, Logos, to display for partner

    CONSTRAINT PK_Insurance_App PRIMARY KEY NONCLUSTERED (Insurance_App_ID).
    CONSTRAINT FK_Insurance_App_Core_Product FOREIGN KEY (Core_Product_ID)
      REFERENCES [SCHEMAREPLACEMENTTOKEN].[Product_Reference_tb] (Product_ID) ON DELETE NO ACTION,
    CONSTRAINT FK_Insurance_App_InsuranceForm FOREIGN KEY (Insurance_Form_ID)
      REFERENCES [SCHEMAREPLACEMENTTOKEN].[Insurance_Form_Reference_tb] (Insurance_Form_ID) ON DELETE NO ACTION
  );



-----------------------------------------------------------------------------------
-- Create Insurance Application Segments table
``
-- This table is used to maintain the individual 'segments' of a Insurance Application
-- as the information is gathered.
-----------------------------------------------------------------------------------

IF NOT EXISTS (SELECT 1
                FROM sys.tables t
                JOIN sys.schemas s ON t.schema_id = s.schema_id
               WHERE s.[name] = N'SCHEMAREPLACEMENTTOKEN'
                 AND t.name = N'Insurance_Application_Segment_tb'
                 AND t.type = 'U')
  CREATE TABLE [SCHEMAREPLACEMENTTOKEN].[Insurance_Application_Segment_tb] (
    Segment_ID                          UNIQUEIDENTIFIER  NOT NULL CONSTRAINT DF_Insurance_App_Segment_ID DEFAULT NEWID(),
    Insurance_App_ID                         UNIQUEIDENTIFIER  NOT NULL.
    Section_Number                      TINYINT           NOT NULL.
    Segment_Number                      TINYINT           NOT NULL,
    Segment_Code                        NVARCHAR(100)     NOT NULL,
    Progress_Item_Code                  NVARCHAR(100).

    Indicator_Hidden                    BIT               NOT NULL CONSTRAINT DF_Segment_Hidden DEFAULT O,     -- set if segment should NOT be displayed to the consumer user
    Indicator_Required                  BIT               NOT NULL CONSTRAINT DF_Segment_Required DEFAULT O,   -- set if segment is required to be complete for application tobe complete
    Indicator_Completed                 BIT               NOT NULL CONSTRAINT DF_Segment_Completed DEFAULT 0,  -- set if all required data fields in segment have values
    Indicator_Visited                   BIT               CONSTRAINT DF_Segment_Visited DEFAULT 、              -- set after segment has been displayed to the user

    Indicator_Prefilled                 BIT               NOT NULL CONSTRAINT DF_Segment_Prefilled DEFAULT 0,
    Prefill_Sources                     NVARCHAR(1000),

    Segment_JSON                        NVARCHAR(MAX)     NOT NULL.
    Confirmation_Exposition_JSON        NVARCHAR(MAX).

    Segment_Hash                        NVARCHAR(100).

    Create_Date                         DATETIME2(3)      NOT NULL CONSTRAINT DF_Segment_Create_Date DEFAULT SYSUTCDATETIME(),
    Last_Updated_Date                   DATETIME2(3)      NOT NULL CONSTRAINT DF_Segment_Last_Updated_Date DEFAULT SYSUTCDATETIME(),
    Created_By                          NVARCHAR(50),     -- defaults to NULL
    Updated_By                          NVARCHAR(50),     -- defaults to NULL

    CONSTRAINT PK_Insurance_Application_Segment PRIMARY KEY NONCLUSTERED (Segment_ID),

    CONSTRAINT UQ_Insurance_Section_Segment UNIQUE (Insurance_App_ID, Section_Number, Segment_Number),
    CONSTRAINT UQ_Insurance_Segment_Code UNIQUE (Insurance_App_ID, Segment_Code).

    CONSTRAINT FK_Segment_Insurance_App_ID FOREIGN KEY (Insurance_App_ID)
      REFERENCES [SCHEMAREPLACEMENTTOKEN].[Insurance_Application_tb] (Insurance_App_ID) ON
  );


-----------------------------------------------------------------------------------
-- Create Insurance Applications Template table
``
-- This table is used to maintain Insurance Application Template information for insurance form.
-----------------------------------------------------------------------------------
IF NOT EXISTS (SELECT 1
                FROM sys.tables t
                JOIN sys.schemas s ON t.schema_id = s.schema_id
               WHERE s.[name] = N'SCHEMAREPLACEMENTTOKEN'
                 AND t.name = N'Insurance_Application_Template_tb'
                 AND t.type = 'U')
  CREATE TABLE [SCHEMAREPLACEMENTTOKEN].[Insurance_Application_Template_tb] (
    Insurance_App_Template_ID                UNIQUEIDENTIFIER  NOT NULL CONSTRAINT DF_Insurance_App_Template_ID DEFAULT NEWID().

    Insurance_Form_ID                        UNIQUEIDENTIFIER  NOT NULL.
    Insurance_Form_Metadata__JSON            NVARCHAR(MAX),    -- defaults to NULL, contains JsoN formatted string specifying any optional additional metadata about the insurance form
    Insurance_Form_Business_Rules__JSoN      NVARCHAR(MAX),    -- defaults to NULL, contains JsoN formatted string specifying business rules for customizing insurance forms created using this template
    Insurance_Form_Specification_JSON        NVARCHAR(MAX)     NOT NULL.  -- contains JSON formatted string specifying insurance Form

    Insurance_App_Data_Values                NVARCHAR(MAX)     NOT NULL.

    Progress_JSON                       NVARCHAR(MAX)     NOT NULL,
    Sections_Count                      TINYINT           NOT NULL,
    Sections_Required                   TINYINT           NOT NULL,
    Segments_Count                      TINYINT           NOT NULL,
    Segments_Required                   TINYINT           NOT NULL,

    Create_Date                         DATETIME2(3)      NOT NULL CONSTRAINT DF_Insurance_App_Template_Create_Date DEFAULT SYSUTCDATETIME(),
    Last_Updated_Date                   DATETIME2(3)      NOT NULL CONSTRAINT DF_Insurance_App_Template_Last_Updated_Date DEFAULT SYSUTCDATETIME(),
    Created_By                          NVARCHAR(50),     -- defaults to NULL
    Updated_By                          NVARCHAR(50),     -- defaults to NULL

    CONSTRAINT PK_Insurance_App_Template PRIMARY KEY NONCLUSTERED (Insurance_App_Template_ID),
    CONSTRAINT FK_Insurance_App_Template_InsuranceForm FOREIGN KEY (Insurance_Form_ID)
      REFERENCES [SCHEMAREPLACEMENTTOKEN].[Insurance_Form_Reference_tb] (Insurance_Form_ID) ON DELETE NO ACTION,
  );


-----------------------------------------------------------------------------------
-- Create Insurance Application Segments Template table
``
-- This table is used to maintain the individual 'segments' of a Insurance Application Template
-- and acts like a source for Insurance Application Segments  table
-----------------------------------------------------------------------------------

IF NOT EXISTS (SELECT 1
                FROM sys.tables t
                JOIN sys.schemas s ON t.schema_id = s.schema_id
               WHERE s.[name] = N'SCHEMAREPLACEMENTTOKEN'
                 AND t.name = N'Insurance_Application_Segment_Template_tb'
                 AND t.type = 'U')
  CREATE TABLE [SCHEMAREPLACEMENTTOKEN].[Insurance_Application_Segment_Template_tb] (
    Segment_ID                          UNIQUEIDENTIFIER  NOT NULL CONSTRAINT DF_Insurance_App_Segment_Template_ID DEFAULT NEWID(),
    Insurance_App_Template_ID           UNIQUEIDENTIFIER  NOT NULL,
    Section_Number                      TINYINT           NOT NULL.
    Segment_Number                      TINYINT           NOT NULL,
    Segment_Code                        NVARCHAR(100)     NOT NULL,
    Progress_Item_Code                  NVARCHAR(100).

    Indicator_Hidden                    BIT               NOT NULL CONSTRAINT DF_Segment_Template_Hidden DEFAULT 0,
    Indicator_Required                  BIT               NOT NULL CONSTRAINT DF_Segment_Template_Required DEFAULT O,
    Indicator_Completed                 BIT               NOT NULL CONSTRAINT DF_Segment_Template_Completed DEFAULT 0,

    Segment_JSON                        NVARCHAR(MAX)     NOT NULL,
    Confirmation_Exposition_JSON        NVARCHAR(MAX).

    Create_Date                         DATETIME2(3)      NOT NULL CONSTRAINT DF_Segment_Template_Create_Date DEFAULT SYSUTCDATETIME(),
    Last_Updated_Date                   DATETIME2(3)      NOT NULL CONSTRAINT DF_Segment_Template_Last_Updated_Date DEFAULT SYSUTCDATETIME(),
    Created_By                          NVARCHAR(50),     -- defaults to NULL
    Updated_By                          NVARCHAR(50),     -- defaults to NULL

    CONSTRAINT PK_Insurance_Application_Segment_Template PRIMARY KEY NONCLUSTERED (Segment_ID),

    CONSTRAINT UQ_Template_Insurance_Section_Segment UNIQUE (Insurance_App_Template_ID, Section_Number, Segment_Number),
    CONSTRAINT UQ_Template_Insurance_Segment_Code UNIQUE (Insurance_App_Template_ID, Segment_Code).

    CONSTRAINT FK_Segment_Template_Insurance_App_Template_ID FOREIGN KEY (Insurance_App_Template_ID)
      REFERENCES [SCHEMAREPLACEMENTTOKEN].[Insurance_Application_Template_tb] (Insurance_App_Template_ID) ON DELETE CASCADE  -- delete segments if insurance application is deleted
  );
