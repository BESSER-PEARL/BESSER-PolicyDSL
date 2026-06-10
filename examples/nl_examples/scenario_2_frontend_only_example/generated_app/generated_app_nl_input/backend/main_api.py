import uvicorn
import os, json
import time as time_module
import logging
from pathlib import Path
from fastapi import Depends, FastAPI, HTTPException, Request, status, Body, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.exc import SQLAlchemyError, IntegrityError
from pydantic import BaseModel
from extended_examples.nl_examples.scenario_2_frontend_only_example.generated_app.generated_app_llm_input.backend.pydantic_classes import *
from extended_examples.nl_examples.scenario_2_frontend_only_example.generated_app.generated_app_llm_input.backend.sql_alchemy import *

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

############################################
#
#   Initialize the database
#
############################################

def init_db():
    SQLALCHEMY_DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./data/DomainModel.db")
    # Ensure local SQLite directory exists (safe no-op for other DBs)
    os.makedirs("data", exist_ok=True)
    engine = create_engine(
        SQLALCHEMY_DATABASE_URL,
        connect_args={"check_same_thread": False},
        pool_size=10,
        max_overflow=20,
        pool_pre_ping=True,
        echo=False
    )
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    return SessionLocal

app = FastAPI(
    title="DomainModel API",
    description="Auto-generated REST API with full CRUD operations, relationship management, and advanced features",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_tags=[
        {"name": "System", "description": "System health and statistics"},
        {"name": "Author", "description": "Operations for Author entities"},
        {"name": "Author Relationships", "description": "Manage Author relationships"},
        {"name": "Book", "description": "Operations for Book entities"},
        {"name": "Book Relationships", "description": "Manage Book relationships"},
        {"name": "Library", "description": "Operations for Library entities"},
        {"name": "Library Relationships", "description": "Manage Library relationships"},
        {"name": "no", "description": "Operations for no entities"},
    ]
)

# Enable CORS for all origins (for development)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Or restrict to ["http://localhost:3000"]
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

############################################
#
#   Middleware
#
############################################

