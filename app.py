import os
import re
import uuid
import math
import tempfile
from flask import (Flask, render_template, request, redirect,
                   url_for, session, flash, jsonify)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from pymongo import MongoClient

app = Flask(__name__)
app.secret_key = 'grocery-secret-key-2026'

# ── Upload config ─────────────────────────────────────────────────────────────
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'static', 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024   # 16 MB

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'pdf'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# ── MongoDB Setup ─────────────────────────────────────────────────────────────
MONGO_URI = os.environ.get('MONGO_URI', 'mongodb://localhost:27017/')
client = MongoClient(MONGO_URI)
db = client.grocery_app
users_collection     = db.users
shops_collection     = db.shops
orders_collection    = db.orders
products_collection  = db.products

# ── Location definitions ──────────────────────────────────────────────────────
LOCATIONS = {
    'namaskar': {
        'key':         'namaskar',
        'name':        'Namaskar Chowk',
        'description': 'Busy market with 5 nearby kirana shops.',
        'emoji':       '🏪',
        'lat':         18.4088,
        'lng':         76.5604,
    },
    'anand': {
        'key':         'anand',
        'name':        'Anand Nagar',
        'description': 'Residential colony with trusted grocery stores.',
        'emoji':       '🏘️',
        'lat':         18.4120,
        'lng':         76.5650,
    },
    'shree': {
        'key':         'shree',
        'name':        'Shree Nagar',
        'description': 'Modern locality with supermarkets nearby.',
        'emoji':       '🛒',
        'lat':         18.4060,
        'lng':         76.5580,
    },
}

