import os
import re
import uuid
import math
import tempfile
import datetime
import csv
import openpyxl
import bson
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

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'pdf', 'xlsx', 'csv', 'txt'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# ── MongoDB Setup ─────────────────────────────────────────────────────────────
MONGO_URI = os.environ.get('MONGO_URI', 'mongodb+srv://dbRurik:Rutik123@cluster0.dfeobzy.mongodb.net/?retryWrites=true&w=majority&appName=Cluster0')
client = MongoClient(MONGO_URI, tlsAllowInvalidCertificates=True, serverSelectionTimeoutMS=50000)
db = client.grocery_app
users_collection          = db.users
shops_collection          = db.shops
orders_collection         = db.orders
products_collection       = db.products
uploaded_files_collection = db.uploaded_files
order_items_collection    = db.order_items

# ── Location definitions ──────────────────────────────────────────────────────
LOCATIONS = {
    'nanded_city': {
        'key':         'nanded_city',
        'name':        'Nanded City',
        'description': 'Modern township with multiple grocery stores and supermarkets.',
        'emoji':       '🏙️',
        'lat':         19.1620,
        'lng':         77.3178,
    },
    'waghala': {
        'key':         'waghala',
        'name':        'Waghala, Nanded',
        'description': 'Residential area with trusted local kirana shops and daily essentials.',
        'emoji':       '🏘️',
        'lat':         19.1388,
        'lng':         77.3025,
    },
    'degloor': {
        'key':         'degloor',
        'name':        'Degloor Naka, Nanded',
        'description': 'Busy junction with variety of grocery stores and fresh produce markets.',
        'emoji':       '🛒',
        'lat':         19.1597,
        'lng':         77.3318,
    },
}