# Request logging middleware
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log all incoming requests and responses."""
    logger.info(f"Incoming request: {request.method} {request.url.path}")
    response = await call_next(request)
    logger.info(f"Response status: {response.status_code}")
    return response

# Request timing middleware
@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    """Add processing time header to all responses."""
    start_time = time_module.time()
    response = await call_next(request)
    process_time = time_module.time() - start_time
    response.headers["X-Process-Time"] = str(process_time)
    return response

############################################
#
#   Exception Handlers
#
############################################

# Global exception handlers
@app.exception_handler(ValueError)
async def value_error_handler(request: Request, exc: ValueError):
    """Handle ValueError exceptions."""
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={
            "error": "Bad Request",
            "message": str(exc),
            "detail": "Invalid input data provided"
        }
    )


@app.exception_handler(IntegrityError)
async def integrity_error_handler(request: Request, exc: IntegrityError):
    """Handle database integrity errors."""
    logger.error(f"Database integrity error: {exc}")

    # Extract more detailed error information
    error_detail = str(exc.orig) if hasattr(exc, 'orig') else str(exc)

    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "error": "Conflict",
            "message": "Data conflict occurred",
            "detail": error_detail
        }
    )


@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_error_handler(request: Request, exc: SQLAlchemyError):
    """Handle general SQLAlchemy errors."""
    logger.error(f"Database error: {exc}")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "Internal Server Error",
            "message": "Database operation failed",
            "detail": "An internal database error occurred"
        }
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Handle HTTP exceptions with consistent format."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.detail if isinstance(exc.detail, str) else "HTTP Error",
            "message": exc.detail,
            "detail": f"HTTP {exc.status_code} error occurred"
        }
    )

# Initialize database session
SessionLocal = init_db()
# Dependency to get DB session
def get_db():
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        logger.error("Database session rollback due to exception")
        raise
    finally:
        db.close()

############################################
#
#   Global API endpoints
#
############################################

@app.get("/", tags=["System"])
def root():
    """Root endpoint - API information"""
    return {
        "name": "DomainModel API",
        "version": "1.0.0",
        "status": "running"
    }


@app.get("/health", tags=["System"])
def health_check():
    """Health check endpoint for monitoring"""
    from datetime import datetime
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "database": "connected"
    }


@app.get("/statistics", tags=["System"])
def get_statistics(database: Session = Depends(get_db)):
    """Get database statistics for all entities"""
    stats = {}
    stats["author_count"] = database.query(Author).count()
    stats["book_count"] = database.query(Book).count()
    stats["library_count"] = database.query(Library).count()
    stats["no_count"] = database.query(no).count()
    stats["total_entities"] = sum(stats.values())
    return stats


############################################
#
#   BESSER Action Language standard lib
#
############################################


async def BAL_size(sequence:list) -> int:
    return len(sequence)

async def BAL_is_empty(sequence:list) -> bool:
    return len(sequence) == 0

async def BAL_add(sequence:list, elem) -> None:
    sequence.append(elem)

async def BAL_remove(sequence:list, elem) -> None:
    sequence.remove(elem)

async def BAL_contains(sequence:list, elem) -> bool:
    return elem in sequence

async def BAL_filter(sequence:list, predicate) -> list:
    return [elem for elem in sequence if predicate(elem)]

async def BAL_forall(sequence:list, predicate) -> bool:
    for elem in sequence:
        if not predicate(elem):
            return False
    return True

async def BAL_exists(sequence:list, predicate) -> bool:
    for elem in sequence:
        if predicate(elem):
            return True
    return False

async def BAL_one(sequence:list, predicate) -> bool:
    found = False
    for elem in sequence:
        if predicate(elem):
            if found:
                return False
            found = True
    return found

async def BAL_is_unique(sequence:list, mapping) -> bool:
    mapped = [mapping(elem) for elem in sequence]
    return len(set(mapped)) == len(mapped)

async def BAL_map(sequence:list, mapping) -> list:
    return [mapping(elem) for elem in sequence]

async def BAL_reduce(sequence:list, reduce_fn, aggregator) -> any:
    for elem in sequence:
        aggregator = reduce_fn(aggregator, elem)
    return aggregator


############################################
#
#   Policy-aware helpers
#
############################################

class User(BaseModel):
    id: int = 1
    role: str

#agent_extnsion:
class AgentExecutionRequest(BaseModel):
    user_role: str
    agent_id: str
    resource: str
    permission: str
    delegation_approved: bool = True
    autonomous_mode: bool = False


def get_current_user(x_role: str = Header(default="STUDENT")) -> User:
    """Read user role from request header `x-role` (default: STUDENT)."""
    return User(role=x_role.upper())


def _policy_file_path() -> Path:
    return Path(__file__).resolve().parent / "policies.json"

#agent_extnsion:
def _agent_policy_extension_file_path() -> Path:
    return Path(__file__).resolve().parent / "agent_policy_extension.json"


def load_policies() -> dict:
    policy_path = _policy_file_path()
    if not policy_path.exists():
        return {}
    with open(policy_path, "r", encoding="utf-8") as f:
        return json.load(f)

#agent_extnsion:
def load_agent_policy_extension() -> dict:
    extension_path = _agent_policy_extension_file_path()
    if not extension_path.exists():
        return {}
    with open(extension_path, "r", encoding="utf-8") as f:
        return json.load(f)


def _resource_matches(rule_resource, resource: str) -> bool:
    if isinstance(rule_resource, list):
        return resource in rule_resource
    return rule_resource == resource

#agent_extnsion:
def _matching_rules(rules: list, subject: str, resource: str, permission: str) -> list:
    return [
        rule for rule in rules
        if rule.get("subject") == subject
        and _resource_matches(rule.get("resource"), resource)
        and str(rule.get("permission", "")).upper() == permission
    ]


def evaluate_policy(role: str, resource: str, permission: str) -> bool:
    """
    Evaluate ABAC/RBAC rules from policies.json.
    Behavior:
    - If no policy file/rules are present, allow by default for backward compatibility.
    - DENY rules override ALLOW rules.
    """
    data = load_policies()
    rules = data.get("rules", [])

    if not rules:
        return True

    role_key = f"role_{role.lower()}"
    permission_key = permission.upper()


    #agent_extnsion:
    relevant_rules = _matching_rules(rules, role_key, resource, permission_key)

    if not relevant_rules:
        return False

    if any(str(r.get("effect", "")).upper() == "DENY" for r in relevant_rules):
        return False

    return any(str(r.get("effect", "")).upper() == "ALLOW" for r in relevant_rules)


def require_policy(current_user: User, resource: str, permission: str) -> None:
    if not evaluate_policy(current_user.role, resource, permission):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Policy denied: role={current_user.role}, resource={resource}, permission={permission}"
        )

#agent_extnsion:
def evaluate_agent_authorization(
    user_role: str,
    agent_id: str,
    resource: str,
    permission: str,
    delegation_approved: bool = True,
    autonomous_mode: bool = False,
) -> dict:
    """Compose user, agent, and delegation policies for delegated execution."""
    document = load_agent_policy_extension()
    if not document:
        return {
            "allowed": False,
            "reason": "agent_extension_missing",
        }

    permission_key = permission.upper()
    user_subject = f"role_{user_role.lower()}"

    user_rules = _matching_rules(document.get("user_policy", {}).get("rules", []), user_subject, resource, permission_key)
    if not user_rules:
        return {"allowed": False, "reason": "user_policy_missing"}
    if any(str(rule.get("effect", "")).upper() == "DENY" for rule in user_rules):
        return {"allowed": False, "reason": "user_policy_denied"}
    if not any(str(rule.get("effect", "")).upper() == "ALLOW" for rule in user_rules):
        return {"allowed": False, "reason": "user_policy_not_allowed"}

    agent_rules = _matching_rules(document.get("agent_policy", {}).get("rules", []), agent_id, resource, permission_key)
    if not agent_rules:
        return {"allowed": False, "reason": "agent_policy_missing"}
    if any(str(rule.get("effect", "")).upper() == "DENY" for rule in agent_rules):
        return {"allowed": False, "reason": "agent_policy_denied"}
    if not any(str(rule.get("effect", "")).upper() == "ALLOW" for rule in agent_rules):
        return {"allowed": False, "reason": "agent_policy_not_allowed"}

    delegation_rules = [
        rule for rule in document.get("delegation_rules", [])
        if rule.get("delegator") == user_subject
        and rule.get("agent") == agent_id
        and _resource_matches(rule.get("resource"), resource)
        and str(rule.get("permission", "")).upper() == permission_key
    ]
    if not delegation_rules:
        return {"allowed": False, "reason": "delegation_missing"}

    for rule in delegation_rules:
        constraints = rule.get("constraints", {})
        if constraints.get("delegation_approved", True) and not delegation_approved:
            continue
        if autonomous_mode and not constraints.get("allow_autonomous_mode", True):
            continue
        if constraints.get("requires_human_confirmation", False) and autonomous_mode:
            continue
        return {
            "allowed": True,
            "reason": "allowed",
            "matched_delegation_rule": rule.get("id"),
        }

    return {"allowed": False, "reason": "delegation_constraints_failed"}


@app.get("/policies/", tags=["System"])
def get_policies():
    """Return active policies in a normalized shape for UI/API clients."""
    data = load_policies()
    if not data:
        return {
            "policy_id": None,
            "policy_name": None,
            "rules": [],
            "message": "No policies.json file found"
        }

    rules = []
    for rule in data.get("rules", []):
        base = {
            "rule_id": rule.get("id"),
            "rule_name": rule.get("name"),
            "effect": rule.get("effect"),
            "subject_role": rule.get("subject"),
            "permission": rule.get("permission")
        }

        if isinstance(rule.get("resource"), list):
            base["resource"] = rule.get("resource")
        else:
            base["resource_name"] = rule.get("resource")

        rules.append(base)

    policies = data.get("policies", [])
    first_policy = policies[0] if policies else {}
    return {
        "policy_id": first_policy.get("id"),
        "policy_name": first_policy.get("name"),
        "rules": rules
    }

#agent_extnsion:
@app.get("/agent-policies/", tags=["System"])
def get_agent_policies():
    """Return the optional AI-agent-aware extension artifact."""
    data = load_agent_policy_extension()
    if not data:
        return {
            "extension_id": None,
            "extension_name": None,
            "agents": [],
            "delegation_rules": [],
            "message": "No agent_policy_extension.json file found"
        }
    return data


@app.post("/agent-policies/evaluate/", tags=["System"])
def evaluate_agent_policies(payload: AgentExecutionRequest):
    """Evaluate delegated AI-agent execution against user, agent, and delegation policies."""
    decision = evaluate_agent_authorization(
        user_role=payload.user_role,
        agent_id=payload.agent_id,
        resource=payload.resource,
        permission=payload.permission,
        delegation_approved=payload.delegation_approved,
        autonomous_mode=payload.autonomous_mode,
    )
    return {
        "user_role": payload.user_role,
        "agent_id": payload.agent_id,
        "resource": payload.resource,
        "permission": payload.permission,
        **decision,
    }


############################################
#
#   Author functions
#
############################################

@app.get("/author/", response_model=None, tags=["Author"])
def get_all_author(detailed: bool = False, database: Session = Depends(get_db)) -> list:
    from sqlalchemy.orm import joinedload

    # Use detailed=true to get entities with eagerly loaded relationships (for tables with lookup columns)
    if detailed:
        # Eagerly load all relationships to avoid N+1 queries
        query = database.query(Author)
        author_list = query.all()

        # Serialize with relationships included
        result = []
        for author_item in author_list:
            item_dict = author_item.__dict__.copy()
            item_dict.pop('_sa_instance_state', None)

            # Add many-to-one relationships (foreign keys for lookup columns)

            # Add many-to-many and one-to-many relationship objects (full details)
            book_list = database.query(Book).join(book_authors, Book.id == book_authors.c.publishes).filter(book_authors.c.writedBy == author_item.id).all()
            item_dict['publishes'] = []
            for book_obj in book_list:
                book_dict = book_obj.__dict__.copy()
                book_dict.pop('_sa_instance_state', None)
                item_dict['publishes'].append(book_dict)

            result.append(item_dict)
        return result
    else:
        # Default: return flat entities (faster for charts/widgets without lookup columns)
        return database.query(Author).all()


@app.get("/author/count/", response_model=None, tags=["Author"])
def get_count_author(database: Session = Depends(get_db)) -> dict:
    """Get the total count of Author entities"""
    count = database.query(Author).count()
    return {"count": count}


@app.get("/author/paginated/", response_model=None, tags=["Author"])
def get_paginated_author(skip: int = 0, limit: int = 100, detailed: bool = False, database: Session = Depends(get_db)) -> dict:
    """Get paginated list of Author entities"""
    total = database.query(Author).count()
    author_list = database.query(Author).offset(skip).limit(limit).all()
    # By default, return flat entities (for charts/widgets)
    # Use detailed=true to get entities with relationships
    if not detailed:
        return {
            "total": total,
            "skip": skip,
            "limit": limit,
            "data": author_list
        }

    result = []
    for author_item in author_list:
        book_ids = database.query(book_authors.c.publishes).filter(book_authors.c.writedBy == author_item.id).all()
        item_data = {
            "author": author_item,
            "book_ids": [x[0] for x in book_ids],
        }
        result.append(item_data)
    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "data": result
    }


@app.get("/author/search/", response_model=None, tags=["Author"])
def search_author(
    database: Session = Depends(get_db)
) -> list:
    """Search Author entities by attributes"""
    query = database.query(Author)


    results = query.all()
    return results


@app.get("/author/{author_id}/", response_model=None, tags=["Author"])
async def get_author(author_id: int, database: Session = Depends(get_db)) -> Author:
    db_author = database.query(Author).filter(Author.id == author_id).first()
    if db_author is None:
        raise HTTPException(status_code=404, detail="Author not found")

    book_ids = database.query(book_authors.c.publishes).filter(book_authors.c.writedBy == db_author.id).all()
    response_data = {
        "author": db_author,
        "book_ids": [x[0] for x in book_ids],
}
    return response_data



@app.post("/author/", response_model=None, tags=["Author"])
async def create_author(
    author_data: AuthorCreate,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Author:

    require_policy(current_user, "author_create_action", "CREATE")

    if author_data.publishes:
        for id in author_data.publishes:
            # Entity already validated before creation
            db_book = database.query(Book).filter(Book.id == id).first()
            if not db_book:
                raise HTTPException(status_code=404, detail=f"Book with ID {id} not found")

    db_author = Author(
        email=author_data.email,        name=author_data.name        )

    database.add(db_author)
    database.commit()
    database.refresh(db_author)


    if author_data.publishes:
        for id in author_data.publishes:
            # Entity already validated before creation
            db_book = database.query(Book).filter(Book.id == id).first()
            # Create the association
            association = book_authors.insert().values(writedBy=db_author.id, publishes=db_book.id)
            database.execute(association)
            database.commit()


    book_ids = database.query(book_authors.c.publishes).filter(book_authors.c.writedBy == db_author.id).all()
    response_data = {
        "author": db_author,
        "book_ids": [x[0] for x in book_ids],
    }
    return response_data


@app.post("/author/bulk/", response_model=None, tags=["Author"])
async def bulk_create_author(items: list[AuthorCreate], database: Session = Depends(get_db)) -> dict:
    """Create multiple Author entities at once"""
    created_items = []
    errors = []

    for idx, item_data in enumerate(items):
        try:
            # Basic validation for each item

            db_author = Author(
                email=item_data.email,                name=item_data.name            )
            database.add(db_author)
            database.flush()  # Get ID without committing
            created_items.append(db_author.id)
        except Exception as e:
            errors.append({"index": idx, "error": str(e)})

    if errors:
        database.rollback()
        raise HTTPException(status_code=400, detail={"message": "Bulk creation failed", "errors": errors})

    database.commit()
    return {
        "created_count": len(created_items),
        "created_ids": created_items,
        "message": f"Successfully created {len(created_items)} Author entities"
    }


@app.delete("/author/bulk/", response_model=None, tags=["Author"])
async def bulk_delete_author(ids: list[int], database: Session = Depends(get_db)) -> dict:
    """Delete multiple Author entities at once"""
    deleted_count = 0
    not_found = []

    for item_id in ids:
        db_author = database.query(Author).filter(Author.id == item_id).first()
        if db_author:
            database.delete(db_author)
            deleted_count += 1
        else:
            not_found.append(item_id)

    database.commit()

    return {
        "deleted_count": deleted_count,
        "not_found": not_found,
        "message": f"Successfully deleted {deleted_count} Author entities"
    }

@app.put("/author/{author_id}/", response_model=None, tags=["Author"])
async def update_author(
    author_id: int,
    author_data: AuthorCreate,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Author:
    require_policy(current_user, "author_edit_action", "EDIT")
    db_author = database.query(Author).filter(Author.id == author_id).first()
    if db_author is None:
        raise HTTPException(status_code=404, detail="Author not found")

    setattr(db_author, 'email', author_data.email)
    setattr(db_author, 'name', author_data.name)
    existing_book_ids = [assoc.publishes for assoc in database.execute(
        book_authors.select().where(book_authors.c.writedBy == db_author.id))]

    books_to_remove = set(existing_book_ids) - set(author_data.publishes)
    for book_id in books_to_remove:
        association = book_authors.delete().where(
            (book_authors.c.writedBy == db_author.id) & (book_authors.c.publishes == book_id))
        database.execute(association)

    new_book_ids = set(author_data.publishes) - set(existing_book_ids)
    for book_id in new_book_ids:
        db_book = database.query(Book).filter(Book.id == book_id).first()
        if db_book is None:
            raise HTTPException(status_code=404, detail=f"Book with ID {book_id} not found")
        association = book_authors.insert().values(publishes=db_book.id, writedBy=db_author.id)
        database.execute(association)
    database.commit()
    database.refresh(db_author)

    book_ids = database.query(book_authors.c.publishes).filter(book_authors.c.writedBy == db_author.id).all()
    response_data = {
        "author": db_author,
        "book_ids": [x[0] for x in book_ids],
    }
    return response_data


@app.delete("/author/{author_id}/", response_model=None, tags=["Author"])
async def delete_author(
    author_id: int,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    require_policy(current_user, "author_delete_action", "DELETE")
    db_author = database.query(Author).filter(Author.id == author_id).first()
    if db_author is None:
        raise HTTPException(status_code=404, detail="Author not found")
    database.delete(db_author)
    database.commit()
    return db_author

@app.post("/author/{author_id}/publishes/{book_id}/", response_model=None, tags=["Author Relationships"])
async def add_publishes_to_author(author_id: int, book_id: int, database: Session = Depends(get_db)):
    """Add a Book to this Author's publishes relationship"""
    db_author = database.query(Author).filter(Author.id == author_id).first()
    if db_author is None:
        raise HTTPException(status_code=404, detail="Author not found")

    db_book = database.query(Book).filter(Book.id == book_id).first()
    if db_book is None:
        raise HTTPException(status_code=404, detail="Book not found")

    # Check if relationship already exists
    existing = database.query(book_authors).filter(
        (book_authors.c.writedBy == author_id) &
        (book_authors.c.publishes == book_id)
    ).first()

    if existing:
        raise HTTPException(status_code=400, detail="Relationship already exists")

    # Create the association
    association = book_authors.insert().values(writedBy=author_id, publishes=book_id)
    database.execute(association)
    database.commit()

    return {"message": "Book added to publishes successfully"}