# ── Static shop data per location ─────────────────────────────────────────────
SHOPS_BY_LOCATION = {
    'namaskar': [
        {'id': 1, 'name': 'Jilawar General Store',  'owner': 'Ramesh Jilawar',  'distance': '0.2 km', 'rating': '4.8', 'status': 'Open',   'lat': 18.4090, 'lng': 76.5606, 'image': 'https://images.unsplash.com/photo-1542838132-92c53300491e?w=600&q=80'},
        {'id': 2, 'name': 'Sharma Kirana Store',    'owner': 'Deepak Sharma',   'distance': '0.5 km', 'rating': '4.5', 'status': 'Open',   'lat': 18.4095, 'lng': 76.5610, 'image': 'https://images.unsplash.com/photo-1578916171728-46686eac8d58?w=600&q=80'},
        {'id': 3, 'name': 'Patel General Store',    'owner': 'Kamlesh Patel',   'distance': '0.8 km', 'rating': '4.3', 'status': 'Open',   'lat': 18.4100, 'lng': 76.5615, 'image': 'https://images.unsplash.com/photo-1604719312566-8912e9227c6a?w=600&q=80'},
        {'id': 4, 'name': 'R.K. Super Mart',        'owner': 'Rakesh Kumar',    'distance': '1.1 km', 'rating': '4.1', 'status': 'Closed', 'lat': 18.4105, 'lng': 76.5620, 'image': 'https://images.unsplash.com/photo-1534723452862-4c874018d66d?w=600&q=80'},
        {'id': 5, 'name': 'Annapurna Grocery',      'owner': 'Vijay Tiwari',    'distance': '1.4 km', 'rating': '4.0', 'status': 'Open',   'lat': 18.4110, 'lng': 76.5625, 'image': 'https://images.unsplash.com/photo-1519566335946-e6f65f0f4fdf?w=600&q=80'},
    ],
    'anand': [
        {'id': 6, 'name': 'Lucky Kirana Shop',      'owner': 'Dinesh Gupta',    'distance': '0.4 km', 'rating': '4.6', 'status': 'Open',   'lat': 18.4122, 'lng': 76.5652, 'image': 'https://images.unsplash.com/photo-1542838132-92c53300491e?w=600&q=80'},
        {'id': 7, 'name': 'New India Mart',         'owner': 'Ashok Singh',     'distance': '0.7 km', 'rating': '4.4', 'status': 'Open',   'lat': 18.4128, 'lng': 76.5658, 'image': 'https://images.unsplash.com/photo-1578916171728-46686eac8d58?w=600&q=80'},
        {'id': 8, 'name': 'Royal Grocery Store',    'owner': 'Pooja Mehta',     'distance': '1.0 km', 'rating': '4.2', 'status': 'Open',   'lat': 18.4134, 'lng': 76.5664, 'image': 'https://images.unsplash.com/photo-1604719312566-8912e9227c6a?w=600&q=80'},
        {'id': 9, 'name': 'Jain Super Mart',        'owner': 'Suresh Jain',     'distance': '1.3 km', 'rating': '4.0', 'status': 'Closed', 'lat': 18.4140, 'lng': 76.5670, 'image': 'https://images.unsplash.com/photo-1534723452862-4c874018d66d?w=600&q=80'},
        {'id':10, 'name': 'Balaji Kirana Store',    'owner': 'Mahesh Agrawal',  'distance': '1.6 km', 'rating': '3.9', 'status': 'Open',   'lat': 18.4146, 'lng': 76.5676, 'image': 'https://images.unsplash.com/photo-1519566335946-e6f65f0f4fdf?w=600&q=80'},
    ],
    'shree': [
        {'id':11, 'name': 'Balaji Kirana Bhandar',  'owner': 'Gopal Yadav',     'distance': '0.2 km', 'rating': '4.8', 'status': 'Open',   'lat': 18.4062, 'lng': 76.5582, 'image': 'https://images.unsplash.com/photo-1542838132-92c53300491e?w=600&q=80'},
        {'id':12, 'name': 'Ganesh General Mart',    'owner': 'Naresh Chouhan',  'distance': '0.5 km', 'rating': '4.5', 'status': 'Open',   'lat': 18.4068, 'lng': 76.5588, 'image': 'https://images.unsplash.com/photo-1578916171728-46686eac8d58?w=600&q=80'},
        {'id':13, 'name': 'City Super Store',       'owner': 'Bhavna Joshi',    'distance': '0.8 km', 'rating': '4.3', 'status': 'Open',   'lat': 18.4074, 'lng': 76.5594, 'image': 'https://images.unsplash.com/photo-1604719312566-8912e9227c6a?w=600&q=80'},
        {'id':14, 'name': 'Krishna Mart',           'owner': 'Arun Krishna',    'distance': '1.1 km', 'rating': '4.1', 'status': 'Closed', 'lat': 18.4080, 'lng': 76.5600, 'image': 'https://images.unsplash.com/photo-1534723452862-4c874018d66d?w=600&q=80'},
        {'id':15, 'name': 'Shree Nagar Grocery',   'owner': 'Priya Desai',     'distance': '1.4 km', 'rating': '4.0', 'status': 'Open',   'lat': 18.4086, 'lng': 76.5606, 'image': 'https://images.unsplash.com/photo-1519566335946-e6f65f0f4fdf?w=600&q=80'},
    ],
}

# ── All shops flat list (for MongoDB seed & items lookup) ─────────────────────
ALL_SHOPS = [s for shops in SHOPS_BY_LOCATION.values() for s in shops]

# ── Product image map (verified Unsplash URLs) ────────────────────────────────
_PRODUCT_IMAGES = {
    'toor_dal':      'https://images.unsplash.com/photo-1585032226651-759b368d7246?w=400&q=80',
    'basmati_rice':  'https://images.unsplash.com/photo-1586201375761-83865001e31c?w=400&q=80',
    'mustard_oil':   'https://images.unsplash.com/photo-1474979266404-7eaacbcd87c5?w=400&q=80',
    'milk':          'https://images.unsplash.com/photo-1550583724-b2692b85b150?w=400&q=80',
    'atta':          'https://images.unsplash.com/photo-1626016120401-8e44bc1d73bc?w=400&q=80',
    'sugar':         'https://images.unsplash.com/photo-1559181567-c3190ca9be2b?w=400&q=80',
    'eggs':          'https://images.unsplash.com/photo-1582722872445-44dc5f7e3c8f?w=400&q=80',
    'butter':        'https://images.unsplash.com/photo-1589985270958-bf087b5beb77?w=400&q=80',
    'onion':         'https://images.unsplash.com/photo-1518977956812-cd3dbadaaf31?w=400&q=80',
    'potato':        'https://images.unsplash.com/photo-1590165482129-1b8b27698780?w=400&q=80',
    'sunflower_oil': 'https://images.unsplash.com/photo-1620706857370-e1b9770e8bb1?w=400&q=80',
    'salt':          'https://images.unsplash.com/photo-1518110925495-5fe2fda0442c?w=400&q=80',
}

