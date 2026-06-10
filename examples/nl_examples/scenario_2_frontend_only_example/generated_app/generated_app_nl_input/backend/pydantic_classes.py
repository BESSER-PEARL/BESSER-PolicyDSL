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
    pages: int
    release: date
    title: str
    locatedIn: int  # N:1 Relationship (mandatory)
    writedBy: Optional[List[int]] = None  # N:M Relationship (optional)


class LibraryCreate(BaseModel):
    address: str
    name: str
    has: Optional[List[int]] = None  # 1:N Relationship


class noCreate(BaseModel):
    pass


