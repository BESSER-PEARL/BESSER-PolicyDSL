from besser.BUML.metamodel.structural import *
from besser.BUML.metamodel.gui import *

# Important: this file is imported from exported policy python files using
# `from base_models.scenario_2_frontend_only.gui_model import *`, so we must
# use an absolute import here.
from base_models.scenario_2_frontend_only.structural_model import *


##################################
#      GUI model definition      #
##################################

#ViewComponent definition
viewComponent: ViewComponent=ViewComponent(name="MyComponent", description= "Detailed Information at a Glance")



#####  Elements for Book Screen   #####

# Button6:
bookAddingButton: Button = Button(name="BookAddButton", description="Add a book", label="", buttonType= ButtonType.FloatingActionButton, actionType=ButtonActionType.Add)

# Button for editing a book
bookEditButton: Button = Button(name="BookEditButton", description="Edit a book", label="Edit", buttonType=ButtonType.RaisedButton, actionType=ButtonActionType.Edit)


# Button for deleting a book
bookdeleteButton: Button = Button(name="BookDeleteButton", description="Delete a book", label="Delete", buttonType=ButtonType.RaisedButton, actionType=ButtonActionType.Delete)



# Book DataSource definition
datasource_book: DataSourceElement = DataSourceElement(
    name="BookDataSource",
    dataSourceClass=Book,
    fields=[Book_title, Book_pages],
)


# Book List definition
BookList: DataList = DataList(
    name="BookList",
    description="A diverse group of books",
    list_sources={datasource_book},
)

# Book directory screen definition
BookListScreen: Screen = Screen(name="BookListScreen", description="Explore a collection of books",
                          x_dpi="x_dpi", y_dpi="y_dpi", screen_size="Medium", view_elements={bookAddingButton, BookList, bookEditButton, bookdeleteButton})


#####  Elements for Author Screen   #####

authorAddingButton: Button = Button(
    name="AuthorAddButton",
    description="Add an author",
    label="",
    buttonType=ButtonType.FloatingActionButton,
    actionType=ButtonActionType.Add,
)

authorEditButton: Button = Button(
    name="AuthorEditButton",
    description="Edit an author",
    label="Edit",
    buttonType=ButtonType.RaisedButton,
    actionType=ButtonActionType.Edit,
)

authorDeleteButton: Button = Button(
    name="AuthorDeleteButton",
    description="Delete an author",
    label="Delete",
    buttonType=ButtonType.RaisedButton,
    actionType=ButtonActionType.Delete,
)

datasource_author: DataSourceElement = DataSourceElement(
    name="AuthorDataSource",
    dataSourceClass=Author,
    fields=[Author_name, Author_email],
)

AuthorList: DataList = DataList(
    name="AuthorList",
    description="A diverse group of authors",
    list_sources={datasource_author},
)

AuthorListScreen: Screen = Screen(
    name="AuthorListScreen",
    description="Explore a collection of authors",
    x_dpi="x_dpi",
    y_dpi="y_dpi",
    screen_size="Medium",
    view_elements={authorAddingButton, AuthorList, authorEditButton, authorDeleteButton},
)


#####  Elements for Library Screen   #####

libraryAddingButton: Button = Button(
    name="LibraryAddButton",
    description="Add a library",
    label="",
    buttonType=ButtonType.FloatingActionButton,
    actionType=ButtonActionType.Add,
)

libraryEditButton: Button = Button(
    name="LibraryEditButton",
    description="Edit a library",
    label="Edit",
    buttonType=ButtonType.RaisedButton,
    actionType=ButtonActionType.Edit,
)

libraryDeleteButton: Button = Button(
    name="LibraryDeleteButton",
    description="Delete a library",
    label="Delete",
    buttonType=ButtonType.RaisedButton,
    actionType=ButtonActionType.Delete,
)

datasource_library: DataSourceElement = DataSourceElement(
    name="LibraryDataSource",
    dataSourceClass=Library,
    fields=[Library_name, Library_address],
)

LibraryList: DataList = DataList(
    name="LibraryList",
    description="A diverse group of libraries",
    list_sources={datasource_library},
)

LibraryListScreen: Screen = Screen(
    name="LibraryListScreen",
    description="Explore a collection of libraries",
    x_dpi="x_dpi",
    y_dpi="y_dpi",
    screen_size="Medium",
    view_elements={libraryAddingButton, LibraryList, libraryEditButton, libraryDeleteButton},
)


# Module definition:
MyModule: Module = Module(name="ModuleName", screens={BookListScreen, AuthorListScreen, LibraryListScreen})

# Application definition:
gui_model: GUIModel = GUIModel(name="LibraryManagement", package="com.example.librarymanagement", versionCode="1",
                                 versionName="1.0", description="This is a comprehensive web application for managing a library.",
                                 screenCompatibility=True, modules={MyModule})



print(gui_model.name)





