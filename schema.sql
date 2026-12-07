CREATE DATABASE IF NOT EXISTS RealEstateDB;
USE RealEstateDB;

CREATE TABLE ListingCategory (
    CategoryID INT AUTO_INCREMENT PRIMARY KEY,
    Type VARCHAR(100) NOT NULL
);

CREATE TABLE Broker (
    BrokerID INT AUTO_INCREMENT PRIMARY KEY,
    brokertitle VARCHAR(100) NOT NULL
);

CREATE TABLE Location (
    LocationID INT AUTO_INCREMENT PRIMARY KEY,
    address VARCHAR(255),
    state VARCHAR(100),
    main_address VARCHAR(255),
    administrative_area_level_2 VARCHAR(150),
    locality VARCHAR(150),
    sublocality VARCHAR(150),
    street_name VARCHAR(150),
    long_name VARCHAR(150),
    formatted_address VARCHAR(255),
    latitude DECIMAL(10, 7),
    longitude DECIMAL(10, 7)
);

CREATE TABLE Property (
    PropertyID INT AUTO_INCREMENT PRIMARY KEY,
    bath INT,
    propertySqft INT,
    beds INT,
    LocationID INT NOT NULL,

    FOREIGN KEY (LocationID)
        REFERENCES Location(LocationID)
);

CREATE TABLE Listing (
    ListingID INT AUTO_INCREMENT PRIMARY KEY,
    price DECIMAL(12, 2) NOT NULL,
    CategoryID INT NOT NULL,
    BrokerID INT NOT NULL,
    PropertyID INT NOT NULL,

    FOREIGN KEY (CategoryID)
        REFERENCES ListingCategory(CategoryID),

    FOREIGN KEY (BrokerID)
        REFERENCES Broker(BrokerID),

    FOREIGN KEY (PropertyID)
        REFERENCES Property(PropertyID)
);
