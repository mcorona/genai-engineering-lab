"""Week 19, activity 3: every wildcard the stacks keep, by statement Sid, with its reason. No AWS imports, so the
no-AWS tests can read it. The tests fail if a wildcard appears under a Sid that is not here, or if an entry is stale."""

# Every wildcard that remains, by statement Sid, with the reason. The test fails if a wildcard appears with a Sid
# that is not here, or if an entry here no longer exists. The same reasons go to cdk-nag suppressions.
EXCEPCIONES = {
    "IdentidadDelGatewayPorCfn": "Gateway workload identity: CreateWorkloadIdentity is authorized on the account's default directory, and Get/Update/Delete on workload-identity/semana19-gateway-* (AgentCore assigns the suffix when it creates the gateway).",
    "GatewayPorCfn": "AgentCore Gateway, its target and its workload identity on arn:...:*gateway* of this account and Region (pattern from gateway-prerequisites-permissions.html): AgentCore assigns the ID when it creates the gateway and it includes the name semana19-gateway; CreatePolicy uses InvokeGateway to validate the Cedar actions.",
    "MotorDePoliticasPorCfn": "AgentCore policy engine and its policies on policy-engine/* of this account and Region: AgentCore assigns the ID when it creates the engine (policy-permissions.html, administration role).",
    "CrearAgentePorCfn": "bedrock:CreateAgent on '*': the Service Authorization Reference defines no resource type for this action; the agent's other actions are scoped to agent/* and agent-alias/*.",
    "AgentePorCfn": "Actions of the comparison agent (Bedrock Agents) on agent/* and agent-alias/* of this account and Region: Bedrock assigns the IDs when it creates them; the stack is disposable (semana19-agentes-comparacion).",
    "ModeloYGuardrailDelAgentePorCfn": "GetGuardrail on guardrail/* of this account and Region (Bedrock assigns the ID in the ia stack), plus GetInferenceProfile and GetFoundationModel on the agent's exact profile and model: Bedrock reads them when it creates and prepares the agent.",
    "PasarRolesAAgentCoreYBedrock": "iam:PassRole on role/semana19-* only to bedrock-agentcore.amazonaws.com and bedrock.amazonaws.com: CloudFormation assigns the Gateway and the comparison agent the roles, with the boundary, that their stacks create.",
    "LogsDelLimite": "Log writes in the permissions boundary (activity 7: three statements with the same actions merged into one). LogsDelGrupoDelProyecto: name by prefix: the project's groups start with /semana19/. The resource has no prior ARN. EscribirLogsDelCreadorDeGuardrail: CreateLogStream and PutLogEvents on /semana19/ia/* (the function that creates the guardrail; its group is encrypted with the base key).",
    "SinArnDelLimite": "Actions with no resource ARN in the permissions boundary, in a single statement (activity 7, 6,144-character limit). LogsDescribir: logs:DescribeLogGroups does not accept a resource ARN: AWS requires resource '*'. EntregaDeLogsDelLimite: log delivery actions and the CloudWatch Logs resource policy on '*' in the permissions boundary: Step Functions validates its log destination with the state machine's role and these actions do not accept a narrower resource. The roles receive only what their identity policy grants. XrayDelLimite: X-Ray actions on '*' in the permissions boundary: the state machine traces with X-Ray (and, with TRAZAS_OTLP=on, the questions, agent and tools functions; xray:PutSpans only then) and these actions do not accept a narrower resource. CloudFormationLeer: CloudFormation Describe, Get and List: AWS does not accept them with a resource ARN for listing stacks. RestringirSgPorDefecto: ec2:DescribeSecurityGroups does not accept an ARN; the CDK custom resource that empties the default group's rules uses Revoke* on that group. RedDeLambdaEnVpc: network interfaces of a Lambda inside the VPC: AWS does not accept a resource ARN for creating ENIs; this is the managed policy AWSLambdaVPCAccessExecutionRole. RespuestaDeTareaDelLimite: states:SendTaskSuccess and SendTaskFailure on '*' in the permissions boundary: AWS defines no resource type for these actions; the task token identifies the execution.",
    "PolicyDelGatewayDelLimite": "bedrock-agentcore:AuthorizeAction, PartiallyAuthorizeActions and GetPolicyEngine on policy-engine/semana19* and gateway/semana19-* in the permissions boundary: the Gateway's role evaluates the Cedar policies (policy-permissions.html asks for both resources); AgentCore assigns the IDs when it creates them, so the name is the only thing known beforehand.",
    "PoliticasYAdjuntosDelRolDeIa": "Inline and attached policies of the guardrail creator's role, only on role/semana19-ia-* (the name CDK generates for the semana19-ia stack).",
    "BorrarRolDeIa": "Delete and read the guardrail creator's role, only on role/semana19-ia-*: the role is created with the boundary; the stack deletes it when it is destroyed.",
    "PasarRolDelCreadorDeGuardrail": "iam:PassRole on role/semana19-ia-* only to lambda.amazonaws.com: CloudFormation assigns the role to the function that creates the guardrail.",
    "GuardrailDelLimite": "Guardrail actions in the boundary on guardrail/* of this account and Region: the ceiling of the guardrail creator's role; without them in the boundary, its actions are denied even if the role has them.",
    "KmsDirectoDelLimite": "Use of the account's KMS keys (key/*) only for three named roles (aws:PrincipalArn): the semana19-gateway roles (AgentCore encrypts the target's configuration as the role), semana19-aprobacion-sfn (Step Functions encrypts executions as the state machine's role; kms:ViaService on it can stop executions, step-functions/latest/dg/encryption-at-rest.html) and semana19-kb (the ingestion's transient data, bedrock/latest/userguide/encryption-kb.html). They call KMS without kms:ViaService. It is a ceiling: each role's own policy names only the base key.",
    "KmsParaBedrockDelLimite": "Use of the account's KMS keys (key/*) only when the call arrives through Bedrock in us-east-1 (kms:ViaService): the guardrail creator encrypts with the base key.",
    "PromptsDelAgentePorCfn": "Prompt Management actions on prompt/* of this account: CloudFormation creates, versions and reads the agent's prompts (the ARN does not exist before they are created).",
    "LlaveDeLosPromptsPorCfn": "Use of the account's KMS keys only through Bedrock in us-east-1 (kms:ViaService): the prompts are encrypted with the base key.",
    "EscribirSecretoDeLaBdPorCfn": "PutSecretValue and UpdateSecretVersionStage on the semana19datos* secrets (the database password): CloudFormation writes the connection data there when it attaches the secret.",
    "DocsDatosLeerYListar": "Object reads and ListBucket on the data stack's documents bucket (prefix semana19-datos*): the KB reads the dictionary from S3; ListBucket requires the bucket ARN.",
    "DocsDatosEscribir": "The loader's writes, only under docs/ in the data stack's documents bucket.",
    "IndiceKbDatos": "Operations on the S3 Vectors index legado-kb (bucket semana19-kb-*): the KB queries it and writes vectors.",
    "SecretoBdLeer": "GetSecretValue on the semana19datos* secrets (the database password): the loader and RDS read it.",
    "KmsViaServiciosDelLimite": "Use of the account's KMS keys (key/*) only when the call arrives through DynamoDB, S3 or Secrets Manager in us-east-1 (kms:ViaService): the base key encrypts the tables, the KB bucket, the judge's bucket and the database secret; each role gets only the exact key in its own policy.",
    "BucketDelJuezDelLimite": "S3 actions of the judge's service role (judge-service-roles.html) on the semana19-eval-* buckets in the permissions boundary: CloudFormation sets the name; the role's own policy names the exact bucket.",
    "BucketDelJuez": "S3 actions of the judge (judge-service-roles.html) on its exact bucket and its objects (arn/*): Bedrock reads the dataset and writes the output under prefixes it creates when it runs.",
    "ModeloDelAgenteDelLimite": "The agent's model in the boundary: its profile in this account, the application profiles of this account and Region (week 20: Bedrock assigns their ID) and the foundation model in any Region (the same form as the role's own policy, ModeloDeHaikuPorConverse); the cross-Region profile routes to several US Regions. With RUTEO=r1 (week 20, activity 4), also the foundation models of the router candidates Nova Lite and Sonnet 4.6.",
    "PerfilesDeAplicacionPorCfn": "Application inference profiles on application-inference-profile/* of this account and Region (week 20, activity 2): CloudFormation creates, tags and deletes them; Bedrock assigns the ID when it creates them, so the ARN does not exist beforehand.",
    "OrigenDeLosPerfilesPorCfn": "CreateInferenceProfile and GetInferenceProfile on the system profiles that are copied (ia/config.py) and their foundation model in any Region: the copy is also authorized against the source (Service Authorization Reference).",
    "EscribirSalidaDelLote": "s3:PutObject on lote/salida/* of the judge's bucket only (week 20, activity 5, ADR 0016): Bedrock writes the batch job's output under a folder named by the job id, which does not exist before the job; the input is one exact object.",
    "BucketDelJuezPorCfn": "Bucket actions on semana19-eval-* (activity 8): CloudFormation creates, configures and deletes the judge's bucket; CDK sets the name with the stack's prefix.",
    "RolDelJuezPorCfn": "Inline policy and deletion of the judge's service role (role/semana19-eval-*): these calls do not carry the boundary key; creating it still requires the boundary (RolesConLimite).",
    "ModeloDelJuezDelLimite": "InvokeModel and the judge's inference jobs on its profile us.amazon.nova-pro-v1:0 and its foundation model in each destination Region (ia/config.py).",
    "LeerSecretoDeLaBdPorCfn": "GetSecretValue only on secrets whose name starts with semana19datos (the database secret): RDS reads it to apply the generated password.",
    "CrearKnowledgeBasePorCfn": "bedrock:CreateKnowledgeBase has no ARN before the Knowledge Base is created: AWS authorizes it against '*' (verified with iam simulate-custom-policy).",
    "BaseDeDatosPostgresPorCfn": "Create, modify and delete the database and its subnet group: CloudFormation sets the name with the prefix semana19-datos; the database has no ARN before it is created.",
    "BucketDocsKbPorCfn": "The Knowledge Base's documents bucket: CloudFormation names it with the prefix semana19-datos; deleting objects is needed for the teardown.",
    "VectoresKbPorCfn": "S3 Vectors bucket and index with the prefix semana19-kb-; the index is created inside the bucket and its ARN does not exist before the deployment.",
    "KnowledgeBasePorCfn": "Knowledge Base and its data source: Bedrock assigns the ID when it is created, so the ARN is knowledge-base/* within the Region and account.",
    "RolesDelDatosPorCfn": "Roles of the data stack (semana19-kb and semana19-datos-*): CloudFormation sets their inline and attached policies; the roles carry the semana19-limite boundary, which bounds what they can have.",
    "PasarRolesDelDatosAKbYLambda": "iam:PassRole of the data stack's roles only to bedrock and lambda (PassedToService condition).",
    "ConcurrenciaDelCargador": "Reserved concurrency of the loader Lambda: its name has the prefix semana19-.",
    "SecretoDeLaBdPorCfn": "Secrets Manager creates the secret with a name generated by CloudFormation: the ARN does not exist before it is created; AWS requires '*' for Create*.",
    "ContrasenaGeneradaPorCfn": "GetRandomPassword does not accept a resource ARN: AWS requires '*'.",
    "DescribirRdsPorCfn": "rds:Describe* does not accept a resource ARN for listing instances and subnet groups: AWS requires '*'.",
    "LlaveParaRdsYSecretos": "kms:CreateGrant and ListGrants so that RDS and Secrets Manager use the project key; the resource is the key (AWS requires '*' in the execution policy) and the kms:ViaService condition limits the use to those two services.",
    "LeerLosDocs": "Reads of the dictionary documents under the docs/ prefix of the Knowledge Base bucket, for Bedrock's role; the object ARN is scoped to the prefix.",
    "EscribirDocsKb": "Writes of the dictionary documents under the docs/ prefix of the Knowledge Base bucket; CloudFormation and AWS require the object ARN with a key, so the wildcard stays scoped to the prefix.",
    "CdkAssumeRoles": "Name by prefix: the bootstrap roles carry the account and the Region in the name (cdk-s19-*-<account>-us-east-1); the account is not written in the repo.",
    "NoCrearNiActualizarMientrasEsteActiva": "Denial of Create*/Update* actions: the resource to be created has no ARN yet; AWS requires '*'. It only denies create and update; delete stays allowed.",
    "VpcYRedes": "Creation actions for VPCs, subnets, groups and endpoints: the resource does not exist yet (AWS requires '*'); ec2:Describe* does not accept an ARN.",
    "LlavesKms": "kms:CreateKey requires resource '*' (the key does not exist yet); the other actions use '*' because the same stack creates the key.",
    "GruposDeLogs": "Name by prefix: /semana19/*. The stack creates the group with that name.",
    "DescribirGruposDeLogs": "logs:DescribeLogGroups does not accept a resource ARN.",
    "FuncionesDeCustomResourceDelProyecto": "Name by prefix: the stack's custom resource functions start with semana19-.",
    "PasarRolDelCustomResourceDelProyecto": "Name with a suffix generated by CDK (semana19-base-CustomVpcRestrictDefaultSGCustomResou*): the suffix does not exist before the deployment. PassRole only, and only to lambda.amazonaws.com.",
    "PoliticasYAdjuntosDeRolesDelBase": "Names generated by CDK under semana19-base-* (random suffix). Without the boundary condition: PutRolePolicy/AttachRolePolicy do not receive the PermissionsBoundary key in the call. The boundary still limits what the role can do; it is not removed or changed (NoQuitarNiCambiarElLimite).",
    "BorrarRolesDelBase": "Names generated by CDK under semana19-base-* (random suffix): DeleteRole does not receive the PermissionsBoundary key. Only roles of this stack.",
    "EtiquetarRolesDelBase": "semana19-flow-logs and the names generated by CDK under semana19-base-* (random suffix): CloudFormation tags a new role with a separate TagRole call, which does not receive the PermissionsBoundary key. Only roles of this stack; only TagRole and UntagRole.",
    "LeerActivosDelBootstrap": "The bootstrap's assets bucket (name with the account, not written in the repo). Object reads only: CloudFormation reads the custom resource Lambda's zip.",
    "DescifrarActivosConS3": "kms:Decrypt on the AWS-managed key aws/s3 (no fixed key ARN in the repo): only when the call comes from S3 in us-east-1 (kms:ViaService).",
    "RolesConLimite": "Name by prefix semana19-*, and the iam:PermissionsBoundary condition enforces the boundary at creation.",
    "AsumirRolesCdk": "Name by prefix: cdk-s19-*-<account>-us-east-1 (the account is not written in the repo).",
    "LeerCloudFormation": "CloudFormation Describe, Get and List: no resource ARN for listing.",
    "CrearRolesSoloConLimite": "Name by prefix semana19-*, and the condition enforces the boundary.",
    "NoQuitarNiCambiarElLimite": "Denial on semana19-* roles by prefix.",
    "RaizDeLaCuenta": "Key policy: kms:* for the root (delegation to IAM). In a key policy, resource '*' means this key; AWS requires it.",
    "LogsDelProyectoConLaLlave": "Key policy: resource '*' means this key; AWS requires it. The EncryptionContext condition limits it to the group /semana19/*.",
    "S3VectorsMantieneElIndice": "Key policy: resource '*' means this key; AWS requires it. Week 20, activity 6 (H10): indexing.s3vectors.amazonaws.com decrypts to maintain the index in the background (s3-vectors-data-encryption.html, read 2026-12-02); only kms:Decrypt, only for the vector buckets semana19-kb-* of this account (aws:SourceArn, aws:SourceAccount) and only with the S3 Vectors encryption context keys.",
    "LogsDelProyectoDescribeLaLlave": "Key policy: resource '*' means this key; AWS requires it. DescribeKey has no encryption context, so it cannot carry the group condition (activity 9, ValidatePolicy); it reveals the key's metadata only.",
    "RolesConNombre": "Key policy: resource '*' means this key; AWS requires it.",
    "AlarmasDelProyectoCifranAlPublicar": "Key policy of alias/semana19-alertas: resource '*' means this key; AWS requires it. kms:GenerateDataKey* and kms:Decrypt for cloudwatch.amazonaws.com, only for alarms semana19-* of this account (aws:SourceArn, aws:SourceAccount): CloudWatch encrypts what it publishes to the encrypted topic semana19-alertas (week 20, activity 8; ADR 0020).",
    "EscribirSoloEnSuGrupo": "Flow logs write to the group's streams: AWS requires the form <group>:* .",
    "EscribirSusLogs": "The budget forecast function (week 20, activity 9) writes to its own group's streams: AWS requires the form <group>:* .",
    "LogsDelPronosticoConLaLlave": "Alerts key policy: resource '*' means this key; AWS requires it. The EncryptionContext condition limits it to the group /semana19/control/pronostico (week 20, activity 9).",
    "DescribirGruposParaFlowLogs": "logs:DescribeLogGroups does not accept a resource ARN.",
    "-": "Statement without a Sid, generated by CDK for the flow logs destination (log-group:*). Same reason as EscribirSoloEnSuGrupo.",
    "ApiHttpPorCfn": "API Gateway v2 (HTTP API) of semana19-api: the create call has no prior ARN; /apis/* covers only the APIs the stack creates and /tags/* their tags.",
    "ConfigAsincronaDelAgente": "Name generated by CDK under semana19-computo-FuncionAgente* (random suffix), with its $LATEST qualifier: the asynchronous invocation configuration (retry_attempts=0) of the agent function, nothing else.",
    "CognitoPorCfn": "Cognito does not accept resource ARNs in the create actions for the pool, client, servers and groups: CloudFormation calls them before the pool exists. Only this stack's actions, in this account.",
    "TablaDeTokensPorCfn": "DynamoDB table of the computo stack: CloudFormation generates its name from the stack name, so the pattern is table/semana19-*.",
    "LlaveDeLaTablaPorCfn": "kms:CreateGrant, ListGrants and DescribeKey on '*', limited to calls through DynamoDB in this Region: the table, encrypted with the stack's key, needs the grant; the key has no prior ARN.",
    "MaquinaDeAprobacionPorCfn": "Step Functions: the semana19-aprobacion approval state machine; the stateMachine:semana19-* pattern covers only this project's state machines.",
    "PasarRolesDeComputoAFuncionesYMaquina": "iam:PassRole on role/semana19-* only to lambda.amazonaws.com and states.amazonaws.com: CloudFormation assigns the roles, with the boundary, that the stack creates to its functions and to the approval state machine.",
    "EntregaDeLogsDeApiPorCfn": "API Gateway log delivery actions (CreateLogDelivery and similar) on '*': they do not accept a resource ARN; API Gateway uses them for the access logs of the computo stack's HTTP API.",
    "RolesDeActividad7PorCfn": "Read and modify the inline policies of the semana19-gateway and semana19-agentes-comparacion roles, only on role/semana19-gateway-* and role/semana19-agentes-comparacion-*: CloudFormation creates, reads and deletes them. Without the boundary condition because these calls do not carry it; creating the role still requires the boundary (RolesConLimite) and these actions do not change the boundary.",
    "RolesDeComputoPorCfn": "Read and modify the policies and tags of the computo stack's roles, only on role/semana19-computo-*: CloudFormation reads and updates them when it creates them. Without the boundary condition because these calls do not carry it; creation still requires the boundary (RolesConLimite) and these actions do not change the boundary.",
    "ModeloDeHaikuPorConverse": "bedrock:InvokeModel on the inference profile of the agent's model (ia/config.py) in this account and the foundation model in any Region (the cross-Region profile routes to several US Regions): without the wildcard the call does not work. With RUTEO=r1 (week 20, activity 4) the same for each router candidate and nothing else: Nova Lite, Haiku 4.5 and Sonnet 4.6.",
    "EscribirSpansDelAgente": "CreateLogStream and PutLogEvents on the agent's spans group and its streams (/semana19/computo/spans): the SDK creates the stream.",
    "DynamoDBDelLimite": "Item read and write actions on the project's tables (prefix semana19-) in the permissions boundary: the ceiling of the compute roles; each role gets only its exact table in its own policy.",
    "InvocarFuncionesDelLimite": "lambda:InvokeFunction on the project's functions (prefix semana19-) in the permissions boundary: the ceiling of the compute roles; each role gets only the exact function it invokes in its own policy.",
    "BedrockDelAgenteDelLimite": "bedrock:ApplyGuardrail and bedrock:Retrieve on the Bedrock resources of this account and Region in the permissions boundary (Bedrock assigns the guardrail's and the knowledge base's IDs when it creates them, in the ia and datos stacks; each action applies only to its own resource type), plus the profile us.guardrail.v1:0 in each destination Region. The agent's role gets only its guardrail and its knowledge base (week 20, activity 6). One statement for both keeps the boundary under 6,144 characters with RUTEO=r1.",
    "ConectarBdDelLimite": "rds-db:connect on dbuser:*/copilot_ro and dbuser:*/order_writer in the permissions boundary: RDS assigns the database's resource identifier; each function gets only its user and its database in its own policy.",
    "ArrancarAprobacionDelLimite": "states:StartExecution on stateMachine:semana19-* in the permissions boundary: the tools start the approval state machine; their policy names the exact state machine.",
    "DecisionAlFlujo": "states:SendTaskSuccess on '*' (approve and reject both go through SendTaskSuccess): AWS defines no resource type for these actions (Service Authorization Reference), so a state machine ARN never matches; the task token identifies the execution.",
    "TrazasAXRay": "X-Ray writes on '*' for the questions, agent and tools functions, only with TRAZAS_OTLP=on at synth time (week 20, activity 7, ADR 0019; approved by Manuel 2026-12-06): xray:PutTraceSegments and xray:PutTelemetryRecords for active tracing, plus xray:PutSpans for the agent's OTLP copy of its spans. The Service Authorization Reference defines no resource type for these actions, so only '*' applies. Writes only: no read action.",
    "DeliveryDeLogsDescifra": "kms:Decrypt on the stack's key for delivery.logs.amazonaws.com (Step Functions log delivery to encrypted groups): the key policy does not accept a resource ARN on the service principal; it is limited to this key, and since week 21, activity 7 (H7) to this account's own deliveries (aws:SourceAccount, aws:SourceArn).",
}

