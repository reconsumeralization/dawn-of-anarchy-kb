#!/usr/bin/env python
"""
Script to manage environment variables in the .env file.

Requires python-dotenv and typer:
  pip install python-dotenv "typer[all]"
"""

import os
import typer
from dotenv import dotenv_values, set_key, unset_key
from pathlib import Path

# Determine the project root directory (assuming this script is in ./scripts)
PROJECT_ROOT = Path(__file__).parent.parent
DOTENV_PATH = PROJECT_ROOT / ".env"

app = typer.Typer(
    help="Manages variables in the .env file in the project root.",
    add_completion=False
)

@app.command()
def set(
    key: str = typer.Argument(..., help="The environment variable key to set."),
    value: str = typer.Argument(..., help="The value to set for the variable."),
):
    """Sets or updates a variable in the .env file."""
    if not DOTENV_PATH.exists():
        # Create the file if it doesn't exist
        try:
            DOTENV_PATH.touch()
            typer.echo(f"Created empty .env file at: {DOTENV_PATH}")
        except OSError as e:
            typer.secho(f"Error: Could not create .env file at {DOTENV_PATH}. Check permissions.", fg=typer.colors.RED, err=True)
            typer.secho(f"Details: {e}", fg=typer.colors.RED, err=True)
            raise typer.Exit(code=1)
            
    try:
        success = set_key(dotenv_path=str(DOTENV_PATH), key_to_set=key, value_to_set=value)
        if success:
            typer.secho(f"Successfully set {key}={value} in {DOTENV_PATH}", fg=typer.colors.GREEN)
        else:
            # set_key returns None if the file wasn't found, but we check existence first.
            # It might return False if writing fails?
            typer.secho(f"Error: Failed to set {key} in {DOTENV_PATH}. Check file permissions.", fg=typer.colors.RED, err=True)
            raise typer.Exit(code=1)
    except Exception as e:
        typer.secho(f"An unexpected error occurred while writing to {DOTENV_PATH}: {e}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1)

@app.command()
def unset(
    key: str = typer.Argument(..., help="The environment variable key to remove."),
):
    """Removes (unsets) a variable from the .env file."""
    if not DOTENV_PATH.is_file():
        typer.secho(f"Error: .env file not found at {DOTENV_PATH}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1)
        
    try:
        # Check if key exists before trying to remove
        current_values = dotenv_values(dotenv_path=str(DOTENV_PATH))
        if key not in current_values:
            typer.secho(f"Warning: Key '{key}' not found in {DOTENV_PATH}. Nothing to unset.", fg=typer.colors.YELLOW)
            raise typer.Exit()
            
        success, _ = unset_key(dotenv_path=str(DOTENV_PATH), key_to_unset=key)
        if success:
            typer.secho(f"Successfully unset {key} in {DOTENV_PATH}", fg=typer.colors.GREEN)
        else:
            typer.secho(f"Error: Failed to unset {key} in {DOTENV_PATH}. Check file permissions or if key exists.", fg=typer.colors.RED, err=True)
            raise typer.Exit(code=1)
    except Exception as e:
        typer.secho(f"An unexpected error occurred while writing to {DOTENV_PATH}: {e}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1)

@app.command(name="list") # Use name="list" because list is a python keyword
def list_vars():
    """Lists all variables currently set in the .env file."""
    if not DOTENV_PATH.is_file():
        typer.secho(f"Error: .env file not found at {DOTENV_PATH}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1)
        
    try:
        values = dotenv_values(dotenv_path=str(DOTENV_PATH))
        if not values:
            typer.echo(f"{DOTENV_PATH} is empty or contains only comments.")
            raise typer.Exit()
            
        typer.secho(f"Variables in {DOTENV_PATH}:", fg=typer.colors.BLUE)
        for key, value in values.items():
            typer.echo(f"  {key}={value}")
            
    except Exception as e:
        typer.secho(f"An unexpected error occurred while reading {DOTENV_PATH}: {e}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1)

if __name__ == "__main__":
    app() 