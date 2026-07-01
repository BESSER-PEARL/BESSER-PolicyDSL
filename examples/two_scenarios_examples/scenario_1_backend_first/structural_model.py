####################
# STRUCTURAL MODEL #
####################

from besser.BUML.metamodel.structural import (
    Class, Property, Method, Parameter,
    BinaryAssociation, Generalization, DomainModel,
    Enumeration, EnumerationLiteral, Multiplicity,
    StringType, IntegerType, FloatType, BooleanType,
    TimeType, DateType, DateTimeType, TimeDeltaType,
    AnyType, Constraint, AssociationClass, Metadata, MethodImplementationType
)

# Classes
Library = Class(name="Library")
Book = Class(name="Book")
Author = Class(name="Author")

# Library class attributes and methods
Library_address: Property = Property(name="address", type=StringType)
Library_name: Property = Property(name="name", type=StringType)
Library.attributes={Library_address, Library_name}

# Book class attributes and methods
Book_title: Property = Property(name="title", type=StringType)
Book_pages: Property = Property(name="pages", type=IntegerType)
Book_release: Property = Property(name="release", type=DateType)
Book.attributes={Book_pages, Book_release, Book_title}

# Author class attributes and methods
Author_name: Property = Property(name="name", type=StringType)
Author_email: Property = Property(name="email", type=StringType)
Author.attributes={Author_name, Author_email}

# Relationships
Library_Book: BinaryAssociation = BinaryAssociation(
    name="Library_Book",
    ends={
        Property(name="locatedIn", type=Library, multiplicity=Multiplicity(1, 1)),
        Property(name="has", type=Book, multiplicity=Multiplicity(0, 9999))
    }
)
Book_Author: BinaryAssociation = BinaryAssociation(
    name="Book_Author",
    ends={
        Property(name="publishes", type=Book, multiplicity=Multiplicity(0, 9999)),
        Property(name="writedBy", type=Author, multiplicity=Multiplicity(1, 9999))
    }
)

# Domain Model
domain_model = DomainModel(
    name="Class_Diagram",
    types={Library, Book, Author},
    associations={Library_Book, Book_Author},
    generalizations={},
    metadata=None
)