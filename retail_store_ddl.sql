IF DB_ID(N'RetailStoreDB') IS NULL
    CREATE DATABASE RetailStoreDB;
GO

USE RetailStoreDB;
GO

DROP TABLE IF EXISTS CategoryDiscounts;
DROP TABLE IF EXISTS AccessCategory;
DROP TABLE IF EXISTS BrowseCategory;
DROP TABLE IF EXISTS ResupplyOrders;
DROP TABLE IF EXISTS Transactions;
DROP TABLE IF EXISTS Payments;
DROP TABLE IF EXISTS OrderItems;
DROP TABLE IF EXISTS LoyaltyCards;
DROP TABLE IF EXISTS Products;
DROP TABLE IF EXISTS Orders;
DROP TABLE IF EXISTS Suppliers;
DROP TABLE IF EXISTS Discounts;
DROP TABLE IF EXISTS Employees;
DROP TABLE IF EXISTS Customers;
DROP TABLE IF EXISTS Categories;
GO

CREATE TABLE Categories (
    CategoryName   NVARCHAR(100) NOT NULL,
    ReturnPeriod   INT           NOT NULL DEFAULT 0,
    TaxRate        DECIMAL(5,2)  NOT NULL DEFAULT 0,
    BuyLimit       INT           NULL,
    CONSTRAINT PK_Categories PRIMARY KEY (CategoryName)
);
GO

CREATE TABLE Customers (
    CustomerID     INT IDENTITY(1,1) NOT NULL,
    CustomerEmail  NVARCHAR(255)     NOT NULL,
    PasswordHash   NVARCHAR(255)     NOT NULL,
    FirstName      NVARCHAR(50)      NOT NULL,
    LastName       NVARCHAR(50)      NOT NULL,
    RegDate        DATE              NOT NULL DEFAULT (CAST(GETDATE() AS DATE)),
    Contact        VARCHAR(20)       NULL,
    CONSTRAINT PK_Customers PRIMARY KEY (CustomerID),
    CONSTRAINT UQ_Customers_Email UNIQUE (CustomerEmail)
);
GO

CREATE TABLE Employees (
    EmployeeID      INT IDENTITY(1,1) NOT NULL,
    Name            NVARCHAR(100)     NOT NULL,
    CNIC            CHAR(15)          NOT NULL,
    Email           NVARCHAR(255)     NOT NULL,
    PasswordHash    NVARCHAR(255)     NOT NULL,
    PhoneNumber     VARCHAR(20)       NULL,
    JoinDate        DATE              NOT NULL DEFAULT (CAST(GETDATE() AS DATE)),
    ProfilePicture  NVARCHAR(500)     NULL,
    Role            NVARCHAR(30)      NOT NULL,
    Salary          DECIMAL(12,2)     NOT NULL,
    CONSTRAINT PK_Employees PRIMARY KEY (EmployeeID),
    CONSTRAINT UQ_Employees_CNIC  UNIQUE (CNIC),
    CONSTRAINT UQ_Employees_Email UNIQUE (Email)
);
GO

CREATE TABLE Suppliers (
    SupplierID  INT IDENTITY(1,1) NOT NULL,
    Email       NVARCHAR(255)     NOT NULL,
    Name        NVARCHAR(150)     NOT NULL,
    Contact     VARCHAR(20)       NULL,
    CONSTRAINT PK_Suppliers PRIMARY KEY (SupplierID),
    CONSTRAINT UQ_Suppliers_Email UNIQUE (Email)
);
GO

CREATE TABLE Discounts (
    DiscountID          INT IDENTITY(1,1) NOT NULL,
    Name                NVARCHAR(100)     NOT NULL,
    StartDate           DATE              NOT NULL,
    EndDate             DATE              NOT NULL,
    DiscountPercentage  DECIMAL(5,2)      NOT NULL,
    MinOrderAmt         DECIMAL(12,2)     NOT NULL DEFAULT 0,
    MaxOrderAmt         DECIMAL(12,2)     NULL,
    VoucherCode         VARCHAR(30)       NULL,
    CONSTRAINT PK_Discounts PRIMARY KEY (DiscountID),
    CONSTRAINT UQ_Discounts_VoucherCode UNIQUE (VoucherCode)
);
GO

