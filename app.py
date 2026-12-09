
import os
from decimal import Decimal, InvalidOperation
from flask import (
    Flask, render_template, request,
    redirect, url_for, abort
)
import mysql.connector

app = Flask(__name__)


def get_db():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database="RealEstateDB"
    )


def query(sql, params=(), one=False):
    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute(sql, params)
        return cursor.fetchone() if one else cursor.fetchall()
    finally:
        cursor.close()
        conn.close()


def execute(sql, params=()):
    conn = get_db()
    cursor = conn.cursor()

    try:
        cursor.execute(sql, params)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()

def valid_price(value):
    try:
        price = Decimal(value)

        if not price.is_finite():
            abort(400, "Invalid price.")

        if price <= 0 or price > Decimal("9999999999.99"):
            abort(400, "Price must be greater than 0.")

        return price

    except (InvalidOperation, TypeError, ValueError):
        abort(400, "Please enter a valid price.")


def valid_id(value, field_name):
    if not value or not value.isdigit() or int(value) <= 0:
        abort(400, f"Invalid {field_name}.")

    return int(value)


def valid_text(value, field_name):
    if not value or not value.strip():
        abort(400, f"{field_name} cannot be empty.")

    return value.strip()


# Join all five database tables
LISTING_QUERY = """
    SELECT
        l.ListingID,
        l.price,
        c.Type AS category,
        b.brokertitle,
        p.PropertyID,
        p.beds,
        p.bath,
        p.propertySqft,
        loc.address,
        loc.locality,
        loc.sublocality,
        loc.state,
        loc.formatted_address,
        loc.latitude,
        loc.longitude
    FROM Listing l
    JOIN ListingCategory c
        ON l.CategoryID = c.CategoryID
    JOIN Broker b
        ON l.BrokerID = b.BrokerID
    JOIN Property p
        ON l.PropertyID = p.PropertyID
    JOIN Location loc
        ON p.LocationID = loc.LocationID
"""


