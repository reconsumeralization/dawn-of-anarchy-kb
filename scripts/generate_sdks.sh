#!/bin/bash

# Enhanced SDK Generation Script for Multi-Tenant SaaS API
# --------------------------------------------------------
# This script generates SDKs for multiple languages using openapi-generator-cli.
# It includes improved error handling, argument parsing, and extensibility.
# Requires: openapi-generator-cli (npm or Docker), Java runtime (if not using Docker).

set -euo pipefail

# --- Configuration ---
OPENAPI_SPEC="${OPENAPI_SPEC:-openapi.json}" # Allow override via env var
OUTPUT_DIR="${OUTPUT_DIR:-sdks}"            # Allow override via env var
GENERATOR_CLI="${GENERATOR_CLI:-openapi-generator-cli}" # Can be 'openapi-generator-cli' or 'docker'
LANGUAGES=("python" "typescript-axios")     # Add more languages as needed

# --- Helper Functions ---
function print_usage() {
    echo "Usage: $0 [--spec <openapi.json>] [--output <output_dir>] [--cli <cli|docker>] [--languages <lang1,lang2,...>]"
    echo "  --spec        Path to OpenAPI spec (default: openapi.json)"
    echo "  --output      Output directory for SDKs (default: sdks)"
    echo "  --cli         Use 'openapi-generator-cli' or 'docker' (default: openapi-generator-cli)"
    echo "  --languages   Comma-separated list of languages to generate (default: python,typescript-axios)"
    exit 1
}

function check_dependencies() {
    if [[ "$GENERATOR_CLI" == "openapi-generator-cli" ]]; then
        if ! command -v openapi-generator-cli &>/dev/null; then
            echo "Error: openapi-generator-cli not found. Install via npm or use Docker mode." >&2
            exit 2
        fi
    elif [[ "$GENERATOR_CLI" == "docker" ]]; then
        if ! command -v docker &>/dev/null; then
            echo "Error: Docker not found. Please install Docker or use openapi-generator-cli mode." >&2
            exit 2
        fi
    else
        echo "Error: Unknown GENERATOR_CLI value '$GENERATOR_CLI'. Use 'openapi-generator-cli' or 'docker'." >&2
        exit 2
    fi
}

function run_generator() {
    local lang="$1"
    local out_dir="$2"
    local extra_opts="$3"
    if [[ "$GENERATOR_CLI" == "openapi-generator-cli" ]]; then
        openapi-generator-cli generate \
            -i "$OPENAPI_SPEC" \
            -g "$lang" \
            -o "$out_dir" \
            $extra_opts
    else
        docker run --rm -v "${PWD}:/local" openapitools/openapi-generator-cli generate \
            -i "/local/$OPENAPI_SPEC" \
            -g "$lang" \
            -o "/local/$out_dir" \
            $extra_opts
    fi
}

# --- Parse Arguments ---
while [[ $# -gt 0 ]]; do
    case "$1" in
        --spec)
            OPENAPI_SPEC="$2"
            shift 2
            ;;
        --output)
            OUTPUT_DIR="$2"
            shift 2
            ;;
        --cli)
            GENERATOR_CLI="$2"
            shift 2
            ;;
        --languages)
            IFS=',' read -ra LANGUAGES <<< "$2"
            shift 2
            ;;
        -h|--help)
            print_usage
            ;;
        *)
            echo "Unknown argument: $1"
            print_usage
            ;;
    esac
done

# --- Pre-checks ---
if [ ! -f "$OPENAPI_SPEC" ]; then
    echo "Error: OpenAPI specification file not found at '$OPENAPI_SPEC'" >&2
    exit 1
fi

check_dependencies

mkdir -p "$OUTPUT_DIR"

echo "Generating SDKs from $OPENAPI_SPEC into $OUTPUT_DIR using $GENERATOR_CLI..."
echo "Languages: ${LANGUAGES[*]}"

# --- SDK Generation ---
for lang in "${LANGUAGES[@]}"; do
    case "$lang" in
        python)
            SDK_DIR="$OUTPUT_DIR/python"
            echo "Generating Python SDK in $SDK_DIR..."
            rm -rf "$SDK_DIR"
            run_generator "python" "$SDK_DIR" \
                "--additional-properties=packageName=multi_tenant_saas_api_client,projectName=multi-tenant-saas-api-client,packageVersion=0.1.0"
            ;;
        typescript-axios)
            SDK_DIR="$OUTPUT_DIR/typescript-axios"
            echo "Generating TypeScript (axios) SDK in $SDK_DIR..."
            rm -rf "$SDK_DIR"
            run_generator "typescript-axios" "$SDK_DIR" \
                "--additional-properties=npmName=@my-org/multi-tenant-saas-api-client,npmVersion=0.1.0,supportsES6=true"
            ;;
        java)
            SDK_DIR="$OUTPUT_DIR/java"
            echo "Generating Java SDK in $SDK_DIR..."
            rm -rf "$SDK_DIR"
            run_generator "java" "$SDK_DIR" \
                "--additional-properties=artifactId=multi-tenant-saas-api-client,artifactVersion=0.1.0"
            ;;
        go)
            SDK_DIR="$OUTPUT_DIR/go"
            echo "Generating Go SDK in $SDK_DIR..."
            rm -rf "$SDK_DIR"
            run_generator "go" "$SDK_DIR" \
                "--additional-properties=packageName=multi_tenant_saas_api_client,packageVersion=0.1.0"
            ;;
        *)
            echo "Warning: Language '$lang' is not supported by this script. Skipping."
            ;;
    esac
done

echo -e "\nSDK Generation complete."
echo "Generated SDKs are available in the '$OUTPUT_DIR' directory (as build artifacts if run in CI)."

# --- Post-generation tips ---
cat <<EOF

Tips:
- To add more languages, update the LANGUAGES array and add a case in the script.
- For Docker-based generation, set GENERATOR_CLI=docker or use --cli docker.
- For CI/CD, ensure Java (for CLI) or Docker is available in the environment.
- Validate the generated SDKs and publish to your package registries as needed.

EOF