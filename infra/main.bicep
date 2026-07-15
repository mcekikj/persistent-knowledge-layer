// Azure Wiki + RAG Insurance Demo - infrastructure
//
// Provisions the evidence layer (Blob Storage, Azure AI Search), the knowledge layer
// (Cosmos DB for NoSQL), the model layer (Foundry / Azure OpenAI) and the runtime
// (Container Apps + FastAPI), wired together with a user-assigned managed identity.
//
// No keys are issued to the application. Every data-plane call is authorized through
// the managed identity and RBAC. The identity is granted the narrowest role that works
// for each service, which is the point of the exercise: the wiki writes persistent
// knowledge, so the thing writing it should not be an account with a connection string.
//
//   az group create -n rg-wikirag-demo -l swedencentral
//   az deployment group create -g rg-wikirag-demo -f infra/main.bicep -p namePrefix=wikirag

targetScope = 'resourceGroup'

@description('Short prefix for resource names. Lowercase letters and digits only.')
@minLength(3)
@maxLength(11)
param namePrefix string = 'wikirag'

@description('Location for all resources.')
param location string = resourceGroup().location

@description('Workspace identifier used as the Cosmos DB partition key and the search filter.')
param workspaceId string = 'ostermere-insurance-demo'

@description('Chat/reasoning model deployment name.')
param chatModelName string = 'gpt-5-mini'

@description('Chat model version, as published in the target region.')
param chatModelVersion string = '2025-08-07'

@description('Embedding model name.')
param embeddingModelName string = 'text-embedding-3-small'

@description('Embedding deployment name. Deliberately different from the model name: in live validation (swedencentral, 2026-07), an embedding deployment named identically to its model got permanently stuck in the gateway router ("unknown_model" on every call) while an identical deployment under a different name worked on the first call. Chat deployments do not show this problem.')
param embeddingDeploymentName string = 'embed-3-small'

@description('Container image. Leave as the default placeholder for the first deployment, then push the real image and update the Container App revision.')
param containerImage string = 'mcr.microsoft.com/azuredocs/containerapps-helloworld:latest'

@description('Azure AI Search SKU. "free" works for a demo (vector search supported; no managed identity, no semantic ranker, one per subscription). "basic" is the smallest production tier.')
@allowed(['free', 'basic', 'standard'])
param searchSku string = 'basic'

@description('Minimum Container App replicas. 1 avoids cold starts in production; 0 is right for a demo that is exercised from a developer machine.')
@minValue(0)
@maxValue(3)
param minReplicas int = 1

@description('Optional objectId of the deploying user. When set, the same data-plane roles granted to the managed identity are also granted to this principal, so seeding and tests can run from a developer machine.')
param deployerPrincipalId string = ''

var suffix = uniqueString(resourceGroup().id)
// Storage account names are capped at 24 characters; take() guards against a long prefix.
var storageName = take(toLower('${namePrefix}st${suffix}'), 24)
var searchName = toLower('${namePrefix}-search-${suffix}')
var cosmosName = toLower('${namePrefix}-cosmos-${suffix}')
var foundryName = toLower('${namePrefix}-foundry-${suffix}')
var kvName = toLower('${namePrefix}-kv-${suffix}')

// ---------------------------------------------------------------- identity

resource identity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: '${namePrefix}-identity'
  location: location
}

// ------------------------------------------------------------ observability

resource logs 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: '${namePrefix}-logs'
  location: location
  properties: {
    sku: { name: 'PerGB2018' }
    retentionInDays: 30
  }
}

resource insights 'Microsoft.Insights/components@2020-02-02' = {
  name: '${namePrefix}-insights'
  location: location
  kind: 'web'
  properties: {
    Application_Type: 'web'
    WorkspaceResourceId: logs.id
  }
}

// ------------------------------------------------- evidence layer: raw sources

resource storage 'Microsoft.Storage/storageAccounts@2023-05-01' = {
  name: storageName
  location: location
  sku: { name: 'Standard_LRS' }
  kind: 'StorageV2'
  properties: {
    allowBlobPublicAccess: false
    allowSharedKeyAccess: false // force Entra ID auth; no connection strings
    minimumTlsVersion: 'TLS1_2'
    supportsHttpsTrafficOnly: true
  }
}