# ── Static shop data per location ─────────────────────────────────────────────
SHOPS_BY_LOCATION = {
    'nanded_city': [
        {'id': 1, 'name': 'Jilawar General Store',  'owner': 'Ramesh Jilawar',  'phone': '+91 98765 43210', 'distance': '0.2 km', 'rating': '4.8', 'status': 'Open',   'lat': 19.1622, 'lng': 77.3180, 'image': 'https://images.unsplash.com/photo-1542838132-92c53300491e?w=600&q=80'},
        {'id': 2, 'name': 'Sharma Kirana Store',    'owner': 'Deepak Sharma',   'phone': '+91 98712 34567', 'distance': '0.5 km', 'rating': '4.5', 'status': 'Open',   'lat': 19.1628, 'lng': 77.3184, 'image': 'https://images.unsplash.com/photo-1578916171728-46686eac8d58?w=600&q=80'},
        {'id': 3, 'name': 'Patel General Store',    'owner': 'Kamlesh Patel',   'phone': '+91 70123 45678', 'distance': '0.8 km', 'rating': '4.3', 'status': 'Open',   'lat': 19.1634, 'lng': 77.3190, 'image': 'https://images.unsplash.com/photo-1604719312566-8912e9227c6a?w=600&q=80'},
        {'id': 4, 'name': 'R.K. Super Mart',        'owner': 'Rakesh Kumar',    'phone': '+91 94523 67890', 'distance': '1.1 km', 'rating': '4.1', 'status': 'Closed', 'lat': 19.1640, 'lng': 77.3196, 'image': 'https://images.unsplash.com/photo-1534723452862-4c874018d66d?w=600&q=80'},
        {'id': 5, 'name': 'Annapurna Grocery',      'owner': 'Vijay Tiwari',    'phone': '+91 77234 56789', 'distance': '1.4 km', 'rating': '4.0', 'status': 'Open',   'lat': 19.1646, 'lng': 77.3202, 'image': 'https://images.unsplash.com/photo-1519566335946-e6f65f0f4fdf?w=600&q=80'},
    ],
    'waghala': [
        {'id': 6, 'name': 'Lucky Kirana Shop',      'owner': 'Dinesh Gupta',    'phone': '+91 98876 54321', 'distance': '0.4 km', 'rating': '4.6', 'status': 'Open',   'lat': 19.1390, 'lng': 77.3027, 'image': 'https://images.unsplash.com/photo-1542838132-92c53300491e?w=600&q=80'},
        {'id': 7, 'name': 'New India Mart',         'owner': 'Ashok Singh',     'phone': '+91 91234 56789', 'distance': '0.7 km', 'rating': '4.4', 'status': 'Open',   'lat': 19.1396, 'lng': 77.3033, 'image': 'https://images.unsplash.com/photo-1578916171728-46686eac8d58?w=600&q=80'},
        {'id': 8, 'name': 'Royal Grocery Store',    'owner': 'Pooja Mehta',     'phone': '+91 87654 32109', 'distance': '1.0 km', 'rating': '4.2', 'status': 'Open',   'lat': 19.1402, 'lng': 77.3039, 'image': 'https://images.unsplash.com/photo-1604719312566-8912e9227c6a?w=600&q=80'},
        {'id': 9, 'name': 'Jain Super Mart',        'owner': 'Suresh Jain',     'phone': '+91 76543 21098', 'distance': '1.3 km', 'rating': '4.0', 'status': 'Closed', 'lat': 19.1408, 'lng': 77.3045, 'image': 'https://images.unsplash.com/photo-1534723452862-4c874018d66d?w=600&q=80'},
        {'id': 10, 'name': 'Balaji Kirana Store',    'owner': 'Mahesh Agrawal',  'phone': '+91 65432 10987', 'distance': '1.6 km', 'rating': '3.9', 'status': 'Open',   'lat': 19.1414, 'lng': 77.3051, 'image': 'https://images.unsplash.com/photo-1519566335946-e6f65f0f4fdf?w=600&q=80'},
    ],
    'degloor': [
        {'id': 11, 'name': 'Balaji Kirana Bhandar',  'owner': 'Gopal Yadav',     'phone': '+91 99887 76655', 'distance': '0.2 km', 'rating': '4.8', 'status': 'Open',   'lat': 19.1599, 'lng': 77.3320, 'image': 'https://images.unsplash.com/photo-1542838132-92c53300491e?w=600&q=80'},
        {'id': 12, 'name': 'Ganesh General Mart',    'owner': 'Naresh Chouhan',  'phone': '+91 88776 65544', 'distance': '0.5 km', 'rating': '4.5', 'status': 'Open',   'lat': 19.1605, 'lng': 77.3326, 'image': 'https://images.unsplash.com/photo-1578916171728-46686eac8d58?w=600&q=80'},
        {'id': 13, 'name': 'City Super Store',       'owner': 'Bhavna Joshi',    'phone': '+91 77665 54433', 'distance': '0.8 km', 'rating': '4.3', 'status': 'Open',   'lat': 19.1611, 'lng': 77.3332, 'image': 'https://images.unsplash.com/photo-1604719312566-8912e9227c6a?w=600&q=80'},
        {'id': 14, 'name': 'Krishna Mart',           'owner': 'Arun Krishna',    'phone': '+91 66554 43322', 'distance': '1.1 km', 'rating': '4.1', 'status': 'Closed', 'lat': 19.1617, 'lng': 77.3338, 'image': 'https://images.unsplash.com/photo-1534723452862-4c874018d66d?w=600&q=80'},
        {'id': 15, 'name': 'Shree Nagar Grocery',    'owner': 'Priya Desai',     'phone': '+91 55443 32211', 'distance': '1.4 km', 'rating': '4.0', 'status': 'Open',   'lat': 19.1623, 'lng': 77.3344, 'image': 'https://images.unsplash.com/photo-1519566335946-e6f65f0f4fdf?w=600&q=80'},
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

# ── New File Parsers for Upload List feature ──────────────────────────────────
def parse_single_line(line):
    # Clean starting/ending pipe/whitespace first (handles markdown table boundaries)
    line = line.strip('| \t')
    if not line:
        return None
        
    # Ignore horizontal separators like "|---|---|", "----+----", or similar divider lines
    if re.match(r'^[\s|\-\+\:=]+$', line):
        return None
    
    # Ignore table header rows
    lower_line = line.lower()
    if ("item" in lower_line or "product" in lower_line) and ("qty" in lower_line or "quantity" in lower_line):
        return None
    if lower_line in ["shopping list", "list", "items", "quantity", "product", "item name", "qty"]:
        return None

    # Strip bullets/list numbers e.g. •, -, *, +, or "1.", "2)", "1 -" at the start
    # But do NOT strip numbers if it's the quantity (e.g. "5kg Rice" or "2 Milk")
    # A list indicator usually is followed by a dot, parenthesis, space, or separator: e.g. "1. ", "1) ", "• ", "- "
    line = re.sub(r'^[•\-\*\+]\s*', '', line).strip()
    line = re.sub(r'^\d+[\.\)\-]\s*', '', line).strip()
    if not line:
        return None

    # Automatic Units Regex
    units_rx = r'(?:kg|g|litre|ltr|l|ml|pack(?:et)?s?|pkts?|dozen|pcs|pieces?)'

    # Format 6: Milk (2), Bread (3), Rice (5kg)
    paren_match = re.search(r'\(\s*(\d+(?:\.\d+)?\s*' + units_rx + r'?)\s*\)', line, re.IGNORECASE)
    if paren_match:
        qty = paren_match.group(1).strip()
        name = line[:paren_match.start()].strip()
        name = re.sub(r'^[^a-zA-Z0-9]+|[^a-zA-Z0-9]+$', '', name).strip()
        if len(name) >= 2:
            return {'name': name, 'qty': qty}

    # Format 5: Milk x2, Bread x 3, Rice x5kg
    # Case 1: Trailing x with space before: Milk x2, Rice x 5kg
    x_match = re.search(r'\s+[xX]\s*(\d+(?:\.\d+)?\s*' + units_rx + r'?)$', line, re.IGNORECASE)
    if x_match:
        qty = x_match.group(1).strip()
        name = line[:x_match.start()].strip()
        name = re.sub(r'^[^a-zA-Z0-9]+|[^a-zA-Z0-9]+$', '', name).strip()
        if len(name) >= 2:
            return {'name': name, 'qty': qty}
            
    # Case 2: Trailing x without space before: Milkx2, Rice x5kg (but with space)
    x_nospace_match = re.search(r'([a-zA-Z\s]+)[xX](\d+(?:\.\d+)?\s*' + units_rx + r'?)$', line, re.IGNORECASE)
    if x_nospace_match:
        name = x_nospace_match.group(1).strip()
        qty = x_nospace_match.group(2).strip()
        name = re.sub(r'^[^a-zA-Z0-9]+|[^a-zA-Z0-9]+$', '', name).strip()
        if len(name) >= 2:
            return {'name': name, 'qty': qty}

    # Formats 1 & 4: Separators trailing: Milk - 2, Milk: 2, Bread:3, Rice - 5kg
    sep_match = re.search(r'[:=|–—\-]\s*(\d+(?:\.\d+)?\s*' + units_rx + r'?)$', line, re.IGNORECASE)
    if sep_match:
        qty = sep_match.group(1).strip()
        name = line[:sep_match.start()].strip()
        name = re.sub(r'^[^a-zA-Z0-9]+|[^a-zA-Z0-9]+$', '', name).strip()
        if len(name) >= 2:
            return {'name': name, 'qty': qty}

    # Format 3: Leading quantity: 2 Milk, 3 Bread, 5kg Rice, 2.5L Milk
    lead_qty_match = re.match(r'^(\d+(?:\.\d+)?\s*' + units_rx + r'?)\s+(.+)$', line, re.IGNORECASE)
    if lead_qty_match:
        qty = lead_qty_match.group(1).strip()
        name = lead_qty_match.group(2).strip()
        name = re.sub(r'^[^a-zA-Z0-9]+|[^a-zA-Z0-9]+$', '', name).strip()
        if len(name) >= 2:
            return {'name': name, 'qty': qty}

    # Formats 2 & 8: Trailing quantity with spaces: Milk 2, Bread 3, Rice 5kg, Milk       2
    trail_qty_match = re.search(r'\s+(\d+(?:\.\d+)?\s*' + units_rx + r'?)$', line, re.IGNORECASE)
    if trail_qty_match:
        qty = trail_qty_match.group(1).strip()
        name = line[:trail_qty_match.start()].strip()
        name = re.sub(r'^[^a-zA-Z0-9]+|[^a-zA-Z0-9]+$', '', name).strip()
        if len(name) >= 2:
            return {'name': name, 'qty': qty}

    # Fallback: No quantity found, default quantity = 1
    clean_name = re.sub(r'^[^a-zA-Z0-9]+|[^a-zA-Z0-9\(\)]+$', '', line).strip()
    if len(clean_name) >= 2:
        return {'name': clean_name, 'qty': '1'}
    
    return None

def parse_text_lines(text):
    items = []
    if not text:
        return items
    for line in text.splitlines():
        parsed = parse_single_line(line)
        if parsed:
            if parsed['name'].lower() in ['item name', 'product name', 'quantity', 'item', 'product', 'list', 'shopping list']:
                continue
            items.append(parsed)
    return items

def parse_pdf_list(path):
    text = ocr_pdf(path) or ''
    return parse_text_lines(text)

def parse_csv_list(path):
    items = []
    try:
        with open(path, mode='r', encoding='utf-8-sig') as f:
            reader = csv.reader(f)
            for row in reader:
                if not row:
                    continue
                if len(row) >= 2:
                    name = str(row[0]).strip()
                    qty = str(row[1]).strip()
                    if name and name.lower() not in ['product', 'item', 'name', 'item name', 'product name']:
                        items.append({'name': name, 'qty': qty})
                elif len(row) == 1:
                    line = str(row[0]).strip()
                    if line:
                        parsed = parse_single_line(line)
                        if parsed:
                            items.append(parsed)
    except Exception:
        pass
    return items

def parse_excel_list(path):
    items = []
    try:
        wb = openpyxl.load_workbook(path, data_only=True)
        sheet = wb.active
        for row in sheet.iter_rows(values_only=True):
            if not row:
                continue
            row_vals = [str(x).strip() for x in row if x is not None]
            if not row_vals:
                continue
            if len(row_vals) >= 2:
                name = row_vals[0]
                qty = row_vals[1]
                if name.lower() not in ['product', 'item', 'name', 'item name', 'product name']:
                    items.append({'name': name, 'qty': qty})
            elif len(row_vals) == 1:
                line = row_vals[0]
                parsed = parse_single_line(line)
                if parsed:
                    items.append(parsed)
    except Exception:
        pass
    return items

def parse_txt_list(path):
    text = ''
    try:
        with open(path, mode='r', encoding='utf-8') as f:
            text = f.read()
    except UnicodeDecodeError:
        try:
            with open(path, mode='r', encoding='latin-1') as f:
                text = f.read()
        except Exception:
            pass
    return parse_text_lines(text)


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

    # Standard orders (not uploaded)
    orders_raw = list(orders_collection.find({'shop': shop['name'], 'is_uploaded': {'$ne': True}}).sort('timestamp', -1))
    orders = []
    for o in orders_raw:
        o['_id'] = str(o['_id'])
        if 'timestamp' in o and hasattr(o['timestamp'], 'strftime'):
            o['timestamp_str'] = o['timestamp'].strftime('%d %b %Y, %I:%M %p')
        else:
            o['timestamp_str'] = 'N/A'
        orders.append(o)

    # Uploaded orders
    uploaded_raw = list(orders_collection.find({'shop': shop['name'], 'is_uploaded': True}).sort('timestamp', -1))
    uploaded_orders = []
    for o in uploaded_raw:
        o['_id'] = str(o['_id'])
        if 'timestamp' in o and hasattr(o['timestamp'], 'strftime'):
            o['timestamp_str'] = o['timestamp'].strftime('%d %b %Y, %I:%M %p')
        else:
            o['timestamp_str'] = 'N/A'
        uploaded_orders.append(o)

    all_orders = orders + uploaded_orders
    total_rev     = sum(o.get('total', 0) for o in all_orders)
    pending_count = sum(1 for o in all_orders if o.get('status') in ['Pending', 'placed'])
    delivered_count = sum(1 for o in all_orders if o.get('status') == 'Delivered')
    return render_template('owner_dashboard.html', shop=shop, orders=orders,
                           uploaded_orders=uploaded_orders,
                           total_rev=total_rev, pending_count=pending_count,
                           delivered_count=delivered_count)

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

    loc = request.args.get('loc', '').lower().strip()
    if not loc or loc not in LOCATIONS or loc not in SHOPS_BY_LOCATION:
        flash('⚠ No shops available for this area.', 'error')
        return redirect(url_for('location'))

    shop_list    = SHOPS_BY_LOCATION.get(loc, [])
    if not shop_list:
        flash('⚠ No shops available for this area.', 'error')
        return redirect(url_for('location'))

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
    loc     = request.args.get('loc', '').lower().strip()

    if not loc or loc not in SHOPS_BY_LOCATION:
        loc = next(iter(SHOPS_BY_LOCATION.keys()), 'nanded_city')

    try:
        shop = shops_collection.find_one({'id': int(shop_id)})
    except (ValueError, TypeError):
        shop = None

    if not shop:
        # Fallback: search by loc
        shop_list = SHOPS_BY_LOCATION.get(loc, next(iter(SHOPS_BY_LOCATION.values()), []))
        shop = shop_list[0] if shop_list else (ALL_SHOPS[0] if ALL_SHOPS else None)

    # Convert ObjectId to str if present
    if shop and '_id' in shop:
        shop = {k: (str(v) if k == '_id' else v) for k, v in shop.items()}

    return render_template('items.html', items=ITEMS, shop=shop, loc=loc)

# ── Place order (API) ─────────────────────────────────────────────────────────
@app.route('/api/place_order', methods=['POST'])
def place_order():
    if 'user' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'}), 401

    data   = request.json
    result = orders_collection.insert_one({
        'user':               session['user']['username'],
        'shop':               data.get('shop'),
        'items':              data.get('items', []),
        'total':              data.get('total', 0),
        'status':             'Pending',
        'timestamp':          datetime.datetime.utcnow(),
        'estimated_delivery': '30-45 minutes',
    })
    return jsonify({'success': True, 'order_id': str(result.inserted_id)})

# ── Distance API ──────────────────────────────────────────────────────────────
@app.route('/api/shops_by_distance')
def shops_by_distance():
    if 'user' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'}), 401

    loc = request.args.get('loc', '').lower().strip()
    if not loc or loc not in SHOPS_BY_LOCATION:
        loc = next(iter(SHOPS_BY_LOCATION.keys()), 'nanded_city')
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
            'message': 'Invalid file type. Allowed: PDF, XLSX, CSV, TXT, PNG, JPG, JPEG.'
        }), 400

    ext      = file.filename.rsplit('.', 1)[1].lower()
    safe_name = secure_filename(f"grocery_{uuid.uuid4().hex}_{file.filename}")
    save_path = os.path.join(app.config['UPLOAD_FOLDER'], safe_name)

    try:
        # Read the actual uploaded file to store in DB as binary
        file.seek(0)
        file_bytes = file.read()
        if not file_bytes or len(file_bytes) == 0:
            return jsonify({'success': False, 'message': 'Uploaded file is empty.'}), 400

        # Save to disk securely for direct download/viewing
        with open(save_path, 'wb') as f_disk:
            f_disk.write(file_bytes)

        # 1. Parse content depending on extension
        parsed_items = []
        if ext == 'pdf':
            parsed_items = parse_pdf_list(save_path)
        elif ext == 'xlsx':
            parsed_items = parse_excel_list(save_path)
        elif ext == 'csv':
            parsed_items = parse_csv_list(save_path)
        elif ext == 'txt':
            parsed_items = parse_txt_list(save_path)
        else:  # Image (PNG, JPG, JPEG)
            raw_text = ocr_image(save_path) or ''
            parsed_items = parse_text_lines(raw_text)

        warning_msg = "⚠ Some items could not be identified completely. Extracted valid items successfully. Please review and edit before placing your order."
        if not parsed_items:
            parsed_items = []

        # 2. Match items against database catalog
        extracted_names = [it['name'] for it in parsed_items]
        found_items, missing_names = match_items_in_catalogue(extracted_names)

        # Build list of items and compute total cost
        matched_items_list = []
        seen_ids = set()
        total_amount = 0
        qty_map = {it['name'].lower(): it['qty'] for it in parsed_items}

        for it in found_items:
            if it['id'] not in seen_ids:
                seen_ids.add(it['id'])
                qty_str = qty_map.get(it['name'].lower(), '1')
                
                # Extract numeric quantity to calculate amount
                qty_num = 1
                num_match = re.search(r'\d+', qty_str)
                if num_match:
                    try:
                        qty_num = int(num_match.group(0))
                    except ValueError:
                        qty_num = 1
                
                price = it['price']
                item_total = price * qty_num
                total_amount += item_total
                
                matched_items_list.append({
                    'id': it['id'],
                    'name': it['name'],
                    'price': price,
                    'unit': it['unit'],
                    'qty': qty_num,
                    'qty_str': qty_str,
                    'image': it['image']
                })

        # Keep unmatched items in list as custom items with price 0
        for name in missing_names:
            qty_str = qty_map.get(name.lower(), '1')
            matched_items_list.append({
                'id': f"custom_{uuid.uuid4().hex[:8]}",
                'name': name,
                'price': 0,
                'unit': '',
                'qty': qty_str,
                'qty_str': qty_str,
                'image': '/static/images/products/placeholder.png',
                'is_custom': True
            })

        # 3. Generate Order ID using MongoDB ObjectId for seamless tracking compatibility
        from bson.objectid import ObjectId
        order_obj_id = ObjectId()
        order_id = str(order_obj_id)

        # 4. Get Customer Details from Profile
        user = users_collection.find_one({'_id': ObjectId(session['user']['id'])})
        customer_name = user.get('delivery_name') or user.get('username') or session['user']['username']
        phone = user.get('mobile') or 'Not Provided'
        address = user.get('delivery_location') or 'Not Provided'
        if user.get('delivery_pincode'):
            address += f" (Pincode: {user.get('delivery_pincode')})"

        # 5. Get Shop Details
        shop_id = request.form.get('shop_id')
        shop_name = request.form.get('shop_name')
        shop = None
        if shop_id:
            try:
                shop = shops_collection.find_one({'id': int(shop_id)})
            except ValueError:
                pass
        if not shop and shop_name:
            shop = shops_collection.find_one({'name': shop_name})
        if not shop:
            shop = shops_collection.find_one({}) or {'name': 'Jilawar General Store', 'id': 1}

        # 6. Save in UploadedFiles collection (secure binary database storage)
        file_id = str(uuid.uuid4())
        uploaded_files_collection.insert_one({
            'FileID': file_id,
            'UserID': session['user']['id'],
            'FileName': file.filename,
            'FileType': ext,
            'FilePath': f"/static/uploads/{safe_name}",
            'FileSize': len(file_bytes),
            'UploadDate': datetime.datetime.utcnow(),
            'OrderID': order_id,
            'FileData': bson.Binary(file_bytes)
        })

        # 7. Save in OrderItems collection
        for parsed_item in parsed_items:
            order_items_collection.insert_one({
                'ItemID': str(uuid.uuid4()),
                'OrderID': order_id,
                'ProductName': parsed_item['name'],
                'Quantity': parsed_item['qty']
            })

        # 8. Save in Orders collection (incorporating standard and SQLite-compatible fields)
        order_doc = {
            'OrderID': order_id,
            'UserID': session['user']['id'],
            'ShopID': shop.get('id', 1),
            'OrderStatus': 'Pending',
            'TotalAmount': total_amount,
            'CreatedDate': datetime.datetime.utcnow(),
            
            '_id': order_obj_id,
            'user': session['user']['username'],
            'shop': shop.get('name', 'Jilawar General Store'),
            'items': matched_items_list,
            'total': total_amount,
            'status': 'Pending',
            'timestamp': datetime.datetime.utcnow(),
            'estimated_delivery': '30-45 minutes',
            
            'is_uploaded': True,
            'uploaded_file': file.filename,
            'uploaded_file_path': f"/static/uploads/{safe_name}",
            'customer_name': customer_name,
            'phone': phone,
            'address': address
        }
        orders_collection.insert_one(order_doc)

        return jsonify({
            'success': True,
            'order_id': order_id,
            'customer_name': customer_name,
            'phone': phone,
            'address': address,
            'total': total_amount,
            'found_count': len(found_items),
            'missing_count': len(missing_names),
            'items': matched_items_list,
            'warning': warning_msg
        })

    except Exception as e:
        return jsonify({'success': False, 'message': f'Processing error: {str(e)}'}), 500

    finally:
        # Clean up temp file
        try:
            if os.path.exists(save_path) and False: # Keep files for web downloads!
                pass
        except Exception:
            pass

