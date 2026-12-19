"""BuildBridge API. Run: python app.py  (see README.md)."""
import os, hmac, hashlib, sqlite3, math
from functools import wraps
from flask import Flask, request, jsonify, g, session, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "database", "buildbridge.db")
app = Flask(__name__, static_folder=os.path.join(BASE, "..", "frontend"), static_url_path="")
app.secret_key = os.environ.get("SECRET_KEY", "change-me-in-production")
RZP_KEY, RZP_SECRET = os.environ.get("RAZORPAY_KEY_ID"), os.environ.get("RAZORPAY_KEY_SECRET")

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB); g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys=ON")
    return g.db

@app.teardown_appcontext
def close(_):
    d = g.pop("db", None)
    if d: d.close()

def init_db():
    if os.path.exists(DB): return
    c = sqlite3.connect(DB)
    for f in ("schema.sql", "seed_data.sql"):
        c.executescript(open(os.path.join(BASE, "database", f)).read())
    c.commit(); c.close()

def rows(sql, a=()): return [dict(r) for r in db().execute(sql, a).fetchall()]
def need(*roles):
    def deco(fn):
        @wraps(fn)
        def w(*a, **k):
            if session.get("role") not in roles: return jsonify(error="Not allowed"), 403
            return fn(*a, **k)
        return w
    return deco

def my_supplier():
    r = db().execute("SELECT id FROM suppliers WHERE user_id=?", (session["uid"],)).fetchone()
    return r["id"] if r else None

# ---------- auth ----------
@app.post("/api/register")
def register():
    d = request.json or {}
    role = d.get("role", "customer")
    if role not in ("customer", "supplier"): return jsonify(error="Bad role"), 400
    if not d.get("email") or len(d.get("password", "")) < 6 or not d.get("name"):
        return jsonify(error="Name, email and a 6+ character password are required"), 400
    try:
        cur = db().execute("INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,?)",
            (d["name"], d["email"].lower(), generate_password_hash(d["password"]), role))
        if role == "supplier":
            db().execute("INSERT INTO suppliers(user_id,name) VALUES(?,?)", (cur.lastrowid, d["name"]))
        db().commit()
    except sqlite3.IntegrityError:
        return jsonify(error="Email already registered"), 409
    return jsonify(ok=True), 201

@app.post("/api/login")
def login():
    d = request.json or {}
    u = db().execute("SELECT * FROM users WHERE email=?", ((d.get("email") or "").lower(),)).fetchone()
    if not u or not check_password_hash(u["password_hash"], d.get("password", "")):
        return jsonify(error="Incorrect email or password"), 401
    session.update(uid=u["id"], role=u["role"])
    return jsonify(id=u["id"], name=u["name"], role=u["role"])

@app.post("/api/logout")
def logout(): session.clear(); return jsonify(ok=True)

# ---------- marketplace + GPS ----------
def km(a, b, c, d):
    p = math.pi / 180
    x = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(x))

@app.get("/api/products")
def products():
    q = "%" + request.args.get("q", "") + "%"
    lat, lng = request.args.get("lat", type=float), request.args.get("lng", type=float)
    out = rows("""SELECT p.id,p.name,p.price,p.delivery_charge,p.in_stock,s.id supplier_id,s.name supplier,
        s.rating,s.verified,s.is_sample,a.address,a.lat,a.lng FROM products p JOIN suppliers s ON s.id=p.supplier_id
        LEFT JOIN supplier_addresses a ON a.supplier_id=s.id WHERE p.name LIKE ?""", (q,))
    for r in out:
        r["distance_km"] = round(km(lat, lng, r["lat"], r["lng"]), 1) if lat is not None and lng is not None and r["lat"] else None
    sort = request.args.get("sort", "price")
    key = {"price": lambda r: r["price"], "distance": lambda r: r["distance_km"] if r["distance_km"] is not None else 1e9,
           "rating": lambda r: -r["rating"]}.get(sort, lambda r: r["price"])
    return jsonify(sorted(out, key=key))