# Roles that may create IAM roles besides the deploy role. Decided by Manuel on 2026-11-14 (documented exception).
# The test fails if a statement with iam:CreateRole belongs to a role not listed here, if it lacks the boundary
# condition, or if an entry here no longer creates roles.
ROLES_QUE_PUEDEN_CREAR_ROLES = {
    "EjecucionCfn": "Documented exception: CloudFormation's execution role creates roles only with a name semana19* and "
                    "only with the semana19-limite permissions boundary. CloudFormation needs that permission to create "
                    "the stacks' roles; without it, it cannot deploy the base stack.",
}


# Week 20, activity 6 (H10): encryptable resources left off the project key, keyed by (stack, logical-ID prefix).
# Each reason says why and links the AWS page that makes it so. tests/test_infra_cifrado.py fails on any resource off
# the key that is not here, and on any entry here that the synth no longer has.
CIFRADO_FUERA_DE_LA_LLAVE: dict[tuple[str, str], str] = {
    ("semana19-control", "LogsPronostico"): (
        "Week 20, activity 9: the budget forecast function's log group is on the control stack's alerts key, not the "
        "project key: control is deployed before base exists (ADR 0020 §4). The key policy grants CloudWatch Logs only "
        "with the encryption context of this group. https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/encrypt-log-data-kms.html"),
}
