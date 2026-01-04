#!/usr/bin/env python3
"""
Generate Python client from OpenAPI spec.

Uses datamodel-code-generator to create Pydantic models
from the OpenAPI specification.

Usage:
    poetry run python scripts/generate_client.py
"""

import subprocess
import sys
from pathlib import Path


def main() -> None:
    """Generate Python client from OpenAPI spec."""
    project_root = Path(__file__).parent.parent
    openapi_path = project_root / "openapi.yaml"
    output_path = project_root / "src" / "client" / "models.py"
    
    # Ensure output directory exists
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    print(f"📄 Reading OpenAPI spec from: {openapi_path}")
    print(f"📝 Generating client models to: {output_path}")
    
    # Run datamodel-code-generator
    cmd = [
        sys.executable, "-m", "datamodel_code_generator",
        "--input", str(openapi_path),
        "--output", str(output_path),
        "--input-file-type", "openapi",
        "--output-model-type", "pydantic_v2.BaseModel",
        "--use-schema-description",
        "--field-constraints",
        "--use-annotated",
        "--use-double-quotes",
        "--target-python-version", "3.11",
        "--use-standard-collections",
        "--use-union-operator",
        "--enum-field-as-literal", "one",
        "--strict-nullable",
        "--wrap-string-literal",
        "--use-field-description",
    ]
    
    try:
        result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        print("✅ Client models generated successfully!")
        print(result.stdout)
    except subprocess.CalledProcessError as e:
        print(f"❌ Generation failed: {e}")
        print(e.stderr)
        sys.exit(1)
    except FileNotFoundError:
        print("❌ datamodel-code-generator not found. Install with:")
        print("   poetry add datamodel-code-generator --group dev")
        sys.exit(1)


if __name__ == "__main__":
    main()