@app.post("/api/supplier/products")
@need("supplier")
def add_product():
    d = request.json or {}
    db().execute("INSERT INTO products(supplier_id,name,description,price,delivery_charge,in_stock) VALUES(?,?,?,?,?,?)",
        (my_supplier(), d["name"], d.get("description"), d["price"], d.get("delivery_charge", 0), d.get("in_stock", 1)))
    db().commit(); return jsonify(ok=True), 201

# ---------- supplier address + geocoding ----------
def geocode(address):
    """Look an address up with OpenStreetMap Nominatim. Returns (lat, lng) or (None, None) so the UI can say 'Location not available'."""
    import json, urllib.parse, urllib.request
    url = "https://nominatim.openstreetmap.org/search?format=json&limit=1&q=" + urllib.parse.quote(address)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "BuildBridge/1.0 (contact: set-your-email)"})
        r = json.load(urllib.request.urlopen(req, timeout=8))
        return (float(r[0]["lat"]), float(r[0]["lon"])) if r else (None, None)
    except Exception:
        return (None, None)

@app.post("/api/supplier/address")
@need("supplier")
def set_address():
    d = request.json or {}
    full = ", ".join(x for x in (d.get("address"), d.get("city"), d.get("state")) if x)
    if not d.get("address"): return jsonify(error="Address required"), 400
    lat, lng = geocode(full)  # coordinates stay in the database; the UI only shows the address
    db().execute("DELETE FROM supplier_addresses WHERE supplier_id=?", (my_supplier(),))
    db().execute("INSERT INTO supplier_addresses(supplier_id,address,city,lat,lng) VALUES(?,?,?,?,?)", (my_supplier(), d["address"], d.get("city"), lat, lng))
    db().commit(); return jsonify(located=lat is not None)

# ---------- quotations ----------
@app.post("/api/quotes")
@need("customer")
def quote_create():
    d = request.json or {}
    cur = db().execute("INSERT INTO quotations(customer_id,supplier_id,notes) VALUES(?,?,?)", (session["uid"], d["supplier_id"], d.get("notes")))
    for i in d.get("items", []):
        db().execute("INSERT INTO quotation_items(quotation_id,product_id,description,quantity) VALUES(?,?,?,?)", (cur.lastrowid, i.get("product_id"), i.get("description"), i["quantity"]))
    db().commit(); return jsonify(id=cur.lastrowid), 201

@app.get("/api/quotes")
@need("customer", "supplier")
def quote_list():
    if session["role"] == "customer": return jsonify(rows("SELECT * FROM quotations WHERE customer_id=?", (session["uid"],)))
    return jsonify(rows("SELECT * FROM quotations WHERE supplier_id=?", (my_supplier(),)))

@app.post("/api/quotes/<int:qid>/respond")
@need("supplier")
def quote_respond(qid):
    d = request.json or {}
    n = db().execute("UPDATE quotations SET status='Received',quoted_total=?,valid_until=? WHERE id=? AND supplier_id=? AND status='Pending'",
        (d["total"], d.get("valid_until"), qid, my_supplier())).rowcount
    db().commit(); return jsonify(ok=bool(n)), (200 if n else 409)

@app.post("/api/quotes/<int:qid>/decision")
@need("customer")
def quote_decide(qid):
    s = "Accepted" if (request.json or {}).get("accept") else "Rejected"
    n = db().execute("UPDATE quotations SET status=? WHERE id=? AND customer_id=? AND status='Received'", (s, qid, session["uid"])).rowcount
    db().commit(); return jsonify(ok=bool(n)), (200 if n else 409)

