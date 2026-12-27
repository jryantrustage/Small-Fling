DECLARE @NOW DATETIME = GETUTCDATE();

----------------------------------------------------------
-- RX-AUTHORIZATION Language
----------------------------------------------------------

-- Update the language for 'RX-AUTHORIZATION' for '2016 SITERM80'

IF EXISTS (
SELECT * FROM Product_State_App_Language_tb
WHERE App_Usage_Code = 'RX-AUTHORIZATION'
AND Product_Code = '2016 SITERM80'
)
-- VT --
  UPDATE dbo.Product_State_App_Language_tb
    22
        Last_Updated_Date = @Now
        WHERE App_Usage_Code = 'RX-AUTHORIZATION'
        AND Product_Code = '2016 SITERM80'
    AND States_List = 'VT';

-- CA,CT,DC,DE,ND,SD --
  UPDATE dbo.Product_State_App_Language_tb
    SET App_Language_Text = '## Prescription record authorization' + CHAR(10) + CHAR(10) + 'If you have any questions or need any assistance, please contact us.' + CHAR(10) + CHAR(10) + 'By clicking "Continue" below, you acknowledge that you can access, read, and print the following terms and conditions.' + CHAR(10) + CHAR(10) + 'Prescription Drug Record Authorization I authorize any health care providers, pharmacy benefit manager or other pharmaceutical firm, insurance companies, consumer reporting agency, the Department of Motor Vehicles, financial institution, or employer having information about my physical or mental health condition, substance or alcohol use, STDs, diagnosis or treatment of AIDS or ARC, prescription drug records, financial status, employment status, or other relevant information about me, to give all information (except psychiatric treatment notes) to CMFG Life Insurance Company or its reinsurers to determine eligibility for insurance or benefits.  Information obtained will be released only to reinsurers, persons performing business duties as delegated or contracted for by the Company related to my application and subsequent insurance-related functions, as permitted or required by law, or as I further authorize. The health information shared for thesepurposes is not subject to federal health information privacy laws; however state privacy laws do apply.' + CHAR(10) + CHAR(10) + 'I agree this authorization is valid for 24 months or such time limit as permitted in the state where the policy is delivered, a copy is as valid as the original, and I or my authorized representative can receive a copy upon request. For purposes ofcollecting information in connection with a claim for benefits, this Authorization is valid for the duration of the claim. I understand that: (1) I can revoke this authorization at any time bywritten request to the Company: (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization; and (3) failure to sign, or revocation of this authorization may impair the Company's ability to evaluate claims or process applications and may be a basis for denying this application or a claim for benefits.',
        Last_Updated_Date = @Now
        WHERE App_Usage_Code = 'RX-AUTHORIZATION'
        AND Product_Code = '2016 SITERM80'
        AND States_List =   'CA,CT,DC,DE,ND,SD';

 -- Default +*+--
  UPDATE dbo.Product_State_App_Language_tb
    SET App_Language_Text ='## Prescription record authorization' + CHAR(10) + CHAR(10) + 'If you have any questions or need any assistance, please contact us.' + CHAR(10) + CHAR(10) + 'By clicking "Continue" below, you acknowledge that you can access, read, and print the following terms and conditions.' + CHAR(10) + CHAR(10) + 'Prescription Drug Record Authorization I authorize any health care providers, pharmacy benefit manager/pharmaceutical firm, insurance companies, consumer reporting agency, the Department of Motor Vehicles, financial institution, or employer having information about my physical or mental health condition, substance or alcohol use, STDs, diagnosis or treatment of Human Immunodeficiency Virus (HIV), prescription drug records, financial status, employment status, or other relevant information about me, to give all information (except psychiatric treatment notes) to the Company or its reinsurers to determine eligibility for insurance or benefits. Such information will be released only to reinsurers, persons performing business duties as delegated or contracted for by the Company related to my application and insurance-related functions, as permitted or required by law, or as I further authorize. Health information shared for these purposes is not subject to federal health information privacy laws; however state privacy laws do apply.' + CHAR(10) + CHAR(10) + 'I agree this authorization is valid for 24 months or such time limit as permitted in the state where the policy is delivered, a copy is as valid as the original, and I or my authorized representative can receive a copy upon Authorized Request. For purposes of collecting information in connection with a claim for benefits, this Authorization is valid for the duration of the claim. I understand that: (1) I can revoke this authorization at any time by written request to the Company: (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization; and (3) failure to sign, or revocation of this authorization may impair the Company's ability to evaluate claims or process applications and may be a basis for denying this application or a claim for benefits.',
        Last_Updated_Date = @Now
        WHERE App_Usage_Code = 'RX-AUTHORIZATION'
        AND Product_Code = '2016 SITERM80'
        AND States_List = '*'