CREATE TABLE Orders (
    OrderID          INT IDENTITY(1,1) NOT NULL,
    OrderDate        DATETIME2(0)      NOT NULL DEFAULT (SYSDATETIME()),
    DeliveryAddress  NVARCHAR(300)     NULL,
    Status           NVARCHAR(20)      NOT NULL DEFAULT N'Pending',
    TotalAmt         DECIMAL(12,2)     NOT NULL DEFAULT 0,
    Type             NVARCHAR(20)      NOT NULL,
    CONSTRAINT PK_Orders PRIMARY KEY (OrderID)
);
GO

CREATE TABLE Products (
    Barcode         VARCHAR(20)    NOT NULL,
    Name            NVARCHAR(150)  NOT NULL,
    Description     NVARCHAR(MAX)  NULL,
    Image           NVARCHAR(500)  NULL,
    CostPrice       DECIMAL(12,2)  NOT NULL,
    SalePrice       DECIMAL(12,2)  NOT NULL,
    StockQty        INT            NOT NULL DEFAULT 0,
    PreorderAmt     INT            NOT NULL DEFAULT 0,
    WarrantyPeriod  INT            NOT NULL DEFAULT 0,
    CategoryName    NVARCHAR(100)  NOT NULL,
    CONSTRAINT PK_Products PRIMARY KEY (Barcode),
    CONSTRAINT FK_Products_Categories FOREIGN KEY (CategoryName)
        REFERENCES Categories (CategoryName)
        ON UPDATE CASCADE ON DELETE NO ACTION
);
GO

CREATE TABLE LoyaltyCards (
    CardCode      VARCHAR(20)   NOT NULL,
    CustomerID    INT           NOT NULL,
    IssueDate     DATE          NOT NULL DEFAULT (CAST(GETDATE() AS DATE)),
    ExpiryDate    DATE          NOT NULL,
    Points        INT           NOT NULL DEFAULT 0,
    CashbackRate  DECIMAL(5,2)  NOT NULL DEFAULT 1.00,
    CONSTRAINT PK_LoyaltyCards PRIMARY KEY (CardCode),
    CONSTRAINT FK_LoyaltyCards_Customers FOREIGN KEY (CustomerID)
        REFERENCES Customers (CustomerID)
        ON DELETE CASCADE
);
GO

CREATE TABLE OrderItems (
    OrderID    INT            NOT NULL,
    Barcode    VARCHAR(20)    NOT NULL,
    Quantity   INT            NOT NULL,
    PricePaid  DECIMAL(12,2)  NOT NULL,
    CONSTRAINT PK_OrderItems PRIMARY KEY (OrderID, Barcode),
    CONSTRAINT FK_OrderItems_Orders FOREIGN KEY (OrderID)
        REFERENCES Orders (OrderID)
        ON DELETE CASCADE,
    CONSTRAINT FK_OrderItems_Products FOREIGN KEY (Barcode)
        REFERENCES Products (Barcode)
        ON UPDATE CASCADE ON DELETE NO ACTION
);
GO

CREATE TABLE Payments (
    PaymentID  INT IDENTITY(1,1) NOT NULL,
    OrderID    INT               NOT NULL,
    Amount     DECIMAL(12,2)     NOT NULL,
    Type       NVARCHAR(20)      NOT NULL,
    Status     NVARCHAR(20)      NOT NULL DEFAULT N'Pending',
    CONSTRAINT PK_Payments PRIMARY KEY (PaymentID),
    CONSTRAINT UQ_Payments_OrderID UNIQUE (OrderID),
    CONSTRAINT FK_Payments_Orders FOREIGN KEY (OrderID)
        REFERENCES Orders (OrderID)
        ON DELETE NO ACTION
);
GO

