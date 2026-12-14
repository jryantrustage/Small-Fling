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
\"gaCode\": \"Hco5\"\r\n},\r\n{\r\n\"code\":\"MedicalChk_AlcoholDrug\",\r\n\"questionType\": \"component\",\r\n\"parentCode\": \"Medical\",\r\n\"text\": \"Alcohol or Drug Abuse\l",\r\n\"includestates\": \"FL\",\r\n\"answerType\": \"check\",\r\n"displayorder\":4,\r\n\"gaCode\":\"Hco7\"\r\n},\r\n{\r\n\"code\": \"Medicalchk_Stroke\",\r\n\"questionType\": \"component\",\r\n\"parentCodel": \"Medical\",\r\n\"text\": \"stroke\",\r\n\"includestates\": \"FL\",\r\n\"answerType\": \"check\",\r\n\"displayorder\": 5,\r\n\"gaCode\": \"Hco3\"\r\n},\r\n{\r\n{"code\":\"MedicalChk_ChronicDisorder\",\r\n\"questionType\": \"component\",Ir\n\"parentCode\": \"Medical\",\r\n\"text\": \"Chronic Disorder of the Brain or Spinal Nervel",\r\n \"includestates\": \"FL\",\r\n\"answerType\": \"check\",\r\n\"displayorder\": 6,\r\n\"gaCode\":\"Hco9\"\r\n{,\r\n{\r\n\"code\":\"MedicalChk_ChronicDepression\",\r\n\"questionType\": \"component\",\r\n\"parentCode\": \"Medical\",\r\n\"text\": \"Chronic Depression\",\r\n\"includestates\": \"FL\",\r\n\"answerType\": \"check\",\r\n\"displayorder\": 7,\r\n\"gaCode\":\"Hc1o\"\r\n,\r\n{\r\n\"code\":\"MedicalChk_ChronicLiver\",\r\n\"questionType\": \"component\",\r\n\"parentCode\": \"Medical\",\r\n \"text\": \"Chronic Liver Disease\",\r\n\"includestates\": \"FL\",\r\n\"answerType\": \"check\",\r\n\"displayorder\": 8,\r\n\"gaCode\":\"Hco8\"\r\n,\r\n{\r\n\"code\":\"MedicalChk_ChronicKidney\",\r\n\"questionType\":\"component\",\r\n\"parentCode\": \"Medical\",\r\n \"text\": \"Chronic Kidney Disease\", \r\n
                                     "path":[
                                         "vi".
                                         "internal",
                                         "health-questions"
                                     ],
                                      'query":[
                                         {
                                             "key": "productCode",
                                             "value": "2016 SITERM80"
                                         },
                                         {
                                             "key":"stateAbbr",
                                             "value": "WI"
                                         }
                                     ]
                                 }
                             },
                             "response":[
                                 {
                                     "name": "Success",
                                     "originalRequest": {
                                         "method": "POsT",
                                         "header":[],
"body": {
"mode": "raw"
"raw":"[\r\n{\r\n"code\":\"Retirement\",\r\n\"questionType\": \"primary\",\r\n\"text\": \"Are you unable to work or perform normal activities due to a chronic illness or permanent injury?l",Irn\"includestates\": \"*\",\r\n\"answerType\": \"yes-no\",\r\n\"displayorder\": 1,\r\n\"gaCode\":\"Work\"\r\n,\r\n{\r\n\"code\":\"Medical\",\r\n\"questionType\": \"primary\",\r\n \"text\": \"Have you, within the past 5 years, beentreated for or diagnosed by a medical professional with the following:\",Ir\n\"includestates\": \"*\",\r\n\"excludestates\": \"vT\",\r\n\"answerType\": \"yes-no\",\r\n\"displayorder\":2,\r\n\"gaCode\":\"Specifics\"\r\n{,\r\n{\r\n\"code\":\"Medical\",Ir\n\"questionType\": \"primary\",\r\n\"text\": I"Have you, within the past 5 years, been treated or diagnosed by a licensed physician with thefollowing:\",\r\n\"includestates\": \"vT\",\r\n\"answerType\": \"yes-no\",\r\n\"displayorder\": 2,\r\n"gaCode\": \"Specifics\"\r\n},\r\n{\r\n\"code\": \"MedicalChk_HIVAIDs\",\r\n\"questionType\": \"component\",\r\n\"parentCode\": \"Medical\",\Ir\n \"text\": \"HIV, AIDS, or AIDS-Related Complex\",\r\n\"includestates\": \"*\",\r\n\"excludestates\": \"FL\",\r\n{"answerType\": \"check\",\r\n\"displayorder\":1,\r\n\"gaCode\": \"Hco1\"\r\n},\r\n{\r\n\"code\":\"Medicalchk_Cancer\",\r\n\"questionType\": {"component\",\r\n\"parentCode\": \"Medical\",\r\n {"text\": \"Cancer (except basal cell)\",\r\n\"includestates\": \"*\",\r\n\"excludestates\": \"FL\",\r\n\"answerType\": \"check\",\r\n"displayorder\":2,\r\n\"gaCode\":\"Hco2\"\r\n{,\r\n{\r\n\"code\": \"Medicalchk_HeartDisease\",\r\n\"questionType\": \"component\",\r\n\"parentCode\": \"Medical\",\r\n \"text\": \"Heart Disease/ Condition (except high blood pressure)\",n\"includestates\": \"*\",\r\n\"excludestates\": \"FL\",\r\n\"answerTypel": \"check\",\r\n\"displayorder\": 3,\r\n\"gaCode\": \"Hco5\"\r\n},\r\n{\r\n\"code\":\"MedicalChk_Diabetes\",\r\n\"questionType\": \"component\",\r\n\"parentCode\": \"Medical\",\r\n\"text\": \"Diabetes requiring Insulin\",\r\n\"includestates\": \"*\",\r\n\"excludestates\": \"FL\",\r\n\"answerType\": \"check\",\r\n\"displayorder\": 4,\r\n\"gaCode\":\"Hco4\"\r\n},\r\n{\r\n\"code\":\"Medicalchk_stroke\",\r\n\"questionType\": \"component\",\r\n\"parentCode\": \"Medical\",\r\n\"text\": \"Stroke\",\r\n\"includestates\": \"*\",\r\n\"excludestates\": \"FL\",\r\n\"answerType\": \"check\",\r\n\"displayorder\": 5,\r\n\"gaCode\":\"Hco3\"\r\n,\r\n{\r\n\"code\":\"MedicalChk_ChronicDisorder\",\r\n\"questionType\":\"component\",\r\n\"parentCodel": \"Medical\",\r\n \"text\": \"Chronic Disorder of the Brain or Spinal Nerve\",\r\n\"includestates\": \"*\",\r\n\"excludestates\": \"FL\",\r\n\"answerType\": \"check\",\r\n\"displayorder\": 6,\r\n\"gaCode\": \"Hco9\"\r\n},\r\n{\r\n\"code\":\"MedicalChk_AlcoholDrug\",\r\n\"questionType\":\"component\",\r\n\"parentCode\": \"Medical\",\r\n\"text\": \"Alcohol or Drug Abuse\",\r\n\"includestates\": \"*\",\r\n\"excludestates\": \"FL\",\r\n\"answerType\": \"check\",\r\n\"displayorder\": 7,\r\n\"gaCode\": \"Hco7\"\r\n},\r\n{\r\n\"code\":\"Medicalchk_ChronicLiver\",\r\n\"questionType\":\"component\",\r\n\"parentCode\": \"Medical\",\r\n\"text\": \"Chronic Liver Disease\",\r\n\"includestates\": \"*\",\r\n\"excludestates\": \"FL\",\r\n\"answerType\": \"check\",\r\n\"displayorder\": 8,\r\n\"gaCode\": \"Hco8\"\r\n},\r\n{\r\n\"code\":\"Medicalchk_ChronicKidney\",\r\n\"questionType\":\"component\",\r\n\"parentCode\": \"Medical\",\r\n\"text\": \"Chronic Kidney Disease\",\r\n\"includestates\": \"*}",\r\n\"excludestates\": \"FL\",\r\n\"answerType\": \"check\",\r\n\"displayorder\": 9,\r\n\"gaCode\": \"Hc11\"\r\n},\r\n{\r\n\"code\":\"Medicalchk_ChronicDepression\",\r\n\"questionType\":\"component\",\r\n\"parentCode\":\"Medical\",\r\n\"text\": \"Chronic Depression\",\r\n\"includestates\":\"*\",\r\n\"excludestates\": \"FL\",\r\n\"answerType\": \"check\",\r\n\"displayOrder\": 10,\r\n\"gaCode\": \"Hc1o\"\r\n},\r\n{\r\n\"code\":\"Medicalchk_MentalDisorder\",\r\n\"questionType\":\"component\",\r\n\"parentCode\": \"Medical\",\r\n\"text\": \"Mental Disorder\",\r\n\"includestates\": \"*\",\r\n\"excludestates\":\"FL\",\r\n\"answerType\": \"check\",\r\n\"displayOrder\": 11,\r\n\"gaCode\": \"Hco6\"\r\n},\r\n{\r\n\"code\":\"MedicalChk_ChronicLung\",\r\n\"questionType\":\"component\",\r\n\"parentCode\": \"Medical\",\r\n\"text\": \"Chronic Lung Condition \",\r\n\"includestates\":\"*\",\r\n\"excludestates\":\"FL\",\r\n\"answerType\": \"check\",\r\n\"displayOrder\": 12,\r\n\"gaCode\": \"Hc12\"\r\n},\r\n{\r\n\"code\":\"Medicalchk_Diabetes\",\r\n\"questionType\":\"component\",\r\n\"parentCode\": \"Medical\",\r\n\"text\": \"Diabetes requiring Insulin\",\r\n\"includestates\":\"FL\",\r\n\"answerType\":\"check\",\r\n\"displayorder\": 1,\r\n\"gaCode\": \"Hco4\"\r\n},\r\n{\r\n\"code\": \"Medicalchk_Cancer\",\r\n\"questionType\": \"component\",\r\n\"parentCode\": \"Medical\",\r\n\"text\": \"Cancer (except basal cell)\",\r\n\"includestates\": \"FL\",\r\n\"answerType\": \"check\",\r\n\"displayorder\": 2,\r\n\"gaCode\": \"Hco2\"\r\n},\r\n{\r\n\"code\":\"MedicalChk_HeartDisease\",\r\n\"questionType\": \"component\",\r\n\"parentCode\": \"Medical\",\r\n\"text\": \"Heart Disease/ Condition (except high blood pressure)\",\r\n\"includestates\": \"FL\",\r\n\"answerType\": \"check\",\r\n\"displayorder\": 3,\r\n\"gaCode\": \"Hco5\"\r\n{,\r\n{\r\n\"code\":\"MedicalChk_AlcoholDrug\",\r\n\"questionType\": \"component\",\r\n\"parentCode\": \"Medical\",\r\n\"text\": \"Alcohol or Drug Abuse\",\r\n\"includestates\": \"FL\",\r\n\"answerType\": \"check\",\r\n"displayorder\":4,\r\n\"gaCode\":\"Hco7\"\r\n{,\r\n{\r\n\"code\": \"Medicalchk_stroke\",\r\n\"questionType\": \"component\",\r\n\"parentCode\": \"Medical\",\r\n\"text\": \"Stroke\",\r\n\"includestates\": \"FL\",\r\n\"answerType\": \"check\",\r\n\"displayorder\": 5,\r\n\"gaCode\": \"Hco3\"\r\n},\r\n{\r\n\"code\":\"MedicalChk_ChronicDisorder\",\r\n\"questionType\": \"component\",\r\n\"parentCode\": \"Medical\",\r\n\"text\": \"Chronic Disorder of the Brain or Spinal Nervel", \r\n \"includestates\": \"FL\",\r\n\"answerType\": \"check\",\r\n\"displayorder\": 6,\r\n\"gaCode\":\"Hco9\"\r\n},\r\n{\r\n\"code\":\"MedicalChk_ChronicDepression\",\r\n\"questionType\": \"component\",\r\n\"parentCode\": \"Medical\",\r\n\"text\": \"Chronic Depression\",\r\n\"includestates\": \"FL\",\r\n\"answerType\": \"check\",\r\n\"displayorder\": 7,\r\n\"gaCode\":\"Hc1o\"\r\n,\r\n{\r\n\"code\":\"Medicalchk_ChronicLiver\",\r\n\"questionType\": \"component\",\r\n\"parentCodel": \"Medical\",\r\n \"text\": \"Chronic Liver Disease\",\r\n\"includestates\": \"FL\",\r\n\"answerType\": \"check\",\r\n\"displayorder\": 8,\r\n\"gaCode\":\"Hco8\"\r\n,\r\n{\r\n\"code\":\"MedicalChk_ChronicKidney\",\r\n\"questionType\":\"component\",\r\n\"parentCodel": \"Medical\",\r\n \"text\": \"Chronic Kidney Disease\",\r\n\"includestates\": \"FL\",\r\n\"answerType\": \"check\",\r\n\"displayorder\": 9,\r\n\"gaCode\":\"Hc11\"\r\n,\r\n{\r\n\"code\":\"MedicalChk_MentalDisorder\",\r\n\"questionType\":\"component\",\r\n\"parentCode\": \"Medical\",\r\n \"text\": \"Mental Disorder\",\r\n\"includestates\": \"FL\",\r\n\"answerType\": \"check\",\r\n\"displayorder\": 10,\r\n\"gaCode\":\"Hco6\"\r\n},\r\n{\r\n\"code\":\"MedicalChk_ChronicLung\",\r\n\"questionType\": \"component\",\r\n\"parentCode\": \"Medical\",\r\n \"text\": \"Chronic Lung Condition \",\r\n\"includestates\": \"FL\",\r\n\"answerType\": \"check\",\r\n\"displayorder\": 11,\r\n\"gaCode\":\"HC12\"\r\n},\r\n{\r\n\"code\":\"HIVInfection_othersickness\",\r\n\"questionType\": \"primary\",\r\n\"text\": I"Have you tested positive for exposure to the HIv infection or been diagnosed as having ARC orAIDs caused by the HIv infection or other sickness or condition derived from such infection?\",\r\n{"includestates\": \"FL\",\r\n\"answerType\": \"yes-no\",\r\n\"displayorder\": 3, \r\n{"gaCode\":\"Hco1\"\r\n}\r\nj",
                                             "options": {
                                                 "raw": {
                                                     "language": "json"
                                                 }
                                             }
                                         },
                                         "url":{
"raw":"{{ipaHost}}{{servicePath}}/v1/internal/health-questions?productCode=2016 SITERM80&stateAbbr=WI",
                                             "host":[
                                                 "{{ipaHost}}{{servicePath}}"
                                             ],
                                             "path":[
                                                 "v".
                                                 "internal",
                                                 "health-questions"
                                             ],
                                              'query":[
{[\r\n{\r\n\"code\":\"Retirement\",\r\n\"text\":I"Are you unable to work or perform normal activities due to a chronic illness or permanentinjury?\",\r\n\"displayorder\": 1,\r\n\"answerType\":\"yes-no\",\r\n\"gaCode\":\"Work\"\r\n,\r\n{\r\n\"code\": \"Medical\",\r\n\"textl": \"Have you, within the past 5 years, been treated for or diagnosed by a medical professional with the following:\",\rln\"displayorder\": 2,\r\n\"answerType\": \"yes-no\",\r\n\"gaCode\":\"Specifics\",\r\n\"componentQuestions\":[\r\n{\r\n\"code\":\"MedicalChk_HIVAIDS\",\r\n\"text\": \"HIV, AIDS, or AIDS-Related Complex\",\r\n\"displayorder\": 1,\r\n\"answerType\":\"check\",\r\n\"gaCode\":\"Hco1\",\r\n\"gaParentCode\":\"Specifics\"\r\n},\r\n{\r\n\"code\":\"Medicalchk_Cancer\", \r\n\"text\l": \"Cancer (except basal cell)\",\r\n\"displayorder\": 2,\r\n\"answerType\":\"check\",\r\n\"gaCode\":\"Hco2\",\r\n\"gaParentCode\":\"Specifics\"\r\n,\rin\rin\"code\":\"MedicalChk_HeartDisease\",\r\n\"text\":\"Heart Disease/ Condition(except high blood pressure)\",\r\n\"displayorder\": 3,\r\n\"answerType\":\"check\",\r\n\"gaCode\":\"Hco5\",\r\n\"gaParentCode\":\"Specifics\"\r\n},\r\n{\r\n\"code\":\"MedicalChk_Diabetes\",\r\n\"text\": \"Diabetes requiring Insulin\",\r\n\"displayorder\": 4,\r\n\"answerType\":\"check\", \r\n\"gaCode\": \"Hco4\",\r\n\"gaParentCode\":\"Specifics\"\r\n},\r\n{\r\n\"code\":\"Medicalchk_stroke\",\r\n\"text\":\"stroke\",\r\n\"displayorder\": 5,\r\n\"answerType\":\"check\",\r\n\"gaCode\":\"Hco3\",\r\n\"gaParentCode\":\"Specifics\"\r\n},\r\n{\r\n\"code\":\"MedicalChk_ChronicDisorder\",\r\n\"textl": \"Chronic Disorder of the Brain or Spinal Nervel",\r\n\"displayorder\": 6,\r\n\"answerType\":\"check\",\r\n\"gaCode\":\"Hcog\",\r\n\"gaParentCode\":\"Specifics\"\r\n,\rin\rin\"code\":\"Medicalchk_AlcoholDrug\",\r\n\"text\":\"Alcohol or Drug Abuse\",\r\n\"displayorder\": 7,\r\n\"answerType\": \"check\",\r\n\"gaCode\":\"Hco7\",\r\n\"gaParentCode\":\"Specifics\"\r\n,\r\n{\r\n\"code\"::\"MedicalChk_ChronicLiver\",\r\n\"text\":\"ChronicLiver Disease\",\r\n\"displayorder\": 8,\r\n\"answerType\":\"check\",\r\n\"gaCode\":\"Hco8\",\r\n\"gaParentCode\":\"Specifics\"\r\n},\r\n{\r\n\"code\":\"MedicalChk_ChronicKidney\",\r\n\"text\":I"Chronic Kidney Disease\",\r\n\"displayorder\": 9,\r\n






















\"answerType\"：\"check\",\r\n\"gaCode\":\"Hco8\", \r\n\"gaParentCode\"：\"Specifics\"\r\n,\r\n\r\n\"code\"：\"Medicalchk_ChronicKidney\",\r\n\"text\":\"Chronic Kidney Disease\", \r\n\"displayorder\": 9,\r\n\"answerType\"："check\",\r\n\"gaCode\"：\"Hc11\", \r\n\"gaParentCode\":\"Specifics\"\r\n,\r\n{\r\n\"code\":\"MedicalChk_ChronicDepression\",\r\n\"text\":\"Chronic Depression\",\r\n\"displayorder\": 1o, Ir\n\"answerType\":\"check\", \r\n\"gaCode\":\"Hc1o\", \r\n\"gaParentCode\":\"Specifics\"\r\n,\r\n{\r\n\"code\"：\"Medicalchk_MentalDisorder\",\r\n{"text\":\"Mental Disorder\",\r\n\"displayorder\": 11,\r\n\"answerType\"：\"check\",\r\n\"gaCode\":\"Hco6\", \r\n\"gaParentCode\"：\"Specifics\"\r\n,\r\n{\r\n\"code\"：\"MedicalChk_ChronicLung\",\r\n\"text\":\"Chronic Lung Condition \",\r\n\"displayorder\": 12,\r\n\"answerType\"：\"check\",\r\n\"gaCode\":\"Hc12\",\r\n\"gaParentCode\":\"Specifics\"\r\n\r\nJ\rin\r\njir\n\rny"
                                }
                            ]
                        }
                    ]
                },
                {
                    "name":"Partner",
                    "item":[
                        {
                             "name":"Carriers",
                             "request": {
                                 "method": "GET",
                                 "header": [],
                                 "url":{
"raw": "{{ipaHost}}{{servicePath}}/v1/partner/carriers? contains={{searchstring}}",
                                     "host":[
                                         "{{ipaHost}{{servicePath}}"
                                     ],
                                     "path":[
                                         "vi".
                                         "partner",
                                         "carriers"
                                     ],
                                     "query":[
                                         {
                                             "key": "contains",
                                             "value":"{{searchstring}}"
                                         }
                                    ]
                                }
                            },
                            "response": [
                                {
                                    "name": "Success with 'Cas'",
                                    "originalRequest": {
                                         "method": "GET",
                                         "header":[],
                                         "url":{
"raw": "{{ipaHost}}{{servicePath}}/v1/partner/carriers?contains=cas",
                                             "host":[
                                                 "{{ipaHost}}{{servicePath}"
                                             ],
                                             "path":[
                                                 ``>;``,
                                                 "partner",
                                                 "carriers"
                                             ],
                                              'query":[
                                                 {
                                                     "key": "contains",
                                                     "value": "cas"
                                                 }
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
"body": "{\r\n\"result\": {\r\n\"code\": O,\r\n\"message\": \"Success\",\r\n\"apiver\": "1.0.o\",\r\n\"correlationId\":\" {{$guid}}\",\r\n\"errors\":[}\r\n},\r\n\"payload\":[\r\n"American Life& Casualty Insurance Company\",\Ir\n\"Bankers Life & Casualty Company\",Ir\n\"California Casualty and Life Ins Col",Ir\n\"Equitable Life and Casualty Insurance Company\",\r\n\"Industrial Casualty Insurance Company\",\r\n\"Life ＆ Casualty Insurance of Tennessee\",\Ir\n\"Lincoln Life ＆ Casualty Company\",\r\n\"Lincoln Mutual Life ＆& Casualty Company\",\r\n\"ohio Casualty\",\r\n\"Standard Life and Casualty Insurance Company\",Ir\n\"United Casualty Insurance Company of America\"\rIn Jiring"
                                 }
                             ]
                        },
                        {
                             "name": "Financial Institutions",
                             "request": {
                                 "method": "GET",
                                 "header":[],
                                 "url":{
"raw": "{{ipaHost}}{{servicePath}}/v1/partner/financial-institutions/:routingNumber",
                                     "host":[
                                         "{{ipaHost}}{{servicePath}}"
                                     ],
                                     "path":[
                                         "vi".
                                         "partner",
                                         "financial-institutions",
                                         ":routingNumber"
                                     ],
                                     "variable":[
                                         {
                                             "key": "routingNumber",
                                             "value":"{{routingNumber}}"
                                         }
                                     ]
                                 }
                             },
                             "response":[
                                 {
                                     "name": "Success Chase",
                                     "originalRequest": {
                                         "method": "GET",
                                         "header":[],
                                         "url":{
"raw": "{{ipaHost}}{{servicePath}}/v1/partner/financial-institutions/:routingNumber",
                                             "host":[
                                                 "{{ipaHost}}{{servicePath}}"
                                             ],
                                             "path":[
                                                 ``>;``,
                                                 "partner",
                                                 "financial-institutions",
                                                 ": routingNumber"
                                             ],
                                             "variable":[
                                                 {
                                                     "key": "routingNumber",
                                                     "value":"071000013"
                                                 }
                                             ]
                                         }
                                    },
                                    "status": "ok",
                                    "code": 200.
                                    "_postman_previewlanguage":"json",
                                    "header":[
                                         {
                                             "key": "Content-Type",
                                             "value": "application/json",
                                             "description": "",
                                             "type": "text"
                                         }
                                    ],
                                    "cookie":[],
"body": "{\r\n\"result\": {\r\n\"code\": O,\r\n\"message\": \"Success\",\r\n\"apiver\": "1.0.o\",\r\n\"correlationId\":\" {{$guid}}\",\r\n\"errors\":[}\r\n},\r\n\"payload\":{\r\n\"routingNumber\": \"071000013\",\r\n \"name\": \"JPMORGAN CHASE BANK, NA\",\r\n\"addressLine1\":"10430 HIGHLAND MANOR DRIVE\",\r\n\"city\":\"TAMPA\",\r\n\"state\": \"FL\",\r\n\"postalCode\": \"336100000\",\r\n\"phoneNumber\":\"8006777477\"\r\n{\r\n}"
                                },
                                {
                                    "name": "Routing Number must be 9 digits",
                                    "originalRequest": {
                                         "method": "GET",
                                         "header":[],
                                         "url": {
"raw": "{{ipaHost}}{{servicePath}}/v1/partner/financial-institutions/:routingNumber",
                                             "host":[
                                                 "{{ipaHost}}{{servicePath}}"
                                             ],
                                             "path":[
                                                 "vi".
                                                 "partner",
                                                 "financial-institutions",
                                                 ": routingNumber"
                                             ],
                                             "variable":[
                                                 {
                                                     "key": "routingNumber",
                                                     "value": "7"
                                                 }
                                             ]
                                         }
                                    },
                                    "status": "ok",
                                     "code": 200.
                                     "_postman_previewlanguage": "json",
                                     "header":[
                                         {
                                             "key": "Content-Type",
                                             "value":"application/json",
                                             "description": "",
                                             "type": "text"
                                         }
                                     ],
                                     "cookie":[
                                         {
                                             "expires": "Invalid Date"
                                         }
                                     ],
"body": "{\r\n\"result\": {ir\n\"code\": O,\r\n\"message\": \"Success\",\r\n\"apiVer\": \"1.0.o\",\r\n \"correlationId\": \" {{$guid}}\",\r\n\"errors\":[}\r\n},\r\n\"payload\": {\r\n\"type\": \"https://api.trustage.com/docs/errors/types#ValidationError\",\r\n\"title\": \"Requestvalidation failed\",Ir\n\"status\": 4oo,\r\n\"instance\": \"urn:cmfg:partnerapi:0HNDIJ6KBEAUT:00000001\",\r\n\"validationErrors\": [\r\n{\r\n\"type\": \"https://api.trustage.com/docs/errors/validation-types#FormatError\",\r\n \"titlel": \"The field is an incorrect type or not in the required format.\",\r\n\"detail\": \"Routing number must be 9 digits.\",\r\n\"propertyName\":\"routingNumber\"\r\n}\r\nJ\r\n\r\n}"
                                }
                             ]
                        }
                    ]
                },
                {
                    "name": "Organization",
                    "item":[
                        {
                             "name":"organization",
                             "request": {
                                 "method": "GET",
                                 "header": [],
                                 "url":{
"raw": "{{ipaHost}}{{servicePath}}/v1/organization/:contractNumber",
                                     "host":[
                                         "{{ipaHost}}{{servicePath}}"
                                     ],
                                    "path":[
                                         ``>;``,
                                         "organization",
                                         ": contractNumber"
                                    ],
                                    "variable":[
                                         {
                                             "key": "contractNumber",
                                             "value": "{{contractNumber}}"
                                         }
                                    ]
                                }
                            },
                            "response": [
                                {
                                    "name": "Success CMFG Life Insurance Company",
                                    "originalRequest": {
                                         "method": "GET",
                                         "header":[],
                                         "url":{
"raw": "{{ipaHost}}{{servicePath}}/v1/organization/:contractNumber",
                                             "host":[
                                                 "{{ipaHost}}{{servicePath}}"
                                             ],
                                             "path":[
                                                 ``>;``,
                                                 "organization",
                                                 ": contractNumber"
                                             ],
                                             "variable":[
                                                 {
                                                     "key": "contractNumber",
                                                     "value":"04811978"
                                                 }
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
"body": "{\r\n\"result\": {\r\n\"code\": O,\r\n\"message\": \"Success\",\r\n\"apiver\": "1.0.o\",\r\n\"correlationId\":\" {{$guid}}\",\r\n\"errors\":[}\r\n},\r\n\"payload\":{\r\n\"contractNumber\": {"04811978\",\r\n \"organizationNumber\": null,\r\n\"marketingName\": \"CMFG Life Insurance Company\",\r\n \"operationalName\": \"CMFG LifeInsurance Company\", \r\n\"legalName\": \"CMFG Life Insurance Company\",\r\n\"mailPrimaryLine\": \"Po Box 391\",\r\n \"mailCity\": \"Madison\",\r\n\"mailStateAbbreviation\": \"wI\",\r\n\"mailzip\": \"53701-0391\",\r\n\"webAddress\": null,\r\n\"phoneNumber\": \"6082385851\",\r\n\"faxNumber\": \"6082380830\"(r\n\r\n}"
                                }
                            ]
                        }
                    ]
                },
                {
                    "name":"Applications",
                    "item":[
                        {
                            "name": "Document Contents",
                            "request": {
                                "method": "GET",
                                "header": [],
                                "url":{
"raw": "{{ipaHost}}{{servicePath}}/v1/applications/:appId/documents/:documentId/content",
                                    "host":[
                                         "{{ipaHost}}{{servicePath}}"
                                    ],
                                    "path":[
                                         "v1".
                                         "applications",
                                         ":appId",
                                         "documents",
                                         ":documentId",
                                         "content"
                                     ],
                                     "variable":[
                                         {
                                             "key": "appId",
                                             "value":"{{appID}}"
                                         },
                                         {
                                             "key":"documentId",
                                             "value":"{{docID}}",
"description": "Current possible values are 929c6359-4bbd-4fc9-9695-3f4306364ec9 and 00ea38c1-374c-4247-981b-074a63c7b934"
                                         }
                                     ]
                                 }
                             },
                             "response": [
                                 {
                                     "name": "Success",
                                     "originalRequest": {
                                         "method": "GET",
                                         "header":[],
                                         "url": {
"raw": "{{ipaHost}}{{servicePath}}/v1/applications/:appId/documents/:documentId/content",
                                             "host":[
                                                 "{{ipaHost}}{{servicePath}}"
                                             ],
                                             "path":[
                                                 "vi".
                                                 "applications",
                                                 ":appId",
                                                 "documents",
                                                 ": documentId",
                                                 "content"
                                             ],
                                             "variable":[
                                                 {
                                                     "key":"appId",
"value": "9C8F2430-5890-41BB-87FE-C606A31511EF"
                                                 },
                                                 {
                                                     "key": "documentId",
"value": "929c6359-4bbd-4fc9-9695-3f4306364ec9",
"description": "Current possible values are 929c6359-4bbd-4fc9-9695-3f4306364ec9 and 00ea38c1-374c-4247-981b-074a63c7b934"
                                                 }
                                             ]
                                         }
                                     },
                                     "status": "ok",
                                     "code": 200,
                                     "_postman_previewlanguage": "",
                                     "header":[
                                         {
                                             "key": "Content-Type",
                                             "value": "application/pdf",
                                             "description": "",
                                             "type": "text"
                                         }
                                     ],
                                     "cookie":[
                                         {
                                             "expires": "Invalid Date"
                                         }
                                     ],
"b0dy": "00000000: 25 50 44 46 2D 31 2E 36 0D 25 E2 E3 CF D3 0D 0A %PDF-1.6.%.::::.IrIn00000010: 35 39 36 20 30 20 6F 62 6A 0D 3C 3C 2F 4C 69 6E 596 0obj.<</Linlr\n00000020: 65 61 72 69 7A 65 64 20 31 2F 4C 20 31 39 35 35  earized 1/L 1955\r\n00000030: 38 32 2F 4F 20 35 39 39 2F 45 20 31 31 39 34 33  82/0 599/E 11943\r\n00000040: 37 2F 4E 20 32 2F 54 20 31 39 35 31 30 33 2F 48  7/N 2/T 195103/H\r\n00000050: 20 5B 20 37 37 34 20 33 36 35 5D 3E 3E 0D 65 6E [ 774 365]>>.enlrn00000060: 64 6F 62 6A 0D 20 20 20 20 20 20 20 20 20 20 20  dobj. Ir\n00000070: 20 20 0D 0A 36 33 30 20 30 20 6F 62 6A 0D 3C 3C ..630 0 obj.<<\r\n00000080: 2F44 65 63 6F 64 65 50 61 72 6D 73 3C 3C 2F 43  /DecodeParms<</CIr\n00000090: 6F 6C 75 6D 6E 7320 35 2F 50 72 65 64 69 63 74  olumns 5/Predict\r\n000000a0: 6F 72 20 31 32 3E 3E 2F 46 69 6C74 65 72 2F 46  r 12>>/Filter/F\r\n000000b0: 6C 61 74 65 44 65 63 6F 64 65 2F 49 44 5B 3C 37lateDecode/ID[<7\r\n000000c0: 39 31 30 31 45 32 32 35 31 35 44 34 35 43 39 42 9101E22515D45C9B\r\n000000d0: 33 38 30 35 45 31 32 42 36 44 38 36 34 43 35 3E 3805E12B6D864C5>\r\n000000e0: 3C 41 41 44 38 37 32 43 32 35 43 37 46 43 39 34<AAD872C25C7FC94\r\n000000f0: 35 38 38 35 38 44 38 31 44 45 32 37 37 38 35 31 58858D81DE277851\r\n00000100: 32 3E 5D 2F 49 6E 64 65 78 5B 35 39 36 20 31 33  2>]/Index[59613\r\n00000110: 34 5D 2F 49 6E 66 6F 20 35 39 35 20 30 20 52 2F  4]/Info 595 0 R/\r\n00000120:4C 65 6E 67 74 68 20 31 35 31 2F 50 72 65 76 20  Length 151/Prev rn00000130: 31 39 35 31 3034 2F 52 6F 6F 74 20 35 39 37 20  195104/R00t 597 \r\n00000140: 30 20 52 2F 53 69 7A 65 20 374C 65 6E 67 74 68 20 31 35 31 2F 50 72 65 76 20 Length 151/Prev Irn00000130: 31 39 35 31 3034 2F 52 6F 6F 74 20 35 39 37 20  195104/R00t 597 Ir\n00000140: 30 20 52 2F 53 69 7A 65 20 3733 30 2F 54 79 70 0 R/Size 730/Typ\r\n00000150: 65 2F 58 52 65 66 2F 57 5B 31 20 33 20 31 5D3E  e/XRef/W[1 3 1]>\r\n00000160: 3E 73 74 72 65 61 6D 0D 0A 68 DE 62 62 64 60 10>stream..h.bbd'.rV 0000170: 60 60 62 60 60 49 06 91 4C B7 41 24 83 0E 98 AD^'b''I..L.A$....\r\n00000180: 0D 26 67 83 48 5E 13 30 9B 19 4C 72 81 48 E6 9F.&g.Ha.0..Lr.H..Ir\n00000190: 60 F6 1D 30 5B 18 6C 82 38 58 E4 1B 98 5C 04 26'..0[.1.8X...11.&\r\n000001a0: 7F 80 C5 0D 41 24 E3 64 30 7B 3B 58 7D 00 58 F6...A$.d0{;X).X.\r\n000001b0: 1D 98 5D 0B 16 3F 09 56 A3 0A 22 75 78 40 A4 C4..J..?.V..1"ux@..Ir\n000001c0: 03 10 C9 39 05 6C FB 5C 10 C9 6F 05 24 19 FF 5C...9.1.11..0.$..11Ir\n000001d0: 01 8B 1B 80 48 BE 17 20 92 43 09 2C F2 0F 48 FE ....H...C.,..H.Ir\n000001e0: 37 B8 CB CO C4 C8 CO F4 14 EC 0B 06 C6 51 72 94 7............Qr.Ir\n000001f0: A4 88 FC CF C0 B8 76 3E 40 80 01 00 6B 80 19 17......v>@...k...Ir\n00000200: 0D 0A 65 6E 64 73 74 72 65 61 6D 0D 65 6E 64 6F:.endstream.endolr\n00000210: 62 6A 0D 73 74 61 72 74 78 72 65 66 0D 0A 30 0D bj.startxref..0.Ir\n00000220: 0A 25 25 45 4F 46 0D 0A 20 20 20 20 20 20 20 20  .%%E0F..Ir\n00000230: 20 20 20 20 20 20 20 20 20 20 20 20 20 20 20 20\r\n00000240: 20 20 20 20 20 20 20 20 20 20 20 20 20 20 20 20\r\n00000250: 20 20 20 20 20 20 20 20 20 20 20 20 20 20 20 20\rn00000260: 20 20 20 20 20 20 20 20 20 20 20 20 20 20 20 20r\n00000270: 20 20 20 20 20 20 20 20 20 20 20 20 20 20 20 20 Ir\n00000280: 20 20 20 20 20 20 20 20 20 20 20 20 20 20 20 20 Ir\n00000290: 20 20 20 20 20 20 20 20 20 20 20 20 20 20 20 20\rIn000002a0: 2020 20 20 20 20 20 20 20 20 20 20 20 20 20 20\r\n000002b0: 20 20 20 20 20 20 20 20 20 20 20 20 20 20 20 20\rn000002c0: 20 20 20 20 20 20 20 20 20 20 20 20 20 20 20 201r\n000002d0: 20 20 20 20 20 20 20 20 20 20 20 20 20 20 20 20 Ir\n000002e0: 20 20 20 20 20 20 20 20 20 20 20 20 20 20 20 20 Ir\n000002f0: 20 20 20 20 20 20 20 20 20 20 20 20 20 20 20 20\r\n00000300: 20 20 20 20 0D 0A 37 32 39 20 30 20 6F 62 6A 0D ..729 0 obj.\r\n00000310: 3C 3C 2F 43 20 3339 38 2F 46 69 6C 74 65 72 2F  <</C 398/Filter/\rIn00000320: 46 6C 61 74 65 44 65 63 6F 64 652F 49 20 34 32  FlateDecode/I 42\r\n00000330: 30 2F 4C 65 6E 67 74 68 20 32 37 30 2F 53 20 310/Length 270/S 1\r\n00000340: 31 33 2F 56 20 33 37 31 3E 3E 73 74 72 65 61 6D  13/V 371>>stream\r\n00000350: 0D 0A 68 DE 62 60 60 60 66 60 60 E5 65 60 65 60..h.b'*'f*＇.e'e'\r\n00000360: 10 8D 63 10 64 40 00 41 A0 18 3B 03 0B 03 C7 03..C.d@.A.......Ir\n00000370: 86 DB 51 0D 0C 0C CB 1C 18 D0 01 AF D5 B7 37 AC..Q...........7.Ir\n00000380: 2B 14 36 24 75 30 4A A9 18 4E 3A CA 39 D5 AC 60+.6$u0J..N:.9..'\r\n00000390: E7 62 A0 84 B0 B1 5B 07 08 40 4D CA 00 B1 1B C0 .b....[..@M.....Ir\n000003a0: A6 00 01 0B 03 E3 B3 3A 20 2D 0F C4 79 60 91 49 .......: -..y'.I\r\n000003b0: 0C 02 8C 33 19 39 79 16 31 16 32 56 30 A5 33 7A...3.9y.1.2V0.3z\r\n000003c0: 31 35 32 B7 32 A6 30 0A 30 A6 31 CF 67 64 64 56 152.2.0.0.1.gddV\r\n000003d0: 65 DA C7 18 C3 F8 9A D9 9C 61 B2 76 95 B8 1F 27 e........a.V...'\r\n000003e0: 13 0F 37 DF 8A DF 4E 1C F3 78 C3 D8 27 70 E4 30..7...N..X..'p.0\r\n000003f0: A6 30 30 02 21 13 18 32 00 31 33 D0 E9 10 92 05.00.!..2.13.....Ir\n00000400: 4C C2 58 10 C8 0A 86 2C 48 10 A4 02 44 33 C1 D5 L.X...:,H...D3..IrIn00000410: 30 83 D9 4C 50 F5 2C 50 0C 53 C7 82 C2 63 85 EA0..LP.,P.S...C..Ir\n00000420: 40 96 61 01 DB 07 76 11 53 30 46 B8 05 33 30 89@.a...V.S0F..30.Ir\n00000430: 7D 04 BB 94 A1 DA 1C 48 03 03 FA F6 EA B4 BD 0A}......H........\r\n00000440: 40 66 28 03 D3 24 0D B0 10 83 E1 6E B8 86 58 06@f(..$.....n..X.Ir\n00000450: A6 EF FB 80 34 23 10 7F 05 08 30 00 AF 30 31 3F ....4#...0..01?Ir\n00000460: 0D 0A 65 6E 64 73 74 72 65 61 6D 0D 65 6E 64 6F  ..endstream.endo\rIn00000470: 626A 0D 35 39 37 20 30 20 6F 62 6A 0D 3C 3C 2F bj.597 0 obj.<</\r\n00000480: 41 63 72 6F 46 6F72 6D 20 36 33 31 20 30 20 52  AcroForm 631 0 RIrIn00000490: 2F 4C 61 6E 67 28 65 6E 2D 55 5329 2F 4D 61 72  /Lang(en-US)/Mar\r\n000004a0: 6B 49 6E 66 6F 3C 3C 2F 4D 61 72 6B 65 64 20 74kInfo<</Marked t\r\n000004b0: 72 75 65 3E 3E 2F 4D 65 74 61 64 61 74 61 20 39  rue>>/Metadata9\r\n000004c0: 30 20 30 20 52 2F 4F 43 50 72 6F 70 65 72 74 69  0 0 R/0CProperti\r\n000004d0:65 73 3C 3C 2F 44 20 36 33 32 20 30 20 52 2F 4F es<</D 632 0 R/0\r\In000004e0: 43 47 73 5B 3633 33 20 30 20 52 20 36 33 34 20 CGs[633 0 R 634 \r\n000004f0: 30 20 52 20 36 33 35 20 30 2052 20 36 33 36 20 0 R 635 0 R 636 \rIn00000500: 30 20 52 20 36 33 37 20 30 20 52 20 36 33 3820 0 R 637 0 R 638 IrIn00000510: 30 20 52 20 36 33 39 20 30 20 52 20 36 34 30 20 0 R 639 0R 640 Ir\n00000520: 30 20 52 20 36 34 31 20 30 20 52 20 36 34 32 20 0 R 641 0 R 642 Ir\n00000530: 30 20 52 20 36 34 33 20 30 20 52 20 36 34 34 20 0 R 643 0 R 644 IrIn00000540: 3020 52 20 36 34 35 20 30 20 52 20 36 34 36 20 0 R 645 0 R 646 \r\n00000550: 30 20 52 20 36 3437 20 30 20 52 20 36 34 38 20 0 R 647 0 R 648 IrIn00000560: 30 20 52 20 36 34 39 20 30 20 5220 36 35 30 20 0 R 649 0 R 650 \r\n00000570: 30 20 52 20 36 35 31 20 30 20 52 20 36 35 32 200 R 651 0 R 652 Ir\n00000580: 30 20 52 20 36 35 33 20 30 20 52 20 36 35 34 20 0 R 653 0 R 654IrIn00000590: 30 20 52 20 36 35 35 20 30 20 52 20 36 35 36 20 0 R 655 0 R 656 IrIn000005a0: 3020 52 20 36 35 37 20 30 20 52 20 36 35 38 20 0 R 657 0 R 658 \rIn000005b0: 30 20 52 5D 3E 3E2F 4F 70 65 6E 41 63 74 69 6F 0 RJ>>/0penActio\rIn000005c0: 6E 20 35 39 38 20 30 20 52 2F 4F75 74 70 75 74 n 598 0 R/0utputr\n000005d0: 49 6E 74 65 6E 74 73 20 35 39 33 20 30 20 52 2FIntents 593 0 R/\r\n000005e0: 50 61 67 65 4D 6F 64 65 2F 55 73 65 4F 43 2F 50 PageMode/Use0C/P\r\n000005f0: 61 67 65 73 20 35 39 32 20 30 20 52 2F 53 74 72  ages 592 0R/Str\r\n00000600: 75 63 74 54 72 65 65 52 6F 6F 74 20 31 38 35 20  uctTreeR00t 185 IrIn00000610: 30 20 52 2F 54 79 70 65 2F 43 61 74 61 6C 6F 67  0 R/Type/Catal0glrIn00000620: 2F56 69 65 77 65 72 50 72 65 66 65 72 65 6E 63  /ViewerPreferenclrIn00000630: 65 73 3C 3C 2F 4469 72 65 63 74 69 6F 6E 2F 4C  es<</Direction/LIrIn00000640: 32 52 3E 3E 3E 3E 0D 65 6E 64 6F62 6A 0D 35 39 2R>>>>.endobj.59\r\n00000650: 38 20 30 20 6F 62 6A 0D 3C 3C 2F 44 5B 35 39 398 0 obj.<</D[599\r\n00000660: 20 30 20 52 2F 46 69 74 5D 2F 53 2F 47 6F 54 6F 0 R/FitJ/S/GoTo\rIn00000670: 3E 3E 0D 65 6E 64 6F 62 6A 0D 35 39 39 20 30 20  >>.endobj.599 0Ir\n00000680: 6F 62 6A 0D 3C 3C 2F 41 6E 6E 6F 74 73 20 36 39  obj.<</Annots 69\rIn00000690: 3520 30 20 52 2F 41 72 74 42 6F 78 5B 30 2E 30  5 0 R/ArtB0x[0.0\r\n000006a0: 20 30 2E 30 20 3631 32 2E 30 20 37 39 32 2E 30  0.0 612.0 792.0\rn000006b0: 5D 2F 42 6C 65 65 64 42 6F 78 5B30 2E 30 20 30 J/BleedB0x[0.0 0\r\n000006c0: 2E 30 20 36 31 32 2E 30 20 37 39 32 2E 30 5D 2F.0 612.0 792.0]/\r\n000006d0: 43 6F 6E 74 65 6E 74 73 5B 36 30 34 20 30 20 52  Contents[604 0RIrIn000006e0: 20 36 30 36 20 30 20 52 20 36 30 37 20 30 20 52 606 0 R 607 0 RIrIn000006f0:20 36 31 31 20 30 20 52 20 36 31 33 20 30 20 52 611 0 R 613 0 RIrn00000700: 20 36 31 34 2030 20 52 20 36 31 36 20 30 20 52 614 0 R 616 0 RIr\n00000710: 20 36 31 37 20 30 20 52 5D 2F43 72 6F 70 42 6F 617 0 RJ/Cr0pBo\r\n00000720: 78 5B 30 2E 30 20 30 2E 30 20 36 31 32 2E 3020  x[0.0 0.0 612.0 IrIn00000730: 37 39 32 2E 30 5D 2F 4D 65 64 69 61 42 6F 78 5B 792.0]/MediaB0x[\r\n00000740: 30 2E 30 20 30 2E 30 20 36 31 32 2E 30 20 37 39  0.0 0.0 612.079\r\n00000750: 32 2E 30 5D 2F 50 61 72 65 6E 74 20 35 39 32 20  2.0]/Parent 592 IrIn00000760:30 20 52 2F 52 65 73 6F 75 72 63 65 73 3C 3C 2F 0 R/Res0urces<</\rIn00000770: 43 6F 6C 6F 7253 70 61 63 65 20 36 39 36 20 30  ColorSpace 696 0\r\n00000780: 20 52 2F 45 78 74 47 53 74 6174 65 3C 3C 2F 47 R/ExtGState<</G\r\n00000790: 53 30 20 36 39 39 20 30 20 52 2F 47 53 31 2037 S0 699 0 R/GS1 7\rIn000007a0: 30 30 20 30 20 52 2F 47 53 32 20 37 30 31 20 30 00 0 R/GS2701 0\r\n000007b0: 20 52 3E 3E 2F 46 6F 6E 74 3C 3C 2F 43 32 5F 30 R>>/Font<</C2_0\r\n000007c0: 20 37 30 36 20 30 20 52 2F 43 32 5F 31 20 37 31 706 0 R/C2_171\r\n000007d0: 31 20 30 20 52 2F 54 31 5F 30 20 37 31 33 20 30 1 0 R/T1_0 713 0\r\n000007e0:20 52 2F 54 31 5F 31 20 37 31 36 20 30 20 52 2F R/T1_1 716 0 R/\r\n000007f0: 54 31 5F 32 2037 31 38 20 30 20 52 2F 54 31 5F T1_2 718 0 R/T1_Ir\n00000800: 33 20 37 32 30 20 30 20 52 2F54 31 5F 34 20 37 3 720 0 R/T1_4 7\r\n00000810: 32 32 20 30 20 52 2F 54 31 5F 35 20 37 32 3420 22 0 R/T1_5 724 \r\n00000820: 30 20 52 2F 54 31 5F 36 20 37 32 36 20 30 20 52 0 R/T1_6726 0 RIr\n00000830: 2F 54 31 5F 37 20 37 32 38 20 30 20 52 3E 3E 2F /T1_7 728 0 R>>/\r\n00000840: 50 72 6F 63 53 65 74 5B 2F 50 44 46 2F 54 65 78 Pr0cSet[/PDF/TexIr\n00000850: 74 5D 3E 3E 2F 52 6F 74 61 74 65 20 30 2F 53 74  t]>>/Rotate0/Stlr\n00000860: 72 75 63 74 50 61 72 65 6E 74 73 20 30 2F 54 61  ructParents 0/Ta\rIn00000870: 62 73 2F 57 2F 54 72 69 6D 42 6F 78 5B 30 2E 30 bs/W/TrimB0x[0.0\r\n00000880: 20 30 2E 30 20 36 31 32 2E 30 20 37 39 32 2E 30 0.0 612.0792.0\r\n00000890: 5D 2F 54 79 70 65 2F 50 61 67 65 3E 3E 0D 65 6E J/Type/Page>>.enlr\n000008a0: 64 6F 62 6A 0D 36 30 30 20 30 20 6F 62 6A 0D 3C  dobj.600 0 obj.<\r\n000008b0: 3C 2F 46 69 6C 74 65 72 2F 46 6C 61 74 65 44 65  </Filter/FlateDe\r\n000008c0:63 6F 64 65 2F 4C 65 6E 67 74 68 20 33 34 30 3E  code/Length 340>\rIn000008d0: 3E 73 74 72 6561 6D 0D 0A 48 89 8C 92 3F 6F 83  >stream..H...?0.Ir\n000008e0: 30 10 C5 77 3E C5 75 88 94 0C14 92 6C 55 55 A9 0..w>.u.....1UU.\rIn000008f0: 4D 5A 89 21 24 0D 44 99 8D 7D 50 4B 60 5B 36AE MZ.!$.D..}PK'[6.\r\n00000900: 94 6F 5F 8E 3F A9 54 75 60 00 CB BE DF F3 BD 7B.0_.?.Tu'......{Ir\n00000910: B0 78 38 65 E1 AB D0 05 86 DB C7 18 CE E8 B4 B7.x8e............Ir\n00000920: 1C C3 DD 81 99 60 B1 D8 6B EE 1B 54 6D 8A 28 50 .....'..k..Tm.(P\r\In00000930: 4C 55 F7 04 27 AB 79 86 2D 2C 77 C9 3E 51 B2 5D LU..'.y.-,W.>Q.JIr\n00000940:75 70 A2 78 ED 05 4E D4 FF D0 1B 56 52 FD 22 D4 up.X..N....VR.\".Ir\n00000950: 07 96 E9 F5 905D 3F 53 D9 14 DE 65 4C B9 54 7F .....J?S...eL.T\r\n00000960: 7B 97 1F F3 F0 8C 55 78 21 86A4 B9 6C EB 4E 32 {.....Ux!...1.N2\r\n00000970: 83 06 CE EA 9A 39 98 41 C6 74 F3 BB 12 3B DDD0 .....9.A.t...i..\rIn00000980: A0 2E 08 A2 D1 2D 44 93 FF 52 2A 61 47 CB 50 D0 .....-D..R*aG.P.IrIn00000990: 00 41 B0 DE 80 90 BC 9D B6 FD C2 9B 2E B4 5E 9F.A............^.Ir\n000009a0: DD 5C 8B 4D A2 4A 0D DB 81 13 DE 8C 2C 40 D4 B5.11.M.J.....:,@..Ir\n000009b0: 97 AE B5 37 58 0E 46 57 20 B0 A4 C2 D1 0A B4 52 ...7X.FW......RIr\n000009c0: 55 B3 22 99 44 99 37 A6 46 72 0F 71 7F 86 4A F4 U.\".D.7.Fr.q.J.\r\n000009d0: 6B 67 A5 E3 52 D6 20 44 33 A2 20 49 AF C8 6F 06 kg..R. D3.I..0.Ir\n000009e0: 61 33 5C B1 1E 5C 73 2D D0 19 C6 D1 32 55 61 F0 a31l..1Is-....2Ua.\r\n000009f0: BC 89 5F 80 5E D4 EB 4F 6D 54 14 25 FF 62 76 24::_.^..OmT.%.bv$\r\n00000a00: E3 78 64 C7 53 52 51 58 77 7F DC 5B DB 0D D0 47 .Xd.SRQXw.[...G\rIn00000a10: 15 4D 6E A4 C2 7B EC 46 1B 52 F5 CF F0 C5 A6 9F .Mn..{.F.R......IrIn00000a20: 88 76 C7 8F E0 47 80 01 00 1E 35 EB 59 0D 0A 65.V...G....5.Y..elr\n00000a30: 6E 64 73 74 72 65 61 6D 0D 65 6E 64 6F 62 6A 0D ndstream.endobj.Ir\n00000a40: 36 30 31 20 30 20 6F 62 6A 0D 3C 3C 2F 46 69 6C  601 0 obj.<</Fi1Ir\n00000a50: 74 65 72 2F 46 6C 61 74 65 44 65 63 6F 64 65 2F ter/FlateDecode/\r\n00000a60: 46 69 72 73 74 20 38 38 34 2F 4C 65 6E 67 74 68  First 884/Length\r\n00000a70: 20 33 32 38 31 2F 4E 20 39 38 2F 54 79 70 65 2F  3281/N 98/Type/\r\n00000a80: 4F 62 6A 53 74 6D 3E 3E 73 74 72 65 61 6D 0D 0A ObjStm>>stream..Ir\n00000a90: 68 DE EC 5B 6D 73 DB 36 12 FE 05 F7 1F F8 D1 99 h..[ms.6........\rIn00000aa0: 4E 0A E2 1D 9C E9 64 C6 B6 6A C7 D7 3A 4E 63 37 N.....d..j..:Nc7\r\n00000ab0: 4E EB FA 03 2D D1 36 2F 92 A8 8A 54 12 F7 D7 DF N...-.6/...T....Ir\n00000ac0: B3 00 24 EB C5 92 28 A7 9D B9 9B C9 68 68 80 C0 ..$...(.....hh..IrIn00000ad0: EE 62 09 3C 0B 60 17 B0 91 3C 49 13 23 45 62 B5 .b.<.'...<I.#Eb.Ir\n00000ae0: 45 2A 13 9E 0A 2A 50 C8 38 8D 8C 4E 38 57 0A 19 E*...*P.8..N8W..\r\n00000af0: 93 70 91 4A 64 2C 32 46 20 E3 12 2E 05 47 26 43 .p.Jd,2F::.G&CIr\n00000b00: C6 81 4B A5 09 57 78 33 8A 23 93 81 5D 89 84 6B..K..Wx3.#..J..klr\n00000b10: 0D 76 05 C9 86 13 0D 24 1B 43 34 90 6C 05 D1 40.V.....$.C4.1..@Ir\n00000b20: B2 75 44 03 C9 4E 11 0D 24 BB 8C 68 20 39 D3 A0 .uD..N..$..h9..\rIn00000b30: D1 69 22 52 0E 1A CD 91 B1 A0 D1 22 11 5C 80 46.i\"R.......\".1l.F\r\n00000b40: 4B 64 48 55 34 23 04 A9 0A 06 21 49 55 6D 90 21 KdHU4#....!IUm.!\r\n00000b50: 55 F1 6D 42 91 AA DA 21 43 AA EA 2C 11 9A 54 35 U.mB...!C.:...T5\Ir\n00000b60: 90 AC 21 C3 18 48 A6 8E 30 60 10 A4 94 31 90 EC..!..H..0'...1..Ir\n00000b70: 35 34 90 6C 3D 31 24 3B EE 90 81 64 E7 89 21 39 54.l=1$;...d..!9\r\n00000b80: E3 90 6C 20 39 F3 C4 59 22 D3 14 6A 40 4B 99 12 ..1 9..Y\"..j@K..\rIn00000b90: B1 E5 C8 64 E8 5E 2B 12 C9 89 D8 4A 64 32 34 6A...d.Λ+....Jd24jIr\n00000ba0: 55 22 F1 3D C8 68 64 1C 9A B0 26 91 5E 79 6B 91U\".=.hd...&.^yk.\r\n00000bb0: A1 EF B2 0E 19 EA 0D 0B C9 CA 81 1D 1F 20 7D F7 .............}.\rIn00000bc0: E2 45 6A 10 1A 07 C9 3A A3 2A 48 26 F1 06 1D 2A .Ej....:.*H&...*\r\n00000bd0:8D A3 2A 48 B6 D4 E1 0E 92 AD A3 2A 48 76 86 D8 ..*H.......*Hv..\rIn00000be0: 21 D9 59 AA 82E4 0C 1D 60 32 48 CE A0 8B 81 2C !.Y.....'2H...:,\r\n00000bf0: 95 12 24 32 81 8C A5 2A 99 284E 1D 95 29 64 0C ..$2...*.(N..)d.Ir\n00000c00: 55 E9 44 09 0C 91 C9 4C A2 A8 6B 0D 3E 52 912E U.D....L..k.>R..IrIn00000c10: 26 73 C8 D0 07 42 6F 65 39 E0 95 A6 09 3A DE 21&s...B0e9....:.!\r\n00000c20: 03 C9 59 4A 25 90 9C 81 C3 E2 6B 75 0A 39 16 BD..YJ%.....ku.9..Ir\n00000c30: A6 31 06 C8 E8 44 D3 78 D9 D4 20 23 53 64 6C A2 .1...D.X..#Sdl.\rIn00000c40: B5 26 2E 97 68 03 42 9B 66 89 76 C0 85 05 AA 74.&..h.B.f.V....tIr\n00000c50: 86 76 2C F5 6C 4A 4D A0 3D C3 05 65 24 81 12 02.V,.1JM.=..e$...Ir\n00000c60: 3D 74 2C 65 68 84 24 11 9B C4 0A 43 34 D0 80 C6=t,eh.$....C4...r\n00000c70: D4 E2 71 42 91 C0 2C 71 34 0E 16 96 90 A5 86 32..qB..,q4......2Ir\n00000c80: 3C C9 54 4A 19 91 64 16 00 B1 C2 5B 8A A0 22 32 <.TJ..d....[..1"2\r\n00000c90: 15 03 FD 08 2A 1C 85 8A 04 93 D5 C0 B6 AC 00 A6....*...........Ir\n00000ca0: B9 23 5D F0 70 00 35 4D 7E F8 81 75 F6 F7 D8 EB.#.p.5M~..u....Ir\n00000cb0: A2 FF 09 B6 77 71 8B 3F 77 C9 0B D6 79 87 8A 1F ....Wq.? W...y...Ir\n00000cc0: 87 DD AA 57 0E EF 90 7D DB 39 EA 54 DD 69 01 0C...W...}.9.T.i..Ir\n00000cd0: 42 82 F0 DD AB 57 EC A8 1A 36 A8 3F 18 4F EA FB B....W...6.?.0..Ir\n00000ce0: F3 EE B8 1C 35 E7 4D 2F 21 C9 A8 0F 62 B9 E3 FE....5.M/!...b...Ir\n00000cf0: E5 F7 BC 73 83 17 11 38 89 B7 2C FA BD FA 4A 03...S...8.:...J.Ir\n00000d00: DE 28 42 DF EA 98 F2 98 8A 98 AA 98 CA 90 CA 98 .(B.............Ir\n00000d10: E2 33 C3 7B A4 43 6F 87 F7 C8 9F 4E E9 A6 EF 53 .3.{.Co....N...SIr\n00000d20: BA 28 4F A6 31 0D EF 2A 33 31 B5 31 95 31 15 31 .(0.1..*31.1.1.1\r\n00000d30: E5 31 0D 7C CA EA 98 06 7E A9 43 FB 52 C8 F8 1E.1.I....~.C.R...Ir\n00000d40: E4 C9 D8 8E 14 53 3A 1D DF B3 98 C6 7A 3D AD 8F.....S:.....Z=..Ir\n00000d50: FC DC C6 34 CA 11 D3 F7 48 C7 83 3E 32 8D F5 F1...4....H..>2...Ir\n00000d60: BB 64 FC 6E 6E 43 2A A2 DE 64 D1 21 75 31 B5 31.d.nnC*..d.!u1.1\r\n00000d70: 9D F2 BB F8 3D F1 BB 6D FC 6E 1B BF DB C6 EF 36....=..m.n.....6Ir\n00000d80: 59 4C 23 BD 89 FD 65 62 FF 99 D8 2F 26 F6 AB 89 YL#...eb.../&...Ir\n00000d90: F2 4C 94 67 A2 3C 13 E5 E9 28 2F F6 9F D2 71 5C .L.g.<...(/...qI\r\n00000da0: C5 34 8D E3 28 22 4E 44 1C 47 11 F1 22 A6 E3 17 .4..(I"ND.G..\"...Ir\n00000db0: E5 64 2E 7E BF 89 E9 F4 DD D3 5D BF 7A 05 C0 BE.d.~......J.Z...Ir\n00000dc0: C9 07 C5 5E E7 05 3B 3B 3A BA 32 01 50 D7 EC EC...^..i;:.2.P...Ir\n00000dd0: CD 95 09 60 40 7E DC 2B C6 D3 2A BF 9A 84 54 C4...'@~.+..*...T.Ir\n00000de0: 54 C5 D4 C4 34 B4 41 6B 43 48 23 5D C4 16 2D 5D T...4.AkCH#J..-J\r\n00000df0: 21 8D F4 D2 C6 34 F2 C9 2C CA E1 31 9D B6 1B F9!....4.:,..1....Ir\n00000e00: 54 A4 57 91 4E 47 BA 88 15 13 B1 63 22 B6 4C C4 T.W.NG.....cI".L.Ir\n00000e10: 9E 89 7D 69 42 DF 5E B3 77 07 C7 E3 6A 32 AA AF..}iB.^.W...j2..\r\n00000e20: 42 37 9C 0C 9B 62 D8 F8 F9 94 4C D4 F7 CA F1 A4 B7...b....L.....Ir\n00000e30: EC 15 75 92 0F 7B C9 F1 B8 EC D5 2F D8 C5 C3 A8 ..u..{...../....IrIn00000e40: 60 67 87 C7 EC D7 3A BF 2B FC A4 EB 6D 78 8D 80'g....:.+...mX..Ir\n00000e50: CB E2 26 A9 26 CD 68 D2 B4 63 E5 2D 59 C5 0A 6B ..&.&.h..C.-Y..kIrIn00000e60: 40 74 0B D6 74 95 D5 B6 63 0D C6 B2 C8 AA 5B B2 @t..t...C.....[.\r\n00000e70: 9A 55 D6 96 DD E4 D4 46 D6 93 41 7E 87 79 B8 1D .U.....F..A~.y..\r\n00000e80:5F CB EE 75 62 23 EB FA 26 57 F9 6C CB 61 71 E9 -..ub#..&W.1.aq.IrIn00000e90: 46 D6 F5 4D 3EC1 D7 72 38 AD DB C8 BA B6 C9 A7 F..M>..r8.......Ir\n00000ea0: F8 5A C2 C0 9A 8D AC EB 9B 7C82 AF 25 7C AC DA .Z.......I..%I..\rIn00000eb0: C8 BA BE C9 27 F8 5A C2 C7 8A 8D AC EB 9B 5CE5 ....'.Z.......1l.Ir\n00000ec0: 33 2D E1 63 57 61 60 5A C2 C0 AC 0E A7 69 39 9C 3-.cWa'Z.....i9.Ir\n00000ed0: 66 75 58 4C CB 61 31 AB DD 6B 5A 76 AF 59 ED 26 fuXL.a1..kZv.Y.&Ir\n00000ee0: DD B2 9B 4C EC A6 2B F6 BE 2C 3E B3 4E 51 97 77...L..+.:,>.NQ.w\r\n00000ef0: C3 6B 08 3A 1C 17 79 53 8D 4F 86 B7 D5 E3 DB DE.k.:..yS.0......Ir\n00000f00: 7E AF BA 29 92 93 61 A0 C3 AA F9 BD 4C FE D8 3B~..)..a.....L..;\r\n00000f10: CD BB E5 B0 A9 EA FB 3F 5E BC 60 E7 93 9B 86 1A .......?^.'.....\r\n00000f20: D9 1F 37 9F AB F1 47 DA CC 7D 13 FE 7F 23 DC 7C..7...G....#.I\r\n00000f30: AF FE 31 E1 87 87 E4 1A EB 6F F2 BF C9 FF 26 FF..1......0....&.Ir\n00000f40: 9B FC AF 91 FF D5 61 81 59 38 40 2C 86 03 66 E1......a.Y8@,..f.Ir\n00000f50: 81 A5 B0 C0 34 1C 30 0B 0F A8 BF C5 0D FD DA B0....4.0.........Ir\n00000f60: C2 FF 8A 3B 1E C3 1B 34 D4 9D E2 36 9F F4 9B C3...i...4...6....Ir\n00000f70: D3 DF 7E F2 D1 B5 10 0A EA 14 9F CA 6E 41 85 57..~.........nA.WIr\n00000f80: EC E4 F0 F0 20 AF 8B 5E 62 42 AF 10 D7 FE C9 79 ......^bB.....y\r\n00000f90: 72 9B F7 EB 82 1D 9C B2 37 D5 78 90 F7 D9 E1 7E r.......7.X....~\rIn00000fa0: C2 BF 4F D9 D9 DB 58 73 F6 F6 34 49 D9 F9 7E D2..0...Xs..4I..~.Ir\n00000fb0: 8C 27 05 3B 3F CD EB 8F 20 1D 16 61 53 F3 E3 97 .'.;?.....aS...Ir\n00000fc0: E6 F8 BC C9 9B 82 75 73 CF 57 8D 02 9F DF 17 6D......us.W.....mIr\n00000fd0: 96 EF 05 EE 2E 9E 08 77 96 1E E8 76 12 EF C3 0D.......W...V....Ir\n00000fe0: D8 20 EF 9D F4 B0 B9 2B 9B 87 17 EC 5D 71 57 D6 ......+....JqW.\rIn00000ff0: CD F8 21 D8 10 19 C9 68 D4 2F 06 B4 F7 4B 83 4A..!....h./...K.JIr\n00001000: 75 97 5E 1C 57 EC 30 1F BD 2E CA BB FB 86 62 9B u.^.W.0.......b.Ir\n00001010: 64 94 BE E6 25 57 92 1D F5 F3 BB 3A 51 3E 52 77 d...%W..:..:Q>RwIr\n00001020: 70 50 7D B9 4A 7D 39 85 0E 89 F5 DA 57 1C 95 FD pP}.J)9.....W...Ir\n00001030: 42 60 B0 C2 6E 94 4A 68 5B C9 7E FB 70 BA BF FF B'..n.Jh[.~.P...Ir\n00001040: FE BB DF F3 D1 6D 07 CA DD E4 4D 7D 72 71 E8 EB.....m....M)rq..Ir\n00001050: CF 9B 71 D1 74 EF A7 5D 41 45 97 41 03 05 0D 4E..q.t..JAE.A...NIr\n00001060: 9A BC 5F 76 F7 87 77 FD 82 BA A4 29 06 EF 13 AB.:_V..W....)....Ir\n00001070: 43 3F 10 29 69 48 C1 C2 6A CC 3E 44 C5 75 1A BE C?.)iH..j.>D.u..Ir\n00001080: 8A 70 43 24 EB 1A 3F 3C E9 9C 3F D4 90 48 33 8D .pC$..?<..?..H3.\r\n00001090: 0F DC 92 CA 28 BD A8 8E 4F 3A A7 F9 88 4D BB 90 ....(...0:...M..Ir\n000010a0: 75 2E 13 9E 42 9B C5 16 7D 8C 97 78 A6 B3 0E 78 u...B...}..X...xIr\n000010b0: 89 82 94 13 8F 2A B2 CB 2B 79 25 AC BB 76 FC CA.....*..+y%..V..Ir\n000010c0: 1A 7E 7D 8D 39 C9 A6 33 34 CF D4 BC 3C 3C FB E9 .~}.9..34...<<..\rIn000010d0: C3 DB 15 35 C3 18 F4 72 F4 2D A8 6A 1F 46 A6 46...5...r.-.j.F.FIr\n000010e0: A7 31 D4 99 96 2F 5F CF 14 A1 B6 53 76 51 FD 3A.1.../_....SvQ.:\r\n000010f0: 2C 41 84 AD 7B 1A B6 F8 33 9D BE 16 2A E8 0D 3B ,A..{...3...*..;\r\n00001100: 87 15 78 15 8F 58 91 A8 0A 58 31 8F 58 79 A9 31..X..X...X1.Xy.1\r\n00001110: AB 50 15 A6 ED 34 F5 FC 11 30 F9 A0 EC 3F EC 5D.P...4...0...?.JIr\n00001120: 94 83 A2 4E DE 14 9F 93 77 D5 20 1F BE 98 07 13 ...N....W.::..\rIn00001130: CF 16 C1 B4 7F 7E 78 72 F0 FA 3B CF 02 0E CF F0....~xr.......Ir\n00001140: 4C 28 B9 74 23 94 94 72 8B 50 7A B2 E9 65 20 D9 L(.t#..r.Pz..e.Ir\n00001150: 67 00 C9 B5 06 92 4E 23 82 B2 15 04 3D A9 DD 0A g.....N#....=...\r\n00001160:7E 78 BA 3B 7E B8 78 02 3F D3 69 23 5B 84 02 DE ~X.;~.X.?.i#[.:.\rIn00001170: EE F3 F1 79 D1EC B1 7A 94 77 81 A2 19 34 A0 7C ...y...Z.W...4.I\r\n00001180: 84 86 14 73 D8 E0 CA FA 3A F40D 94 83 BC 05 68 ...S..:.:......h\rIn00001190: BC 29 07 37 93 3A 39 CF 87 00 48 F5 29 B9 48CE .).7.:9...H.).H.\rIn000011a0: 2E 1E F1 21 A1 9C 5B C4 C7 9B CB D3 F3 CB 5F BE ...!..[......:_.\r\n000011b0: 0B 7C C4 06 AE 49 7D 71 76 F1 12 F0 7E 26 50 CC....I)qV...~&P.Ir\n000011c0: 16 A0 38 BE 08 94 CD 3A CC FA FE B2 1C EE 0F EB..8....:........Ir\n000011d0: 72 F6 7E 54 8E EB 86 BA 6F DA 41 F3 20 89 83 F0 r.~T....0.A....\r\n000011e0: 73 FE 48 32 3F 60 7C C1 E0 D3 C5 01 43 4B BD E6 s.H2?'I.....CK..\r\n000011f0:BE F6 F0 99 69 BA 56 8D 4E 79 7B 5B 8C 8B 61 B7 ..:.i.V.Ny([..a.\r\In00001200: A8 AF 24 67 B7E5 75 5C 79 22 C1 E2 F0 67 1B 87 ..$g..u\ly\"...g..\rIn00001210: 9F 0D 27 83 9B 62 4C BB 36 D6AB FA FD 7C CC 46 ..'..bL.6....1.F\r\n00001220: C5 98 58 59 3E 40 AE CE 87 3D F6 E7 A4 6A 3017 ..XY>@...=...j0.Ir\n00001230: 41 02 1B E5 68 B8 5F DC C6 5C 28 C4 27 A3 1A AB A...h._..11(.'...\r\n00001240: 60 B7 1A 0C 72 76 FF 30 BA 2F 86 24 A7 AC 7A AC'...rV.0./.$..Z.Ir\n00001250: EE E7 F5 3D FB AB 18 57 8C D6 48 EC FC 58 73 3F ...=...W..H..Xs?IrIn00001260: 2E 0A 76 5B 4D C6 50 FE 53 C1 EA F2 0B AB 8B 4F ..V[M.P.S......0\rIn00001270: E0F1 6A B2 61 09 C2 6E D5 AF 86 28 1E 94 21 D7 ..j.a..n...(..!.\rIn00001280: 2F EA 9A DD D1 7EB3 18 43 A3 A2 6E 4A 94 EE B3 /....~..C..nJ...Ir\In00001290: 03 86 59 98 FD C8 8E D8 31 7B CD4E D8 BF D9 4F ..Y.....1.N...0\r\n000012a0: EC 67 86 C5 9B 9D B1 B7 EC 17 06 BB 65 17 EC 57.g..........e..W\rIn000012b0: F6 9E 5D B2 0F EC 37 F6 3B 9B 0C 31 B3 FE F1 AF..J...7.;..1....Ir\n000012c0: BA 5B 8D 0B 96 B3 1B D6 65 3D 06 7D D8 1D BB 67 .[......e=.}...g\rIn000012d0: 25 FB 0F FB C8 FA 6C C0 86 AC 62 23 F6 27 1B B3%.....1...b#.'..Ir\n000012e0: 9A 35 6C C2 3E B1 CF EC 0B 7B 60 7F 85 FE E8 DD .51.>....{'....\r\n000012f0: F4 7D 3F DC 96 EC B6 3F 2B F2 1D D2 C2 A6 B0 EB .}?....?+.......Ir\n00001300: F4 36 95 89 8C C6 68 AB 49 25 A7 45 AF 9C 0C 92.6....h.I%.E....Ir\n00001310: C3 6A B8 60 5D E1 50 A9 8D 75 41 00 98 B7 18 98.j.'J.P..uA.....Ir\n00001320: 7E DE 4C 8C 4D 76 5B 03 8B 6A CC CE 18 6D 38 E6~.L.Mv[..j...m8.Ir\n00001330: 9A B7 2D BE 6A 5B 7A D1 B6 B8 72 1B 8C 4B 3E 6D..-.j[Z...r..K>m\r\n00001340: 5C 0A 33 11 F7 BB F2 14 4B 87 F6 29 FD E8 38 99 11.3.....K..)..8.\r\n00001350: 9E 50 C6 B1 7F 27 2A 4A E9 28 9C 4A B7 3D 53 2E .P..'*J.(.J.=S.\r\n00001360: 1B 25 2A 7F 54 47 1E 80 72 99 DF 89 93 97 A2 14.%*TG..r.......Ir\n00001370: CA F0 B5 E4 79 90 F7 C2 FD 96 5A 39 93 28 F8 1A ....y.....Z9.(..Ir\n00001380: 74 C4 43 BE 05 D5 2A AD BC BF E2 B9 B0 9F 57 40 t.C...*.......W@Ir\n00001390:0B 9D BD 53 5B 21 5E AC E0 25 29 EF F1 84 9F F6 ..S[!△..%).....\r\In000013a0: 33 8A C2 1C A4E0 1F 49 3A 2E 97 FE EC 9C 2E 23  3......I:......#\r\n000013b0: 24 74 2A AC 00 34 3A 95 A5 4701 35 94 D2 71 11 $t*..4:..G.5..q.\r\n000013c0: 95 2B F8 3C 24 4D 81 56 D0 1D 00 F8 20 04 4EE2 .+.<$M.V.... .N.Ir\n000013d0: 93 F0 2B 74 46 E7 F9 D2 E7 A5 3F 9A DA E5 E7 7B..+tF.....?....{Ir\n000013e0: 12 5E 1C 9E EB F9 A9 29 E3 6E F3 D4 B4 34 AD 2C.^.....).n...4.,\r\n000013f0: CC 27 8B 53 49 98 21 F6 E7 66 82 93 B9 39 20 CC .'.SI.!..f...9.Ir\n00001400: 00 97 B0 FD 6D C6 BE 6C EA B7 65 1B 53 CE A6 CB ....m..l..e.S...\r\n00001410:23 16 7D 7C D4 76 5B 86 01 60 55 87 DF B4 68 CA #.}l.v[..'U...h.\r\n00001420: B2 AD 29 1F 54FD ED A6 6C D7 98 32 17 6E 8B 2D ..).T...1..2.n.-\r\n00001430: CB B6 B6 1C F5 D8 D1 96 ED 922D 0B BE C1 96 C5 ..........-.....\r\n00001440: 1A 5B 76 1C 36 CB 9F 40 9B F2 A7 46 C2 BB 38E1 .[V.6..@...F..8.Ir\n00001450: 6F 28 9B 3E EB 7F DA 1F C0 53 FC 80 62 00 4A 1B0(.>....S..b.J.Ir\n00001460: 6F 43 5E 9A 8C 72 60 1F 74 3E A9 A5 F3 71 01 E5 0CΛ..r'.t>...q..\Ir\n00001470: 4F 17 C9 6A 95 23 8B 7B B4 8C E0 D5 2F E8 E5 E3 0..j.#.{..../...\r\n00001480: 17 4A 5A EF A9 2B 05 4B 33 36 58 37 DD 02 42 CF.JZ..+.K36X7..B.Ir\n00001490: 09 58 2B 79 E5 94 F7 37 56 50 4E 5E 79 F0 EC 25.X+y...7VPN^y..%\r\n000014a0: F7 97 62 60 9F CE FB F4 8A AE FB D0 AC 45 5C A9..b'.........EI1.Ir\n000014b0: 5E B0 2C E7 36 EF F9 9E 5E C5 17 97 ED AD 0B F6 Λ.,.6...^.......Ir\n000014c0: DC 52 1D 0C EF C8 1B DD 2F 33 63 BB 6D 63 3B 22.R....../3c.mc;\"\r\n000014d0: D8 8E C3 5C 08 AD 9F 6D 3A 76 87 3D E6 76 D3 79...1l...m:V.=.V.y\r\n000014e0: EE 36 33 D3 3B 6C 33 E7 2D 67 C7 9D 66 B6 64 41 .63.;13.-g..f.dAIr\n000014f0: E9 A6 AD A6 5E BB D5 5C 42 A8 90 DA 3F 71 D6 76 ....^..1\B...? q.v\rIn00001500: 53 DC DA 85 67 5A 36 9F CE 5B DF E3 9A 14 56 C1  S...gZ6..[....V.\rIn00001510:D9 1B 97 3B AE 1B C1 8E C5 D2 9A 21 37 23 DB C3 ..i.......!7#..\r\In00001520: 36 40 73 DF E331 A0 31 5F 9A F6 A7 53 FE E3 84  6@s..1.1_...S...Ir\n00001530: DF 8C F3 5E 31 C8 C7 1F DB 3844 72 E6 10 09 52 ...^1....8Dr...RIr\n00001540: 69 3B 6C CF B1 8D 4D 30 5D 2E C1 B6 B5 6B 047E i;l...M0]....k.~\rIn00001550: 70 6F 81 AD 59 37 E3 A7 6E 8B 7B D4 7A C6 8F 7A p0..Y7..n.{.Z..Z\r\n00001560: 3C 0F B7 31 EC F4 88 5B 2D D7 E3 56 64 6D 71 BB <..1...[-..Vdmq.Ir\n00001570: 32 8F AB ED 25 69 BC 72 B3 80 35 6D 22 F5 E2 0E 2...%i.r..5m\"...\r\n00001580: 87 16 21 6D D7 A3 37 44 8E 35 AC 92 AE 45 6A 28:.!m..7D.5...Ej(Ir\n00001590: 2E B0 5F D2 7E D6 16 71 8F 46 A9 A3 DD 9D A2 3B.:_.~..q.F.....;Ir\n000015a0: 85 A1 1D A9 A4 5F 91 28 EC 42 51 F0 30 CF 7F FD ....:_.(.BQ.0..\r\n000015b0: CF 99 74 D1 66 C4 16 9B 59 D8 5E AD 3A 54 CB 1B..t.f...Y.^.:T..Ir\n000015c0: 29 72 A5 3E B4 D8 4C 3D 7A 4E 3B 6C A6 30 52 C1)r.>..L=zN;1.0R.\rIn000015d0: 2F 72 92 14 DF 2D D4 10 42 F6 2D 77 50 CF DD 3E /r...-..B.-wP..>\rIn000015e0: 49 F1 77 19 D3 57 58 92 5C DE 43 A5 1B 56 00 F7 I.W..WX.11.C..V..\rIn000015f0: 5C 4B DA FE A3 8B 67 74 69 21 5C C0 A5 68 0F 4F 1IK....gti!ll..h.0\rIn00001600: E8 66 B3 BF 0E 9B D1 5D E6 80 69 8D BD 0C 5D 9C.f.....J..i...J.Ir\n00001610: A5 32 BA 9F 6A FC 69 0A 5D EC 32 58 17 74 BC 60.2..j.i.J.2X.t.'Ir\n00001620: 1C 16 2B 0A 4F 9B 85 B5 23 58 19 5F B2 66 B2 30..+.0...#X._.f.0\r\n00001630: 11 6D 35 A4 54 A2 FD F9 86 A6 CB C9 36 F5 A7 32.m5.T.......6..2\r\n00001640: 74 51 53 FB 53 12 4B 56 E6 E4 A2 75 A4 7A B3 75 tQS.S.KV...u.Z.u\r\n00001650: C4 A8 C8 53 A1 8D CD 7B A4 B9 80 46 D8 20 BD 6D ...S......F..m\r\n00001660: BB 18 B5 D9 38 C5 98 1C 85 F7 F1 09 2D 56 A0 41 ....8.......-V.AlrIn00001670:72 D0 5B 0D 1F 88 DD 56 A0 ED 7B A7 F5 8B 90 DA r.[....V.......\r\In00001680: E2 76 88 DD 16A1 E7 EF 9F C4 72 34 81 6F 88 26 .V........r4.0.&Ir\n00001690: F0 F4 39 D6 23 BC D1 A5 FE B46D FE 99 2F 7B EA ..9.#.....m../.\rIn000016a0: 17 4E 0B 37 FD E8 7C 50 49 B3 BE DE 4F 82 CA7B .N.7..IPI...0..{\rIn000016b0: 62 E4 DB 7B 3F 9E 70 AF E4 9C 3F 4E B7 E1 94 22 b..{?.p...?N...1"\r\n000016c0: 9F 25 E8 49 2B 56 4A FF 8B E0 63 0C 72 D9 46 F8.%.I+VJ...C.r.F.Ir\n000016d0: 96 20 E2 7C 80 70 BA 8C 74 B0 70 BC F1 98 5F 5D ..l.p..t.p..:_J\rIn000016e0: 28 9E F2 B8 1F 76 58 1D 38 FD B3 03 B4 6A 1B 36(....vX.8....j.6\r\n000016f0: 5B C4 BC DE 21 64 F6 CF C4 CB 76 58 24 48 87 67[...!d....vX$H.gIr\n00001700: C2 7C D9 D1 56 66 03 CC F5 B3 60 DE 32 18 64 A2...Vf....'.2.d.Ir\n00001710: 23 1D EE F2 2D 4C EB 1E 80 E1 9A 6E 88 DC 51 CA #...-L.....n..Q.IrIn00001720: 37 6D EF E8 FF 33 30 9D 6B FF 5F 19 48 05 F4 C0 7m...30.k.-.H...Ir\n00001730: E2 41 CB 0E 49 13 3C 2E 09 F4 2F 15 F8 2C EF AC .A..I.<.../.:,:.\r\n00001740: 2B 13 97 00 BA 9D 4F 4E B7 C0 02 41 0B 89 52 C1+.....0N...A..R.Ir\n00001750: E0 94 DE DD 3D C1 D7 C3 4C FE 2B C0 00 67 6E DA....=...L.+..gn.Ir\n00001760: DE 0D 0A 65 6E 64 73 74 72 65 61 6D 0D 65 6E 64...endstream.end\r\n00001770: 6F 62 6A 0D 36 30 32 20 30 20 6F 62 6A 0D 3C 3C  obj.602 0 obj.<<\r\n00001780: 2F 46 69 6C 74 65 72 2F 46 6C 61 74 65 44 65 63  /Filter/FlateDec\r\n00001790:6F 64 65 2F 4C 65 6E 67 74 68 20 34 34 34 3E 3E  0de/Length 444>>\r\n000017a0: 73 74 72 65 616D 0D 0A 48 89 8C 53 C1 8E 9B 30 stream..H..S...0\r\n000017b0: 10 BD F3 15 D3 43 A4 EC 81 4220 21 4A 15 45 DA .....C...B !J.E.\r\n000017c0: 65 B7 52 0E 4B B6 4B AA 3D 13 7B 48 91 C0 4636 e.R.K.K.=.{H..F6\rIn000017d0: 54 CA DF D7 E3 81 AD 54 F5 90 03 9A 67 FB 3D CF T......T....g.=.Ir\n000017e0: 9B F1 B0 F8 F2 56 86 8F 52 5F 30 4C BF C6 F0 8E.....V..R_0L....Ir\n000017f0: 56 8F 46 60 98 BF 56 7D B0 58 3C 6B 31 76 A8 86 V.F'..V).X<k1V..Ir\n00001800: 02 51 A2 9C 4F ED 37 78 33 5A 94 38 C0 32 3F 3E .Q..0.7x3Z.8.2?>\rIn00001810: 1F 55 33 3C 38 F2 51 89 76 94 38 B3 FE 4F 7A C2 .U3<8.Q.V.8..0z.\r\n00001820:6B A3 FE 52 28 0F 2C 8B 8F D7 F2 E3 47 D1 74 97 k..R(.,.....G.t.Ir\In00001830: D1 96 95 B2 85FE 3D DA F3 E9 1C 3E E9 36 D7 2A ......=....>.6.*\r\n00001840: FC 49 34 52 9F 9B A1 75 AA FB04 20 AA B6 AD 2C .I4R...u... ..:,\rIn00001850: DC 47 8E E9 FE 17 25 73 DD 51 C5 36 08 A2 C936 .G....%s.Q.6...6\rIn00001860: 44 73 21 75 A3 A4 99 BC C3 85 2A 09 82 55 02 B2 Ds!u......*..U..Ir\n00001870: 11 C3 BC F4 41 74 AE 7B 5E 5F DE EC 80 DD 51 D5 ....At.{^_::..Q.\r\n00001880: 1A 52 E6 C9 B1 9F B8 00 D1 BB 03 76 30 37 58 B2.R.........v07X.Ir\n00001890: D7 07 90 58 D3 C1 C9 48 34 8D BA DE DB 9B 59 57...X...H4.....YWIr\n000018a0: 8E 7D DF 22 15 00 B1 DF 43 25 7D 74 6E 1C AF A8.}.\"....C%)tn...Ir\n000018b0: 3A 84 E8 BE 86 90 CA 8B CE B7 1E 21 E1 5B 56 EC :..........!.[V.\r\n000018c0: 5D 68 89 B6 AF 04 9A 4A 5D 31 D8 AF EA 03 EC B7 Jh.....JJ1......\r\n000018d0:BB 03 A5 FB E7 6C C7 8A 4B 2D 7E 55 66 62 C6 71 ..::.1..K-~Ufb.q\rIn000018e0: 96 1D 82 7D 127B EC 82 C3 15 E3 47 C2 82 71 4E ...}.{..::.G..qN\Ir\n000018f0: 18 19 BF 38 BC 5E 79 EC 82 C33B C6 2E E7 7E C3 ...8.^y...;...~.\r\n00001900: 78 43 38 63 8E 0B E4 65 CA 9A CD 1E 26 BB 2991 xC8c...e....&.).IrIn00001910: D2 D4 33 53 7F 1B E1 75 C6 57 A6 B4 41 16 36 EC..3S..u.W..A.6.Ir\n00001920: 6F 4D 3E 36 09 6D AC 39 51 42 89 48 B2 65 46 46 0M>6.m.9QB.H.eFF\Ir\n00001930: 92 6D C2 3D A0 0D 87 39 3D 27 A4 AE D0 48 7C 3E.m.=...9='...H|>\r\n00001940: 81 18 8D 71 6F E4 07 22 9A BB DD 28 FC 1C AE 5E ...q0..I"...(...^\r\n00001950: F7 A4 F2 1F CF E5 FC CF D0 EA F4 3D F8 23 C0 00...........=.#..Ir\n00001960: 1C F3 22 18 0D 0A 65 6E 64 73 74 72 65 61 6D 0D..1"...endstream.Ir\n00001970: 65 6E 64 6F 62 6A 0D 36 30 33 20 30 20 6F 62 6A  endobj.603 0obj\r\n00001980: 0D 3C 3C 2F 46 69 6C 74 65 72 2F 46 6C 61 74 65  .<</Filter/Flatelr\n00001990:44 65 63 6F 64 65 2F 4C 65 6E 67 74 68 20 34 35  Decode/Length 45\rIn000019a0: 31 3E 3E 73 7472 65 61 6D 0D 0A 48 89 8C 53 4D 1>>stream..H..SM\r\n000019b0: 8F 9B 30 10 BD F3 2B DC 43 A4EC 81 F2 95 B0 A1 ..0...+.C.......IrIn000019c0: 8A 22 ED B2 5D 29 87 90 ED 92 6A CF 60 0F 2912 .\"..J)..:.j.'.).\r\n000019d0: D8 C8 86 4A F9 F7 9D B1 61 2B 55 3D E4 80 FC 3C...J....a+U=...<Ir\n000019e0: F3 DE CC F3 D8 AC BE BC 95 FE 93 50 35 F8 C9 D7...........P5...Ir\n000019f0: 90 BD 83 51 93 E6 E0 E7 A7 6A F0 56 AB 17 C5 A7...Q.....j.V....Ir\n00001a00: 1E E4 58 00 08 10 4B D6 7C 63 6F 5A F1 12 46 B6..X...K.IcoZ..F.Ir\n00001a10: CE 8F 2F 47 D9 8E 0F 48 3E 4A DE 4D 02 16 D6 FF../G...H>J.M....Ir\n00001a20: 49 CF 70 6D E5 5F 0A F5 61 EB E2 E3 54 7E FC 28 I.pm._..a...T~.(IrIn00001a30: DA BE 9E 4C 59 49 53 A8 DF 93 B9 9C 2F FE 09 44 ...LYIS...../..D\rIn00001a40:f.:.0t@. :::.vE7\r\n00001ab0: C8 2B AA 1E 58 70 DF 40 48 65 45 97 DB 00 2C 76.+..Xp.@HeE..:,vIr\n00001ac0: 55 22 E7 9D 2B 01 66 A8 38 E8 4A 5E C1 DB 47 CD U\"..+.f.8.JX..G.Ir\n00001ad0: 81 ED B3 CD 81 DA FD 93 4B 9D A2 6E F8 AF 4A CF........K..n..J.Ir\n00001ae0: CC 30 4C D3 83 B7 8F 43 8B 71 41 9C 38 9C 20 4E  .0L....C.qA.8.N\r\n00001af0: 1C 27 79 45 BC 75 78 4B 38 8B 11 C7 61 94 D9 3E  :'yE.uxk8.:.a..>\rIn00001b00:73 C5 DD 52 7F B6 12 EF 88 54 B9 6A 3B AA CC 11  S..R.::.T.J;.:.Ir\In00001b10: 27 3B 17 C8 A93C 25 93 DA F5 78 C2 C0 26 42 BC ';.:.<%.:.X..&B.\r\n00001b20: C9 6C 00 31 06 28 B9 7D 74 8167 72 41 C9 AD 2B  .1.1.(.}t.grA..+\r\n00001b30: 8A D8 DB A7 24 79 74 81 94 24 59 E2 26 60 0DE6  :::.$yt..$Y.&'..Ir\n00001b40: B3 41 67 89 66 42 0F E2 F3 02 F8 A4 35 DE 90 7D.Ag.fB..:.:.5..}Ir\n00001b50: 0E C1 32 EB 56 C2 E7 D3 1A D4 40 2A FB B9 57 B9:.2.V.:::.@*..W.Ir\n00001b60: FC 31 B4 3B BF 7A 7F 04 18 00 EF C3 22 C8 0D 0A.1.i.Z.:.:.I"...Ir\n00001b70: 65 6E 64 73 74 72 65 61 6D 0D 65 6E 64 6F 62 6A endstream.endobjr\n00001b80: 0D 36 30 34 20 30 20 6F 62 6A 0D 3C 3C 2F 46 69  .604 0 obj:<</F1Ir\n00001b90: 6C /4 65 72 2F 46 6C 61 /4 65 44 65 63 6F 64 65 lter/FlateDecodelr(n00001ba0: 2F 4C 65 6E 6/ 74 68 20 36 39 30 3E 3E 73 74 72  7Length690>>str\r\n00001bb0: 65 61 6D 0D 0A 48 89 9C 55 5D 4F 14 41 10 7C DF eam..H..0J0.A.I.Ir\n00001bc0: 5F D1 8F FA C0 DC F4 F4 F4 74 4F 42 48 3C 4D 4C-:::::::.t0BH<MLIr\n00001bd0: 44 1F 0C F/ 46 88 21 08 46 90 A0 88 41 FE BD 35 D...F.!.F...A..5Ir\n00001be0: 7B 1F EC 1D CB 81 E4 B2 7B BB D9 AE AA 99 9E 9A  {......:{.:::::.IrIn00001bf0: 9A C9 9B EB 9B EF 67 C7 27 37 B4 BB 3B 99 4E AF:.:.:-g.'7..i.N.Ir\n00001c00: FE D2 A1 68 A8 D5 95 AC 86 5C 2A A9 95 90 B8 14:.h.....11*.....Ir\n00001c10: 32 8D 21 46 36 3A 9A CC EE 7E 9E D2 E4 E3 F1 DD2.!F6:...~......Ir\n00001c20: D5 9F 1B DA DB 9B BE 7B 4B 1D 53 0C E6 14 F1 A7 .......{K.S..::.\rIn00001c30: 46 17 DD E4 FD 41 A4 6F BF BB 9C 82 54 26 4B 1E F....A.0....T&K.Ir\n00001c40: 98 2B B1 85 2A 4E 3B 39 54 94 5D 9F 76 67 5D 83.+..*N;9T.J.Vg].Ir\n00001c50: 44 69 B8 06 BF E8 A4 04 55 E8 27 09 5C 84 72 90 Di......U.'.1l.r.\r\n00001c60: D4 EE 55 CB BC 7E 53 29 17 50 92 09 0A DD 88 25..U..~S).P.::..%\r\n00001c70: E4 E7 D1 63 7E 42 1E BC F0 36 76 65 B4 C1 C9 72...C~B...6ve...rIr\n00001c80: 0C 45 F3 A2 FE 39 FC E8 63 A9 3E 1F CF 36 FE 82.E...9..C.>..6..Ir\n00001c90: AE 1A F8 39 D4 A2 83 D9 F2 76 FA 45 7D DF CF BA...9.....V.E}...Ir\n00001ca0: 01 E8 D9 9D F6 BB 4C 9F 88 E9 1C D7 07 EA 7E 35......L.......~5Ir\n00001cb0: 6D FC 98 B8 66 2C 86 A4 46 60 B9 06 A5 93 CB 1E m...f,..F'......Ir\n00001cc0: 37 BF FF E8 0E BA CF DD 21 2A E1 04 3B 8A F4 F5 7.......!*..i...r\n00001cd0: 71 B0 05 8D 78 D6 3A A4 D8 31 C8 C3 42 0B A2 6D q...X.:..1..B..mIr\n00001ce0: 0C C5 D0 26 AE B5 0D 7F 64 10 71 01 D9 EF D0 80...&...d.q.....Ir\n00001cf0: 42 B7 78 39 C7 85 D9 C0 5F DC FC 75 4F 9B 93 A1 B.x9...-..u0...Ir\n00001d00: 95 C5 18 FD 48 59 61 1E 2D 51 CA 3D 2D 67 6F 13 ....HYa.-Q.=-g0.IrIn00001d10: 5A 91 0F A0 0A A4 68 E4 47 90 62 3A 86 1A 0A 96  Z.....h.G.b:....IrIn00001d20:1E A6 EE F9 7F 05 C7 90 CF 10 F4 17 0B 8E 21 9F .............!.Ir\n00001d30: 16 94 F8 52 C151 E4 50 70 69 59 D6 41 70 48 DB .:.R.Q.PpiY.ApH.Ir\n00001d40: 18 99 92 58 E0 5C 48 33 7C C53E F7 F8 E2 9B 68 ...X.1IH3I.>..:.h\rIn00001d50: 0D 0E D0 DA 37 18 05 3E 69 34 69 C3 1F A8 EE87 ....7..>i4i.....\rIn00001d60: 54 95 A4 E0 B9 A8 D4 9A 06 93 E1 A7 26 32 86 CA T...........&2..Ir\n00001d70: B1 04 1F C5 0D E4 DC 5E 22 37 86 5A 97 DB 68 56.......^I"7.Z..hV\r\n00001d80: 36 EB 33 73 B3 21 6D E7 70 44 18 8C 6C 1B 51 0B6.3s.!m.pD..1.Q.Ir\n00001d90: 99 AD 46 33 82 ED 83 6B 4C 8C 25 5D 29 26 76 44:.F3...kL.%J)&vD\r\n00001da0: 4E 1A 19 AB 30 FA 2F AE 35 69 7F 4E 3C 80 32 D2 N...0./.5iN<.2.Ir\n00001db0: 9F 85 C7 A0 09 FB 5E 3C BB 3B 01 3F A2 8A E3 46......^<.;.?...FIr\n00001dc0: 1E 81 22 74 DC B9 22 11 4B F4 11 28 4C 29 7E 0F ..\"t..I".K..(L)~.Ir\n00001dd0: 8D 21 23 5D 6E 87 11 A4 38 E4 22 12 2A B7 BD 80.!#Jn...8.1".*...\r\n00001de0: C9 71 1A 9A 5A 24 B4 55 5B E2 1B 76 95 A2 0F 7D.q..Z$.U[..V...}\r\n00001df0: 95 4A 86 0B 2D D6 54 A9 24 74 1B A7 64 E4 B4 19.J..-.T.$t..d...Ir\n00001e00: 67 6D 45 40 EC 62 F3 8C 5C BE AC D2 36 85 6A 79 gmE@.b..1l...6.jy\r\n00001e10: 33 2B 17 E4 1C 3D 61 B0 15 3D B3 14 6D C8 CD 38 3+...=a..=..m..8Ir\n00001e20: C8 C4 CA B8 21 4A F6 75 33 4C 67 2B 0B 4C 66 FC....!J.u3Lg+.Lf.Ir\n00001e30: A5 49 CC B0 9F 68 76 0D 83 04 9D AB B6 07 95 90.I...hV.........Ir\n00001e40: 5C 5A 87 4A B3 14 CA 2E BB 57 44 AF 67 E7 3D 90 IIZ.J.....WD.g.=.\rIn00001e50: E7 40 5E 04 74 5C AE 4A C2 92 34 53 C4 1E 40 FF.@^.tll.J..4S..@.Ir\n00001e60: 04 18 00 23 28 A8 39 0D 0A 65 6E 64 73 74 72 65 ...#(.9..endstrelr\n00001e70: 61 6D 0D 65 6E 64 6F 62 6A 0D 36 30 35 20 30 20  am.endobj.605 0Ir\n00001e80: 6F 62 6A 0D 3C 3C 2F 46 69 6C 74 65 72 2F 46 6C  obj.<</Filter/Fl\rIn00001e90: 6174 65 44 65 63 6F 64 65 2F 4C 65 6E 67 74 68  ateDecode/Length\r\n00001ea0: 20 34 30 35 3E 3E73 74 72 65 61 6D 0D 0A 48 89  405>>stream..H.IrIn00001eb0: 8C 52 41 4E C3 30 10 BC E7 15 CBA1 52 39 84 A4 .RAN.0......R9..Ir\n00001ec0: 49 55 15 54 21 41 0A 52 0F A4 40 8A 38 A7 F6 B6IU.T!A.R..@.8...Ir\n00001ed0: 58 4A EC C8 4E 90 FA 7B D6 76 5C 24 C4 A1 87 68 XJ..N..{.vlI$...h\rIn00001ee0: C7 F6 8C 67 76 E3 C9 D5 6B 15 3F 70 B5 C7 38 BF ...gV...k.? p..8.Ir\n00001ef0: 49 E1 1D 8D 1A 34 C3 B8 78 A9 BB 68 32 59 2B 36I....4..X..h2Y+6\r\n00001f00: B4 28 FB 12 91 23 0F A7 E6 0E 5E B5 62 15 F6 30 .(...#..:.^.b..0\r\n00001f10: 2D 36 EB 8D 14 FD 35 91 37 92 35 03 C7 C0 FA 9F-6....5.7.5.....\r\n00001f20: F4 88 47 21 7F 29 D6 07 A6 E5 E7 4B F5 F9 56 8A..G!).....K..V.\r\n00001f30: 76 3F 98 AA 96 A6 54 DF 83 D9 6D 77 F1 3B 1E 0B v?....T...mw.;..Ir\n00001f40: 25 E3 0F 4B B3 EA 9D E8 1B 52 5D 26 00 56 37 4D%..K.:.:.RJ&.V7MIr\n00001f50: 6D E0 32 72 6A EF 7F 92 BC 50 AD ED D8 44 51 32 m.2rj...P...DQ2Ir\n00001f60: C6 86 24 34 72 10 92 EB 31 3B EC 6D 27 51 34 CB..$4r...1;.m'Q4.Ir\n00001f70: 80 0B D6 87 A5 2B AC A5 E9 39 7D 75 32 3D B6 1B.....+...9}u2=..Ir\n00001f80: 79 50 90 7B 1E 1F BA 91 0B 90 50 02 61 7A 7D 82 yP.{......P.aZ}.Ir\n00001f90: A9 CF 7A 0D 1C 0F F6 60 AB 39 6A 21 8F 97 CE 26..Z....'.9j!...&\r\n00001fa0: E8 AA A1 EB 1A B4 0D 40 EA F6 50 72 57 29 0D F1.......@..PrW)..Ir\n00001fb0: CA BA 45 48 2E 1B 88 55 39 D1 EE D4 21 64 FE 96..EH...U9...!d..Ir\n00001fc0: 99 CF CE 14 47 D3 D5 0C 75 2D 8F 18 AD B2 F4 1E....G...u-......Ir\n00001fd0: 56 8B C5 BD B5 FB 73 B6 F4 8A FD 81 7D D5 7A 64 V.....S.....}.ZdIr\n00001fe0: A6 29 15 C2 DC E3 35 E1 7C E1 30 15 C2 B7 1E DF.)....5.I.0.....Ir\n00001ff0: 12 9E CF 1C A6 42 D8 73 E6 96 33 67 1E 17 84 17.....B.S..3g....Ir\n00002000: 7E 7F F4 1F 9D B2 E0 1B 22 2E 89 94 F9 9B 09 93~......1".......\r\n00002010: 8B 4D 92 E7 DE 2A 1D A5 9E 6C BB B0 BF F0 3C 32 .M...*...l....<2\r\n00002020: 36 68 4D 33 75 3F 30 09 D3 11 12 CF 8F A1 53 9D 6hM3u?0.......S.\rIn00002030:55 B9 CF BF A3 F0 C6 ED 6A FB 1C FD 08 30 00 BA U.......j....0..IrIn00002040: B0 11 AC 0D 0A65 6E 64 73 74 72 65 61 6D 0D 65  .....endstream.elr\n00002050: 6E 64 6F 62 6A 0D 36 30 36 2030 20 6F 62 6A 0D  ndobj.606 0 obj.\r\n00002060: 3C 3C 2F 46 69 6C 74 65 72 2F 46 6C 61 74 6544  <</Filter/FlateD\r\n00002070: 65 63 6F 64 65 2F 4C 65 6E 67 74 68 20 37 31 36 ecode/Length 716r\n00002080: 3E 3E 73 74 72 65 61 6D 0D 0A 48 89 CC 55 4D 6F>>stream..H..UMo\Ir\n00002090: 14 31 0C BD CF AF C8 11 0E E3 8D ED 7C 4A 55 0F.1..........IJU.Ir\n000020a0: FD 00 81 D4 43 D5 95 38 20 84 50 D9 96 C2 B6 2A ....C..8.P....*\r\n000020b0: 05 84 F8 F7 BC 64 76 76 3E BA DB 72 64 0F AB C4.....dvv>..rd...Ir\n000020c0: F1 3C 3F FB D9 89 31 2F CC CB E5 D7 A6 B5 C4 D9 .<?...1/........Ir\n000020d0: 9B 96 29 98 E5 E7 66 6B F4 69 66 63 47 C2 6A EC..)...fk.ifcG.j.Ir\n000020e0: 60 59 2C F9 A3 18 36 CB AB C6 93 48 9C 9C BD BE'Y,...6....H....Ir\n000020f0: B0 E6 FA 47 F5 E1 CE 87 29 DB ED F7 F8 6D DC B8...G....)....m..Ir\n00002100: 77 93 DE CD EB A3 30 1B 88 96 33 31 CF 99 79 4A W.....0...31..yJIr\n00002110: C5 04 7C 09 BB 19 F4 D0 82 5C DD 40 61 CE A0 8F..l......11.@a...Ir\n00002120: E2 29 DA AE 24 FE 49 BC CE EF 59 38 27 24 DE 99.)..$.I...Y8'$..\r\n00002130: 36 53 CE 32 2A 72 24 1B D8 B4 23 93 46 DA E0 BD 6S.2*r$...#.F...Ir\n00002140: 87 A1 F5 36 92 16 9D 3E 2C DF 36 6D 3D FC 3F BC..6...>,.6m=.?.Ir\n00002150: 03 25 1B 4C 1B C8 72 1C 7D 23 94 D1 36 7B BA A0.%.L..r.#..6{..\r\n00002160: D7 C0 53 08 FA 0F 45 4B 14 84 8B 08 71 24 82 73..S...EK....q$.sIr\n00002170: A4 43 C9 F7 84 80 0F 87 67 23 64 2A 0D 6B 0D 5B .C......g#d*.k.[\r\n00002180: E3 85 02 83 39 23 68 8E 1E 4D 74 BB 41 CF 90 48 :...9#h..Mt.A..H\r\n00002190:C6 E1 58 C1 C7 4D 2C B6 87 71 51 49 33 EF C2 29 ..X..M,:.qQI3..)\rIn000021a0: 3D 60 63 6D 5C37 7C 1A 29 E6 30 C6 4A C4 8E E7 ='cmII7I.).0.J...\r\n000021b0: BD AF 1D 5F 51 B4 63 D8 37 189A C9 67 9D E1 17 ..:_Q.C.7..·g...\r\n000021c0: 99 A6 EC 31 C3 B3 F2 0D 01 30 40 EA 1E 1D 6E03 ...1.....0@...n.IrIn000021d0: 28 26 6F 1E 00 E3 98 D2 A4 1A 75 42 73 71 F3 231$*..i:16*S.*VVrn00002250: BC BA B EE E5 BO 32 07 07 8B B3 F3 37 27 CO 3E 27- ? V011.*.1*5*0.*1r1n000022d0: B6 76 52 30 E5 61 2B 75 6B 87 E5 97 E6 00 30 9F 1*1181111100071n00002300. 88A 29 57 34 BA/65L4743 96 77 47 82 C 2B 78 1*/409C .W.*.+VrIn00002310: FE 44 E0 23 46 30 8B 7 8A 0E C7 F0 C7 90 5D C4#E90*11rn000023: B0 0E 4 15 AE 4D 57 F5 C 1 8E 5E 2C F1 3 49 1D*m MW.*.**J11rn00002330: F2 D9 E B8 F1 95 0A 50 B4 2A 2E A 50 D9 70 FE 1**mi*/=p n11rn00002340: 27 23 2 47 CB 6 71 E1 3 CE 7A 55 9B C0 C 15# G fc1* 7i: *P*Vr\n00002350: 60 00 88 ZD B4 1A 0D 0A 65 6E 64 73 74 72 65 61 1" .9.endstrealr\nlo0002360: 6D 0D 65 6E 64 6E 62 6A oD 36 30 37 20 30 20 6Em endohi 607 0Qlr)n00002370: 62 6A 0D 3c 3C 2E 46 69 6c 74 65 72 2E 46 6c 61 01 hi </Ei1ter/Elalrin00002380:74 65 44 65 63 6E 64 65 2E 4c 65 6E 67 74 68 20 1- teDec0de/length~rn00002390:139 37 36 3E 3E73 74 72 65 61 6D 0D 0A 48 89 8C  976>>stream H IrIn000023a0: 55 4D 6E 1B 37 10 BD FE AE 98.....MW...:-,..IIr\n00002330: E2 D9 AE B8 E1 95 0A 69 B4 2A 2F 6A 50 D9 70 EF.......i.*/jP.p.Ir\n00002340: D7 23 F2 47 CB 66 71 F1 F3 CF 7A 55 9B CC FC 15.#.G.fq...zU....Ir\n00002350: 60 00 88 7D B4 1A 0D 0A 65 6E 64 73 74 72 65 61'..}....endstrealr\n00002360: 6D 0D 65 6E 64 6F 62 6A 0D 36 30 37 20 30 20 6F  m.endobj.607 0o\r\n00002370: 62 6A 0D 3C 3C 2F 46 69 6C 74 65 72 2F 46 6C 61 bj.<</Filter/Fla\r\n00002380:74 65 44 65 63 6F 64 65 2F 4C 65 6E 67 74 68 20  teDecode/Length IrIn00002390: 39 37 36 3E 3E73 74 72 65 61 6D 0D 0A 48 89 8C  976>>stream..H..Ir\n000023a0: 55 4D 6F 1B 37 10 BD EF AF 98A3 7D 10 C5 CF 21 UMo.7..:...}...!\r\n000023b0: 09 04 01 1C 27 29 5C 24 8D 5B 2F 90 43 52 14C6 ....')\I$.[/.CR..\r\n000023c0: 5A 76 94 CA 6E A2 C4 CD DF EF 1B 0E 57 B2 D4 4B ZV..n.......W..KIr\n000023d0: 60 40 9E B7 CB F9 7A 33 8F 4B F4 EC D9 F2 ED F9'@....z3.K......Ir\n000023e0: C5 4B F2 F4 FC F9 8B 97 E7 34 58 92 3F 47 7F 0F .K.......4X.?G.\rIn000023f0: CB 5F AE 1C DD 7D 1B 96 A3 FB CB E3 C9 78 3B 2C :-..}.......X;,\rIn00002400:AC B1 16 D6 44 CD CA 34 FE C0 E1 71 4B AE AA 5B ....D..4...qK..[\r\n00002410: 25 6F D9 B8 C28E B2 67 53 42 89 34 DE 0F 1F 4E  %0.....gSB.4...NIr\n00002420: CE 2E 2F DF 5C 9C 9F 8D 17 EF7E 3B CD 74 42 AF ../.1\.....~;.tB.\r\n00002430: DF FD 41 A7 7F 8E BF 0E AF DE 22 E9 F2 72 5748 ..A......1"..rWH\rIn00002440: 38 2C C4 1A D6 52 EC 5C 4A D4 52 AC 54 61 A5 00 8,...R.11J.R.Ta..\r\n00002450: E7 35 B7 A7 10 92 A9 F9 30 F5 C9 B8 7D BC FA 7E.5......0...}..~\r\n00002460: 7D B7 FA E8 83 A3 8B 87 9B F5 BF EB 9B C7 EB 0D}...............\r\n00002470: 8D AB ED 3D BD 59 DF AE F0 F0 DB E3 F6 FA 61 5A...=.Y........aZIr\n00002480: D1 E9 F8 F9 7F 05 C5 5D 41 C6 D6 4A 0B 67 6C 09......JA..J.gl.Ir\n00002490: 34 DE 0C 27 DF FF A1 B3 BB 15 15 BB F7 7B 35 0E 4..'.........{5.Ir\n000024a0: CB D7 EB BB C7 ED 6A E7 9F 66 FF E5 F9 66 FD E5 ......j..f...f..Ir\n000024b0:EA CB F5 03 BD 90 A3 5F F5 81 82 C0 26 39 29 DC ......:-....&9).Ir\n000024c0: 19 4E 89 9C 0B26 30 F9 64 3C 98 DC AE 86 F7 F4 .N...&0.d<......Ir\n000024d0: A0 09 1C 18 C9 A5 11 93 32 98F9 2A 4F DA C0 0A ........2..*0...\rIn000024e0: EA 8B 99 51 62 0E D9 14 0E BE B8 40 D3 7D 23F2 ...Qb....:.@.}#.Ir\n000024f0: 7E F0 C6 85 00 6B D3 2D F4 91 41 88 C0 84 91 62~....k.-..A....bIr\n00002500: 9E EC C1 A0 49 25 93 74 9A 29 1A AE BE DB D3 10....I%.t.)......Ir\n00002510: 4D E5 D0 11 CA 0A 49 6C 54 92 4C F2 CD C6 EC A7 M.....I1T.L.....Ir\n00002520: 41 D1 02 29 72 45 EC 64 1C AA 04 B4 EC 11 AF 44 A..)rE.d.......DIr\n00002530: 05 36 00 C4 54 67 30 0D 01 11 CB 0C 7B 81 C1 58 .6..Tg0.....{..XIr\n00002540: 64 E9 00 E9 0B CE 75 54 0D 46 8C F8 76 6F 7E 1A d.....uT.F..V0~.Ir\n00002550: 6E 87 DF 9F D2 91 11 D2 87 9F A6 23 99 C8 BC 87 n..........#....Ir\n00002560: D9 58 D0 E1 B1 46 62 D7 9C 50 B1 C5 6A 75 20 9D .X...Fb..P..ju.Ir\n00002570: C6 58 66 C8 26 62 5C 0B 6C 1D E7 19 44 CC 49 0E .Xf.&bll.l...D.I.\r\n00002580:2A 94 4C C5 24 AE 4F AC 5D ED DD E3 08 16 13 41 *.L.$.0.]..::..AIrIn00002590: 86 90 58 72 94B7 21 F3 4C 62 35 55 86 C5 96 BB ..Xr..!.Lb5U....Ir\n000025a0: 3D 0D AE BD 57 64 C5 3B 58 498B C6 8A 63 BC 3F =...Wd.;XI...C.?\rIn000025b0: 26 A8 16 94 EE 93 0D 19 0C 39 1C 0A D9 43 D13B &........9...C.;\rIn000025c0: 86 B0 67 2E CB 9A 38 5B 09 EF B1 88 B2 33 19 69..g...8[.....3.i\r\n000025d0: 9D EA 20 EB 5E 44 6C 81 22 70 E2 8B 2A A4 CE 00 ...^Dl.\"p..*...\rIn000025e0: 9B 91 8A F2 05 68 4D 75 91 84 1A 89 99 12 23 1A.....hMu......#.Ir\n000025f0: FA C1 DC A3 F6 50 71 D8 B7 25 DC C8 6D E3 31 0B.....Pq..%..m.1.Ir\n00002600: 48 01 44 22 AA 47 DA 68 52 75 33 E0 96 7B 1A 3A H.D\".G.hRu3..{.:\r\n00002610: 2C A6 20 AC 2C 32 39 0B FD 14 29 15 7B D8 81 D4 ,. :,29...).{...Ir\n00002620:5A 0A CF 90 4D 88 54 0D 23 55 86 59 E0 1E 8B 6B Z...M.T.#U.Y...kIrIn00002630: 95 E6 2C 53 AC31 36 F6 2D 42 64 93 D1 7F 34 1E  :·,S.16.-Bd..4.\r\n00002640: 03 2A F8 6D A1 67 B3 D5 0D 5928 42 8B 45 1C B8  .*.m.g.:.Y(B.E..IrIn00002650: C9 42 6C 36 1C 64 C9 15 A5 26 34 E8 9C 85 3087  .B16.d.:.&4.:.0.IrIn00002660: D1 86 76 A3 40 6E B1 EE 08 8D C6 F9 D8 76 21 39:.v.@n.:::::.v!9/r\n000026/0: 39 11 38 49 11 2A 88 28 26 D2 AB 02 A/ 41 11 D4  9.81.*.(&.::.A..IrIn00002680: 13 D0 92 CE 1B EA 01 4F 28 D2 BB 6E 4B FE 82 DD::::::.0(..nk.:.Ir\n00002690: 50 04 6E 6B 13 6A A9 3A BD D2 AE 84 36 85 E3 4D P.nk.J.:.::.6..Mr\n000026a0: 71 DE 42 14 B8 FC 58 56 05 D7 BB F3 9C B1 14 BB q.B...XV........Ir\n000026b0: 55 11 7F E9 B6 C5 2B 6D 3/ 02 86 30 A3 20 1E 32  0....+m/..0..2\r(n000026c0: A6 8E A3 C8 91 BA 13 44 E3 D5 5/ 0D 21 53 64 D0  :.::::.D..W.!Sd.Irin000026d0:E1 81 CB 51 BC 83 64 EA A5 1F 8D 49 56 27 94 82  ::.Q..d.::.1V'..Ir\n000026e0: 87 35 26 14 888D B4 33 92 BB 09 3D F5 E8 19 64  .5&.::.3.:.=.:.d\r\n000026f0: 5A 48 39 B/ 78 82 10 28 C9 BDA8 4A 3B 44 5D EE  ZH9.X..(.::J;D].IrIn00002700: 9B 7E F4 18 62 D0 D9 EB 1D A2 57 05 D2 69 6AC8 .~..b..::.W..1J.Ir(n00002710: 51 C4 A4 55 29 40 91 18 3C 76 AC BF C3 A2 71 53  Q..0)@.:<v.::.qSIrIn00002720: 6B 8D 33 D8 11 A/ 10 DE A1 4D 53 BC B4 99 83 3E k.3.::::.MS.::.>\rIn00002730: A/ E3 B9 41 D6 2C EA CD 01 03 64 1B F/ 13 C3 8B:..A.i:::.d..:..Ir\n00002/40: 28 5F 11 A5 10 64 C4 99 6A 8F 96 78 4/ 2E 94 6A(_::.d..J..XG.J\rIn00002750: 85 04 39 8D 6F 6B 92 AB 45 FF 37 D5 ED 1F 2F 9E:.9.0k..E.7.:.7.Ir\n00002760: 9E 5F 1C 86 A2 FF 04 18 00 8E 12 AA 13 0D 0A 65:-::::.:::::::.eIr\h00002770: 6E 64 73 74 72 65 61 6D 0D 65 6E 64 6F 62 6A OD . . hdstream.ehdobj.Ir(h00002780: 36 30 38 20 30 20 6F 62 6A 0D 3C 3C 2F 46 69 6C  608 0 obj:<</F11/r(h00002790: 74 65 72 2F 46 6C 61 74 65 44 65 63 6F 64 65 2F . ter/FlateDecode/Kr(h00002/a0: 4c 65 6E 67 74 68 20 34 33 31 3E 3E 73 74 72 65  Length431>>strelr\n000027b0: 61 6D 0D 0A 48 89 8C 53 4D 6F 83 30 0C BD F3 2B am..H..SMo.0...+Ir\n000027c0: BC 43 A5 F6 C0 A0 2D 2D DD 54 4D 5A 3F 26 F5 50 .C....--.TMZ?&.P\rIn000027d0: BA 8D 4E 3B D3 C4 74 48 90 A0 04 26 F5 DF 2F 4E ..N;..tH...&../N\rIn000027e0:A0 93 A6 1D 7A 40 76 5E DE B3 5F 9C 30 B8 7B 4D ....Z@v^.:_.0.{M\r\n000027f0: FD 67 2E 4F E84F EF 43 78 47 2D 5B C5 D0 5F EF -g.0.0.CxG-[.:-.Ir\n00002800: B3 DA 1B 0C 36 92 B5 15 8A 2641 E4 C8 FB 5D FD ....6..:.&A...J.\r\n00002810: 08 AF 4A B2 14 1B 18 AE 77 9B 9D 28 9A 91 21EF ..J.....W..(..!.Ir\n00002820: 04 2B 5B 8E 3D EB 7F D2 0A CF 85 F8 A5 50 1F 18 .+[.=.......P..\rIn00002830: 26 9F FB F4 F3 2D 29 AA 53 AB D3 4C E8 44 7E B7&....-).S..L.D~.Ir\n00002840: FA 78 38 FA 2B 59 FA 1F C4 21 E9 B1 68 4A 23 B9.x8.+Y...!..hJ#.Ir\n00002850: 81 0D 2C 2B CB 4C C3 0D CC 90 2A 6F 05 5F CB 8A.,+.L....*0.-..Ir\n00002860: 0E AA 3D 2F E8 DC 42 D0 FB CF 0B C1 55 67 19 4E..=/..B.....Ug.NIr\n00002870: 74 00 CF 1B 4F 80 17 AC E9 97 36 B0 CA 0C CD EA t...0.....6.....Ir\n00002880: D3 8B 6E B0 DA 89 5C C2 D4 F1 78 5B 77 5C 80 E0..n...1l...x[w\l..\r\n00002890: DD 24 BA 51 17 18 3A A3 23 E0 98 D3 C6 41 71 54.$.Q..:.#....AqTIr\n000028a0: 85 38 DF 34 92 5E 94 B6 75 5D 22 B9 87 D0 62 28.8.4.^..uJ\"...b(\r\n000028b0: B8 8D C6 8A E1 25 59 85 10 DC 30 0A 92 58 C5 F1.....%Y...0..X..Ir\n000028c0: 52 23 4C 5C 89 B1 73 CD 24 47 5D 67 0C 55 26 CE R#LI\..S.$GJg.U&.\r\n000028d0: E8 2D 27 E1 13 2C E3 C5 13 F5 FA B3 17 39 C5 29 .-'.:,.......9.)\rIn000028e0: 67 5F 99 EA 98 61 68 82 B7 9C 8F 6D 6E 82 C9 67 g_...ah....mn..gIr\n000028f0: 2E 9F 51 CE 5C BE B6 F5 3A E5 A2 AF D3 B5 8C 48..Q.1l...:......HIr\n00002900: 1C 3D 58 66 44 15 22 52 CD 5C F9 C8 48 97 B3 09.=XfD.1"R.1\..H...Ir\n00002910: 01 73 0B 98 DC 00 0B 02 9C C4 E4 A6 11 01 73 07.S............S.Ir\n00002920: CC 2D 80 04 E4 0E D8 1A 20 A6 2E B1 F3 16 53 97 .-......::::.S.Ir\n00002930: 38 76 27 B5 40 DC 19 74 96 E8 EC 74 E5 D7 29 B3 8v'.@..t.:.t..).Ir\n00002940: 56 29 73 0D F6 C2 83 7E A6 85 C0 EB E3 A9 65 4D V)s....~......eMIr\n00002950: 2A FB B9 77 D7 FF 0A B4 3A BC 78 3F 02 0C 00 65*..W....:.x?...eIr\n00002960: F8 17 64 0D 0A 65 6E 64 73 74 72 65 61 6D 0D 65..d..endstream.elr\n00002970: 6E 64 6F 62 6A 0D 36 30 39 20 30 20 6F 62 6A 0D  ndobj.609 0obj.IrIn00002980: 3C 3C 2F 46 69 6C 74 65 72 2F 46 6C 61 74 65 44<</Filter/FlateD\r\n00002990: 65 63 6F 64 65 2F 4C 65 6E 67 74 68 20 33 34 37  ecode/Length347\rIn000029a0: 3E 3E 73 74 72 65 61 6D 0D 0A 48 89 7C 92 51 4B  >>stream..H.l.QK\rIn000029b0:C3 30 10 C7 DF F3 29 CE 87 C1 F6 50 DB 75 E8 83 .0....)....P.u..\r\In000029c0: C8 40 BB 09 45DC 86 9D 28 BE A5 C9 75 16 DA 24 .@..E...(...u..$\r\n000029d0: 24 E9 C3 BE BD 49 DA 4E 11 E943 B9 5E EE F7 4F $....I.N..C.^..0\r\n000029e0: FE 77 C9 EC EA 50 44 0F 5C 96 18 AD AE 13 7845 .W...PD.11....xE\rIn000029f0: 23 3B CD 30 CA 5E A8 22 B3 D9 46 B2 AE 45 61 77#;.0.^.1"..F..Eaw\r\n00002a00: 88 1C F9 58 35 77 70 D0 92 15 68 61 9E E5 9B 5C...X5wp...ha...11Ir\n00002a10: D4 76 E1 E0 5C B0 A6 E3 38 52 FF 43 8F 78 AA C5.V..11...8R.C.X..Ir\n00002a20: 0F E2 CF 81 F9 7B B6 7F FE 38 7C 52 55 6D 6A 71 .....{..8IRUmjq\r\n00002a30: 2A A9 35 F9 31 8B DE 7C D1 6B 8E B5 6D 1C 3B 85*.5.1..l.k..m.;.Ir\n00002a40: 01 A3 4D 43 0D 4C 21 89 DF 6B 2B 78 26 5B DF 93 ..MC.L!..k+x&[..\r\n00002a50: 21 24 1E 8C 41 3C 5A AD 6A C1 F5 E0 0E 4A EF 95 !$..A<Z.j....J..\r\n00002a60:90 65 0A BC 66 76 4C 43 60 AD 9B 4F D0 17 67 63 .e..fvLC'..0..gcIrIn00002a70: B1 CD 45 25 61D5 73 BC 53 03 0B 10 BF BA 1F 63 ..E%a.S.S......CIr\n00002a80: F5 19 E6 BD C3 05 70 AC 7C 61AF 39 6A E7 71 BA ......p.la.9j.q.\r\n00002a90: FB 91 2E 3A A5 1A F4 B6 21 09 6B 28 78 88 CE83 ...:....!.k(X...IrIn00002aa0: E3 76 B4 45 88 A7 9A F7 6C 40 8F 67 85 90 F6 DA.V.E....l@.g....Ir\n00002ab0: 65 EF 93 49 8E 46 51 86 9A 8A 13 92 FB 24 49 56 e..I.FQ......$IV\r\n00002ac0: 6B 70 E1 66 B9 F6 07 FD A9 A7 BD AA AC D8 17 D5 kp.f............IrIn00002ad0: BF E8 34 59 93 5E E4 B3 DB 6D D0 0E 94 DF C5 8F..4Y.^...m......Ir\n00002ae0: EC 62 96 75 5A BB 6E C2 C0 E2 D1 61 2D F0 32 7C.b.uZ.n....a-.2IIr\n00002af0: 25 95 57 85 AF BF B7 F1 D5 F8 6C FF 44 BE 05 18%.W.......1.D...Ir\n00002b00: 00 DA A8 E1 1B 0D 0A 65 6E 64 73 74 72 65 61 6D.......endstreamlr\n00002b10: 0D 65 6E 64 6F 62 6A 0D 36 31 30 20 30 20 6F 62  .endobj.610 0ob\r\n00002b20: 6A 0D 3C 3C 2F 46 69 6C 74 65 72 2F 46 6C 61 74 j.<</Filter/Flat\r\n00002b30:65 44 65 63 6F 64 65 2F 4C 65 6E 67 74 68 20 34  eDecode/Length 4\rIn00002b40: 33 33 3E 3E 7374 72 65 61 6D 0D 0A 48 89 94 53  33>>stream..H..S\r\n00002b50: C1 6E A3 30 10 BD F3 15 D3 43A4 F4 C0 42 42 42 .n.0...:.C...BBB\r\n00002b60: AA 55 54 69 4B 5B 29 87 92 6E 49 D5 33 B1 872C .UTiK[)..nI.3.:,\rIn00002b70: 12 D8 C8 86 4A F9 FB CE D8 90 4A AB 3D 64 0F 68....J.....J.=d.hIr\n00002b80: 9E C7 EF CD F3 8C CD EC E6 B5 08 7F 49 7D C4 30...........I).0\r\n00002b90: F9 11 C3 1B 5A 3D 18 81 61 F6 52 76 C1 6C F6 A8....Z=..a.RV.l..Ir\n00002ba0: C5 D0 A2 EA 73 44 89 72 DA B5 3F E1 D5 68 51 60....sD.r..?..hQ'Ir\n00002bb0: 0F F3 6C F7 B8 53 75 7F 4B E4 9D 12 CD 20 71 62 ..l..SuK....qb\rIn00002bc0: FD 9B F4 80 A7 5A 7D 53 D8 07 E6 F9 C7 4B F1 F1 .....Z)S.....K..\rIn00002bd0:3B AF DB E3 60 8B 52 D9 5C 7F 0E F6 B0 3F 84 05 ;...'.R.1I...?..Ir\n00002be0: B6 0F BA C9 B40A DF 99 C9 05 0E 75 DF 90 F0 6A ...........u...j\r\n00002bf0: 0D 88 B2 69 4A 0B 57 F3 63 7679 52 32 D3 2D B7 ...iJ.W.CvyR2.-.\r\n00002c00: 6E 83 20 1A CF 0F D1 D4 51 55 2B 69 C6 26 E0C8 n. .....QU+i.&..\rIn00002c10: 2D 05 C1 62 09 B2 16 FD B4 74 41 B4 34 46 A7 2F