def url_image(key):
    return _PRODUCT_IMAGES.get(key, '/static/images/products/placeholder.png')

# ── Product catalogue ─────────────────────────────────────────────────────────
ITEMS = [
    {
        'id': 1,  'name': 'Toor Dal',
        'description': 'Split pigeon peas — rich in protein & fibre. Daily staple of every Indian kitchen.',
        'price': 140, 'unit': '/kg', 'category': 'Pulses',
        'image': url_image('toor_dal'),
        'badge': 'Organic', 'badge_color': '#2e7d32', 'stock': 'In Stock',
    },
    {
        'id': 2,  'name': 'Basmati Rice',
        'description': 'Premium long-grain aromatic basmati rice. Perfect for biryanis & pulao.',
        'price': 120, 'unit': '/kg', 'category': 'Grains',
        'image': url_image('basmati_rice'),
        'badge': 'Best Seller', 'badge_color': '#e65100', 'stock': 'In Stock',
    },
    {
        'id': 3,  'name': 'Mustard Oil',
        'description': 'Pure cold-pressed mustard oil (Kachi Ghani). Ideal for cooking & frying.',
        'price': 180, 'unit': '/litre', 'category': 'Oils',
        'image': url_image('mustard_oil'),
        'badge': 'Pure', 'badge_color': '#f9a825', 'stock': 'In Stock',
    },
    {
        'id': 4,  'name': 'Full Cream Milk',
        'description': 'Fresh full-cream milk delivered daily from trusted local farms.',
        'price': 60,  'unit': '/litre', 'category': 'Dairy',
        'image': url_image('milk'),
        'badge': 'Daily Fresh', 'badge_color': '#1565c0', 'stock': 'In Stock',
    },
    {
        'id': 5,  'name': 'Wheat Flour (Atta)',
        'description': 'Fine whole wheat atta. Makes soft fluffy rotis every time.',
        'price': 55,  'unit': '/kg', 'category': 'Grains',
        'image': url_image('atta'),
        'badge': None, 'badge_color': None, 'stock': 'In Stock',
    },
    {
        'id': 6,  'name': 'Sugar',
        'description': 'Premium refined white sugar. Perfect for cooking, tea & baking.',
        'price': 45,  'unit': '/kg', 'category': 'Essentials',
        'image': url_image('sugar'),
        'badge': None, 'badge_color': None, 'stock': 'In Stock',
    },
    {
        'id': 7,  'name': 'Eggs (12 Pack)',
        'description': 'Farm-fresh Grade-A eggs. Rich in protein and essential vitamins.',
        'price': 90,  'unit': '/dozen', 'category': 'Dairy',
        'image': url_image('eggs'),
        'badge': 'Farm Fresh', 'badge_color': '#f06292', 'stock': 'In Stock',
    },
    {
        'id': 8,  'name': 'Amul Butter',
        'description': 'Pasteurised salted table butter — the classic Indian kitchen staple.',
        'price': 55,  'unit': '/100g', 'category': 'Dairy',
        'image': url_image('butter'),
        'badge': 'Popular', 'badge_color': '#6a1b9a', 'stock': 'Low Stock',
    },
    {
        'id': 9,  'name': 'Onion',
        'description': 'Fresh locally-sourced onions. Essential for every Indian dish.',
        'price': 40,  'unit': '/kg', 'category': 'Vegetables',
        'image': url_image('onion'),
        'badge': None, 'badge_color': None, 'stock': 'In Stock',
    },
    {
        'id': 10, 'name': 'Potato',
        'description': 'Farm-fresh potatoes, perfect for curries, fries and snacks.',
        'price': 30,  'unit': '/kg', 'category': 'Vegetables',
        'image': url_image('potato'),
        'badge': None, 'badge_color': None, 'stock': 'In Stock',
    },
    {
        'id': 11, 'name': 'Sunflower Oil',
        'description': 'Light refined sunflower oil — ideal for everyday cooking.',
        'price': 150, 'unit': '/litre', 'category': 'Oils',
        'image': url_image('sunflower_oil'),
        'badge': None, 'badge_color': None, 'stock': 'In Stock',
    },
    {
        'id': 12, 'name': 'Salt',
        'description': 'Iodised table salt — enriched with essential minerals.',
        'price': 20,  'unit': '/kg', 'category': 'Essentials',
        'image': url_image('salt'),
        'badge': None, 'badge_color': None, 'stock': 'In Stock',
    },
]



