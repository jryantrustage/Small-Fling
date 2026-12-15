usE ficus_insurance_apps;
GO

-- old tables no longer used
DROP TABLE IF EXISTS dbo.Consumer_Reference_tb;
DROP TABLE IF EXISTS dbo.Product_Reference_tb;
DROP TABLE IF EXISTS dbo.LOS_Tenant_Schema_Reference_tb
DROP TABLE IF EXISTS dbo.Marital_Property_States_tb;
DROP TABLE IF EXISTS dbo.FICUS_Data_Lineage;
DROP TABLE IF EXISTS dbo.FICUS_Data_Dictionary;
DROP VIEW IF EXISTS  dbo.Tenant_Reference_vw;
DROP TABLE IF EXISTS dbo.Tenant_Reference_tb;


IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='Product_State_App_Language_tb' andxtype='U')
  CREATE TABLE dbo.Product_State_App_Language_tb (
App_Usage_CodeNVARCHAR(1oo)NoT NULL, -- Usage of the application language ['RX-AUTHORIZATION']
Product_Code NVARCHAR(1oo)NoT NULL, -- Life Systems product code the application language is for
States_List NVARCHAR(2oo) NOT NULL, -- List of comma separated State Abbreviations this language is for, or '*i if default used for all states unless aspecific override is provided
App_Language_Text NVARCHAR(MAX)NOoT NULL, -- Application Language(this text may include markdown & html)

Create_DateDATETIME2(3)NOT NULL CONSTRAINT DF_Product_State_App_Language_Create_Date DEFAULT SYSUTCDATETIME(),
Last_Updated_DateDATETIME2(3)NOT NULL CONSTRAINT DF_Product_State_App_Language_Last_Updated_Date DEFAULT SYSUTCDATETIME(),
    Created_ByNVARCHAR(5o),-- defaults to NULL
    Updated_ByNVARCHAR(5o),-- defaults to NULL

CONSTRAINT PK_Product_State_App_Language PRIMARY KEY NONCLUSTERED (App_Usage_Code, Product_Code, States_List) -- unique by usage, product, and state
  ];
GO

   California agent-assisted prescription authorization for TAwL 2.0
IF EXISTS (
    SELECT 1
    FRoM dbo.Product_State_App_Language_tb
    WHERE App_Usage_Code = 'AGENT-RX-AUTHORIZATION'
      AND Product_Code = '2024 MSIWLALB'
      AND States_List <> 'CA'
      AND (StateS_List = '*' OR ',' + REPLACE(UPPER(States_List), ' ',, '') + ',' LIKE '%,CA,%')
]
    THROw 5ooo1, 'Conflicting TAWL 2.0 agent RX authorization language for California.', 1;

IF NOT EXISTS (
    SELECT 1
    FRoM dbo.Product_State_App_Language_tb
    WHERE App_Usage_Code = 'AGENT-RX-AUTHORIZATION'
      AND Product_Code = '2024 MSIWLALB'
      AND States_List = 'CA'
]
    INSERT INTo dbo.Product_State_App_Language_tb
        (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By)
    VALUES(
         'AGENT-RX-AUTHORIZATION',
         '2024 MSIWLALB',
        'CA',
        N'## Prescription record authorization' + NCHAR(10) + NCHAR(10) +
N'Dial the authorization line (665-8214) using conference feature to start the recording.' + NCHAR(10) + NCHAR(10) +
N'Next we will gain your consent to review your records within the Rx database. I appreciate your patience while this is read ..' + NCHAR(10) + NCHAR(10) +
        N'### Prescription drug record authorization' + NCHAR(10) + NCHAR(10) +
N'I authorize any health care providers, pharmacy benefit manager/ pharmaceutical firm,insurance companies, consumer reporting agency, the Department of Motor Vehicles, financialinstitution, or employer with information about my physical or mental health condition,substance or alcohol use, STD''s (not including HIV), diagnosis or treatment of AIDs or ARC,prescription drug records, financial status, employment status, or other relevant informationabout me, to give all information (except psychiatric treatment notes) to MEMBERs LifeInsurance Company or its reinsurers to determine eligibility for insurance or benefits. Suchinformation will be released only to reinsurers, persons performing business duties asdelegated or contracted for by the Company related to my application and insurance-relatedfunctions, as permitted or required by law, or as I further authorize. Health informationshared for these purposes is not subject to federal health information privacy laws; however,state privacy laws do apply.' + NCHAR(10) + NCHAR(10) +
N'I agree this authorization is valid for 24 months or such time limit as permitted inthe state where the policy is delivered, a copy is as valid as the original, and I or myauthorized representative can receive a copy upon Authorized Request. For purposes of collecting information in connection with a claim for benefits, this Authorization is valid forthe duration of the claim.' + NCHAR(10) + NCHAR(10) +
N'I understand that: (1) I can revoke this authorization at any time by Authorized Request to the Company; (2) revocation of this authorization will not affect any prior actiontaken by the Company in reliance upon this authorization, and (3) failure to sign, or revocation of this authorization may impair the Company's ability to evaluate claims or processapplications and may be a basis for denying this application or a claim for benefits.',
        'System'
    ];
