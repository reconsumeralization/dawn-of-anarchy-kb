"""
Filtering utilities for API endpoints.

This module provides utilities for filtering, sorting, and querying data
from database tables in a consistent way across all API endpoints.
"""
from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Optional, TypeVar, Union, Any

from fastapi import Depends, Query
from pydantic import BaseModel
from sqlalchemy import asc, desc
from sqlalchemy.orm import Query as SQLAQuery
from sqlalchemy.sql.elements import BinaryExpression
import structlog

from config.settings import settings

# Set up logging
logger = structlog.get_logger(__name__)

# Type variable for the query object
T = TypeVar("T")


class SortOrder(str, Enum):
    """Sort order options."""
    ASC = "asc"
    DESC = "desc"


@dataclass
class SortParams:
    """Sort parameters for query ordering."""
    field: Optional[str] = None
    order: SortOrder = SortOrder.ASC

    def apply_to_query(self, query: SQLAQuery, model_cls: Any) -> SQLAQuery:
        """
        Apply sort parameters to a SQLAlchemy query.
        
        Args:
            query: The SQLAlchemy query to modify
            model_cls: The model class being queried
            
        Returns:
            The modified query with sorting applied
        """
        if not self.field or not hasattr(model_cls, self.field):
            return query
            
        column = getattr(model_cls, self.field)
        
        if self.order == SortOrder.DESC:
            return query.order_by(desc(column))
        else:
            return query.order_by(asc(column))


def get_sort_params(
    sort_by: Optional[str] = Query(None, description="Field to sort by"),
    sort_order: Optional[SortOrder] = Query(
        SortOrder.ASC,
        description="Sort order (asc or desc)"
    )
) -> SortParams:
    """
    FastAPI dependency for getting sort parameters from query string.
    
    Args:
        sort_by: Field to sort by
        sort_order: Sort order (asc or desc)
        
    Returns:
        SortParams object with the specified sort parameters
    """
    # Handle None value for sort_order by using default
    return SortParams(field=sort_by, order=sort_order or SortOrder.ASC)


class FilterOperator(str, Enum):
    """Filter operator options."""
    EQ = "eq"  # Equal
    NE = "ne"  # Not equal
    GT = "gt"  # Greater than
    GE = "ge"  # Greater than or equal
    LT = "lt"  # Less than
    LE = "le"  # Less than or equal
    LIKE = "like"  # LIKE pattern (case-sensitive)
    ILIKE = "ilike"  # ILIKE pattern (case-insensitive)
    IN = "in"  # IN a list of values
    NOT_IN = "not_in"  # NOT IN a list of values
    IS_NULL = "is_null"  # IS NULL
    IS_NOT_NULL = "is_not_null"  # IS NOT NULL


def apply_field_filter(
    query: SQLAQuery, 
    model_cls: Any, 
    field_name: str, 
    value: Any, 
    operator: FilterOperator = FilterOperator.EQ
) -> SQLAQuery:
    """
    Apply a filter to a query based on a field name, value, and operator.
    
    Args:
        query: The SQLAlchemy query to modify
        model_cls: The model class being queried
        field_name: The name of the field to filter on
        value: The value to filter by
        operator: The filter operator to use
        
    Returns:
        The modified query with the filter applied
    """
    if not hasattr(model_cls, field_name):
        return query
        
    column = getattr(model_cls, field_name)
    
    if operator == FilterOperator.EQ:
        return query.filter(column == value)
    elif operator == FilterOperator.NE:
        return query.filter(column != value)
    elif operator == FilterOperator.GT:
        return query.filter(column > value)
    elif operator == FilterOperator.GE:
        return query.filter(column >= value)
    elif operator == FilterOperator.LT:
        return query.filter(column < value)
    elif operator == FilterOperator.LE:
        return query.filter(column <= value)
    elif operator == FilterOperator.LIKE:
        return query.filter(column.like(f"%{value}%"))
    elif operator == FilterOperator.ILIKE:
        return query.filter(column.ilike(f"%{value}%"))
    elif operator == FilterOperator.IN:
        return query.filter(column.in_(value))
    elif operator == FilterOperator.NOT_IN:
        return query.filter(~column.in_(value))
    elif operator == FilterOperator.IS_NULL:
        return query.filter(column.is_(None))
    elif operator == FilterOperator.IS_NOT_NULL:
        return query.filter(column.is_not(None))
    
    return query