@app.delete("/author/{author_id}/publishes/{book_id}/", response_model=None, tags=["Author Relationships"])
async def remove_publishes_from_author(author_id: int, book_id: int, database: Session = Depends(get_db)):
    """Remove a Book from this Author's publishes relationship"""
    db_author = database.query(Author).filter(Author.id == author_id).first()
    if db_author is None:
        raise HTTPException(status_code=404, detail="Author not found")

    # Check if relationship exists
    existing = database.query(book_authors).filter(
        (book_authors.c.writedBy == author_id) &
        (book_authors.c.publishes == book_id)
    ).first()

    if not existing:
        raise HTTPException(status_code=404, detail="Relationship not found")

    # Delete the association
    association = book_authors.delete().where(
        (book_authors.c.writedBy == author_id) &
        (book_authors.c.publishes == book_id)
    )
    database.execute(association)
    database.commit()

    return {"message": "Book removed from publishes successfully"}


@app.get("/author/{author_id}/publishes/", response_model=None, tags=["Author Relationships"])
async def get_publishes_of_author(author_id: int, database: Session = Depends(get_db)):
    """Get all Book entities related to this Author through publishes"""
    db_author = database.query(Author).filter(Author.id == author_id).first()
    if db_author is None:
        raise HTTPException(status_code=404, detail="Author not found")

    book_ids = database.query(book_authors.c.publishes).filter(book_authors.c.writedBy == author_id).all()
    book_list = database.query(Book).filter(Book.id.in_([id[0] for id in book_ids])).all()

    return {
        "author_id": author_id,
        "publishes_count": len(book_list),
        "publishes": book_list
    }