resource blobService 'Microsoft.Storage/storageAccounts/blobServices@2023-05-01' = {
  parent: storage
  name: 'default'
  properties: {
    // Originals must survive an ingestion bug. Versioning and soft delete are the cheapest
    // insurance available on the one artifact the system cannot regenerate.
    isVersioningEnabled: true
    deleteRetentionPolicy: {
      enabled: true
      days: 30
    }
    containerDeleteRetentionPolicy: {
      enabled: true
      days: 30
    }
  }
}

resource rawContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-05-01' = {
  parent: blobService
  name: 'raw-sources'
  properties: { publicAccess: 'None' }
}

resource wikiExportContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-05-01' = {
  parent: blobService
  name: 'wiki-export'
  properties: { publicAccess: 'None' }
}

// ---------------------------------------------- evidence layer: chunk retrieval

resource search 'Microsoft.Search/searchServices@2024-06-01-preview' = {
  name: searchName
  location: location
  sku: { name: searchSku }
  // The free tier supports neither managed identity nor semantic ranking.
  identity: searchSku == 'free' ? null : { type: 'SystemAssigned' }
  properties: {
    replicaCount: 1
    partitionCount: 1
    hostingMode: 'default'
    publicNetworkAccess: 'enabled'
    // Data-plane RBAC instead of admin keys.
    authOptions: null
    disableLocalAuth: true
    semanticSearch: searchSku == 'free' ? null : 'free'
  }
}

// -------------------------------------------- knowledge layer: structured wiki

resource cosmos 'Microsoft.DocumentDB/databaseAccounts@2024-11-15' = {
  name: cosmosName
  location: location
  kind: 'GlobalDocumentDB'
  properties: {
    databaseAccountOfferType: 'Standard'
    disableLocalAuth: true // Entra ID only
    enableFreeTier: false
    consistencyPolicy: { defaultConsistencyLevel: 'Session' }
    locations: [
      {
        locationName: location
        failoverPriority: 0
        isZoneRedundant: false
      }
    ]
    capabilities: [
      // Serverless suits a demo and a spiky early workload: you pay for the requests you
      // make. Move to provisioned throughput once you have measured real RU consumption.
      { name: 'EnableServerless' }
    ]
  }
}

resource cosmosDb 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases@2024-11-15' = {
  parent: cosmos
  name: 'knowledge'
  properties: {
    resource: { id: 'knowledge' }
  }
}

resource wikiContainer 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases/containers@2024-11-15' = {
  parent: cosmosDb
  name: 'wiki'
  properties: {
    resource: {
      id: 'wiki'
      partitionKey: {
        // One partition per workspace. Every wiki object carries a `type` discriminator,
        // so concepts, decisions and contradictions share the container and a single query
        // can pull a whole workspace's knowledge without a cross-partition fan-out.
        paths: ['/workspace_id']
        kind: 'Hash'
      }
      indexingPolicy: {
        indexingMode: 'consistent'
        includedPaths: [{ path: '/*' }]
        excludedPaths: [{ path: '/"_etag"/?' }]
      }
    }
  }
}

// -------------------------------------------------------------- model layer

resource foundry 'Microsoft.CognitiveServices/accounts@2024-10-01' = {
  name: foundryName
  location: location
  kind: 'AIServices'
  sku: { name: 'S0' }
  identity: { type: 'SystemAssigned' }
  properties: {
    customSubDomainName: foundryName
    publicNetworkAccess: 'Enabled'
    disableLocalAuth: true
  }
}

resource chatDeployment 'Microsoft.CognitiveServices/accounts/deployments@2024-10-01' = {
  parent: foundry
  name: chatModelName
  sku: {
    name: 'GlobalStandard'
    capacity: 50
  }
  properties: {
    model: {
      format: 'OpenAI'
      name: chatModelName
      version: chatModelVersion
    }
  }
}

