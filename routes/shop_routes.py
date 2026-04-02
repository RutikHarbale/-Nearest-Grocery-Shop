from flask import Blueprint, render_template

shop_bp = Blueprint('shop', __name__)

@shop_bp.route('/shops')
def shops():
    return render_template('shops.html')
