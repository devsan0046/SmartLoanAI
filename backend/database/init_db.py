
from backend.database.connection import Base, engine
import backend.database.models  # noqa: F401

# Create all registered database tables
Base.metadata.create_all(bind=engine)

print("SmartLoan AI database initialized successfully!")