resource embeddingDeployment 'Microsoft.CognitiveServices/accounts/deployments@2024-10-01' = {
  parent: foundry
  name: embeddingDeploymentName
  sku: {
    // text-embedding-3-small offers GlobalStandard (not Standard) in most regions,
    // including swedencentral. Verified against `az cognitiveservices model list`.
    name: 'GlobalStandard'
    capacity: 50
  }
  properties: {
    model: {
      format: 'OpenAI'
      name: embeddingModelName
      version: '1'
    }
  }
  dependsOn: [chatDeployment] // deployments on one account serialize
}

// ------------------------------------------------------------------ secrets

resource keyVault 'Microsoft.KeyVault/vaults@2023-07-01' = {
  name: kvName
  location: location
  properties: {
    sku: { family: 'A', name: 'standard' }
    tenantId: subscription().tenantId
    enableRbacAuthorization: true
    enableSoftDelete: true
    softDeleteRetentionInDays: 7
  }
}

// -------------------------------------------------------------------- RBAC
// Built-in role definition IDs. These are stable GUIDs, not names, because role
// assignment requires the definition ID.

var roles = {
  storageBlobDataContributor: 'ba92f5b4-2d11-453d-a403-e96b0029c9fe'
  searchIndexDataContributor: '8ebe5a00-799e-43f5-93ac-243d3dce84a7'
  searchServiceContributor: '7ca78c08-252a-4471-8644-bb5ff32d4ba0'
  cognitiveServicesOpenAIUser: '5e0bd9bd-7b93-4f28-af87-19fc36ad61bd'
  keyVaultSecretsUser: '4633458b-17de-408a-b874-0445c86b69e6'
  monitoringMetricsPublisher: '3913510d-42f4-4e42-8a64-420c390055eb'
}

resource blobRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(storage.id, identity.id, roles.storageBlobDataContributor)
  scope: storage
  properties: {
    principalId: identity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.storageBlobDataContributor)
  }
}

resource searchDataRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(search.id, identity.id, roles.searchIndexDataContributor)
  scope: search
  properties: {
    principalId: identity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.searchIndexDataContributor)
  }
}

// Needed only by create_search_index.py, which defines the index schema. A runtime that
// only queries and upserts documents does not need this - split the identities in production.
resource searchServiceRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(search.id, identity.id, roles.searchServiceContributor)
  scope: search
  properties: {
    principalId: identity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.searchServiceContributor)
  }
}

resource openAiRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(foundry.id, identity.id, roles.cognitiveServicesOpenAIUser)
  scope: foundry
  properties: {
    principalId: identity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.cognitiveServicesOpenAIUser)
  }
}

resource kvRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(keyVault.id, identity.id, roles.keyVaultSecretsUser)
  scope: keyVault
  properties: {
    principalId: identity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.keyVaultSecretsUser)
  }
}

// Deployer (human) grants - mirror of the identity's data-plane roles, created only
// when deployerPrincipalId is supplied. Lets `python -m app.seed_azure` and pytest run
// locally under the signed-in user's Azure CLI credential.
resource blobRoleUser 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (deployerPrincipalId != '') {
  name: guid(storage.id, deployerPrincipalId, roles.storageBlobDataContributor)
  scope: storage
  properties: {
    principalId: deployerPrincipalId
    principalType: 'User'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.storageBlobDataContributor)
  }
}

resource searchDataRoleUser 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (deployerPrincipalId != '') {
  name: guid(search.id, deployerPrincipalId, roles.searchIndexDataContributor)
  scope: search
  properties: {
    principalId: deployerPrincipalId
    principalType: 'User'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.searchIndexDataContributor)
  }
}

resource searchServiceRoleUser 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (deployerPrincipalId != '') {
  name: guid(search.id, deployerPrincipalId, roles.searchServiceContributor)
  scope: search
  properties: {
    principalId: deployerPrincipalId
    principalType: 'User'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.searchServiceContributor)
  }
}

resource openAiRoleUser 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (deployerPrincipalId != '') {
  name: guid(foundry.id, deployerPrincipalId, roles.cognitiveServicesOpenAIUser)
  scope: foundry
  properties: {
    principalId: deployerPrincipalId
    principalType: 'User'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.cognitiveServicesOpenAIUser)
  }
}

