from flask import Flask, render_template, session
from utils.db_connection import init_db

app = Flask(__name__)
app.config.from_pyfile('config.py')

init_db(app)

from routes.user_routes import user_bp
from routes.shop_routes import shop_bp
from routes.product_routes import product_bp

app.register_blueprint(user_bp)
app.register_blueprint(shop_bp)
app.register_blueprint(product_bp)

@app.route('/')
def home():
    current_user = session.get('current_user')
    return render_template('index.html', current_user=current_user)

if __name__ == '__main__':
    app.run(debug=True)