############################################
#
#   Book functions
#
############################################

@app.get("/book/", response_model=None, tags=["Book"])
def get_all_book(detailed: bool = False, database: Session = Depends(get_db)) -> list:
    from sqlalchemy.orm import joinedload

    # Use detailed=true to get entities with eagerly loaded relationships (for tables with lookup columns)
    if detailed:
        # Eagerly load all relationships to avoid N+1 queries
        query = database.query(Book)
        query = query.options(joinedload(Book.locatedIn))
        book_list = query.all()

        # Serialize with relationships included
        result = []
        for book_item in book_list:
            item_dict = book_item.__dict__.copy()
            item_dict.pop('_sa_instance_state', None)

            # Add many-to-one relationships (foreign keys for lookup columns)
            if book_item.locatedIn:
                related_obj = book_item.locatedIn
                related_dict = related_obj.__dict__.copy()
                related_dict.pop('_sa_instance_state', None)
                item_dict['locatedIn'] = related_dict
            else:
                item_dict['locatedIn'] = None

            # Add many-to-many and one-to-many relationship objects (full details)
            author_list = database.query(Author).join(book_authors, Author.id == book_authors.c.writedBy).filter(book_authors.c.publishes == book_item.id).all()
            item_dict['writedBy'] = []
            for author_obj in author_list:
                author_dict = author_obj.__dict__.copy()
                author_dict.pop('_sa_instance_state', None)
                item_dict['writedBy'].append(author_dict)

            result.append(item_dict)
        return result
    else:
        # Default: return flat entities (faster for charts/widgets without lookup columns)
        return database.query(Book).all()


