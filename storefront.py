"""
storefront.py  –  Online Storefront & Customer Portal
=====================================================
Database  : RetailStoreDB  (SQL Server)
Driver    : pyodbc  (pip install pyodbc)
Security  : bcrypt  (pip install bcrypt)
Auth      : Windows Authentication
Server    : .\\SQLEXPRESS
"""

import sys
import os
import re
import pyodbc
import bcrypt
from pathlib import Path
from dotenv import load_dotenv
from PyQt6 import uic
from PyQt6.QtCore import Qt, QDate
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QApplication, QDialog, QMainWindow,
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
    Returns an open pyodbc connection to RetailStoreDB via Windows Auth.
    Loads server/database from .env if available, falling back to .\\SQLEXPRESS.
    """
    dotenv_path = Path(__file__).parent / ".env"
    load_dotenv(dotenv_path=dotenv_path, override=True)

    server = os.getenv("server") or ".\\SQLEXPRESS"
    database = os.getenv("database") or "RetailStoreDB"

    connection_string = (
        "Driver={ODBC Driver 18 for SQL Server};"
        f"Server={server};"
        f"Database={database};"
        "Trusted_Connection=yes;"
        "Encrypt=yes;"
        "TrustServerCertificate=yes;"
    )
    return pyodbc.connect(connection_string)


# ===========================================================================
# PASSWORD SECURITY (bcrypt)
# ===========================================================================

def hash_password(plain_password: str) -> str:
    """Hashes a plaintext password with bcrypt. Returns a UTF-8 hash string."""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def check_password(plain_password: str, hashed_password: str) -> bool:
    """Returns True if plain_password matches the stored bcrypt hash."""
    if not hashed_password:
        return False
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
    """Clears table_widget, inserts rows, and sets column resizing."""
    table_widget.setRowCount(0)
    for row_index, row_data in enumerate(rows):
        table_widget.insertRow(row_index)
        for col_index, cell in enumerate(row_data):
            table_widget.setItem(
                row_index, col_index,
                QTableWidgetItem("" if cell is None else str(cell))
            )
    header = table_widget.horizontalHeader()
    for c in range(table_widget.columnCount()):
        mode = (
            QHeaderView.ResizeMode.Stretch
            if c == stretch_col
            else QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(c, mode)


# ===========================================================================
# CUSTOMER AUTHENTICATION DIALOG
# ===========================================================================

class CustomerLoginDialog(CustomerLoginDialogUI, _CustLoginBase):
    """
    Customer sign-in and account creation dialog.
    Sets self.logged_in_customer to a tuple:
        (CustomerID, CustomerEmail, PasswordHash, FirstName, LastName, Contact)
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setupUi(self)
        self.logged_in_customer = None
        self.tabs.setCurrentIndex(0)  # Default to Sign In tab
        self._connect_signals()

    def _connect_signals(self):
        self.btnSignIn.clicked.connect(self._handle_sign_in)
        self.edPassword.returnPressed.connect(self._handle_sign_in)
        self.btnRegister.clicked.connect(self._handle_register)
        self.edRegConfirm.returnPressed.connect(self._handle_register)
        self.tabs.currentChanged.connect(lambda _: self.lblError.setVisible(False))

    def _show_error(self, message: str):
        self.lblError.setText(message)
        self.lblError.setVisible(True)

    def _handle_sign_in(self):
        """Validates customer credentials against Customers using bcrypt."""
        email = self.edEmail.text().strip()
        password = self.edPassword.text()

        if not email or not password:
            self._show_error("Please enter both email and password.")
            return

        connection = get_connection()
        try:
            cursor = connection.cursor()
            cursor.execute("""
                SELECT CustomerID, CustomerEmail, PasswordHash, FirstName, LastName, Contact
                FROM Customers
                WHERE CustomerEmail = ?
            """, (email,))
            row = cursor.fetchone()
        except Exception as e:
            self._show_error(f"Database error: {e}")
            return
        finally:
            connection.close()

        if row is None or not check_password(password, row[2]):
            self._show_error("Invalid email or password.")
            return

        self.logged_in_customer = tuple(row)
        self.lblError.setVisible(False)
        self.accept()

    def _handle_register(self):
        """Registers a new online customer account into Customers with bcrypt hashing."""
        first_name = self.edRegFirstName.text().strip()
        last_name = self.edRegLastName.text().strip()
        email = self.edRegEmail.text().strip()
        contact = self.edRegContact.text().strip()
        password = self.edRegPassword.text()
        confirm = self.edRegConfirm.text()

        if not (first_name and last_name and email and password):
            self._show_error("Please fill in all required fields.")
            return

        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            self._show_error("Please enter a valid email address.")
            return

        if contact and not re.fullmatch(r"[0-9\-]{10,15}", contact):
            self._show_error("Contact must be 10-15 digits/dashes (e.g. 0300-1234567).")
            return

        if password != confirm:
            self._show_error("Passwords do not match.")
            return

        pwd_hash = hash_password(password)
        contact_val = contact if contact else None

        connection = get_connection()
        try:
            cursor = connection.cursor()
            cursor.execute("SELECT 1 FROM Customers WHERE CustomerEmail = ?", (email,))
            if cursor.fetchone() is not None:
                self._show_error("An account with this email already exists.")
                return

            cursor.execute("""
                INSERT INTO Customers (CustomerEmail, PasswordHash, FirstName, LastName, Contact)
                OUTPUT inserted.CustomerID
                VALUES (?, ?, ?, ?, ?)
            """, (email, pwd_hash, first_name, last_name, contact_val))
            new_id = cursor.fetchone()[0]
            connection.commit()

            self.logged_in_customer = (new_id, email, pwd_hash, first_name, last_name, contact_val)
            self.lblError.setVisible(False)
            self.accept()
        except pyodbc.IntegrityError:
            connection.rollback()
            self._show_error("This email is already registered.")
        except Exception as e:
            connection.rollback()
            self._show_error(f"Registration failed: {e}")
        finally:
            connection.close()