GO

`` ```````````````````````````````````````````````````````
   RX-AUTHORIZATION Language
`` ```````````````````````````````````````````````````````

   Add the language for 'RX-AUTHORIZATION' for '2016 SITERM80'
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'RX-AUTHORIZATION'
    AND [Product_Code] = '2016 SITERM80'
    ]
  INSERT INTo dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES(
      'RX-AUTHORIZATION',
      '2016 SITERM80',
      `>`,
'## Prescription record authorization' + CHAR(1o) + CHAR(1o) + 'If you have any questionsor need any assistance, please contact us.' + CHAR(10) + CHAR(1o) + 'By clicking "Continue"below, you acknowledge that you can access, read, and print the following terms and conditions.' + CHAR(1o) + CHAR(1o) + 'Prescription Drug Record Authorization I authorize anyhealth care providers, pharmacy benefit manager/pharmaceutical firm, insurance companies,consumer reporting agency, the Department of Motor Vehicles, financial institution, or employerhaving information about my physical or mental health condition, substance or alcohol use,sTDs, diagnosis or treatment of Human Immunodeficiency Virus (HIV), prescription drug records,financial status, employment status, or other relevant information about me, to give allinformation (except psychiatric treatment notes) to the Company or its reinsurers to determineeligibility for insurance or benefits. Such information will be released only to reinsurers,persons performing business duties as delegated or contracted for by the Company related to myapplication and insurance-related functions, as permitted or required by law, or as I furtherauthorize. Health information shared for these purposes is not subject to federal healthinformation privacy laws; however state privacy laws do apply.' + CHAR(10) + CHAR(1o) + 'Iagree this authorization is valid for 24 months or such time limit as permitted in the statewhere the policy is delivered, a copy is as valid as the original, and I or my authorizedrepresentative can receive a copy upon Authorized Request. For purposes of collectinginformation in connection with a claim for benefits, this Authorization is valid for theduration of the claim. I understand that: (1) I can revoke this authorization at any time bywritten request to the Company; (2) revocation of this authorization will not affect any prioraction taken by the Company in reliance upon this authorization; and (3) failure to sign, orrevocation of this authorization may impair the Company's ability to evaluate claims or processapplications and may be a basis for denying this application or a claim for benefits.',
      'System'
    ],[
      'RX-AUTHORIZATION',
      '2016 SITERM80',
      'CA, CT,DC,DE,ND, SD',
'## Prescription record authorization' + CHAR(10) + CHAR(10) + 'If you have any questionsor need any assistance, please contact us.' + CHAR(10) + CHAR(10) + 'By clicking "Continue"below, you acknowledge that you can access, read, and print the following terms and conditions.' + CHAR(1o) + CHAR(1o) + 'Prescription Drug Record Authorization I authorize anyhealth care providers, pharmacy benefit manager or other pharmaceutical firm, insurancecompanies, consumer reporting agency, the Department of Motor Vehicles, financial institution,or employer having information about my physical or mental health condition, substance oralcohol use, STDs, diagnosis or treatment of AIDs or ARC, prescription drug records, financialstatus, employment status, or other relevant information about me, to give all information(except psychiatric treatment notes) to CMFG Life Insurance Company or its reinsurers todetermine eligibility for insurance or benefits. Information obtained will be released only toreinsurers, persons performing business duties as delegated or contracted for by the Companyrelated to my application and subsequent insurance-related functions, as permitted or requiredby law, or as I further authorize. The health information shared for these purposes is notsubject to federal health information privacy laws; however state privacy laws do apply.' +CHAR(10) + CHAR(10) + 'I agree this authorization is valid for 24 months or such time limit aspermitted in the state where the policy is delivered, a copy is as valid as the original, and Ior my authorized representative can receive a copy upon request. For purposes of collectinginformation in connection with a claim for benefits, this Authorization is valid for theduration of the claim. I understand that: (1) I can revoke this authorization at any time bywritten request to the Company; (2) revocation of this authorization will not affect any prioraction taken by the Company in reliance upon this authorization; and (3) failure to sign, orrevocation of this authorization may impair the Company's ability to evaluate claims or processapplications and may be a basis for denying this application or a claim for benefits.',
      'System'
    ],[
      'RX-AUTHORIZATION',
      '2016 SITERM80',
      'vt'.
'## Prescription record authorization' + CHAR(10) + CHAR(10) + 'If you have any questionsor need any assistance, please contact us.' + CHAR(10) + CHAR(10) + 'By clicking "Continue"below, you acknowledge that you can access, read, and print the following terms and conditions.' + CHAR(1o) + CHAR(1o) + 'Prescription Drug Record Authorization I authorize anyhealth care providers, pharmacy benefit manager or other pharmaceutical firm, insurancecompanies, consumer reporting agency, the Department of Motor Vehicles, financial institution,or employer having information about my physical or mental health condition, substance oralcohol use, sTDs, diagnosis or treatment of Human Immunodeficiency Virus (HIV), prescriptiondrug records, financial status, employment status, or other relevant information about me, togive all information (except psychiatric treatment notes and information concerning previoustests for the HIVv antibody, T-cell counts, AIDs or ARC, administered by any medical doctor,physician, practitioner, or health care professional, or in the possession of any other personor entity) to CMFG Life Insurance Company ("Company") or its reinsurers to determine eligibility for insurance or benefits. Information obtained will be released only to reinsurers, persons performing business duties as delegated or contracted for by the Companyrelated to my application and subsequent insurance-related functions, as permitted or requiredby law, or as I further authorize. The health information shared for these purposes is notsubject to federal health information privacy laws; however state privacy laws do apply.' +CHAR(10) + CHAR(10) + 'I agree this authorization is valid for 24 months or such time limit aspermitted in the state where the policy is delivered, a copy is as valid as the original, and Ior my authorized representative can receive a copy upon request. For purposes of collectinginformation in connection with a claim for benefits, this Authorization is valid for theduration of the claim. I understand that: (1) I can revoke this authorization at any time bywritten request to the Company; (2) revocation of this authorization will not affect any prioraction taken by the Company in reliance upon this authorization; and (3) failure to sign, orrevocation of this authorization may impair the Company's ability to evaluate claims or processapplications and may be a basis for denying this application or a claim for benefits.',
      'System'
    ];
