"""
storefront.py  –  Online Storefront & Customer Portal
=====================================================
Database  : RetailStoreDB  (SQL Server)
Driver    : pyodbc  (pip install pyodbc)
Security  : bcrypt  (pip install bcrypt)
Auth      : Windows Authentication
Server    : .\\SQLEXPRESS

This application handles the customer-facing side of the store:
1. Customer Sign In & Registration (with bcrypt hashed passwords).
2. Browse products, filter by category, view product specifications.
3. Shopping cart, voucher codes, loyalty points redemption, and online order placement.
4. Customer profile management (name, contact, password update) & loyalty card status.
5. Category follow preferences (stored in BrowseCategory table).

HOW TO USE THIS FILE
--------------------
1.  Methods starting with 'populate_' are already structured to fetch
    and render data into the QTableWidgets.
2.  Every place you need to complete an action has a  # TODO:  comment
    explaining the query, widget connections, and business logic.
"""

import sys
import os
import pyodbc
import bcrypt
from PyQt6 import uic
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QApplication, QDialog, QMainWindow, QWidget,
    QTableWidgetItem, QHeaderView, QListWidgetItem, QMessageBox
)

# ---------------------------------------------------------------------------
# Resolve .ui file paths relative to this script
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))

def _ui(filename: str) -> str:
    return os.path.join(_HERE, filename)

# Load Customer .ui definitions
CustomerLoginDialogUI, _CustLoginBase  = uic.loadUiType(_ui("shop_login.ui"))
StorefrontWindowUI,    _StorefrontBase = uic.loadUiType(_ui("storefront.ui"))


# ===========================================================================
# DATABASE CONNECTION
# ===========================================================================

def get_connection() -> pyodbc.Connection:
    """
    Returns an open pyodbc connection to RetailStoreDB using Windows Auth.
    Call this whenever you need to interact with the database, and make sure
    to call connection.close() when finished.
    """
    return pyodbc.connect(
        "DRIVER={ODBC Driver 17 for SQL Server};"
        "SERVER=.\\SQLEXPRESS;"
        "DATABASE=RetailStoreDB;"
        "Trusted_Connection=yes;"
    )


# ===========================================================================
# PASSWORD SECURITY (bcrypt)
# ===========================================================================

def hash_password(plain_password: str) -> str:
    """
    Hashes a plaintext password using bcrypt with a unique salt.
    Returns the decoded UTF-8 hash string (stored in NVARCHAR(255)).
    """
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def check_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verifies a plaintext password against a stored bcrypt hash string.
    Returns True if the password matches, False otherwise.
    """
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            hashed_password.encode("utf-8")
        )
    except Exception:
        return False


# ===========================================================================
# HELPER – generic table filler
# ===========================================================================

def _fill_table(table_widget, rows, stretch_col: int = 0):
    """
    Clears table_widget, inserts rows, and sets column resizing.
    """
    table_widget.setRowCount(0)
    for row_index, row_data in enumerate(rows):
        table_widget.insertRow(row_index)
        for col_index, cell in enumerate(row_data):
            table_widget.setItem(
                row_index, col_index,
                QTableWidgetItem("" if cell is None else str(cell))
            )
    header = table_widget.horizontalHeader()
    col_count = table_widget.columnCount()
    for c in range(col_count):
        mode = (QHeaderView.ResizeMode.Stretch
                if c == stretch_col
                else QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(c, mode)


# ===========================================================================
# CUSTOMER AUTHENTICATION DIALOG (shop_login.ui)
# ===========================================================================

class CustomerLoginDialog(CustomerLoginDialogUI, _CustLoginBase):
    """
    Customer sign-in and account creation dialog.
    Sets self.logged_in_customer to the authenticated customer row on success.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setupUi(self)
        self.logged_in_customer = None
        self._connect_signals()

    def _connect_signals(self):
        # TODO: Connect btnSignIn and btnRegister to their handlers below.
        self.btnSignIn.clicked.connect(self._handle_sign_in)
        self.btnRegister.clicked.connect(self._handle_register)

    def _handle_sign_in(self):
        """
        Validates customer credentials against Customers using bcrypt.
        """
        email    = self.edEmail.text().strip()
        password = self.edPassword.text()

        if not email or not password:
            self.lblError.setText("Please enter both email and password.")
            self.lblError.setVisible(True)
            return

        # TODO: Replace the stub below with the real database query & bcrypt check.
        #
        #   STEPS:
        #   1.  Open connection: connection = get_connection()
        #   2.  Write SQL query to fetch customer by CustomerEmail (include PasswordHash).
        #   3.  Fetch row and close connection.
        #   4.  Verify password using check_password(password, row[2]).
        #   5.  If valid, set self.logged_in_customer = row and self.accept().
        #       Otherwise, show error in self.lblError.

        # ── STUB (remove once you implement the database check above) ─────
        if email and password:
            # Fake mock customer: (CustomerID, Email, PasswordHash, FirstName, LastName, Contact)
            self.logged_in_customer = (1, email, "", "John", "Doe", "0300-1234567")
            self.lblError.setVisible(False)
            self.accept()
        else:
            self.lblError.setText("Invalid credentials.")
            self.lblError.setVisible(True)
        # ───────────────────────────────────────────────────────────────────

    def _handle_register(self):
        """
        Registers a new customer into Customers with bcrypt password hashing.
        """
        first_name = self.edRegFirstName.text().strip()
        last_name  = self.edRegLastName.text().strip()
        email      = self.edRegEmail.text().strip()
        contact    = self.edRegContact.text().strip()
        password   = self.edRegPassword.text()
        confirm    = self.edRegConfirm.text()

        if not (first_name and last_name and email and password):
            self.lblError.setText("Please fill in all required fields.")
            self.lblError.setVisible(True)
            return

        if password != confirm:
            self.lblError.setText("Passwords do not match.")
            self.lblError.setVisible(True)
            return

        # TODO: Validate email format (must contain '@' and '.').
        # TODO: Validate contact is digits/dashes only, 10-15 characters.

        # TODO: Write registration query with bcrypt hashing.
        #
        #   STEPS:
        #   1.  Hash password with hash_password(password).
        #   2.  Open connection = get_connection().
        #   3.  Write SQL query to check if email already exists in Customers.
        #   4.  Write SQL query to insert new customer into Customers.
        #   5.  Commit changes.
        #   6.  Fetch newly created customer row and set self.logged_in_customer = row.
        #   7.  Close connection and call self.accept().

        # ── STUB (remove once implemented) ────────────────────────────────
        self.logged_in_customer = (1, email, "", first_name, last_name, contact)
        self.lblError.setVisible(False)
        self.accept()
        # ───────────────────────────────────────────────────────────────────


