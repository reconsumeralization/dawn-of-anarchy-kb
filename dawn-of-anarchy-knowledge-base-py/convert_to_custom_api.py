#!/usr/bin/env python3
"""
Convert Dawn of Anarchy Knowledge Base to Custom API Documentation

This script helps you convert the Dawn of Anarchy Knowledge Base to document your own API.
It updates configuration settings, creates sample API documentation files, and
updates navigation elements.
"""

import os
import json
import re
import sys
import shutil
from pathlib import Path

# Colors for terminal output
class Colors:
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    WARNING = '\033[93m'
    RED = '\033[91m'
    END = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'

def print_header(text):
    """Print a formatted header"""
    print(f"\n{Colors.HEADER}{Colors.BOLD}=== {text} ==={Colors.END}\n")

def print_success(text):
    """Print a success message"""
    print(f"{Colors.GREEN}✓ {text}{Colors.END}")

def print_warning(text):
    """Print a warning message"""
    print(f"{Colors.WARNING}! {text}{Colors.END}")

def print_info(text):
    """Print an info message"""
    print(f"{Colors.BLUE}ℹ {text}{Colors.END}")

def prompt(question, default=None):
    """Prompt the user for input"""
    prompt_text = f"{Colors.CYAN}{question}"
    if default:
        prompt_text += f" [{default}]"
    prompt_text += f": {Colors.END}"
    
    response = input(prompt_text).strip()
    if not response and default:
        return default
    return response

def replace_in_file(file_path, patterns):
    """Replace patterns in a file"""
    if not os.path.exists(file_path):
        print_warning(f"File {file_path} not found, skipping.")
        return False
    
    with open(file_path, 'r', encoding='utf-8') as file:
        content = file.read()
    
    for pattern, replacement in patterns:
        content = re.sub(pattern, replacement, content)
    
    with open(file_path, 'w', encoding='utf-8') as file:
        file.write(content)
    
    return True

def update_app_config(app_path, kb_name, kb_desc):
    """Update the app.py configuration"""
    patterns = [
        (r'\'title\': \'Welcome to the Dawn of Anarchy API Knowledge Base\'', f"'title': '{kb_name}'"),
        (r'\'description\': \'Your comprehensive guide to understanding and utilizing the Dawn of Anarchy API landscape', f"'description': '{kb_desc}'"),
        (r'OLLAMA_MODEL = "phi3:mini"', f'OLLAMA_MODEL = "phi3:mini"  # Small 3.8B parameter model, try llama3:8b or tinyllama if needed'),
    ]
    
    if replace_in_file(app_path, patterns):
        print_success(f"Updated app configuration in {app_path}")

def create_api_docs(data_dir, api_name, api_desc, endpoints):
    """Create a sample API documentation file"""
    template_path = os.path.join(data_dir, 'api_template.json')
    
    if not os.path.exists(template_path):
        print_warning(f"Template file {template_path} not found, creating a new one.")
        
        # Create basic template structure
        template = {
            "title": "",
            "description": "",
            "developer_content": {
                "introduction": "",
                "endpoints": []
            },
            "sections": []
        }
    else:
        # Load existing template
        with open(template_path, 'r', encoding='utf-8') as file:
            template = json.load(file)
    
    # Update with user values
    template['title'] = api_name
    template['description'] = api_desc
    
    # Create sample endpoints if needed
    if endpoints and template.get('developer_content'):
        template['developer_content']['endpoints'] = [
            {"method": "GET", "path": f"/api/v1/{endpoint.lower()}", "description": f"List all {endpoint.lower()}"}
            for endpoint in endpoints.split(',')
        ]
    
    # Save the custom API file
    filename = f"{api_name.lower().replace(' ', '_')}.json"
    output_path = os.path.join(data_dir, filename)

    with open(output_path, 'w', encoding='utf-8') as file:
        json.dump(template, file, indent=2)

    print_success(f"Created API documentation file at {output_path}")
    return filename

def clean_dawn_of_anarchy_data(data_dir):
    """Clean Dawn of Anarchy-specific data files"""
    keep_files = ['api_template.json']

    # Get all JSON files
    json_files = [f for f in os.listdir(data_dir) if f.endswith('.json')]

    # Confirm before deletion
    print_info(f"Found {len(json_files)} JSON files in {data_dir}")
    print_warning("The following files will be removed:")
    for f in json_files:
        if f not in keep_files:
            print(f"  - {f}")

    confirm = prompt("Are you sure you want to delete these files? (yes/no)", "no")
    if confirm.lower() != 'yes':
        print_info("Skipping file deletion.")
        return

    # Delete the files
    for f in json_files:
        if f not in keep_files:
            file_path = os.path.join(data_dir, f)
            try:
                os.remove(file_path)
                print_success(f"Removed {file_path}")
            except Exception as e:
                print_warning(f"Error removing {file_path}: {e}")

def main():
    print_header("Converting Dawn of Anarchy Knowledge Base to Custom API Documentation")

    # Get paths
    base_dir = os.path.dirname(os.path.abspath(__file__))
    app_path = os.path.join(base_dir, 'app.py')
    data_dir = os.path.join(base_dir, 'data')

    # Ensure data directory exists
    os.makedirs(data_dir, exist_ok=True)

    # Get user configuration
    kb_name = prompt("Enter your API Knowledge Base name", "Your API Knowledge Base")
    kb_desc = prompt("Enter a brief description", "Your comprehensive guide to understanding and utilizing your API landscape")

    # Update app configuration
    update_app_config(app_path, kb_name, kb_desc)

    # Clean Dawn of Anarchy data
    clean_option = prompt("Do you want to remove existing Dawn of Anarchy documentation files? (yes/no)", "no")
    if clean_option.lower() == 'yes':
        clean_dawn_of_anarchy_data(data_dir)

    # Create sample API docs
    create_api = prompt("Do you want to create a sample API documentation file? (yes/no)", "yes")
    if create_api.lower() == 'yes':
        api_name = prompt("Enter your API name", "User API")
        api_desc = prompt("Enter API description", "Create, read, update, and delete users in your application")
        endpoints = prompt("Enter comma-separated endpoints (e.g., users,products,orders)", "users")

        filename = create_api_docs(data_dir, api_name, api_desc, endpoints)
        print_info(f"You can view your API documentation by accessing the app and visiting: /concepts/{filename.replace('.json', '')}")

    print_header("Conversion Completed")
    print_info("Next steps:")
    print("1. Update templates/base.html to customize sidebar navigation")
    print("2. Run the application with 'python app.py'")
    print("3. Access the application at http://localhost:5000")
    print(f"\n{Colors.BOLD}Happy documenting!{Colors.END}")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nOperation cancelled by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n{Colors.RED}Error: {e}{Colors.END}")
        sys.exit(1) 