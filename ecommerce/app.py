from flask import Flask, render_template, request, redirect, url_for, session, flash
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
    
    total_amount = 0
    for item in session['cart']:
        product = product_model.get_by_id(item['product_id'])
        if product:
            total_amount += product['price'] * item['quantity']
    
    order_data = {
        'user_id': ObjectId(current_user.id),
        'items': session['cart'],
        'status': 'pending',
        'total': total_amount,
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
    return render_template('orders.html', orders=orders, product_model=product_model)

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

def create_sample_data():
    try:
        # Create admin user if not exists
        if not user_model.get_by_email('admin@store.com'):
            user_model.create({
                'name': 'مدير النظام',
                'email': 'admin@store.com', 
                'password': generate_password_hash('admin123'),
                'is_admin': True,
                'created_at': time.time()
            })
            print("✅ Admin user created")
        
        # Create sample products if none exist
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
                },
                {
                    'name': 'كتاب برمجة',
                    'description': 'كتاب شامل لتعلم البرمجة',
                    'price': 89.99,
                    'image_url': 'https://images.unsplash.com/photo-1544947950-fa07a98d237f?ixlib=rb-4.0.3&auto=format&fit=crop&w=500&q=80',
                    'category': 'books',
                    'created_at': time.time()
                }
            ]
            for product in sample_products:
                product_model.create(product)
            print("✅ Sample products created")
                
    except Exception as e:
        print(f"❌ Error creating sample data: {e}")

# Initialize sample data when app starts
with app.app_context():
    create_sample_data()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