@app.get("/book/count/", response_model=None, tags=["Book"])
def get_count_book(database: Session = Depends(get_db)) -> dict:
    """Get the total count of Book entities"""
    count = database.query(Book).count()
    return {"count": count}


@app.get("/book/paginated/", response_model=None, tags=["Book"])
def get_paginated_book(skip: int = 0, limit: int = 100, detailed: bool = False, database: Session = Depends(get_db)) -> dict:
    """Get paginated list of Book entities"""
    total = database.query(Book).count()
    book_list = database.query(Book).offset(skip).limit(limit).all()
    # By default, return flat entities (for charts/widgets)
    # Use detailed=true to get entities with relationships
    if not detailed:
        return {
            "total": total,
            "skip": skip,
            "limit": limit,
            "data": book_list
        }

    result = []
    for book_item in book_list:
        author_ids = database.query(book_authors.c.writedBy).filter(book_authors.c.publishes == book_item.id).all()
        item_data = {
            "book": book_item,
            "author_ids": [x[0] for x in author_ids],
        }
        result.append(item_data)
    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "data": result
    }


@app.get("/book/search/", response_model=None, tags=["Book"])
def search_book(
    database: Session = Depends(get_db)
) -> list:
    """Search Book entities by attributes"""
    query = database.query(Book)


    results = query.all()
    return results


@app.get("/book/{book_id}/", response_model=None, tags=["Book"])
async def get_book(book_id: int, database: Session = Depends(get_db)) -> Book:
    db_book = database.query(Book).filter(Book.id == book_id).first()
    if db_book is None:
        raise HTTPException(status_code=404, detail="Book not found")

    author_ids = database.query(book_authors.c.writedBy).filter(book_authors.c.publishes == db_book.id).all()
    response_data = {
        "book": db_book,
        "author_ids": [x[0] for x in author_ids],
}
    return response_data



