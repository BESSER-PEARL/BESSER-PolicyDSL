import enum
from typing import List as List_, Optional as Optional_
from sqlalchemy import (
    create_engine, Column as Column_, ForeignKey as ForeignKey_, Table as Table_, 
    Text as Text_, Boolean as Boolean_, String as String_, Date as Date_, 
    Time as Time_, DateTime as DateTime_, Float as Float_, Integer as Integer_, Enum
)
from sqlalchemy.orm import (
    column_property, DeclarativeBase, Mapped as Mapped_, mapped_column, relationship
)
from datetime import datetime as dt_datetime, time as dt_time, date as dt_date

class Base(DeclarativeBase):
    pass



# Tables definition for many-to-many relationships
book_authors = Table_(
    "book_authors",
    Base.metadata,
    Column_("writedBy", ForeignKey_("author.id"), primary_key=True),
    Column_("publishes", ForeignKey_("book.id"), primary_key=True),
)

# Tables definition
class Author(Base):
    __tablename__ = "author"
    id: Mapped_[int] = mapped_column(primary_key=True)
    name: Mapped_[str] = mapped_column(String_(100))
    email: Mapped_[str] = mapped_column(String_(100))

class Book(Base):
    __tablename__ = "book"
    id: Mapped_[int] = mapped_column(primary_key=True)
    title: Mapped_[str] = mapped_column(String_(100))
    pages: Mapped_[int] = mapped_column(Integer_)
    release: Mapped_[dt_date] = mapped_column(Date_)
    locatedIn_id: Mapped_[int] = mapped_column(ForeignKey_("library.id"))

class Library(Base):
    __tablename__ = "library"
    id: Mapped_[int] = mapped_column(primary_key=True)
    name: Mapped_[str] = mapped_column(String_(100))
    address: Mapped_[str] = mapped_column(String_(100))

class no(Base):
    __tablename__ = "no"
    id: Mapped_[int] = mapped_column(primary_key=True)


#--- Relationships of the author table
Author.publishes: Mapped_[List_["Book"]] = relationship("Book", secondary=book_authors, back_populates="writedBy")

#--- Relationships of the book table
Book.locatedIn: Mapped_["Library"] = relationship("Library", back_populates="has", foreign_keys=[Book.locatedIn_id])
Book.writedBy: Mapped_[List_["Author"]] = relationship("Author", secondary=book_authors, back_populates="publishes")

#--- Relationships of the library table
Library.has: Mapped_[List_["Book"]] = relationship("Book", back_populates="locatedIn", foreign_keys=[Book.locatedIn_id])

# Database connection
DATABASE_URL = "sqlite:///DomainModel.db"  # SQLite connection
engine = create_engine(DATABASE_URL, echo=True)

# Create tables in the database
Base.metadata.create_all(engine, checkfirst=True)