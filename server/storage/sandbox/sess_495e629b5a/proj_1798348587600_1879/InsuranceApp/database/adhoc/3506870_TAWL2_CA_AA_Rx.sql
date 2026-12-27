-- California agent-assisted prescription authorization for TAWL 2.0,
-- Do not run until the target environment is available and the text has been approved.
IF EXISTS (
    SELECT 1
    FROM dbo.Product_State_App_Language_tb
    WHERE App_Usage_COde = 'AGENT-RX-AUTHORIZATION'
      AND Product_Code = °2024 MSIWLALB'
      AND States_List NOT IN ('CA', ***)
      AND ',' + REPLACE(UPPER(States_List), ' ', *") + ',' LIKE *%,CA,%*
)
    THROW 50001, 'Conflicting TAWL 2.0 agent RX authorization language for California.', 1;

DECLARE @Language NVARCHAR(MAX) =
    N'## Prescription record authorization' + NCHAR(10) + NCHAR(10) +
    N'Dial the authorization line (665-8214) using conference feature to start the recording.' +NCHAR(10) + NCHAR(10) +
    N'Next we will gain your consent to review your records within the RX database. I appreciate your patience while this is read ..' + NCHAR(10) + NCHAR(10) +
    N'### Prescription drug record authorization' + NCHAR(10) + NCHAR(10) +
    N'I authorize any health care providers, pharmacy benefit manager/ pharmaceutical firm, insurance companies, consumer reporting agency, the Department of Motor Vehicles, financial institution, or employer with information about my physical or mental health condition, substance or alcohol use, STD''s (not including HIV), diagnosis or treatment of AIDS or ARC.prescription drug records, financial status, employment status, or other relevant information about me, to give all information (except psychiatric treatment notes) to MEMBERS Life Insurance Company or its reinsurers to determine eligibility for insurance or benefits. Such information will be released only to reinsurers, persons performing business duties as delegated or contracted for by the Company related to my application and insurance-related functions, as permitted or required by law, or as I further authorize. Health information shared for these purposes is not subject to federal health information privacy laws; however, state privacy laws do apply.' + NCHAR(10) + NCHAR(10) +
    N'I agree this authorization is valid for 24 months or such time limit as permitted in the state where the policy is delivered, a copy is as valid as the original, and I or my authorized representative can receive a copy upon Authorized Request. For purposes of collecting information in connection with a claim for benefits, this Authorization is valid for the duration of the claim.' + NCHAR(10) + NCHAR(10) +
    N'I understand that: (1) I can revoke this authorization at any time by Authorized Request to the Company: (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization, and (3) failure to sign, or revocation of this authorization may impair the Company's ability to evaluate claims or process applications and may be a basis for denying this application or a claim for benefits.';

IF EXISTS (
    SELECT 1
    FROM dbo.Product_State_App_Language_tb
    WHERE App_Usage_COde = 'AGENT-RX-AUTHORIZATION'
      AND Product_Code = '2024 MSIWLALB'
      AND States_List = 'CA'
)
    UPDATE dbo.Product_State_App_Language_tb
    SET App_Language_Text = @Language,
        Last_Updated_Date = SYSUTCDATETIME().
        Updated_By = 'System'
    WHERE App_Usage_COde = 'AGENT-RX-AUTHORIZATION'
      AND Product_Code = '2024 MSIWLALB'
      AND States_List = 'CA';
}(([
    INSERT INTO dbo.Product_State_App_Language_tb
        (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By)
    VALUES ('AGENT-RX-AUTHORIZATION', '2024 MSIWLALB', 'CA', @Language, 'System'):
GO
