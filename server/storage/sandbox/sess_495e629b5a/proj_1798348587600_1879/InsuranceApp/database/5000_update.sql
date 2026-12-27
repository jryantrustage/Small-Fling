USE ficus_insurance_apps;

IF NOT EXISTS (SELECT
    * FROM sys.columns
    WHERE object_id = OBJECT_ID(N'SCHEMAREPLACEMENTTOKEN.Insurance_Application_tb')
    AND [NAME] = 'Encrypted_IP_Address')
BEGIN
    ALTER TABLE [SCHEMAREPLACEMENTTOKEN] [Insurance_Application_tb]
        ADD Encrypted_IP_Address NVARCHAR(100) NULL
END


IF NOT EXISTS (SELECT
    * FROM sys.columns
    WHERE object_id = OBJECT_ID(N'SCHEMAREPLACEMENTTOKEN.Insurance_Application_tb')
    AND [NAME] = 'Result_Code'】
BEGIN
    ALTER TABLE [SCHEMAREPLACEMENTTOKEN] [Insurance_Application_tb]
        ADD Result_Code SMALLINT NULL
END


IF NOT EXISTS (SELECT
    * FROM sys.columns
    WHERE object_id = OBJECT_ID(N'SCHEMAREPLACEMENTTOKEN.Insurance_Form_Reference_tb')
    AND [NAME] = 'Form_Template_Type'】
BEGIN
    ALTER TABLE [SCHEMAREPLACEMENTTOKEN] .[Insurance_Form_Reference_tb]
        ADD Form_Template_Type NVARCHAR(50) NULL
END

IF COL_LENGTH('[SCHEMAREPLACEMENTTOKEN].Insurance_Application_tb', 'Partner_Contract_Number') ISNOT NULL
BEGIN;
  EXEC sp_rename '[SCHEMAREPLACEMENTTOKENI.Insurance_Application_tb.Partner_Contract_Number', 'CoBrand_Contract_Number', 'COLUMN';
END;

IF COL_LENGTH('[SCHEMAREPLACEMENTTOKEN].Insurance_Application_tb', 'Partner_Display_Name') IS NOT NULL
BEGIN;
  EXEC sp_rename '[SCHEMAREPLACEMENTTOKEN.Insurance_Application_tb.Partner_Display_Name', 'CoBrand_Display_Name','COLUMN';
END;

IF COL_LENGTH('[SCHEMAREPLACEMENTTOKEN].Insurance_Application_tb', 'Partner_Tracking_ID') IS NOT NULL
BEGIN;
  EXEC sp_rename '[SCHEMAREPLACEMENTTOKEN].Insurance_Application_tb.Partner_Tracking_ID', 'CoBrand_Tracking_ID','COLUMN';
END;

IF COL_LENGTH('[SCHEMAREPLACEMENTTOKEN].Insurance_Application_tb', 'Partner_Info_JSON') IS NOT NULL
BEGIN;
  EXEC sp_rename '[SCHEMAREPLACEMENTTOKEN].Insurance_Application_tb.Partner_Info_JSON', 'CoBrand_Info_JSON','COLUMN';
END;