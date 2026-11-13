"""
main.py  –  Retail Manager (Employees & Managers Portal)
=========================================================
Database  : RetailStoreDB  (SQL Server)
Driver    : pyodbc  (pip install pyodbc)
Security  : bcrypt  (pip install bcrypt)
Auth      : Windows Authentication
Server    : .\\SQLEXPRESS
"""

import sys, os, pyodbc, bcrypt, random, string, re
from PyQt6 import uic
from PyQt6.QtCore import QDate
from PyQt6.QtWidgets import (
    QApplication, QDialog, QMainWindow, QWidget,
    QTableWidgetItem, QHeaderView, QMessageBox, QListWidgetItem, QTableWidget, QFileDialog
)
from PyQt6.QtPrintSupport import QPrinter, QPrintDialog
from PyQt6.QtGui import QTextDocument, QPixmap
from PyQt6.QtCore import Qt
from dotenv import load_dotenv
from pathlib import Path

_HERE = os.path.dirname(os.path.abspath(__file__))

def _ui(filename: str) -> str:
    return os.path.join(_HERE, filename)

# ---------------------------------------------------------------------------
# Load all .ui types once at import time
# ---------------------------------------------------------------------------
LoginDialogUI,      _LoginBase      = uic.loadUiType(_ui("login.ui"))
MainWindowUI,       _MainBase       = uic.loadUiType(_ui("main_window.ui"))
SalePageUI,         _SaleBase       = uic.loadUiType(_ui("sale_page.ui"))
SalesHistPageUI,    _SalesHistBase  = uic.loadUiType(_ui("sales_history_page.ui"))
RefundsPageUI,      _RefundsBase    = uic.loadUiType(_ui("refunds_page.ui"))
ProductsPageUI,     _ProductsBase   = uic.loadUiType(_ui("products_page.ui"))
CatalogRulesPageUI, _CatalogBase    = uic.loadUiType(_ui("categories_discounts_page.ui"))
CustomersPageUI,    _CustomersBase  = uic.loadUiType(_ui("customers_page.ui"))
SuppliersPageUI,    _SuppliersBase  = uic.loadUiType(_ui("suppliers_restock_page.ui"))
EmployeesPageUI,    _EmployeesBase  = uic.loadUiType(_ui("employees_page.ui"))


# ===========================================================================
# DATABASE CONNECTION
# ===========================================================================

