import os
import zipfile

def create_directory_structure():
    directories = [
        'ecommerce',
        'ecommerce/static/css',
        'ecommerce/static/js', 
        'ecommerce/static/img',
        'ecommerce/templates',
        'ecommerce/templates/partials'
    ]
    
    for directory in directories:
        os.makedirs(directory, exist_ok=True)
        print(f"📁 Created: {directory}")

files_content = {
    'ecommerce/app.py': '''from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from models import Product, User, Order
from bson.objectid import ObjectId
from werkzeug.security import generate_password_hash, check_password_hash
from config import Config
import time

app = Flask(__name__)
app.config.from_object(Config)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

product_model = Product()
user_model = User() 
order_model = Order()

class User(UserMixin):
    def __init__(self, user_data):
        self.id = str(user_data['_id'])
        self.email = user_data['email']
        self.name = user_data['name']
        self.is_admin = user_data.get('is_admin', False)

@login_manager.user_loader
def load_user(user_id):
    user_data = user_model.get_by_id(user_id)
    return User(user_data) if user_data else None

@app.context_processor
def inject_user():
    return dict(current_user=current_user)

@app.route('/')
def index():
    products = product_model.get_all(limit=12)
    return render_template('index.html', products=products)

@app.route('/search')
def search():
    query = request.args.get('q', '')
    products = product_model.search(query)
    return render_template('partials/products.html', products=products)

@app.route('/category/<category>')
def category_products(category):
    products = product_model.get_by_category(category)
    return render_template('partials/products.html', products=products)

@app.route('/product/<product_id>')
def product_detail(product_id):
    product = product_model.get_by_id(product_id)
    if not product:
        flash('المنتج غير موجود', 'error')
        return redirect(url_for('index'))
    
    related = product_model.get_related_products(product_id, product.get('category', ''))
    return render_template('product.html', product=product, related_products=related)

@app.route('/add_to_cart', methods=['POST'])
@login_required
def add_to_cart():
    product_id = request.form.get('product_id')
    quantity = int(request.form.get('quantity', 1))
    
    if 'cart' not in session:
        session['cart'] = []
    
    for item in session['cart']:
        if item['product_id'] == product_id:
            item['quantity'] += quantity
            session.modified = True
            flash('تم تحديث الكمية', 'success')
            return redirect(request.referrer or url_for('index'))
    
    session['cart'].append({'product_id': product_id, 'quantity': quantity})
    session.modified = True
    flash('تمت الإضافة إلى السلة', 'success')
    return redirect(request.referrer or url_for('index'))

@app.route('/cart')
@login_required
def cart():
    cart_items = []
    total = 0
    
    if 'cart' in session:
        for item in session['cart']:
            product = product_model.get_by_id(item['product_id'])
            if product:
                item_total = product['price'] * item['quantity']
                total += item_total
                cart_items.append({
                    'product': product,
                    'quantity': item['quantity'],
                    'total': item_total
                })
    
    return render_template('cart.html', cart_items=cart_items, total=total)

@app.route('/update_cart', methods=['POST'])
@login_required
def update_cart():
    product_id = request.form.get('product_id')
    quantity = int(request.form.get('quantity', 1))
    
    if 'cart' in session:
        for item in session['cart']:
            if item['product_id'] == product_id:
                if quantity <= 0:
                    session['cart'].remove(item)
                else:
                    item['quantity'] = quantity
                session.modified = True
                break
    
    return redirect(url_for('cart'))

@app.route('/remove_from_cart', methods=['POST'])
@login_required
def remove_from_cart():
    product_id = request.form.get('product_id')
    
    if 'cart' in session:
        session['cart'] = [item for item in session['cart'] if item['product_id'] != product_id]
        session.modified = True
    
    return redirect(url_for('cart'))

@app.route('/checkout', methods=['POST'])
@login_required
def checkout():
    if 'cart' not in session or not session['cart']:
        flash('السلة فارغة', 'error')
        return redirect(url_for('cart'))
    
    order_data = {
        'user_id': ObjectId(current_user.id),
        'items': session['cart'],
        'status': 'pending',
        'total': sum(product_model.get_by_id(item['product_id'])['price'] * item['quantity'] for item in session['cart'] if product_model.get_by_id(item['product_id'])),
        'created_at': time.time()
    }
    
    order_model.create(order_data)
    session['cart'] = []
    session.modified = True
    flash('تم إنشاء الطلب', 'success')
    return redirect(url_for('orders'))

@app.route('/orders')
@login_required
def orders():
    orders = order_model.get_by_user(current_user.id)
    return render_template('orders.html', orders=orders)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        user_data = user_model.get_by_email(email)
        if user_data and check_password_hash(user_data['password'], password):
            user = User(user_data)
            login_user(user)
            return redirect(url_for('index'))
        else:
            flash('بيانات الدخول غير صحيحة', 'error')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        password = request.form.get('password')
        
        if user_model.get_by_email(email):
            flash('البريد مستخدم مسبقاً', 'error')
            return render_template('register.html')
        
        user_model.create({
            'name': name,
            'email': email,
            'password': generate_password_hash(password),
            'is_admin': False,
            'created_at': time.time()
        })
        
        flash('تم إنشاء الحساب', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

@app.route('/admin')
@login_required
def admin():
    if not current_user.is_admin:
        flash('غير مصرح', 'error')
        return redirect(url_for('index'))
    
    products = product_model.get_all()
    orders = order_model.get_all()
    return render_template('admin.html', products=products, orders=orders)

@app.route('/admin/add_product', methods=['POST'])
@login_required
def add_product():
    if not current_user.is_admin:
        flash('غير مصرح', 'error')
        return redirect(url_for('index'))
    
    product_data = {
        'name': request.form.get('name'),
        'description': request.form.get('description'),
        'price': float(request.form.get('price')),
        'image_url': request.form.get('image_url') or 'https://via.placeholder.com/400',
        'category': request.form.get('category'),
        'created_at': time.time()
    }
    
    product_model.create(product_data)
    flash('تمت إضافة المنتج', 'success')
    return redirect(url_for('admin'))

@app.route('/admin/update_order_status', methods=['POST'])
@login_required
def update_order_status():
    if not current_user.is_admin:
        flash('غير مصرح', 'error')
        return redirect(url_for('index'))
    
    order_id = request.form.get('order_id')
    status = request.form.get('status')
    order_model.update_status(order_id, status)
    flash('تم تحديث الحالة', 'success')
    return redirect(url_for('admin'))

@app.before_first_request
def create_sample_data():
    if not user_model.get_by_email('admin@store.com'):
        user_model.create({
            'name': 'مدير النظام',
            'email': 'admin@store.com', 
            'password': generate_password_hash('admin123'),
            'is_admin': True,
            'created_at': time.time()
        })
    
    if not product_model.get_all(limit=1):
        sample_products = [
            {
                'name': 'هاتف ذكي',
                'description': 'هاتف ذكي حديث بكامرة مزدوجة',
                'price': 1999.99,
                'image_url': 'https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?ixlib=rb-4.0.3&auto=format&fit=crop&w=500&q=80',
                'category': 'electronics',
                'created_at': time.time()
            },
            {
                'name': 'لابتوب',
                'description': 'لابتوب قوي للمحترفين',
                'price': 4599.99,
                'image_url': 'https://images.unsplash.com/photo-1496181133206-80ce9b88a853?ixlib=rb-4.0.3&auto=format&fit=crop&w=500&q=80',
                'category': 'electronics', 
                'created_at': time.time()
            }
        ]
        for product in sample_products:
            product_model.create(product)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
''',

    'ecommerce/config.py': '''import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret-key-2024')
    MONGO_URI = os.getenv('MONGO_URI', 'mongodb://mongodb:27017/ecommerce')
    SESSION_TYPE = 'filesystem'
''',

    'ecommerce/models.py': '''from pymongo import MongoClient
from bson.objectid import ObjectId
import os
import time

class Database:
    def __init__(self):
        mongo_uri = os.getenv('MONGO_URI', 'mongodb://mongodb:27017/ecommerce')
        self.client = MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
        self.db = self.client['ecommerce']
        
    def get_collection(self, name):
        return self.db[name]

db = Database()

class Product:
    def __init__(self):
        self.collection = db.get_collection('products')
    
    def create(self, data):
        return self.collection.insert_one(data)
    
    def get_all(self, limit=None, skip=0):
        cursor = self.collection.find().sort('created_at', -1)
        if skip: cursor = cursor.skip(skip)
        if limit: cursor = cursor.limit(limit)
        return list(cursor)
    
    def get_by_id(self, product_id):
        try:
            return self.collection.find_one({'_id': ObjectId(product_id)})
        except:
            return None
    
    def search(self, query):
        return list(self.collection.find({
            '$or': [
                {'name': {'$regex': query, '$options': 'i'}},
                {'description': {'$regex': query, '$options': 'i'}}
            ]
        }))
    
    def get_by_category(self, category):
        return list(self.collection.find({'category': category}))
    
    def get_related_products(self, product_id, category, limit=4):
        return list(self.collection.find({
            '_id': {'$ne': ObjectId(product_id)},
            'category': category
        }).limit(limit))

class User:
    def __init__(self):
        self.collection = db.get_collection('users')
    
    def create(self, data):
        return self.collection.insert_one(data)
    
    def get_by_email(self, email):
        return self.collection.find_one({'email': email})
    
    def get_by_id(self, user_id):
        try:
            return self.collection.find_one({'_id': ObjectId(user_id)})
        except:
            return None

class Order:
    def __init__(self):
        self.collection = db.get_collection('orders')
    
    def create(self, data):
        return self.collection.insert_one(data)
    
    def get_by_user(self, user_id):
        try:
            return list(self.collection.find({'user_id': ObjectId(user_id)}).sort('created_at', -1))
        except:
            return []
    
    def get_all(self):
        return list(self.collection.find().sort('created_at', -1))
    
    def update_status(self, order_id, status):
        return self.collection.update_one(
            {'_id': ObjectId(order_id)},
            {'$set': {'status': status}}
        )
''',

    'ecommerce/requirements.txt': '''Flask==2.3.3
pymongo==4.5.0
python-dotenv==1.0.0
Flask-Login==0.6.3
gunicorn==21.2.0
''',

    'ecommerce/.env': '''MONGO_URI=mongodb://mongodb:27017/ecommerce
SECRET_KEY=super-secret-key-2024-change-in-production
''',

    'ecommerce/Dockerfile': '''FROM python:3.9-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 5000

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "app:app"]
''',

    'ecommerce/docker-compose.yml': '''version: '3.8'

services:
  web:
    build: .
    ports:
      - "5000:5000"
    depends_on:
      - mongodb
    environment:
      - MONGO_URI=mongodb://mongodb:27017/ecommerce
    restart: unless-stopped

  mongodb:
    image: mongo:4.4
    ports:
      - "27017:27017"
    volumes:
      - mongodb_data:/data/db
    restart: unless-stopped

volumes:
  mongodb_data:
''',

    'ecommerce/static/css/style.css': '''@import url('https://fonts.googleapis.com/css2?family=Tajawal:wght@300;400;500;700&display=swap');

:root {
    --primary: #2c3e50;
    --secondary: #3498db;
    --success: #27ae60;
    --danger: #e74c3c;
    --light: #ecf0f1;
    --dark: #2c3e50;
}

* {
    margin: 0;
    padding: 0;
    box-sizing: border-box;
}

body {
    font-family: 'Tajawal', sans-serif;
    background: #f8f9fa;
    color: #333;
    line-height: 1.6;
    direction: rtl;
}

header {
    background: var(--primary);
    color: white;
    padding: 1rem 0;
    position: sticky;
    top: 0;
    z-index: 1000;
}

nav {
    display: flex;
    justify-content: space-between;
    align-items: center;
    max-width: 1200px;
    margin: 0 auto;
    padding: 0 2rem;
}

.logo {
    font-size: 1.8rem;
    font-weight: bold;
    color: white;
    text-decoration: none;
}

.nav-links {
    display: flex;
    list-style: none;
    gap: 1.5rem;
}

.nav-links a {
    color: white;
    text-decoration: none;
    padding: 0.5rem 1rem;
    border-radius: 5px;
    transition: background 0.3s;
}

.nav-links a:hover {
    background: var(--secondary);
}

.cart-count {
    background: var(--danger);
    color: white;
    padding: 0.2rem 0.5rem;
    border-radius: 50%;
    font-size: 0.8rem;
    margin-right: 0.5rem;
}

.container {
    max-width: 1200px;
    margin: 2rem auto;
    padding: 0 2rem;
}

.hero-section {
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    color: white;
    padding: 4rem 0;
    border-radius: 0 0 50px 50px;
    margin-bottom: 3rem;
    text-align: center;
}

.hero-title {
    font-size: 3rem;
    margin-bottom: 1rem;
}

.hero-buttons {
    display: flex;
    gap: 1rem;
    justify-content: center;
    margin-top: 2rem;
}

.btn {
    display: inline-block;
    padding: 0.8rem 1.5rem;
    background: var(--secondary);
    color: white;
    text-decoration: none;
    border-radius: 8px;
    border: none;
    cursor: pointer;
    transition: all 0.3s;
}

.btn:hover {
    transform: translateY(-2px);
    box-shadow: 0 5px 15px rgba(0,0,0,0.2);
}

.btn-primary { background: var(--secondary); }
.btn-success { background: var(--success); }
.btn-danger { background: var(--danger); }

.products-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
    gap: 2rem;
    margin-top: 2rem;
}

.product-card {
    background: white;
    border-radius: 15px;
    overflow: hidden;
    box-shadow: 0 5px 15px rgba(0,0,0,0.1);
    transition: all 0.3s;
}

.product-card:hover {
    transform: translateY(-10px);
    box-shadow: 0 15px 30px rgba(0,0,0,0.15);
}

.product-image {
    width: 100%;
    height: 200px;
    object-fit: cover;
}

.product-info {
    padding: 1.5rem;
}

.product-price {
    color: var(--danger);
    font-size: 1.4rem;
    font-weight: bold;
    margin: 0.5rem 0;
}

.alert {
    padding: 1rem;
    margin: 1rem 0;
    border-radius: 8px;
}

.alert-success { background: #d4edda; color: #155724; }
.alert-error { background: #f8d7da; color: #721c24; }

.form-container {
    max-width: 500px;
    margin: 3rem auto;
    background: white;
    padding: 2rem;
    border-radius: 15px;
    box-shadow: 0 10px 30px rgba(0,0,0,0.1);
}

.form-group {
    margin-bottom: 1.5rem;
}

.form-control {
    width: 100%;
    padding: 0.8rem;
    border: 2px solid #e0e0e0;
    border-radius: 8px;
    font-size: 1rem;
    font-family: 'Tajawal';
}

.cart-table {
    width: 100%;
    border-collapse: collapse;
    background: white;
    border-radius: 10px;
    overflow: hidden;
    box-shadow: 0 5px 15px rgba(0,0,0,0.1);
}

.cart-table th,
.cart-table td {
    padding: 1rem;
    text-align: right;
    border-bottom: 1px solid #f0f0f0;
}

footer {
    background: var(--dark);
    color: white;
    text-align: center;
    padding: 2rem 0;
    margin-top: 5rem;
}

@media (max-width: 768px) {
    nav {
        flex-direction: column;
        gap: 1rem;
    }
    
    .hero-title {
        font-size: 2rem;
    }
    
    .products-grid {
        grid-template-columns: 1fr;
    }
}
''',

    'ecommerce/static/js/script.js': '''document.addEventListener('DOMContentLoaded', function() {
    // Auto-hide alerts
    setTimeout(() => {
        document.querySelectorAll('.alert').forEach(alert => {
            alert.style.display = 'none';
        });
    }, 5000);
    
    // Cart count update
    updateCartCount();
});

function updateCartCount() {
    const cartCounts = document.querySelectorAll('.cart-count');
    cartCounts.forEach(count => {
        if (count.textContent == '0') {
            count.style.display = 'none';
        }
    });
}

// Quantity controls
function increaseQuantity(inputId) {
    const input = document.getElementById(inputId);
    if (input && parseInt(input.value) < 10) {
        input.value = parseInt(input.value) + 1;
    }
}

function decreaseQuantity(inputId) {
    const input = document.getElementById(inputId);
    if (input && parseInt(input.value) > 1) {
        input.value = parseInt(input.value) - 1;
    }
}
''',

    'ecommerce/templates/base.html': '''<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{% block title %}متجر إلكتروني{% endblock %}</title>
    <link rel="stylesheet" href="{{ url_for('static', filename='css/style.css') }}">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css">
</head>
<body>
    <header>
        <nav>
            <a href="{{ url_for('index') }}" class="logo">
                <i class="fas fa-store"></i>
                متجرنا
            </a>
            
            <ul class="nav-links">
                <li><a href="{{ url_for('index') }}">الرئيسية</a></li>
                {% if current_user.is_authenticated %}
                    <li><a href="{{ url_for('cart') }}">
                        <i class="fas fa-shopping-cart"></i>
                        السلة <span class="cart-count">{{ session.cart|length if session.cart else 0 }}</span>
                    </a></li>
                    <li><a href="{{ url_for('orders') }}">طلباتي</a></li>
                    {% if current_user.is_admin %}
                        <li><a href="{{ url_for('admin') }}">لوحة التحكم</a></li>
                    {% endif %}
                    <li><a href="{{ url_for('logout') }}">تسجيل الخروج</a></li>
                {% else %}
                    <li><a href="{{ url_for('login') }}">تسجيل الدخول</a></li>
                    <li><a href="{{ url_for('register') }}">إنشاء حساب</a></li>
                {% endif %}
            </ul>
        </nav>
    </header>

    <main class="container">
        {% with messages = get_flashed_messages(with_categories=true) %}
            {% if messages %}
                {% for category, message in messages %}
                    <div class="alert alert-{{ category }}">
                        {{ message }}
                    </div>
                {% endfor %}
            {% endif %}
        {% endwith %}

        {% block content %}{% endblock %}
    </main>

    <footer>
        <p>&copy; 2024 متجر إلكتروني. جميع الحقوق محفوظة</p>
    </footer>

    <script src="{{ url_for('static', filename='js/script.js') }}"></script>
</body>
</html>
''',

    'ecommerce/templates/index.html': '''{% extends "base.html" %}

{% block content %}
<section class="hero-section">
    <div class="container">
        <h1 class="hero-title">مرحباً بك في متجرنا</h1>
        <p>أفضل المنتجات بأفضل الأسعار</p>
        <div class="hero-buttons">
            <a href="#products" class="btn btn-primary">تسوق الآن</a>
        </div>
    </div>
</section>

<section class="container" id="products">
    <h2 style="text-align: center; margin-bottom: 2rem;">المنتجات</h2>
    
    <div class="products-grid">
        {% for product in products %}
        <div class="product-card">
            <img src="{{ product.image_url }}" alt="{{ product.name }}" class="product-image">
            <div class="product-info">
                <h3>{{ product.name }}</h3>
                <p>{{ product.description[:100] }}...</p>
                <div class="product-price">{{ product.price }} ريال</div>
                
                <div style="display: flex; gap: 0.5rem; margin-top: 1rem;">
                    <a href="{{ url_for('product_detail', product_id=product._id) }}" class="btn" style="flex: 1;">
                        التفاصيل
                    </a>
                    {% if current_user.is_authenticated %}
                    <form method="POST" action="{{ url_for('add_to_cart') }}" style="flex: 1;">
                        <input type="hidden" name="product_id" value="{{ product._id }}">
                        <input type="hidden" name="quantity" value="1">
                        <button type="submit" class="btn btn-success" style="width: 100%;">
                            <i class="fas fa-cart-plus"></i>
                        </button>
                    </form>
                    {% endif %}
                </div>
            </div>
        </div>
        {% endfor %}
    </div>
</section>
{% endblock %}
''',

    'ecommerce/templates/product.html': '''{% extends "base.html" %}

{% block content %}
<div class="container">
    <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 3rem; margin: 2rem 0;">
        <div>
            <img src="{{ product.image_url }}" alt="{{ product.name }}" style="width: 100%; border-radius: 15px;">
        </div>
        
        <div>
            <h1>{{ product.name }}</h1>
            <p style="color: #666; margin: 1rem 0;">{{ product.category }}</p>
            <div class="product-price" style="font-size: 2rem;">{{ product.price }} ريال</div>
            <p style="margin: 1.5rem 0;">{{ product.description }}</p>
            
            {% if current_user.is_authenticated %}
            <form method="POST" action="{{ url_for('add_to_cart') }}">
                <input type="hidden" name="product_id" value="{{ product._id }}">
                <div style="display: flex; gap: 1rem; margin: 2rem 0;">
                    <div style="display: flex; align-items: center; gap: 0.5rem;">
                        <button type="button" onclick="decreaseQuantity('quantity')">-</button>
                        <input type="number" id="quantity" name="quantity" value="1" min="1" max="10" style="width: 60px; text-align: center;">
                        <button type="button" onclick="increaseQuantity('quantity')">+</button>
                    </div>
                    <button type="submit" class="btn btn-success" style="flex: 1;">
                        <i class="fas fa-cart-plus"></i>
                        أضف إلى السلة
                    </button>
                </div>
            </form>
            {% else %}
            <p>يرجى <a href="{{ url_for('login') }}">تسجيل الدخول</a> لإضافة المنتج إلى السلة</p>
            {% endif %}
        </div>
    </div>
    
    {% if related_products %}
    <div style="margin-top: 4rem;">
        <h2>منتجات مشابهة</h2>
        <div class="products-grid">
            {% for product in related_products %}
            <div class="product-card">
                <img src="{{ product.image_url }}" alt="{{ product.name }}" class="product-image">
                <div class="product-info">
                    <h3>{{ product.name }}</h3>
                    <div class="product-price">{{ product.price }} ريال</div>
                    <a href="{{ url_for('product_detail', product_id=product._id) }}" class="btn" style="width: 100%; margin-top: 1rem;">
                        التفاصيل
                    </a>
                </div>
            </div>
            {% endfor %}
        </div>
    </div>
    {% endif %}
</div>
{% endblock %}
''',

    'ecommerce/templates/cart.html': '''{% extends "base.html" %}

{% block content %}
<div class="container">
    <h1>سلة التسوق</h1>
    
    {% if cart_items %}
    <table class="cart-table">
        <thead>
            <tr>
                <th>المنتج</th>
                <th>السعر</th>
                <th>الكمية</th>
                <th>المجموع</th>
                <th>الإجراءات</th>
            </tr>
        </thead>
        <tbody>
            {% for item in cart_items %}
            <tr>
                <td>
                    <div style="display: flex; align-items: center; gap: 1rem;">
                        <img src="{{ item.product.image_url }}" style="width: 60px; height: 60px; object-fit: cover; border-radius: 8px;">
                        <div>
                            <strong>{{ item.product.name }}</strong>
                        </div>
                    </div>
                </td>
                <td>{{ item.product.price }} ريال</td>
                <td>
                    <form method="POST" action="{{ url_for('update_cart') }}" style="display: flex; align-items: center; gap: 0.5rem;">
                        <input type="hidden" name="product_id" value="{{ item.product._id }}">
                        <input type="number" name="quantity" value="{{ item.quantity }}" min="1" max="10" style="width: 60px;">
                        <button type="submit" class="btn btn-sm">تحديث</button>
                    </form>
                </td>
                <td>{{ item.total }} ريال</td>
                <td>
                    <form method="POST" action="{{ url_for('remove_from_cart') }}">
                        <input type="hidden" name="product_id" value="{{ item.product._id }}">
                        <button type="submit" class="btn btn-danger btn-sm">
                            <i class="fas fa-trash"></i>
                        </button>
                    </form>
                </td>
            </tr>
            {% endfor %}
        </tbody>
    </table>
    
    <div style="text-align: left; margin-top: 2rem;">
        <h2>الإجمالي: {{ total }} ريال</h2>
        <form method="POST" action="{{ url_for('checkout') }}" style="margin-top: 1rem;">
            <button type="submit" class="btn btn-success btn-lg">
                <i class="fas fa-credit-card"></i>
                إتمام الشراء
            </button>
        </form>
    </div>
    {% else %}
    <div style="text-align: center; padding: 4rem 0;">
        <i class="fas fa-shopping-cart" style="font-size: 4rem; color: #ccc; margin-bottom: 1rem;"></i>
        <h3>سلة التسوق فارغة</h3>
        <p>لم تقم بإضافة أي منتجات بعد</p>
        <a href="{{ url_for('index') }}" class="btn btn-primary" style="margin-top: 1rem;">تسوق الآن</a>
    </div>
    {% endif %}
</div>
{% endblock %}
''',

    'ecommerce/templates/login.html': '''{% extends "base.html" %}

{% block content %}
<div class="form-container">
    <h1 style="text-align: center; margin-bottom: 2rem;">تسجيل الدخول</h1>
    
    <form method="POST">
        <div class="form-group">
            <label>البريد الإلكتروني:</label>
            <input type="email" name="email" class="form-control" required>
        </div>
        
        <div class="form-group">
            <label>كلمة المرور:</label>
            <input type="password" name="password" class="form-control" required>
        </div>
        
        <button type="submit" class="btn btn-primary" style="width: 100%;">تسجيل الدخول</button>
    </form>
    
    <p style="text-align: center; margin-top: 1.5rem;">
        ليس لديك حساب؟ <a href="{{ url_for('register') }}">إنشاء حساب جديد</a>
    </p>
</div>
{% endblock %}
''',

    'ecommerce/templates/register.html': '''{% extends "base.html" %}

{% block content %}
<div class="form-container">
    <h1 style="text-align: center; margin-bottom: 2rem;">إنشاء حساب جديد</h1>
    
    <form method="POST">
        <div class="form-group">
            <label>الاسم:</label>
            <input type="text" name="name" class="form-control" required>
        </div>
        
        <div class="form-group">
            <label>البريد الإلكتروني:</label>
            <input type="email" name="email" class="form-control" required>
        </div>
        
        <div class="form-group">
            <label>كلمة المرور:</label>
            <input type="password" name="password" class="form-control" required>
        </div>
        
        <button type="submit" class="btn btn-primary" style="width: 100%;">إنشاء الحساب</button>
    </form>
    
    <p style="text-align: center; margin-top: 1.5rem;">
        لديك حساب بالفعل؟ <a href="{{ url_for('login') }}">تسجيل الدخول</a>
    </p>
</div>
{% endblock %}
''',

    'ecommerce/templates/orders.html': '''{% extends "base.html" %}

{% block content %}
<div class="container">
    <h1>طلباتي</h1>
    
    {% if orders %}
        {% for order in orders %}
        <div style="background: white; padding: 1.5rem; border-radius: 10px; margin-bottom: 1rem; box-shadow: 0 2px 10px rgba(0,0,0,0.1);">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem;">
                <h3>طلب #{{ order._id }}</h3>
                <span style="background: #e3f2fd; color: #1976d2; padding: 0.3rem 0.8rem; border-radius: 15px; font-size: 0.9rem;">
                    {{ order.status }}
                </span>
            </div>
            
            <div style="color: #666; margin-bottom: 1rem;">
                الإجمالي: {{ order.total }} ريال
            </div>
            
            <div>
                <strong>المنتجات:</strong>
                {% for item in order.items %}
                    {% set product = product_model.get_by_id(item.product_id) %}
                    {% if product %}
                    <div style="display: flex; justify-content: space-between; margin-top: 0.5rem;">
                        <span>{{ product.name }} ({{ item.quantity }})</span>
                        <span>{{ product.price * item.quantity }} ريال</span>
                    </div>
                    {% endif %}
                {% endfor %}
            </div>
        </div>
        {% endfor %}
    {% else %}
    <div style="text-align: center; padding: 4rem 0;">
        <i class="fas fa-receipt" style="font-size: 4rem; color: #ccc; margin-bottom: 1rem;"></i>
        <h3>لا توجد طلبات</h3>
        <a href="{{ url_for('index') }}" class="btn btn-primary" style="margin-top: 1rem;">تسوق الآن</a>
    </div>
    {% endif %}
</div>
{% endblock %}
''',

    'ecommerce/templates/admin.html': '''{% extends "base.html" %}

{% block content %}
<div class="container">
    <h1>لوحة التحكم</h1>
    
    <div style="background: white; padding: 2rem; border-radius: 10px; margin: 2rem 0;">
        <h2>إضافة منتج جديد</h2>
        <form method="POST" action="{{ url_for('add_product') }}">
            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 1rem; margin-bottom: 1rem;">
                <div class="form-group">
                    <label>اسم المنتج:</label>
                    <input type="text" name="name" class="form-control" required>
                </div>
                <div class="form-group">
                    <label>الفئة:</label>
                    <input type="text" name="category" class="form-control" required>
                </div>
            </div>
            
            <div class="form-group">
                <label>الوصف:</label>
                <textarea name="description" class="form-control" rows="3" required></textarea>
            </div>
            
            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 1rem; margin-bottom: 1rem;">
                <div class="form-group">
                    <label>السعر:</label>
                    <input type="number" name="price" step="0.01" class="form-control" required>
                </div>
                <div class="form-group">
                    <label>رابط الصورة:</label>
                    <input type="url" name="image_url" class="form-control">
                </div>
            </div>
            
            <button type="submit" class="btn btn-success">إضافة المنتج</button>
        </form>
    </div>
    
    <div style="background: white; padding: 2rem; border-radius: 10px; margin: 2rem 0;">
        <h2>الطلبات</h2>
        {% if orders %}
            {% for order in orders %}
            <div style="border: 1px solid #eee; padding: 1rem; margin-bottom: 1rem; border-radius: 8px;">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <div>
                        <strong>طلب #{{ order._id }}</strong>
                        <div style="color: #666; font-size: 0.9rem;">المستخدم: {{ order.user_id }}</div>
                    </div>
                    <form method="POST" action="{{ url_for('update_order_status') }}">
                        <input type="hidden" name="order_id" value="{{ order._id }}">
                        <select name="status" style="padding: 0.5rem; border-radius: 5px; border: 1px solid #ddd;">
                            <option value="pending" {% if order.status=='pending' %}selected{% endif %}>قيد الانتظار</option>
                            <option value="processing" {% if order.status=='processing' %}selected{% endif %}>قيد المعالجة</option>
                            <option value="shipped" {% if order.status=='shipped' %}selected{% endif %}>تم الشحن</option>
                            <option value="delivered" {% if order.status=='delivered' %}selected{% endif %}>تم التوصيل</option>
                        </select>
                        <button type="submit" class="btn btn-primary btn-sm">تحديث</button>
                    </form>
                </div>
                <div style="margin-top: 0.5rem;">
                    <strong>الإجمالي: {{ order.total }} ريال</strong>
                </div>
            </div>
            {% endfor %}
        {% else %}
            <p>لا توجد طلبات</p>
        {% endif %}
    </div>
</div>
{% endblock %}
'''
}

def create_files():
    for file_path, content in files_content.items():
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"✅ {file_path}")

def create_zip():
    with zipfile.ZipFile('ecommerce_project.zip', 'w', zipfile.ZIP_DEFLATED) as zipf:
        for root, dirs, files in os.walk('ecommerce'):
            for file in files:
                file_path = os.path.join(root, file)
                arcname = os.path.relpath(file_path, 'ecommerce')
                zipf.write(file_path, arcname)
    print("✅ ecommerce_project.zip")

def main():
    print("🚀 Creating Ecommerce Project...")
    create_directory_structure()
    create_files()
    create_zip()
    
    print("\n🎉 Project Created Successfully!")
    print("\n📦 To run with Docker:")
    print("   cd ecommerce")
    print("   docker-compose up -d")
    print("   Open: http://localhost:5000")
    print("\n👤 Admin Login:")
    print("   Email: admin@store.com")
    print("   Password: admin123")

if __name__ == "__main__":
    main()