@app.post("/book/", response_model=None, tags=["Book"])
async def create_book(
    book_data: BookCreate,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Book:

    require_policy(current_user, "book_create_action", "CREATE")

    if book_data.locatedIn is not None:
        db_locatedIn = database.query(Library).filter(Library.id == book_data.locatedIn).first()
        if not db_locatedIn:
            raise HTTPException(status_code=400, detail="Library not found")
    else:
        raise HTTPException(status_code=400, detail="Library ID is required")
    if book_data.writedBy:
        for id in book_data.writedBy:
            # Entity already validated before creation
            db_author = database.query(Author).filter(Author.id == id).first()
            if not db_author:
                raise HTTPException(status_code=404, detail=f"Author with ID {id} not found")

    db_book = Book(
        pages=book_data.pages,        release=book_data.release,        title=book_data.title,        locatedIn_id=book_data.locatedIn        )

    database.add(db_book)
    database.commit()
    database.refresh(db_book)


    if book_data.writedBy:
        for id in book_data.writedBy:
            # Entity already validated before creation
            db_author = database.query(Author).filter(Author.id == id).first()
            # Create the association
            association = book_authors.insert().values(publishes=db_book.id, writedBy=db_author.id)
            database.execute(association)
            database.commit()


    author_ids = database.query(book_authors.c.writedBy).filter(book_authors.c.publishes == db_book.id).all()
    response_data = {
        "book": db_book,
        "author_ids": [x[0] for x in author_ids],
    }
    return response_data


@app.post("/book/bulk/", response_model=None, tags=["Book"])
async def bulk_create_book(items: list[BookCreate], database: Session = Depends(get_db)) -> dict:
    """Create multiple Book entities at once"""
    created_items = []
    errors = []

    for idx, item_data in enumerate(items):
        try:
            # Basic validation for each item
            if not item_data.locatedIn:
                raise ValueError("Library ID is required")

            db_book = Book(
                pages=item_data.pages,                release=item_data.release,                title=item_data.title,                locatedIn_id=item_data.locatedIn            )
            database.add(db_book)
            database.flush()  # Get ID without committing
            created_items.append(db_book.id)
        except Exception as e:
            errors.append({"index": idx, "error": str(e)})

    if errors:
        database.rollback()
        raise HTTPException(status_code=400, detail={"message": "Bulk creation failed", "errors": errors})

    database.commit()
    return {
        "created_count": len(created_items),
        "created_ids": created_items,
        "message": f"Successfully created {len(created_items)} Book entities"
    }


@app.delete("/book/bulk/", response_model=None, tags=["Book"])
async def bulk_delete_book(ids: list[int], database: Session = Depends(get_db)) -> dict:
    """Delete multiple Book entities at once"""
    deleted_count = 0
    not_found = []

    for item_id in ids:
        db_book = database.query(Book).filter(Book.id == item_id).first()
        if db_book:
            database.delete(db_book)
            deleted_count += 1
        else:
            not_found.append(item_id)

    database.commit()

    return {
        "deleted_count": deleted_count,
        "not_found": not_found,
        "message": f"Successfully deleted {deleted_count} Book entities"
    }

@app.put("/book/{book_id}/", response_model=None, tags=["Book"])
async def update_book(
    book_id: int,
    book_data: BookCreate,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Book:
    require_policy(current_user, "book_edit_action", "EDIT")
    db_book = database.query(Book).filter(Book.id == book_id).first()
    if db_book is None:
        raise HTTPException(status_code=404, detail="Book not found")

    setattr(db_book, 'pages', book_data.pages)
    setattr(db_book, 'release', book_data.release)
    setattr(db_book, 'title', book_data.title)
    if book_data.locatedIn is not None:
        db_locatedIn = database.query(Library).filter(Library.id == book_data.locatedIn).first()
        if not db_locatedIn:
            raise HTTPException(status_code=400, detail="Library not found")
        setattr(db_book, 'locatedIn_id', book_data.locatedIn)
    existing_author_ids = [assoc.writedBy for assoc in database.execute(
        book_authors.select().where(book_authors.c.publishes == db_book.id))]

    authors_to_remove = set(existing_author_ids) - set(book_data.writedBy)
    for author_id in authors_to_remove:
        association = book_authors.delete().where(
            (book_authors.c.publishes == db_book.id) & (book_authors.c.writedBy == author_id))
        database.execute(association)

    new_author_ids = set(book_data.writedBy) - set(existing_author_ids)
    for author_id in new_author_ids:
        db_author = database.query(Author).filter(Author.id == author_id).first()
        if db_author is None:
            raise HTTPException(status_code=404, detail=f"Author with ID {author_id} not found")
        association = book_authors.insert().values(writedBy=db_author.id, publishes=db_book.id)
        database.execute(association)
    database.commit()
    database.refresh(db_book)

    author_ids = database.query(book_authors.c.writedBy).filter(book_authors.c.publishes == db_book.id).all()
    response_data = {
        "book": db_book,
        "author_ids": [x[0] for x in author_ids],
    }
    return response_data


@app.delete("/book/{book_id}/", response_model=None, tags=["Book"])
async def delete_book(
    book_id: int,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    require_policy(current_user, "book_delete_action", "DELETE")
    db_book = database.query(Book).filter(Book.id == book_id).first()
    if db_book is None:
        raise HTTPException(status_code=404, detail="Book not found")
    database.delete(db_book)
    database.commit()
    return db_book

@app.post("/book/{book_id}/writedBy/{author_id}/", response_model=None, tags=["Book Relationships"])
async def add_writedBy_to_book(book_id: int, author_id: int, database: Session = Depends(get_db)):
    """Add a Author to this Book's writedBy relationship"""
    db_book = database.query(Book).filter(Book.id == book_id).first()
    if db_book is None:
        raise HTTPException(status_code=404, detail="Book not found")

    db_author = database.query(Author).filter(Author.id == author_id).first()
    if db_author is None:
        raise HTTPException(status_code=404, detail="Author not found")

    # Check if relationship already exists
    existing = database.query(book_authors).filter(
        (book_authors.c.publishes == book_id) &
        (book_authors.c.writedBy == author_id)
    ).first()

    if existing:
        raise HTTPException(status_code=400, detail="Relationship already exists")

    # Create the association
    association = book_authors.insert().values(publishes=book_id, writedBy=author_id)
    database.execute(association)
    database.commit()

    return {"message": "Author added to writedBy successfully"}


@app.delete("/book/{book_id}/writedBy/{author_id}/", response_model=None, tags=["Book Relationships"])
async def remove_writedBy_from_book(book_id: int, author_id: int, database: Session = Depends(get_db)):
    """Remove a Author from this Book's writedBy relationship"""
    db_book = database.query(Book).filter(Book.id == book_id).first()
    if db_book is None:
        raise HTTPException(status_code=404, detail="Book not found")

    # Check if relationship exists
    existing = database.query(book_authors).filter(
        (book_authors.c.publishes == book_id) &
        (book_authors.c.writedBy == author_id)
    ).first()

    if not existing:
        raise HTTPException(status_code=404, detail="Relationship not found")

    # Delete the association
    association = book_authors.delete().where(
        (book_authors.c.publishes == book_id) &
        (book_authors.c.writedBy == author_id)
    )
    database.execute(association)
    database.commit()

    return {"message": "Author removed from writedBy successfully"}


@app.get("/book/{book_id}/writedBy/", response_model=None, tags=["Book Relationships"])
async def get_writedBy_of_book(book_id: int, database: Session = Depends(get_db)):
    """Get all Author entities related to this Book through writedBy"""
    db_book = database.query(Book).filter(Book.id == book_id).first()
    if db_book is None:
        raise HTTPException(status_code=404, detail="Book not found")

    author_ids = database.query(book_authors.c.writedBy).filter(book_authors.c.publishes == book_id).all()
    author_list = database.query(Author).filter(Author.id.in_([id[0] for id in author_ids])).all()

    return {
        "book_id": book_id,
        "writedBy_count": len(author_list),
        "writedBy": author_list
    }






############################################
#
#   Library functions
#
############################################

@app.get("/library/", response_model=None, tags=["Library"])
def get_all_library(detailed: bool = False, database: Session = Depends(get_db)) -> list:
    from sqlalchemy.orm import joinedload

    # Use detailed=true to get entities with eagerly loaded relationships (for tables with lookup columns)
    if detailed:
        # Eagerly load all relationships to avoid N+1 queries
        query = database.query(Library)
        library_list = query.all()

        # Serialize with relationships included
        result = []
        for library_item in library_list:
            item_dict = library_item.__dict__.copy()
            item_dict.pop('_sa_instance_state', None)

            # Add many-to-one relationships (foreign keys for lookup columns)

            # Add many-to-many and one-to-many relationship objects (full details)
            book_list = database.query(Book).filter(Book.locatedIn_id == library_item.id).all()
            item_dict['has'] = []
            for book_obj in book_list:
                book_dict = book_obj.__dict__.copy()
                book_dict.pop('_sa_instance_state', None)
                item_dict['has'].append(book_dict)

            result.append(item_dict)
        return result
    else:
        # Default: return flat entities (faster for charts/widgets without lookup columns)
        return database.query(Library).all()


@app.get("/library/count/", response_model=None, tags=["Library"])
def get_count_library(database: Session = Depends(get_db)) -> dict:
    """Get the total count of Library entities"""
    count = database.query(Library).count()
    return {"count": count}


@app.get("/library/paginated/", response_model=None, tags=["Library"])
def get_paginated_library(skip: int = 0, limit: int = 100, detailed: bool = False, database: Session = Depends(get_db)) -> dict:
    """Get paginated list of Library entities"""
    total = database.query(Library).count()
    library_list = database.query(Library).offset(skip).limit(limit).all()
    # By default, return flat entities (for charts/widgets)
    # Use detailed=true to get entities with relationships
    if not detailed:
        return {
            "total": total,
            "skip": skip,
            "limit": limit,
            "data": library_list
        }

    result = []
    for library_item in library_list:
        has_ids = database.query(Book.id).filter(Book.locatedIn_id == library_item.id).all()
        item_data = {
            "library": library_item,
            "has_ids": [x[0] for x in has_ids]        }
        result.append(item_data)
    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "data": result
    }


@app.get("/library/search/", response_model=None, tags=["Library"])
def search_library(
    database: Session = Depends(get_db)
) -> list:
    """Search Library entities by attributes"""
    query = database.query(Library)


    results = query.all()
    return results


@app.get("/library/{library_id}/", response_model=None, tags=["Library"])
async def get_library(library_id: int, database: Session = Depends(get_db)) -> Library:
    db_library = database.query(Library).filter(Library.id == library_id).first()
    if db_library is None:
        raise HTTPException(status_code=404, detail="Library not found")

    has_ids = database.query(Book.id).filter(Book.locatedIn_id == db_library.id).all()
    response_data = {
        "library": db_library,
        "has_ids": [x[0] for x in has_ids]}
    return response_data



@app.post("/library/", response_model=None, tags=["Library"])
async def create_library(
    library_data: LibraryCreate,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Library:

    require_policy(current_user, "library_create_action", "CREATE")


    db_library = Library(
        address=library_data.address,        name=library_data.name        )

    database.add(db_library)
    database.commit()
    database.refresh(db_library)

    if library_data.has:
        # Validate that all Book IDs exist
        for book_id in library_data.has:
            db_book = database.query(Book).filter(Book.id == book_id).first()
            if not db_book:
                raise HTTPException(status_code=400, detail=f"Book with id {book_id} not found")

        # Update the related entities with the new foreign key
        database.query(Book).filter(Book.id.in_(library_data.has)).update(
            {Book.locatedIn_id: db_library.id}, synchronize_session=False
        )
        database.commit()



    has_ids = database.query(Book.id).filter(Book.locatedIn_id == db_library.id).all()
    response_data = {
        "library": db_library,
        "has_ids": [x[0] for x in has_ids]    }
    return response_data


@app.post("/library/bulk/", response_model=None, tags=["Library"])
async def bulk_create_library(items: list[LibraryCreate], database: Session = Depends(get_db)) -> dict:
    """Create multiple Library entities at once"""
    created_items = []
    errors = []

    for idx, item_data in enumerate(items):
        try:
            # Basic validation for each item

            db_library = Library(
                address=item_data.address,                name=item_data.name            )
            database.add(db_library)
            database.flush()  # Get ID without committing
            created_items.append(db_library.id)
        except Exception as e:
            errors.append({"index": idx, "error": str(e)})

    if errors:
        database.rollback()
        raise HTTPException(status_code=400, detail={"message": "Bulk creation failed", "errors": errors})

    database.commit()
    return {
        "created_count": len(created_items),
        "created_ids": created_items,
        "message": f"Successfully created {len(created_items)} Library entities"
    }


@app.delete("/library/bulk/", response_model=None, tags=["Library"])
async def bulk_delete_library(ids: list[int], database: Session = Depends(get_db)) -> dict:
    """Delete multiple Library entities at once"""
    deleted_count = 0
    not_found = []

    for item_id in ids:
        db_library = database.query(Library).filter(Library.id == item_id).first()
        if db_library:
            database.delete(db_library)
            deleted_count += 1
        else:
            not_found.append(item_id)

    database.commit()

    return {
        "deleted_count": deleted_count,
        "not_found": not_found,
        "message": f"Successfully deleted {deleted_count} Library entities"
    }

@app.put("/library/{library_id}/", response_model=None, tags=["Library"])
async def update_library(
    library_id: int,
    library_data: LibraryCreate,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Library:
    require_policy(current_user, "library_edit_action", "EDIT")
    db_library = database.query(Library).filter(Library.id == library_id).first()
    if db_library is None:
        raise HTTPException(status_code=404, detail="Library not found")

    setattr(db_library, 'address', library_data.address)
    setattr(db_library, 'name', library_data.name)
    if library_data.has is not None:
        # Clear all existing relationships (set foreign key to NULL)
        database.query(Book).filter(Book.locatedIn_id == db_library.id).update(
            {Book.locatedIn_id: None}, synchronize_session=False
        )

        # Set new relationships if list is not empty
        if library_data.has:
            # Validate that all IDs exist
            for book_id in library_data.has:
                db_book = database.query(Book).filter(Book.id == book_id).first()
                if not db_book:
                    raise HTTPException(status_code=400, detail=f"Book with id {book_id} not found")

            # Update the related entities with the new foreign key
            database.query(Book).filter(Book.id.in_(library_data.has)).update(
                {Book.locatedIn_id: db_library.id}, synchronize_session=False
            )
    database.commit()
    database.refresh(db_library)

    has_ids = database.query(Book.id).filter(Book.locatedIn_id == db_library.id).all()
    response_data = {
        "library": db_library,
        "has_ids": [x[0] for x in has_ids]    }
    return response_data


@app.delete("/library/{library_id}/", response_model=None, tags=["Library"])
async def delete_library(
    library_id: int,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    require_policy(current_user, "library_delete_action", "DELETE")
    db_library = database.query(Library).filter(Library.id == library_id).first()
    if db_library is None:
        raise HTTPException(status_code=404, detail="Library not found")
    database.delete(db_library)
    database.commit()
    return db_library


@app.get("/library/{library_id}/has/", response_model=None, tags=["Library Relationships"])
async def get_has_of_library(library_id: int, database: Session = Depends(get_db)):
    """Get all Book entities related to this Library through has"""
    db_library = database.query(Library).filter(Library.id == library_id).first()
    if db_library is None:
        raise HTTPException(status_code=404, detail="Library not found")

    has_list = database.query(Book).filter(Book.locatedIn_id == library_id).all()

    return {
        "library_id": library_id,
        "has_count": len(has_list),
        "has": has_list
    }





############################################
#
#   no functions
#
############################################

@app.get("/no/", response_model=None, tags=["no"])
def get_all_no(detailed: bool = False, database: Session = Depends(get_db)) -> list:
    from sqlalchemy.orm import joinedload

    return database.query(no).all()


@app.get("/no/count/", response_model=None, tags=["no"])
def get_count_no(database: Session = Depends(get_db)) -> dict:
    """Get the total count of no entities"""
    count = database.query(no).count()
    return {"count": count}


@app.get("/no/paginated/", response_model=None, tags=["no"])
def get_paginated_no(skip: int = 0, limit: int = 100, detailed: bool = False, database: Session = Depends(get_db)) -> dict:
    """Get paginated list of no entities"""
    total = database.query(no).count()
    no_list = database.query(no).offset(skip).limit(limit).all()
    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "data": no_list
    }


@app.get("/no/search/", response_model=None, tags=["no"])
def search_no(
    database: Session = Depends(get_db)
) -> list:
    """Search no entities by attributes"""
    query = database.query(no)


    results = query.all()
    return results


@app.get("/no/{no_id}/", response_model=None, tags=["no"])
async def get_no(no_id: int, database: Session = Depends(get_db)) -> no:
    db_no = database.query(no).filter(no.id == no_id).first()
    if db_no is None:
        raise HTTPException(status_code=404, detail="no not found")

    response_data = {
        "no": db_no,
}
    return response_data



@app.post("/no/", response_model=None, tags=["no"])
async def create_no(
    no_data: noCreate,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> no:

    require_policy(current_user, "no_create_action", "CREATE")


    db_no = no(
        )

    database.add(db_no)
    database.commit()
    database.refresh(db_no)




    return db_no


@app.post("/no/bulk/", response_model=None, tags=["no"])
async def bulk_create_no(items: list[noCreate], database: Session = Depends(get_db)) -> dict:
    """Create multiple no entities at once"""
    created_items = []
    errors = []

    for idx, item_data in enumerate(items):
        try:
            # Basic validation for each item

            db_no = no(
            )
            database.add(db_no)
            database.flush()  # Get ID without committing
            created_items.append(db_no.id)
        except Exception as e:
            errors.append({"index": idx, "error": str(e)})

    if errors:
        database.rollback()
        raise HTTPException(status_code=400, detail={"message": "Bulk creation failed", "errors": errors})

    database.commit()
    return {
        "created_count": len(created_items),
        "created_ids": created_items,
        "message": f"Successfully created {len(created_items)} no entities"
    }


@app.delete("/no/bulk/", response_model=None, tags=["no"])
async def bulk_delete_no(ids: list[int], database: Session = Depends(get_db)) -> dict:
    """Delete multiple no entities at once"""
    deleted_count = 0
    not_found = []

    for item_id in ids:
        db_no = database.query(no).filter(no.id == item_id).first()
        if db_no:
            database.delete(db_no)
            deleted_count += 1
        else:
            not_found.append(item_id)

    database.commit()

    return {
        "deleted_count": deleted_count,
        "not_found": not_found,
        "message": f"Successfully deleted {deleted_count} no entities"
    }

@app.put("/no/{no_id}/", response_model=None, tags=["no"])
async def update_no(
    no_id: int,
    no_data: noCreate,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> no:
    require_policy(current_user, "no_edit_action", "EDIT")
    db_no = database.query(no).filter(no.id == no_id).first()
    if db_no is None:
        raise HTTPException(status_code=404, detail="no not found")

    database.commit()
    database.refresh(db_no)

    return db_no


@app.delete("/no/{no_id}/", response_model=None, tags=["no"])
async def delete_no(
    no_id: int,
    database: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    require_policy(current_user, "no_delete_action", "DELETE")
    db_no = database.query(no).filter(no.id == no_id).first()
    if db_no is None:
        raise HTTPException(status_code=404, detail="no not found")
    database.delete(db_no)
    database.commit()
    return db_no








############################################
# Maintaining the server
############################################
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)