def get_connection() -> pyodbc.Connection:
    """
    Returns an open connection to RetailStoreDB via Windows Authentication.
    Always call connection.close() when done.
    """
    current_dir = Path(__file__).parent
    dotenv_path = current_dir / ".env"
    
    # override=True forces Python to discard old cached terminal variables 
    # and read your fresh, fixed .env file values.
    load_dotenv(dotenv_path=dotenv_path, override=True)
    
    connection_string = (
        "Driver={ODBC Driver 18 for SQL Server};"
        f"Server={os.getenv("server")};"
        f"Database={os.getenv("database")};"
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
    """Clears and repopulates a QTableWidget from a list of pyodbc rows."""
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
        mode = (QHeaderView.ResizeMode.Stretch
                if c == stretch_col
                else QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(c, mode)

def insert_row_data(table_widget, row_index, data_list):
    """
    Inserts a row at a specific index in a given QTableWidget and populates it.
    Accessible by any class or module.
    """
    table_widget.insertRow(row_index)
    for col_index, value in enumerate(data_list):
        # QTableWidgetItem strictly requires a string value
        item = QTableWidgetItem(str(value))
        table_widget.setItem(row_index, col_index, item)

def append_row_data(table_widget, data_list):
    """
    Appends a new row of data, or if the product (matching barcode / column 0)
    already exists in the table, updates its quantity (column 2) and line total (column 4)
    using the catalog unit price from data_list[3] so discounts recalculate accurately.
    """
    if not data_list:
        return
    barcode = str(data_list[0]).strip()
    catalog_unit_price = float(data_list[3]) if len(data_list) > 3 else 0.0

    for row in range(table_widget.rowCount()):
        item = table_widget.item(row, 0)
        if item and item.text().strip() == barcode:
            qty_item = table_widget.item(row, 2)
            if qty_item and len(data_list) > 2:
                try:
                    current_qty = int(qty_item.text())
                    added_qty = int(data_list[2])
                    new_qty = current_qty + added_qty
                    qty_item.setText(str(new_qty))
                    undiscounted_total = catalog_unit_price * new_qty
                    if len(data_list) > 3 and table_widget.item(row, 3):
                        table_widget.item(row, 3).setText(str(catalog_unit_price))
                    if len(data_list) > 4 and table_widget.item(row, 4):
                        table_widget.item(row, 4).setText(str(round(undiscounted_total, 2)))
                        table_widget.item(row, 4).setData(Qt.ItemDataRole.UserRole, undiscounted_total)
                    return row
                except (ValueError, TypeError):
                    pass
    current_rows = table_widget.rowCount()
    insert_row_data(table_widget, current_rows, data_list)
    if len(data_list) > 4 and table_widget.item(current_rows, 4):
        table_widget.item(current_rows, 4).setData(Qt.ItemDataRole.UserRole, float(data_list[4]))
    return current_rows

# ===========================================================================
# LOGIN DIALOG  (login.ui)
# Widgets: edEmail, edPassword, chkShowPassword, lblError, btnLogin, btnCancel
# ===========================================================================

class LoginDialog(LoginDialogUI, _LoginBase):
    """Staff sign-in dialog. Sets current_employee on success."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setupUi(self)
        self.current_employee = None
        self.chkShowPassword.toggled.connect(self._toggle_password)
        self.btnLogin.clicked.connect(self._handle_login)

    def _toggle_password(self, checked: bool):
        from PyQt6.QtWidgets import QLineEdit
        self.edPassword.setEchoMode(
            QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
        )

    def _handle_login(self):
        """
        Validates staff credentials against Employees table using bcrypt.
        """
        email    = self.edEmail.text().strip()
        password = self.edPassword.text()

        if email == "" or password == "":
            self.lblError.setText('Please enter your email and password.')
            self.lblError.setVisible(True)
            return
        if email != "" and password != "":
            connection = get_connection()
            cursor = connection.cursor()
            sql_query = "SELECT * from Employees WHERE Email = ?"
            cursor.execute(sql_query, (email,))
            row = cursor.fetchone()
            connection.close()
            if row == None:
                self.lblError.setText("Enter correct email and password.")
                self.lblError.setVisible(True)
            else:  
                password_check = check_password(password, row[4])
                if password_check:
                    self.current_employee = {"id" : row[0], "name": row[1], "email" : row[3], "role" : row[8]}
                    self.accept()
                else:
                    self.lblError.setText("Enter correct email and password.")
                    self.lblError.setVisible(True)  

# ===========================================================================
# PAGE 0 – New Sale  (sale_page.ui)
# Widgets: edBarcode, spnQty, btnAddItem, lblProductInfo,
#          tblSaleItems, btnRemoveItem, btnClearSale,
#          edCustomerSearch, btnFindCustomer, lblCustomerName, lblLoyalty,
#          btnRegisterCustomer, spnPointsToRedeem, btnApplyPoints, lblPointsValue,
#          edVoucher, btnApplyVoucher, lblDiscountInfo,
#          lblSaleId, dteSaleDate, cmbPaymentType,
#          lblSubtotal, lblDiscountAmt, lblPointsAmt, lblTax, lblTotal,
#          btnCancelSale, btnCompleteSale
# ===========================================================================

class SalePage(SalePageUI, _SaleBase):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setupUi(self)
        self._active_voucher = None  # Stores {'pct': float, 'categories': set()} when voucher is applied
        self._active_Points = 0
        self._total_amt = 0
        self.cashback = 0
        self.loyaltycard = None 
        self._connect_signals()

    def _connect_signals(self):
        self.btnAddItem.clicked.connect(self._add_item_to_sale)
        self.edBarcode.returnPressed.connect(self._add_item_to_sale)
        self.btnRemoveItem.clicked.connect(self._remove_selected_item)
        self.btnClearSale.clicked.connect(self._clear_sale)
        self.btnFindCustomer.clicked.connect(self._find_customer)
        self.btnApplyPoints.clicked.connect(self._apply_points)
        self.btnApplyVoucher.clicked.connect(self._apply_voucher)
        self.btnCompleteSale.clicked.connect(self._complete_sale)
        self.btnCancelSale.clicked.connect(self._cancel_sale)
        self.btnRegisterCustomer.clicked.connect(self._go_to_customer_page)

    def _go_to_customer_page(self):
        main_window = self.window()
        if hasattr(main_window, 'navList'):
            main_window.navList.setCurrentRow(5)
        else:
            print("Error: 'navList' is not an attribute of the top-level window.")

    def refresh(self):
        """Called when this page becomes visible."""
        self.dteSaleDate.setDate(QDate.currentDate())

    def append_row_data(self, table_widget, data_list):
        """
        Appends a new row of data, or if the product (matching barcode / column 0)
        already exists in the table, updates its quantity (column 2) and line total (column 4)
        using the catalog unit price from data_list[3] so discounts recalculate accurately.
        """
        if not data_list:
            return
        barcode = str(data_list[0]).strip()
        catalog_unit_price = float(data_list[3]) if len(data_list) > 3 else 0.0

        for row in range(table_widget.rowCount()):
            item = table_widget.item(row, 0)
            if item and item.text().strip() == barcode:
                qty_item = table_widget.item(row, 2)
                if qty_item and len(data_list) > 2:
                    try:
                        current_qty = int(qty_item.text())
                        added_qty = int(data_list[2])
                        new_qty = current_qty + added_qty
                        qty_item.setText(str(new_qty))
                        undiscounted_total = catalog_unit_price * new_qty
                        if len(data_list) > 3 and table_widget.item(row, 3):
                            table_widget.item(row, 3).setText(str(catalog_unit_price))
                        if len(data_list) > 4 and table_widget.item(row, 4):
                            table_widget.item(row, 4).setText(str(round(undiscounted_total, 2)))
                            table_widget.item(row, 4).setData(Qt.ItemDataRole.UserRole, undiscounted_total)
                        return row
                    except (ValueError, TypeError):
                        pass
        current_rows = table_widget.rowCount()
        insert_row_data(table_widget, current_rows, data_list)
        if len(data_list) > 4 and table_widget.item(current_rows, 4):
            table_widget.item(current_rows, 4).setData(Qt.ItemDataRole.UserRole, float(data_list[4]))
        return current_rows

    def _add_item_to_sale(self):
        """
        Adds a product to tblSaleItems by barcode lookup.
        Validates barcode, proposed total quantity, stock availability, and buy limit.
        """
        barcode = self.edBarcode.text().strip()
        spnQty = int(self.spnQty.value())
        
        if barcode != "" and spnQty > 0:
            # 1. First, check if the item is already in the cart and get its current quantity
            current_cart_qty = 0
            for row_idx in range(self.tblSaleItems.rowCount()):
                if self.tblSaleItems.item(row_idx, 0).text().strip() == barcode:
                    current_cart_qty = int(self.tblSaleItems.item(row_idx, 2).text())
                    break
            
            # The total amount they are trying to buy
            proposed_qty = current_cart_qty + spnQty

            # 2. Fetch the limits from the database
            connection = get_connection()
            cur = connection.cursor()
            product_query = """
                SELECT p.Name, p.SalePrice, c.CategoryName, p.StockQty, c.BuyLimit 
                FROM Products p 
                JOIN Categories c ON p.CategoryName = c.CategoryName 
                WHERE p.Barcode = ?
            """
            cur.execute(product_query, (barcode,))
            row = cur.fetchone()
            connection.close()

            # 3. Validate the PROPOSED quantity against Stock and BuyLimit
            if row != None:
                stock_qty = int(row[3])
                buy_limit = row[4]
                
                if stock_qty >= proposed_qty and (buy_limit is None or int(buy_limit) >= proposed_qty):
                    self.lblProductInfo.setVisible(False)
                    self.append_row_data(self.tblSaleItems, [barcode, row[0], spnQty, row[1], row[1]*spnQty, row[2]])
                    self._recalculate_totals()
                else:
                    self.lblProductInfo.setText(f"Limit Reached! Stock: {stock_qty}, Buy Limit: {buy_limit if buy_limit else 'None'}")
                    self.lblProductInfo.setVisible(True)
            else:
                self.lblProductInfo.setText("Wrong Barcode")
                self.lblProductInfo.setVisible(True)

    def _remove_selected_item(self):
        """Removes the currently selected row from tblSaleItems and recalculates totals."""
        row = self.tblSaleItems.currentRow()
        if row >= 0:
            self.tblSaleItems.removeRow(row)
            self._recalculate_totals()

    def _clear_sale(self):
        """Resets all sale widgets, labels, and internal state to their default/empty values."""
        self.tblSaleItems.setRowCount(0)
        self.edBarcode.clear()
        self.edCustomerSearch.clear()
        self.edVoucher.clear()
        self.lblCustomerName.clear()
        self.lblLoyalty.clear()
        self.lblProductInfo.clear()
        self.lblSubtotal.setText("Rs 0.00")
        self.lblDiscountAmt.setText("- Rs 0.00")
        self.lblPointsAmt.setText("- Rs 0.00")
        self.lblTax.setText("Rs 0.00")
        self.lblTotal.setText("Rs 0.00")
        self.lblDiscountInfo.clear()
        self.lblPointsValue.clear()
        self.spnPointsToRedeem.setValue(0)
        self.btnApplyPoints.setDisabled(True)
        self._active_voucher = None
        self._active_Points = 0
        self._total_amt = 0
        self.cashback = 0
        self.loyaltycard = None

    def _find_customer(self):
        """
        Looks up customer and loyalty card details by card code.
        Displays info in lblCustomerName and lblLoyalty.
        Enables spnPointsToRedeem and btnApplyPoints if the card is Active.
        """
        LoyaltyCard = self.edCustomerSearch.text().strip()
        connection = get_connection()
        cur = connection.cursor()
        CardLookUp = "select Concat(FirstName, ' ', LastName) as Name, (CASE WHEN GetDate() > ExpiryDate THEN 'Inactive' ELSE 'Active' END) as Status, Points, CashbackRate from Customers join LoyaltyCards on Customers.CustomerID = LoyaltyCards.CustomerID where CardCode = ?"
        cur.execute(CardLookUp, (LoyaltyCard,))
        row = cur.fetchone()
        if row != None:
            CustomerText = "Customer Name: " + row[0]
            LoyaltyCardText = "Card:- " + LoyaltyCard + "  Status:- " + str(row[1]) + "  Points:- " + str(row[2])
            self.lblCustomerName.setText(CustomerText)
            self.lblLoyalty.setText(LoyaltyCardText)
            self.cashback = float(row.CashbackRate)
            self.loyaltycard = LoyaltyCard
            if str(row[1]).lower() == "active":
                self.spnPointsToRedeem.setEnabled(True)
                self.btnApplyPoints.setEnabled(True)

        else:
            self.lblCustomerName.setText("Incorrect Card")

    def _apply_points(self):
        """
        Redeems loyalty points: validates against available balance, converts
        points to currency using the cashback rate, updates lblPointsValue,
        and calls self._recalculate_totals().
        """
        val = int(self.spnPointsToRedeem.value())
        ind = self.lblLoyalty.text().find("Points:- ")
        loyalty_text = self.lblLoyalty.text()
        max_val = int(loyalty_text[ind+9:])
        if (val <= max_val):
            currency = val * (self.cashback / 100)
            self.lblPointsValue.setText(str(val) + " Points" + " = " + "Rs." + str(currency))
            self._active_Points = currency 
            self._recalculate_totals()

    def _apply_voucher(self):
        """
        Looks up the voucher code in the Discounts table, validates it against
        the order subtotal (MinOrderAmt), fetches eligible categories from
        CategoryDiscounts, stores the active voucher, and calls
        self._recalculate_totals().
        """
        code = self.edVoucher.text().strip()
        if code == "":
            self.lblDiscountInfo.setText("No Voucher Code Added.")
            self._active_voucher = None
            self._recalculate_totals()
        else:
            connection = get_connection()
            cur = connection.cursor()
            cur.execute("Select * from Discounts where VoucherCode = ? and EndDate >= GETDATE() and StartDate <= GETDATE()", (code,))
            row = cur.fetchone()
            cur.close()
            connection.close()
            if row == None:
                self.lblDiscountInfo.setText("Invalid Voucher Code")
                self._active_voucher = None
                self._recalculate_totals()
            else:
                MinOrderAmt = row[5]
                DiscountPercentage = row[4]
                ind = self.lblSubtotal.text().find("Rs.")
                subtotal = float(self.lblSubtotal.text()[ind+3:])
                if MinOrderAmt <= subtotal:
                    connection = get_connection()
                    cur = connection.cursor()
                    cur.execute("Select CategoryName, MaxOrderAmt from Discounts join CategoryDiscounts on Discounts.DiscountID = CategoryDiscounts.DiscountID where VoucherCode = ?", (code,))
                    categories = cur.fetchall()
                    categories_set = set()
                    max_discount = float('inf')
                    for i in categories:
                        categories_set.add(i.CategoryName)
                        if i.MaxOrderAmt is not None:
                            max_discount = float(i.MaxOrderAmt)
                    self._active_voucher = {'pct': DiscountPercentage, 'categories': categories_set, 'MaxDiscount' : max_discount, 'MinOrderAmt': MinOrderAmt}
                    self.lblDiscountInfo.setText(f"{DiscountPercentage}% discount on eligible categories applied!")
                    self._recalculate_totals()
                else:
                    self.lblDiscountInfo.setText("Order Amount Too Low for Voucher")

    def _recalculate_totals(self):
        """
        Recalculates totals, continuously validates voucher minimums, 
        and prevents negative final totals.
        """
        subtotal = 0
        discount = 0
        total_tax = 0
        discounted_subtotal = 0

        # 1. Calculate base subtotal first
        for rows in range(self.tblSaleItems.rowCount()):
            for cols in range(self.tblSaleItems.columnCount()):
                if cols == 4:
                    orig = self.tblSaleItems.item(rows, cols).data(Qt.ItemDataRole.UserRole)
                    price = float(orig) if orig is not None else float(self.tblSaleItems.item(rows, cols).text())
                    subtotal += price

        # 2. Re-verify Voucher Minimum Amount dynamically
        if self._active_voucher is not None:
            if subtotal < self._active_voucher['MinOrderAmt']:
                self._active_voucher = None
                self.lblDiscountInfo.setText("Voucher removed (Subtotal dropped below minimum).")

        # 3. Apply Discounts and Tax per item
        for rows in range(self.tblSaleItems.rowCount()):
            barcode = self.tblSaleItems.item(rows, 0).text()
            qty = int(self.tblSaleItems.item(rows, 2).text())
            cat = self.tblSaleItems.item(rows, 5).text()
            
            orig = self.tblSaleItems.item(rows, 4).data(Qt.ItemDataRole.UserRole)
            price = float(orig) if orig is not None else float(self.tblSaleItems.item(rows, 4).text())
            new_price = price

            if self._active_voucher is not None:
                max_discount = float(self._active_voucher.get('MaxDiscount', float('inf')))
                if cat in self._active_voucher['categories'] and discount < max_discount:
                    full_discount = price * (float(self._active_voucher['pct']) / 100)
                    remaining_cap = max_discount - discount
                    item_discount = min(full_discount, remaining_cap)
                    discount += item_discount
                    new_price = price - item_discount

            unit_price = QTableWidgetItem(str(round(new_price/qty, 2)))   
            q_new_price = QTableWidgetItem(str(round(new_price, 2)))     
            q_new_price.setData(Qt.ItemDataRole.UserRole, price)
            self.tblSaleItems.setItem(rows, 3, unit_price)
            self.tblSaleItems.setItem(rows, 4, q_new_price)
            
            discounted_subtotal += new_price 
            
            connection = get_connection()
            cur = connection.cursor()
            tax_rate = float(cur.execute('SELECT TaxRate FROM Categories JOIN Products ON Products.CategoryName = Categories.CategoryName WHERE Barcode = ?', (barcode,)).fetchone().TaxRate)
            connection.close()
            total_tax += (tax_rate / 100) * new_price

        # 4. Final Totals and Negative Value Prevention
        total = discounted_subtotal + float(total_tax) - self._active_Points
        
        # Clamp total to 0 to prevent negative sales
        if total < 0:
            total = 0.0

        self._total_amt = total
        self.lblSubtotal.setText(f"Rs {subtotal:.2f}")
        self.lblDiscountAmt.setText(f"- Rs {discount:.2f}")
        self.lblPointsAmt.setText(f"- Rs {self._active_Points:.2f}")
        self.lblTax.setText(f"Rs {total_tax:.2f}")
        self.lblTotal.setText(f"Rs {total:.2f}")
            
    def _complete_sale(self):
        """
        MT1 — Complete Sale (In-Store Channel)
        Screen: New Sale → Complete sale.
        Entities:
        - Written: Orders, OrderItems, Payments, Transactions, Products, LoyaltyCards
        - Read: Categories, Discounts, CategoryDiscounts, Customers
        """
        if self.tblSaleItems.rowCount() == 0:
            QMessageBox.information(None, "Notice", "No item in the Sale.")
        else:
            connection = get_connection()
            connection.autocommit = False
            cursor = connection.cursor()
            try:
                cursor.execute("INSERT INTO Orders (OrderDate, Status, TotalAmt, Type) OUTPUT inserted.OrderID VALUES (GETDATE(),'Completed',?,'In-Store')", (self._total_amt,))
                new_order_id = cursor.fetchone()[0]
                for rows in range(self.tblSaleItems.rowCount()):  
                    barcode = str(self.tblSaleItems.item(rows,0).text())   
                    qty = int(self.tblSaleItems.item(rows,2).text())
                    pricepaid = float(self.tblSaleItems.item(rows,4).text())           
                    cursor.execute("INSERT INTO OrderItems (OrderID, Barcode, Quantity, PricePaid) VALUES (?,?,?,?)", (new_order_id,barcode,qty, pricepaid))
                    cursor.execute("UPDATE Products SET StockQty -= ? WHERE Barcode = ?", (qty,barcode))
                p_type = str(self.cmbPaymentType.currentText()).strip()
                cursor.execute("INSERT INTO Payments (OrderID, Amount, Type, Status) VALUES (?,?,?,'Completed')",(new_order_id,self._total_amt,p_type))
                cursor.execute("INSERT INTO Transactions (OrderID, TransactionDate, Type, Amount) VALUES (?,GETDATE(),'Sale',?)", (new_order_id,self._total_amt))
                if self.loyaltycard != None and self.cashback > 0:
                    earned_points = int(self._total_amt * (self.cashback / 100))
                    redeemed_points = int(self.spnPointsToRedeem.value())
                    cursor.execute("UPDATE LoyaltyCards SET Points = Points + ? - ? WHERE CardCode = ?", (earned_points, redeemed_points, self.loyaltycard))
                connection.commit()
                self.lblSaleId.setText(str(new_order_id))
                QMessageBox.information(None, "Notice", f"Sale Successful! Order ID: {new_order_id}")   
                print("Transaction committed successfully!")
                self._clear_sale()

            except Exception as e:
                # 4. If ANY error occurs, roll back all changes in this block
                connection.rollback()
                print(f"Transaction failed and rolled back. Error: {e}")
                raise

            finally:
                # 5. Always clean up and close your connections
                cursor.close()
                connection.close()

    def _cancel_sale(self):
        """Shows a confirmation dialog; calls self._clear_sale() if the user confirms."""
        reply = QMessageBox.question(
            self, 
            'Confirmation', 
            'Are you sure you want to cancel the sale?',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, 
            QMessageBox.StandardButton.No
        )

        # Handle the user's selection
        if reply == QMessageBox.StandardButton.Yes:
            self._clear_sale()


# ===========================================================================
# PAGE 1 – Sales History  (sales_history_page.ui)
# Widgets: dteFrom, dteTo, cmbSaleTypeFilter, cmbPaymentFilter, edSearch,
#          btnSearch, tblSales,
#          tblSaleInfoItems, grpSaleInfo,
#          lblDetStatus, lblDetAddress, lblDetPayment, lblDetTotal,
#          btnPrintReceipt, btnMarkDelivered, btnMarkPaid, btnRefundSale
# ===========================================================================

class SalesHistoryPage(SalesHistPageUI, _SalesHistBase):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setupUi(self)
        self.dteFrom.setDate(QDate.currentDate().addMonths(-1))
        self.dteTo.setDate(QDate.currentDate())
        self._connect_signals()
        self._search_sales()

    def _connect_signals(self):
        self.dteFrom.dateChanged.connect(self._search_sales)
        self.dteTo.dateChanged.connect(self._search_sales)
        self.btnSearch.clicked.connect(self._search_sales)
        self.cmbSaleTypeFilter.currentIndexChanged.connect(self._search_sales)
        self.cmbPaymentFilter.currentIndexChanged.connect(self._search_sales)
        self.edSearch.returnPressed.connect(self._search_sales)
        self.tblSales.itemSelectionChanged.connect(self._load_sale_detail)
        self.btnMarkDelivered.clicked.connect(self._mark_delivered)
        self.btnMarkPaid.clicked.connect(self._mark_paid)
        self.btnRefundSale.clicked.connect(self._open_refund)
        self.btnPrintReceipt.clicked.connect(self._print_receipt)

    def refresh(self):
        self.populate_sales_table()
        
    def populate_sales_table(self, from_date=None, to_date=None,
                             sale_type=None, payment_status=None,
                             search_text=None):
        """
        Fills tblSales from Orders LEFT JOIN Payments (T-SQL Compatible).
        Columns: Sale ID | Date | Type | Status | Total | Payment Status
        """
        connection = get_connection()
        cursor = connection.cursor()
        where_condition = []
        parm_list = []  

        if from_date is not None:
            where_condition.append("OrderDate >= ?")
            parm_list.append(str(from_date))

        if to_date is not None:
            where_condition.append("OrderDate <= ?")
            parm_list.append(f"{str(to_date)} 23:59:59.997")

        if sale_type is not None and sale_type != "All types" and sale_type != "":
            where_condition.append("Orders.Type = ?")
            parm_list.append(sale_type)

        if payment_status is not None and payment_status != "Any payment status" and payment_status != "":
            where_condition.append("Payments.Status = ?")
            parm_list.append(payment_status)

        if search_text is not None and search_text != "":
            where_condition.append("Orders.OrderID LIKE ?")
            parm_list.append(f"%{search_text}%")

        base_query = (
            "SELECT Orders.OrderID, OrderDate, Orders.Type, Orders.TotalAmt, "
            "Orders.Status, Payments.Status "
            "FROM Orders "
            "LEFT JOIN Payments ON Orders.OrderID = Payments.OrderID"
        )

        if where_condition:
            QUERY = base_query + " WHERE " + " AND ".join(where_condition) + " ORDER BY OrderDate DESC"
            cursor.execute(QUERY, tuple(parm_list))
        else:
            QUERY = base_query + " ORDER BY OrderDate DESC"
            cursor.execute(QUERY)

        rows = cursor.fetchall()
        connection.close()

        _fill_table(self.tblSales, rows, stretch_col=1)

    def _search_sales(self):
        from_date = self.dteFrom.date().toPyDate()
        to_date = self.dteTo.date().toPyDate()
        SaleTypeFilter = self.cmbSaleTypeFilter.currentText().strip()
        PaymentFilter = self.cmbPaymentFilter.currentText().strip()
        Search = self.edSearch.text().strip()
        self.populate_sales_table(from_date,to_date,SaleTypeFilter,PaymentFilter,Search)

    def _load_sale_detail(self):
        row = self.tblSales.currentRow()
        item = self.tblSales.item(row,0)
        if item == None:
            return
        orderID = int(item.data(0))
        connection = get_connection()
        cursor = connection.cursor()
        query = ("select OrderItems.Barcode, Products.Name, Quantity, PricePaid from OrderItems JOIN Products "
                "on OrderItems.Barcode = Products.Barcode where OrderItems.OrderID = ?")
        rows = cursor.execute(query, (orderID,)).fetchall()
        connection.close()
        _fill_table(self.tblSaleInfoItems,rows)
        connection = get_connection()
        cursor = connection.cursor()
        query = ("select Orders.Status, Orders.DeliveryAddress, Payments.Type, "
                "Payments.Amount from Orders join Payments on "
                "Orders.OrderID = Payments.OrderID where Orders.OrderID = ?")
        details = cursor.execute(query, (orderID,)).fetchone()
        connection.close()
        self.lblDetStatus.setText(details.Status)
        if details.DeliveryAddress != None:
            self.lblDetAddress.setText(details.DeliveryAddress)
        else:
            self.lblDetAddress.setText("-")
        self.lblDetPayment.setText(details.Type)
        self.lblDetTotal.setText(str(float(details.Amount)))

    def _mark_delivered(self):
        row = self.tblSales.currentRow()
        item = self.tblSales.item(row,0)
        if item == None:
            return
        orderID = int(item.data(0))
        status = self.tblSales.item(row,4)
        if status is None:
            return 
        status = str(status.data(0))
        if status == "Shipped":
            connection = get_connection()
            cursor = connection.cursor()
            cursor.execute("UPDATE Orders SET Status = 'Delivered' WHERE OrderID = ?", (orderID,))
            connection.commit()
            connection.close()
            self._search_sales()
        else:
            QMessageBox.information(None, "Notice", "Only Shipped Items Can Be Marked Delivered")

    def _mark_paid(self):
        row = self.tblSales.currentRow()
        item = self.tblSales.item(row,0)
        if item == None:
            return
        orderID = int(item.data(0))
        status = self.tblSales.item(row,5)
        if status is None:
            return 
        status = str(status.data(0))
        if status == "Pending":
            connection = get_connection()
            cursor = connection.cursor()
            cursor.execute("UPDATE Payments SET Status = 'Completed' WHERE OrderID = ?", (orderID,))
            connection.commit()
            connection.close()
            self._search_sales()
        else:
            QMessageBox.information(None, "Notice", "Only Pending Payment Can be Marked as Completed")

    def _open_refund(self):
        row = self.tblSales.currentRow()
        item = self.tblSales.item(row,0)
        if item == None:
            return
        orderID = int(item.data(0))
        main_window = self.window()
        main_window.pageStack.setCurrentIndex(2)
        main_window.refunds_page.edSaleId.setText(str(orderID))

    def _print_receipt(self):
        """Format and print a receipt for the selected sale with a full interactive Print Dialog."""

        row = self.tblSales.currentRow()
        if row == -1:
            QMessageBox.warning(self, "Selection Error", "Please select a sale from the table first.")
            return
            
        id_item = self.tblSales.item(row, 0)
        date_item = self.tblSales.item(row, 1)
        total_item = self.tblSales.item(row, 3)
        
        if id_item is None or date_item is None or total_item is None:
            return
            
        orderID = int(id_item.data(0))
        OrderDate = str(date_item.data(0))
        totalAmt = str(total_item.data(0))
        
        items = []
        for r in range(self.tblSaleInfoItems.rowCount()): 
            prod_item = self.tblSaleInfoItems.item(r, 1)
            qty_item = self.tblSaleInfoItems.item(r, 2)
            price_item = self.tblSaleInfoItems.item(r, 3)
            
            if prod_item and qty_item and price_item:
                items.append({
                    'Product': str(prod_item.data(0)),
                    'Qty': str(qty_item.data(0)),
                    'Price Paid': str(price_item.data(0))
                })

        html_content = f"""
        <html>
        <head>
            <style>
                body {{ font-family: 'Courier New', Courier, monospace; width: 100%; margin: 0; padding: 0; font-size: 12px; }}
                .center {{ text-align: center; }}
                .right {{ text-align: right; }}
                .bold {{ font-weight: bold; }}
                .divider {{ border-top: 1px dashed #000; margin: 5px 0; }}
                table {{ width: 100%; border-collapse: collapse; }}
            </style>
        </head>
        <body>
            <div class="center bold" style="font-size: 14px;">RETAIL STORE MANAGEMENT</div>
            <div class="center">Receipt Voucher</div>
            <div class="divider"></div>
            <div><b>Order ID:</b> {orderID}</div>
            <div><b>Date:</b> {OrderDate}</div>
            <div class="divider"></div>
            
            <table>
        """        
        for i in items:
            html_content += f"""
                <tr>
                    <td>{i['Product']} (x{i['Qty']})</td>
                    <td class="right">Rs. {i['Price Paid']}</td>
                </tr>
            """
            
        html_content += f"""
            </table>
            <div class="divider"></div>
            <div class="right bold" style="font-size: 13px;">TOTAL AMOUNT: Rs. {totalAmt}</div>
            <br>
            <div class="center bold">Thank you for your purchase!</div>
        </body>
        </html>
        """

        doc = QTextDocument()
        doc.setHtml(html_content)
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printDialog = QPrintDialog(printer, self)
        if printDialog.exec() == QPrintDialog.DialogCode.Accepted:
            doc.print(printer)


# ===========================================================================
# PAGE 2 – Refunds  (refunds_page.ui)
# Widgets: edSaleId, btnLookupSale, lblSaleSummary,
#          tblReturnItems,
#          lblRefundId, dteRefundDate, lblRefundTotal, btnIssueRefund,
#          tblRefunds
# ===========================================================================

class RefundsPage(RefundsPageUI, _RefundsBase):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setupUi(self)
        self.dteRefundDate.setDate(QDate.currentDate())
        self._connect_signals()

    def _connect_signals(self):
        self.btnLookupSale.clicked.connect(self._lookup_sale)
        self.btnIssueRefund.clicked.connect(self._issue_refund)

    def refresh(self):
        self.populate_refund_history()

    def populate_refund_history(self):
        """
        Fills tblRefunds from Transactions (Type='Refund') JOIN Orders JOIN OrderItems.
        Columns: Transaction ID | Date | Sale ID | Product | Return Qty | Amount (Transactions.Amount)
        """
        connection = get_connection()
        cursor = connection.cursor()

        query = """
            SELECT 
                t.TransactionID, 
                CAST(t.TransactionDate AS DATE) AS Date, 
                t.OrderID, 
                p.Name AS Product, 
                oi.ReturnQty, 
                t.Amount
            FROM Transactions t
            JOIN Orders o ON t.OrderID = o.OrderID
            JOIN OrderItems oi ON o.OrderID = oi.OrderID
            JOIN Products p ON oi.Barcode = p.Barcode
            WHERE t.Type = 'Refund' AND ISNULL(oi.ReturnQty, 0) > 0
            ORDER BY t.TransactionDate DESC, t.TransactionID DESC
        """
        cursor.execute(query)
        rows = cursor.fetchall()
        connection.close()

        _fill_table(self.tblRefunds, rows, stretch_col=3)

    def _lookup_sale(self):
        """
        MT3 (Step 1) — Load Sale & Return Eligibility
        """
        order_id_str = self.edSaleId.text().strip()
        if not order_id_str:
            QMessageBox.warning(self, "Validation Error", "Please enter a Sale ID.")
            return

        try:
            order_id = int(order_id_str)
        except ValueError:
            QMessageBox.warning(self, "Validation Error", "Sale ID must be a numeric value.")
            return

        connection = get_connection()
        cursor = connection.cursor()

        # Verify OrderID and Load Order Details
        cursor.execute("SELECT OrderDate, TotalAmt, Status FROM Orders WHERE OrderID = ?", (order_id,))
        order_row = cursor.fetchone()
        if not order_row:
            QMessageBox.warning(self, "Not Found", "Sale ID not found in the database.")
            connection.close()
            return

        order_date = order_row.OrderDate
        total_amt = float(order_row.TotalAmt)
        self.lblSaleSummary.setText(f"Date: {order_date} | Total: Rs. {total_amt:.2f} | Status: {order_row.Status}")

        # 3. Load Line Items & Calculate Return Eligibility
        query = """
            SELECT 
                oi.Barcode, 
                p.Name, 
                oi.Quantity AS QtySold, 
                ISNULL(oi.ReturnQty, 0) AS AlreadyReturned,
                oi.PricePaid, 
                ISNULL(c.ReturnPeriod, 0) AS ReturnPeriod
            FROM OrderItems oi
            JOIN Products p ON oi.Barcode = p.Barcode
            JOIN Categories c ON p.CategoryName = c.CategoryName
            WHERE oi.OrderID = ?
        """
        cursor.execute(query, (order_id,))
        items = cursor.fetchall()
        connection.close()

        self.tblReturnItems.setRowCount(0)
        from datetime import date
        import datetime
        today = date.today()
        
        # Format the order date for math
        if isinstance(order_date, str):
            o_date = datetime.datetime.strptime(order_date[:10], "%Y-%m-%d").date()
        elif isinstance(order_date, datetime.datetime):
            o_date = order_date.date()
        else:
            o_date = order_date

        for row_idx, item in enumerate(items):
            # 1. Calculate days since order
            days_since_order = (today - o_date).days
            
            # 2. Force the database ReturnPeriod into an integer safely
            try:
                allowed_days = int(item.ReturnPeriod)
            except (ValueError, TypeError):
                allowed_days = 0
                
            # 3. Validate return window
            within_period = "Yes" if days_since_order <= allowed_days else "No"
            
            # Columns: Barcode | Product | Qty Sold | Already Returned | Return Qty | Price Paid | Within Return Period
            row_values = [
                item.Barcode, 
                item.Name, 
                item.QtySold, 
                item.AlreadyReturned, 
                0,  # Default Return Qty to 0
                float(item.PricePaid), 
                within_period
            ]
            insert_row_data(self.tblReturnItems, row_idx, row_values)

            # Make ONLY column 4 (Return Qty) editable
            for col_idx in range(len(row_values)):
                cell_item = self.tblReturnItems.item(row_idx, col_idx)
                if cell_item is not None:
                    if col_idx == 4:
                        cell_item.setFlags(cell_item.flags() | Qt.ItemFlag.ItemIsEditable)
                    else:
                        cell_item.setFlags(cell_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        
    def _issue_refund(self):
        """
        MT3 — Issue Refund
        """
        # 1. Validate the table has data
        if self.tblReturnItems.rowCount() == 0:
            QMessageBox.warning(self, "Error", "No items loaded for refund. Please look up a sale first.")
            return

        order_id = int(self.edSaleId.text().strip())
        refund_items = []
        total_refund_amount = 0.0

        for r in range(self.tblReturnItems.rowCount()):
            barcode = self.tblReturnItems.item(r, 0).text()
            name = self.tblReturnItems.item(r, 1).text()
            qty_sold = int(self.tblReturnItems.item(r, 2).text())
            already_returned = int(self.tblReturnItems.item(r, 3).text())
            
            # Safely parse the user-editable Return Qty column
            try:
                return_qty = int(self.tblReturnItems.item(r, 4).text())
            except ValueError:
                return_qty = 0

            if return_qty < 0:
                QMessageBox.warning(self, "Validation Error", f"Return quantity for {name} cannot be negative.")
                return

            price_paid = float(self.tblReturnItems.item(r, 5).text())
            within_period = self.tblReturnItems.item(r, 6).text()

            # 2. Validate constraints and Calculate Amount
            if return_qty > 0:
                if return_qty > (qty_sold - already_returned):
                    QMessageBox.warning(self, "Validation Error", f"Return quantity for {name} exceeds eligible amount.")
                    return
                if within_period != "Yes":
                    QMessageBox.warning(self, "Validation Error", f"Item {name} is past its allowed return period.")
                    return
                
                # Pro-rata calculation of the refund amount
                ret_amount = price_paid * (return_qty / qty_sold)
                total_refund_amount += ret_amount
                refund_items.append((barcode, return_qty, ret_amount))

        if not refund_items:
            QMessageBox.warning(self, "Notice", "All Return Qty values are 0. Nothing to refund.")
            return
        
        self.lblRefundTotal.setText(f"Rs. {total_refund_amount:.2f}")

        # 3. Database Execution
        connection = get_connection()
        connection.autocommit = False
        cursor = connection.cursor()

        try:
            cursor.execute(
                "INSERT INTO Transactions (OrderID, TransactionDate, Type, Amount) OUTPUT inserted.TransactionID VALUES (?, GETDATE(), 'Refund', ?)",
                (order_id, total_refund_amount)
            )
            new_txn_id = cursor.fetchone()[0]
            self.lblRefundId.setText(str(new_txn_id))

            # Restore Inventory and update OrderItems tracker
            for barcode, ret_qty, _ in refund_items:
                cursor.execute("UPDATE Products SET StockQty = StockQty + ? WHERE Barcode = ?", (ret_qty, barcode))
                
                # We update ReturnQty in OrderItems so it blocks future double refunds
                cursor.execute(
                    "UPDATE OrderItems SET ReturnQty = ISNULL(ReturnQty, 0) + ? WHERE OrderID = ? AND Barcode = ?", 
                    (ret_qty, order_id, barcode)
                )

            # Commit
            connection.commit()
            QMessageBox.information(self, "Success", f"Refund issued successfully!\nTransaction ID: {new_txn_id}\nTotal Refund: Rs. {total_refund_amount:.2f}")
            
            # Refresh both the table and the UI history
            self.populate_refund_history()
            self._lookup_sale() 

        except Exception as e:
            # 5. Rollback
            connection.rollback()
            QMessageBox.critical(self, "Database Error", f"Failed to issue refund. No changes were made.\n\nError: {str(e)}")
        finally:
            connection.close()


# ===========================================================================
# PAGE 3 – Products  (products_page.ui)
# Widgets: edSearch, cmbCategoryFilter, chkLowStock, tblProducts,
#          edBarcode, edName, cmbCategory, pteDescription,
#          lblImagePreview, btnBrowseImage,
#          dspCostPrice, dspSalePrice, spnStockQty, spnPreorderAmt, spnWarranty,
#          lblMargin, btnNew, btnDelete, btnSave
# ===========================================================================

class ProductsPage(ProductsPageUI, _ProductsBase):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setupUi(self)
        self._image_path = None
        self._connect_signals()

    def _connect_signals(self):
        self.dspCostPrice.valueChanged.connect(self._update_margin_label)
        self.dspSalePrice.valueChanged.connect(self._update_margin_label)
        self.edSearch.textChanged.connect(self._handle_product_search)
        self.cmbCategoryFilter.currentIndexChanged.connect(self._handle_product_search)
        self.chkLowStock.toggled.connect(self._handle_product_search)
        self.tblProducts.itemSelectionChanged.connect(self._load_product_form)
        self.btnNew.clicked.connect(self._new_product)
        self.btnDelete.clicked.connect(self._delete_product)
        self.btnSave.clicked.connect(self._save_product)
        self.btnBrowseImage.clicked.connect(self._browse_image)

    def refresh(self):
        self.populate_categories_combo()
        self.populate_products_table()
        self._apply_role_permissions()

    def _apply_role_permissions(self, is_new = False):
        role = getattr(self.window(), "_employee", {}).get("role", "")
        is_manager = (role == "Manager")
        self.edBarcode.setReadOnly(not (is_manager and is_new))
        self.edName.setReadOnly(not is_manager)
        self.cmbCategory.setEnabled(is_manager)
        self.pteDescription.setReadOnly(not is_manager)
        self.btnBrowseImage.setEnabled(is_manager)
        self.dspCostPrice.setReadOnly(not is_manager)
        self.dspSalePrice.setReadOnly(not is_manager)
        self.spnStockQty.setReadOnly(not is_manager)
        self.spnPreorderAmt.setReadOnly(not is_manager)
        self.spnWarranty.setReadOnly(not is_manager)
        self.btnNew.setEnabled(is_manager)
        self.btnDelete.setEnabled(is_manager)
        self.btnSave.setEnabled(is_manager)

    def _handle_product_search(self, *args):
        self.populate_products_table(
            search=self.edSearch.text().strip(),
            category=self.cmbCategoryFilter.currentText(),
            low_stock=self.chkLowStock.isChecked()
        )

    def _update_margin_label(self):
        cost = self.dspCostPrice.value()
        sale = self.dspSalePrice.value()
        if cost > 0:
            margin = round(((sale - cost) / cost) * 100, 2)
            self.lblMargin.setText(f"Profit Margin: {margin} %")
        else:
            self.lblMargin.setText("Profit Margin: N/A")

    def populate_categories_combo(self):
        """Loads Categories into cmbCategoryFilter and cmbCategory (form)."""
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute("SELECT CategoryName FROM Categories ORDER BY CategoryName")
        rows = cursor.fetchall()
        connection.close()

        self.cmbCategoryFilter.clear()
        self.cmbCategoryFilter.addItem("All categories")
        self.cmbCategory.clear()
        for row in rows:
            self.cmbCategoryFilter.addItem(row[0])
            self.cmbCategory.addItem(row[0])

    def populate_products_table(self, search="", category="", low_stock=False):
        """
        Fills tblProducts from Products.
        Columns: Barcode | Name | Category | Cost | Sale Price | Stock | Reorder Lvl | Warranty
        """
        where_condition = list()
        parms = list()
        if search != "":
            where_condition.append("(Barcode LIKE ? OR Name LIKE ?)")
            parms.append("%"+str(search)+"%")
            parms.append("%"+str(search)+"%")
        if category != "" and category != "All categories":
            where_condition.append("CategoryName = ?")
            parms.append(category)
        if low_stock == True:
            where_condition.append("PreorderAmt >= StockQty")
        connection = get_connection()
        cursor = connection.cursor()
        if where_condition == []:
            cursor.execute("select Barcode,Name,CategoryName,CostPrice,SalePrice,StockQty,PreorderAmt,WarrantyPeriod from Products")
        else:
            query = "select Barcode,Name,CategoryName,CostPrice,SalePrice,StockQty,PreorderAmt,WarrantyPeriod from Products WHERE " + " AND ".join(where_condition)
            cursor.execute(query, parms)
        rows = cursor.fetchall()
        connection.close()

        _fill_table(self.tblProducts, rows, stretch_col=1)

    def _load_product_form(self):
        row = self.tblProducts.currentRow()
        item = self.tblProducts.item(row, 0)
        if item is None:
            return

        barcode = str(item.text()).strip()
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute("""
            SELECT Barcode, Name, Description, Image, CostPrice, SalePrice,
                   StockQty, PreorderAmt, WarrantyPeriod, CategoryName
            FROM Products WHERE Barcode = ?
        """, (barcode,))
        p_info = cursor.fetchone()
        connection.close()

        if p_info is not None:
            self.edBarcode.setText(str(p_info[0]))
            self.edName.setText(str(p_info[1]))
            index = self.cmbCategory.findText(str(p_info[9]), Qt.MatchFlag.MatchExactly)
            if index >= 0:
                self.cmbCategory.setCurrentIndex(index)
            self.pteDescription.setPlainText(p_info[2] or "")
            self.dspCostPrice.setValue(float(p_info[4]))
            self.dspSalePrice.setValue(float(p_info[5]))
            self.spnStockQty.setValue(int(p_info[6]))
            self.spnPreorderAmt.setValue(int(p_info[7]))
            self.spnWarranty.setValue(int(p_info[8]))
            self._update_margin_label()

            image_path_raw = p_info[3]
            self._image_path = image_path_raw
            if image_path_raw:
                clean_relative = image_path_raw.lstrip("/")
                current_script_directory = os.path.dirname(os.path.abspath(__file__))
                full_path = os.path.normpath(os.path.join(current_script_directory, clean_relative))

                if os.path.exists(full_path):
                    pixmap = QPixmap(full_path).scaled(250, 250, Qt.AspectRatioMode.KeepAspectRatio)
                    if not pixmap.isNull():
                        self.lblImagePreview.setPixmap(pixmap)
                        self.lblImagePreview.setScaledContents(True)
                    else:
                        self.lblImagePreview.clear()
                        self.lblImagePreview.setText("Invalid image file format.")
                else:
                    self.lblImagePreview.clear()
                    self.lblImagePreview.setText("Image file not found.")
            else:
                self.lblImagePreview.clear()
                self.lblImagePreview.setText("No image assigned.")
        self._apply_role_permissions()

    def _new_product(self):
        if getattr(self.window(), "_employee", {}).get("role") != "Manager":
            QMessageBox.warning(self, "Access Denied", "Only managers can add new products.")
            return
        self.edBarcode.clear()
        self.edName.clear()
        self.cmbCategory.setCurrentIndex(0)
        self.pteDescription.clear()
        self.dspCostPrice.setValue(0)
        self.dspSalePrice.setValue(0)
        self.spnStockQty.setValue(0)
        self.spnPreorderAmt.setValue(0)
        self.spnWarranty.setValue(0)
        self.lblImagePreview.setText("No Image")
        self.lblMargin.clear()
        self._image_path = None
        self.edBarcode.setReadOnly(False)
        self._apply_role_permissions(True)

    def _delete_product(self):
        if getattr(self.window(), "_employee", {}).get("role") != "Manager":
            QMessageBox.warning(self, "Access Denied", "Only managers can delete products.")
            return
        barcode = self.edBarcode.text().strip()
        if not barcode:
            QMessageBox.warning(self, "Validation Error", "Please select a product to delete.")
            return
        reply = QMessageBox.question(
            self,
            "Confirm Deletion",
            f"Are you sure you want to delete the product with barcode '{barcode}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        connection = get_connection()
        cursor = connection.cursor()
        try:
            cursor.execute("DELETE FROM Products WHERE Barcode = ?", (barcode,))
            connection.commit()
            QMessageBox.information(self, "Success", "Product deleted successfully.")
            self._new_product()
            self.populate_products_table()
        except pyodbc.IntegrityError as e:
            connection.rollback()
            QMessageBox.critical(
                self, 
                "Constraint Violation", 
                "Cannot delete this product because it is linked to existing order items or records."
            )
        except Exception as e:
            connection.rollback()
            QMessageBox.critical(self, "Database Error", f"An error occurred: {e}")
        finally:
            cursor.close()
            connection.close()

    def _save_product(self):
            if getattr(self.window(), "_employee", {}).get("role") != "Manager":
                QMessageBox.warning(self, "Access Denied", "Only managers can add or modify products.")
                return
    
            barcode = self.edBarcode.text().strip()
            name = self.edName.text().strip()
            desc = self.pteDescription.toPlainText().strip()
            category = self.cmbCategory.currentText().strip()
    
            if not barcode or not name or not category:
                QMessageBox.warning(self, "Validation Error", "Barcode, Product Name, and Category are required.")
                return
    
            if (self.dspCostPrice.value() < 0 or self.dspSalePrice.value() < 0 or
                    self.spnStockQty.value() < 0 or self.spnPreorderAmt.value() < 0 or
                    self.spnWarranty.value() < 0):
                QMessageBox.warning(self, "Validation Error", "Numeric fields cannot be negative.")
                return
    
            connection = get_connection()
            cursor = connection.cursor()
            try:
                cursor.execute("SELECT 1 FROM Products WHERE Barcode = ?", (barcode,))
                product = cursor.fetchone()
                image = self._image_path if self._image_path else "None.jpg"
    
                if product is None:
                    cursor.execute("""
                        INSERT INTO Products (Barcode, Name, Description, Image, CostPrice, SalePrice, StockQty, PreorderAmt, WarrantyPeriod, CategoryName)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (barcode, name, desc, image, self.dspCostPrice.value(), self.dspSalePrice.value(),
                          self.spnStockQty.value(), self.spnPreorderAmt.value(), self.spnWarranty.value(), category))
                else:
                    cursor.execute("""
                        UPDATE Products
                        SET Name = ?, Description = ?, Image = ?, CostPrice = ?, SalePrice = ?,
                            StockQty = ?, PreorderAmt = ?, WarrantyPeriod = ?, CategoryName = ?
                        WHERE Barcode = ?
                    """, (name, desc, image, self.dspCostPrice.value(), self.dspSalePrice.value(),
                          self.spnStockQty.value(), self.spnPreorderAmt.value(), self.spnWarranty.value(), category, barcode))
    
                connection.commit()
                QMessageBox.information(self, "Success", "Product saved successfully.")
                self._handle_product_search()
            except Exception as e:
                connection.rollback()
                QMessageBox.critical(self, "Database Error", f"Could not save product:\n{e}")
            finally:
                cursor.close()
                connection.close()

    def _browse_image(self):
        current_dir = os.getcwd()
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Image", current_dir, "Images (*.png *.jpg *.jpeg)"
        )

        if path:
            abs_path = os.path.abspath(path)
            abs_current_dir = os.path.abspath(current_dir)
            if abs_path.startswith(abs_current_dir):
                relative_path = os.path.relpath(abs_path, abs_current_dir)
                self._image_path = relative_path
                self.lblImagePreview.setPixmap(
                    QPixmap(relative_path).scaled(
                        250, 250, Qt.AspectRatioMode.KeepAspectRatio
                    )
                )
            else:
                QMessageBox.warning(
                    self,
                    "Invalid Location",
                    "You can only select images from within the project directory!",
                )

# ===========================================================================
# PAGE 4 – Categories & Discounts  (categories_discounts_page.ui)
# Widgets (Categories tab): tblCategories, edCategoryName, spnReturnPeriod,
#          dspTaxRate, spnBuyLimit, btnCatNew, btnCatDelete, btnCatSave
# Widgets (Discounts tab):  tblDiscounts, edDiscountName, edVoucherCode,
#          dteStart, dteEnd, dspDiscountPct, dspMinOrder, dspMaxOrder,
#          lstCategories, btnDiscNew, btnDiscDelete, btnDiscSave
# ===========================================================================

class CatalogRulesPage(CatalogRulesPageUI, _CatalogBase):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setupUi(self)
        self._current_discount_id = None
        self._connect_signals()

    def _connect_signals(self):
        # categories page
        self.tblCategories.itemSelectionChanged.connect(self._load_category_form)
        self.btnCatNew.clicked.connect(self._new_category)
        self.btnCatDelete.clicked.connect(self._delete_category)
        self.btnCatSave.clicked.connect(self._save_category)

        # discounts page
        self.tblDiscounts.itemSelectionChanged.connect(self._load_discount_form)
        self.btnDiscNew.clicked.connect(self._new_discount)
        self.btnDiscDelete.clicked.connect(self._delete_discount)
        self.btnDiscSave.clicked.connect(self._save_discount)

    def refresh(self):
        self._apply_role_permissions()
        self.populate_categories_table()
        self.populate_discounts_table()
        self._populate_category_list()

    def _apply_role_permissions(self):
        """Disables editing capabilities for non-Managers."""
        role = getattr(self.window(), "_employee", {}).get("role", "Manager")
        is_manager = (role == "Manager")

        # Category Tab Controls
        self.spnReturnPeriod.setReadOnly(not is_manager)
        self.dspTaxRate.setReadOnly(not is_manager)
        self.spnBuyLimit.setReadOnly(not is_manager)
        self.btnCatNew.setEnabled(is_manager)
        self.btnCatDelete.setEnabled(is_manager)
        self.btnCatSave.setEnabled(is_manager)

        # Discount Tab Controls
        self.edDiscountName.setReadOnly(not is_manager)
        self.edVoucherCode.setReadOnly(not is_manager)
        self.dspDiscountPct.setReadOnly(not is_manager)
        self.dteStart.setEnabled(is_manager)
        self.dteEnd.setEnabled(is_manager)
        self.dspMinOrder.setReadOnly(not is_manager)
        self.dspMaxOrder.setReadOnly(not is_manager)
        self.lstCategories.setEnabled(is_manager)
        self.btnDiscNew.setEnabled(is_manager)
        self.btnDiscDelete.setEnabled(is_manager)
        self.btnDiscSave.setEnabled(is_manager)

    def populate_categories_table(self):
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute("SELECT CategoryName, ReturnPeriod, TaxRate, ISNULL(BuyLimit, 0) FROM Categories")
        rows = cursor.fetchall()
        connection.close()
        _fill_table(self.tblCategories, rows, stretch_col=0)

    def populate_discounts_table(self):
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute("""
            SELECT DiscountID, Name, ISNULL(VoucherCode, '-'), DiscountPercentage, 
                   StartDate, EndDate, MinOrderAmt, ISNULL(MaxOrderAmt, 0)
            FROM Discounts
        """)
        rows = cursor.fetchall()
        connection.close()
        _fill_table(self.tblDiscounts, rows, stretch_col=1)

    def _populate_category_list(self):
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute("SELECT CategoryName FROM Categories ORDER BY CategoryName")
        categories = [row[0] for row in cursor.fetchall()]
        connection.close()

        self.lstCategories.clear()
        for cat in categories:
            item = QListWidgetItem(cat)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            self.lstCategories.addItem(item)

    # CATEGORIES

    def _load_category_form(self):
        row = self.tblCategories.currentRow()
        if row < 0: return

        cat_name = self.tblCategories.item(row, 0).text()
        return_period = int(self.tblCategories.item(row, 1).text())
        tax_rate = float(self.tblCategories.item(row, 2).text())
        buy_limit = int(self.tblCategories.item(row, 3).text())
        
        self.edCategoryName.setText(cat_name)
        self.spnReturnPeriod.setValue(return_period)
        self.dspTaxRate.setValue(tax_rate)
        self.spnBuyLimit.setValue(buy_limit)
        
        self.edCategoryName.setReadOnly(True) # name is primary key so we cannot change it 
        self._apply_role_permissions()

    def _new_category(self):
        role = getattr(self.window(), "_employee", {}).get("role", "Manager")
        if role != "Manager":
            QMessageBox.warning(self, "Access Denied", "Only managers can add new categories.")
            return

        self.edCategoryName.clear()
        self.edCategoryName.setReadOnly(False)
        self.spnReturnPeriod.setValue(0)
        self.dspTaxRate.setValue(0.0)
        self.spnBuyLimit.setValue(0)
        self.tblCategories.clearSelection()
        self._apply_role_permissions()

    def _delete_category(self):
        if getattr(self.window(), "_employee", {}).get("role") != "Manager":
            QMessageBox.warning(self, "Access Denied", "Only managers can delete categories.")
            return

        cat_name = self.edCategoryName.text().strip()
        if not cat_name: return
        
        reply = QMessageBox.question(self, 'Confirm Delete', f"Delete category '{cat_name}'?",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            connection = get_connection()
            cursor = connection.cursor()
            try:
                cursor.execute("DELETE FROM Categories WHERE CategoryName = ?", (cat_name,))
                connection.commit()
                self.refresh()
                self._new_category()
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Could not delete category.\n{e}")
            finally:
                connection.close()

    def _save_category(self):
        if getattr(self.window(), "_employee", {}).get("role") != "Manager":
            QMessageBox.warning(self, "Access Denied", "Only managers can save or edit categories.")
            return

        cat_name = self.edCategoryName.text().strip()
        if not cat_name:
            QMessageBox.warning(self, "Validation", "Category Name cannot be empty.")
            return
            
        ret_period = self.spnReturnPeriod.value()
        tax_rate = self.dspTaxRate.value()
        buy_limit = self.spnBuyLimit.value()
        bl_val = buy_limit if buy_limit > 0 else None

        connection = get_connection()
        cursor = connection.cursor()
        
        cursor.execute("SELECT 1 FROM Categories WHERE CategoryName = ?", (cat_name,))
        exists = cursor.fetchone()
        
        try:
            if exists:
                cursor.execute("""
                    UPDATE Categories SET ReturnPeriod = ?, TaxRate = ?, BuyLimit = ? 
                    WHERE CategoryName = ?
                """, (ret_period, tax_rate, bl_val, cat_name))
            else:
                cursor.execute("""
                    INSERT INTO Categories (CategoryName, ReturnPeriod, TaxRate, BuyLimit) 
                    VALUES (?, ?, ?, ?)
                """, (cat_name, ret_period, tax_rate, bl_val))
                
            connection.commit()
            QMessageBox.information(self, "Success", "Category saved successfully.")
            self.refresh()
        except Exception as e:
            QMessageBox.critical(self, "Database Error", str(e))
        finally:
            connection.close()

    # --- DISCOUNTS LOGIC ---

    def _load_discount_form(self):
        row = self.tblDiscounts.currentRow()
        if row < 0: return
        
        self._current_discount_id = int(self.tblDiscounts.item(row, 0).text())
        self.edDiscountName.setText(self.tblDiscounts.item(row, 1).text())
        
        voucher = self.tblDiscounts.item(row, 2).text()
        self.edVoucherCode.setText("" if voucher == '-' else voucher)
        
        self.dspDiscountPct.setValue(float(self.tblDiscounts.item(row, 3).text()))
        
        start_date = QDate.fromString(self.tblDiscounts.item(row, 4).text(), "yyyy-MM-dd")
        end_date = QDate.fromString(self.tblDiscounts.item(row, 5).text(), "yyyy-MM-dd")
        self.dteStart.setDate(start_date)
        self.dteEnd.setDate(end_date)
        
        self.dspMinOrder.setValue(float(self.tblDiscounts.item(row, 6).text()))
        self.dspMaxOrder.setValue(float(self.tblDiscounts.item(row, 7).text()))

        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute("SELECT CategoryName FROM CategoryDiscounts WHERE DiscountID = ?", (self._current_discount_id,))
        active_cats = {r[0] for r in cursor.fetchall()}
        connection.close()

        for i in range(self.lstCategories.count()):
            item = self.lstCategories.item(i)
            if item.text() in active_cats:
                item.setCheckState(Qt.CheckState.Checked)
            else:
                item.setCheckState(Qt.CheckState.Unchecked)

        self._apply_role_permissions()

    def _new_discount(self):
        if getattr(self.window(), "_employee", {}).get("role") != "Manager":
            QMessageBox.warning(self, "Access Denied", "Only managers can create discounts.")
            return

        self._current_discount_id = None
        self.edDiscountName.clear()
        self.edVoucherCode.clear()
        self.dspDiscountPct.setValue(0.0)
        self.dspMinOrder.setValue(0.0)
        self.dspMaxOrder.setValue(0.0)
        self.dteStart.setDate(QDate.currentDate())
        self.dteEnd.setDate(QDate.currentDate().addDays(7))
        self.tblDiscounts.clearSelection()
        
        for i in range(self.lstCategories.count()):
            self.lstCategories.item(i).setCheckState(Qt.CheckState.Unchecked)

        self._apply_role_permissions()

    def _delete_discount(self):
        if getattr(self.window(), "_employee", {}).get("role") != "Manager":
            QMessageBox.warning(self, "Access Denied", "Only managers can delete discounts.")
            return

        if not self._current_discount_id: return
        
        reply = QMessageBox.question(self, 'Confirm', "Delete this discount?",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            connection = get_connection()
            cursor = connection.cursor()
            try:
                cursor.execute("DELETE FROM Discounts WHERE DiscountID = ?", (self._current_discount_id,))
                connection.commit()
                self.refresh()
                self._new_discount()
            except Exception as e:
                QMessageBox.critical(self, "Error", str(e))
            finally:
                connection.close()

    def _save_discount(self):
        if getattr(self.window(), "_employee", {}).get("role") != "Manager":
            QMessageBox.warning(self, "Access Denied", "Only managers can create or modify discounts.")
            return

        name = self.edDiscountName.text().strip()
        voucher = self.edVoucherCode.text().strip() or None
        if not name:
            QMessageBox.warning(self, "Validation", "Discount name is required.")
            return
            
        start_date = self.dteStart.date().toPyDate()
        end_date = self.dteEnd.date().toPyDate()
        if end_date < start_date:
            QMessageBox.warning(self, "Validation", "End date cannot be before start date.")
            return

        pct = self.dspDiscountPct.value()
        if pct <= 0 or pct > 100:
            QMessageBox.warning(self, "Validation", "Discount percentage must be between 0.01 and 100.")
            return

        min_amt = self.dspMinOrder.value()
        max_amt = self.dspMaxOrder.value()
        if max_amt > 0 and max_amt < min_amt:
            QMessageBox.warning(self, "Validation", "Max order limit cannot be less than min order limit.")
            return
            
        max_val = max_amt if max_amt > 0 else None

        checked_cats = []
        for i in range(self.lstCategories.count()):
            item = self.lstCategories.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                checked_cats.append(item.text())
                
        if not checked_cats:
            QMessageBox.warning(self, "Validation", "You must select at least one category for this discount.")
            return

        connection = get_connection()
        connection.autocommit = False
        cursor = connection.cursor()

        try:
            if voucher:
                cursor.execute("SELECT 1 FROM Discounts WHERE VoucherCode = ? AND DiscountID != ISNULL(?, 0)", 
                               (voucher, self._current_discount_id))
                if cursor.fetchone():
                    raise ValueError("This Voucher Code is already in use.")

            if self._current_discount_id is None:
                cursor.execute("""
                    INSERT INTO Discounts (Name, StartDate, EndDate, DiscountPercentage, MinOrderAmt, MaxOrderAmt, VoucherCode)
                    OUTPUT inserted.DiscountID
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (name, start_date, end_date, pct, min_amt, max_val, voucher))
                self._current_discount_id = cursor.fetchone()[0]
            else:
                cursor.execute("""
                    UPDATE Discounts 
                    SET Name=?, StartDate=?, EndDate=?, DiscountPercentage=?, MinOrderAmt=?, MaxOrderAmt=?, VoucherCode=?
                    WHERE DiscountID=?
                """, (name, start_date, end_date, pct, min_amt, max_val, voucher, self._current_discount_id))

            cursor.execute("DELETE FROM CategoryDiscounts WHERE DiscountID = ?", (self._current_discount_id,))
            for cat in checked_cats:
                cursor.execute("INSERT INTO CategoryDiscounts (CategoryName, DiscountID) VALUES (?, ?)", 
                               (cat, self._current_discount_id))

            connection.commit()
            QMessageBox.information(self, "Success", "Discount saved successfully.")
            self.refresh()
            
        except ValueError as ve:
            connection.rollback()
            QMessageBox.warning(self, "Validation Error", str(ve))
        except Exception as e:
            connection.rollback()
            QMessageBox.critical(self, "Database Error", str(e))
        finally:
            connection.close()


# ===========================================================================
# PAGE 5 – Customers  (customers_page.ui)
# Widgets: edSearch, cmbCustomerFilter, btnSearch, tblCustomers,
#          lblCustomerId, edFirstName, edLastName, edContact, lblRegDate,
#          grpOnline (checkable): edEmail, edPassword,
#          grpLoyalty (checkable): lblCardCode, lblIssueDate, dteExpiry,
#                                  lblPoints, lblCardStatus, dspCashbackRate,
#          btnNew, btnDelete, btnSave
# ===========================================================================

class CustomersPage(CustomersPageUI, _CustomersBase):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setupUi(self)
        self._connect_signals()

    def _connect_signals(self):
        self.btnSearch.clicked.connect(self._handle_search)
        self.cmbCustomerFilter.currentIndexChanged.connect(self._handle_search)
        self.tblCustomers.itemSelectionChanged.connect(self._load_customer_form)
        self.btnNew.clicked.connect(self._new_customer)
        self.btnDelete.clicked.connect(self._delete_customer)
        self.btnSave.clicked.connect(self._save_customer)

    def refresh(self):
        self._handle_search()
        self._apply_role_permissions()

    def _apply_role_permissions(self):
        """Enforces field and button permissions based on employee role."""
        role = getattr(self.window(), "_employee", {}).get("role", "")
        is_auto = (self.lblCustomerId.text().strip() == "(auto)")

        if role == "Manager":
            self.btnNew.setEnabled(True)
            self.btnSave.setEnabled(True)
            self.btnDelete.setEnabled(not is_auto)
            self._set_fields_enabled(True)
        elif role == "Cashier":
            self.btnNew.setEnabled(True)
            self.btnSave.setEnabled(is_auto)
            self.btnDelete.setEnabled(False)
            self._set_fields_enabled(is_auto)
        else:  # Stocker or unrecognised role
            self.btnNew.setEnabled(False)
            self.btnSave.setEnabled(False)
            self.btnDelete.setEnabled(False)
            self._set_fields_enabled(False)

    def _set_fields_enabled(self, enabled: bool):
        """Helper to toggle field editability."""
        self.edFirstName.setReadOnly(not enabled)
        self.edLastName.setReadOnly(not enabled)
        self.edContact.setReadOnly(not enabled)
        self.grpOnline.setEnabled(enabled)
        self.edEmail.setReadOnly(not enabled)
        self.edPassword.setReadOnly(not enabled)
        self.grpLoyalty.setEnabled(enabled)
        self.dteExpiry.setEnabled(enabled)
        self.dspCashbackRate.setReadOnly(not enabled)

    def _handle_search(self, *args):
        search_text = self.edSearch.text().strip()
        filter_type = self.cmbCustomerFilter.currentText()
        self.populate_customers_table(search=search_text, customer_filter=filter_type)

    def populate_customers_table(self, search="", customer_filter="All customers"):
        """
        Fills tblCustomers from Customers LEFT JOIN LoyaltyCards.
        Columns: ID | Name | Contact | Email | Registered | Card | Points
        """
        connection = get_connection()
        cursor = connection.cursor()

        query = """
            SELECT 
                c.CustomerID, 
                c.FirstName + ' ' + c.LastName AS Name, 
                ISNULL(c.Contact, '-') AS Contact, 
                ISNULL(c.CustomerEmail, '-') AS CustomerEmail, 
                c.RegDate, 
                ISNULL(l.CardCode, 'No Card') AS Card, 
                ISNULL(l.Points, 0) AS Points
            FROM Customers c
            LEFT JOIN LoyaltyCards l ON c.CustomerID = l.CustomerID
            WHERE 1=1
        """
        params = []

        if search:
            query += " AND (c.FirstName LIKE ? OR c.LastName LIKE ? OR (c.FirstName + ' ' + c.LastName) LIKE ? OR c.CustomerEmail LIKE ? OR c.Contact LIKE ?)"
            search_term = f"%{search}%"
            params.extend([search_term, search_term, search_term, search_term, search_term])

        filter_text = customer_filter.lower()
        if "online" in filter_text:
            query += " AND c.CustomerEmail IS NOT NULL"
        elif "no card" in filter_text or "without" in filter_text:
            query += " AND l.CardCode IS NULL"
        elif "card" in filter_text or "holder" in filter_text:
            query += " AND l.CardCode IS NOT NULL"

        query += " ORDER BY c.CustomerID DESC"

        cursor.execute(query, params)
        rows = cursor.fetchall()
        connection.close()

        _fill_table(self.tblCustomers, rows, stretch_col=1)

    def _load_customer_form(self):
        row = self.tblCustomers.currentRow()
        if row < 0:
            return

        id_item = self.tblCustomers.item(row, 0)
        if id_item is None:
            return

        customer_id = int(id_item.text())
        self.lblCustomerId.setText(str(customer_id))

        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(
            "SELECT FirstName, LastName, Contact, RegDate, CustomerEmail FROM Customers WHERE CustomerID = ?",
            (customer_id,)
        )
        cust = cursor.fetchone()
        
        if cust:
            self.edFirstName.setText(cust.FirstName)
            self.edLastName.setText(cust.LastName)
            self.edContact.setText(cust.Contact if cust.Contact else "")
            self.lblRegDate.setText(str(cust.RegDate))
            
            if cust.CustomerEmail:
                self.grpOnline.setChecked(True)
                self.edEmail.setText(cust.CustomerEmail)
            else:
                self.grpOnline.setChecked(False)
                self.edEmail.clear()
                
            self.edPassword.clear()

        cursor.execute(
            "SELECT CardCode, IssueDate, ExpiryDate, Points, CashbackRate FROM LoyaltyCards WHERE CustomerID = ?",
            (customer_id,)
        )
        card = cursor.fetchone()

        if card:
            self.grpLoyalty.setChecked(True)
            self.lblCardCode.setText(card.CardCode)
            self.lblIssueDate.setText(str(card.IssueDate))
            self.dteExpiry.setDate(QDate.fromString(str(card.ExpiryDate), "yyyy-MM-dd"))
            self.lblPoints.setText(str(card.Points))
            self.dspCashbackRate.setValue(float(card.CashbackRate))
        else:
            self.grpLoyalty.setChecked(False)
            self.lblCardCode.setText("(auto)")
            self.lblIssueDate.setText(QDate.currentDate().toString("yyyy-MM-dd"))
            self.dteExpiry.setDate(QDate.currentDate().addYears(1))
            self.lblPoints.setText("0")
            self.dspCashbackRate.setValue(1.0)

        connection.close()
        self._apply_role_permissions()

    def _new_customer(self):
        self.lblCustomerId.setText("(auto)")
        self.edFirstName.clear()
        self.edLastName.clear()
        self.edContact.clear()
        self.lblRegDate.setText(QDate.currentDate().toString("yyyy-MM-dd"))
        
        self.grpOnline.setChecked(False)
        self.edEmail.clear()
        self.edPassword.clear()
        
        self.grpLoyalty.setChecked(False)
        self.lblCardCode.setText("(auto)")
        self.lblIssueDate.setText(QDate.currentDate().toString("yyyy-MM-dd"))
        self.dteExpiry.setDate(QDate.currentDate().addYears(1))
        self.lblPoints.setText("0")
        self.dspCashbackRate.setValue(1.0)
        
        self.tblCustomers.clearSelection()
        self._apply_role_permissions()

    def _delete_customer(self):
        role = getattr(self.window(), "_employee", {}).get("role", "")
        if role != "Manager":
            QMessageBox.warning(self, "Access Denied", "Only managers can delete customer profiles.")
            return

        cust_id = self.lblCustomerId.text().strip()
        if not cust_id or cust_id == "(auto)":
            return

        reply = QMessageBox.question(
            self,
            'Confirm Delete',
            f"Are you sure you want to delete Customer ID {cust_id}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            connection = get_connection()
            cursor = connection.cursor()
            try:
                cursor.execute("DELETE FROM Customers WHERE CustomerID = ?", (int(cust_id),))
                connection.commit()
                self._new_customer()
                self.refresh()
                QMessageBox.information(self, "Success", "Customer deleted successfully.")
            except Exception as e:
                connection.rollback()
                QMessageBox.critical(self, "Error", f"Could not delete customer.\n{e}")
            finally:
                connection.close()

    def _save_customer(self):
        role = getattr(self.window(), "_employee", {}).get("role", "")
        cust_id_str = self.lblCustomerId.text().strip()

        # Backend Role Guard
        if role not in ("Manager", "Cashier"):
            QMessageBox.warning(self, "Access Denied", "You do not have permission to create or update customer records.")
            return
        if role == "Cashier" and cust_id_str != "(auto)":
            QMessageBox.warning(self, "Access Denied", "Cashiers can create new customers but cannot modify existing ones.")
            return

        first_name = self.edFirstName.text().strip()
        last_name = self.edLastName.text().strip()
        contact = self.edContact.text().strip() or None
        
        email = None
        password = None
        pwd_hash = None

        if not first_name or not last_name:
            QMessageBox.warning(self, "Validation", "First and Last Name are required.")
            return

        if self.grpOnline.isChecked():
            email = self.edEmail.text().strip()
            password = self.edPassword.text()
            
            if not email:
                QMessageBox.warning(self, "Validation", "Email is required for online accounts.")
                return
            if not re.match(r"[^@]+@[^@]+\.[^@]+", email):
                QMessageBox.warning(self, "Validation", "Invalid email format.")
                return
            if cust_id_str == "(auto)" and not password:
                QMessageBox.warning(self, "Validation", "Password is required for new online accounts.")
                return
                
            if password:
                pwd_hash = hash_password(password)

        if self.grpLoyalty.isChecked():
            if self.dteExpiry.date() <= QDate.currentDate():
                QMessageBox.warning(self, "Validation", "Loyalty Card expiry date must be in the future.")
                return

        connection = get_connection()
        connection.autocommit = False
        cursor = connection.cursor()

        try:
            if cust_id_str == "(auto)":
                cursor.execute("""
                    INSERT INTO Customers (CustomerEmail, PasswordHash, FirstName, LastName, Contact)
                    OUTPUT inserted.CustomerID
                    VALUES (?, ?, ?, ?, ?)
                """, (email, pwd_hash, first_name, last_name, contact))
                new_cust_id = cursor.fetchone()[0]
                self.lblCustomerId.setText(str(new_cust_id))
                cust_id = new_cust_id
            else:
                cust_id = int(cust_id_str)
                if self.grpOnline.isChecked() and password:
                    cursor.execute("""
                        UPDATE Customers 
                        SET CustomerEmail = ?, PasswordHash = ?, FirstName = ?, LastName = ?, Contact = ?
                        WHERE CustomerID = ?
                    """, (email, pwd_hash, first_name, last_name, contact, cust_id))
                elif self.grpOnline.isChecked():
                    cursor.execute("""
                        UPDATE Customers 
                        SET CustomerEmail = ?, FirstName = ?, LastName = ?, Contact = ?
                        WHERE CustomerID = ?
                    """, (email, first_name, last_name, contact, cust_id))
                else:
                    cursor.execute("""
                        UPDATE Customers 
                        SET CustomerEmail = NULL, PasswordHash = NULL, FirstName = ?, LastName = ?, Contact = ?
                        WHERE CustomerID = ?
                    """, (first_name, last_name, contact, cust_id))

            if self.grpLoyalty.isChecked():
                expiry = self.dteExpiry.date().toPyDate()
                cashback = self.dspCashbackRate.value()
                
                if self.lblCardCode.text() == "(auto)":
                    new_card_code = "LC-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=7))
                    cursor.execute("""
                        INSERT INTO LoyaltyCards (CardCode, CustomerID, ExpiryDate, CashbackRate)
                        VALUES (?, ?, ?, ?)
                    """, (new_card_code, cust_id, expiry, cashback))
                    self.lblCardCode.setText(new_card_code)
                else:
                    existing_code = self.lblCardCode.text()
                    cursor.execute("""
                        UPDATE LoyaltyCards 
                        SET ExpiryDate = ?, CashbackRate = ?
                        WHERE CardCode = ?
                    """, (expiry, cashback, existing_code))
            else:
                cursor.execute("DELETE FROM LoyaltyCards WHERE CustomerID = ?", (cust_id,))
                self.lblCardCode.setText("(auto)")
                self.lblIssueDate.setText(QDate.currentDate().toString("yyyy-MM-dd"))
                self.dteExpiry.setDate(QDate.currentDate().addYears(1))
                self.lblPoints.setText("0")
                self.dspCashbackRate.setValue(1.0)

            connection.commit()
            QMessageBox.information(self, "Success", "Customer saved successfully.")
            self.refresh()

        except pyodbc.IntegrityError as e:
            connection.rollback()
            if 'UQ_Customers_Email' in str(e):
                QMessageBox.warning(self, "Validation Error", "This email is already registered to another customer.")
            else:
                QMessageBox.critical(self, "Database Error", str(e))
        except Exception as e:
            connection.rollback()
            QMessageBox.critical(self, "Error", str(e))
        finally:
            connection.close()


# ===========================================================================
# PAGE 6 – Suppliers & Restock  (suppliers_restock_page.ui)
# Widgets (Restock tab): tblLowStock, tblOrders, grpOrder,
#          lblOrderProduct, lblOrderStock, lblOrderReorder,
#          cmbSupplier, spnOrderQty, dspOrderTotal, dtePlaceDate, btnPlaceOrder
# Widgets (Suppliers tab): tblSuppliers, grpSupplier,
#          lblSupplierId, edSupplierName, edSupplierEmail, edSupplierContact,
#          btnSupNew, btnSupDelete, btnSupSave
# ===========================================================================


class SuppliersPage(SuppliersPageUI, _SuppliersBase):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setupUi(self)
        self._selected_barcode = None
        self._selected_order_id = None
        self._selected_cost_price = 0.0
        self.dspOrderTotal.setReadOnly(True)
        self._connect_signals()

    def _connect_signals(self):
        # Restock tab
        self.tblLowStock.itemSelectionChanged.connect(self._select_low_stock_product)
        self.tblOrders.itemSelectionChanged.connect(self._load_order_form)
        self.spnOrderQty.valueChanged.connect(self._update_order_total)
        self.btnPlaceOrder.clicked.connect(self._place_order)
        # Suppliers tab
        self.tblSuppliers.itemSelectionChanged.connect(self._load_supplier_form)
        self.btnSupNew.clicked.connect(self._new_supplier)
        self.btnSupDelete.clicked.connect(self._delete_supplier)
        self.btnSupSave.clicked.connect(self._save_supplier)

    def refresh(self):
        self.populate_low_stock_table()
        self.populate_orders_table()
        self.populate_suppliers_table()
        self._populate_supplier_combo()
        self._apply_role_permissions()

    def _apply_role_permissions(self):
        """Enforces role-based permissions for Restock Orders and Supplier CRUD."""
        role = getattr(self.window(), "_employee", {}).get("role", "")
        is_manager = (role == "Manager")
        can_restock = role in ("Manager", "Stocker")

        # Restock Tab Controls
        self.cmbSupplier.setEnabled(can_restock)
        self.spnOrderQty.setReadOnly(not (can_restock and self._selected_barcode is not None))
        self.dspOrderTotal.setReadOnly(True)  # Always auto-calculated; never manually editable
        self.dtePlaceDate.setEnabled(can_restock)
        self.btnPlaceOrder.setEnabled(can_restock and self._selected_barcode is not None)

        # Suppliers Tab Controls (Managers only)
        self.edSupplierName.setReadOnly(not is_manager)
        self.edSupplierEmail.setReadOnly(not is_manager)
        self.edSupplierContact.setReadOnly(not is_manager)
        self.btnSupNew.setEnabled(is_manager)
        self.btnSupDelete.setEnabled(is_manager)
        self.btnSupSave.setEnabled(is_manager)

    def _update_order_total(self):
        """Automatically calculates dspOrderTotal from product CostPrice * spnOrderQty."""
        if self._selected_barcode is None:
            return
        total = round(self._selected_cost_price * self.spnOrderQty.value(), 2)
        self.dspOrderTotal.setValue(total)

    def populate_low_stock_table(self):
        """
        Fills tblLowStock with columns: Barcode | Name | Category | Stock | Reorder Level.
        """
        role = getattr(self.window(), "_employee", {}).get("role", "")
        emp_id = getattr(self.window(), "_employee", {}).get("id")

        connection = get_connection()
        cursor = connection.cursor()
        rows = []

        try:
            if role == "Stocker":
                cursor.execute("""
                    SELECT Barcode, Name, CategoryName, StockQty, PreorderAmt
                    FROM Products
                    WHERE StockQty <= ISNULL(PreorderAmt, 0)
                      AND CategoryName IN (
                          SELECT CategoryName FROM AccessCategory WHERE EmployeeID = ?
                      )
                    ORDER BY StockQty ASC
                """, (emp_id,))
                rows = cursor.fetchall()
            elif role == "Manager":
                cursor.execute("""
                    SELECT Barcode, Name, CategoryName, StockQty, PreorderAmt
                    FROM Products
                    WHERE StockQty <= ISNULL(PreorderAmt, 0)
                    ORDER BY StockQty ASC
                """)
                rows = cursor.fetchall()
        finally:
            connection.close()

        _fill_table(self.tblLowStock, rows, stretch_col=1)

    def populate_orders_table(self):
        """
        Fills tblOrders from ResupplyOrders JOIN Products JOIN Suppliers.
        Columns: Order ID | Product | Supplier | Qty | Total | Date
        """
        connection = get_connection()
        cursor = connection.cursor()
        try:
            cursor.execute("""
                SELECT 
                    r.RestockOrderID, 
                    p.Name, 
                    s.Name, 
                    r.Qty, 
                    r.TotalAmount, 
                    r.PlaceDate
                FROM ResupplyOrders r
                INNER JOIN Products p ON r.Barcode = p.Barcode
                INNER JOIN Suppliers s ON r.SupplierID = s.SupplierID
                ORDER BY r.RestockOrderID DESC
            """)
            rows = cursor.fetchall()
        finally:
            connection.close()

        _fill_table(self.tblOrders, rows, stretch_col=1)

    def populate_suppliers_table(self):
        """
        Fills tblSuppliers from Suppliers.
        Columns: ID | Name | Email | Contact
        """
        connection = get_connection()
        cursor = connection.cursor()
        try:
            cursor.execute("""
                SELECT SupplierID, Name, ISNULL(Email, '-'), ISNULL(Contact, '-')
                FROM Suppliers
                ORDER BY SupplierID DESC
            """)
            rows = cursor.fetchall()
        finally:
            connection.close()

        _fill_table(self.tblSuppliers, rows, stretch_col=1)

    def _populate_supplier_combo(self, selected_supplier_id=None):
        connection = get_connection()
        try:
            cursor = connection.cursor()
            cursor.execute("SELECT SupplierID, Name FROM Suppliers ORDER BY Name")
            suppliers = cursor.fetchall()

            self.cmbSupplier.clear()
            for supplier_id, supplier_name in suppliers:
                self.cmbSupplier.addItem(str(supplier_name), supplier_id)

            if selected_supplier_id is not None:
                index = self.cmbSupplier.findData(selected_supplier_id)
                if index >= 0:
                    self.cmbSupplier.setCurrentIndex(index)
        finally:
            connection.close()

    def _load_order_form(self):
        """Loads an existing historical restock order for read-only inspection."""
        row = self.tblOrders.currentRow()
        if row < 0:
            return
        order_id_item = self.tblOrders.item(row, 0)
        if order_id_item is None:
            return
        try:
            order_id = int(order_id_item.text())
        except ValueError:
            QMessageBox.warning(self, "Selection Error", "Invalid restock order ID.")
            return

        self._selected_order_id = order_id
        self._selected_barcode = None
        self._selected_cost_price = 0.0

        connection = get_connection()
        try:
            cursor = connection.cursor()
            cursor.execute("""
                SELECT r.Barcode, p.Name, p.StockQty, p.PreorderAmt, r.SupplierID, r.Qty, r.TotalAmount, r.PlaceDate
                FROM ResupplyOrders r
                INNER JOIN Products p ON r.Barcode = p.Barcode
                WHERE r.RestockOrderID = ?
            """, (order_id,))
            order = cursor.fetchone()

            if order is None:
                QMessageBox.warning(self, "Order Not Found", "The selected restock order could not be found.")
                return

            (_, product_name, stock_qty, preorder_amt, supplier_id, order_qty, total_amnt, place_date) = order

            self.lblOrderProduct.setText(str(product_name))
            self.lblOrderStock.setText(str(stock_qty))
            self.lblOrderReorder.setText(str(preorder_amt))
            self.spnOrderQty.setValue(int(order_qty))
            self.dspOrderTotal.setValue(float(total_amnt))

            if place_date is not None:
                self.dtePlaceDate.setDate(QDate(place_date.year, place_date.month, place_date.day))
        finally:
            connection.close()

        self._populate_supplier_combo(supplier_id)
        self._apply_role_permissions()

    def _select_low_stock_product(self):
        row = self.tblLowStock.currentRow()
        if row < 0:
            return

        barcode_item = self.tblLowStock.item(row, 0)
        name_item = self.tblLowStock.item(row, 1)
        stock_item = self.tblLowStock.item(row, 3)
        reorder_item = self.tblLowStock.item(row, 4)
        if barcode_item is None:
            return

        barcode = str(barcode_item.text()).strip()

        # Fetch unit CostPrice from Products so order totals calculate automatically
        connection = get_connection()
        try:
            cursor = connection.cursor()
            cursor.execute("SELECT CostPrice FROM Products WHERE Barcode = ?", (barcode,))
            price_row = cursor.fetchone()
            self._selected_cost_price = float(price_row[0]) if (price_row and price_row[0] is not None) else 0.0
        finally:
            connection.close()

        self._selected_barcode = barcode
        self._selected_order_id = None
        self.lblOrderProduct.setText(str(name_item.text()))
        self.lblOrderStock.setText(str(stock_item.text()))
        self.lblOrderReorder.setText(str(reorder_item.text()))

        self._populate_supplier_combo()
        suggested_qty = max(1, 10 + int(reorder_item.text()) - int(stock_item.text()))
        self.spnOrderQty.setValue(suggested_qty)
        self._update_order_total()
        self.dtePlaceDate.setDate(QDate.currentDate())
        self._apply_role_permissions()

    def _place_order(self):
        role = getattr(self.window(), "_employee", {}).get("role", "")
        emp_id = getattr(self.window(), "_employee", {}).get("id")

        if role not in ("Manager", "Stocker"):
            QMessageBox.warning(self, "Access Denied", "Only Managers and Stockers can place restock orders.")
            return

        if not self._selected_barcode:
            QMessageBox.warning(self, "Selection Error", "Please select a low-stock product first.")
            return

        supplier_id = self.cmbSupplier.currentData()
        if supplier_id is None:
            QMessageBox.warning(self, "Validation Error", "Please select a valid supplier.")
            return

        ordered_qty = self.spnOrderQty.value()
        place_date = self.dtePlaceDate.date().toPyDate()

        if ordered_qty <= 0 or place_date is None:
            QMessageBox.warning(self, "Validation Error", "Order quantity must be greater than zero.")
            return

        connection = get_connection()
        connection.autocommit = False
        try:
            cursor = connection.cursor()
            cursor.execute("""
                SELECT StockQty, PreorderAmt, CategoryName, CostPrice
                FROM Products
                WHERE Barcode = ?
            """, (self._selected_barcode,))
            prod = cursor.fetchone()

            if prod is None:
                QMessageBox.warning(self, "Validation Error", "Selected product no longer exists.")
                return

            stock_qty, preorder_amt, category_name, cost_price = prod

            if stock_qty > preorder_amt:
                QMessageBox.warning(self, "Validation Error", "Selected product is no longer low-stock.")
                return

            if role == "Stocker":
                cursor.execute("""
                    SELECT 1 FROM AccessCategory
                    WHERE EmployeeID = ? AND CategoryName = ?
                """, (emp_id, category_name))
                if cursor.fetchone() is None:
                    QMessageBox.warning(self, "Access Denied", "You do not have category access to restock this product.")
                    return

            cursor.execute("SELECT 1 FROM Suppliers WHERE SupplierID = ?", (supplier_id,))
            if cursor.fetchone() is None:
                QMessageBox.warning(self, "Validation Error", "Selected supplier does not exist.")
                return

            unit_cost = float(cost_price) if cost_price is not None else 0.0
            total_amount = round(unit_cost * ordered_qty, 2)
            self.dspOrderTotal.setValue(total_amount)

            if total_amount <= 0:
                QMessageBox.warning(self, "Validation Error", "Product cost price must be greater than zero to place a restock order.")
                return

            cursor.execute("""
                INSERT INTO ResupplyOrders (Barcode, SupplierID, Qty, PlaceDate, TotalAmount)
                VALUES (?, ?, ?, ?, ?)
            """, (self._selected_barcode, supplier_id, ordered_qty, place_date, total_amount))

            cursor.execute("""
                UPDATE Products
                SET StockQty = StockQty + ?
                WHERE Barcode = ?
            """, (ordered_qty, self._selected_barcode))

            connection.commit()
            QMessageBox.information(self, "Success", f"Restock order placed successfully (Total: Rs. {total_amount:.2f}).")

            # Reset selection state
            self._selected_barcode = None
            self._selected_cost_price = 0.0
            self.lblOrderProduct.setText("-")
            self.lblOrderStock.setText("-")
            self.lblOrderReorder.setText("-")
            self.spnOrderQty.setValue(0)
            self.dspOrderTotal.setValue(0.0)
            self.refresh()

        except Exception as e:
            connection.rollback()
            QMessageBox.critical(self, "Error", f"Could not place restock order.\n{e}")
        finally:
            connection.close()

    # --- SUPPLIERS TAB LOGIC ---

    def _load_supplier_form(self):
        row = self.tblSuppliers.currentRow()
        if row < 0:
            return
        supplier_id_item = self.tblSuppliers.item(row, 0)
        if supplier_id_item is None:
            return

        supplier_id = int(supplier_id_item.text())
        self.lblSupplierId.setText(str(supplier_id))

        connection = get_connection()
        try:
            cursor = connection.cursor()
            cursor.execute("SELECT Name, Email, Contact FROM Suppliers WHERE SupplierID = ?", (supplier_id,))
            supplier = cursor.fetchone()

            if supplier:
                self.edSupplierName.setText(supplier.Name)
                self.edSupplierEmail.setText(supplier.Email if supplier.Email else "")
                self.edSupplierContact.setText(supplier.Contact if supplier.Contact else "")
        finally:
            connection.close()

        self._apply_role_permissions()

    def _new_supplier(self):
        if getattr(self.window(), "_employee", {}).get("role", "") != "Manager":
            QMessageBox.warning(self, "Access Denied", "Only managers can add suppliers.")
            return

        self.lblSupplierId.setText("(auto)")
        self.edSupplierName.clear()
        self.edSupplierEmail.clear()
        self.edSupplierContact.clear()
        self.tblSuppliers.clearSelection()
        self._apply_role_permissions()

    def _delete_supplier(self):
        if getattr(self.window(), "_employee", {}).get("role", "") != "Manager":
            QMessageBox.warning(self, "Access Denied", "Only managers can delete suppliers.")
            return

        supplier_id = self.lblSupplierId.text().strip()
        if not supplier_id or supplier_id == "(auto)":
            QMessageBox.warning(self, "Delete Error", "No supplier selected to delete.")
            return

        reply = QMessageBox.question(
            self,
            'Confirm Delete',
            f"Are you sure you want to delete Supplier ID {supplier_id}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            connection = get_connection()
            cursor = connection.cursor()
            try:
                cursor.execute("DELETE FROM Suppliers WHERE SupplierID = ?", (int(supplier_id),))
                connection.commit()
                self._new_supplier()
                self.populate_suppliers_table()
                self._populate_supplier_combo()
                QMessageBox.information(self, "Success", "Supplier deleted successfully.")
            except Exception as e:
                connection.rollback()
                QMessageBox.critical(self, "Error", f"Could not delete supplier.\n{e}")
            finally:
                connection.close()

    def _save_supplier(self):
        if getattr(self.window(), "_employee", {}).get("role", "") != "Manager":
            QMessageBox.warning(self, "Access Denied", "Only managers can create or modify suppliers.")
            return

        sup_id_str = self.lblSupplierId.text().strip()
        is_new = (not sup_id_str or sup_id_str == "(auto)")

        name = self.edSupplierName.text().strip()
        email = self.edSupplierEmail.text().strip() or None
        contact = self.edSupplierContact.text().strip() or None

        if not name:
            QMessageBox.warning(self, "Validation Error", "Name is required.")
            return

        if email and not re.match(r"[^@]+@[^@]+\.[^@]+", email):
            QMessageBox.warning(self, "Validation Error", "Invalid email format.")
            return

        connection = get_connection()
        cursor = connection.cursor()
        try:
            if email:
                if is_new:
                    cursor.execute("SELECT SupplierID FROM Suppliers WHERE Email = ?", (email,))
                else:
                    cursor.execute("SELECT SupplierID FROM Suppliers WHERE Email = ? AND SupplierID != ?", (email, int(sup_id_str)))

                if cursor.fetchone():
                    QMessageBox.warning(self, "Validation Error", "This email already exists and is linked to another Supplier.")
                    return

            if is_new:
                cursor.execute("""
                    INSERT INTO Suppliers (Name, Email, Contact)
                    OUTPUT inserted.SupplierID
                    VALUES (?, ?, ?)
                """, (name, email, contact))
                new_id = cursor.fetchone()[0]
                self.lblSupplierId.setText(str(new_id))
            else:
                cursor.execute("""
                    UPDATE Suppliers
                    SET Name = ?, Email = ?, Contact = ?
                    WHERE SupplierID = ?
                """, (name, email, contact, int(sup_id_str)))

            connection.commit()
            QMessageBox.information(self, "Success", "Supplier saved successfully.")
            self.populate_suppliers_table()
            self._populate_supplier_combo()
        except Exception as e:
            connection.rollback()
            QMessageBox.critical(self, "Error", f"Could not save supplier.\n{e}")
        finally:
            connection.close()

# ===========================================================================
# PAGE 7 – Employees  (employees_page.ui)
# Widgets: edSearch, cmbRoleFilter, tblEmployees,
#          lblEmployeeId, edName, edCnic, edEmail, edPhone,
#          dteJoinDate, cmbRole, dspSalary,
#          edPassword, lstCategoryAccess,
#          lblProfilePicture, btnBrowsePicture,
#          btnNew, btnDelete, btnSave
# ===========================================================================

class EmployeesPage(EmployeesPageUI, _EmployeesBase):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setupUi(self)
        self._picture_path = None
        self._connect_signals()

    def _connect_signals(self):
        self.edSearch.textChanged.connect(self._handle_search)
        self.cmbRoleFilter.currentIndexChanged.connect(self._handle_search)
        self.tblEmployees.itemSelectionChanged.connect(self._load_employee_form)
        self.btnNew.clicked.connect(self._new_employee)
        self.btnDelete.clicked.connect(self._delete_employee)
        self.btnSave.clicked.connect(self._save_employee)
        self.btnBrowsePicture.clicked.connect(self._browse_picture)

    def refresh(self):
        self.populate_roles_combo()
        self.populate_employees_table()
        self._load_category_access_list()
        self._apply_role_permissions()

    def _apply_role_permissions(self):
        """Enforces field and button permissions based on employee role."""
        role = getattr(self.window(), "_employee", {}).get("role", "Manager")
        is_manager = (role == "Manager")

        self.edName.setReadOnly(not is_manager)
        self.edCnic.setReadOnly(not is_manager)
        self.edEmail.setReadOnly(not is_manager)
        self.edPhone.setReadOnly(not is_manager)
        self.dteJoinDate.setEnabled(is_manager)
        self.cmbRole.setEnabled(is_manager)
        self.dspSalary.setReadOnly(not is_manager)
        self.edPassword.setReadOnly(not is_manager)
        self.lstCategoryAccess.setEnabled(is_manager)
        self.btnBrowsePicture.setEnabled(is_manager)
        
        self.btnNew.setEnabled(is_manager)
        self.btnDelete.setEnabled(is_manager)
        self.btnSave.setEnabled(is_manager)

    def populate_roles_combo(self):
        roles = ["Cashier", "Stocker", "Manager"]

        current_filter = self.cmbRoleFilter.currentText()
        current_form_role = self.cmbRole.currentText()

        self.cmbRoleFilter.blockSignals(True)
        self.cmbRoleFilter.clear()
        self.cmbRoleFilter.addItem("All roles")
        for r in roles:
            self.cmbRoleFilter.addItem(r)
        filter_idx = self.cmbRoleFilter.findText(current_filter)
        if filter_idx >= 0:
            self.cmbRoleFilter.setCurrentIndex(filter_idx)
        self.cmbRoleFilter.blockSignals(False)

        self.cmbRole.blockSignals(True)
        self.cmbRole.clear()
        for r in roles:
            self.cmbRole.addItem(r)
        form_idx = self.cmbRole.findText(current_form_role)
        if form_idx >= 0:
            self.cmbRole.setCurrentIndex(form_idx)
        self.cmbRole.blockSignals(False)

    def _handle_search(self, *args):
        search_text = self.edSearch.text().strip()
        role_filter = self.cmbRoleFilter.currentText()
        self.populate_employees_table(search=search_text, role_filter=role_filter)

    def populate_employees_table(self, search="", role_filter="All roles"):
        connection = get_connection()
        cursor = connection.cursor()

        query = """
            SELECT 
                EmployeeID, 
                Name, 
                Role, 
                Email, 
                ISNULL(PhoneNumber, '-') AS Phone, 
                JoinDate
            FROM Employees
            WHERE 1=1
        """
        params = []

        if search:
            query += " AND (Name LIKE ? OR CNIC LIKE ? OR Email LIKE ? OR PhoneNumber LIKE ?)"
            wildcard = f"%{search}%"
            params.extend([wildcard, wildcard, wildcard, wildcard])

        if role_filter and role_filter != "All roles":
            query += " AND Role = ?"
            params.append(role_filter)

        query += " ORDER BY EmployeeID DESC"

        cursor.execute(query, params)
        rows = cursor.fetchall()
        connection.close()

        _fill_table(self.tblEmployees, rows, stretch_col=1)

    def _load_category_access_list(self):
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute("SELECT CategoryName FROM Categories ORDER BY CategoryName")
        categories = [row[0] for row in cursor.fetchall()]
        connection.close()

        self.lstCategoryAccess.clear()
        for cat in categories:
            item = QListWidgetItem(cat)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            self.lstCategoryAccess.addItem(item)

    def _load_employee_form(self):
        row = self.tblEmployees.currentRow()
        if row < 0:
            return

        emp_id_item = self.tblEmployees.item(row, 0)
        if not emp_id_item:
            return

        emp_id = int(emp_id_item.text())
        self.lblEmployeeId.setText(str(emp_id))

        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT Name, CNIC, Email, PhoneNumber, JoinDate, Role, Salary, ProfilePicture
            FROM Employees
            WHERE EmployeeID = ?
        """, (emp_id,))
        emp = cursor.fetchone()

        if emp:
            self.edName.setText(emp.Name)
            self.edCnic.setText(emp.CNIC)
            self.edEmail.setText(emp.Email)
            self.edPhone.setText(emp.PhoneNumber if emp.PhoneNumber else "")
            self.dteJoinDate.setDate(QDate.fromString(str(emp.JoinDate), "yyyy-MM-dd"))
            
            role_idx = self.cmbRole.findText(emp.Role)
            if role_idx >= 0:
                self.cmbRole.setCurrentIndex(role_idx)

            self.dspSalary.setValue(float(emp.Salary))
            self.edPassword.clear()

            self._picture_path = emp.ProfilePicture
            if self._picture_path and os.path.exists(self._picture_path):
                pixmap = QPixmap(self._picture_path).scaled(100, 100, Qt.AspectRatioMode.KeepAspectRatio)
                self.lblProfilePicture.setPixmap(pixmap)
            else:
                self.lblProfilePicture.setText("No Image")

        cursor.execute("SELECT CategoryName FROM AccessCategory WHERE EmployeeID = ?", (emp_id,))
        granted_cats = {r[0] for r in cursor.fetchall()}
        connection.close()

        for i in range(self.lstCategoryAccess.count()):
            item = self.lstCategoryAccess.item(i)
            if item.text() in granted_cats:
                item.setCheckState(Qt.CheckState.Checked)
            else:
                item.setCheckState(Qt.CheckState.Unchecked)

        self._apply_role_permissions()

    def _new_employee(self):
        if getattr(self.window(), "_employee", {}).get("role", "Manager") != "Manager":
            QMessageBox.warning(self, "Access Denied", "Only managers can add new employees.")
            return

        self.lblEmployeeId.setText("(auto)")
        self.edName.clear()
        self.edCnic.clear()
        self.edEmail.clear()
        self.edPhone.clear()
        self.dteJoinDate.setDate(QDate.currentDate())
        self.cmbRole.setCurrentIndex(0)
        self.dspSalary.setValue(0.0)
        self.edPassword.clear()
        self._picture_path = None
        self.lblProfilePicture.setText("No Image")

        for i in range(self.lstCategoryAccess.count()):
            self.lstCategoryAccess.item(i).setCheckState(Qt.CheckState.Unchecked)

        self.tblEmployees.clearSelection()
        self._apply_role_permissions()

    def _delete_employee(self):
        if getattr(self.window(), "_employee", {}).get("role", "Manager") != "Manager":
            QMessageBox.warning(self, "Access Denied", "Only managers can delete employee records.")
            return

        emp_id_str = self.lblEmployeeId.text()
        if emp_id_str == "(auto)":
            return

        emp_id = int(emp_id_str)
        reply = QMessageBox.question(
            self, 
            'Confirm Delete', 
            f"Are you sure you want to delete Employee ID {emp_id}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            connection = get_connection()
            cursor = connection.cursor()
            try:
                cursor.execute("DELETE FROM Employees WHERE EmployeeID = ?", (emp_id,))
                connection.commit()
                self.refresh()
                self._new_employee()
                QMessageBox.information(self, "Success", "Employee deleted successfully.")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Could not delete employee.\n{e}")
            finally:
                connection.close()

    def _save_employee(self):
        if getattr(self.window(), "_employee", {}).get("role", "Manager") != "Manager":
            QMessageBox.warning(self, "Access Denied", "Only managers can create or modify employees.")
            return

        emp_id_str = self.lblEmployeeId.text()
        name = self.edName.text().strip()
        cnic = self.edCnic.text().strip()
        email = self.edEmail.text().strip()
        phone = self.edPhone.text().strip() or None
        join_date = self.dteJoinDate.date().toPyDate()
        role = self.cmbRole.currentText().strip()
        salary = self.dspSalary.value()
        password = self.edPassword.text()

        if not name:
            QMessageBox.warning(self, "Validation", "Name is required.")
            return
        if not cnic or not re.fullmatch(r'\d{5}-\d{7}-\d', cnic):
            QMessageBox.warning(self, "Validation", "CNIC must be in format #####-#######-#.")
            return
        if not email or not re.match(r'[^@]+@[^@]+\.[^@]+', email):
            QMessageBox.warning(self, "Validation", "Valid email address is required.")
            return
        if salary < 0:
            QMessageBox.warning(self, "Validation", "Salary cannot be negative.")
            return
        if role not in ['Cashier', 'Stocker', 'Manager']:
            QMessageBox.warning(self, "Validation", "Invalid Role selected.")
            return

        if emp_id_str == "(auto)" and not password:
            QMessageBox.warning(self, "Validation", "Password is required for new employees.")
            return

        checked_cats = []
        for i in range(self.lstCategoryAccess.count()):
            item = self.lstCategoryAccess.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                checked_cats.append(item.text())

        connection = get_connection()
        connection.autocommit = False
        cursor = connection.cursor()

        try:
            if emp_id_str == "(auto)":
                pwd_hash = hash_password(password)
                cursor.execute("""
                    INSERT INTO Employees (Name, CNIC, Email, PasswordHash, PhoneNumber, JoinDate, Role, Salary, ProfilePicture)
                    OUTPUT inserted.EmployeeID
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (name, cnic, email, pwd_hash, phone, join_date, role, salary, self._picture_path))
                emp_id = cursor.fetchone()[0]
                self.lblEmployeeId.setText(str(emp_id))
            else:
                emp_id = int(emp_id_str)
                if password:
                    pwd_hash = hash_password(password)
                    cursor.execute("""
                        UPDATE Employees
                        SET Name = ?, CNIC = ?, Email = ?, PasswordHash = ?, PhoneNumber = ?, JoinDate = ?, Role = ?, Salary = ?, ProfilePicture = ?
                        WHERE EmployeeID = ?
                    """, (name, cnic, email, pwd_hash, phone, join_date, role, salary, self._picture_path, emp_id))
                else:
                    cursor.execute("""
                        UPDATE Employees
                        SET Name = ?, CNIC = ?, Email = ?, PhoneNumber = ?, JoinDate = ?, Role = ?, Salary = ?, ProfilePicture = ?
                        WHERE EmployeeID = ?
                    """, (name, cnic, email, phone, join_date, role, salary, self._picture_path, emp_id))

            cursor.execute("DELETE FROM AccessCategory WHERE EmployeeID = ?", (emp_id,))
            for cat in checked_cats:
                cursor.execute("INSERT INTO AccessCategory (EmployeeID, CategoryName) VALUES (?, ?)", (emp_id, cat))

            connection.commit()
            QMessageBox.information(self, "Success", "Employee saved successfully.")
            self.refresh()

        except pyodbc.IntegrityError as e:
            connection.rollback()
            err_str = str(e)
            if 'UQ_Employees_CNIC' in err_str:
                QMessageBox.warning(self, "Validation Error", "This CNIC is already registered to another employee.")
            elif 'UQ_Employees_Email' in err_str:
                QMessageBox.warning(self, "Validation Error", "This Email is already registered to another employee.")
            else:
                QMessageBox.critical(self, "Database Error", err_str)
        except Exception as e:
            connection.rollback()
            QMessageBox.critical(self, "Error", str(e))
        finally:
            connection.close()

    def _browse_picture(self):
        if getattr(self.window(), "_employee", {}).get("role", "Manager") != "Manager":
            return
        path, _ = QFileDialog.getOpenFileName(self, "Select Profile Picture", "", "Images (*.png *.jpg *.jpeg)")
        if path:
            self._picture_path = path
            pixmap = QPixmap(path).scaled(100, 100, Qt.AspectRatioMode.KeepAspectRatio)
            self.lblProfilePicture.setPixmap(pixmap)
            

# ===========================================================================
# MAIN WINDOW  (main_window.ui)
# Widgets: lblAppTitle, navList, lblCurrentUser, btnLogout, pageStack
# ===========================================================================

class MainWindow(MainWindowUI, _MainBase):
    """
    Application shell. Embeds all 8 page widgets into pageStack and enforces
    role-based access so each employee type can only reach their allowed pages.

    Access matrix
    ─────────────
    Index │ Page                  │ Cashier │ Stocker │ Manager
    ──────┼───────────────────────┼─────────┼─────────┼────────
      0   │ New Sale              │   ✓     │         │   ✓
      1   │ Sales History         │   ✓     │         │   ✓
      2   │ Refunds               │         │         │   ✓
      3   │ Products              │ ✓ (View)│ ✓ (View)│ ✓ (Edit)
      4   │ Categories & Discounts│         │         │   ✓
      5   │ Customers             │   ✓     │         │   ✓
      6   │ Suppliers & Restock   │         │   ✓     │   ✓
      7   │ Employees             │         │         │   ✓
    """

    _PAGE_CLASSES = [
        SalePage,           # 0 – New Sale
        SalesHistoryPage,   # 1 – Sales History
        RefundsPage,        # 2 – Refunds
        ProductsPage,       # 3 – Products
        CatalogRulesPage,   # 4 – Categories & Discounts
        CustomersPage,      # 5 – Customers
        SuppliersPage,      # 6 – Suppliers & Restock
        EmployeesPage,      # 7 – Employees
    ]

    # Pages each role is ALLOWED to access (by page index above).
    # Manager gets everything; Cashier handles sales/customers;
    # Stocker handles inventory and supply chain.
    # Pages each role is ALLOWED to access (by page index above).
    # Manager: Full access to all 8 pages.
    # Cashier: New Sale, Sales History, Products (View-only), Customers.
    # Stocker: Products (View-only), Suppliers & Restock.
    _ROLE_ACCESS: dict[str, set[int]] = {
        "Cashier": {0, 1, 3, 5},
        "Stocker": {3, 6},
        "Manager": {0, 1, 2, 3, 4, 5, 6, 7},
    }

    def __init__(self, employee=None):
        super().__init__()
        self.setupUi(self)
        self._employee = employee or {}
        self._pages: list[QWidget] = []
        self._populate_page_stack()
        self._update_user_label()
        self.navList.currentRowChanged.connect(self._on_page_changed)
        self.btnLogout.clicked.connect(self._handle_logout)
        self._apply_role_access()
        self.navList.setCurrentRow(0)

    def _populate_page_stack(self):
        for PageClass in self._PAGE_CLASSES:
            page = PageClass(parent=self)
            self._pages.append(page)
            self.pageStack.addWidget(page)

    def _update_user_label(self):
        name = (self._employee.get("name") or
                self._employee.get("email") or "-")
        role = self._employee.get("role", "")
        label = f"Signed in as: {name}"
        if role:
            label += f"  [{role}]"
        self.lblCurrentUser.setText(label)

    def _apply_role_access(self):
        """Hides disallowed sidebar items and routes the user to their first permitted page."""
        role = self._employee.get("role", "")
        allowed = self._ROLE_ACCESS.get(role, set())

        if not allowed:
            QMessageBox.critical(
                self, "Access Denied",
                f"Unrecognised role '{role}'. Contact your manager."
            )
            QApplication.quit()
            return

        for i in range(self.navList.count()):
            item = self.navList.item(i)
            if i in allowed:
                item.setHidden(False)
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            else:
                item.setHidden(True)
                item.setFlags(Qt.ItemFlag.NoItemFlags)

        first_allowed = min(allowed)
        self.navList.setCurrentRow(first_allowed)
        self._on_page_changed(first_allowed)

    def _on_page_changed(self, index: int):
        role = self._employee.get("role", "")
        allowed = self._ROLE_ACCESS.get(role, set())
        if index not in allowed:
            if allowed:
                self.navList.setCurrentRow(min(allowed))
            return

        self.pageStack.setCurrentIndex(index)
        page = self._pages[index]
        if hasattr(page, "refresh"):
            page.refresh()

    def _handle_logout(self):
        self.hide()
        dlg = LoginDialog()
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._employee = dlg.current_employee or {}
            self._update_user_label()
            self._apply_role_access()
            self.show()
        else:
            QApplication.quit()

    # Convenience accessors
    @property
    def sale_page(self)          -> SalePage:          return self._pages[0]
    @property
    def sales_history_page(self) -> SalesHistoryPage:  return self._pages[1]
    @property
    def refunds_page(self)       -> RefundsPage:        return self._pages[2]
    @property
    def products_page(self)      -> ProductsPage:       return self._pages[3]
    @property
    def catalog_rules_page(self) -> CatalogRulesPage:   return self._pages[4]
    @property
    def customers_page(self)     -> CustomersPage:      return self._pages[5]
    @property
    def suppliers_page(self)     -> SuppliersPage:      return self._pages[6]
    @property
    def employees_page(self)     -> EmployeesPage:      return self._pages[7]


# ===========================================================================
# ENTRY POINT
# ===========================================================================

def main():
    app = QApplication(sys.argv)
    app.setStyle("Windows")
    app.setStyleSheet("")

    login = LoginDialog()
    if login.exec() != QDialog.DialogCode.Accepted:
        sys.exit(0)

    window = MainWindow(employee=login.current_employee)
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
