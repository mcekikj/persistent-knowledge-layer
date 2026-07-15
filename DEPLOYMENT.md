# Azure deployment

## The short version

```bash
az group create -n rg-wikirag-demo -l swedencentral
az deployment group create -g rg-wikirag-demo -f infra/main.bicep -p namePrefix=wikirag
```

`infra/main.bicep` provisions the whole stack and wires it together with a user-assigned managed identity. **No keys are issued to the application.** `disableLocalAuth` / `allowSharedKeyAccess: false` is set on Storage, AI Search, Cosmos and Foundry, so there is no connection string to leak.

What it creates:

| Resource | Notes |
|---|---|
| Storage account | `raw-sources` + `wiki-export` containers, **versioning and soft delete on** |
| Azure AI Search | Vector + semantic, `basic` SKU, data-plane RBAC only |
| Cosmos DB for NoSQL | Serverless, database `knowledge`, container `wiki`, partition key `/workspace_id` |
| Microsoft Foundry | Chat + embedding deployments |
| Key Vault | RBAC-authorized, soft delete on |
| Log Analytics + App Insights | Container App logs and traces |
| Container Apps env + app | `minReplicas: 1` — see below |
| User-assigned identity | Plus 6 role assignments |

Deployment outputs give you everything `.env` needs:

```bash
az deployment group show -g rg-wikirag-demo -n main --query properties.outputs
```

Then:

```bash
export APP_MODE=azure
python -m app.create_search_index    # needs Search Service Contributor
python -m app.seed_azure             # ingests the 21 docs, then overlays the curated wiki
pytest -q
```

### Things worth knowing before you run it

**Demo sizing parameters (all live-verified in swedencentral):** `searchSku=free` runs vector + hybrid search at zero cost (no semantic ranker, no service identity - the Bicep handles both conditionally); `minReplicas=0` scales the Container App to zero; `deployerPrincipalId=<your objectId>` mirrors the identity's data-plane roles onto your user so seeding and tests run locally. The validated demo deployment used all three.

**Embedding deployment name.** Do not name the embedding deployment identically to its model. In live validation, a deployment named `text-embedding-3-small` reported healthy but returned `unknown_model` on every call, while an identical deployment named `embed-3-small` worked immediately. The Bicep's `embeddingDeploymentName` parameter (default `embed-3-small`) exists because of this.

**Model availability is regional and changes.** The Bicep defaults to `gpt-5-mini` and `text-embedding-3-small`. Check what is actually deployable in your target region before you deploy, and override `chatModelName` / `chatModelVersion` / `embeddingModelName` if needed.

**Cosmos data-plane RBAC is its own system.** SQL role assignments, not Azure RBAC. The Bicep handles this, but if you provision Cosmos by hand and then get 403s on every read, this is why.

**`minReplicas: 1`, not 0.** Scale-to-zero looks like free money and then charges you a cold start plus a model handshake on the first request after every scale-in. One warm replica is the cheaper trade for an interactive API.

**Two search roles are granted.** `Search Index Data Contributor` for the runtime, and `Search Service Contributor` because `create_search_index.py` defines the index schema. In production, split these: the runtime should not be able to redefine the index.

---

## Manual checklist (if you are not using the Bicep)

Azure portal screens and regional model availability change over time, so validate SKU and model availability in the target subscription and region.

## 1. Resource group

Create one resource group for the demonstration. A production environment should normally separate development, test and production resources.

## 2. Microsoft Foundry

Create a Foundry resource and project, then deploy:

- a chat/reasoning model for extraction and answering;
- an embedding model compatible with the configured vector dimensions.

Record:

- the v1 base URL ending in `/openai/v1/`;
- the chat deployment name;
- the embedding deployment name.

Prefer Microsoft Entra ID and managed identity. API-key configuration is included only to simplify an initial technical run.

## 3. Azure AI Search

Create an Azure AI Search service capable of vector search. Set `AZURE_SEARCH_ENDPOINT`, then run:

```bash
python -m app.create_search_index
```

The index includes:

- `workspace_id` and `source_id` filter fields;
- searchable `title` and `content` fields;
- a vector field named `content_vector`;
- an HNSW vector profile.

Grant the application identity the minimum roles required to read and write index content. Keep service administration separate from data-plane query permissions.

## 4. Azure Cosmos DB for NoSQL

Create an account and use:

```text
Database: knowledge
Container: wiki
Partition key: /workspace_id
```

The code can create the database and container when the application identity has sufficient permissions. For stricter production environments, create them through infrastructure-as-code and grant only data-plane access to the runtime.

## 5. Azure Storage

Create containers such as:

```text
raw-sources
wiki-export
```

Enable appropriate versioning, retention and soft-delete settings. Grant the runtime identity Blob Data Contributor only where write access is needed.

## 6. Azure Container Apps

Build the Docker image and deploy it to Container Apps. Microsoft documents `az containerapp up --source .` as a convenient source-to-cloud path for simple FastAPI deployments; controlled environments may instead build in CI and push to Azure Container Registry.

Configure environment variables from `.env.example`. Do not store production secrets in the image or repository.

Recommended runtime settings:

- system-assigned or user-assigned managed identity;
- HTTPS ingress;
- minimum replicas set according to latency needs;
- Application Insights / Log Analytics integration;
- CPU and memory sized after measuring extraction and response workloads;
- private networking where required.

## 7. Identity and RBAC

Typical permissions include narrowly scoped equivalents for:

- Foundry model inference;
- Azure AI Search data read/write;
- Cosmos DB data access;
- Blob Storage data access;
- Key Vault secret read, only when secrets remain necessary.

Do not use one highly privileged identity for every environment.

## 8. Seed and validate

Set `APP_MODE=azure`, then run:

```bash
python -m app.seed_azure
pytest -q
```

Validate these scenarios:

1. Wiki-first comparison of RCV and ACV.
2. Evidence-first query asking for exact H3 wording.
3. Hybrid query reconciling the 20-year general threshold and 15-year H3 threshold.
4. Obsidian export.
5. Authorization isolation between workspaces.

## 9. Production extensions

Before production use, add:

- asynchronous ingestion through Event Grid and a queue;
- Document Intelligence for PDFs and scans;
- strict structured output schemas;
- patch approval and audit history;
- source deletion propagation;
- evaluation datasets and regression tests;
- prompt and model version tracking;
- security trimming at source, chunk, wiki and export levels.
