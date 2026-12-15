usE ficus_insurance_apps;


IF NOT EXISTS (
    SELECT schema_name
    FRoM information_schema.schemata
    WHEREschema_name = 'SCHEMAREPLACEMENTTOKEN' )

BEGIN
    EXEC sp_eXecutesql N'CREATE SCHEMA SCHEMAREPLACEMENTTOKEN'
END


`` ````````````````````````````````````````````````````````````````````````````````
   Create Product Reference table
``
-- This table is maintained by monitoring CoreProduct Entity State events and used to
-- manage foreign key references to a Core Product from within the database.
`` ````````````````````````````````````````````````````````````````````````````````
IF NOT EXISTS (SELECT 1
                FROM sys.tables t
                JoIN sys.schemas s ON t.schema_id = s.schema_id
               WHERE S.[name] = N'SCHEMAREPLACEMENTTOKEN'
                 AND t.name = N'Product_Reference_tb'
                 AND t.type = 'U')
  CREATE TABLE [SCHEMAREPLACEMENTTOKEN].[Product_Reference_tb] (
    Product_IDUNIQUEIDENTIFIERNOT NULL,
    Tenant_IDUNIQUEIDENTIFIERNOT NULL,
    Product_Record_State NVARCHAR(20) NOT I NUL!
Product_Template_ID UNIQUEIDENTIFIER NOT NULL, -- Core Product Template this Product was created from

Product_NameNVARCHAR(5o)NULL,-- Human readable name describing product template
    Product_DescriptionNVARCHAR(2o00)NULL,
    Product_CategoryNVARCHAR(5o)NULL,-- 'Lending'
    Product_TypeNVARCHAR(5o)NULL,-- 'Auto'
Product_SubTypeNVARCHAR(5o)NULL,-- can be set to value to limit usage, for example only for 'New', 'Used', or 'Refinance' products
Product_VersionSMALLINTNULL CONSTRAINT DF_Core_Product_Version DEFAULT 1,
    Product_Version_DescriptionNVARCHAR(2o00)NULL,
    Product_App_Idle_DurationINT,-- defaults to NULL
    Product_App_Expiry_DurationINT,-- defaults to NULL
    Previous_Version_Product_IDUNIQUEIDENTIFIER,

    CONSTRAINT PK_Product_Reference_tb PRIMARY KEY NONCLUSTERED (Product_ID)
  ];


   Create Insurance Form Reference table
``
   This table is maintained by monitoring InsuranceForm Entity State events and used to
   manage foreign key references to a Insurance Form from within the database.
`` ````````````````````````````````````````````````````````````````````````````````
IF NOT EXISTS (SELECT 1
                FROM sys.tables t
                JoIN sys.schemas s ON t.schema_id = s.schema_id
               WHERE S.[name] = N'SCHEMAREPLACEMENTTOKEN'
                 AND t.name = N'Insurance_Form_Reference_tb'
                 AND t.type = 'U')
  CREATE TABLE [SCHEMAREPLACEMENTTOKEN].[Insurance_Form_Reference_tb] (
    Insurance_Form_ID UNIQUEIDENTIFIER  NOT NULL
    Tenant_IDUNIQUEIDENTIFIERNOT NULL,
    Insurance_Form_Record_StateNVARCHAR(2o)NoT NULL,

Form_NameNVARCHAR(1oo),-- Human readable name describing insurance form
    Form_DescriptionNVARCHAR(2000),
    Form_Template_TypeNVARCHAR(50)NULL,
    Form_VersionSMALLINT,
    Form_Version_DescriptionNVARCHAR(2000),
Form_Core_Product_ID UNIQUEIDENTIFIER, -- Core Product this Insurance Form is for

    CONSTRAINT PK_Insurance_Form_Reference_tb PRIMARY KEY NONCLUSTERED (Insurance_Form_ID)
  ];


`` ````````````````````````````````````````````````````````````````````````````````
  Create Insurance Applications table
