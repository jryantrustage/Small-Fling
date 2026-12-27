USE ficus_insurance_apps;

BEGIN TRAN

    ALTER TABLE SCHEMAREPLACEMENTTOKEN.Insurance_Application_Template_tb
    DROP CONSTRAINT FK_Insurance_App_Template_InsuranceForm;

    ALTER TABLE SCHEMAREPLACEMENTTOKEN.Insurance_Application_Template_tb
    ADD CONSTRAINT FK_Insurance_App_Template_InsuranceForm FOREIGN KEY (Insurance_Form_ID)
        REFERENCES [SCHEMAREPLACEMENTTOKENJ.Insurance_Form_Reference_tb (Insurance_Form_ID) ON
    TE CASCADE
COMMIT


BEGIN TRAN

    ALTER TABLE SCHEMAREPLACEMENTTOKEN.Insurance_Application_tb
    DROP CONSTRAINT FK_Insurance_App_InsuranceForm;

    ALTER TABLE SCHEMAREPLACEMENTTOKEN.Insurance_Application_tb
    ADD CONSTRAINT FK_Insurance_App_InsuranceForm FOREIGN KEY (Insurance_Form_ID)
        REFERENCES [SCHEMAREPLACEMENTTOKENJ.Insurance_Form_Reference_tb (Insurance_Form_ID) ON DELETE CASCADE

COMMIT




-- DELETE FROM SCHEMAREPLACEMENTTOKEN.Insurance_Application_tb;      -- delete all Insurance Applications and associated records (Segments, Integration Events)

-- DELETE FROM SCHEMAREPLACEMENTTOKEN.Insurance_Form_Reference_tb;    -- delete all Insurance Form references and associated Insurance Application Template records for the form

-- DELETE FROM dbo.LOS_Tenant_Schema_Reference_tb;              -- delete all mapping from external LOS insurance application IDs to tenant schemas

-- DELETE FROM SCHEMAREPLACEMENTTOKEN.Product_Reference_tb;     -- delete all Product references
