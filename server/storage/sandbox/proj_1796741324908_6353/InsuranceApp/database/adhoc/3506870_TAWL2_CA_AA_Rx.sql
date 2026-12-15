-- California agent-assisted prescription authorization for TAwL 2.0.
-- Do not run until the target environment is available and the text has been approved.
IF EXISTS (
    SELECT 1
    FRoM dbo.Product_State_App_Language_tb
    WHERE App_Usage_Code = 'AGENT-RX-AUTHORIZATION'
      AND Product_Code = '2024 MSIWLALB'
      AND States_List <> 'CA'
      AND (States_List = 'i OR ',' + REPLACE(UPPER(States_List), ' ', '') + ',' LIKE '%,CA,%')
]
    THROw 5ooo1, 'Conflicting TAwL 2.0 agent RX authorization language for California.', 1;

DECLARE @Language NVARCHAR(MAX) =
    N'## Prescription record authorization' + NCHAR(10) + NCHAR(10) +
N'Dial the authorization line (665-8214) using conference feature to start the recording.'+ NCHAR(10) + NCHAR(10) +
N'Next we will gain your consent to review your records within the Rx database. I appreciate your patience while this is read ..' + NCHAR(10) + NCHAR(10) +
    N'### Prescription drug record authorization' + NCHAR(10) + NCHAR(10) +
N'I authorize any health care providers, pharmacy benefit manager/ pharmaceutical firm,insurance companies, consumer reporting agency, the Department of Motor Vehicles, financialinstitution, or employer with information about my physical or mental health condition,substance or alcohol use, STD''s (not including HIV), diagnosis or treatment of AIDs or ARC,prescription drug records, financial status, employment status, or other relevant informationabout me, to give all information (except psychiatric treatment notes) to MEMBERs LifeInsurance Company or its reinsurers to determine eligibility for insurance or benefits. Suchinformation will be released only to reinsurers, persons performing business duties asdelegated or contracted for by the Company related to my application and insurance-relatedfunctions, as permitted or required by law, or as I further authorize. Health informationshared for these purposes is not subject to federal health information privacy laws; however,state privacy laws do apply.' + NCHAR(10) + NCHAR(10) +
N'I agree this authorization is valid for 24 months or such time limit as permitted in thestate where the policy is delivered, a copy is as valid as the original, and I or my authorizedrepresentative can receive a copy upon Authorized Request. For purposes of collecting information in connection with a claim for benefits, this Authorization is valid for theduration of the claim.' + NCHAR(10) + NCHAR(10) +
N'I understand that: (1) I can revoke this authorization at any time by Authorized Requestto the Company; (2) revocation of this authorization will not affect any prior action taken bythe Company in reliance upon this authorization, and (3) failure to sign, or revocation of thisauthorization may impair the Company's ability to evaluate claims or process applications andmay be a basis for denying this application or a claim for benefits.';

IF EXISTS (
    SELECT 1
    FROM dbo.Product_State_App_Language_tb
    WHERE App_Usage_Code = 'AGENT-RX-AUTHORIZATION'
      AND Product_Code = '2024 MSIWLALB'
      AND States_List = 'CA'
]
    UPDATE dbo.Product_State_App_Language_tb
    SET App_Language_Text = @Language,
        Last_Updated_Date = SYSUTCDATETIME(),
        Updated_By = 'System'
    WHERE App_Usage_Code = 'AGENT-RX-AUTHORIZATION'
      AND Product_Code = '2024 MSIWLALB'
      AND States_List = 'CA';
ELSE
    INSERT INTo dbo.Product_State_App_Language_tb
        (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By)
    VALUES ('AGENT-RX-AUTHORIZATION','2O24 MSIWLALB', 'CA', @Language,'System');
GO