# ── Haversine distance helper ─────────────────────────────────────────────────
def haversine(lat1, lng1, lat2, lng2):
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi       = math.radians(lat2 - lat1)
    dlambda    = math.radians(lng2 - lng1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlambda/2)**2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))

# ── OCR helpers ───────────────────────────────────────────────────────────────
def ocr_image(path):
    """Extract text from an image file using pytesseract."""
    try:
        import pytesseract
        from PIL import Image
        img  = Image.open(path)
        text = pytesseract.image_to_string(img, lang='eng')
        return text
    except ImportError:
        return None
    except Exception:
        return None

def ocr_pdf(path):
    """Extract text from a PDF file using pdfplumber, fallback to PyPDF2."""
    text = ''
    try:
        import pdfplumber
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text() or ''
                text += page_text + '\n'
        return text
    except ImportError:
        pass
    except Exception:
        pass
    try:
        import PyPDF2
        with open(path, 'rb') as f:
            reader = PyPDF2.PdfReader(f)
            for page in reader.pages:
                text += (page.extract_text() or '') + '\n'
        return text
    except Exception:
        return None

def parse_grocery_items(raw_text):
    """
    Parse raw OCR text into a clean deduplicated list of title-cased item names.
    Handles lines like "Toor Dal – 2kg", "rice 5 kg", "MILK - 2 packets".
    """
    lines  = raw_text.splitlines()
    seen   = set()
    result = []
    # Remove quantity / symbols / digits, keep only the item name part
    for line in lines:
        line = line.strip()
        if not line:
            continue
        # Strip trailing quantity info: "– 2kg", "- 5kg", "2 packets", etc.
        name = re.split(r'[-–—:|/\\]|\d', line)[0].strip()
        name = re.sub(r'[^a-zA-Z\s\(\)]', '', name).strip()
        if len(name) < 2:
            continue
        key = name.lower()
        if key not in seen:
            seen.add(key)
            result.append(name.title())
    return result

def match_items_in_catalogue(names):
    """Return (found_items, missing_names) by fuzzy-matching against ITEMS."""
    found   = []
    missing = []
    catalogue_lower = {item['name'].lower(): item for item in ITEMS}
    for name in names:
        name_l = name.lower()
        matched = None
        # Exact match
        if name_l in catalogue_lower:
            matched = catalogue_lower[name_l]
        else:
            # Partial / word-level match
            for cat_name, cat_item in catalogue_lower.items():
                name_words = set(name_l.split())
                cat_words  = set(cat_name.split())
                if name_words & cat_words:
                    matched = cat_item
                    break
        if matched:
            found.append(matched)
        else:
            missing.append(name)
    return found, missing

# ── Seed shops if DB is empty ─────────────────────────────────────────────────
try:
    if shops_collection.count_documents({}) == 0:
        shops_collection.insert_many(ALL_SHOPS)
except Exception:
    pass

# ── Before-request ────────────────────────────────────────────────────────────
@app.before_request
def make_session_permanent():
    session.permanent = True

# ── Home ──────────────────────────────────────────────────────────────────────
@app.route('/')
def home():
    return render_template('index.html')

@app.route('/about')
def about():
    return render_template('about.html')

