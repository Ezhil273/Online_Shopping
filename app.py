from flask import Flask,render_template,request,redirect,url_for,flash,session
from flask_mysqldb import MySQL
from flask_bcrypt import Bcrypt
from flask_login import login_required
import MySQLdb.cursors
import os,re,time
from decimal import Decimal
from werkzeug.utils import secure_filename

#-------App Config----------
app=Flask(__name__)
app.secret_key="ezhil_secret_key"
app.config['UPLOAD_FOLDER']='static/images/'

#----------Mysql configuration
app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = 'Ezhil@273'
app.config['MYSQL_DB']='onlineshopping'
mysql=MySQL(app)
bcrypt=Bcrypt(app)

#-----Upload folder-----
app.config['PRODUCT_UPLOADS'] = os.path.join(app.root_path, 'static/images/products')
os.makedirs(app.config['PRODUCT_UPLOADS'], exist_ok=True)
ALLOWED_EXTENSIONS = {'png','jpg','jpeg','gif'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.',1)[1].lower() in ALLOWED_EXTENSIONS

##----------------Helper--------------
def role_required(allowed_roles):
    def decorator(fn):
        def wrapper(*args, **kwargs):
            if 'loggedin' not in session:
                flash('Login required','warning')
                return redirect(url_for('login'))
            if session['role'] not in allowed_roles:
                flash('Access forbidden','danger')
                return redirect(url_for('home'))
            return fn(*args, **kwargs)
        wrapper.__name__ = fn.__name__
        return wrapper
    return decorator

def owns_resource(table, id_field, resource_id):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute(f"SELECT * FROM {table} WHERE {id_field}=%s", (resource_id,))
    resource = cursor.fetchone()
    cursor.close()
    if not resource:
        return False, None
    return resource['seller_id'] == session['user_id'], resource

##---------Routes--------
@app.route('/redirect_dashboard')
def redirect_dashboard():
    if 'loggedin' not in session:
        flash("Please log in first!", "warning")
        return redirect(url_for('login'))  

    role = session.get('role')
    if role == 'seller':
        return redirect(url_for('seller_dashboard'))
    elif role == 'customer':
        return redirect(url_for('customer_dashboard'))
    elif role == 'admin':
        return redirect(url_for('admin_dashboard'))
    else:
        flash("Unknown role, contact admin", "danger")
        return redirect(url_for('login'))

##-----Home Page---------
@app.route('/')
def home():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT * FROM products ORDER BY created_at DESC")
    products = cursor.fetchall()
    return render_template('home.html', products=products)

@app.route('/register', methods=['GET','POST'])
def register():
    if request.method=='POST':
        username = request.form['username'].strip()
        email = request.form['email'].strip().lower()
        password = request.form['password']
        role = request.form.get('role','customer')
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        errors = []

        # Check if email already exists
        cursor.execute("SELECT * FROM users WHERE email=%s",(email,))
        if cursor.fetchone():
            errors.append('Email already exists.')

        # Email validation
        if '@' not in email or '.' not in email:
            errors.append("Email must contain '@' and a valid domain like '.com'")

        # Password validations
        if len(password) < 8:
            errors.append("Password must be at least 8 characters")
        if not re.search(r'[A-Z]', password):
            errors.append("Password must contain at least one uppercase letter")
        if not re.search(r'[0-9]', password):
            errors.append("Password must contain at least one number")
        if not re.search(r'[\W_]', password):
            errors.append("Password must contain at least one special character")

        # Admin restriction
        if role=='admin':
            cursor.execute("SELECT * FROM users WHERE role='admin'")
            if cursor.fetchone():
                errors.append('Admin already exists! Only 1 admin allowed.')

        # If there are any errors, flash all of them
        if errors:
            for e in errors:
                flash(e, 'danger')
            return redirect(url_for('register'))

        # If all validations pass, insert user
        hashed = bcrypt.generate_password_hash(password).decode('utf-8')
        cursor.execute("INSERT INTO users(username,email,password,role) VALUES(%s,%s,%s,%s)",
                       (username,email,hashed,role))
        mysql.connection.commit()
        flash('Registered successfully! Login now.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')

#-----------Login----------------
@app.route('/login',methods=['GET','POST'])
def login():
    if request.method=='POST':
        email=request.form['email'].strip().lower()
        password=request.form['password']
        cursor=mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute("SELECT * FROM users WHERE email=%s",(email,))
        user=cursor.fetchone()
        if not user:
            flash('No acct found with this email.So Kindly register and log in','warning')
        elif not bcrypt.check_password_hash(user['password'],password):
            flash('Incorrect password.Try again buddy','danger')
        else:
            session['loggedin']=True
            session['user_id']=user['user_id']
            session['username']=user['username']
            session['role']=user['role']
            flash(f"Welcome {user['username']}",'success')
            if user['role']=='admin':
                return redirect(url_for('admin_dashboard'))
            elif user['role']=='seller':
                return redirect(url_for('seller_dashboard'))
            else:
                return redirect(url_for('customer_dashboard'))
    return render_template('login.html')

##------Logout--------
@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out','info')
    return redirect(url_for('home'))
    # # return render_template("logout.html")
    # return redirect("https://www.google.com")

##----------Dashboards-------------
# ---------------- ADMIN DASHBOARD / ADD PRODUCT ----------------
@app.route('/admin', methods=['GET', 'POST'])
@role_required(['admin'])
def admin_dashboard():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    if request.method == 'POST':
        # Handle adding new product
        name = request.form['name']
        description = request.form['description']
        price = request.form['price']
        quantity = request.form['quantity']
        image = request.files.get('image')

        if image and image.filename != '':
            image_path = image.filename
            image.save(os.path.join(app.static_folder, 'images/products', image.filename))
        else:
            image_path = None

        cursor.execute("""
            INSERT INTO products (name, description, price, quantity, image_path, seller_id)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (name, description, price, quantity, image_path, None))  # Admin is seller, so seller_id=None

        mysql.connection.commit()
        flash('Product added successfully', 'success')
        cursor.close()
        return redirect(url_for('admin_dashboard'))

    cursor.close()
    return render_template('admin_dashboard.html')

# ---------------- USER ACTIONS ----------------
@app.route('/admin/user/update/<int:uid>', methods=['POST'])
@role_required(['admin'])
def update_user(uid):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT * FROM users WHERE user_id=%s", (uid,))
    current_user = cursor.fetchone()

    # Prevent updating admin
    if current_user['role'] == 'admin':
        flash("Admin account cannot be updated!", "danger")
        cursor.close()
        return redirect(url_for('admin_dashboard', section='users'))

    # Get form data
    username = request.form['username']
    email = request.form['email'].strip().lower()
    role = request.form['role']

    # Check if no changes made
    if current_user['username'] == username and current_user['email'] == email and current_user['role'] == role:
        flash('No changes made', 'info')
        cursor.close()
        return redirect(url_for('admin_dashboard', section='users'))

    # Ensure only one admin exists (for other users)
    if role == 'admin':
        cursor.execute("SELECT * FROM users WHERE role='admin'")
        if cursor.fetchone():
            flash('Another admin already exists! Only 1 admin allowed.', 'danger')
            cursor.close()
            return redirect(url_for('admin_dashboard', section='users'))

    # Update user
    cursor.execute("UPDATE users SET username=%s, email=%s, role=%s WHERE user_id=%s",
                   (username, email, role, uid))
    mysql.connection.commit()
    cursor.close()
    flash('User updated successfully', 'success')
    return redirect(url_for('admin_users', section='users'))

@app.route('/admin/user/delete/<int:uid>')
@role_required(['admin'])
def delete_user(uid):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT * FROM users WHERE user_id=%s", (uid,))
    user = cursor.fetchone()

    # Prevent deleting admin
    if user['role'] == 'admin':
        flash("Admin account cannot be deleted!", "danger")
        cursor.close()
        return redirect(url_for('admin_dashboard', section='users'))

    # Delete user's orders, cart, wishlist
    cursor.execute("DELETE FROM order_items WHERE order_id IN (SELECT order_id FROM orders WHERE user_id=%s)", (uid,))
    cursor.execute("DELETE FROM orders WHERE user_id=%s", (uid,))
    cursor.execute("DELETE FROM wishlist WHERE user_id=%s", (uid,))
    cursor.execute("DELETE FROM cart WHERE user_id=%s", (uid,))
    cursor.execute("DELETE FROM users WHERE user_id=%s", (uid,))
    mysql.connection.commit()
    cursor.close()
    flash('User deleted successfully', 'success')
    return redirect(url_for('admin_users', section='users'))

@app.route('/admin/users')
@role_required(['admin'])
def admin_users():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT * FROM users ORDER BY user_id DESC")
    users = cursor.fetchall()
    cursor.close()
    return render_template('admin_users.html', users=users)

# ---------------- PRODUCT ACTIONS ----------------
@app.route('/admin/product/edit/<int:pid>', methods=['POST'])
@role_required(['admin'])
def admin_edit_product(pid):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    # Fetch current product
    cursor.execute("SELECT * FROM products WHERE product_id=%s", (pid,))
    product = cursor.fetchone()

    # Get form data
    name = request.form['name']
    description = request.form['description']
    price = request.form['price']
    quantity = request.form['quantity']
    image = request.files.get('image')

    # Update image if uploaded
    if image and image.filename != '':
        image_path = 'images/products/' + image.filename
        image.save(os.path.join(app.static_folder, 'images/products', image.filename))
        cursor.execute("""UPDATE products SET name=%s, description=%s, price=%s, quantity=%s, image_path=%s 
                          WHERE product_id=%s""",
                       (name, description, price, quantity, image.filename, pid))
    else:
        cursor.execute("""UPDATE products SET name=%s, description=%s, price=%s, quantity=%s 
                          WHERE product_id=%s""",
                       (name, description, price, quantity, pid))

    mysql.connection.commit()
    cursor.close()
    flash('Product updated successfully', 'success')
    return redirect(url_for('admin_products'))


@app.route('/admin/product/delete/<int:pid>')
@role_required(['admin'])
def admin_delete_product(pid):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    # Optional: delete image file from static/images/products
    cursor.execute("DELETE FROM products WHERE product_id=%s", (pid,))
    mysql.connection.commit()
    cursor.close()
    flash('Product deleted successfully', 'success')
    return redirect(url_for('admin_products'))

# ---------------- ADMIN PRODUCT MANAGEMENT PAGE ----------------
@app.route('/admin/products')
@role_required(['admin'])
def admin_products():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("""
        SELECT p.*, u.username AS seller_name
        FROM products p
        LEFT JOIN users u ON p.seller_id = u.user_id
        ORDER BY p.created_at DESC
    """)
    products = cursor.fetchall()
    cursor.close()
    return render_template('admin_products.html', products=products)

# ---------------- ADMIN ORDERS PAGE ----------------
@app.route('/admin/orders')
@role_required(['admin'])
def admin_orders():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    # Fetch all order items with order info
    cursor.execute("""
        SELECT o.order_id, o.total_amount, o.status, o.created_at,
               u.username,
               p.name AS product_name, oi.quantity
        FROM orders o
        JOIN users u ON o.user_id = u.user_id
        JOIN order_items oi ON o.order_id = oi.order_id
        JOIN products p ON oi.product_id = p.product_id
        ORDER BY o.order_id DESC
    """)
    rows = cursor.fetchall()
    cursor.close()

    # Group products by order
    orders = {}
    for row in rows:
        oid = row['order_id']
        if oid not in orders:
            orders[oid] = {
                'order_id': oid,
                'username': row['username'],
                'total_amount': row['total_amount'],
                'status': row['status'],
                'created_at': row['created_at'],
                'products': []
            }
        orders[oid]['products'].append({
            'name': row['product_name'],
            'quantity': row['quantity']
        })

    return render_template('admin_orders.html', orders=orders.values())

@app.route('/admin/orders/update/<int:oid>', methods=['POST'])
@role_required(['admin'])
def admin_update_order(oid):
    cursor = mysql.connection.cursor()
    new_status = request.form['status']
    cursor.execute("UPDATE orders SET status=%s WHERE order_id=%s", (new_status, oid))
    mysql.connection.commit()
    cursor.close()
    flash('Order status updated successfully', 'success')
    return redirect(url_for('admin_orders'))

@app.route('/admin/orders/delete/<int:oid>')
@role_required(['admin'])
def admin_delete_order(oid):
    cursor = mysql.connection.cursor()
    cursor.execute("DELETE FROM orders WHERE order_id=%s", (oid,))
    mysql.connection.commit()
    cursor.close()
    flash('Order deleted successfully', 'danger')
    return redirect(url_for('admin_orders'))

# ---------------- SELLER DASHBOARD ------------
@app.route('/seller')
@role_required(['seller'])
def seller_dashboard():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("""
        SELECT *
        FROM products
        WHERE seller_id = %s
        ORDER BY created_at DESC
    """, (session['user_id'],))
    products = cursor.fetchall()
    cursor.close()
    return render_template('seller_dashboard.html', products=products)

# Customer Dashboard
@app.route('/customer/dashboard')
@role_required(['customer'])
def customer_dashboard():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT * FROM products")
    products = cursor.fetchall()
    cursor.close()
    return render_template('customer_dashboard.html', products=products)

# Customer Orders
@app.route('/customer/orders')
@role_required(['customer'])
def customer_orders():
    user_id = session.get('user_id')
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    # Fetch all orders for the user
    cursor.execute("""
        SELECT o.order_id, o.created_at AS order_date, o.status
        FROM orders o
        WHERE o.user_id = %s
        ORDER BY o.created_at DESC
    """, (user_id,))
    orders = cursor.fetchall()

    # Fetch all products for each order
    for order in orders:
        cursor.execute("""
            SELECT p.name AS product_name, p.image_path, oi.quantity, oi.price,
                   (oi.quantity * oi.price) AS subtotal
            FROM order_items oi
            JOIN products p ON oi.product_id = p.product_id
            WHERE oi.order_id = %s
        """, (order['order_id'],))
        order['items'] = cursor.fetchall()
        order['total_amount'] = sum(item['subtotal'] for item in order['items'])

    cursor.close()
    return render_template('customer_orders.html', orders=orders)

# Optional: Datetime format filter
@app.template_filter('datetimeformat')
def datetimeformat(value, format='%Y-%m-%d %H:%M'):
    return value.strftime(format) if value else ''

##-------------Product-------#  
@app.route('/add_product', methods=['POST'])
@role_required(['seller', 'admin'])
def add_product():
    name = request.form['name'].strip()
    description = request.form['description']
    price = request.form['price']
    quantity = request.form['quantity']
    image = request.files.get('image')

    if not image or image.filename == '':
        flash("❌ Please select an image file!", "danger")
        return redirect(url_for('admin_dashboard') if session['role'] == 'admin' else url_for('seller_dashboard'))

    if not allowed_file(image.filename):
        flash("❌ Invalid image type! Only PNG, JPG, JPEG, GIF allowed.", "danger")
        return redirect(url_for('admin_dashboard') if session['role'] == 'admin' else url_for('seller_dashboard'))
    image_filename = secure_filename(image.filename)
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    # ---- Duplicate Check (Name or Image already used) ----
    cursor.execute("""
        SELECT * FROM products
        WHERE name = %s OR image_path = %s
    """, (name, image_filename))
    existing = cursor.fetchone()

    if existing:
        if existing['name'] == name:
            flash(f"⚠️ Product name '{name}' already exists!", 'danger')
        elif existing['image_path'] == image_filename:
            flash(f"⚠️ Image '{image_filename}' already used for another product!", 'danger')
        cursor.close()
        return redirect(url_for('admin_dashboard') if session['role'] == 'admin' else url_for('seller_dashboard'))

    # ---- Save Image (avoid overwriting) ----
    save_path = os.path.join(app.config['PRODUCT_UPLOADS'], image_filename)
    counter = 1
    while os.path.exists(save_path):
        name_part, ext = os.path.splitext(image_filename)
        image_filename = f"{name_part}_{counter}{ext}"
        save_path = os.path.join(app.config['PRODUCT_UPLOADS'], image_filename)
        counter += 1
    image.save(save_path)
    # ---- Insert Product ----
    try:
        cursor.execute("""
            INSERT INTO products (name, description, price, quantity, image_path, seller_id, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, NOW())
        """, (name, description, price, quantity, image_filename, session['user_id']))
        mysql.connection.commit()
        flash('✅ Product added successfully!', 'success')
    except Exception as e:
        mysql.connection.rollback()
        flash(f"❌ Error adding product: {str(e)}", 'danger')
    finally:
        cursor.close()
    return redirect(url_for('admin_dashboard') if session['role'] == 'admin' else url_for('seller_dashboard'))

# ---------------- Edit Product ----------------
@app.route('/product/edit/<int:pid>', methods=['POST'])
@role_required(['seller', 'admin'])
def edit_product(pid):
    owns, product = owns_resource('products', 'product_id', pid)

    # Restrict seller if not the owner
    if session['role'] == 'seller' and not owns:
        flash("You cannot edit this product!", "danger")
        return redirect(url_for('seller_dashboard'))

    # 1️⃣ Get form data safely
    name = request.form['name'].strip()
    description = request.form['description'].strip()

    try:
        price = Decimal(request.form['price'])
        quantity = int(request.form['quantity'])
    except:
        flash("⚠️ Invalid price or quantity format!", "danger")
        return redirect(url_for(f"{session['role']}_dashboard"))

    image = request.files.get('image')

    # Use old image by default
    image_filename = product['image_path']

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    # 2️⃣ Check for duplicate product name (excluding current product)
    cursor.execute("""
        SELECT * FROM products
        WHERE name = %s AND product_id != %s
    """, (name, pid))
    existing_name = cursor.fetchone()
    if existing_name:
        flash(f"⚠️ Product name '{name}' already exists!", "danger")
        cursor.close()
        return redirect(url_for(f"{session['role']}_dashboard"))

    # 3️⃣ Handle new image upload (if provided)
    if image and image.filename and allowed_file(image.filename):
        # Delete old image (if not placeholder)
        old_image_path = os.path.join(app.config['PRODUCT_UPLOADS'], product['image_path'])
        if os.path.exists(old_image_path) and product['image_path'] != 'placeholder.png':
            os.remove(old_image_path)

        # Save new image with unique name
        filename = secure_filename(image.filename)
        save_path = os.path.join(app.config['PRODUCT_UPLOADS'], filename)
        counter = 1
        while os.path.exists(save_path):
            name_part, ext = os.path.splitext(filename)
            filename = f"{name_part}_{counter}{ext}"
            save_path = os.path.join(app.config['PRODUCT_UPLOADS'], filename)
            counter += 1
        image.save(save_path)
        image_filename = filename

    # 4️⃣ Update the product
    try:
        cursor.execute("""
            UPDATE products
            SET name=%s, description=%s, price=%s, quantity=%s, image_path=%s
            WHERE product_id=%s
        """, (name, description, float(price), quantity, image_filename, pid))
        mysql.connection.commit()
        flash("✅ Product updated successfully!", "success")
    except MySQLdb.DataError as e:
        flash(f"⚠️ Database Error: {e}", "danger")
        mysql.connection.rollback()
    finally:
        cursor.close()
    return redirect(url_for(f"{session['role']}_dashboard"))

@app.route('/product/delete/<int:pid>')
@role_required(['seller','admin'])
def delete_product(pid):
    owns, product = owns_resource('products','product_id', pid)
    if session['role']=='seller' and not owns:
        flash("You cannot delete this product!", "danger")
        return redirect(url_for('seller_dashboard'))
    cursor = mysql.connection.cursor()
    cursor.execute("DELETE FROM cart WHERE product_id=%s", (pid,))
    cursor.execute("DELETE FROM wishlist WHERE product_id=%s", (pid,))
    cursor.execute("DELETE FROM order_items WHERE product_id=%s", (pid,))
    cursor.execute("DELETE FROM products WHERE product_id=%s", (pid,))
    mysql.connection.commit()
    flash("Product deleted successfully!", "info")
    return redirect(url_for(f"{session['role']}_dashboard"))

# ---------------- Products ----------------
@app.route('/product/<int:pid>')
@role_required(['customer','seller','admin'])
def view_product(pid):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT * FROM products WHERE product_id=%s", (pid,))
    product = cursor.fetchone()
    if not product:
        flash("Product not found", "danger")
        return redirect(url_for('customer_dashboard'))
    return render_template('product_detail.html', product=product)

# ---------------- Cart & Wishlist Counts ----------------
@app.context_processor
def cart_wishlist_counts():
    counts = {'cart_count': 0, 'wishlist_count': 0}
    if 'loggedin' in session and session.get('role') == 'customer':
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        # Cart count
        cursor.execute("SELECT COUNT(*) AS count FROM cart WHERE user_id=%s", (session['user_id'],))
        result = cursor.fetchone()
        counts['cart_count'] = result['count'] if result else 0
        # Wishlist count
        cursor.execute("SELECT COUNT(*) AS count FROM wishlist WHERE user_id=%s", (session['user_id'],))
        result = cursor.fetchone()
        counts['wishlist_count'] = result['count'] if result else 0
        cursor.close()
    return counts

# ---------------- Add to Cart ----------------
@app.route('/cart/add/<int:pid>')
@role_required(['customer'])
def add_to_cart(pid):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    # Check product availability
    cursor.execute("SELECT quantity FROM products WHERE product_id=%s", (pid,))
    product = cursor.fetchone()
    if not product:
        flash('Product not found', 'danger')
        return redirect(url_for('view_product', pid=pid))
    # Check if already in cart
    cursor.execute("SELECT * FROM cart WHERE user_id=%s AND product_id=%s", (session['user_id'], pid))
    cart_item = cursor.fetchone()
    if cart_item:
        flash('Product already exists in your cart!', 'warning')
    else:
        if product['quantity'] <= 0:
            flash('Product out of stock', 'warning')
        else:
            cursor.execute("INSERT INTO cart(user_id, product_id, quantity) VALUES(%s,%s,1)", 
                           (session['user_id'], pid))
            flash('Product added to cart successfully!', 'success')
    mysql.connection.commit()
    return redirect(url_for('view_product', pid=pid))

# ---------------- Update Cart Quantity ----------------
@app.route('/cart/update/<int:pid>', methods=['POST'])
@role_required(['customer'])
def update_cart(pid):
    qty = int(request.form['quantity'])
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT quantity FROM products WHERE product_id=%s", (pid,))
    product = cursor.fetchone()  
    if not product:
        flash('Product not found', 'danger')
        return redirect(url_for('view_cart'))
    if qty > product['quantity']:   
        flash('Quantity exceeds available stock', 'warning')
    elif qty <= 0:
        cursor.execute("DELETE FROM cart WHERE user_id=%s AND product_id=%s", 
                       (session['user_id'], pid))
        flash('Removed from cart', 'info')
    else:
        cursor.execute("UPDATE cart SET quantity=%s WHERE user_id=%s AND product_id=%s", 
                       (qty, session['user_id'], pid))
        flash('Cart updated', 'success')
    mysql.connection.commit()
    return redirect(url_for('view_cart'))

# ---------------- View Cart ----------------
@app.route('/cart')
@role_required(['customer'])
def view_cart():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("""
        SELECT c.cart_id, p.product_id, p.name, p.price, c.quantity
        FROM cart c JOIN products p ON c.product_id=p.product_id
        WHERE c.user_id=%s
    """, (session['user_id'],))
    items = cursor.fetchall()
    return render_template('cart.html', items=items)

# ---------------- Add to Wishlist ----------------
@app.route('/wishlist/add/<int:pid>')
@role_required(['customer'])
def add_wishlist(pid):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    # Check if already in wishlist
    cursor.execute("SELECT * FROM wishlist WHERE user_id=%s AND product_id=%s", 
                   (session['user_id'], pid))
    existing = cursor.fetchone()
    if existing:
        flash('Product already exists in your wishlist!', 'warning')
    else:
        cursor.execute("INSERT INTO wishlist(user_id, product_id) VALUES(%s, %s)", 
                       (session['user_id'], pid))
        flash('Product added to wishlist successfully!', 'success')
    mysql.connection.commit()
    return redirect(url_for('view_product', pid=pid))

# ---------------- Remove from Wishlist ----------------
@app.route('/wishlist/remove/<int:pid>')
@role_required(['customer'])
def remove_wishlist(pid):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("DELETE FROM wishlist WHERE user_id=%s AND product_id=%s", 
                   (session['user_id'], pid))
    mysql.connection.commit()
    flash('Removed from wishlist', 'info')
    return redirect(url_for('view_wishlist'))

# ---------------- View Wishlist ----------------
@app.route('/wishlist')
@role_required(['customer'])
def view_wishlist():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("""
        SELECT w.product_id, p.name, p.description, p.price, p.image_path
        FROM wishlist w 
        JOIN products p ON w.product_id=p.product_id
        WHERE w.user_id=%s
    """, (session['user_id'],))
    items = cursor.fetchall()
    return render_template('wishlist.html', items=items)

# ---------------- Move Wishlist Item to Cart ----------------
@app.route('/wishlist/move/<int:pid>')
@role_required(['customer'])
def move_to_cart(pid):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    # Check wishlist
    cursor.execute("SELECT * FROM wishlist WHERE user_id=%s AND product_id=%s", 
                   (session['user_id'], pid))
    wishlist_item = cursor.fetchone()
    if not wishlist_item:
        flash('Item not found in wishlist', 'danger')
        return redirect(url_for('view_product', pid=pid))
    # Check stock
    cursor.execute("SELECT quantity FROM products WHERE product_id=%s", (pid,))
    product = cursor.fetchone()
    if not product or product['quantity'] <= 0:
        flash('Product out of stock', 'warning')
        return redirect(url_for('view_product', pid=pid))
    # Add to cart
    cursor.execute("SELECT * FROM cart WHERE user_id=%s AND product_id=%s", 
                   (session['user_id'], pid))
    cart_item = cursor.fetchone()
    if cart_item:
        if cart_item['quantity'] + 1 > product['quantity']:
            flash('Cannot move to cart, exceeds available stock', 'warning')
            return redirect(url_for('view_product', pid=pid))
        else:
            cursor.execute("UPDATE cart SET quantity=quantity+1 WHERE cart_id=%s", (cart_item['cart_id'],))
    else:
        cursor.execute("INSERT INTO cart(user_id, product_id, quantity) VALUES(%s,%s,1)", 
                       (session['user_id'], pid))
    # Remove from wishlist
    cursor.execute("DELETE FROM wishlist WHERE user_id=%s AND product_id=%s", 
                   (session['user_id'], pid))
    mysql.connection.commit()
    flash('Item moved to cart', 'success')
    return redirect(url_for('view_product', pid=pid))

# ---------------- Checkout ----------------
@app.route('/checkout')
@role_required(['customer'])
def checkout():
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("""
        SELECT c.product_id, c.quantity, p.price, p.quantity AS stock, p.name
        FROM cart c JOIN products p ON c.product_id = p.product_id
        WHERE c.user_id=%s
    """, (session['user_id'],))
    cart_items = cursor.fetchall()
    if not cart_items:
        flash('Cart empty', 'warning')
        return redirect(url_for('customer_dashboard'))
    # Check stock
    for item in cart_items:
        if item['quantity'] > item['stock']:
            flash(f"Not enough stock for {item['name']}", 'error')
            return redirect(url_for('view_cart'))
    total = sum([Decimal(str(item['price'])) * item['quantity'] for item in cart_items])

    try:
        cursor.execute("INSERT INTO orders(user_id,total_amount,status) VALUES(%s,%s,'completed')",
                       (session['user_id'], total))
        order_id = cursor.lastrowid

        for item in cart_items:
            cursor.execute("INSERT INTO order_items(order_id,product_id,quantity,price) VALUES(%s,%s,%s,%s)",
                           (order_id, item['product_id'], item['quantity'], item['price']))
            cursor.execute("UPDATE products SET quantity=quantity-%s WHERE product_id=%s",
                           (item['quantity'], item['product_id']))

        cursor.execute("DELETE FROM cart WHERE user_id=%s", (session['user_id'],))
        mysql.connection.commit()
        flash('Order placed successfully!', 'success')
    except Exception as e:
        mysql.connection.rollback()
        flash(f"Error placing order: {str(e)}", 'danger')
    cursor.close()
    return redirect(url_for('customer_dashboard'))

# ---------- Run ----------
if __name__ == '__main__':
    app.run(debug=True)