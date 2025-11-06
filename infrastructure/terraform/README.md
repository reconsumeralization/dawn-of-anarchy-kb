# Terraform Infrastructure Code

This directory contains the Terraform code used to provision and manage the infrastructure for the Multi-Tenant SaaS API.

## Structure

*   `modules/`: Contains reusable Terraform modules for common components (e.g., VPC, EKS Cluster, RDS Database).
*   `environments/`: Contains environment-specific configurations (e.g., staging, production) that instantiate the modules with appropriate variables.
    *   `environments/staging/`: Configuration for the Staging environment.
    *   `environments/production/`: Configuration for the Production environment.
*   `provider.tf`: Configures the Terraform provider (e.g., AWS).
*   `backend.tf`: Configures Terraform state storage (e.g., S3 backend).
*   `variables.tf`: Common variables used across environments.
*   `outputs.tf`: Common outputs.

## Usage

1.  Configure AWS credentials.
2.  Navigate to the desired environment directory (e.g., `cd environments/staging`).
3.  Initialize Terraform: `terraform init`
4.  Plan changes: `terraform plan`
5.  Apply changes: `terraform apply`

Refer to the README files within each subdirectory for more detailed information. 