####################
# STRUCTURAL MODEL #
####################

from besser.BUML.metamodel.structural import (
    Class, Property, Method, Parameter,
    BinaryAssociation, Generalization, DomainModel,
    Enumeration, EnumerationLiteral, Multiplicity,
    StringType, IntegerType, FloatType, BooleanType,
    TimeType, DateType, DateTimeType, TimeDeltaType,
    AnyType, Constraint, AssociationClass, Metadata
)

# Classes
no = Class(name="no")
Library = Class(name="Library")
Book = Class(name="Book")
Author = Class(name="Author")

# Library class attributes and methods
Library_name: Property = Property(name="name", type=StringType)
Library_address: Property = Property(name="address", type=StringType)
Library.attributes = {Library_address, Library_name}

# Book class attributes and methods
Book_title: Property = Property(name="title", type=StringType)
Book_pages: Property = Property(name="pages", type=IntegerType)
Book_release: Property = Property(name="release", type=DateType)
Book.attributes = {Book_title, Book_pages, Book_release}

# Author class attributes and methods
Author_name: Property = Property(name="name", type=StringType)
Author_email: Property = Property(name="email", type=StringType)
Author.attributes = {Author_email, Author_name}

# Relationships
# Library (has) -> Book; Book (locatedIn) -> Library
library_books: BinaryAssociation = BinaryAssociation(
    name="library_books",
    ends={
        Property(name="has", type=Book, multiplicity=Multiplicity(0, 9999)),
        Property(name="locatedIn", type=Library, multiplicity=Multiplicity(1, 1)),
    },
)

# Book (writedBy) <-> Author (publishes)
book_authors: BinaryAssociation = BinaryAssociation(
    name="book_authors",
    ends={
        Property(name="writedBy", type=Author, multiplicity=Multiplicity(0, 9999)),
        Property(name="publishes", type=Book, multiplicity=Multiplicity(0, 9999)),
    },
)

# Domain Model
domain_model = DomainModel(
    name="DomainModel",
    types={no, Library, Book, Author},
    associations={library_books, book_authors},
    generalizations={},
    metadata=None,
)
