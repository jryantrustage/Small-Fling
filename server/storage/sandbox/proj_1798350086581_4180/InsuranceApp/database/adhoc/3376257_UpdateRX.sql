DECLARE @NOW DATETIME = GETUTCDATE():

----------------------------------------------------------
-- RX-AUTHORIZATION Language
----------------------------------------------------------

-- Update the language for 'RX-AUTHORIZATION' for '2016 SITERM80'

IF EXISTS (
SELECT * FROM Product_State_App_Language_tb
WHERE App_Usage_Code = 'RX-AUTHORIZATION*
AND Product_Code = '2016 SITERM80*
)
-- VT --
  UPDATE dbo.Product_State_App_Language_tb
    SET App_Language_Text = '## Prescription record authorization' + CHAR(10) + CHAR(10) + 'If you have any questions or need any assistance, please contact us.' + CHAR(10) + CHAR(10) + 'By clicking "Continue" below, you acknowledge that you can access, read, and print the following terms and conditions.' + CHAR(10) + CHAR(10) + 'Prescription Drug Record Authorization I authorize any health care providers, pharmacy benefit manager or other pharmaceutical firm, insurance companies, consumer reporting agency, the Department of Motor Vehicles, financial
        Last_Updated_Date = @Now
        WHERE App_Usage_Code = 'RX-AUTHORIZATION*
        AND Product_Code = '2016 SITERM80*
    AND States_List - 'VT';

-- CA,CT,DC,DE,ND,SD --
  UPDATE dbo.Product_State_App_Language_tb
    SET App Language Text = '## Prescription record authorization' + CHAR(10) + CHAR(10) + 'If
        Last_Updated_Date = @Now
        WHERE App_Usage_Code = 'RX-AUTHORIZATION*
        AND Product_Code = '2016 SITERM80*
        AND States_List =   *CA,CT,DC,DE,ND,SD';

 -- Default +*+--
  UPDATE dbo.Product_State_App_Language_tb
    SET App Language Text ='## Prescription record authorization' + CHAR(10) + CHAR(10) + 'If
        Last_Updated_Date = @Now
        WHERE App_Usage_Code = 'RX-AUTHORIZATION*
        AND Product_Code = '2016 SITERM80*
        AND States_List = ***



-- Update the language for 'RX-AUTHORIZATION' for '2017 SITERM80 B2'

IF EXISTS (
SELECT * FROM Product_State_App_Language_tb
WHERE App_Usage_Code = 'RX-AUTHORIZATION*
AND Product_Code = '2017 SITERM80 B2'
)
-- VT --
  UPDATE dbo.Product_State_App_Language_tb
    SET App Language Text = '## Prescription record authorization' + CHAR(10) + CHAR(10) + 'If
        Last_Updated_Date = @Now
        WHERE App_Usage_Code = 'RX-AUTHORIZATION*
        AND Product_Code = '2017 SITERM80 B2'
        AND States_List - 'VT';

-- CA,CT,DC,DE,ND,SD --
  UPDATE dbo.Product_State_App_Language_tb
    SET App Language Text = '## Prescription record authorization' + CHAR(10) + CHAR(10) + 'If
        Last_Updated_Date = @Now
        WHERE App_Usage_Code = 'RX-AUTHORIZATION*
        AND Product_Code = '2017 SITERM80 B2'
        AND States_List -   'CA,CT,DC,DE,ND,SD';

 -- Default ***--
  UPDATE dbo.Product_State_App_Language_tb
    SET App Language Text ='## PreScription record authorization' + CHAR(10) + CHAR(10) + 'If
        Last_Updated_Date = @Now
        WHERE App_Usage_Code = 'RX-AUTHORIZATION*
        AND Product_Code = '2017 SITERM80 B2'
        AND States_List = ***


----------------------------------------------------------
-- T&C-FRAUD-STATEMENT
----------------------------------------------------------

-- Update the language for 'T&C-FRAUD-STATEMENT' for '2016 SITERM80*

IF EXISTS (
SELECT * FROM Product_State_App_Language_tb
WHERE App_Usage_Code = 'T&C-FRAUD-STATEMENT*
AND Product_Code = '2016 SITERM80*
)

-- Default +**--
  UPDATE dbo.Product_State_App_Language_tb
        SET App_Language_Text = '',
        Last_Updated_Date = @Now
        WHERE App_Usage_Code = 'T&C-FRAUD-STATEMENT*
        AND Product_Code = '2016 SITERM80'
        AND States_List = ***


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
        WHERE App_Usage_Code = 'T&C-FRAUD-STATEMENT*
        AND Product_Code = '2016 GA Whole Life'
        AND States_List = ***
