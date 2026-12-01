import backend.database.models  # noqa: F401
from backend.database.connection import Base, engine

# Create all registered database tables
Base.metadata.create_all(bind=engine)

print("SmartLoan AI database initialized successfully!")