# ── Update uploaded order items (API) ─────────────────────────────────────────
@app.route('/api/update_uploaded_order', methods=['POST'])
def update_uploaded_order():
    if 'user' not in session:
        return jsonify({'success': False, 'message': 'Please login first.'}), 401
    
    data = request.json
    order_id = data.get('order_id')
    updated_items = data.get('items', [])
    
    if not order_id:
        return jsonify({'success': False, 'message': 'Missing Order ID.'}), 400
        
    try:
        # Calculate new total amount based on updated items
        total_amount = 0
        for it in updated_items:
            price = 0
            try:
                price = float(it.get('price', 0))
            except (ValueError, TypeError):
                price = 0
            
            qty_str = str(it.get('qty_str') or it.get('qty') or '1')
            
            # Extract numeric quantity to calculate item total
            qty_num = 1
            num_match = re.search(r'\d+', qty_str)
            if num_match:
                try:
                    qty_num = int(num_match.group(0))
                except ValueError:
                    qty_num = 1
            
            total_amount += price * qty_num

        from bson.objectid import ObjectId
        # Update standard order document in Orders collection
        orders_collection.update_one(
            {'_id': ObjectId(order_id)},
            {'$set': {
                'items': updated_items,
                'total': total_amount,
                'TotalAmount': total_amount
            }}
        )
        
        # Update OrderItems collection (delete old items for this order and insert new ones)
        order_items_collection.delete_many({'OrderID': order_id})
        for it in updated_items:
            order_items_collection.insert_one({
                'ItemID': str(uuid.uuid4()),
                'OrderID': order_id,
                'ProductName': it.get('name'),
                'Quantity': str(it.get('qty_str') or it.get('qty') or '1')
            })
            
        return jsonify({'success': True, 'new_total': total_amount})
    except Exception as e:
        return jsonify({'success': False, 'message': f'Update error: {str(e)}'}), 500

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

