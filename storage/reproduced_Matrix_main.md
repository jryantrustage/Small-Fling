"text\": \"Chronic Disorder of the Brain or Spinal Nerve\",\r\n \"includestates\":
I"FL\",\rIn I"answerType\": \"check\",\r\n I"displayorder\": 6,Ir\n
I"gacode\": 1"Hco9\"\r\n ,irin irin I"codel" :
\"Medicalchk_ChronicDepression\",\r\n I"questionType\": \"component\",\r\n
"parentCode\": \"Medical\",\r\n\"text\": \"Chronic Depression\",\r\n
"includestates\": \"F\",\r\n\"answerType\": \"check\",\r\n\"displayorder\":
,\r\n\"gaCode\":\"Hc1o\"\r\n},\r\n{\r\n\"code\":"MedicalChk_ChronicLiver\",\r\n\"questionType\": \"component\",\r\n"parentCodel": \"Medicall",\r\n \"text\": \"Chronic Liver Disease\",\r\n"includestates\":\"FL\",\r\n\"answerType\":\"check\",\r\n\"displayorder\":
,irin I"gaCode\":1"Hco8\"\rin ,Irin rin I"codel":
\"MedicalChk_ChronicKidney\",\r\n I"questionType\": I"component\",\r\n
"parentCode\": \"Medical\",\r\n\"text\": \"Chronic Kidney Disease\l",\r\n
I"component\",IrIn \"parentCode\":\"Medical\",\r\n \"text\": \"Alcohol or Drug
Abusel",Ir\n \"includestates\":\"*\", irin I"excludestates\":\"Fl\",IrIn
\"answerType\": \"check\", Ir\n I"displayorder\": 7,Ir\n I"gaCode\":\"Hco7\"\r\n
,\r\n{\r\n\"code\": \"MedicalChk_ChronicLiver\",\r\n\"questionType\":
I"componentI",IrIn "parentCode\": \"Medical\",Ir\n \"text\": \"chronic Liver
Diseasel",Irin I"includestates\": \"*\",IrIn I"excludestates\":\"Fl\",Ir\n
\"answerType\": \"check\", Ir\n I"displayorder\": 8,Ir\n I"gacode\": I"Hco8\"\rin
,irin irin \"code\":\"MedicalChk_ChronicKidney\",\r\n I"questionType\" :
I"component\",Ir\n I"parentCode\": \"Medicall",Ir\n \"text\": \"Chronic Kidney
Diseasel",Irin \"includestates\": \"*}",\r\n I"excludestatesl":\"Fl\",\r\n
I"answerType\": \"check\", \r\n I"displayorder\": 9,Ir\n "gacode\":1"Hc11\"\r\n
},Irin irin \"code\":\"Medicalchk_ChronicDepression\",\r\n \"questionType\":


      "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
      "_exporter_id":"31279195"
  },
  "item":[
      {
          "name": "V1",
          "item":[
              {
                  "name": "Life",
                  "item":[
                      {
                          "name": "Generate Quote",
                          "request": {
                               "method":"PosT",
                               "header":[],
                               "body": {
                                   "mode": "raw",
                                   "raw": "{\r\n \"productCode\": \"2016 SITERM80\",\r\n
                                     "options": {
                                         "raw": {
                                             "language": "json"
                                         }
                                     }
                                },
                                 'url": {
                                     "raw": "{{ipaHost}}{{servicePath}}/v1/life/generate-quote",
                                     "host":[
                                         "{{ipaHost}{{servicePath}}"
                                     ],
                                     "path":[
                                         "vi".
                                         "life",
                                         "generate-quote"
                                     ]
                                }
                            },
                             "response": []
                        }
                    ]
                },
                {
                    "name":"Internal",
                    "item":[
                        {
                             "name": "Clear Health Questions Cache",
                             "request": {
                                 "method": "PosT",
                                 "header":[],
                                 "url":{
"raw": "{{ipaHost}}{{servicePath}}/v1/internal/clear-health-questions-cache",
                                     "host":[
                                         "{{ipaHost}}{{servicePath}}"
                                     ],
                                     "path":[
                                         "vi".
                                         "internal",
                                         "clear-health-questions-cache"
                                     ]
                                },
                                 "description": "### Effected TablelnlnThis will clear the cache
from the 'Product_Health_Questions_Cache_tb' table."
                             "response": [
                                {
                                     "name": "Success",
                                     "originalRequest": {
                                         "method": "PosT",
                                         "header":[],
                                         "url":{
"raw": "{{ipaHost}}{{servicePath}}/v1/internal/clear-health-questions-cache",
                                             "host":[
                                                 "{{ipaHost}}{{servicePath}}"
                                             ],
                                             "path":[
                                                 ``>;``,
                                                 "internal",
                                                 "clear-health-questions-cache"
                                             ]
                                         }
                                     },
                                     "status": "ok",
                                     "code": 200,
                                     "_postman_previewlanguage": "json",
                                     "header":[
                                         {
                                             "key": "Content-Type",
                                             "value": "application/json",
                                             "description": "",
                                             "type": "text"
                                         }
                                     ],
                                     "cookie":[
                                         {
                                             "expires": "Invalid Date"
                                         }
                                     ],
"body": "{\r\n\"result\": {\r\n \"code\": O,\r\n\"message\": \"Success\",\r\n"apiVer\": \"1.O.o\",\r\n \"correlationId\": \" {{$guid}}\",\r\n\"errors\":[}\r\n},\r\n\"payload\": \"Deleted {{$randomInt}} records\"\rin}"
                                }
                             ]
                        },
                        {
                             "name": "Clear Financial Institution Cache",
                             "request": {
                                 "method": "POST",
                                 "header":[],
                                 "url":{
"raw": "{{ipaHost}}{{servicePath}}/v1/internal/clear-fi-cache",
                                     "host":[
                                         "{{ipaHost}{{servicePath}}"
                                     ],
                                     "path":[
                                         "vi".
                                         "internal",
                                         "clear-fi-cache"
                                     ]
                                },
"description": "### Effected TablelnlnThis will clear data from the ‘dbo.Financial_Institution_tb' table"
                            },
                             "response": [
                                {
                                     "name": "Success",
                                     "originalRequest":{
                                         "method": "PoST",
                                         "header":[],
                                         "url":{
"raw": "{{ipaHost}}{{servicePath}}/v1/internal/clear-fi-cache",
                                             "host":[
                                                 "{{ipaHost}}{{servicePath}}"
                                             ],
                                             "path":[
                                                 "vi".
                                                 "internal",
                                                 "clear-fi-cache"
                                             ]
                                         }
                                     },
                                     "status": "ok",
                                     "code": 200,
                                     "_postman_previewlanguage": "json",
                                     "header":[
                                         {
                                             "key": "Content-Type",
                                             "value": "application/json",
                                             "description": "",
                                             "type": "text"
                                         }
                                     ],
                                     "cookie":[],
"body": "{\n \"result\": {in \"code\": ,In\"message\": \"Success\",\n\"apiVer\": \"1.0.o\",In {"correlationId\": \" {{$guid}}\",\n"errors\":[}\n,\n\"payload\":\"Deleted {{$randomInt}} records\"\n}"
                                }
                             ]
                        },
                        {
                             "name": "Clear Organization Cache",
                             "request": {
                                 "method": "PosT",
                                 "header":[],
                                 "url":{
"raw": "{{ipaHost}}{{servicePath}}/v1/internal/clear-org-cache",
                                     "host":[
                                         "{{ipaHost}}{{servicePath}}"
                                     ],
                                     "path":[
                                         "vi".
                                         "internal",
                                         "clear-org-cache"
                                     ]
                                }
                            },
                             "response": [
                                {
                                     "name": "Success",
                                     "originalRequest": {
                                         "method": "POST",
                                         "header":[],
                                         "url":{
"raw": "{{ipaHost}}{{servicePath}}/v1/internal/clear-fi-cache",
                                             "host":[
                                                 "{{ipaHost}}{{servicePath}}"
                                             ],
                                             "path":[
                                                 "vi".
                                                 "internal",
                                                 "clear-fi-cache"
                                             ]
                                         }
                                     },
                                     "status": "ok",
                                     "code": 200,
                                     "_postman_previewlanguage": "json",
                                     "header":[
                                         {
                                             "key": "Content-Type",
                                             "value": "application/json",
                                             "description": "",
                                             "type": "text"
                                         }
                                     ],
                                     "cookie":[],
"body": "{\n \"result\": {in \"code\": ,In\"message\": \"success\",\n\"apiVer\": \"1.0.o\",In \"correlationId\": \" {{$guid}}\",\n"errors\":[}\n,\n\"payload\":\"Deleted {{$randomInt}} records\"\n}"
                                }
                             ]
                        },
                        {
                             "name": "Set Mock Health Questions",
                             "request": {
                                 "method": "PosT",
                                 "header": [],
                                 "body": {
                                     "mode": "raw",
                                     "raw": "[\r\n{\r\n\"code\": \"Retirement\",\r\n
     \"questionType\": \"primary\",\r\n \"text\": \"Are you unable to work or perform
normal activities due to a chronic illness or permanent injury?\",IrIn \"includestates\":
\"*\",\r\n\"answerType\": \"yes-no\",\r\n\"displayorder\": 1,\r\n
\"gaCode\": \"Work\"\r\n},\r\n{\r\n"code\":\"Medical\",\r\n
\"questionType\": \"primary\",\r\n \"text\": \"Have you, within the past 5 years, been
treated for or diagnosed by a medical professional with the following:l",Irln
\"includestates\": \"*\",\r\n\"excludestates\": \"vT\",\r\n \"answerType\": \"yes-
no\",\r\n\"displayorder\": 2,\r\n"gaCode\":\"Specifics\"\r\n},\r\n{\r\n
       \"code\": \"Medical\",\r\n\"questionType\":\"primary\",\r\n\"text\":
I"Have you, within the past 5 years, been treated or diagnosed by a licensed physician with the
"component\",\r\n\"parentCode\": \"Medical\",\r\n\"text\": \"Chronic epression\",\r\n\"includestates\": \"*\",\r\n\"excludestates\": \"FL\",\r\n\"answerType\": \"check\",\r\n\"displayOrder\": 10,\r\n\"gaCode\": \"Hc1o\"\r\n},\r\n{\r\n\"code\":\"Medicalchk_MentalDisorder\",\r\n\"questionType\":"component\",\r\n\"parentCode\": \"Medical\",\r\n\"text\": \"Mental isorder\",\r\n\"includestates\": \"*\",\r\n\"excludestates\": \"F\",\r\n"answerType\": \"check\",\r\n\"displayrder\": 11,\r\n\"gaCode\":\"Hco6\"\r\n},\r\n{\r\n\"code\":\"MedicalChk_ChronicLung\",\r\n\"questionType\":"component\",\r\n\"parentCode\": \"Medical\",\r\n\"text\": \"Chronic Lung ondition \",\r\n\"includestates\": \"*\",\r\n\"excludestates\": \"FL\",\r\n\"answerType\": \"check\",\r\n\"displayOrder\": 12,\r\n\"gaCode\": \"Hc12\"\r\n},\r\n{\r\n\"code\":\"Medicalchk_Diabetes\",\r\n\"questionType\":"component\",\r\n\"parentCode\": \"Medical\",\r\n\"text\": \"Diabetes requiring nsulin\",\r\n\"includestates\":\"FL\",\r\n\"answerType\":\"check\",\r\n"displayorder\": 1,\r\n\"gaCode\": \"Hco4\"\r\n},\r\n{\r\n\"code\": "Medicalchk_Cancer\", \r\n\"questionType\": \"component\",\r\n\"parentCode\": "Medical\",\r\n\"text\": \"Cancer (except basal cell)\",\r\n\"includestates\": "FL\",\r\n\"answerType\": \"check\",\r\n\"displayorder\": 2,\r\n"gaCode\":\"Hco2\"\r\n,\r\n{\r\n\"code\": \"MedicalChk_HeartDisease\",\r\n\"questionType\": \"component\",\r\n\"parentCode\": \"Medical\",\r\n\"text\": "Heart Disease/ Condition (except high blood pressure)\", \r\n\"includestates\": "FL\",\r\n\"answerType\": \"check\",\r\n\"displayorder\": 3,\r\n