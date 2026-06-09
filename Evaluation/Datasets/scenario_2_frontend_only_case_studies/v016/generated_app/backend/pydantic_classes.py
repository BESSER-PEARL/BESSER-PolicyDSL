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
    name: str
    email: str
    publishes: Optional[List[int]] = None  # N:M Relationship


class BookCreate(BaseModel):
    release: date
    title: str
    pages: int
    writedBy: Optional[List[int]] = None  # N:M Relationship
    locatedIn: int  # N:1 Relationship (mandatory)


class LibraryCreate(BaseModel):
    address: str
    name: str
    has: Optional[List[int]] = None  # 1:N Relationship


