# Terraform Environments

This directory contains the root configurations for each deployment environment (e.g., staging, production).

Each environment subdirectory typically contains:
*   `main.tf`: Instantiates modules from the `modules/` directory using environment-specific variables.
*   `variables.tf`: Defines input variables specific to this environment.
*   `outputs.tf`: Defines outputs specific to this environment (e.g., cluster endpoint, database address).
*   `backend.tf`: (Optional) Overrides or defines backend configuration specific to the environment state. 