from flask import Flask
from config import Config
from routes.ui_routes import ui_bp
from routes.mcp_routes import mcp_bp

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    app.register_blueprint(ui_bp)
    app.register_blueprint(mcp_bp)

    return app


app = create_app()

if __name__ == "__main__":
    # Configurable via FRONT_PORT
    app.run(host="0.0.0.0", port=app.config["FRONT_PORT"])