GO

-- Add the language for 'RX-AUTHORIZATION' for '2017 SITERM80 B2'
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'RX-AUTHORIZATION'
    AND [Product_Code] = '2017 SITERM80 B2'
    ]
  INSERT INTo dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
     VALUES(
      'RX-AUTHORIZATION',
      '2017 SITERM80 B2'
      `>`,
'## Prescription record authorization' + CHAR(1o) + CHAR(1o) + 'If you have any questionsor need any assistance, please contact us.' + CHAR(10) + CHAR(1o) + 'By clicking "Continue"below, you acknowledge that you can access, read, and print the following terms and conditions.' + CHAR(1o) + CHAR(1o) + 'Prescription Drug Record Authorization I authorize anyhealth care providers, pharmacy benefit manager/pharmaceutical firm, insurance companies,consumer reporting agency, the Department of Motor Vehicles, financial institution, or employerhaving information about my physical or mental health condition, substance or alcohol use,STDs, diagnosis or treatment of Human Immunodeficiency Virus (HIv), prescription drug records,financial status, employment status, or other relevant information about me, to give allinformation (except psychiatric treatment notes) to the Company or its reinsurers to determineeligibility for insurance or benefits. Such information will be released only to reinsurers,persons performing business duties as delegated or contracted for by the Company related to myapplication and insurance-related functions, as permitted or required by law, or as I furtherauthorize. Health information shared for these purposes is not subject to federal healthinformation privacy laws; however state privacy laws do apply.' + CHAR(10) + CHAR(10) + 'Iagree this authorization is valid for 24 months or such time limit as permitted in the statewhere the policy is delivered, a copy is as valid as the original, and I or my authorizedrepresentative can receive a copy upon Authorized Request. For purposes of collecting information in connection with a claim for benefits, this Authorization is valid for theduration of the claim. I understand that: (1) I can revoke this authorization at any time bywritten request to the Company; (2) revocation of this authorization will not affect any prioraction taken by the Company in reliance upon this authorization; and (3) failure to sign, orrevocation of this authorization may impair the Company's ability to evaluate claims or processapplications and may be a basis for denying this application or a claim for benefits.',
      'System'
    ],[
      'RX-AUTHORIZATION',
      '2017 SITERM80 B2',
      'CA, CT,DC, DE,ND, SD',
'## Prescription record authorization' + CHAR(10) + CHAR(10) + 'If you have any questionsor need any assistance, please contact us.' + CHAR(10) + CHAR(10) + 'By clicking "Continue"below, you acknowledge that you can access, read, and print the following terms and conditions.' + CHAR(1o) + CHAR(1o) + 'Prescription Drug Record Authorization I authorize anyhealth care providers, pharmacy benefit manager or other pharmaceutical firm, insurancecompanies, consumer reporting agency, the Department of Motor Vehicles, financial institution,or employer having information about my physical or mental health condition, substance oralcohol use, sTDs, diagnosis or treatment of AIDs or ARC, prescription drug records, financialstatus, employment status, or other relevant information about me, to give all information(except psychiatric treatment notes) to CMFG Life Insurance Company or its reinsurers todetermine eligibility for insurance or benefits. Information obtained will be released only toreinsurers, persons performing business duties as delegated or contracted for by the Companyrelated to my application and subsequent insurance-related functions, as permitted or requiredby law, or as I further authorize. The health information shared for these purposes is notsubject to federal health intormation privacy laws; however state privacy laws do apply.' +CHAR(10) + CHAR(1o) + 'I agree this authorization is valid for 24 months or such time limit aspermitted in the state where the policy is delivered, a copy is as valid as the original, and Ior my authorized representative can receive a copy upon request. For purposes otf collectingintormation in connection with a claim for benefits, this Authorization is valid for theduration of the claim. 1 understand that: (1) l can revoke this authorization at any time bywritten request to the Company; (2) revocation of this authorization will not affect any prioraction taken by the Company in reliance upon this authorization; and (3) failure to sign, orrevocation of this authorization may impair the Company's ability to evaluate claims or processapplications and may be a basis for denying this application or a claim for benefits.',
      'System'
    ],[
      'RX-AUTHORIZATION',
      '2017 SITERM80 B2',
      'vt'.
'## Prescription record authorization' + CHAR(1o) + CHAR(1o) + 'If you have any questionsor need any assistance, please contact us.' + CHAR(10) + CHAR(1o) + 'By clicking "Continue"below, you acknowledge that you can access, read, and print the following terms and conditions.' + CHAR(1o) + CHAR(1o) + 'Prescription Drug Record Authorization I authorize anyhealth care providers, pharmacy benefit manager or other pharmaceutical firm, insurancecompanies, consumer reporting agency, the Department of Motor Vehicles, financial institution,or employer having information about my physical or mental health condition, substance oralcohol use, sTDs, diagnosis or treatment of Human Immunodeficiency Virus (HIv), prescriptiondrug records, financial status, employment status, or other relevant information about me, togive all information (except psychiatric treatment notes and information concerning previoustests for the HIv antibody, T-cell counts, AIDs or ARC, administered by any medical doctor,physician, practitioner, or health care professional, or in the possession of any other personor entity) to CMFG Life Insurance Company ("Company") or its reinsurers to determineeligibility for insurance or benefits. Information obtained will be released only to reinsurers, persons performing business duties as delegated or contracted for by the Companyrelated to my application and subsequent insurance-related functions, as permitted or requiredby law, or as I further authorize. The health information shared for these purposes is notsubject to federal health information privacy laws; however state privacy laws do apply.' +CHAR(10) + CHAR(10) + 'I agree this authorization is valid for 24 months or such time limit aspermitted in the state where the policy is delivered, a copy is as valid as the original, and Ior my authorized representative can receive a copy upon request. For purposes of collectinginformation in connection with a claim for benefits, this Authorization is valid for theduration of the claim. I understand that: (1) I can revoke this authorization at any time bywritten request to the Company; (2) revocation of this authorization will not affect any prioraction taken by the Company in reliance upon this authorization; and (3) failure to sign, orrevocation of this authorization may impair the Company's ability to evaluate claims or processapplications and may be a basis for denying this application or a claim for benefits.',
       'System'
    ];