``
-- This table is used to maintain Insurance Application information for consumers.
`` ````````````````````````````````````````````````````````````````````````````````
IF NOT EXISTS (SELECT 1
                FROM sys.tables t
                JoIN sys.schemas s ON t.schema_id = s.schema_id
               WHERE S.[name] = N'SCHEMAREPLACEMENTTOKEN'
                 AND t.name = N'Insurance_Application_tb'
                 AND t.type = 'U')
  CREATE TABLE [SCHEMAREPLACEMENTTOKEN].[Insurance_Application_tb] (
Insurance_App_IDUNIQUEIDENTIFIERNOT NULL CONSTRAINT DF_Insurance_App_ID DEFAULT NEWID(),

Consumer_IDNVARCHAR(1oo)NULL, -- optional, FICUS platform ID for the consumer
Consumer_Member_Number NVARCHAR(1oo)NULL, -- optional, the consumers Tenant CU member number

    Core_Product_IDUNIQUEIDENTIFIERNOT NULL,
    Insurance_Form_IDUNIQUEIDENTIFIERNOT NULL,

Product_CodeNVARCHAR(1oo)NULL, -- optional, product code of the coverage applied for
CoBrand_Contract_Number  NVARCHAR(5o) NULL, -- optional, contract number of the partner initiating the application. If it is from the digital store front, it will be thecredit union.
CoBrand_Display_NameNVARCHAR(5o)NULL, -- optional, Short/Display name of the partner initiating the application. If it is from the digital store front, it will bethe credit union.
CU_Contract_Number NVARCHAR(5o)NULL, -- optional, contract number of the Credit Union initiating the application
    App_Source NVARCHAR(50) NULL, -- optional
App_Session_Token NVARCHAR(5o)NULL, -- optional, created when App resumed, or app session started. Used to limit App Reads, and Updates to requests with correctX-FICUS-SESSION-ID.
Encrypted_IP_AddressNVARCHAR(1oo)NULL, -- optional, encrypted ip address of applicant or agent

Insurance_App_RecordStateNVARCHAR(3O)NOT NULL CONSTRAINT DF_Insurance_App_State DEFAULT 'In Progress', -- 'Started', 'In Progress', 'Submitted','Success','Pending','Declined','Halted','Abandoned'
      Result_Code SMALLINT NULL! -- optional, Result Code

    External_SystemNVARCHAR(5o)NULL,
    External_Application_IDNVARCHAR(5o)NULL,
    External_App_StatusNVARCHAR(50)NULL,
    External_App_SubStatusNVARCHAR(5o)NULL,
    External_Billing_StatusNVARCHAR(5o)NULL,
    External_Insured_StatusNVARCHAR(50)NULL,
    External_Underwriting_StatusNVARCHAR(5o)NULL,

Insurance_App_VersionSMALLINTNOT NULL CONSTRAINT DF_Insurance_App_Version DEFAULT 1,
    Insurance_App_Data_ValuesNVARCHAR(MAX)NOT NULL,
Quote_JSONNVARCHAR(MAX)NULL, -- optional, coverage quotes originally displayed to the consumer
Health_Questions_JSoN NVARCHAR(MAX)NULL, -- optional, health questions displayed to the consumer
Core_Product_Specification_JSoN  NVARCHAR(MAX) NULL, -- contains JSON formatted string specifying product configuration
Encrypted_Health_Fields_JSoN NVARCHAR(MAX)NULL, -- optional, encrypted health question fields

    Indicator_Complete BIT NOT NULL CONSTRAINT
    Progress_JSONNVARCHAR(MAX)NOT NULL,
    Sections_CountTINYINTNoT NULL,
    Sections_CompleteTINYINTNOT NULL,
    Sections_RequiredTINYINTNoT NULL,
    Segments_CountTINYINTNOT NULL,
    Segments_CompleteTINYINTNOT NULL,
    Segments_RequiredTINYINTNOT NULL,

Create_DateDATETIME2(3)NOT NULL CONSTRAINT DF_Insurance_App_Create_Date DEFAULT SYSUTCDATETIME(),
Last_Updated_DateDATETIME2(3)NOT NULL CONSTRAINT DF_Insurance_App_Last_Updated_Date DEFAULT SYSUTCDATETIME(),
    Created_ByNVARCHAR(5o),-- defaults to NULL
    Updated_ByNVARCHAR(5o),-- defaults to NULL

Submit_CountINTNOT NULL CONSTRAINT DF_Insurance_App_Submit_Count DEFAULT O,
    Submitted_DateDATETIME2(3), -- defaults to NULL

Insurance_App_First_NameNVARCHAR(5o),-- Extracted from Insurance_App_Data_Values when it gets inserted or updated
    Insurance_App_Last_NameNVARCHAR(5o),-- Extracted from
    Insurance_App_Hash_Last_Four_SSNNVARCHAR(200),
    Insurance_App_Encrypted_Last_Four_SSN NVARCHAR(20o),
    Insurance_App_Encrypted_SSNNVARCHAR(2oo),

    Traversal_SequenceNVARCHAR(MAX),
    Progress_Rule_ResultsNVARCHAR(MAX),
    Primary_Group_ValueNVARCHAR(5o),
    Secondary_Group_ValueNVARCHAR(5o),

Redirect_IDNVARCHAR(2oo)NULL, -- optional, a UUID string used to identify the application when attempting to resume a previously started application, ifapplication was started by a 'client' system
Redirect_Partner_ID NVARCHAR(2oo)NULL, -- ID to identify the 'client' system that started the application for the consumer user
Redirect_Use_CntINTNOT NULL CONSTRAINT DF_Insurance_App_Client_Resume_Count DEFAULT O, -- number of times the Redirect ID has beenused to access this application
Redirect_Use_LimitINTNOT NULL CONSTRAINT DF_Insurance_App_Client_Resume_Limit DEFAULT 1, -- maximum number of times the Redirect ID canbe used to resume an application
Last_Activity_DateDATETIME2(3)NOT NULL CONSTRAINT DF_Insurance_App_Last_Activity_Date DEFAULT SYSUTCDATETIME(), -- Timestamp application was lastupdated by user
CoBrand_Tracking_IDNVARCHAR(5oo)NULL, -- optional, ID used by the'client' system to track the application
CoBrand_Info_JSONNVARCHAR(MAX)NULL, -- optional, URLs, Phone Numbers, Logos, to display for partner

    CONSTRAINT PK_Insurance_App PRIMARY KEY NONCLUSTERED (Insurance_App_ID),
    CONSTRAINT FK_Insurance_App_Core_Product FOREIGN KEY (Core_Product_ID)
REFERENCES [SCHEMAREPLACEMENTTOKEN].[Product_Reference_tb] (Product_ID) ON DELETE NO ACTION,
    CONSTRAINT FK_Insurance_App_InsuranceForm FOREIGN KEY (Insurance_Form_ID)
REFERENCES [SCHEMAREPLACEMENTTOKEN].[Insurance_Form_Reference_tb] (Insurance_Form_ID) ONDELETE NO ACTION
  ];