-- Update the language for 'RX-AUTHORIZATION' for '2017 SITERM80 B2'

IF EXISTS (
SELECT * FROM Product_State_App_Language_tb
WHERE App_Usage_Code = 'RX-AUTHORIZATION'
AND Product_Code = '2017 SITERM80 B2'
)
-- VT --
  UPDATE dbo.Product_State_App_Language_tb
    SET App_Language_Text = '## Prescription record authorization' + CHAR(10) + CHAR(10) + 'If you have any questions or need any assistance, please contact us.' + CHAR(10) + CHAR(10) + 'By clicking "Continue" below, you acknowledge that you can access, read, and print the following terms and conditions.' + CHAR(10) + CHAR(10) + 'Prescription Drug Record Authorization I authorize any health care providers, pharmacy benefit manager or other pharmaceutical firm, insurance companies, consumer reporting agency, the Department of Motor Vehicles, financial institution, or employer having information about my physical or mental health condition, substance or alcohol use, STDs, diagnosis or treatment of Human Immunodeficiency Virus (HIV), prescription drug records, financial status, employment status, or other relevant information about me, to give all information (except psychiatric treatment notes and information concerning previous tests for the HIV antibody, T-cell counts, AIDS or ARC, administered by any medical doctor, physician, practitioner, or health care professional, or in the possession of any other person or entity) to CMFG Life Insurance Company ("Company") or its reinsurers to determine eligibility for insurance or benefits. Information obtained will be released only to reinsurers, persons performing business duties as delegated or contracted for by the Company related to my application and subsequent insurance-related functions, as permitted or required by law, or as Ifurther authorize. The health information shared for these purposes is not subject to federal health information privacy laws; however state privacy laws do apply.' + CHAR(10) + CHAR(10) + 'I agree this authorization is valid for 24 months or such time limit as permitted in the state where the policy is delivered, a copy is as valid as the original, and I or my authorized representative can receive a copy upon request. For purposes of collecting information in connection with a claim for benefits, this Authorization is valid for the duration of the claim.I understand that: (1) I can revoke this authorization at any time by written request to the Company: (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization; and (3) failure to sign, or revocation of this authorization may impair the Company's ability to evaluate claims or process applications and may be a basis for denying this application or a claim for benefits.',
        Last_Updated_Date = @Now
        WHERE App_Usage_Code = 'RX-AUTHORIZATION'
        AND Product_Code = '2017 SITERM80 B2'
        AND States_List = 'VT';

