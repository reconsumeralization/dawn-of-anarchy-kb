"""
SQLAlchemy Base class for database models.

This module defines the Base class that all database models inherit from.
"""

from typing import Any

from sqlalchemy.ext.declarative import as_declarative, declared_attr

@as_declarative()
class Base:
    """
    Base class for all database models.
    
    Provides common functionality like automatic table name generation.
    """
    
    # Make id column and created_at/updated_at a common attribute in Base
    id: Any
    
    @declared_attr
    def __tablename__(cls) -> str:
        """
        Generate the table name automatically based on the class name.
        
        Converts CamelCase class names to snake_case table names.
        """
        # Convert camel case to snake case
        # e.g., "UserPreference" -> "user_preference"
        name = cls.__name__
        # Insert an underscore before each capital letter and convert to lowercase
        # Skip the first letter to avoid leading underscore
        result = name[0].lower()
        for char in name[1:]:
            if char.isupper():
                result += "_" + char.lower()
            else:
                result += char
        return result 