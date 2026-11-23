from flask import Flask
from flask_cors import CORS
from config import Config
from database import db
from routes.teacher_bp import teacher_bp
from routes.student_bp import student_bp
from routes.recruiter_bp import recruiter_bp

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # Initialize extensions
    CORS(app)
    db.init_app(app)

    # Register modular blueprints
    app.register_blueprint(teacher_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(recruiter_bp)

    with app.app_context():
        db.create_all()

    return app

if __name__ == '__main__':
    app = create_app()
    app.run(port=5005, debug=True)