CREATE TABLE Transactions (
    TransactionID    INT IDENTITY(1,1) NOT NULL,
    OrderID          INT               NOT NULL,
    TransactionDate  DATETIME2(0)      NOT NULL DEFAULT (SYSDATETIME()),
    Type             NVARCHAR(20)      NOT NULL,
    Amount           DECIMAL(12,2)     NOT NULL DEFAULT 0,
    CONSTRAINT PK_Transactions PRIMARY KEY (TransactionID),
    CONSTRAINT FK_Transactions_Orders FOREIGN KEY (OrderID)
        REFERENCES Orders (OrderID)
        ON DELETE NO ACTION
);
GO

CREATE TABLE ResupplyOrders (
    RestockOrderID  INT IDENTITY(1,1) NOT NULL,
    Barcode         VARCHAR(20)       NOT NULL,
    SupplierID      INT               NOT NULL,
    Qty             INT               NOT NULL,
    PlaceDate       DATE              NOT NULL DEFAULT (CAST(GETDATE() AS DATE)),
    TotalAmount     DECIMAL(12,2)     NOT NULL,
    CONSTRAINT PK_ResupplyOrders PRIMARY KEY (RestockOrderID),
    CONSTRAINT FK_ResupplyOrders_Products FOREIGN KEY (Barcode)
        REFERENCES Products (Barcode)
        ON UPDATE CASCADE ON DELETE NO ACTION,
    CONSTRAINT FK_ResupplyOrders_Suppliers FOREIGN KEY (SupplierID)
        REFERENCES Suppliers (SupplierID)
        ON DELETE NO ACTION
);
GO

CREATE TABLE BrowseCategory (
    CustomerID    INT           NOT NULL,
    CategoryName  NVARCHAR(100) NOT NULL,
    CONSTRAINT PK_BrowseCategory PRIMARY KEY (CustomerID, CategoryName),
    CONSTRAINT FK_BrowseCategory_Customers FOREIGN KEY (CustomerID)
        REFERENCES Customers (CustomerID) ON DELETE CASCADE,
    CONSTRAINT FK_BrowseCategory_Categories FOREIGN KEY (CategoryName)
        REFERENCES Categories (CategoryName) ON UPDATE CASCADE ON DELETE CASCADE
);
GO

CREATE TABLE AccessCategory (
    EmployeeID    INT           NOT NULL,
    CategoryName  NVARCHAR(100) NOT NULL,
    CONSTRAINT PK_AccessCategory PRIMARY KEY (EmployeeID, CategoryName),
    CONSTRAINT FK_AccessCategory_Employees FOREIGN KEY (EmployeeID)
        REFERENCES Employees (EmployeeID) ON DELETE CASCADE,
    CONSTRAINT FK_AccessCategory_Categories FOREIGN KEY (CategoryName)
        REFERENCES Categories (CategoryName) ON UPDATE CASCADE ON DELETE CASCADE
);
GO

CREATE TABLE CategoryDiscounts (
    CategoryName  NVARCHAR(100) NOT NULL,
    DiscountID    INT           NOT NULL,
    CONSTRAINT PK_CategoryDiscounts PRIMARY KEY (CategoryName, DiscountID),
    CONSTRAINT FK_CategoryDiscounts_Categories FOREIGN KEY (CategoryName)
        REFERENCES Categories (CategoryName) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT FK_CategoryDiscounts_Discounts FOREIGN KEY (DiscountID)
        REFERENCES Discounts (DiscountID) ON DELETE CASCADE
);
GO

ALTER TABLE OrderItems
ADD ReturnQty INT NOT NULL DEFAULT 0;

ALTER TABLE Customers DROP CONSTRAINT UQ_Customers_Email;
ALTER TABLE Customers ALTER COLUMN CustomerEmail NVARCHAR(255) NULL;
ALTER TABLE Customers ALTER COLUMN PasswordHash NVARCHAR(255) NULL;
CREATE UNIQUE NONCLUSTERED INDEX UQ_Customers_Email_Filtered
ON Customers(CustomerEmail)
WHERE CustomerEmail IS NOT NULL;