# ── Auth ──────────────────────────────────────────────────────────────────────
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        role             = request.form.get('role', 'customer')
        username         = request.form.get('username', '').strip()
        email            = request.form.get('email', '').strip()
        password         = request.form.get('password', '')
        confirm_password = request.form.get('confirmPassword', '')

        if password != confirm_password:
            flash('Passwords do not match.', 'error')
            return redirect(url_for('register'))
        if users_collection.find_one({'email': email}):
            flash('Email already registered.', 'error')
            return redirect(url_for('register'))
        if users_collection.find_one({'username': username}):
            flash('Username already taken.', 'error')
            return redirect(url_for('register'))

        users_collection.insert_one({
            'username': username, 'email': email,
            'password': generate_password_hash(password),
            'role': role,
            'delivery_name': '', 'delivery_location': '',
            'delivery_pincode': '', 'mobile': ''
        })

        if role == 'owner':
            if not shops_collection.find_one({'owner': username}):
                shops_collection.insert_one({
                    'id': shops_collection.count_documents({}) + 1,
                    'name': f"{username}'s Store", 'owner': username,
                    'distance': '1.0 km', 'rating': '5.0', 'status': 'Open',
                    'image': 'https://images.unsplash.com/photo-1542838132-92c53300491e?w=600&q=80'
                })

        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('login'))

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        role     = request.form.get('role', 'customer')
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()

        if not username or not password:
            flash('Please enter both username and password.', 'error')
            return render_template('login.html')

        user = users_collection.find_one({'username': username})
        if user and check_password_hash(user['password'], password):
            if user['role'] != role:
                flash('Please login using the correct portal.', 'error')
                return redirect(url_for('login'))
            session['user'] = {
                'id': str(user['_id']),
                'username': user['username'],
                'email': user['email'],
                'role': user['role']
            }
            flash(f'Welcome, {username}!', 'success')
            return redirect(url_for('owner_dashboard') if role == 'owner' else url_for('profile'))
        flash('Invalid credentials.', 'error')

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.pop('user', None)
    flash('You have been logged out.', 'success')
    return redirect(url_for('home'))

# ── Profile ───────────────────────────────────────────────────────────────────
@app.route('/profile', methods=['GET', 'POST'])
def profile():
    if 'user' not in session:
        flash('Please login first.', 'error')
        return redirect(url_for('login'))

    from bson.objectid import ObjectId
    user = users_collection.find_one({'_id': ObjectId(session['user']['id'])})

    if request.method == 'POST':
        new_username      = request.form.get('username', user.get('username')).strip()
        new_email         = request.form.get('email', user.get('email')).strip()
        delivery_name     = request.form.get('delivery_name', '').strip()
        delivery_location = request.form.get('delivery_location', '').strip()
        delivery_pincode  = request.form.get('delivery_pincode', '').strip()
        mobile            = request.form.get('mobile', '').strip()

        duplicate = users_collection.find_one({
            '$or': [{'username': new_username}, {'email': new_email}],
            '_id': {'$ne': ObjectId(session['user']['id'])}
        })
        if duplicate:
            flash('Username or Email already taken by another account.', 'error')
            return redirect(url_for('profile'))

        users_collection.update_one(
            {'_id': ObjectId(session['user']['id'])},
            {'$set': {'username': new_username, 'email': new_email,
                      'delivery_name': delivery_name,
                      'delivery_location': delivery_location,
                      'delivery_pincode': delivery_pincode, 'mobile': mobile}}
        )
        session['user'] = {
            'id': session['user']['id'], 'username': new_username,
            'email': new_email, 'role': session['user']['role']
        }
        flash('Profile updated successfully.', 'success')
        return redirect(url_for('profile'))

    return render_template('profile.html', current_user=user)

