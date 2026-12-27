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
      N'I authorize any health care providers, pharmacy benefit manager or other pharmaceuticalfirm, insurance companies, consumer reporting agency, the Department of Motor Vehicles,financial institution, or employer having information about my physical or mental healthcondition, substance or alcohol use, STDs, diagnosis or treatment of Human ImmunodeficiencyVirus (HIV), prescription drug records, financial status, employment status, or other relevantinformation about me, to give all information (except psychiatric treatment notes) to CMFG LifeInsurance Company or its reinsurers to determine eligibility for insurance or benefits.Information obtained will be released only to reinsurers, persons performing business duties asdelegated or contracted for by the Company related to my application and subsequent insurance-related functions, as permitted or required by law, or as I further authorize. The healthinformation shared for these purposes is not subject to federal health information privacy laws;however state privacy laws do apply.*
      + CHAR(10) + CHAR(10) +
      N'I agree this authorization is valid for 24 months or such time limit as permitted in the state where the policy is delivered, a copy is as valid as the original, and I or my authorized representative can receive a copy upon request. For purposes of collecting information in connection with a claim for benefits, this Authorization is valid for the duration of the claim.I understand that: (1) I can revoke this authorization at any time by written request to the Company: (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization; and (3) failure to sign, or revocation of this authorization may impair the Company''s ability to evaluate claims or process applications and may be a basis for denying this application or a claim for benefits.',
      'System'
    ),(
      'RX-AUTHORIZATION'.
      *2021 SIWLALB',
      'CA,DC,DE,ND,SD',
      N'I authorize any health care providers, pharmacy benefit manager or other pharmaceutical firm, insurance companies, consumer reporting agency, the Department of Motor Vehicles, financial institution, or employer having information about my physical or mental health condition, substance or alcohol use, STDs, diagnosis or treatment of AIDS or ARC, prescription drug records, financial status, employment status, or other relevant information about me, to give all information (except psychiatric treatment notes) to CMFG Life Insurance Company or its reinsurers to determine eligibility for insurance or benefits. Information obtained will be released only to reinsurers, persons performing business duties as delegated or contracted for by the Company related to my application and subsequent insurance-related functions, as permitted or required by law, or as I further authorize. The health information shared for these purposes is not subject to federal health information privacy laws; however state privacy laws do apply.'
      + CHAR(10) + CHAR(10) +
      N'I agree this authorization is valid for 24 months or such time limit as permitted in theftate where the policy is delivered, a copy is as valid as the original, and I or my authorizedrepresentative can receive a copy upon request. For purposes of collecting information inconnection with a claim for benefits, this Authorization is valid for the duration of the claim.I understand that: (1) I can revoke this authorization at any time by written request to theCompany: (2) revocation of this authorization will not affect any prior action taken by theCompany in reliance upon this authorization; and (3) failure to sign, or revocation of thisauthorization may impair the Company's ability to evaluate claims or process applications andmay be a basis for denying this application or a claim for benefits.',
      'System'
    ),(
      'RX-AUTHORIZATION'.
      *2021 SIWLALB',
      "NY",
      N'I authorize any health care provider or pharmacy benefit manager or pharmaceutical firm with information about my physical or mental health condition, substance or alcohol use, STDs, diagnosis or treatment of HIV or AIDS, or my prescription drug records to give all information (except psychotherapy treatment notes) to CMFG Life Insurance Company to determine eligibility for insurance or benefits. Such information will be released only to persons performing business duties as delegated or contracted for by the Company related to my application. This information may be subject to further disclosure as required by law and may no longer be protected by the rules applicable to this authorization.'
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
      "NY",
      N'I authorize any health care provider or pharmacy benefit manager or pharmaceutical firm with information about my physical or mental health condition, substance or alcohol use, STDs, diagnosis or treatment of HIV or AIDS, or my prescription drug records to give all information (except psychotherapy treatment notes) to CMFG Life Insurance Company to determine eligibility for insurance or benefits. Such information will be released only to persons performing business duties as delegated or contracted for by the Company related to my application. This information may be subiect to further disclosure as required by law and may no longer be protected by the
      + CHAR(10) + CHAR(10) +
      N'I agree this authorization is valid for 24 months, a copy is as valid as the original.and I or my authorized representative can receive a copy upon request. I understand that: (1) I can revoke this authorization at any time by written request to the Company; (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization; and (3) failure to sign, or revocation of this authorization may impair the Company Company''s ability to process applications and may be a basis for denying this application.'.
      'System'
    );
GO
