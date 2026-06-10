from datetime import datetime, date, time
from typing import Any, List, Optional, Union, Set
from enum import Enum
from pydantic import BaseModel, field_validator


############################################
# Enumerations are defined here
############################################

############################################
# Classes are defined here
############################################
class AuthorCreate(BaseModel):
    email: str
    name: str
    publishes: Optional[List[int]] = None  # N:M Relationship (optional)


class BookCreate(BaseModel):
    title: str
    pages: int
    release: date
    locatedIn: int  # N:1 Relationship (mandatory)
    writedBy: List[int]  # N:M Relationship


class LibraryCreate(BaseModel):
    name: str
    address: str
    has: Optional[List[int]] = None  # 1:N Relationship


