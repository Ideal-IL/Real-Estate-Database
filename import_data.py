import pandas as pd
import mysql.connector
from decimal import Decimal

df = pd.read_csv("data.csv", dtype=str)
df = df.drop_duplicates()


conn = mysql.connector.connect(
    host="localhost",
    user="root",
    database="RealEstateDB"
)

cursor = conn.cursor()

brokers = {}
categories = {}
locations = {}
properties = {}

location_columns = [
    "ADDRESS",
    "STATE",
    "MAIN_ADDRESS",
    "ADMINISTRATIVE_AREA_LEVEL_2",
    "LOCALITY",
    "SUBLOCALITY",
    "STREET_NAME",
    "LONG_NAME",
    "FORMATTED_ADDRESS",
    "LATITUDE",
    "LONGITUDE"
]

try:

    cursor.execute("SELECT COUNT(*) FROM Listing")

    if cursor.fetchone()[0] > 0:
        raise RuntimeError("Listings already exist. Import cancelled.")

    for _, row in df.iterrows():

  
        broker = row["BROKERTITLE"]

        if broker not in brokers:
            cursor.execute("""
                INSERT INTO Broker (brokertitle)
                VALUES (%s)
                ON DUPLICATE KEY UPDATE
                    BrokerID = LAST_INSERT_ID(BrokerID)
            """, (broker,))

            brokers[broker] = cursor.lastrowid

        broker_id = brokers[broker]


        category = row["TYPE"]

        if category not in categories:
            cursor.execute("""
                INSERT INTO ListingCategory (Type)
                VALUES (%s)
                ON DUPLICATE KEY UPDATE
                    CategoryID = LAST_INSERT_ID(CategoryID)
            """, (category,))

            categories[category] = cursor.lastrowid

        category_id = categories[category]


        location = tuple(row[col] for col in location_columns)

        if location not in locations:
            cursor.execute("""
                INSERT INTO Location (
                    address, state, main_address,
                    administrative_area_level_2,
                    locality, sublocality, street_name,
                    long_name, formatted_address,
                    latitude, longitude
                )
                VALUES (
                    %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s
                )
            """, location)

            locations[location] = cursor.lastrowid

        location_id = locations[location]

        property_data = (
            Decimal(row["BATH"]),
            Decimal(row["PROPERTYSQFT"]),
            int(row["BEDS"]),
            location_id
        )

        if property_data not in properties:
            cursor.execute("""
                INSERT INTO Property (
                    bath, propertySqft, beds, LocationID
                )
                VALUES (%s, %s, %s, %s)
            """, property_data)

            properties[property_data] = cursor.lastrowid

        property_id = properties[property_data]


        cursor.execute("""
            INSERT INTO Listing (
                price, CategoryID, BrokerID, PropertyID
            )
            VALUES (%s, %s, %s, %s)
        """, (
            Decimal(row["PRICE"]),
            category_id,
            broker_id,
            property_id
        ))


    conn.commit()

    print("Data imported successfully!")
    print("Brokers:", len(brokers))
    print("Categories:", len(categories))
    print("Locations:", len(locations))
    print("Properties:", len(properties))
    print("Listings:", len(df))

except Exception as e:
    conn.rollback()
    print("Import failed:", e)

finally:
    cursor.close()
    conn.close()