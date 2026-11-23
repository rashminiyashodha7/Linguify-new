from dotenv import load_dotenv

load_dotenv()

# one application factory (app/__init__.py: mail, one-time codes, schema update) for development and hosting
from app import create_app  # noqa: E402

if __name__ == "__main__":
    app = create_app()
    app.run(port=5001, debug=True)
