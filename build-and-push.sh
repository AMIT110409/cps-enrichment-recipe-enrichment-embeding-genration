#!/bin/bash
# Script to build and push batch enrichment Docker image to Docker Hub

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check if Docker Hub username is provided
if [ -z "$1" ]; then
    echo -e "${RED}Error: Docker Hub username required${NC}"
    echo "Usage: ./build-and-push.sh <dockerhub-username> [tag]"
    echo "Example: ./build-and-push.sh myusername v1.0.0"
    exit 1
fi

DOCKERHUB_USERNAME=$1
TAG=${2:-latest}
IMAGE_NAME="recipe-batch-enrichment"
FULL_IMAGE_NAME="${DOCKERHUB_USERNAME}/${IMAGE_NAME}:${TAG}"

echo -e "${GREEN}Building Docker image...${NC}"
docker build -f Dockerfile.batch -t ${IMAGE_NAME}:latest .

echo -e "${GREEN}Tagging image as ${FULL_IMAGE_NAME}...${NC}"
docker tag ${IMAGE_NAME}:latest ${FULL_IMAGE_NAME}

echo -e "${YELLOW}Please login to Docker Hub if not already logged in:${NC}"
echo "docker login"
read -p "Press Enter to continue after logging in..."

echo -e "${GREEN}Pushing image to Docker Hub...${NC}"
docker push ${FULL_IMAGE_NAME}

if [ "$TAG" != "latest" ]; then
    echo -e "${GREEN}Also pushing as latest...${NC}"
    docker tag ${IMAGE_NAME}:latest ${DOCKERHUB_USERNAME}/${IMAGE_NAME}:latest
    docker push ${DOCKERHUB_USERNAME}/${IMAGE_NAME}:latest
fi

echo -e "${GREEN}✓ Successfully pushed ${FULL_IMAGE_NAME}${NC}"
echo -e "${YELLOW}You can now pull and run with:${NC}"
echo "docker pull ${FULL_IMAGE_NAME}"
echo "docker run --rm --env-file .env ${FULL_IMAGE_NAME} --top 50"