GO

`` ```````````````````````````````````````````````````````
-- RX-AUTHORIZATION Language
`` ```````````````````````````````````````````````````````

-- Add the language for 'RX-AUTHORIZATION' for '2021 SIWLALB'

IF NOT EXISTS (
    SELECT *
    FROM dbo.Product_State_App_Language_tb
    WHERE App_Usage_Code = 'RX-AUTHORIZATION'
    AND Product_Code = '2021 SIWLALB'
    ]
  INSERT INTo dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
   VALUES(
      'RX-AUTHORIZATION'
      '2021 SIWLALB',
      `>`,
N'I authorize any health care providers, pharmacy benefit manager or other pharmaceuticalfirm, insurance companies, consumer reporting agency, the Department of Motor Vehicles,financial institution, or employer having information about my physical or mental healthcondition, substance or alcohol use, sTDs, diagnosis or treatment of Human ImmunodeficiencyVirus (HIv), prescription drug records, financial status, employment status, or other relevantinformation about me, to give all information (except psychiatric treatment notes) to CMFG LifeInsurance Company or its reinsurers to determine eligibility for insurance or benefits.Information obtained will be released only to reinsurers, persons performing business duties asdelegated or contracted for by the Company related to my application and subsequent insurance-related functions, as permitted or required by law, or as I further authorize. The healthinformation shared for these purposes is not subject to federal health information privacylaws; however state privacy laws do apply.'
      + CHAR(10) + CHAR(10) +
N'I agree this authorization is valid for 24 months or such time limit as permitted inthe state where the policy is delivered, a copy is as valid as the original, and I or myauthorized representative can receive a copy upon request. For purposes of collecting information in connection with a claim for benefits, this Authorization is valid for theduration of the claim. I understand that: (1) I can revoke this authorization at any time bywritten request to the Company; (2) revocation of this authorization will not affect any prioraction taken by the Company in reliance upon this authorization; and (3) failure to sign, orrevocation of this authorization may impair the Company''s ability to evaluate claims orprocess applications and may be a basis for denying this application or a claim for benefits.',
      'System'
    ],[
      'RX-AUTHORIZATION',
      '2021 SIWLALB',
      'CA,DC,DE,ND, SD',
N'I authorize any health care providers, pharmacy benefit manager or other pharmaceuticalfirm, insurance companies, consumer reporting agency, the Department of Motor Vehicles,financial institution, or employer having information about my physical or mental healthcondition, substance or alcohol use, sTDs, diagnosis or treatment of AIDs or ARC, prescriptiondrug records, financial status, employment status, or other relevant information about me, togive all information (except psychiatric treatment notes) to CMFG Life Insurance Company or itsreinsurers to determine eligibility for insurance or benefits. Information obtained will bereleased only to reinsurers, persons performing business duties as delegated or contracted forby the Company related to my application and subsequent insurance-related functions, aspermitted or required by law, or as I further authorize. The health information shared forthese purposes is not subject to federal health information privacy laws; however state privacylaws do apply.'
      + CHAR(10) + CHAR(10) +
N'I agree this authorization is valid for 24 months or such time limit as permitted inthe state where the policy is delivered, a copy is as valid as the original, and I or myauthorized representative can receive a copy upon request. For purposes of collecting information in connection with a claim for benefits, this Authorization is valid for theduration of the claim. I understand that: (1) I can revoke this authorization at any time bywritten request to the Company; (2) revocation of this authorization will not affect any prioraction taken by the Company in reliance upon this authorization; and (3) failure to sign, orrevocation of this authorization may impair the Company''s ability to evaluate claims orprocess applications and may be a basis for denying this application or a claim for benefits.',
      'System'
    ],[
      'RX-AUTHORIZATION',
      '2021 SIWLALB',
      'ny'.
N'I authorize any health care provider or pharmacy benefit manager or pharmaceutical firmwith information about my physical or mental health condition, substance or alcohol use, sTDs,diagnosis or treatment of HIv or AIDS, or my prescription drug records to give all information(except psychotherapy treatment notes) to CMFG Life Insurance Company to determine eligibilityfor insurance or benefits. Such information will be released only to persons performingbusiness duties as delegated or contracted for by the Company related to my application. Thisinformation may be subject to further disclosure as required by law and may no longer beprotected by the rules applicable to this authorization.'
      + CHAR(10) + CHAR(10) +
N'I agree this authorization is valid for 24 months, a copy is as valid as the original,and I or my authorized representative can receive a copy upon request. I understand that: (1) Ican revoke this authorization at any time by written request to the Company; (2) revocation ofthis authorization will not affect any prior action taken by the Company in reliance upon thisauthorization; and (3) failure to sign, or revocation of this authorization may impair theCompany Company''s ability to process applications and may be a basis for denying thisapplication.',
      'System'
    ];
