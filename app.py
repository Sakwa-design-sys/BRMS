import os
from datetime import datetime, date, timedelta
from decimal import Decimal
from functools import wraps

from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func, or_, text
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-change-me')
db_url = os.getenv('DATABASE_URL', 'sqlite:///greenstarbar.db')
if db_url.startswith('postgres://'):
    db_url = db_url.replace('postgres://', 'postgresql+psycopg://', 1)
elif db_url.startswith('postgresql://'):
    db_url = db_url.replace('postgresql://', 'postgresql+psycopg://', 1)
app.config['SQLALCHEMY_DATABASE_URI'] = db_url
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(30), default='cashier', nullable=False)
    active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    active = db.Column(db.Boolean, default=True, nullable=False)
    products = db.relationship('Product', backref='category', lazy=True)

class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    barcode = db.Column(db.String(80), unique=True, nullable=True)
    unit = db.Column(db.String(30), default='piece', nullable=False)
    cost_price = db.Column(db.Numeric(12,2), default=0, nullable=False)
    selling_price = db.Column(db.Numeric(12,2), default=0, nullable=False)
    minimum_stock = db.Column(db.Numeric(12,2), default=0, nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey('category.id'), nullable=True)
    active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

class Supplier(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    phone = db.Column(db.String(50))
    email = db.Column(db.String(160))
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

class Sale(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    receipt_number = db.Column(db.String(40), unique=True, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    subtotal = db.Column(db.Numeric(12,2), default=0, nullable=False)
    discount = db.Column(db.Numeric(12,2), default=0, nullable=False)
    tax = db.Column(db.Numeric(12,2), default=0, nullable=False)
    total = db.Column(db.Numeric(12,2), default=0, nullable=False)
    status = db.Column(db.String(20), default='COMPLETED', nullable=False)
    sale_date = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    items = db.relationship('SaleItem', backref='sale', lazy=True, cascade='all, delete-orphan')
    payments = db.relationship('Payment', backref='sale', lazy=True, cascade='all, delete-orphan')

class SaleItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sale_id = db.Column(db.Integer, db.ForeignKey('sale.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    quantity = db.Column(db.Numeric(12,2), nullable=False)
    selling_price = db.Column(db.Numeric(12,2), nullable=False)
    cost_price = db.Column(db.Numeric(12,2), nullable=False)
    discount = db.Column(db.Numeric(12,2), default=0, nullable=False)
    total = db.Column(db.Numeric(12,2), nullable=False)
    product = db.relationship('Product')

class Payment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sale_id = db.Column(db.Integer, db.ForeignKey('sale.id'), nullable=False)
    payment_method = db.Column(db.String(30), nullable=False)
    amount = db.Column(db.Numeric(12,2), nullable=False)
    reference = db.Column(db.String(100))
    payment_date = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

class Purchase(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    supplier_id = db.Column(db.Integer, db.ForeignKey('supplier.id'), nullable=True)
    invoice_number = db.Column(db.String(80))
    total = db.Column(db.Numeric(12,2), default=0, nullable=False)
    status = db.Column(db.String(20), default='COMPLETED', nullable=False)
    purchase_date = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    supplier = db.relationship('Supplier')
    items = db.relationship('PurchaseItem', backref='purchase', lazy=True, cascade='all, delete-orphan')

class PurchaseItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    purchase_id = db.Column(db.Integer, db.ForeignKey('purchase.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    quantity = db.Column(db.Numeric(12,2), nullable=False)
    cost_price = db.Column(db.Numeric(12,2), nullable=False)
    total = db.Column(db.Numeric(12,2), nullable=False)
    product = db.relationship('Product')

class StockMovement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False, index=True)
    movement_type = db.Column(db.String(30), nullable=False, index=True)
    quantity = db.Column(db.Numeric(12,2), nullable=False)
    unit_cost = db.Column(db.Numeric(12,2), default=0, nullable=False)
    reference_type = db.Column(db.String(30))
    reference_id = db.Column(db.Integer)
    reason = db.Column(db.String(255))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    movement_date = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)
    product = db.relationship('Product')

class Expense(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    category = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(255))
    amount = db.Column(db.Numeric(12,2), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    expense_date = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)

class Shift(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    opening_cash = db.Column(db.Numeric(12,2), default=0, nullable=False)
    closing_cash = db.Column(db.Numeric(12,2), nullable=True)
    opened_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    closed_at = db.Column(db.DateTime, nullable=True)
    user = db.relationship('User')

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

def role_required(*roles):
    def deco(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if current_user.role not in roles:
                flash('You do not have permission to access that page.', 'danger')
                return redirect(url_for('dashboard'))
            return fn(*args, **kwargs)
        return wrapper
    return deco

def money(v):
    return Decimal(str(v or 0)).quantize(Decimal('0.01'))

def current_stock(product_id):
    return db.session.query(func.coalesce(func.sum(StockMovement.quantity), 0)).filter(StockMovement.product_id == product_id).scalar() or 0

def receipt_number():
    return f"GS-{datetime.utcnow().strftime('%Y%m%d')}-{Sale.query.count()+1:05d}"

def init_db():
    db.create_all()
    if not User.query.filter_by(username='admin').first():
        pw = os.getenv('ADMIN_PASSWORD', 'ChangeMe123!')
        db.session.add(User(name='System Administrator', username='admin', password_hash=generate_password_hash(pw), role='admin'))
    if Category.query.count() == 0:
        for name in ['Beer', 'Spirits', 'Wine', 'Soft Drinks', 'Water', 'Food', 'Other']:
            db.session.add(Category(name=name))
    db.session.commit()

@app.before_request
def startup():
    if request.endpoint != 'static':
        init_db()

@app.get('/health')
def health():
    try:
        db.session.execute(text('SELECT 1'))
        return {'status': 'ok'}, 200
    except Exception as e:
        return {'status': 'error', 'message': str(e)}, 500

@app.route('/login', methods=['GET','POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        user = User.query.filter_by(username=request.form['username'].strip()).first()
        if user and user.active and check_password_hash(user.password_hash, request.form['password']):
            login_user(user)
            return redirect(url_for('dashboard'))
        flash('Invalid username or password.', 'danger')
    return render_template('login.html')

@app.get('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.get('/')
@login_required
def dashboard():
    today = date.today()
    start = datetime.combine(today, datetime.min.time())
    end = start + timedelta(days=1)
    sales = db.session.query(func.coalesce(func.sum(Sale.total),0)).filter(Sale.sale_date>=start, Sale.sale_date<end, Sale.status=='COMPLETED').scalar() or 0
    cogs = db.session.query(func.coalesce(func.sum(SaleItem.cost_price * SaleItem.quantity),0)).join(Sale).filter(Sale.sale_date>=start, Sale.sale_date<end, Sale.status=='COMPLETED').scalar() or 0
    expenses = db.session.query(func.coalesce(func.sum(Expense.amount),0)).filter(Expense.expense_date>=start, Expense.expense_date<end).scalar() or 0
    products = Product.query.filter_by(active=True).all()
    low_stock = [p for p in products if Decimal(str(current_stock(p.id))) <= money(p.minimum_stock)]
    stock_map={p.id: current_stock(p.id) for p in low_stock}
    return render_template('dashboard.html', sales=money(sales), cogs=money(cogs), gross_profit=money(sales)-money(cogs), expenses=money(expenses), net_profit=money(sales)-money(cogs)-money(expenses), low_stock=low_stock, stock_map=stock_map, product_count=len(products))

@app.route('/products', methods=['GET','POST'])
@login_required
@role_required('admin','manager')
def products():
    if request.method == 'POST':
        p = Product(name=request.form['name'].strip(), barcode=request.form.get('barcode') or None, unit=request.form.get('unit','piece'), cost_price=money(request.form.get('cost_price')), selling_price=money(request.form.get('selling_price')), minimum_stock=money(request.form.get('minimum_stock')), category_id=int(request.form['category_id']))
        db.session.add(p); db.session.flush()
        opening = money(request.form.get('opening_stock'))
        if opening:
            db.session.add(StockMovement(product_id=p.id, movement_type='OPENING', quantity=opening, unit_cost=p.cost_price, reference_type='PRODUCT', reference_id=p.id, user_id=current_user.id, reason='Opening stock'))
        db.session.commit(); flash('Product added.', 'success'); return redirect(url_for('products'))
    cats = Category.query.filter_by(active=True).order_by(Category.name).all()
    rows = [(p, current_stock(p.id)) for p in Product.query.order_by(Product.name).all()]
    return render_template('products.html', products=rows, categories=cats)

@app.route('/inventory', methods=['GET','POST'])
@login_required
@role_required('admin','manager')
def inventory():
    if request.method == 'POST':
        pid=int(request.form['product_id']); qty=money(request.form['quantity']); reason=request.form.get('reason','Manual adjustment')
        if qty == 0: flash('Quantity cannot be zero.', 'danger'); return redirect(url_for('inventory'))
        p=db.session.get(Product,pid)
        db.session.add(StockMovement(product_id=pid, movement_type='ADJUSTMENT', quantity=qty, unit_cost=p.cost_price, reference_type='ADJUSTMENT', user_id=current_user.id, reason=reason))
        db.session.commit(); flash('Stock adjusted.', 'success'); return redirect(url_for('inventory'))
    rows=[(p,current_stock(p.id)) for p in Product.query.filter_by(active=True).order_by(Product.name).all()]
    return render_template('inventory.html', products=rows)

@app.route('/pos', methods=['GET','POST'])
@login_required
def pos():
    if request.method == 'POST':
        try:
            import json
            items = json.loads(request.form['items'])
            discount = money(request.form.get('discount'))
            tax = money(request.form.get('tax'))
            payments = json.loads(request.form['payments'])
            if not items: raise ValueError('Cart is empty.')
            subtotal=Decimal('0.00'); prepared=[]
            for row in items:
                p=db.session.get(Product,int(row['product_id']))
                qty=money(row['quantity'])
                if not p or not p.active or qty <= 0: raise ValueError('Invalid product or quantity.')
                stock=money(current_stock(p.id))
                if stock < qty: raise ValueError(f'Insufficient stock for {p.name}. Available: {stock}.')
                total=money(p.selling_price*qty)
                subtotal += total
                prepared.append((p,qty,total))
            total=money(subtotal-discount+tax)
            paid=sum((money(x['amount']) for x in payments), Decimal('0.00'))
            if paid != total: raise ValueError(f'Payment total must equal KES {total}.')
            sale=Sale(receipt_number=receipt_number(), user_id=current_user.id, subtotal=subtotal, discount=discount, tax=tax, total=total)
            db.session.add(sale); db.session.flush()
            for p,qty,item_total in prepared:
                db.session.add(SaleItem(sale_id=sale.id, product_id=p.id, quantity=qty, selling_price=p.selling_price, cost_price=p.cost_price, total=item_total))
                db.session.add(StockMovement(product_id=p.id, movement_type='SALE', quantity=-qty, unit_cost=p.cost_price, reference_type='SALE', reference_id=sale.id, user_id=current_user.id, reason=f'Sale {sale.receipt_number}'))
            for pay in payments:
                db.session.add(Payment(sale_id=sale.id, payment_method=pay['method'], amount=money(pay['amount']), reference=pay.get('reference')))
            db.session.commit(); flash(f'Sale {sale.receipt_number} completed.', 'success'); return redirect(url_for('pos', receipt=sale.id))
        except Exception as e:
            db.session.rollback(); flash(str(e), 'danger')
    products_list=[{'id':p.id,'name':p.name,'price':float(p.selling_price),'stock':float(current_stock(p.id)),'unit':p.unit} for p in Product.query.filter_by(active=True).order_by(Product.name).all()]
    return render_template('pos.html', products=products_list, receipt=request.args.get('receipt'))

@app.route('/purchases', methods=['GET','POST'])
@login_required
@role_required('admin','manager')
def purchases():
    if request.method == 'POST':
        try:
            import json
            rows=json.loads(request.form['items']); supplier_id=request.form.get('supplier_id') or None; invoice=request.form.get('invoice_number')
            if not rows: raise ValueError('No purchase items.')
            purchase=Purchase(supplier_id=int(supplier_id) if supplier_id else None, invoice_number=invoice)
            db.session.add(purchase); db.session.flush(); total=Decimal('0.00')
            for row in rows:
                p=db.session.get(Product,int(row['product_id'])); qty=money(row['quantity']); cost=money(row['cost_price'])
                if not p or qty<=0 or cost<0: raise ValueError('Invalid purchase item.')
                line=money(qty*cost); total+=line
                db.session.add(PurchaseItem(purchase_id=purchase.id, product_id=p.id, quantity=qty, cost_price=cost, total=line))
                db.session.add(StockMovement(product_id=p.id, movement_type='PURCHASE', quantity=qty, unit_cost=cost, reference_type='PURCHASE', reference_id=purchase.id, user_id=current_user.id, reason=f'Purchase {invoice or purchase.id}'))
                p.cost_price=cost
            purchase.total=total; db.session.commit(); flash('Purchase recorded and stock increased.', 'success'); return redirect(url_for('purchases'))
        except Exception as e:
            db.session.rollback(); flash(str(e), 'danger')
    suppliers=Supplier.query.order_by(Supplier.name).all(); products_list=[{'id':p.id,'name':p.name,'cost':float(p.cost_price)} for p in Product.query.filter_by(active=True).order_by(Product.name).all()]
    recent=Purchase.query.order_by(Purchase.purchase_date.desc()).limit(20).all()
    return render_template('purchases.html', suppliers=suppliers, products=products_list, purchases=recent)

@app.route('/expenses', methods=['GET','POST'])
@login_required
def expenses():
    if request.method=='POST':
        e=Expense(category=request.form['category'], description=request.form.get('description'), amount=money(request.form['amount']), user_id=current_user.id)
        db.session.add(e); db.session.commit(); flash('Expense recorded.', 'success'); return redirect(url_for('expenses'))
    rows=Expense.query.order_by(Expense.expense_date.desc()).limit(50).all(); return render_template('expenses.html', expenses=rows)

@app.get('/reports')
@login_required
def reports():
    start_s=request.args.get('start'); end_s=request.args.get('end')
    try: start=datetime.fromisoformat(start_s) if start_s else datetime.combine(date.today(),datetime.min.time())
    except: start=datetime.combine(date.today(),datetime.min.time())
    try: end=datetime.fromisoformat(end_s)+timedelta(days=1) if end_s else start+timedelta(days=1)
    except: end=start+timedelta(days=1)
    sales=money(db.session.query(func.coalesce(func.sum(Sale.total),0)).filter(Sale.sale_date>=start,Sale.sale_date<end,Sale.status=='COMPLETED').scalar())
    cogs=money(db.session.query(func.coalesce(func.sum(SaleItem.cost_price*SaleItem.quantity),0)).join(Sale).filter(Sale.sale_date>=start,Sale.sale_date<end,Sale.status=='COMPLETED').scalar())
    exp=money(db.session.query(func.coalesce(func.sum(Expense.amount),0)).filter(Expense.expense_date>=start,Expense.expense_date<end).scalar())
    by_product=db.session.query(Product.name,func.sum(SaleItem.quantity),func.sum(SaleItem.total),func.sum((SaleItem.selling_price-SaleItem.cost_price)*SaleItem.quantity)).join(SaleItem,Product.id==SaleItem.product_id).join(Sale,Sale.id==SaleItem.sale_id).filter(Sale.sale_date>=start,Sale.sale_date<end,Sale.status=='COMPLETED').group_by(Product.id).order_by(func.sum(SaleItem.total).desc()).all()
    payments=db.session.query(Payment.payment_method,func.sum(Payment.amount)).join(Sale).filter(Sale.sale_date>=start,Sale.sale_date<end,Sale.status=='COMPLETED').group_by(Payment.payment_method).all()
    return render_template('reports.html', start=start.date(), end=(end-timedelta(days=1)).date(), sales=sales,cogs=cogs,expenses=exp,gross=sales-cogs,net=sales-cogs-exp,products=by_product,payments=payments)

@app.route('/staff', methods=['GET','POST'])
@login_required
@role_required('admin','manager')
def staff():
    if request.method=='POST':
        username=request.form['username'].strip();
        if User.query.filter_by(username=username).first(): flash('Username already exists.', 'danger')
        else:
            u=User(name=request.form['name'].strip(), username=username, password_hash=generate_password_hash(request.form['password']), role=request.form['role'])
            db.session.add(u); db.session.commit(); flash('Staff account created.', 'success')
        return redirect(url_for('staff'))
    return render_template('staff.html', users=User.query.order_by(User.name).all())

@app.route('/suppliers', methods=['GET','POST'])
@login_required
@role_required('admin','manager')
def suppliers():
    if request.method=='POST':
        db.session.add(Supplier(name=request.form['name'],phone=request.form.get('phone'),email=request.form.get('email'))); db.session.commit(); flash('Supplier added.', 'success'); return redirect(url_for('suppliers'))
    return render_template('suppliers.html', suppliers=Supplier.query.order_by(Supplier.name).all())

@app.get('/api/products')
@login_required
def api_products():
    return jsonify([{'id':p.id,'name':p.name,'price':float(p.selling_price),'stock':float(current_stock(p.id)),'unit':p.unit} for p in Product.query.filter_by(active=True).order_by(Product.name).all()])

@app.cli.command('init-db')
def init_db_command():
    init_db(); print('Database initialized.')

if __name__ == '__main__':
    with app.app_context(): init_db()
    app.run(host='0.0.0.0', port=int(os.getenv('PORT',5000)), debug=True)