# Browse, search, filter and sort listings
@app.route("/")
def index():
    search = request.args.get("search", "").strip()
    category = request.args.get("category", "")
    min_price = request.args.get("min_price", "")
    max_price = request.args.get("max_price", "")
    beds = request.args.get("beds", "")
    sort = request.args.get("sort", "")
    page = max(1, request.args.get("page", 1, type=int))
    broker_id = request.args.get("broker_id", "")

    conditions = []
    params = []

    if search:
        conditions.append("""
            (loc.address LIKE %s
            OR loc.locality LIKE %s
            OR loc.sublocality LIKE %s
            OR loc.formatted_address LIKE %s)
        """)
        params.extend([f"%{search}%"] * 4)

    if category:
        conditions.append("c.Type = %s")
        params.append(category)

    if broker_id:
        broker_id = valid_id(broker_id, "broker ID")
        conditions.append("b.BrokerID = %s")
        params.append(broker_id)

    if min_price:
        conditions.append("l.price >= %s")
        params.append(valid_price(min_price))

    if max_price:
        conditions.append("l.price <= %s")
        params.append(valid_price(max_price))

    if min_price and max_price:
        if valid_price(min_price) > valid_price(max_price):
            abort(400, "Minimum price cannot exceed maximum price.")

    if beds:
        if not beds.isdigit():
            abort(400, "Invalid bedroom count")
        conditions.append("p.beds >= %s")
        params.append(int(beds))

    sql = LISTING_QUERY

    if conditions:
        sql += " WHERE " + " AND ".join(conditions)

    total = query(
        "SELECT COUNT(*) AS total FROM (" + sql + ") AS results",
        tuple(params),
        one=True
    )["total"]

    sort_options = {
        "price_asc": "l.price ASC, l.ListingID ASC",
        "price_desc": "l.price DESC, l.ListingID ASC",
        "beds": "p.beds DESC, l.ListingID ASC"
    }

    sql += " ORDER BY " + sort_options.get(
        sort, "l.ListingID DESC"
    )

    per_page = 12
    total_pages = max(1, (total + per_page - 1) // per_page)
    page = min(page, total_pages)

    sql += " LIMIT %s OFFSET %s"
    params.extend([per_page, (page - 1) * per_page])

    listings = query(sql, tuple(params))

    categories = query("""
        SELECT Type
        FROM ListingCategory
        ORDER BY Type
    """)

    filters = request.args.to_dict()
    filters.pop("page", None)

    brokers = query("""
    SELECT BrokerID, brokertitle
    FROM Broker
    ORDER BY brokertitle
    """)
    
    return render_template(
        "index.html",
        listings=listings,
        categories=categories,
        brokers=brokers,
        total=total,
        page=page,
        total_pages=total_pages,
        filters=filters,
    )


# Individual listing details
@app.route("/listing/<int:listing_id>")
def details(listing_id):
    listing = query(
        LISTING_QUERY + " WHERE l.ListingID = %s",
        (listing_id,),
        one=True
    )

    if not listing:
        abort(404)

    return render_template("details.html", listing=listing)


# Market statistics using aggregate SQL queries
@app.route("/dashboard")
def dashboard():
    stats = query("""
        SELECT
            COUNT(*) AS total_listings,
            AVG(price) AS average_price,
            MIN(price) AS minimum_price,
            MAX(price) AS maximum_price
        FROM Listing
    """, one=True)

    brokers = query("""
        SELECT COUNT(*) AS total
        FROM Broker
    """, one=True)

    categories = query("""
        SELECT
            c.Type AS category,
            COUNT(l.ListingID) AS total,
            AVG(l.price) AS average_price
        FROM ListingCategory c
        LEFT JOIN Listing l
            ON c.CategoryID = l.CategoryID
        GROUP BY c.CategoryID, c.Type
        ORDER BY total DESC
    """)

    locations = query("""
    SELECT
        loc.locality,
        loc.state,
        COUNT(l.ListingID) AS total_listings,
        AVG(l.price) AS average_price
    FROM Listing l
    JOIN Property p
        ON l.PropertyID = p.PropertyID
    JOIN Location loc
        ON p.LocationID = loc.LocationID
    WHERE loc.locality IS NOT NULL
      AND loc.locality != ''
    GROUP BY loc.locality, loc.state
    ORDER BY average_price DESC
    """)

    return render_template(
        "dashboard.html",
        stats=stats,
        brokers=brokers,
        categories=categories,
        locations=locations
    )


# Listing management
@app.route("/manage")
def manage():
    search = request.args.get("search", "").strip()

    sql = LISTING_QUERY
    params = ()

    if search:
        sql += " WHERE loc.address LIKE %s"
        params = (f"%{search}%",)

    sql += " ORDER BY l.ListingID DESC LIMIT 100"

    listings = query(sql, params)

    categories = query("""
        SELECT CategoryID, Type
        FROM ListingCategory
        ORDER BY Type
    """)

    brokers = query("""
        SELECT BrokerID, brokertitle
        FROM Broker
        ORDER BY brokertitle
    """)

    properties = query("""
        SELECT p.PropertyID, loc.address
        FROM Property p
        JOIN Location loc
            ON p.LocationID = loc.LocationID
        ORDER BY loc.address
    """)

    return render_template(
        "manage.html",
        listings=listings,
        categories=categories,
        brokers=brokers,
        properties=properties
    )


# INSERT
@app.route("/add", methods=["POST"])
def add_listing():

    price = valid_price(request.form.get("price"))
    category_id = valid_id(request.form.get("category_id"), "category ID")
    broker_id = valid_id(request.form.get("broker_id"), "broker ID")
    property_id = valid_id(request.form.get("property_id"), "property ID")

    # Check that category exists
    category = query(
        "SELECT CategoryID FROM ListingCategory WHERE CategoryID = %s",
        (category_id,),
        one=True
    )

    # Check that broker exists
    broker = query(
        "SELECT BrokerID FROM Broker WHERE BrokerID = %s",
        (broker_id,),
        one=True
    )

    # Check that property exists
    property_record = query(
        "SELECT PropertyID FROM Property WHERE PropertyID = %s",
        (property_id,),
        one=True
    )

    if not category or not broker or not property_record:
        abort(400, "Selected category, broker, or property does not exist.")

    execute("""
        INSERT INTO Listing
            (price, CategoryID, BrokerID, PropertyID)
        VALUES (%s, %s, %s, %s)
    """, (price, category_id, broker_id, property_id))

    return redirect(url_for("manage"))


# UPDATE
@app.route("/edit/<int:listing_id>", methods=["POST"])
def edit_listing(listing_id):

    price = valid_price(request.form.get("price"))

    listing = query(
        "SELECT ListingID FROM Listing WHERE ListingID = %s",
        (listing_id,),
        one=True
    )

    if not listing:
        abort(404, "Listing not found.")

    execute("""
        UPDATE Listing
        SET price = %s
        WHERE ListingID = %s
    """, (price, listing_id))

    return redirect(url_for("manage"))


# DELETE
@app.route("/delete/<int:listing_id>", methods=["POST"])
def delete_listing(listing_id):

    listing = query(
        "SELECT ListingID FROM Listing WHERE ListingID = %s",
        (listing_id,),
        one=True
    )

    if not listing:
        abort(404, "Listing not found.")

    execute("""
        DELETE FROM Listing
        WHERE ListingID = %s
    """, (listing_id,))

    return redirect(url_for("manage"))

# ERROR HANDLING
@app.errorhandler(400)
def bad_request(error):
    return f"Bad Request: {error.description}", 400


@app.errorhandler(404)
def not_found(error):
    return f"Not Found: {error.description}", 404


@app.errorhandler(500)
def server_error(error):
    return "An unexpected server error occurred.", 500

if __name__ == "__main__":
    app.run(port=5001)