GO

     Add the language for 'RX-AUTHORIZATION' for '2021 SIWLANB'

IF NOT EXISTS (
    SELECT *
    FRoM dbo.Product_State_App_Language_tb
    WHERE App_Usage_Code = 'RX-AUTHORIZATION'
    AND Product_Code = '2021 SIWLANB'
    ]
  INSERT INTo dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
   VALUES(
      'RX-AUTHORIZATION',
      '2021 SIWLANB',
      `>`,
N'I authorize any health care providers, pharmacy benefit manager or other pharmaceuticalfirm, insurance companies, consumer reporting agency, the Department of Motor Vehicles,financial institution, or employer having information about my physical or mental healthcondition, substance or alcohol use, sTDs, diagnosis or treatment of Human ImmunodeficiencyVirus (HIv), prescription drug records, financial status, employment status, or other relevantinformation about me, to give all information (except psychiatric treatment notes) to CMFG LifeInsurance Company or its reinsurers to determine eligibility for insurance or benefits.Information obtained will be released only to reinsurers, persons performing business duties asdelegated or contracted for by the Company related to my application and subsequent insurance-related functions, as permitted or required by law, or as I further authorize. The healthinformation shared for these purposes is not subject to federal health information privacylaws; however state privacy laws do apply.'
      + CHAR(10) + CHAR(10) +
N'I agree this authorization is valid for 24 months or such time limit as permitted inthe state where the policy is delivered, a copy is as valid as the original, and I or myauthorized representative can receive a copy upon request. For purposes of collecting information in connection with a claim for benefits, this Authorization is valid for theduration of the claim. I understand that: (1) I can revoke this authorization at any time bywritten request to the Company; (2) revocation of this authorization will not affect any prioraction taken by the Company in reliance upon this authorization; and (3) failure to sign, orrevocation of this authorization may impair the Company''s ability to evaluate claims orprocess applications and may be a basis for denying this application or a claim for benefits.',
      'System'
    ],[
      'RX-AUTHORIZATION',
      '2021 SIWLANB',
      'CA, DC,DE, ND, SD',
N'I authorize any health care providers, pharmacy benefit manager or other pharmaceuticalfirm, insurance companies, consumer reporting agency, the Department of Motor Vehicles,financial institution, or employer having information about my physical or mental healthcondition, substance or alcohol use, sTDs, diagnosis or treatment of AIDs or ARC, prescriptiondrug records, financial status, employment status, or other relevant information about me, togive all information (except psychiatric treatment notes) to CMFG Life Insurance Company or itsreinsurers to determine eligibility for insurance or benefits. Information obtained will bereleased only to reinsurers, persons performing business duties as delegated or contracted forby the Company related to my application and subsequent insurance-related functions, aspermitted or required by law, or as I further authorize. The health information shared forthese purposes is not subject to federal health information privacy laws; however state privacylaws do apply.'
      + CHAR(10) + CHAR(10) +
N'I agree this authorization is valid for 24 months or such time limit as permitted inthe state where the policy is delivered, a copy is as valid as the original, and I or myauthorized representative can receive a copy upon request. For purposes of collecting information in connection with a claim for benefits, this Authorization is valid for theduration of the claim. I understand that: (1) I can revoke this authorization at any time bywritten request to the Company; (2) revocation of this authorization will not affect any prioraction taken by the Company in reliance upon this authorization; and (3) failure to sign, orrevocation of this authorization may impair the Company''s ability to evaluate claims orprocess applications and may be a basis for denying this application or a claim for benefits.',
      'System'
    ],[
      'RX-AUTHORIZATION',
      '2021 SIWLANB',
      'ny'.
N'I authorize any health care provider or pharmacy benefit manager or pharmaceutical firmwith information about my physical or mental health condition, substance or alcohol use, sTDs,diagnosis or treatment of HIv or AIDs, or my prescription drug records to give all information(except psychotherapy treatment notes) to CMFG Life Insurance Company to determine eligibilityfor insurance or benefits. Such information will be released only to persons performingbusiness duties as delegated or contracted for by the Company related to my application. Thisinformation may be subject to further disclosure as required by law and may no longer beprotected by the rules applicable to this authorization.'
      + CHAR(10) + CHAR(10) +
N'I agree this authorization is valid for 24 months, a copy is as valid as the original,and I or my authorized representative can receive a copy upon request. I understand that: (1) Ican revoke this authorization at any time by written request to the Company; (2) revocation ofthis authorization will not affect any prior action taken by the Company in reliance upon thisauthorization; and (3) failure to sign, or revocation of this authorization may impair theCompany Company''s ability to process applications and may be a basis for denying thisapplication.',
      'System'
    ];