resource cosmosDataRoleUser 'Microsoft.DocumentDB/databaseAccounts/sqlRoleAssignments@2024-11-15' = if (deployerPrincipalId != '') {
  parent: cosmos
  name: guid(cosmos.id, deployerPrincipalId, 'data-contributor')
  properties: {
    principalId: deployerPrincipalId
    roleDefinitionId: '${cosmos.id}/sqlRoleDefinitions/00000000-0000-0000-0000-000000000002'
    scope: cosmos.id
  }
}

// Cosmos DB data-plane RBAC is its own system: SQL role assignments, not Azure RBAC.
// 00000000-0000-0000-0000-000000000002 is the built-in Cosmos DB Data Contributor.
resource cosmosDataRole 'Microsoft.DocumentDB/databaseAccounts/sqlRoleAssignments@2024-11-15' = {
  parent: cosmos
  name: guid(cosmos.id, identity.id, 'data-contributor')
  properties: {
    principalId: identity.properties.principalId
    roleDefinitionId: '${cosmos.id}/sqlRoleDefinitions/00000000-0000-0000-0000-000000000002'
    scope: cosmos.id
  }
}

// ----------------------------------------------------------------- runtime

resource containerEnv 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: '${namePrefix}-env'
  location: location
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logs.properties.customerId
        sharedKey: logs.listKeys().primarySharedKey
      }
    }
  }
}

resource containerApp 'Microsoft.App/containerApps@2024-03-01' = {
  name: '${namePrefix}-api'
  location: location
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${identity.id}': {}
    }
  }
  properties: {
    managedEnvironmentId: containerEnv.id
    configuration: {
      ingress: {
        external: true
        targetPort: 8000
        transport: 'auto'
        allowInsecure: false
      }
    }
    template: {
      containers: [
        {
          name: 'api'
          image: containerImage
          resources: {
            cpu: json('1.0')
            memory: '2Gi'
          }
          env: [
            { name: 'APP_MODE', value: 'azure' }
            { name: 'WORKSPACE_ID', value: workspaceId }
            { name: 'AZURE_CLIENT_ID', value: identity.properties.clientId } // DefaultAzureCredential picks this up
            { name: 'AZURE_OPENAI_BASE_URL', value: '${foundry.properties.endpoint}openai/v1/' }
            { name: 'AZURE_OPENAI_CHAT_DEPLOYMENT', value: chatModelName }
            { name: 'AZURE_OPENAI_EMBEDDING_DEPLOYMENT', value: embeddingDeploymentName }
            { name: 'AZURE_SEARCH_ENDPOINT', value: 'https://${search.name}.search.windows.net' }
            { name: 'AZURE_SEARCH_INDEX', value: 'insurance-evidence' }
            { name: 'AZURE_COSMOS_ENDPOINT', value: cosmos.properties.documentEndpoint }
            { name: 'AZURE_COSMOS_DATABASE', value: 'knowledge' }
            { name: 'AZURE_COSMOS_CONTAINER', value: 'wiki' }
            { name: 'AZURE_STORAGE_ACCOUNT_URL', value: storage.properties.primaryEndpoints.blob }
            { name: 'APPLICATIONINSIGHTS_CONNECTION_STRING', value: insights.properties.ConnectionString }
          ]
          probes: [
            {
              type: 'Readiness'
              httpGet: { path: '/health', port: 8000 }
              initialDelaySeconds: 5
              periodSeconds: 10
            }
          ]
        }
      ]
      scale: {
        // For production, 1 warm replica avoids cold starts; for a demo, 0 costs nothing.
        minReplicas: minReplicas
        maxReplicas: 3
      }
    }
  }
  dependsOn: [
    blobRole
    searchDataRole
    openAiRole
    cosmosDataRole
  ]
}

// ----------------------------------------------------------------- outputs

output apiUrl string = 'https://${containerApp.properties.configuration.ingress.fqdn}'
output foundryEndpoint string = '${foundry.properties.endpoint}openai/v1/'
output searchEndpoint string = 'https://${search.name}.search.windows.net'
output cosmosEndpoint string = cosmos.properties.documentEndpoint
output storageAccountUrl string = storage.properties.primaryEndpoints.blob
output identityClientId string = identity.properties.clientId
output identityPrincipalId string = identity.properties.principalId