class Filter:
    """
    Represents a single filter condition.
    
    Example: field__operator=value (e.g., name__like=john)
    """
    
    def __init__(self, field: str, operator: FilterOperator, value: Any):
        """
        Initialize a filter.
        
        Args:
            field: Name of the model field to filter on
            operator: Operator to apply
            value: Value to compare against
        """
        self.field = field
        self.operator = operator
        self.value = value
    
    def apply(self, model_class: Any) -> Optional[BinaryExpression]:
        """
        Apply the filter to a SQLAlchemy model class.
        
        Args:
            model_class: SQLAlchemy model class with the field to filter
            
        Returns:
            SQLAlchemy binary expression for the filter, or None if invalid
        """
        # Check if field exists on model
        if not hasattr(model_class, self.field):
            logger.warning(f"Filtering on non-existent field: {self.field}")
            return None
            
        column = getattr(model_class, self.field)
        
        # Apply operator
        if self.operator == FilterOperator.EQ:
            return column == self.value
        elif self.operator == FilterOperator.NE:
            return column != self.value
        elif self.operator == FilterOperator.GT:
            return column > self.value
        elif self.operator == FilterOperator.GE:
            return column >= self.value
        elif self.operator == FilterOperator.LT:
            return column < self.value
        elif self.operator == FilterOperator.LE:
            return column <= self.value
        elif self.operator == FilterOperator.LIKE:
            return column.like(f"%{self.value}%")
        elif self.operator == FilterOperator.ILIKE:
            return column.ilike(f"%{self.value}%")
        elif self.operator == FilterOperator.IN:
            # Split comma-separated string if string provided
            values = self.value.split(',') if isinstance(self.value, str) else self.value
            return column.in_(values)
        elif self.operator == FilterOperator.NOT_IN:
            # Split comma-separated string if string provided
            values = self.value.split(',') if isinstance(self.value, str) else self.value
            return column.not_in(values)
        elif self.operator == FilterOperator.IS_NULL:
            return column.is_(None)
        elif self.operator == FilterOperator.IS_NOT_NULL:
            return column.is_not(None)
        else:
            logger.warning(f"Unsupported filter operator: {self.operator}")
            return None


class FilterParams:
    """
    Parses and stores filter parameters from query string.
    
    Format: ?field__operator=value
    Example: ?name__like=john&age__gt=18
    """
    
    def __init__(self, filter_params: Optional[Dict[str, str]] = None):
        """
        Initialize with filter parameters.
        
        Args:
            filter_params: Dictionary of filter parameters
        """
        self.filter_params = filter_params or {}
        self.filters: List[Filter] = []
        self._parse_filters()
    
    def _parse_filters(self) -> None:
        """Parse filter parameters into Filter objects."""
        for key, value in self.filter_params.items():
            if "__" not in key:
                # Assume equality if no operator specified
                field = key
                operator = FilterOperator.EQ
            else:
                parts = key.split("__")
                if len(parts) != 2:
                    logger.warning(f"Invalid filter format: {key}")
                    continue
                    
                field, op_str = parts
                
                try:
                    operator = FilterOperator(op_str)
                except ValueError:
                    logger.warning(f"Unknown filter operator: {op_str}")
                    continue
            
            # Handle special operators that don't need values
            if operator in (FilterOperator.IS_NULL, FilterOperator.IS_NOT_NULL):
                # For these, the value is a boolean indicating if we should apply the filter
                if value.lower() in ("true", "1", "yes"):
                    self.filters.append(Filter(field, operator, None))
            else:
                self.filters.append(Filter(field, operator, value))
    
    def apply_to_query(self, query: Any, model_class: Any) -> Any:
        """
        Apply all filters to a SQLAlchemy query.
        
        Args:
            query: SQLAlchemy query to filter
            model_class: SQLAlchemy model class with the fields to filter
            
        Returns:
            Filtered query
        """
        for filter_item in self.filters:
            condition = filter_item.apply(model_class)
            if condition is not None:
                query = query.where(condition)
        
        return query
    
    @classmethod
    def from_request(cls, **query_params) -> 'FilterParams':
        """
        Create FilterParams from FastAPI request query parameters.
        
        Args:
            **query_params: Query parameters from FastAPI request
            
        Returns:
            FilterParams instance with parsed filters
        """
        # Exclude pagination and sorting parameters
        exclude_params = {"page", "per_page", "limit", "offset", "cursor", "sort", "sort_dir"}
        filter_params = {k: v for k, v in query_params.items() if k not in exclude_params}
        
        return cls(filter_params) 