GO

`` ```````````````````````````````````````````````````````
   T&C-FRAUD-STATEMENT Language
`` ```````````````````````````````````````````````````````

-- Add the language for 'T&C-FRAUD-STATEMENT' for '2016 SITERM80' (SIT)
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'T&C-FRAUD-STATEMENT'
    AND [Product_Code] = '2016 SITERM80'
    ]
  INSERT INTo dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES(
      'T&C-FRAUD-STATEMENT',
      '2016 SITERM80',
      `>`,
      ` `,
      'System'
    ],[
      'T&C-FRAUD-STATEMENT',
       '2016 SITERM80',
      'CA',
'For your protection California law requires the following to appear on this form. Anyperson who knowingly presents false or fraudulent information to obtain or amend insurancecoverage or to make a claim for the payment of a loss is guilty of a crime and may be subjectto fines and confinement in state prison.',
      'System'
    ],[
      'T&C-FRAUD-STATEMENT',
       '2016 SITERM80',
      'DC'.
'wARNING: It is a crime to provide false or misleading information to an insurer for thepurpose of defrauding the insurer or any other person. Penalties include imprisonment and/orfines. In addition, an insurer may deny insurance benefits, if false information materiallyrelated to a claim was provided by the applicant.',
      'System'
    ],[
      'T&C-FRAUD-STATEMENT',
      '2016 SITERM80',
      'fl',
'Any person who knowingly and with intent to injure, defraud, or deceive any insurer files a statement of claim or an application containing any false, incomplete, or misleadinginformation is guilty of a felony of the third degree.',
       'System'
    ];
