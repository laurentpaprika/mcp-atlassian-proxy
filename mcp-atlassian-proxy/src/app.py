from flask import Flask
from routes.auth_routes import auth_bp
from routes.mcp_routes import mcp_bp
import logging


app = Flask(__name__)
app.logger.setLevel(logging.DEBUG)
app.register_blueprint(auth_bp)
#asd # starting point
app.register_blueprint(mcp_bp)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)