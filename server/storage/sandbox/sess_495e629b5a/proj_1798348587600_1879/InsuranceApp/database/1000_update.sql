USE ficus_insurance_apps;
GO

-- old tables no longer used
DROP TABLE IF EXISTS  dbo.Consumer_Reference_tb;
DROP TABLE IF EXISTS  dbo.Product_Reference_tb;
DROP TABLE IF EXISTS  dbo.LOS_Tenant_Schema_Reference_tb
DROP TABLE IF EXISTS  dbo.Marital_Property_States_tb;
DROP TABLE IF EXISTS  dbo.FICUS_Data_Lineage;
DROP TABLE IF EXISTS  dbo.FICUS_Data_Dictionary:
DROP VIEW IF EXISTS   dbo.Tenant_Reference_vw;
DROP TABLE IF EXISTS  dbo.Tenant_Reference_tb;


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
GO

-- California agent-assisted prescription authorization for TAWL 2.0
IF EXISTS (
    SELECT 1
    FROM dbo.Product_State_App_Language_tb
    WHERE App_Usage_COde = 'AGENT-RX-AUTHORIZATION'
      AND Product_Code = '2024 MSIWLALB'
      AND States_List NOT IN ('CA', **)
      AND ',' + REPLACE(UPPER(States_List), · ', '") + ',' LIKE *%,CA,%*
)
    THROW 50001, 'Conflicting TAWL 2.0 agent RX authorization language for California.', 1;

IF NOT EXISTS (
    SELECT 1
    FROM dbo.Product_State_App_Language_tb
    WHERE App_Usage_COde = 'AGENT-RX-AUTHORIZATION'
      AND Product_Code = '2024 MSIWLALB'
      AND States_List = 'CA'
)
    INSERT INTO dbo.Product_State_App_Language_tb
        (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By)
    VALUES (
        'AGENT-RX-AUTHORIZATION',
        '2024 MSIWLALB',
        'CA',
        N'## Prescription record authorization' + NCHAR(10) + NCHAR(10) +
        N'Dial the authorization line (665-8214) using conference feature to start the recording.' + NCHAR(10) + NCHAR(10) +
        N'Next we will gain your consent to review your records within the RX database. I
        N'### Prescription drug record authorization' + NCHAR(10) + NCHAR(10) +
        N'I authorize any health care providers, pharmacy benefit manager/ pharmaceutical firm, insurance companies, consumer reporting agency, the Department of Motor Vehicles, financial institution, or employer with information about my physical or mental health condition.substance or alcohol use, STD''s (not including HIV), diagnosis or treatment of AIDS or ARC.prescription drug records, financial status, employment status, or other relevant information about me, to give all information (except psychiatric treatment notes) to MEMBERS Life Insurance Company or its reinsurers to determine eligibility for insurance or benefits. Such information will be released only to reinsurers, persons performing business duties as delegated or contracted for by the Company related to my application and insurance-related functions, as permitted or required by law, or as I further authorize. Health information shared for these purposes is not subject to federal health information privacy laws; however, state privacy laws do apply.' + NCHAR(10) + NCHAR(10) +
        N'I agree this authorization is valid for 24 months or such time limit as permitted in the state where the policy is delivered, a copy is as valid as the original, and I or my authorized representative can receive a copy upon Authorized Request. For purposes of collecting information in connection with a claim for benefits, this Authorization is valid for the duration of the claim.' + NCHAR(10) + NCHAR(10) +
        N'I understand that: (1) I can revoke this authorization at any time by Authorized Request to the Company: (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization, and (3) failure to sign, or revocation of this authorization may impair the Company's ability to evaluate claims or process applications and may be a basis for denying this application or a claim for benefits.', ` `    'Svstem'   `                   `  `       ` `
        'System'
    );
GO

-- Non-California agent-assisted prescription authorization for TAWL 2.0
IF EXISTS (
    SELECT 1 FROM dbo.Product_State_App_Language_tb
    WHERE App_Usage_COde = 'AGENT-RX-AUTHORIZATION'
      AND Product_Code = '2024 MSIWLALB'
      AND States_List NOT IN ('CA', **)
)
    THROW 50001, 'Conflicting TAWL 2.0 agent RX authorization language.', 1;

IF NOT EXISTS (
    SELECT 1 FROM dbo.Product_State_App_Language_tb
    WHERE App_Usage_COde = 'AGENT-RX-AUTHORIZATION'
      AND Product_Code = '2024 MSIWLALB'
      AND States_List = '*'
)
    INSERT INTO dbo.Product_State_App_Language_tb
        (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By)
    VALUES (
        'AGENT-RX-AUTHORIZATION',
        '2024 MSIWLALB',
        ***,
        N'## Prescription record authorization' + NCHAR(10) + NCHAR(10) +
        N'Dial the authorization line (665-8214) using conference feature to start the recording.' + NCHAR(10) + NCHAR(10) +
        N'Next we will gain your consent to review your records within the RX database. I appreciate your patience while this is read ..' + NCHAR(10) + NCHAR(10) +
        N'### Prescription drug record authorization' + NCHAR(10) + NCHAR(10) +
        N'I authorize any health care providers, pharmacy benefit manager/ pharmaceutical firm,insurance companies, consumer reporting agency, the Department of Motor Vehicles, financialinstitution, or employer with information about my physical or mental health condition,substance or alcohol use, STD''s, diagnosis or treatment of Human Immunodeficiency Virus (HIV),prescription drug records, financial status, employment status, or other relevant informationabout me, to give all information (except psychiatric treatment notes) to MEMBERS Life InsuranceCompany or its reinsurers to determine eligibility for insurance or benefits. Such informationwill be released only to reinsurers, persons performing business duties as delegated orpurposes is not subject to federal health information privacy laws; however, state privacy lawsdo apply.' + NCHAR(10) + NCHAR(10) +
        N'I agree this authorization is valid for 24 months or such time limit as permitted in the state where the policy is delivered, a copy is as valid as the original, and I or my authorized representative can receive a copy upon Authorized Request. For purposes of collecting information in connection with a claim for benefits, this Authorization is valid for the duration of the claim.' + NCHAR(10) + NCHAR(10) +
        N'I understand that: (1) I can revoke this authorization at any time by Authorized Request to the Company: (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization, and (3) failure to sign, or revocation of this authorization may impair the Company's ability to evaluate claims or process applications and may be a basis for denying this application or a claim for benefits.',
        'System'
    );
GO

----------------------------------------------------------
I- RX-AUTHORIZATION Language
----------------------------------------------------------

-- Add the language for 'RX-AUTHORIZATION' for '2016 SITERM80*
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'RX-AUTHORIZATION'
    AND [Product_Code] = '2016 SITERM80`
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES (
      'RX-AUTHORIZATION'.
      '2016 SITERM80',
      ***,
      '# Prescription record authorization' + CHAR(10) + CHAR(10) + 'If you have any questionsor need any assistance, please contact us.' + CHAR(10) + CHAR(10) + 'By clicking "Continue"below, you acknowledge that you can access, read, and print the following terms and conditions.'+ CHAR(10) + CHAR(10) + 'Prescription Drug Record Authorization I authorize any health careproviders, pharmacy benefit manager/pharmaceutical firm, insurance companies, consumer reportingagency, the Department of Motor Vehicles, financial institution, or employer having informationabout my physical or mental health condition, substance or alcohol use, STDs, diagnosis ortreatment of Human Immunodeficiency Virus (HIV), prescription drug records, financial status,employment status, or other relevant information about me, to give all information (exceptpsychiatric treatment notes) to the Company or its reinsurers to determine eligibility forinsurance or benefits. Such information will be released only to reinsurers, persons performingbusiness duties as delegated or contracted for by the Company related to my application andinsurance-related functions, as permitted or required by law, or as I further authorize. Healthinformation shared for these purposes is not subject to federal health information privacy laws;however state privacy laws do apply.' + CHAR(10) + CHAR(10) + 'I agree this authorization isvalid for 24 months or such time limit as permitted in the state where the policy is delivered,a copy is as valid as the original, and I or my authorized representative can receive a copyupon Authorized Request. For purposes of collecting information in connection with a claim forbenefits, this Authorization is valid for the duration of the claim. I understand that: (1) Ican revoke this authorization at any time by written request to the Company; (2) revocation ofthis authorization will not affect any prior action taken by the Company in reliance upon thisauthorization; and (3) failure to sign, or revocation of this authorization may impair theCompany's ability to evaluate claims or process applications and may be a basis for denying thisapplication or a claim for benefits.',
      'System'
    ),(
      'RX-AUTHORIZATION'.
      '2016 SITERM80',
      'CA,CT,DC,DE,ND,SD',
      '# Prescription record authorization' + CHAR(10) + CHAR(10) + 'If you have any questionsor need any assistance, please contact us.' + CHAR(10) + CHAR(10) + 'By clicking "Continue"below, you acknowledge that you can access, read, and print the following terms and conditions.'+ CHAR(10) + CHAR(10) + 'Prescription Drug Record Authorization I authorize any health careproviders, pharmacy benefit manager or other pharmaceutical firm, insurance companies, consumerreporting agency, the Department of Motor Vehicles, financial institution, or employer havinginformation about my physical or mental health condition, substance or alcohol use, STDs,diagnosis or treatment of AIDS or ARC, prescription drug records, financial status, employmentstatus, or other relevant information about me, to give all information (except psychiatrictreatment notes) to CMFG Life Insurance Company or its reinsurers to determine eligibility forinsurance or benefits.  Information obtained will be released only to reinsurers, personsperforming business duties as delegated or contracted for by the Company related to myapplication and subsequent insurance-related functions, as permitted or required by law, or as Ifurther authorize. The health information shared for these purposes is not subject to federalhealth information privacy laws; however state privacy laws do apply.' + CHAR(10) + CHAR(10) +'I agree this authorization is valid for 24 months or such time limit as permitted in the statewhere the policy is delivered, a copy is as valid as the original, and I or my authorizedrepresentative can receive a copy upon request. For purposes of collecting information inconnection with a claim for benefits, this Authorization is valid for the duration of the claim.I understand that: (1) I can revoke this authorization at any time by written request to theCompany: (2) revocation of this authorization will not affect any prior action taken by theKomPany in reliance upon this authorization: and (3) failUre to 'Sign, or revocation of thisinformation about my physical or mental health condition, substance or alcohol use, STDs,diagnosis or treatment of AIDS or ARC, prescription drug records, financial status, employmentstatus, or other relevant information about me, to give all information (except psychiatrictreatment notes) to CMFG Life Insurance Company or its reinsurers to determine eligibility forinsurance or benefits.  Information obtained will be released only to reinsurers, personsperforming business duties as delegated or contracted for by the Company related to myapplication and subsequent insurance-related functions, as permitted or required by law, or as Ifurther authorize. The health information shared for these purposes is not subject to federalhealth information privacy laws; however state privacy laws do apply.' + CHAR(10) + CHAR(10) +'I agree this authorization is valid for 24 months or such time limit as permitted in the statewhere the policy is delivered, a copy is as valid as the original, and I or my authorizedrepresentative can receive a copy upon request. For purposes of collecting information inconnection with a claim for benefits, this Authorization is valid for the duration of the claim.I understand that: (1) I can revoke this authorization at any time by written request to theCompany: (2) revocation of this authorization will not affect any prior action taken by theCompany in reliance upon this authorization; and (3) failure to sign, or revocation of thisauthorization may impair the Company's ability to evaluate claims or process applications andmay be a basis for denying this application or a claim for benefits.',
      'System'
    ),(
      'RX-AUTHORIZATION'.
      '2016 SITERM80',
      "VT',
      '# Prescription record authorization' + CHAR(10) + CHAR(10) + 'If you have any questionsor need any assistance, please contact us.' + CHAR(10) + CHAR(10) + 'By clicking "Continue"below, you acknowledge that you can access, read, and print the following terms and conditions.'+ CHAR(10) + CHAR(10) + 'Prescription Drug Record Authorization I authorize any health careproviders, pharmacy benefit manager or other pharmaceutical firm, insurance companies, consumerreporting agency, the Department of Motor Vehicles, financial institution, or employer havinginformation about my physical or mental health condition, substance or alcohol use, STDs,diagnosis or treatment of Human Immunodeficiency Virus (HIV), prescription drug records,financial status, employment status, or other relevant information about me, to give allinformation (except psychiatric treatment notes and information concerning previous tests forthe HIV antibody, T-cell counts, AIDS or ARC, administered by any medical doctor, physician.practitioner, or health care professional, or in the possession of any other person or entity)to CMFG Life Insurance Company ("Company") or its reinsurers to determine eligibility forinsurance or benefits. Information obtained will be released only to reinsurers, personsperforming business duties as delegated or contracted for by the Company related to myapplication and subsequent insurance-related functions, as permitted or required by law, or as Ifurther authorize. The health information shared for these purposes is not subject to federalhealth information privacy laws; however state privacy laws do apply.' + CHAR(10) + CHAR(10) +'I agree this authorization is valid for 24 months or such time limit as permitted in the statewhere the policy is delivered, a copy is as valid as the original, and I or my authorizedrepresentative can receive a copy upon request. For purposes of collecting information inconnection with a claim for benefits, this Authorization is valid for the duration of the claim.I understand that: (1) I can revoke this authorization at any time by written request to theCompany: (2) revocation of this authorization will not affect any prior action taken by theCompany in reliance upon this authorization; and (3) failure to sign, or revocation of thisauthorization may impair the Company's ability to evaluate claims or process applications andmay be a basis for denying this application or a claim for benefits.',
      'System'
    );
GO

-- Add the language for 'RX-AUTHORIZATION' for '2017 SITERM80 B2'
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'RX-AUTHORIZATION'
    AND [Product_Code] = '2017 SITERM80 B2`
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
     VALUES (
      'RX-AUTHORIZATION'.
      '2017 SITERM80 B2'.
      ***,
      '# Prescription record authorization' + CHAR(10) + CHAR(10) + 'If you have any questionsor need any assistance, please contact us.' + CHAR(10) + CHAR(10) + 'By clicking "Continue"below, you acknowledge that you can access, read, and print the following terms and conditions.'+ CHAR(10) + CHAR(10) + 'Prescription Drug Record Authorization I authorize any health careproviders, pharmacy benefit manager/pharmaceutical firm, insurance companies, consumer reportingagency, the Department of Motor Vehicles, financial institution, or employer having informationabout my physical or mental health condition, substance or alcohol use, STDs, diagnosis ortreatment of Human Immunodeficiency Virus (HIV), prescription drug records, financial status,employment status, or other relevant information about me, to give all information (exceptpsychiatric treatment notes) to the Company or its reinsurers to determine eligibility forinsurance or benefits. Such information will be released only to reinsurers, persons performingbusiness duties as delegated or contracted for by the Company related to my application andinsurance-related functions, as permitted or required by law, or as I further authorize. Healthinformation shared for these purposes is not subject to federal health information privacy laws;however state privacy laws do apply.' + CHAR(10) + CHAR(10) + 'I agree this authorization isvalid for 24 months or such time limit as permitted in the state where the policy is delivered,a copy is as valid as the original, and I or my authorized representative can receive a copyupon Authorized Request. For purposes of collecting information in connection with a claim forbenefits, this Authorization is valid for the duration of the claim. I understand that: (1) Ican revoke this authorization at any time by written request to the Company; (2) revocation ofthis authorization will not affect any prior action taken by the Company in reliance upon thislaUthorization: and (3) failure to Sign. or revocation of this authorization may impair theabout my physical or mental health condition, substance or alcohol use, STDs, diagnosis ortreatment of Human Immunodeficiency Virus (HIV), prescription drug records, financial status,employment status, or other relevant information about me, to give all information (exceptpsychiatric treatment notes) to the Company or its reinsurers to determine eligibility forinsurance or benefits. Such information will be released only to reinsurers, persons performingbusiness duties as delegated or contracted for by the Company related to my application andinsurance-related functions, as permitted or required by law, or as I further authorize. Healthinformation shared for these purposes is not subject to federal health information privacy laws;however state privacy laws do apply.' + CHAR(10) + CHAR(10) + 'I agree this authorization isvalid for 24 months or such time limit as permitted in the state where the policy is delivered,a copy is as valid as the original, and I or my authorized representative can receive a copyupon Authorized Request. For purposes of collecting information in connection with a claim forbenefits, this Authorization is valid for the duration of the claim. I understand that: (1) Ican revoke this authorization at any time by written request to the Company; (2) revocation ofthis authorization will not affect any prior action taken by the Company in reliance upon thisauthorization; and (3) failure to sign, or revocation of this authorization may impair theCompany's ability to evaluate claims or process applications and may be a basis for denying thisapplication or a claim for benefits.',
      'System'
    ),(
      'RX-AUTHORIZATION'.
      *2017 SITERM80 B2'.
      'CA,CT,DC,DE,ND,SD',
      '# Prescription record authorization' + CHAR(10) + CHAR(10) + 'If you have any questionsor need any assistance, please contact us.' + CHAR(10) + CHAR(10) + 'By clicking "Continue"below, you acknowledge that you can access, read, and print the following terms and conditions.'+ CHAR(10) + CHAR(10) + 'Prescription Drug Record Authorization I authorize any health careproviders, pharmacy benefit manager or other pharmaceutical firm, insurance companies, consumerreporting agency, the Department of Motor Vehicles, financial institution, or employer havinginformation about my physical or mental health condition, substance or alcohol use, STDs,diagnosis or treatment of AIDS or ARC, prescription drug records, financial status, employmentstatus, or other relevant information about me, to give all information (except psychiatrictreatment notes) to CMFG Life Insurance Company or its reinsurers to determine eligibility forinsurance or benefits.  Information obtained will be released only to reinsurers, personsperforming business duties as delegated or contracted for by the Company related to myapplication and subsequent insurance-related functions, as permitted or required by law, or as Ifurther authorize. The health information shared for these purposes is not subject to federalhealth information privacy laws; however state privacy laws do apply.' + CHAR(10) + CHAR(10) +'I agree this authorization is valid for 24 months or such time limit as permitted in the statewhere the policy is delivered, a copy is as valid as the original, and I or my authorizedrepresentative can receive a copy upon request. For purposes of collecting information inconnection with a claim for benefits, this Authorization is valid for the duration of the claim.I understand that: (1) I can revoke this authorization at any time by written request to theCompany: (2) revocation of this authorization will not affect any prior action taken by theCompany in reliance upon this authorization; and (3) failure to sign, or revocation of thislaUthorization mav imPair the CompanV's ability to'evaluate Claims Or process applications andinformation about my physical or mental health condition, substance or alcohol use, STDs,diagnosis or treatment of AIDS or ARC, prescription drug records, financial status, employmentstatus, or other relevant information about me, to give all information (except psychiatrictreatment notes) to CMFG Life Insurance Company or its reinsurers to determine eligibility forinsurance or benefits.  Information obtained will be released only to reinsurers, personsperforming business duties as delegated or contracted for by the Company related to myapplication and subsequent insurance-related functions, as permitted or required by law, or as Ifurther authorize. The health information shared for these purposes is not subject to federalhealth information privacy laws; however state privacy laws do apply.' + CHAR(10) + CHAR(10) +'I agree this authorization is valid for 24 months or such time limit as permitted in the statewhere the policy is delivered, a copy is as valid as the original, and I or my authorizedrepresentative can receive a copy upon request. For purposes of collecting information inconnection with a claim for benefits, this Authorization is valid for the duration of the claim.I understand that: (1) I can revoke this authorization at any time by written request to theCompany: (2) revocation of this authorization will not affect any prior action taken by theCompany in reliance upon this authorization; and (3) failure to sign, or revocation of thisauthorization may impair the Company's ability to evaluate claims or process applications andmay be a basis for denying this application or a claim for benefits.',
      'System'
    ),(
      'RX-AUTHORIZATION'.
      *2017 SITERM80 B2'.
      "VT',
      '# Prescription record authorization' + CHAR(10) + CHAR(10) + 'If you have any questions or need any assistance, please contact us.' + CHAR(10) + CHAR(10) + 'By clicking "Continue" below, you acknowledge that you can access, read, and print the following terms and conditions.' + CHAR(10) + CHAR(10) + 'Prescription Drug Record Authorization I authorize any health care providers, pharmacy benefit manager or other pharmaceutical firm, insurance companies, consumer reporting agency, the Department of Motor Vehicles, financial institution, or employer having information about my physical or mental health condition, substance or alcohol use, STDs, diagnosis or treatment of Human Immunodeficiency Virus (HIV), prescription drug records, financial status, employment status, or other relevant information about me, to give all information (except psychiatric treatment notes and information concerning previous tests for the HIV antibody, T-cell counts, AIDS or ARC, administered by any medical doctor, physician.practitioner, or health care professional, or in the possession of any other person or entity) to CMFG Life Insurance Company ("Company") or its reinsurers to determine eligibility for insurance or benefits. Information obtained will be released only to reinsurers, persons performing business duties as delegated or contracted for by the Company related to my application and subsequent insurance-related functions, as permitted or required by law, or as I further authorize. The health information shared for these purposes is not subject to federal health information privacy laws; however state privacy laws do apply.' + CHAR(10) + CHAR(10) + 'I agree this authorization is valid for 24 months or such time limit as permitted in the state where the policy is delivered, a copy is as valid as the original, and I or my authorized representative can receive a copy upon request. For purposes of collecting information in konnection with a claim for benefits, this Authorization is valid for the duration of the claim.
      'System'
    );
GO

----------------------------------------------------------
-- RX-AUTHORIZATION Language
----------------------------------------------------------

-- Add the language for 'RX-AUTHORIZATION' for '2021 SIWLALB'

IF NOT EXISTS (
    SELECT *
    FROM dbo.Product_State_App_Language_tb
    WHERE App_Usage_COde = 'RX-AUTHORIZATION'
    AND Product_Code = '2021 SIWLALB'
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
   VALUES(
      'RX-AUTHORIZATION'.
      '2021 SIWLALB',
      ***,
      N'I authorize any health care providers, pharmacy benefit manager or other pharmaceutical firm, insurance companies, consumer reporting agency, the Department of Motor Vehicles, financial institution, or employer having information about my physical or mental health condition, substance or alcohol use, STDs, diagnosis or treatment of Human Immunodeficiency Virus (HIV), prescription drug records, financial status, employment status, or other relevant information about me, to give all information (except psychiatric treatment notes) to CMFG Life Insurance Company or its reinsurers to determine eligibility for insurance or benefits.Information obtained will be released only to reinsurers, persons performing business duties as delegated or contracted for by the Company related to my application and subsequent insurance-related functions, as permitted or required by law, or as I further authorize. The health information shared for these purposes is not subject to federal health information privacy laws; however state privacy laws do apply.*
      + CHAR(10) + CHAR(10) +
      N'I agree this authorization is valid for 24 months or such time limit as permitted in thestate where the policy is delivered, a copy is as valid as the original, and I or my authorizedrepresentative can receive a copy upon request. For purposes of collecting information inconnection with a claim for benefits, this Authorization is valid for the duration of the claim.I understand that: (1) I can revoke this authorization at any time by written request to theCompany: (2) revocation of this authorization will not affect any prior action taken by theCompany in reliance upon this authorization; and (3) failure to sign, or revocation of thisauthorization may impair the Company's ability to evaluate claims or process applications andmay be a basis for denying this application or a claim for benefits.',
      'System'
    ),(
      'RX-AUTHORIZATION'.
      '2021 SIWLALB',
      'CA,DC,DE,ND,SD',
      N'I authorize any health care providers, pharmacy benefit manager or other pharmaceuticalfirm, insurance companies, consumer reporting agency, the Department of Motor Vehicles,financial institution, or employer having information about my physical or mental healthcondition, substance or alcohol use, STDs, diagnosis or treatment of AIDS or ARC, prescriptiondrug records, financial status, employment status, or other relevant information about me, togive all information (except psychiatric treatment notes) to CMFG Life Insurance Company or itsreinsurers to determine eligibility for insurance or benefits. Information obtained will bereleased only to reinsurers, persons performing business duties as delegated or contracted forby the Company related to my application and subsequent insurance-related functions, aspermitted or required by law, or as I further authorize. The health information shared for thesepurposes is not subject to federal health information privacy laws; however state privacy lawsdo apply.'
      + CHAR(10) + CHAR(10) +
      N'I agree this authorization is valid for 24 months or such time limit as permitted in the state where the policy is delivered, a copy is as valid as the original, and I or my authorized representative can receive a copy upon request. For purposes of collecting information in connection with a claim for benefits, this Authorization is valid for the duration of the claim.I understand that: (1) I can revoke this authorization at any time by written request to the Company: (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization; and (3) failure to sign, or revocation of this authorization may impair the Company''s ability to evaluate claims or process applications and may be a basis for denying this application or a claim for benefits.',
      'System'
    ),(
      'RX-AUTHORIZATION'.
      *2021 SIWLALB',
      "NY",
      N'I authorize any health care provider or pharmacy benefit manager or pharmaceutical firm with information about my physical or mental health condition, substance or alcohol use, STDs, diagnosis or treatment of HIV or AIDS, or my prescription drug records to give all information (except psychotherapy treatment notes) to CMFG Life Insurance Company to determine eligibility for insurance or benefits. Such information will be released only to persons performing business duties as delegated or contracted for by the Company related to my application. This information may be subiect to further disclosure as required by law and may no longer be protected by the
      + CHAR(10) + CHAR(10) +
      N'I agree this authorization is valid for 24 months, a copy is as valid as the original.and I or my authorized representative can receive a copy upon request. I understand that: (1) I can revoke this authorization at any time by written request to the Company; (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization; and (3) failure to sign, or revocation of this authorization may impair the Company Company''s ability to process applications and may be a basis for denying this application.'.
      'System'
    );
GO

-- -- Add the language for 'RX-AUTHORIZATION' for '2021 SIWLANB'

IF NOT EXISTS (
    SELECT *
    FROM dbo.Product_State_App_Language_tb
    WHERE App_Usage_COde = 'RX-AUTHORIZATION'
    AND Product_Code = '2021 SIWLANB'
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
   VALUES(
      'RX-AUTHORIZATION'.
      '2021 SIWLANB',
      ***,
      N'I authorize any health care providers, pharmacy benefit manager or other pharmaceutical firm, insurance companies, consumer reporting agency, the Department of Motor Vehicles, financial institution, or employer having information about my physical or mental health condition, substance or alcohol use, STDs, diagnosis or treatment of Human Immunodeficiency Virus (HIV), prescription drug records, financial status, employment status, or other relevant information about me, to give all information (except psychiatric treatment notes) to CMFG Life Insurance Company or its reinsurers to determine eligibility for insurance or benefits.Information obtained will be released only to reinsurers, persons performing business duties as delegated or contracted for by the Company related to my application and subsequent insurance-related functions, as permitted or required by law, or as I further authorize. The health information shared for these purposes is not subject to federal health information privacy laws; however state privacy laws do apply.*
      + CHAR(10) + CHAR(10) +
      N'I agree this authorization is valid for 24 months or such time limit as permitted in thestate where the policy is delivered, a copy is as valid as the original, and I or my authorizedrepresentative can receive a copy upon request. For purposes of collecting information inconnection with a claim for benefits, this Authorization is valid for the duration of the claim.I understand that: (1) I can revoke this authorization at any time by written request to theCompany: (2) revocation of this authorization will not affect any prior action taken by theCompany in reliance upon this authorization; and (3) failure to sign, or revocation of thisauthorization may impair the Company's ability to evaluate claims or process applications andmay be a basis for denying this application or a claim for benefits.',
      'System'
    ),(
      'RX-AUTHORIZATION'.
      '2021 SIWLANB',
      'CA,DC,DE,ND,SD',
      N'I authorize any health care providers, pharmacy benefit manager or other pharmaceuticalfirm, insurance companies, consumer reporting agency, the Department of Motor Vehicles,financial institution, or employer having information about my physical or mental healthcondition, substance or alcohol use, STDs, diagnosis or treatment of AIDS or ARC, prescriptiondrug records, financial status, employment status, or other relevant information about me, togive all information (except psychiatric treatment notes) to CMFG Life Insurance Company or itsreinsurers to determine eligibility for insurance or benefits. Information obtained will bereleased only to reinsurers, persons performing business duties as delegated or contracted forby the Company related to my application and subsequent insurance-related functions, aspermitted or required by law, or as I further authorize. The health information shared for thesepurposes is not subject to federal health information privacy laws; however state privacy lawsdo apply.'
      + CHAR(10) + CHAR(10) +
      N'I agree this authorization is valid for 24 months or such time limit as permitted in the state where the policy is delivered, a copy is as valid as the original, and I or my authorized representative can receive a copy upon request. For purposes of collecting information in connection with a claim for benefits, this Authorization is valid for the duration of the claim.I understand that: (1) I can revoke this authorization at any time by written request to the Company: (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization; and (3) failure to sign, or revocation of this authorization may impair the Company''s ability to evaluate claims or process applications and may be a basis for denying this application or a claim for benefits.',
      'System'
    ),(
      'RX-AUTHORIZATION'.
      '2021 SIWLANB',
      'Y",
      N'I authorize any health care provider or pharmacy benefit manager or pharmaceutical firmwith information about my physical or mental health condition, substance or alcohol use, STDs,diagnosis or treatment of HIV or AIDS, or my prescription drug records to give all information(except psychotherapy treatment notes) to CMFG Life Insurance Company to determine eligibilityfor insurance or benefits. Such information will be released only to persons performing businessrules applicable to this authorization.'
      + CHAR(10) + CHAR(10) +
      N'I agree this authorization is valid for 24 months, a copy is as valid as the original.and I or my authorized representative can receive a copy upon request. I understand that: (1) I can revoke this authorization at any time by written request to the Company; (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization; and (3) failure to sign, or revocation of this authorization may impair the Company Company''s ability to process applications and may be a basis for denying this application.'.
      'System'
    );
GO

----------------------------------------------------------
-- T&C-FRAUD-STATEMENT Language
----------------------------------------------------------

-- Add the language for 'T&C-FRAUD-STATEMENT' for '2016 SITERM80' (SIT)
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'T&C-FRAUD-STATEMENT`
    AND [Product_Code] = °2016 SITERM80`
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES (
      'T&C-FRAUD-STATEMENT',
      '2016 SITERM80',
      ***,
      ` ` ,
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2016 SITERM80',
      `()`,
      'For your protection California law requires the following to appear on this form. Any person who knowingly presents false or fraudulent information to obtain or amend insurance coverage or to make a claim for the payment of a loss is guilty of a crime and may be subject to fines and confinement in state prison.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2016 SITERM80',
      'DC',
      "WARNING: It is a crime to provide false or misleading information to an insurer for the purpose of defrauding the insurer or any other person. Penalties include imprisonment and/or fines. In addition, an insurer may deny insurance benefits, if false information materially related to a claim was provided by the applicant.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2016 SITERM80',
      `}(`,
      'Any person who knowingly and with intent to injure, defraud, or deceive any insurer files a statement of claim or an application containing any false, incomplete, or misleading information is guilty of a felony of the third degree.'.
      'System'
    );
GO

-- Add the language for 'T&C-FRAUD-STATEMENT' for '2017 SITERM80 B2' (SITB2)
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'T&C-FRAUD-STATEMENT`
    AND [Product_Code] = '2017 SITERM80 B2`
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES (
      'T&C-FRAUD-STATEMENT',
      *2017 SITERM80 B2'.
      ***,
      'Any person who knowingly presents a false statement in an application for insurance may be guilty of a criminal offense and subject to penalties under state law.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2017 SITERM80 B2'.
      `()`,
      'For your protection California law requires the following to appear on this form. Any person who knowingly presents false or fraudulent information to obtain or amend insurance coverage or to make a claim for the payment of a loss is guilty of a crime and may be subject to fines and confinement in state prison.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2017 SITERM80 B2'.
      "DC',
      "WARNING: It is a crime to provide false or misleading information to an insurer for the purpose of defrauding the insurer or any other person. Penalties include imprisonment and/or fines. In addition, an insurer may deny insurance benefits, if false information materially related to a claim was provided by the applicant.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2017 SITERM80 B2'.
      `}(`,
      'Any person who knowingly and with intent to injure, defraud, or deceive any insurer files a statement of claim or an application containing any false, incomplete, or misleading information is guilty of a felony of the third degree.'.
      'System'
    );
GO

-- Add the language for 'T&C-FRAUD-STATEMENT' for '2016 GA Whole Life' (GAWL)
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'T&C-FRAUD-STATEMENT`
    AND [Product_Code] = '2016 GA Whole Life'
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES (
      'T&C-FRAUD-STATEMENT',
      '2016 GA Whole Life',
      ***,
      ` ` ,
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2016 GA Whole Life',
      `()`,
      'For your protection California law requires the following to appear on this form. Any person who knowingly presents false or fraudulent information to obtain or amend insurance coverage or to make a claim for the payment of a loss is guilty of a crime and may be subject to fines and confinement in state prison.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2016 GA Whole Life',
      "DC',
      "WARNING: It is a crime to provide false or misleading information to an insurer for the
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2016 GA Whole Life',
      `}(`,
      'Any person who knowingly and with intent to injure, defraud, or deceive any insurer files a statement of claim or an application containing any false, incomplete, or misleading information is guilty of a felony of the third degree.'.
      'System'
    );
GO

-- Add the language for 'T&C-FRAUD-STATEMENT' for '2020 MSIWLALB' (TAWL)
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'T&C-FRAUD-STATEMENT`
    AND [Product_Code] = '2020 MSIWLALB'
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES (
      'T&C-FRAUD-STATEMENT',
      '2020 MSIWLALB',
      ***,
      'Any person who knowingly presents a false statement in an application for insurance may be guilty of a criminal offense and subject to penalties under state law.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2020 MSIWLALB',
      `()`,
      'For your protection California law requires the following to appear on this form. Any person who knowingly presents false or fraudulent information to obtain or amend insurance coverage or to make a claim for the payment of a loss is guilty of a crime and may be subject to fines and confinement in state prison.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2020 MSIWLALB',
      `}(`,
      'Any person who knowingly and with intent to injure, defraud, or deceive any insurer files
      'System'
    );
GO

-- Add the language for 'T&C-FRAUD-STATEMENT' for '2024 MSIWLALB' (TAWL 2.0)
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'T&C-FRAUD-STATEMENT`
    AND [Product_Code] = '2024 MSIWLALB'
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES (
      'T&C-FRAUD-STATEMENT',
      '2024 MSIWLALB',
      ***,
      'Any person who knowingly presents a false statement in an application for insurance may be guilty of a criminal offense and subject to penalties under state law.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2024 MSIWLALB',
      `()`,
      'For your protection California law requires the following to appear on this form. Any person who knowingly presents false or fraudulent information to obtain or amend insurance coverage or to make a claim for the payment of a loss is guilty of a crime and may be subject to fines and confinement in state prison.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2024 MSIWLALB',
      `}(`,
      'Any person who knowingly and with intent to injure, defraud, or deceive any insurer files a statement of claim or an application containing any false, incomplete, or misleading information is guilty of a felony of the third degree.'.
      'System'
    );
GO

-- Add the language for 'T&C-FRAUD-STATEMENT' for '2021 SIWLALB' (SIWL) (At Last birthday)
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'T&C-FRAUD-STATEMENT`
    AND [Product_Code] = '2021 SIWLALB`
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES (
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLALB',
      ***,
      'Any person who knowingly presents a false statement in an application for insurance may be guilty of a criminal offense and subject to penalties under state law.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLALB',
      `()`,
      'For your protection California law requires the following to appear on this form. Any person who knowingly presents false or fraudulent information to obtain or amend insurance coverage or to make a claim for the payment of a loss is guilty of a crime and may be subject to fines and confinement in state prison.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLALB',
      "DC',
      "WARNING: It is a crime to provide false or misleading information to an insurer for the purpose of defrauding the insurer or any other person. Penalties include imprisonment and/or fines. In addition, an insurer may deny insurance benefits, if false information materially related to a claim was provided by the applicant.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLALB',
      `}(`,
      'Any person who knowingly and with intent to injure, defraud, or deceive any insurer files a statement of claim or an application containing any false, incomplete, or misleading information is guilty of a felony of the third degree.'.
      'System'
    );
GO

-- Add the language for 'T&C-FRAUD-STATEMENT' for '2021 SIWLANB' (SIWL) (At Next Birthday)
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'T&C-FRAUD-STATEMENT`
    AND [Product_Code] = '2021 SIWLANB`
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES (
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLANB',
      ***,
      'Any person who knowingly presents a false statement in an application for insurance may be guilty of a criminal offense and subject to penalties under state law.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLANB',
      `()`,
      'For your protection California law requires the following to appear on this form. Any person who knowingly presents false or fraudulent information to obtain or amend insurance coverage or to make a claim for the payment of a loss is guilty of a crime and may be subject to fines and confinement in state prison.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLANB',
      "DC',
      "WARNING: It is a crime to provide false or misleading information to an insurer for the purpose of defrauding the insurer or any other person. Penalties include imprisonment and/or fines. In addition, an insurer may deny insurance benefits, if false information materially related to a claim was provided by the applicant.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLANB',
      `}(`,
      'Any person who knowingly and with intent to injure, defraud, or deceive any insurer files a statement of claim or an application containing any false, incomplete, or misleading information is guilty of a felony of the third degree.'.
      'System'
    );
GO