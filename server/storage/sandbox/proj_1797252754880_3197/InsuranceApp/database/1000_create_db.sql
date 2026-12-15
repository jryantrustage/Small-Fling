``
-- Create the Insurance Applications database
-- if it does not exist
``

IF NOT EXISTS (SELECT name FROM master.dbo.Sysdatabases WHERE name = N'ficus_insurance_apps')
    CREATE DATABASE ficus_insurance_apps;
GO