`` ````````````````````````````````````````````````````````````````````````````````
   Create Insurance Application Segments table
``
  This table is used to maintain the individual 'segments' of a Insurance Application
   as the information is gathered.
`` ````````````````````````````````````````````````````````````````````````````````

IF NOT EXISTS (SELECT 1
                FROM sys.tables t
                JoIN sys.schemas s ON t.schema_id = s.schema_id
               WHERE S.[name] = N'SCHEMAREPLACEMENTTOKEN'
                 AND t.name = N'Insurance_Application_Segment_tb'
                 AND t.type = 'U')
  CREATE TABLE [SCHEMAREPLACEMENTTOKEN].[Insurance_Application_Segment_tb] (
Segment_IDUNIQUEIDENTIFIERNOT NULL CONSTRAINT DF_Insurance_App_Segment_ID DEFAULT NEWID(),
    Insurance_App_IDUNIQUEIDENTIFIERNOT NULL,
    Section_NumberTINYINTNoT NULL,
    Segment_Number TINYINT NOT I NULL
    Segment_CodeNVARCHAR(10O)NOT NULL,
    Progress_Item_CodeNVARCHAR(1o0),

Indicator_HiddenBITNOT NULL CONSTRAINT DF_Segment_Hidden DEFAULT O,  -- set if segment should NoT be displayed to the consumer user
Indicator_RequiredBITNOT NULL CONSTRAINT DF_Segment_Required DEFAULT O,  -- set if segment is required to be complete for applicationto be complete
Indicator_CompletedBITNOT NULL CONSTRAINT DF_Segment_Completed DEFAULT O, -- set if all required data fields in segment have values
Indicator_VisitedBITCONSTRAINT DF_Segment_Visited DEFAULT O,  -- set after segment has been displayed to the user

Indicator_PrefilledBITNOT NULL CONSTRAINT DF_Segment_Prefilled DEFAULT O,
    Prefill_Sources NVARCHAR(1000) ,

    Segment_JSONNVARCHAR(MAX)NOT NULL,
    Confirmation_Exposition_JSoNNVARCHAR(MAX),

    Segment_HashNVARCHAR(100),

Create_DateDATETIME2(3)NOT NULL CONSTRAINT DF_Segment_Create_Date DEFAULT SYSUTCDATETIME(),
Last_Updated_DateDATETIME2(3)NOT NULL CONSTRAINT DF_Segment_Last_Updated_Date DEFAULT SYSUTCDATETIME(),
    Created_ByNVARCHAR(5o),-- defaults to NULL
    Updated_ByNVARCHAR(5o),-- defaults to NULL

    CONSTRAINT PK_Insurance_Application_Segment PRIMARY KEY NONCLUSTERED (Segment_ID),

CoNsTRAINT UQ_Insurance_Section_Segment UNIQUE (Insurance_App_ID, Section_Number, Segment_Number),
    CONSTRAINT UQ_Insurance_Segment_Code UNIQUE (Insurance_App_ID, Segment_Code),

    CONSTRAINT FK_Segment_Insurance_App_ID FOREIGN KEY (Insurance_App_ID)
REFERENCES [SCHEMAREPLACEMENTTOKEN].[Insurance_Application_tb] (Insurance_App_ID ON DELETE CASCADE -- delete segments if insurance application is deleted
  ];


`` ````````````````````````````````````````````````````````````````````````````````
   Create Insurance Applications Template table
``
   This table is used to maintain Insurance Application Template information for insurance form.
`` ````````````````````````````````````````````````````````````````````````````````
IF NOT EXISTS (SELECT 1
                FROM sys.tables t
                JoIN sys.schemas s ON t.schema_id = s.schema_id
               WHERE S.[name] = N'SCHEMAREPLACEMENTTOKEN'
                 AND t.name = N'Insurance_Application_Template_tb'
                 AND t.type = 'U')
  CREATE TABLE [SCHEMAREPLACEMENTTOKEN].[Insurance_Application_Template_tb] (
Insurance_App_Template_IDUNIQUEIDENTIFIER NOT NULL CONSTRAINT DF_Insurance_App_Template_ID DEFAULT NEwID(),

    Insurance_Form_IDUNIQUEIDENTIFIERNOT NULL,
Insurance_Form_Metadata_JSoN NVARCHAR(MAX),-- defaults to NULL, contains JsoN formatted string specifying any optional additional metadata about the insurance form
Insurance_Form_Business_Rules_JSON NVARCHAR(MAX), -- defaults to NULL, contains JsoN formatted string specifying business rules for customizing insurance forms created usingthis template
Insurance_Form_Specification_JSON NVARCHAR(MAX)NoT NULL, -- contains JSON formatted string specifying insurance Form

    Insurance_App_Data_Values NVARCHAR(MAX) NOT NULl.

    Progress_JSONNVARCHAR(MAX)NOT NULL,
    Sections_CountTINYINTNoT NULL,
    Sections_RequiredTINYINTNoT NULL,
    Segments_Count TINYINT NOTI NULI
    Segments_RequiredTINYINTNOT NULL,

Create_DateDATETIME2(3)NOT NULL CONSTRAINT DF_Insurance_App_Template_Create_Date DEFAULT SYSUTCDATETIME(),
Last_Updated_DateDATETIME2(3)NOT NULL CONSTRAINT DF_Insurance_App_Template_Last_Updated_Date DEFAULT SYSUTCDATETIME(),
    Created_By NVARCHAR(50) , -- defaults to NULl
    Updated_ByNVARCHAR(5o),-- defaults to NULL

    CONSTRAINT PK_Insurance_App_Template PRIMARY KEY NONCLUSTERED (Insurance_App_Template_ID),
    CONSTRAINT FK_Insurance_App_Template_InsuranceForm FOREIGN KEY (Insurance_Form_ID)
REFERENCES [SCHEMAREPLACEMENTTOKEN].[Insurance_Form_Reference_tb] (Insurance_Form_ID) ONDELETE NO ACTION,
  ];


`` ````````````````````````````````````````````````````````````````````````````````
   Create Insurance Application Segments Template table
``
-- This table is used to maintain the individual 'segments' of a Insurance Application Template
  and acts like a source for Insurance Application Segments table
`` ````````````````````````````````````````````````````````````````````````````````

IF NOT EXISTS (SELECT 1
                FROM sys.tables t
                JoIN sys.schemas s ON t.schema_id = s.schema_id
               WHERE S.[name] = N'SCHEMAREPLACEMENTTOKEN'
                 AND t.name = N'Insurance_Application_Segment_Template_tb'
                 AND t.type = 'U')
  CREATE TABLE [SCHEMAREPLACEMENTTOKEN].[Insurance_Application_Segment_Template_tb] (
Segment_IDUNIQUEIDENTIFIERNOT NULL CONSTRAINT DF_Insurance_App_Segment_Template_ID DEFAULT NEWID(),
    Insurance_App_Template_IDUNIQUEIDENTIFIER NOT NULL,
    Section_NumberTINYINTNOT NULL,
    Segment_NumberTINYINTNOT NULL,
    Segment_CodeNVARCHAR(10O)NOT NULL,
    Progress_Item_Code NVARCHAR(100) ,

Indicator_HiddenBITNOT NULL CONSTRAINT DF_Segment_Template_Hidden DEFAULT O,
Indicator_RequiredBITNOT NULL CONSTRAINT DF_Segment_Template_Required DEFAULT O,
Indicator_CompletedBITNOT NULL CONSTRAINT DF_Segment_Template_Completed DEFAULT O,

    Segment_JSONNVARCHAR(MAX)NOT NULL,
    Confirmation_Exposition_JSoNNVARCHAR(MAX),

Create_DateDATETIME2(3)NOT NULL CONSTRAINT DF_Segment_Template_Create_Date DEFAULT SYSUTCDATETIME(),
Last_Updated_DateDATETIME2(3)NOT NULL CONSTRAINT DF_Segment_Template_Last_Updated_Date DEFAULT SYSUTCDATETIME(),
    Created_ByNVARCHAR(5o),-- defaults to NULL
    Updated_ByNVARCHAR(5o),-- defaults to NULL

    CONSTRAINT PK_Insurance_Application_Segment_Template PRIMARY KEY NONCLUSTERED (Segment_ID),

CONSTRAINT UQ_Template_Insurance_Section_Segment UNIQUE (Insurance_App_Template_ID, Section_Number, Segment_Number),
CONSTRAINT UQ_Template_Insurance_Segment_Code UNIQUE (Insurance_App_Template_ID, Segment_Code),

CONSTRAINT FK_Segment_Template_Insurance_App_Template_ID FOREIGN KEY(Insurance_App_Template_ID)
REFERENCES [SCHEMAREPLACEMENTTOKEN].[Insurance_Application_Template_tb] (Insurance_App_Template_ID) ON DELETE CASCADE -- delete segments if insurance application isdeleted
  ];