# ===========================================================================
# STOREFRONT MAIN WINDOW (storefront.ui)
# ===========================================================================

class StorefrontWindow(StorefrontWindowUI, _StorefrontBase):
    """
    Main storefront interface with 3 tabs:
    - Shop            : Browse products & view item details
    - Cart & Checkout : Cart list, vouchers, loyalty points, payment & place order
    - My Account      : Customer details, password update, loyalty card & followed categories
    """

    def __init__(self, customer=None, parent=None):
        super().__init__(parent)
        self.setupUi(self)
        self.customer = customer  # (CustomerID, Email, PasswordHash, FirstName, LastName, Contact)
        self._cart_items = []     # List of dicts: {barcode, name, qty, unit_price}
        self._voucher_discount_pct = 0.0
        self._voucher_categories = set()  # Set of CategoryNames eligible for the active voucher
        self._points_redeemed = 0
        self._points_val = 0.0

        self._init_customer_session()
        self._connect_signals()
        self.refresh()

    def _init_customer_session(self):
        """Displays the welcome name on the top bar."""
        if self.customer:
            name = f"{self.customer[3]} {self.customer[4]}".strip()
            self.lblWelcome.setText(f"Welcome, {name}")
        else:
            self.lblWelcome.setText("Welcome, Guest")

    def _connect_signals(self):
        # Top bar
        self.btnLogout.clicked.connect(self._handle_logout)

        # Tab: Shop
        # TODO: Connect edSearch.textChanged to _filter_products.
        # TODO: Connect cmbCategory.currentIndexChanged to _filter_products.
        # TODO: Connect tblShopProducts.itemSelectionChanged to _load_product_detail.
        # TODO: Connect btnAddToCart.clicked to _add_to_cart.
        self.edSearch.textChanged.connect(self._filter_products)
        self.cmbCategory.currentIndexChanged.connect(self._filter_products)
        self.tblShopProducts.itemSelectionChanged.connect(self._load_product_detail)
        self.btnAddToCart.clicked.connect(self._add_to_cart)

        # Tab: Cart & Checkout
        # TODO: Connect btnRemoveFromCart.clicked to _remove_from_cart.
        # TODO: Connect btnApplyVoucher.clicked to _apply_voucher.
        # TODO: Connect btnApplyPoints.clicked to _apply_points.
        # TODO: Connect btnPlaceOrder.clicked to _place_order.
        self.btnRemoveFromCart.clicked.connect(self._remove_from_cart)
        self.btnApplyVoucher.clicked.connect(self._apply_voucher)
        self.btnApplyPoints.clicked.connect(self._apply_points)
        self.btnPlaceOrder.clicked.connect(self._place_order)

        # Tab: My Account
        # TODO: Connect btnSaveAccount.clicked to _save_account.
        self.btnSaveAccount.clicked.connect(self._save_account)

    def refresh(self):
        """Loads categories, shop products, and account profile."""
        self.populate_categories_combo()
        self.populate_shop_products()
        self._load_account_profile()

    def _handle_logout(self):
        """Closes the storefront and returns to the customer login dialog."""
        self.close()
        login = CustomerLoginDialog()
        if login.exec() == QDialog.DialogCode.Accepted and login.logged_in_customer:
            new_window = StorefrontWindow(customer=login.logged_in_customer)
            new_window.show()
            self._keep_ref = new_window

    # ── TAB 1: SHOP ─────────────────────────────────────────────────────────

    def populate_categories_combo(self):
        """Populates cmbCategory with 'All categories' and all Categories from DB."""
        connection = get_connection()
        cursor = connection.cursor()

        # TODO: Write SQL query to fetch all category names.
        cursor.execute("SELECT TOP 0 1")  # ← Replace with your query
        rows = cursor.fetchall()
        connection.close()

        self.cmbCategory.clear()
        self.cmbCategory.addItem("All categories")
        for row in rows:
            self.cmbCategory.addItem(row[0])

    def populate_shop_products(self, search="", category="All categories"):
        """
        Fills tblShopProducts from Products.
        Columns: Name | Category | Price | Warranty | Availability
        """
        connection = get_connection()
        cursor = connection.cursor()

        # TODO: Write parameterised SQL query to fetch in-stock products
        #       with optional search and category filters.
        cursor.execute("SELECT TOP 0 1, 2, 3, 4, 5")  # ← Replace with your query
        rows = cursor.fetchall()
        connection.close()

        _fill_table(self.tblShopProducts, rows, stretch_col=0)

    def _filter_products(self):
        """Triggered when the search text or selected category changes."""
        search = self.edSearch.text().strip()
        cat = self.cmbCategory.currentText()
        self.populate_shop_products(search=search, category=cat)

    def _load_product_detail(self):
        """
        TODO:
        1. Get selected row: row = self.tblShopProducts.currentRow()
        2. If row < 0, return early.
        3. Get product name from col 0: name = self.tblShopProducts.item(row, 0).text()
        4. Write SQL query to fetch product full details by product name from Products.
        5. Populate detail panel:
               self.lblProductName.setText(name_val)
               self.lblProductPrice.setText(f"Rs {sale_price:.2f}")
               self.lblProductWarranty.setText(f"Warranty: {warranty} months")
               self.lblProductDescription.setText(description or "No description available.")
               self.spnShopQty.setMaximum(stock_qty)
           Optional: load image bytes into self.lblProductImage using QPixmap.
        """
        pass

    def _add_to_cart(self):
        """
        TODO:
        1. Ensure a product is selected (self.tblShopProducts.currentRow() >= 0).
        2. Read qty = self.spnShopQty.value().
        3. Get product name from tblShopProducts col 0; fetch Barcode and SalePrice from DB.
        4. Check if product is already in self._cart_items — if so, increase qty instead of adding duplicate.
        5. Append dict {barcode, name, qty, unit_price} to self._cart_items.
        6. Add a row to tblCart: [Name, qty, unit_price, line_total].
        7. Call self._recalculate_cart_totals().
        8. Optionally switch to the Cart tab: self.tabs.setCurrentIndex(1).
        """
        pass

    # ── TAB 2: CART & CHECKOUT ──────────────────────────────────────────────

    def _remove_from_cart(self):
        """
        TODO:
        1. Get selected row: row = self.tblCart.currentRow(); if row < 0 return.
        2. Remove item from self._cart_items at index row.
        3. Remove the row from tblCart: self.tblCart.removeRow(row).
        4. Call self._recalculate_cart_totals().
        """
        pass

    def _apply_voucher(self):
        """
        TODO: Apply Category-Level Voucher Discount
        1. Read code = self.edVoucher.text().strip().
        2. Write SQL query with parameters to fetch active discount information by VoucherCode from Discounts table.
        3. Validate MinOrderAmt / MaxOrderAmt against current cart subtotal.
        4. Write SQL query with parameters to fetch all CategoryNames linked to this DiscountID from CategoryDiscounts table.
        5. If valid:
               self._voucher_discount_pct = DiscountPercentage
               self._voucher_categories = set(fetched_categories)
               self.lblVoucherInfo.setText(f"{DiscountPercentage:.0f}% discount on eligible categories applied!")
           Else:
               self.lblVoucherInfo.setText("Invalid or expired voucher code.")
        6. Call self._recalculate_cart_totals().
        """
        pass

    def _apply_points(self):
        """
        TODO:
        1. Read points = self.spnPointsToRedeem.value().
        2. Validate points <= available points on the loyalty card.
        3. Convert to discount value (e.g. 1 point = Rs 1.00).
        4. Set self._points_redeemed = points; self._points_val = discount_value.
        5. self.lblPointsValue.setText(f"- Rs {discount_value:.2f}")
        6. Call self._recalculate_cart_totals().
        """
        pass

    def _recalculate_cart_totals(self):
        """
        TODO:
        1. Loop through self._cart_items to compute subtotal (sum of qty * unit_price).
        2. Compute voucher discount per item based on product category:
           - For each item in self._cart_items, check its CategoryName (query or look up from Products).
           - If CategoryName is in self._voucher_categories:
                 item_discount = (qty * unit_price) * (self._voucher_discount_pct / 100.0)
                 accumulate item_discount into total_voucher_discount.
           - Items in non-qualifying categories receive no discount.
        3. Points discount = self._points_val (already set in _apply_points).
        4. Compute tax from category tax rates (e.g. fetch TaxRate from Categories and apply per item).
        5. Final total = subtotal - total_voucher_discount - points_discount + tax.
        6. Update labels:
               self.lblSubtotal.setText(f"Rs {subtotal:.2f}")
               self.lblDiscountAmt.setText(f"- Rs {total_voucher_discount:.2f}")
               self.lblPointsAmt.setText(f"- Rs {points_discount:.2f}")
               self.lblTax.setText(f"Rs {tax:.2f}")
               self.lblTotal.setText(f"Rs {total:.2f}")
        """
        pass

    def _place_order(self):
        """
        TODO: MT1 — Complete Sale (Online Store Channel)
        Screen: Online Store → Cart & Checkout → Place order.
        Entities:
        - Written: Orders, OrderItems, Payments, Transactions, Products, LoyaltyCards
        - Read: Categories, Discounts, CategoryDiscounts, Customers

        1. Validate:
           - Cart must have at least 1 item (self._cart_items).
           - Customer must be logged in (self.customer).
           - Delivery address is required: pteDeliveryAddress.toPlainText().strip() must not be empty.
           - For each line item in self._cart_items:
               * Verify PRODUCT.StockQty >= requested qty.
               * Verify qty <= CATEGORY.BuyLimit (if BuyLimit is set for that category).
           - If voucher was applied:
               * Verify voucher code exists in Discounts table.
               * Verify today's date is between StartDate and EndDate.
               * Verify cart subtotal is between MinOrderAmt and MaxOrderAmt (if specified).

        2. Price:
           - Discount: Apply DiscountPercentage only to line items whose category is in CategoryDiscounts (self._voucher_categories).
           - Points: Verify redeemed points <= LoyaltyCards.Points (active card only: ExpiryDate >= today)
             and points value <= remaining amount after voucher discount.
           - Tax: Calculate tax at CATEGORY.TaxRate on the discounted amount per item.

        3. Insert (Online Store Sale):
           - Begin transaction: connection.autocommit = False
           - Orders: Type = 'Online', Status = 'Processing', DeliveryAddress = address, TotalAmt = final total.
             Retrieve new OrderID using SCOPE_IDENTITY().
           - OrderItems: Insert each cart item (OrderID, Barcode, Quantity, PricePaid).
           - Payments: OrderID, Amount = final total, Type = cmbPaymentType ('Card', 'Bank transfer', 'Cash on delivery'),
             Status = 'Pending' if payment type is 'Cash on delivery', otherwise 'Completed' (Paid).
           - Transactions: OrderID, TransactionDate = SYSDATETIME(), Type = 'Sale', Amount = final total.

        4. Update:
           - Products: Decrement StockQty by ordered quantity (StockQty -= qty).
             (Note: Any product that now reaches StockQty <= PreorderAmt appears in the stocker's low-stock list).
           - LoyaltyCards: If customer has an active card, Points += (earned_points - redeemed_points).

        5. Commit & Rollback:
           - Wrap all operations in a try/except block.
           - Any failure rolls back (connection.rollback()), so no order exists without lines, payment, transaction and stock change.
           - On success: connection.commit(), show QMessageBox, clear cart (self._cart_items.clear(), tblCart.setRowCount(0)),
             reset discounts and recalculate totals, and reload account profile.
        """
        pass

    # ── TAB 3: MY ACCOUNT ───────────────────────────────────────────────────

    def _load_account_profile(self):
        """Loads customer details, loyalty card info, and followed categories."""
        if not self.customer:
            return

        customer_id = self.customer[0]
        connection = get_connection()
        cursor = connection.cursor()

        # TODO: Write SQL query to fetch customer details by CustomerID.
        cursor.execute("SELECT TOP 0 1, 2, 3, 4")  # ← Replace with your query
        cust = cursor.fetchone()
        if cust:
            self.lblAccEmail.setText(cust[0])
            self.edAccFirstName.setText(cust[1])
            self.edAccLastName.setText(cust[2])
            self.edAccContact.setText(cust[3] or "")

        # TODO: Write SQL query to fetch loyalty card details by CustomerID.
        cursor.execute("SELECT TOP 0 1, 2, 3, 4")  # ← Replace with your query
        card = cursor.fetchone()
        if card:
            self.lblAccCardCode.setText(card[0])
            self.lblAccExpiry.setText(str(card[1]))
            self.lblAccPoints.setText(str(card[2]))
            self.lblAccCardStatus.setText(card[3])
            # Enable points redemption on Cart tab
            self.lblPointsAvailable.setText(f"Available points: {card[2]}")
            self.spnPointsToRedeem.setEnabled(True)
            self.spnPointsToRedeem.setMaximum(card[2])
            self.btnApplyPoints.setEnabled(True)
        else:
            self.lblAccCardCode.setText("No card assigned")
            self.lblAccExpiry.setText("-")
            self.lblAccPoints.setText("0")
            self.lblAccCardStatus.setText("Inactive")

        # Populate lstFollowCategories with all categories (check those the customer follows)
        self._load_category_follow_list(cursor, customer_id)

        connection.close()

    def _load_category_follow_list(self, cursor, customer_id: int):
        """
        Fills lstFollowCategories with all Categories.
        Items that appear in BrowseCategory for this customer are checked.
        """
        self.lstFollowCategories.clear()

        # TODO: Write SQL query to fetch all category names.
        cursor.execute("SELECT TOP 0 1")  # ← Replace with your query
        all_categories = [row[0] for row in cursor.fetchall()]

        # TODO: Write SQL query to fetch followed category names for this CustomerID from BrowseCategory.
        cursor.execute("SELECT TOP 0 1")  # ← Replace with your query
        followed = {row[0] for row in cursor.fetchall()}

        for cat_name in all_categories:
            item = QListWidgetItem(cat_name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(
                Qt.CheckState.Checked if cat_name in followed else Qt.CheckState.Unchecked
            )
            self.lstFollowCategories.addItem(item)

    def _save_account(self):
        """
        Saves updated profile fields and followed categories.
        """
        if not self.customer:
            return

        customer_id  = self.customer[0]
        first_name   = self.edAccFirstName.text().strip()
        last_name    = self.edAccLastName.text().strip()
        contact      = self.edAccContact.text().strip()
        new_password = self.edAccNewPassword.text()

        # TODO: Validate first_name and last_name are not empty.
        # TODO: Validate contact is digits/dashes only, 10-15 characters.

        # TODO: Write UPDATE query for customer details.
        #
        #   STEPS:
        #   1.  Open connection = get_connection().
        #   2.  Write SQL query to update FirstName, LastName, Contact
        #       (and PasswordHash if new_password is provided).
        #   3.  Save followed categories (call _save_follow_categories).
        #   4.  Commit changes and close connection.
        #   5.  Show success message and reload profile info.
        pass

    def _save_follow_categories(self, cursor, customer_id: int):
        """
        Syncs lstFollowCategories checked state to BrowseCategory table.

        TODO:
        1.  Write SQL query to delete existing followed categories for this CustomerID from BrowseCategory.
        2.  For each checked item in lstFollowCategories, write SQL query to insert
            into BrowseCategory (CustomerID, CategoryName).
        Note: Call this method INSIDE _save_account before connection.commit().
        """
        pass


# ===========================================================================
# APPLICATION ENTRY POINT
# ===========================================================================

def main():
    app = QApplication(sys.argv)

    # Classic Windows style look
    app.setStyle("Windows")
    app.setStyleSheet("")

    # Step 1: Customer sign in / register dialog
    login = CustomerLoginDialog()
    if login.exec() != QDialog.DialogCode.Accepted or not login.logged_in_customer:
        sys.exit(0)

    # Step 2: Open customer storefront window
    store = StorefrontWindow(customer=login.logged_in_customer)
    store.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