# ── Update order status (owner API) ───────────────────────────────────────────
@app.route('/api/update_order_status', methods=['POST'])
def update_order_status():
    if 'user' not in session or session['user']['role'] != 'owner':
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403
    from bson.objectid import ObjectId
    data       = request.json
    order_id   = data.get('order_id')
    new_status = data.get('status')
    valid = ['Pending', 'Accepted', 'Rejected', 'Preparing', 'Out for Delivery', 'Delivered']
    if new_status not in valid:
        return jsonify({'success': False, 'message': 'Invalid status'}), 400
    try:
        orders_collection.update_one(
            {'_id': ObjectId(order_id)},
            {'$set': {'status': new_status, 'OrderStatus': new_status}}
        )
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

# ── Get order status (customer polling) ───────────────────────────────────────
@app.route('/api/order_status/<order_id>')
def order_status_api(order_id):
    if 'user' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'}), 401
    from bson.objectid import ObjectId
    try:
        order = orders_collection.find_one({'_id': ObjectId(order_id)})
        if not order:
            return jsonify({'success': False, 'message': 'Order not found'}), 404
        return jsonify({
            'success':            True,
            'status':             order.get('status', 'Pending'),
            'estimated_delivery': order.get('estimated_delivery', '30-45 minutes'),
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

# ── My orders page (customer) ─────────────────────────────────────────────────
@app.route('/my_orders')
def my_orders():
    if 'user' not in session:
        flash('Please login first.', 'error')
        return redirect(url_for('login'))
    if session['user']['role'] != 'customer':
        flash('This page is for customers only.', 'error')
        return redirect(url_for('home'))
    username   = session['user']['username']
    orders_raw = list(orders_collection.find({'user': username}).sort('timestamp', -1))
    orders = []
    for o in orders_raw:
        o['_id'] = str(o['_id'])
        if 'timestamp' in o and hasattr(o['timestamp'], 'strftime'):
            o['timestamp_str'] = o['timestamp'].strftime('%d %b %Y, %I:%M %p')
        else:
            o['timestamp_str'] = 'N/A'
        orders.append(o)
    return render_template('my_orders.html', orders=orders)

# ── Track order page (customer) ───────────────────────────────────────────────
@app.route('/track_order/<order_id>')
def track_order(order_id):
    if 'user' not in session:
        flash('Please login first.', 'error')
        return redirect(url_for('login'))
    from bson.objectid import ObjectId
    try:
        order = orders_collection.find_one({'_id': ObjectId(order_id)})
        if not order:
            flash('Order not found.', 'error')
            return redirect(url_for('my_orders'))
        order['_id'] = str(order['_id'])
        if 'timestamp' in order and hasattr(order['timestamp'], 'strftime'):
            order['timestamp_str'] = order['timestamp'].strftime('%d %b %Y, %I:%M %p')
        else:
            order['timestamp_str'] = 'N/A'
        return render_template('track_order.html', order=order)
    except Exception:
        flash('Invalid order ID.', 'error')
        return redirect(url_for('my_orders'))

# ── Shops map data API ────────────────────────────────────────────────────────
@app.route('/api/shops_map_data')
def shops_map_data():
    if 'user' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'}), 401
    loc = request.args.get('loc', '').lower().strip()
    if not loc or loc not in LOCATIONS or loc not in SHOPS_BY_LOCATION:
        return jsonify({'success': False, 'message': '❌ Location not found'}), 404
    location_info = LOCATIONS[loc]
    shop_list     = SHOPS_BY_LOCATION.get(loc, [])
    shops_data    = []
    for shop in shop_list:
        shops_data.append({
            'id':       shop['id'],
            'name':     shop['name'],
            'owner':    shop['owner'],
            'phone':    shop.get('phone', 'N/A'),
            'distance': shop.get('distance', 'N/A'),
            'rating':   shop['rating'],
            'status':   shop['status'],
            'lat':      shop.get('lat', location_info['lat']),
            'lng':      shop.get('lng', location_info['lng']),
        })
    return jsonify({
        'success':  True,
        'location': {'name': location_info['name'], 'lat': location_info['lat'], 'lng': location_info['lng']},
        'shops':    shops_data,
    })

# ── Run ───────────────────────────────────────────────────────────────────────
if __name__ == '__main__':
    app.run(debug=True)
