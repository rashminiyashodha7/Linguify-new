from dotenv import load_dotenv

load_dotenv()

# one application factory (app/__init__.py) for development and the hosted server alike
from app import create_app  # noqa: E402

if __name__ == "__main__":
    app = create_app()
    app.run(port=5002, debug=True) # Runs on 5002 to avoid conflict with Identity
