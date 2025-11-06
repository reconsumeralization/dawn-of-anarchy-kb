'''
Generates the OpenAPI specification file (openapi.json) from the FastAPI app.
'''

import json
import os
import sys
from pathlib import Path

# Add project root to Python path to allow importing 'main'
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from main import app  # Import your FastAPI app instance

OUTPUT_FILE = "openapi.json"

def generate_openapi_spec():
    print(f"Generating OpenAPI spec to {OUTPUT_FILE}...")
    openapi_schema = app.openapi()
    
    output_path = project_root / OUTPUT_FILE
    with open(output_path, 'w') as f:
        json.dump(openapi_schema, f, indent=2)
        
    print(f"Successfully wrote OpenAPI spec to {output_path}")

if __name__ == "__main__":
    generate_openapi_spec() 