# ── Owner dashboard ───────────────────────────────────────────────────────────
@app.route('/owner_dashboard')
def owner_dashboard():
    if 'user' not in session:
        flash('Please login first.', 'error')
        return redirect(url_for('login'))
    if session['user']['role'] != 'owner':
        flash('Unauthorized access.', 'error')
        return redirect(url_for('home'))

    username = session['user']['username']
    shop     = shops_collection.find_one({'owner': username})
    if not shop:
        shop = {'name': 'No Shop Assigned', 'owner': username, 'status': 'Closed', 'rating': '0.0'}

    orders    = list(orders_collection.find({'shop': shop['name']}))
    total_rev = sum(o.get('total', 0) for o in orders)
    return render_template('owner_dashboard.html', shop=shop, orders=orders, total_rev=total_rev)

# ── Location selection ────────────────────────────────────────────────────────
@app.route('/location')
def location():
    if 'user' not in session:
        flash('Please login first.', 'error')
        return redirect(url_for('login'))

    # Build location cards with shop counts
    location_cards = []
    for key, loc in LOCATIONS.items():
        shop_count = len(SHOPS_BY_LOCATION.get(key, []))
        open_count = sum(1 for s in SHOPS_BY_LOCATION.get(key, []) if s['status'] == 'Open')
        location_cards.append({
            **loc,
            'shop_count': shop_count,
            'open_count': open_count,
            'url':        url_for('shops', loc=key),
        })

    return render_template('location.html', location_cards=location_cards)

# ── Shops listing ─────────────────────────────────────────────────────────────
@app.route('/shops')
def shops():
    if 'user' not in session:
        flash('Please login first.', 'error')
        return redirect(url_for('login'))

    loc = request.args.get('loc', '').lower()
    if loc not in LOCATIONS:
        flash('Invalid location. Please select a valid location.', 'error')
        return redirect(url_for('location'))

    shop_list    = SHOPS_BY_LOCATION[loc]
    location_info = LOCATIONS[loc]

    # Try to get user GPS from query params (sent by JS before redirect)
    try:
        user_lat = float(request.args.get('lat', location_info['lat']))
        user_lng = float(request.args.get('lng', location_info['lng']))
    except (ValueError, TypeError):
        user_lat = location_info['lat']
        user_lng = location_info['lng']

    # Calculate distance and sort
    enriched = []
    for shop in shop_list:
        dist_km = haversine(user_lat, user_lng, shop.get('lat', user_lat), shop.get('lng', user_lng))
        enriched.append({**shop, 'distance': f'{dist_km:.1f} km', 'dist_raw': dist_km})
    enriched.sort(key=lambda s: s['dist_raw'])

    return render_template('shops.html',
                           shops=enriched,
                           location=location_info['name'],
                           location_key=loc,
                           location_info=location_info)

# ── Items / product view ──────────────────────────────────────────────────────
@app.route('/items')
def items():
    if 'user' not in session:
        flash('Please login first.', 'error')
        return redirect(url_for('login'))

    shop_id = request.args.get('shop_id', '1')
    loc     = request.args.get('loc', 'namaskar')

    try:
        shop = shops_collection.find_one({'id': int(shop_id)})
    except ValueError:
        shop = None

    if not shop:
        # Fallback: search by loc
        shop_list = SHOPS_BY_LOCATION.get(loc, SHOPS_BY_LOCATION['namaskar'])
        shop = shop_list[0] if shop_list else ALL_SHOPS[0]

    # Convert ObjectId to str if present
    if shop and '_id' in shop:
        shop = {k: (str(v) if k == '_id' else v) for k, v in shop.items()}

    return render_template('items.html', items=ITEMS, shop=shop, loc=loc)

# ── Place order (API) ─────────────────────────────────────────────────────────
@app.route('/api/place_order', methods=['POST'])
def place_order():
    if 'user' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'}), 401

    data = request.json
    orders_collection.insert_one({
        'user':   session['user']['username'],
        'shop':   data.get('shop'),
        'items':  data.get('items', []),
        'total':  data.get('total', 0),
        'status': 'placed'
    })
    return jsonify({'success': True})