# ===========================================================================
# STOREFRONT MAIN WINDOW
# ===========================================================================

class StorefrontWindow(StorefrontWindowUI, _StorefrontBase):
    """
    Customer-facing storefront with 3 tabs:
    - Shop            : Browse products (followed categories first) & inspect details
    - Cart & Checkout : Cart management, category vouchers, loyalty points & order placement
    - My Account      : Profile editing, password update, loyalty card & followed categories
    """

    def __init__(self, customer=None, parent=None):
        super().__init__(parent)
        self.setupUi(self)
        self.customer = list(customer) if customer else None
        self.logged_out = False

        # Cart & Pricing State
        # Each item: {'barcode': str, 'name': str, 'qty': int, 'unit_price': float, 'category': str}
        self._cart_items = []
        self._active_voucher = None  # {'code': str, 'pct': float, 'categories': set, 'min_amt': float, 'max_amt': float}
        self._cashback_rate = 0.0
        self._available_points = 0
        self._card_active = False
        self._points_redeemed = 0
        self._points_val = 0.0
        self._final_total = 0.0

        self._init_customer_session()
        self._connect_signals()
        self.refresh()

    def _init_customer_session(self):
        if self.customer:
            name = f"{self.customer[3]} {self.customer[4]}".strip()
            self.lblWelcome.setText(f"Welcome, {name}")
        else:
            self.lblWelcome.setText("Welcome, Guest")

    def _connect_signals(self):
        # Top bar
        self.btnLogout.clicked.connect(self._handle_logout)

        # Tab 1: Shop
        self.edSearch.textChanged.connect(self._filter_products)
        self.cmbCategory.currentIndexChanged.connect(self._filter_products)
        self.tblShopProducts.itemSelectionChanged.connect(self._load_product_detail)
        self.btnAddToCart.clicked.connect(self._add_to_cart)

        # Tab 2: Cart & Checkout
        self.btnRemoveFromCart.clicked.connect(self._remove_from_cart)
        self.btnApplyVoucher.clicked.connect(self._apply_voucher)
        self.btnApplyPoints.clicked.connect(self._apply_points)
        self.btnPlaceOrder.clicked.connect(self._place_order)

        # Tab 3: My Account
        self.btnSaveAccount.clicked.connect(self._save_account)

        # Tab 4: Order History
        self.btnRefreshHistory.clicked.connect(self._load_order_history)

    def refresh(self):
        """Reloads categories, product catalog (with followed categories first), account info, and order history."""
        self.populate_categories_combo()
        self._filter_products()
        self._load_account_profile()
        self._load_order_history()

    def _handle_logout(self):
        """Signs out and signals main() to return to CustomerLoginDialog."""
        self.logged_out = True
        self.close()

    def _load_order_history(self):
        """Populates tblOrderHistory with orders and payment status."""
        if not self.customer:
            self.tblOrderHistory.setRowCount(0)
            return

        connection = get_connection()
        try:
            cursor = connection.cursor()
            cursor.execute("""
                SELECT o.OrderID, o.OrderDate, o.Type, o.TotalAmt, o.Status,
                       ISNULL(p.Status, 'N/A') AS PaymentStatus
                FROM Orders o
                LEFT JOIN Payments p ON o.OrderID = p.OrderID
                ORDER BY o.OrderDate DESC
            """)
            rows = cursor.fetchall()
        finally:
            connection.close()

        formatted = [
            (
                r[0],
                r[1].strftime("%Y-%m-%d %H:%M") if hasattr(r[1], "strftime") else str(r[1]),
                r[2],
                f"Rs {float(r[3]):.2f}",
                r[4],
                r[5],
            )
            for r in rows
        ]
        _fill_table(self.tblOrderHistory, formatted, stretch_col=1)

    # ── TAB 1: SHOP ─────────────────────────────────────────────────────────

    def populate_categories_combo(self):
        """Populates cmbCategory with 'All categories' and all Categories from DB."""
        current_selection = self.cmbCategory.currentText()
        connection = get_connection()
        try:
            cursor = connection.cursor()
            cursor.execute("SELECT CategoryName FROM Categories ORDER BY CategoryName")
            rows = cursor.fetchall()
        finally:
            connection.close()

        self.cmbCategory.blockSignals(True)
        self.cmbCategory.clear()
        self.cmbCategory.addItem("All categories")
        for row in rows:
            self.cmbCategory.addItem(row[0])

        idx = self.cmbCategory.findText(current_selection)
        if idx >= 0:
            self.cmbCategory.setCurrentIndex(idx)
        self.cmbCategory.blockSignals(False)

    def populate_shop_products(self, search="", category="All categories"):
        """
        Fills tblShopProducts from Products.
        Followed categories (in BrowseCategory) are listed first.
        Columns: Name | Category | Price | Warranty | Availability
        Stores Barcode in Qt.ItemDataRole.UserRole on column 0.
        """
        customer_id = self.customer[0] if self.customer else -1

        query = """
            SELECT
                p.Barcode,
                p.Name,
                p.CategoryName,
                p.SalePrice,
                p.WarrantyPeriod,
                p.StockQty
            FROM Products p
            LEFT JOIN BrowseCategory bc
                ON p.CategoryName = bc.CategoryName
               AND bc.CustomerID = ?
            WHERE p.StockQty > 0
        """
        params = [customer_id]

        if search:
            query += " AND (p.Name LIKE ? OR p.Description LIKE ? OR p.CategoryName LIKE ?)"
            wildcard = f"%{search}%"
            params.extend([wildcard, wildcard, wildcard])

        if category and category != "All categories":
            query += " AND p.CategoryName = ?"
            params.append(category)

        query += " ORDER BY CASE WHEN bc.CategoryName IS NOT NULL THEN 0 ELSE 1 END, p.Name ASC"

        connection = get_connection()
        try:
            cursor = connection.cursor()
            cursor.execute(query, params)
            rows = cursor.fetchall()
        finally:
            connection.close()

        self.tblShopProducts.setRowCount(0)
        for row_idx, r in enumerate(rows):
            barcode, name, cat_name, sale_price, warranty, stock_qty = r
            warranty_str = f"{warranty} mos" if warranty and int(warranty) > 0 else "No warranty"
            avail_str = f"In stock ({stock_qty})"

            display_vals = [
                str(name),
                str(cat_name),
                f"Rs {float(sale_price):.2f}",
                warranty_str,
                avail_str
            ]

            self.tblShopProducts.insertRow(row_idx)
            for col_idx, val in enumerate(display_vals):
                item = QTableWidgetItem(val)
                if col_idx == 0:
                    item.setData(Qt.ItemDataRole.UserRole, str(barcode))
                self.tblShopProducts.setItem(row_idx, col_idx, item)

        header = self.tblShopProducts.horizontalHeader()
        for c in range(self.tblShopProducts.columnCount()):
            mode = (
                QHeaderView.ResizeMode.Stretch
                if c == 0
                else QHeaderView.ResizeMode.ResizeToContents
            )
            header.setSectionResizeMode(c, mode)

    def _filter_products(self, *args):
        """Triggered when search text or selected category changes."""
        search = self.edSearch.text().strip()
        cat = self.cmbCategory.currentText()
        self.populate_shop_products(search=search, category=cat)

    def _load_product_detail(self):
        """Loads selected product specifications and image into grpProductDetail."""
        row = self.tblShopProducts.currentRow()
        if row < 0:
            return

        name_item = self.tblShopProducts.item(row, 0)
        if name_item is None:
            return

        barcode = name_item.data(Qt.ItemDataRole.UserRole)
        if not barcode:
            return

        connection = get_connection()
        try:
            cursor = connection.cursor()
            cursor.execute("""
                SELECT p.Name, p.SalePrice, p.WarrantyPeriod, p.Description,
                       p.StockQty, p.Image, c.BuyLimit
                FROM Products p
                JOIN Categories c ON p.CategoryName = c.CategoryName
                WHERE p.Barcode = ?
            """, (barcode,))
            prod = cursor.fetchone()
        finally:
            connection.close()

        if prod is None:
            return

        name_val, sale_price, warranty, description, stock_qty, image_raw, buy_limit = prod

        self.lblProductName.setText(str(name_val))
        self.lblProductPrice.setText(f"Rs {float(sale_price):.2f}")
        warranty_text = f"Warranty: {warranty} months" if warranty and int(warranty) > 0 else "Warranty: None"
        if buy_limit is not None and int(buy_limit) > 0:
            warranty_text += f"  |  Max per order: {int(buy_limit)}"
        self.lblProductWarranty.setText(warranty_text)
        self.lblProductDescription.setText(description if description else "No description available.")

        max_qty = int(stock_qty)
        if buy_limit is not None and int(buy_limit) > 0:
            max_qty = min(max_qty, int(buy_limit))
        self.spnShopQty.setMaximum(max(1, max_qty))
        self.spnShopQty.setValue(1)

        # Load product thumbnail if available
        self.lblProductImage.clear()
        if image_raw and str(image_raw).strip() and str(image_raw).strip() != "None.jpg":
            clean_rel = str(image_raw).lstrip("/")
            full_path = os.path.normpath(os.path.join(_HERE, clean_rel))
            if os.path.exists(full_path):
                pixmap = QPixmap(full_path).scaled(
                    120, 120,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation
                )
                if not pixmap.isNull():
                    self.lblProductImage.setPixmap(pixmap)
                    return

        self.lblProductImage.setText("No image")

    def _add_to_cart(self):
        """Validates stock & category buy limits, then adds/merges item into tblCart."""
        row = self.tblShopProducts.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Selection Required", "Please select a product from the list first.")
            return

        name_item = self.tblShopProducts.item(row, 0)
        if name_item is None:
            return

        barcode = str(name_item.data(Qt.ItemDataRole.UserRole))
        add_qty = int(self.spnShopQty.value())

        connection = get_connection()
        try:
            cursor = connection.cursor()
            cursor.execute("""
                SELECT p.Name, p.SalePrice, p.StockQty, p.CategoryName, c.BuyLimit
                FROM Products p
                JOIN Categories c ON p.CategoryName = c.CategoryName
                WHERE p.Barcode = ?
            """, (barcode,))
            prod = cursor.fetchone()
        finally:
            connection.close()

        if prod is None:
            QMessageBox.warning(self, "Unavailable", "Selected product could not be found.")
            return

        prod_name, sale_price, stock_qty, category_name, buy_limit = prod
        unit_price = float(sale_price)
        stock_qty = int(stock_qty)

        # Check existing quantity already in cart
        existing_item = next((item for item in self._cart_items if item["barcode"] == barcode), None)
        current_qty = existing_item["qty"] if existing_item else 0
        proposed_qty = current_qty + add_qty

        if proposed_qty > stock_qty:
            QMessageBox.warning(
                self, "Insufficient Stock",
                f"Only {stock_qty} unit(s) of '{prod_name}' are currently in stock."
            )
            return

        if buy_limit is not None and int(buy_limit) > 0 and proposed_qty > int(buy_limit):
            QMessageBox.warning(
                self, "Buy Limit Reached",
                f"Maximum allowed quantity per order for '{prod_name}' is {int(buy_limit)}."
            )
            return

        if existing_item:
            existing_item["qty"] = proposed_qty
            existing_item["unit_price"] = unit_price
        else:
            self._cart_items.append({
                "barcode": barcode,
                "name": str(prod_name),
                "qty": add_qty,
                "unit_price": unit_price,
                "category": str(category_name)
            })

        self._sync_cart_table()
        self._recalculate_cart_totals()
        self.statusbar.showMessage(f"Added {add_qty} x {prod_name} to cart.", 3000)

    def _sync_cart_table(self):
        """Renders self._cart_items into tblCart (Product | Qty | Unit Price | Discount | Line Total)."""
        self.tblCart.setColumnCount(5)
        self.tblCart.setHorizontalHeaderLabels(["Product", "Qty", "Unit Price", "Discount", "Line Total"])
        self.tblCart.setRowCount(0)

        running_voucher_discount = 0.0
        for row_idx, item in enumerate(self._cart_items):
            line_subtotal = item["qty"] * item["unit_price"]
            line_discount = 0.0

            if self._active_voucher is not None:
                if item["category"] in self._active_voucher["categories"]:
                    max_cap = self._active_voucher["max_amt"]
                    if running_voucher_discount < max_cap:
                        raw_disc = line_subtotal * (self._active_voucher["pct"] / 100.0)
                        line_discount = min(raw_disc, max_cap - running_voucher_discount)
                        running_voucher_discount += line_discount

            line_total = round(line_subtotal - line_discount, 2)
            disc_str = f"- Rs {line_discount:.2f}" if line_discount > 0 else "Rs 0.00"
            row_vals = [
                item["name"],
                str(item["qty"]),
                f"Rs {item['unit_price']:.2f}",
                disc_str,
                f"Rs {line_total:.2f}",
            ]
            self.tblCart.insertRow(row_idx)
            for col_idx, val in enumerate(row_vals):
                self.tblCart.setItem(row_idx, col_idx, QTableWidgetItem(val))

        header = self.tblCart.horizontalHeader()
        for c in range(self.tblCart.columnCount()):
            mode = (
                QHeaderView.ResizeMode.Stretch
                if c == 0
                else QHeaderView.ResizeMode.ResizeToContents
            )
            header.setSectionResizeMode(c, mode)

    # ── TAB 2: CART & CHECKOUT ──────────────────────────────────────────────

    def _remove_from_cart(self):
        """Removes the selected row from self._cart_items and tblCart, then recalculates."""
        row = self.tblCart.currentRow()
        if row < 0 or row >= len(self._cart_items):
            return

        self._cart_items.pop(row)
        self._sync_cart_table()
        self._recalculate_cart_totals()

    def _apply_voucher(self):
        """Validates voucher code against Discounts and CategoryDiscounts."""
        code = self.edVoucher.text().strip()
        if not code:
            self._active_voucher = None
            self.lblVoucherInfo.setStyleSheet("color: #c0392b;")
            self.lblVoucherInfo.setText("Please enter a voucher code.")
            self._recalculate_cart_totals()
            return

        subtotal = sum(item["qty"] * item["unit_price"] for item in self._cart_items)

        connection = get_connection()
        try:
            cursor = connection.cursor()
            cursor.execute("""
                SELECT DiscountID, DiscountPercentage, MinOrderAmt, MaxOrderAmt
                FROM Discounts
                WHERE VoucherCode = ?
                  AND StartDate <= CAST(GETDATE() AS DATE)
                  AND EndDate >= CAST(GETDATE() AS DATE)
            """, (code,))
            disc = cursor.fetchone()

            if disc is None:
                self._active_voucher = None
                self.lblVoucherInfo.setStyleSheet("color: #c0392b;")
                self.lblVoucherInfo.setText("Invalid or expired voucher code.")
                self._recalculate_cart_totals()
                return

            discount_id, pct, min_amt, max_amt = disc
            min_amt = float(min_amt or 0.0)
            max_amt = float(max_amt) if (max_amt is not None and float(max_amt) > 0) else float("inf")

            if subtotal < min_amt:
                self._active_voucher = None
                self.lblVoucherInfo.setStyleSheet("color: #c0392b;")
                self.lblVoucherInfo.setText(f"Minimum order of Rs {min_amt:.2f} required for this voucher.")
                self._recalculate_cart_totals()
                return

            cursor.execute("SELECT CategoryName FROM CategoryDiscounts WHERE DiscountID = ?", (discount_id,))
            eligible_cats = {r[0] for r in cursor.fetchall()}
        finally:
            connection.close()

        self._active_voucher = {
            "code": code,
            "pct": float(pct),
            "categories": eligible_cats,
            "min_amt": min_amt,
            "max_amt": max_amt
        }
        self.lblVoucherInfo.setStyleSheet("color: #27ae60;")
        self.lblVoucherInfo.setText(f"{float(pct):.0f}% discount on eligible categories applied!")
        self._recalculate_cart_totals()

    def _apply_points(self):
        """Applies loyalty points redemption using the customer's card CashbackRate."""
        if not self._card_active or self._available_points <= 0:
            QMessageBox.warning(self, "Unavailable", "No active loyalty card with redeemable points.")
            return

        points = int(self.spnPointsToRedeem.value())
        if points > self._available_points:
            QMessageBox.warning(self, "Invalid Points", f"You only have {self._available_points} points available.")
            return

        discount_val = round(points * (self._cashback_rate / 100.0), 2)
        self._points_redeemed = points
        self._points_val = discount_val
        self.lblPointsValue.setText(f"{points} pts = - Rs {discount_val:.2f}")
        self._recalculate_cart_totals()

    def _recalculate_cart_totals(self):
        """Recomputes subtotal, category voucher discounts, points discount, category tax, and final total."""
        subtotal = sum(item["qty"] * item["unit_price"] for item in self._cart_items)

        # Re-validate active voucher minimum if cart changed
        if self._active_voucher is not None and subtotal < self._active_voucher["min_amt"]:
            self._active_voucher = None
            self.lblVoucherInfo.setStyleSheet("color: #c0392b;")
            self.lblVoucherInfo.setText("Voucher removed (subtotal fell below minimum).")

        # Fetch category tax rates in one query
        tax_rates = {}
        if self._cart_items:
            connection = get_connection()
            try:
                cursor = connection.cursor()
                cursor.execute("SELECT CategoryName, ISNULL(TaxRate, 0) FROM Categories")
                tax_rates = {r[0]: float(r[1]) for r in cursor.fetchall()}
            finally:
                connection.close()

        total_voucher_discount = 0.0
        total_tax = 0.0

        for item in self._cart_items:
            line_subtotal = item["qty"] * item["unit_price"]
            line_discount = 0.0

            if self._active_voucher is not None:
                if item["category"] in self._active_voucher["categories"]:
                    max_cap = self._active_voucher["max_amt"]
                    if total_voucher_discount < max_cap:
                        raw_disc = line_subtotal * (self._active_voucher["pct"] / 100.0)
                        line_discount = min(raw_disc, max_cap - total_voucher_discount)
                        total_voucher_discount += line_discount

            discounted_line = line_subtotal - line_discount
            rate = tax_rates.get(item["category"], 0.0)
            total_tax += discounted_line * (rate / 100.0)

        # Cap points discount so total never goes negative
        max_redeemable_rs = max(0.0, (subtotal - total_voucher_discount) + total_tax)
        effective_points_discount = min(self._points_val, max_redeemable_rs)

        final_total = max(0.0, (subtotal - total_voucher_discount) + total_tax - effective_points_discount)
        self._final_total = round(final_total, 2)

        self.lblSubtotal.setText(f"Rs {subtotal:.2f}")
        self.lblDiscountAmt.setText(f"- Rs {total_voucher_discount:.2f}")
        self.lblPointsAmt.setText(f"- Rs {effective_points_discount:.2f}")
        self.lblTax.setText(f"Rs {total_tax:.2f}")
        self.lblTotal.setText(f"Rs {self._final_total:.2f}")
        self._sync_cart_table()

    def _place_order(self):
        """
        MT1 — Complete Sale (Online Store Channel)
        Atomically creates Orders, OrderItems, Payments, and Transactions,
        decrements Products.StockQty, and updates LoyaltyCards.Points.
        """
        if not self.customer:
            QMessageBox.warning(self, "Sign In Required", "Please sign in to place an order.")
            return

        if not self._cart_items:
            QMessageBox.warning(self, "Empty Cart", "Your shopping cart is empty.")
            return

        delivery_address = self.pteDeliveryAddress.toPlainText().strip()
        if not delivery_address:
            QMessageBox.warning(self, "Delivery Address Required", "Please enter your delivery address.")
            return

        customer_id = self.customer[0]
        payment_type = self.cmbPaymentType.currentText().strip()
        payment_status = "Pending" if payment_type == "Cash on delivery" else "Completed"

        connection = get_connection()
        connection.autocommit = False
        try:
            cursor = connection.cursor()

            # 1. Re-validate stock, buy limits, and fresh prices/tax rates inside transaction
            subtotal = 0.0
            validated_lines = []

            for item in self._cart_items:
                cursor.execute("""
                    SELECT p.Name, p.SalePrice, p.StockQty, p.CategoryName,
                           ISNULL(c.TaxRate, 0), c.BuyLimit
                    FROM Products p
                    JOIN Categories c ON p.CategoryName = c.CategoryName
                    WHERE p.Barcode = ?
                """, (item["barcode"],))
                prod = cursor.fetchone()

                if prod is None:
                    raise ValueError(f"Product '{item['name']}' is no longer available.")

                p_name, sale_price, stock_qty, cat_name, tax_rate, buy_limit = prod
                qty = int(item["qty"])
                unit_price = float(sale_price)

                if qty > int(stock_qty):
                    raise ValueError(f"Insufficient stock for '{p_name}'. Available: {stock_qty}.")

                if buy_limit is not None and int(buy_limit) > 0 and qty > int(buy_limit):
                    raise ValueError(f"'{p_name}' exceeds category buy limit of {int(buy_limit)}.")

                line_sub = unit_price * qty
                subtotal += line_sub
                validated_lines.append({
                    "barcode": item["barcode"],
                    "qty": qty,
                    "line_sub": line_sub,
                    "category": cat_name,
                    "tax_rate": float(tax_rate)
                })

            # 2. Re-validate active voucher if applied
            voucher_pct = 0.0
            voucher_cats = set()
            voucher_max = float("inf")

            if self._active_voucher is not None:
                cursor.execute("""
                    SELECT DiscountID, DiscountPercentage, MinOrderAmt, MaxOrderAmt
                    FROM Discounts
                    WHERE VoucherCode = ?
                      AND StartDate <= CAST(GETDATE() AS DATE)
                      AND EndDate >= CAST(GETDATE() AS DATE)
                """, (self._active_voucher["code"],))
                disc = cursor.fetchone()
                if disc is None:
                    raise ValueError("Applied voucher code has expired or is no longer valid.")

                disc_id, d_pct, d_min, d_max = disc
                if subtotal < float(d_min or 0.0):
                    raise ValueError(f"Cart subtotal no longer meets the voucher minimum of Rs {float(d_min):.2f}.")

                voucher_pct = float(d_pct)
                voucher_max = float(d_max) if (d_max is not None and float(d_max) > 0) else float("inf")

                cursor.execute("SELECT CategoryName FROM CategoryDiscounts WHERE DiscountID = ?", (disc_id,))
                voucher_cats = {r[0] for r in cursor.fetchall()}

            # 3. Compute exact line PricePaid (discounted + tax) and final total
            total_voucher_disc = 0.0
            total_tax = 0.0

            for line in validated_lines:
                line_disc = 0.0
                if voucher_pct > 0 and line["category"] in voucher_cats and total_voucher_disc < voucher_max:
                    raw_disc = line["line_sub"] * (voucher_pct / 100.0)
                    line_disc = min(raw_disc, voucher_max - total_voucher_disc)
                    total_voucher_disc += line_disc

                discounted_sub = line["line_sub"] - line_disc
                line_tax = discounted_sub * (line["tax_rate"] / 100.0)
                total_tax += line_tax
                line["price_paid"] = round(discounted_sub + line_tax, 2)

            # 4. Validate loyalty card & redeemed points
            cursor.execute("""
                SELECT CardCode, Points, CashbackRate,
                       CASE WHEN GETDATE() > ExpiryDate THEN 'Inactive' ELSE 'Active' END
                FROM LoyaltyCards
                WHERE CustomerID = ?
            """, (customer_id,))
            card = cursor.fetchone()

            redeemed_pts = int(self._points_redeemed)
            points_discount = 0.0

            if redeemed_pts > 0:
                if card is None or card[3] != "Active":
                    raise ValueError("Your loyalty card is inactive or missing.")
                if redeemed_pts > int(card[1]):
                    raise ValueError("Insufficient loyalty points balance.")
                points_discount = round(redeemed_pts * (float(card[2]) / 100.0), 2)

            pre_points_total = (subtotal - total_voucher_disc) + total_tax
            points_discount = min(points_discount, max(0.0, pre_points_total))
            final_total = round(max(0.0, pre_points_total - points_discount), 2)

            # 5. Insert Order, OrderItems, Payment, Transaction
            cursor.execute("""
                INSERT INTO Orders (OrderDate, Status, TotalAmt, Type, DeliveryAddress)
                OUTPUT inserted.OrderID
                VALUES (GETDATE(), 'Processing', ?, 'Online', ?)
            """, (final_total, delivery_address))
            new_order_id = cursor.fetchone()[0]

            for line in validated_lines:
                cursor.execute("""
                    INSERT INTO OrderItems (OrderID, Barcode, Quantity, PricePaid)
                    VALUES (?, ?, ?, ?)
                """, (new_order_id, line["barcode"], line["qty"], line["price_paid"]))

                cursor.execute("""
                    UPDATE Products
                    SET StockQty = StockQty - ?
                    WHERE Barcode = ?
                """, (line["qty"], line["barcode"]))

            cursor.execute("""
                INSERT INTO Payments (OrderID, Amount, Type, Status)
                VALUES (?, ?, ?, ?)
            """, (new_order_id, final_total, payment_type, payment_status))

            cursor.execute("""
                INSERT INTO Transactions (OrderID, TransactionDate, Type, Amount)
                VALUES (?, GETDATE(), 'Sale', ?)
            """, (new_order_id, final_total))

            # 6. Update loyalty points if card is active
            if card is not None and card[3] == "Active":
                cashback_rate = float(card[2] or 0.0)
                earned_pts = int(final_total * (cashback_rate / 100.0))
                cursor.execute("""
                    UPDATE LoyaltyCards
                    SET Points = Points + ? - ?
                    WHERE CardCode = ?
                """, (earned_pts, redeemed_pts, card[0]))

            connection.commit()

            QMessageBox.information(
                self,
                "Order Placed",
                f"Thank you! Your online order #{new_order_id} has been placed.\nTotal Paid: Rs {final_total:.2f}"
            )

            # Reset cart and checkout widgets
            self._cart_items.clear()
            self._active_voucher = None
            self._points_redeemed = 0
            self._points_val = 0.0
            self.edVoucher.clear()
            self.lblVoucherInfo.clear()
            self.spnPointsToRedeem.setValue(0)
            self.lblPointsValue.clear()
            self._sync_cart_table()
            self._recalculate_cart_totals()
            self.refresh()

        except ValueError as ve:
            connection.rollback()
            QMessageBox.warning(self, "Order Validation", str(ve))
        except Exception as e:
            connection.rollback()
            QMessageBox.critical(self, "Order Error", f"Could not complete order:\n{e}")
        finally:
            connection.close()

    # ── TAB 3: MY ACCOUNT ───────────────────────────────────────────────────

    def _load_account_profile(self):
        """Loads customer profile, loyalty card info, and followed categories."""
        if not self.customer:
            return

        customer_id = self.customer[0]
        connection = get_connection()
        try:
            cursor = connection.cursor()
            cursor.execute("""
                SELECT CustomerEmail, FirstName, LastName, Contact
                FROM Customers
                WHERE CustomerID = ?
            """, (customer_id,))
            cust = cursor.fetchone()
            if cust:
                self.lblAccEmail.setText(cust[0] or "-")
                self.edAccFirstName.setText(cust[1] or "")
                self.edAccLastName.setText(cust[2] or "")
                self.edAccContact.setText(cust[3] or "")
                self.edAccNewPassword.clear()

            cursor.execute("""
                SELECT CardCode, ExpiryDate, Points, CashbackRate,
                       CASE WHEN GETDATE() > ExpiryDate THEN 'Inactive' ELSE 'Active' END AS Status
                FROM LoyaltyCards
                WHERE CustomerID = ?
            """, (customer_id,))
            card = cursor.fetchone()
            if card:
                code, expiry, points, cashback_rate, status = card
                self._available_points = int(points or 0)
                self._cashback_rate = float(cashback_rate or 0.0)
                self._card_active = (status == "Active")

                self.lblAccCardCode.setText(str(code))
                self.lblAccExpiry.setText(str(expiry))
                self.lblAccPoints.setText(str(self._available_points))
                self.lblAccCardStatus.setText(status)

                if self._card_active:
                    self.lblPointsAvailable.setText(
                        f"Available points: {self._available_points} (Rate: {self._cashback_rate:.1f}%)"
                    )
                    self.spnPointsToRedeem.setEnabled(True)
                    self.spnPointsToRedeem.setMaximum(max(0, self._available_points))
                    self.btnApplyPoints.setEnabled(True)
                else:
                    self.lblPointsAvailable.setText("Loyalty card is expired")
                    self.spnPointsToRedeem.setEnabled(False)
                    self.btnApplyPoints.setEnabled(False)
            else:
                self._available_points = 0
                self._cashback_rate = 0.0
                self._card_active = False

                self.lblAccCardCode.setText("No card assigned")
                self.lblAccExpiry.setText("-")
                self.lblAccPoints.setText("0")
                self.lblAccCardStatus.setText("Inactive")

                self.lblPointsAvailable.setText("No loyalty card on this account")
                self.spnPointsToRedeem.setEnabled(False)
                self.btnApplyPoints.setEnabled(False)

            self._load_category_follow_list(cursor, customer_id)
        finally:
            connection.close()

    def _load_category_follow_list(self, cursor, customer_id: int):
        """Fills lstFollowCategories with all Categories, ticking those in BrowseCategory."""
        self.lstFollowCategories.clear()

        cursor.execute("SELECT CategoryName FROM Categories ORDER BY CategoryName")
        all_categories = [row[0] for row in cursor.fetchall()]

        cursor.execute("SELECT CategoryName FROM BrowseCategory WHERE CustomerID = ?", (customer_id,))
        followed = {row[0] for row in cursor.fetchall()}

        for cat_name in all_categories:
            item = QListWidgetItem(cat_name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(
                Qt.CheckState.Checked if cat_name in followed else Qt.CheckState.Unchecked
            )
            self.lstFollowCategories.addItem(item)

    def _save_account(self):
        """Validates and saves updated profile fields, optional new password, and followed categories."""
        if not self.customer:
            return

        customer_id = self.customer[0]
        first_name = self.edAccFirstName.text().strip()
        last_name = self.edAccLastName.text().strip()
        contact = self.edAccContact.text().strip()
        new_password = self.edAccNewPassword.text()

        if not first_name or not last_name:
            QMessageBox.warning(self, "Validation Error", "First name and last name are required.")
            return

        if contact and not re.fullmatch(r"[0-9\-]{10,15}", contact):
            QMessageBox.warning(self, "Validation Error", "Contact must be 10-15 digits/dashes.")
            return

        contact_val = contact if contact else None

        connection = get_connection()
        connection.autocommit = False
        try:
            cursor = connection.cursor()
            if new_password:
                pwd_hash = hash_password(new_password)
                cursor.execute("""
                    UPDATE Customers
                    SET FirstName = ?, LastName = ?, Contact = ?, PasswordHash = ?
                    WHERE CustomerID = ?
                """, (first_name, last_name, contact_val, pwd_hash, customer_id))
            else:
                cursor.execute("""
                    UPDATE Customers
                    SET FirstName = ?, LastName = ?, Contact = ?
                    WHERE CustomerID = ?
                """, (first_name, last_name, contact_val, customer_id))

            self._save_follow_categories(cursor, customer_id)
            connection.commit()

            # Update local session name
            self.customer[3] = first_name
            self.customer[4] = last_name
            self.customer[5] = contact_val
            self._init_customer_session()

            QMessageBox.information(self, "Success", "Account details and followed categories saved.")
            self.refresh()
        except Exception as e:
            connection.rollback()
            QMessageBox.critical(self, "Error", f"Could not save account changes:\n{e}")
        finally:
            connection.close()

    def _save_follow_categories(self, cursor, customer_id: int):
        """Syncs lstFollowCategories checked states into BrowseCategory."""
        cursor.execute("DELETE FROM BrowseCategory WHERE CustomerID = ?", (customer_id,))
        for i in range(self.lstFollowCategories.count()):
            item = self.lstFollowCategories.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                cursor.execute(
                    "INSERT INTO BrowseCategory (CustomerID, CategoryName) VALUES (?, ?)",
                    (customer_id, item.text())
                )


# ===========================================================================
# APPLICATION ENTRY POINT
# ===========================================================================

def main():
    app = QApplication(sys.argv)
    app.setStyle("Windows")
    app.setStyleSheet("")

    while True:
        login = CustomerLoginDialog()
        if login.exec() != QDialog.DialogCode.Accepted or not login.logged_in_customer:
            break

        store = StorefrontWindow(customer=login.logged_in_customer)
        store.show()
        app.exec()

        if not store.logged_out:
            break

    sys.exit(0)


if __name__ == "__main__":
    main()