GO

   Add the language for 'T&C-FRAUD-STATEMENT' for '2017 SITERM80 B2' (SITB2)
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'T&C-FRAUD-STATEMENT'
    AND [Product_Code]] = '2017 SITERM80 B2'
    ]
  INSERT INTo dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES(
      'T&C-FRAUD-STATEMENT',
      '2017 SITERM80 B2',
      `>`,
'Any person who knowingly presents a false statement in an application for insurance maybe guilty of a criminal offense and subject to penalties under state law.',
      'System'
    ],[
       'T&C-FRAUD-STATEMENT',
      '2017 SITERM80 B2',
      'CA',
'For your protection California law requires the following to appear on this form. Anyperson who knowingly presents false or fraudulent information to obtain or amend insurancecoverage or to make a claim for the payment of a loss is guilty of a crime and may be subjectto fines and confinement in state prison.',
      'System'
    ],[
      'T&C-FRAUD-STATEMENT',
      '2017 SITERM80 B2'
      'DC',
'wARNING: It is a crime to provide false or misleading information to an insurer for thepurpose of defrauding the insurer or any other person. Penalties include imprisonment and/orfines. In addition, an insurer may deny insurance benefits, if false information materiallyrelated to a claim was provided by the applicant.',
      'System'
    ],[
      'T&C-FRAUD-STATEMENT',
      '2017 SITERM80 B2',
      'Fl',
'Any person who knowingly and with intent to injure, defraud, or deceive any insurer files a statement of claim or an application containing any false, incomplete, or misleadinginformation is guilty of a felony of the third degree.',
      'System'
    ];
GO

   Add the language for 'T&C-FRAUD-STATEMENT' for '2016 GA Whole Life' (GAWL)
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'T&C-FRAUD-STATEMENT'
    AND [Product_Code] = '2016 GA Whole Life'
    ]
  INSERT INTo dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES(
       'T&C-FRAUD-STATEMENT',
      '2016 GA whole Life',
      `>`,
      ` `,
        System'
    ],[
      'T&C-FRAUD-STATEMENT',
       '2016 GA Whole Life',
      'CA',
'For your protection California law requires the following to appear on this form. Anyperson who knowingly presents false or fraudulent information to obtain or amend insurancecoverage or to make a claim for the payment of a loss is guilty of a crime and may be subjectto fines and confinement in state prison.',
      'System'
    ],[
      'T&C-FRAUD-STATEMENT',
      '2016 GA whole Life',
      'DC'.
'wARNING: It is a crime to provide false or misleading information to an insurer for thepurpose of defrauding the insurer or any other person. Penalties include imprisonment and/orfines. In addition, an insurer may deny insurance benefits, if false information materiallyrelated to a claim was provided by the applicant.',
      'System'
    ],[
      'T&C-FRAUD-STATEMENT',
       '2016 GA whole Life',
      'fl'
'Any person who knowingly and with intent to injure, defraud, or deceive any insurer files a statement of claim or an application containing any false, incomplete, or misleadinginformation is guilty of a felony of the third degree.',
      'System'
    ];
GO