# ── Distance API ──────────────────────────────────────────────────────────────
@app.route('/api/shops_by_distance')
def shops_by_distance():
    if 'user' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'}), 401

    loc = request.args.get('loc', 'namaskar')
    try:
        user_lat = float(request.args.get('lat'))
        user_lng = float(request.args.get('lng'))
    except (TypeError, ValueError):
        return jsonify({'success': False, 'message': 'Invalid coordinates'}), 400

    shop_list = SHOPS_BY_LOCATION.get(loc, [])
    enriched  = []
    for shop in shop_list:
        d = haversine(user_lat, user_lng, shop.get('lat', user_lat), shop.get('lng', user_lng))
        enriched.append({
            'id':       shop['id'],
            'name':     shop['name'],
            'owner':    shop['owner'],
            'status':   shop['status'],
            'rating':   shop['rating'],
            'distance': f'{d:.1f} km',
            'dist_raw': round(d, 3),
            'image':    shop['image'],
        })
    enriched.sort(key=lambda s: s['dist_raw'])
    return jsonify({'success': True, 'shops': enriched})

# ── Grocery list OCR upload ───────────────────────────────────────────────────
@app.route('/api/upload_grocery_list', methods=['POST'])
def upload_grocery_list():
    if 'user' not in session:
        return jsonify({'success': False, 'message': 'Please login first.'}), 401

    if 'grocery_file' not in request.files:
        return jsonify({'success': False, 'message': 'No file uploaded.'}), 400

    file = request.files['grocery_file']
    if not file or file.filename == '':
        return jsonify({'success': False, 'message': 'No file selected.'}), 400

    if not allowed_file(file.filename):
        return jsonify({
            'success': False,
            'message': 'Invalid file type. Allowed: PDF, JPG, JPEG, PNG.'
        }), 400

    ext      = file.filename.rsplit('.', 1)[1].lower()
    tmp_name = f"grocery_{uuid.uuid4().hex}.{ext}"
    tmp_path = os.path.join(tempfile.gettempdir(), tmp_name)

    try:
        file.save(tmp_path)

        # Extract text
        raw_text = ''
        if ext == 'pdf':
            raw_text = ocr_pdf(tmp_path) or ''
            if not raw_text.strip():
                return jsonify({
                    'success': False,
                    'message': 'Could not extract text from PDF. Ensure it contains selectable text.'
                }), 422
        else:
            raw_text = ocr_image(tmp_path) or ''
            if not raw_text.strip():
                return jsonify({
                    'success': False,
                    'message': (
                        'Could not extract text from image. '
                        'Tesseract OCR may not be installed. '
                        'Install it from: https://github.com/UB-Mannheim/tesseract/wiki'
                    )
                }), 422

        # Parse and match
        item_names       = parse_grocery_items(raw_text)
        if not item_names:
            return jsonify({'success': False, 'message': 'No grocery items found in the file.'}), 422

        found_items, missing_names = match_items_in_catalogue(item_names)

        # Deduplicate found items by id
        seen_ids    = set()
        unique_found = []
        for it in found_items:
            if it['id'] not in seen_ids:
                seen_ids.add(it['id'])
                unique_found.append({
                    'id':    it['id'],
                    'name':  it['name'],
                    'price': it['price'],
                    'unit':  it['unit'],
                    'image': it['image'],
                })

        return jsonify({
            'success':       True,
            'found':         unique_found,
            'missing':       missing_names,
            'found_count':   len(unique_found),
            'missing_count': len(missing_names),
            'raw_items':     item_names,
        })

    except Exception as e:
        return jsonify({'success': False, 'message': f'Processing error: {str(e)}'}), 500

    finally:
        # Always clean up temp file
        try:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
        except Exception:
            pass

# ── Toggle shop status (owner) ────────────────────────────────────────────────
@app.route('/api/toggle_shop_status', methods=['POST'])
def toggle_shop_status():
    if 'user' not in session or session['user']['role'] != 'owner':
        return redirect(url_for('home'))

    username = session['user']['username']
    shop     = shops_collection.find_one({'owner': username})
    if shop:
        new_status = 'Closed' if shop.get('status') == 'Open' else 'Open'
        shops_collection.update_one({'_id': shop['_id']}, {'$set': {'status': new_status}})
    return redirect(url_for('owner_dashboard'))

# ── Run ───────────────────────────────────────────────────────────────────────
if __name__ == '__main__':
    app.run(debug=True)
