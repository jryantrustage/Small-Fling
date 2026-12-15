oo usE ficus_insurance_apps;

BEGIN TRAN

    ALTER TABLE SCHEMAREPLACEMENTTOKEN.Insurance_Application_Template_tb
    DROP CONSTRAINT FK_Insurance_App_Template_InsuranceForm;

    ALTER TABLE SCHEMAREPLACEMENTTOKEN.Insurance_Application_Template_tb
    ADD CONSTRAINT FK_Insurance_App_Template_InsuranceForm FOREIGN KEY (Insurance_Form_ID)
REFERENCES [SCHEMAREPLACEMENTTOKEN].Insurance_Form_Reference_tb (Insurance_Form_ID) ONDELETE CASCADE

COMMIT


BEGIN TRAN

    ALTER TABLE SCHEMAREPLACEMENTTOKEN.Insurance_Application_tb
    DROP CONSTRAINT FK_Insurance_App_InsuranceForm;

    ALTER TABLE SCHEMAREPLACEMENTTOKEN.Insurance_Application_tb
    ADD CONsTRAINT FK_Insurance_App_InsuranceForm FOREIGN KEY (Insurance_Form_ID)
REFERENCES [SCHEMAREPLACEMENTTOKEN].Insurance_Form_Reference_tb (Insurance_Form_ID) ONDELETE CASCADE

COMMIT




-- DELETE FROM SCHEMAREPLACEMENTTOKEN.Insurance_Application_tb;  -- delete all InsuranceApplications and associated records (Segments, Integration Events)

-- DELETE FROM SCHEMAREPLACEMENTTOKEN.Insurance_Form_Reference_tb;  -- delete all InsuranceForm references and associated Insurance Application Template records for the form

-- DELETE FROM dbo.LoS_Tenant_Schema_Reference_tb; -- delete all mapping from external Los insurance application IDs to tenant schemas

-- DELETE FROM SCHEMAREPLACEMENTTOKEN.Product_Reference_tb;  -- delete all Product references