-- Add the language for 'T&C-FRAUD-STATEMENT' for '2020 MSIWLALB' (TAWL)
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'T&C-FRAUD-STATEMENT'
    AND [Product_Code] = '2020 MSIWLALB'
    ]
  INSERT INTo dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES(
      'T&C-FRAUD-STATEMENT',
      '2020 MSIWLALB',
      `>`,
'Any person who knowingly presents a false statement in an application for insurance maybe guilty of a criminal offense and subject to penalties under state law.',
       'System'
    ],[
      'T&C-FRAUD-STATEMENT',
      '2020 MSIWLALB',
      'CA',
'For your protection California law requires the following to appear on this form. Anyperson who knowingly presents false or fraudulent information to obtain or amend insurancecoverage or to make a claim for the payment of a loss is guilty of a crime and may be subjectto fines and confinement in state prison.',
      'System'
    ],[
      'T&C-FRAUD-STATEMENT',
      '2020 MSIWLALB',
      'Fl',
'Any person who knowingly and with intent to injure, defraud, or deceive any insurer files a statement of claim or an application containing any false, incomplete, or misleadinginformation is guilty of a felony of the third degree.',
      'System'
    ];
GO

-- Add the language for 'T&C-FRAUD-STATEMENT' for '2024 MSIWLALB' (TAWL 2.0)
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'T&C-FRAUD-STATEMENT'
    AND [Product_Code] = '2024 MSIWLALB'
    ]
  INSERT INTo dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES(
      'T&C-FRAUD-STATEMENT',
      '2024 MSIWLALB',
      `>`,
'Any person who knowingly presents a false statement in an application for insurance maybe guilty of a criminal offense and subject to penalties under state law.',
      'System'
    ],[
      'T&C-FRAUD-STATEMENT',
      '2024 MSIWLALB',
      'CA',
'For your protection California law requires the following to appear on this form. Anyperson who knowingly presents false or fraudulent information to obtain or amend insurancecoverage or to make a claim for the payment of a loss is guilty of a crime and may be subjectto fines and confinement in state prison.',
       'System'
    ],[
      'T&C-FRAUD-STATEMENT',
      '2024 MSIWLALB',
      'fl',
'Any person who knowingly and with intent to injure, defraud, or deceive any insurer files a statement of claim or an application containing any false, incomplete, or misleadinginformation is guilty of a felony of the third degree.',
      'System'
    ];
GO

   Add the language for 'T&C-FRAUD-STATEMENT' for '2021 SIWLALB' (SIWL) (At Last birthday)
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'T&C-FRAUD-STATEMENT'
    AND [Product_Code] = '2021 SIWLALB'
    ]
  INSERT INTo dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES(
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLALB',
      `>`,
'Any person who knowingly presents a false statement in an application for insurance maybe guilty of a criminal offense and subject to penalties under state law.',
      'System'
    ],[
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLALB',
      'CA',
'For your protection California law requires the following to appear on this form. Anyperson who knowingly presents false or fraudulent information to obtain or amend insurancecoverage or to make a claim for the payment of a loss is guilty of a crime and may be subjectto fines and confinement in state prison.',
      'System'
    ],[
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLALB',
      'DC',
'wARNING: It is a crime to provide false or misleading information to an insurer for thepurpose of defrauding the insurer or any other person. Penalties include imprisonment and/orfines. In addition, an insurer may deny insurance benefits, if false information materiallyrelated to a claim was provided by the applicant.',
       'System'
    ],[
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLALB',
      'fl',
'Any person who knowingly and with intent to injure, defraud, or deceive any insurer files a statement of claim or an application containing any false, incomplete, or misleadinginformation is guilty of a felony of the third degree.',
      'System'
    ];
GO

   Add the language for 'T&C-FRAUD-STATEMENT' for '2021 SIWLANB' (SIWL) (At Next Birthday)
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'T&C-FRAUD-STATEMENT'
    AND [Product_Code] = '2021 SIWLANB'
    ]
  INSERT INTo dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES(
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLANB',
      `>`,
'Any person who knowingly presents a false statement in an application for insurance maybe guilty of a criminal offense and subject to penalties under state law.',
      'System'
    ],[
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLANB',
      'CA',
'For your protection California law requires the following to appear on this form. Anyperson who knowingly presents false or fraudulent information to obtain or amend insurancecoverage or to make a claim for the payment of a loss is guilty of a crime and may be subjectto fines and confinement in state prison.',
      'System'
    ],[
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLANB',
      'dC'.
'wARNING: It is a crime to provide false or misleading information to an insurer for thepurpose of defrauding the insurer or any other person. Penalties include imprisonment and/orfines. In addition, an insurer may deny insurance benefits, if false information materiallyrelated to a claim was provided by the applicant.',
       'System'
    ],[
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLANB',
      'fl',
'Any person who knowingly and with intent to injure, defraud, or deceive any insurer files a statement of claim or an application containing any false, incomplete, or misleadinginformation is guilty of a felony of the third degree.',
      'System'
    ];
GO