# Quick Start: Docker Batch Enrichment

## 🚀 Quick Start Guide

### Step 1: Navigate to Project Directory

Open your terminal/command prompt and navigate to the project root:

```bash
cd C:\Users\AmitRathore\Downloads\CPS.recipe-search-enrichment
```

**Verify you're in the right place** - you should see these files:
- `Dockerfile.batch`
- `docker-compose.batch.yml`
- `batch_enrich_azure_recipes.py`
- `requirements.txt`

### Step 2: Create .env File (if not exists)

Create a `.env` file in the project root with your Azure credentials:

```bash
# On Windows (PowerShell)
New-Item -Path .env -ItemType File -Force

# On Linux/Mac
touch .env
```

Then edit `.env` and add:
```env
AZURE_SEARCH_ENDPOINT=https://ar-az-est1-d-cps-ais-001.search.windows.net
AZURE_SEARCH_KEY=your-search-key-here
AZURE_SEARCH_INDEX_NAME=recipes-search-index
EMBEDDING_PROVIDER=sentence-transformers
EMBEDDING_MODEL_NAME=all-MiniLM-L6-v2
EMBEDDING_DEVICE=cpu
```

### Step 3: Build the Docker Image

From the project root directory:

```bash
docker build -f Dockerfile.batch -t recipe-batch-enrichment:latest .
```

Or use Make:
```bash
make docker-batch-build
```

### Step 4: Test Locally (Optional)

Test with 50 recipes before pushing:

```bash
docker-compose -f docker-compose.batch.yml run --rm batch-enrichment --top 50
```

Or use Make:
```bash
make docker-batch-test
```

### Step 5: Push to Docker Hub

**Option A: Using the script (Easiest)**
```bash
./build-and-push.sh your-dockerhub-username v1.0.0
```

**Option B: Using Make**
```bash
make docker-batch-push DOCKERHUB_USERNAME=your-dockerhub-username
```

**Option C: Manual steps**
```bash
# 1. Login to Docker Hub
docker login

# 2. Tag the image (replace 'your-username' with your Docker Hub username)
docker tag recipe-batch-enrichment:latest your-username/recipe-batch-enrichment:v1.0.0

# 3. Push to Docker Hub
docker push your-username/recipe-batch-enrichment:v1.0.0

# 4. Also push as 'latest' tag
docker tag recipe-batch-enrichment:latest your-username/recipe-batch-enrichment:latest
docker push your-username/recipe-batch-enrichment:latest
```

## ✅ Verify It Works

After pushing, test pulling and running:

```bash
# Pull the image
docker pull your-username/recipe-batch-enrichment:latest

# Run it
docker run --rm \
  --env-file .env \
  your-username/recipe-batch-enrichment:latest \
  --top 10
```

## 📋 Common Commands Reference

All commands should be run from: `C:\Users\AmitRathore\Downloads\CPS.recipe-search-enrichment`

| Command | Description |
|---------|-------------|
| `make docker-batch-build` | Build the Docker image |
| `make docker-batch-test` | Test with 50 recipes |
| `make docker-batch-push DOCKERHUB_USERNAME=your-username` | Push to Docker Hub |
| `docker-compose -f docker-compose.batch.yml run --rm batch-enrichment --top 50` | Run with custom options |
| `docker build -f Dockerfile.batch -t recipe-batch-enrichment:latest .` | Build manually |
| `./build-and-push.sh your-username v1.0.0` | Build and push script |

## 🔍 Troubleshooting

### "Cannot find Dockerfile.batch"
- Make sure you're in the project root directory
- Run: `pwd` (Linux/Mac) or `cd` (Windows) to check current directory
- List files: `ls Dockerfile.batch` (Linux/Mac) or `dir Dockerfile.batch` (Windows)

### "docker: command not found"
- Install Docker Desktop: https://www.docker.com/products/docker-desktop
- Make sure Docker is running

### "Permission denied" (Linux/Mac)
- Add your user to docker group: `sudo usermod -aG docker $USER`
- Log out and log back in

### "Cannot connect to Docker daemon"
- Start Docker Desktop
- On Linux: `sudo systemctl start docker`

## 📚 Next Steps

Once pushed to Docker Hub, you can:
- Use it in Kubernetes CronJobs
- Schedule it with Azure Container Instances
- Run it in any Docker-compatible environment
- Share it with your team

See `DOCKER_BATCH_README.md` for detailed documentation.