# ---------- checkout + payments ----------
@app.post("/api/checkout")
@need("customer")
def checkout():
    """Body: {items:[{product_id,quantity}], fulfilment}. Prices come from the DB, never the client."""
    if not (RZP_KEY and RZP_SECRET): return jsonify(error="Razorpay keys not configured"), 503
    import razorpay
    groups = {}
    for i in (request.json or {}).get("items", []):
        p = db().execute("SELECT * FROM products WHERE id=? AND in_stock=1", (i["product_id"],)).fetchone()
        if p and i["quantity"] > 0: groups.setdefault(p["supplier_id"], []).append((p, i["quantity"]))
    if not groups: return jsonify(error="Cart is empty"), 400
    orders, total = [], 0
    for sid, lines in groups.items():
        t = sum(p["price"] * q for p, q in lines) + max(p["delivery_charge"] for p, _ in lines)
        o = db().execute("INSERT INTO orders(customer_id,supplier_id,total,fulfilment) VALUES(?,?,?,?)", (session["uid"], sid, t, request.json.get("fulfilment", "Delivery"))).lastrowid
        for p, q in lines: db().execute("INSERT INTO order_items(order_id,product_id,name,quantity,unit_price) VALUES(?,?,?,?,?)", (o, p["id"], p["name"], q, p["price"]))
        orders.append((o, t)); total += t
    rz = razorpay.Client(auth=(RZP_KEY, RZP_SECRET)).order.create({"amount": int(round(total * 100)), "currency": "INR", "payment_capture": 1})
    for o, t in orders: db().execute("INSERT INTO payments(order_id,razorpay_order_id,amount) VALUES(?,?,?)", (o, rz["id"], t))
    db().commit()
    return jsonify(razorpay_order_id=rz["id"], key_id=RZP_KEY, amount=int(round(total * 100)), order_ids=[o for o, _ in orders])

@app.post("/api/payments/verify")
@need("customer")
def verify():
    d = request.json or {}
    msg = f'{d.get("razorpay_order_id")}|{d.get("razorpay_payment_id")}'.encode()
    good = hmac.new((RZP_SECRET or "").encode(), msg, hashlib.sha256).hexdigest()
    if not RZP_SECRET or not hmac.compare_digest(good, d.get("razorpay_signature", "")):
        return jsonify(error="Signature mismatch. Payment not confirmed."), 400
    db().execute("UPDATE payments SET status='Paid',razorpay_payment_id=?,verified_at=CURRENT_TIMESTAMP WHERE razorpay_order_id=?", (d["razorpay_payment_id"], d["razorpay_order_id"]))
    db().execute("UPDATE orders SET payment_status='Paid',status='Order Confirmed' WHERE id IN (SELECT order_id FROM payments WHERE razorpay_order_id=?)", (d["razorpay_order_id"],))
    db().commit(); return jsonify(ok=True)

# ---------- order tracking ----------
STATUSES = ["Order Placed", "Order Confirmed", "Processing", "Dispatched", "Out for Delivery", "Delivered", "Cancelled"]

@app.get("/api/orders")
@need("customer", "supplier", "admin")
def orders_list():
    r, uid = session["role"], session["uid"]
    if r == "customer": return jsonify(rows("SELECT * FROM orders WHERE customer_id=? ORDER BY id DESC", (uid,)))
    if r == "supplier": return jsonify(rows("SELECT * FROM orders WHERE supplier_id=? ORDER BY id DESC", (my_supplier(),)))
    return jsonify(rows("SELECT * FROM orders ORDER BY id DESC"))

@app.post("/api/orders/<int:oid>/status")
@need("supplier")
def order_status(oid):
    s = (request.json or {}).get("status")
    if s not in STATUSES: return jsonify(error="Bad status"), 400
    n = db().execute("UPDATE orders SET status=? WHERE id=? AND supplier_id=?", (s, oid, my_supplier())).rowcount
    db().commit(); return jsonify(ok=bool(n)), (200 if n else 404)

# ---------- admin ----------
@app.post("/api/admin/suppliers/<int:sid>/verify")
@need("admin")
def verify_supplier(sid):
    db().execute("UPDATE suppliers SET verified=1 WHERE id=?", (sid,)); db().commit(); return jsonify(ok=True)

@app.get("/")
def index(): return send_from_directory(app.static_folder, "index.html")

if __name__ == "__main__":
    init_db(); app.run(debug=True)