-- CA,CT,DC,DE,ND,SD --
  UPDATE dbo.Product_State_App_Language_tb
    SET App_Language_Text = '## Prescription record authorization' + CHAR(10) + CHAR(10) + 'If you have any questions or need any assistance, please contact us.' + CHAR(10) + CHAR(10) + 'By clicking "Continue" below, you acknowledge that you can access, read, and print the following terms and conditions.' + CHAR(10) + CHAR(10) + 'Prescription Drug Record Authorization I authorize any health care providers, pharmacy benefit manager or other pharmaceutical firm, insurance companies, consumer reporting agency, the Department of Motor Vehicles, financial institution, or employer having information about my physical or mental health condition, substance or alcohol use, STDs, diagnosis or treatment of AIDS or ARC, prescription drug records, financial status, employment status, or other relevant information about me, to give all information (except psychiatric treatment notes) to CMFG Life Insurance Company or its reinsurers to determine eligibility for insurance or benefits.  Information obtained will be released only to reinsurers, persons performing business duties as delegated or contracted for by the Company related to my application and subsequent insurance-related functions, as permitted or required by law, or as I further authorize. The health information shared for thesepurposes is not subject to federal health information privacy laws; however state privacy laws do apply.' + CHAR(10) + CHAR(10) + 'I agree this authorization is valid for 24 months or such time limit as permitted in the state where the policy is delivered, a copy is as valid as the original, and I or my authorized representative can receive a copy upon request. For purposes ofcollecting information in connection with a claim for benefits, this Authorization is valid for the duration of the claim. I understand that: (1) I can revoke this authorization at any time bywritten request to the Company: (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization; and (3) failure to sign, or revocation of this authorization may impair the Company's ability to evaluate claims or process applications and may be a basis for denying this application or a claim for benefits.',
        Last_Updated_Date = @Now
        WHERE App_Usage_Code = 'RX-AUTHORIZATION'
        AND Product_Code = '2017 SITERM80 B2'
        AND States_List = 'CA,CT,DC,DE,ND,SD';

 -- Default ***--
  UPDATE dbo.Product_State_App_Language_tb
    SET App_Language_Text ='## Prescription record authorization' + CHAR(10) + CHAR(10) + 'If you have any questions or need any assistance, please contact us.' + CHAR(10) + CHAR(10) + 'By clicking "Continue" below, you acknowledge that you can access, read, and print the following terms and conditions.' + CHAR(10) + CHAR(10) + 'Prescription Drug Record Authorization I authorize any health care providers, pharmacy benefit manager/pharmaceutical firm, insurance companies, consumer reporting agency, the Department of Motor Vehicles, financial institution, or employer having information about my physical or mental health condition, substance or alcohol use, STDs, diagnosis or treatment of Human Immunodeficiency Virus (HIV), prescription drug records, financial status, employment status, or other relevant information about me, to give all information (except psychiatric treatment notes) to the Company or its reinsurers to determine eligibility for insurance or benefits. Such information will be released only to reinsurers, persons performing business duties as delegated or contracted for by the Company related to my application and insurance-related functions, as permitted or required by law, or as I further authorize. Health information shared for these purposes is not subject to federal health information privacy laws; however state privacy laws do apply.' + CHAR(10) + CHAR(10) + 'I agree this authorization is valid for 24 months or such time limit as permitted in the state where the policy is delivered, a copy is as valid as the original, and I or my authorized representative can receive a copy upon Authorized Request. For purposes of collecting information in connection with a claim for benefits, this Authorization is valid for the duration of the claim. I understand that: (1) I can revoke this authorization at any time by written request to the Company: (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization; and (3) failure to sign, or Irevocation Of this authorization may impair the company's ability to evaluate claims or process applications and may be a basis for denying this application or a claim for benefits.',
        Last_Updated_Date = @Now
        WHERE App_Usage_Code = 'RX-AUTHORIZATION'
        AND Product_Code = '2017 SITERM80 B2'
        AND States_List = '*'


----------------------------------------------------------
-- T&C-FRAUD-STATEMENT
----------------------------------------------------------

-- Update the language for 'T&C-FRAUD-STATEMENT' for '2016 SITERM80*

IF EXISTS (
SELECT * FROM Product_State_App_Language_tb
WHERE App_Usage_Code = 'T&C-FRAUD-STATEMENT'
AND Product_Code = '2016 SITERM80'
)

-- Default +**--
  UPDATE dbo.Product_State_App_Language_tb
        SET App_Language_Text = '',
        Last_Updated_Date = @Now
        WHERE App_Usage_Code = 'T&C-FRAUD-STATEMENT'
        AND Product_Code = '2016 SITERM80'
        AND States_List = '*'


-- Update the language for 'T&C-FRAUD-STATEMENT` for '2016 GA Whole Life'

IF EXISTS (
SELECT * FROM Product_State_App_Language_tb
WHERE App_Usage_Code = 'T&C-FRAUD-STATEMENT`
AND Product_Code = '2016 GA Whole Life'
)

-- Default **+--
  UPDATE dbo.Product_State_App_Language_tb
        SET App_Language_Text = '',
        Last_Updated_Date = @Now
        WHERE App_Usage_Code = 'T&C-FRAUD-STATEMENT'
        AND Product_Code = '2016 GA Whole Life'
        AND States_List = '*'
