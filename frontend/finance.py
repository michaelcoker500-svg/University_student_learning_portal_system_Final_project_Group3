"""School fees and finance screens with isolated local preview records."""
from datetime import date, datetime, timedelta
from html import escape
import math

from PyQt6.QtCore import QDate, Qt
from PyQt6.QtGui import QColor, QPainter, QPen, QTextDocument
from PyQt6.QtPrintSupport import QPrinter
from PyQt6.QtWidgets import (
    QComboBox, QDateEdit, QDialog, QDoubleSpinBox, QFormLayout, QGridLayout,
    QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
    QTabWidget, QTableWidget, QTableWidgetItem, QTextEdit, QVBoxLayout,
    QWidget,
)


DEFAULT_CATEGORIES = ("Tuition", "Registration", "Examination", "ICT", "Library", "Student Services")
PAYMENT_METHODS = ("Bank transfer", "Cash", "Mobile money", "Other approved method")
PAID, PARTIAL, UNPAID = "Fully paid", "Partially paid", "Unpaid"


def money(value):
    return f"SLE {float(value):,.2f}"


def payment_status(expected, paid):
    if paid <= 0:
        return UNPAID
    if paid >= expected:
        return PAID
    return PARTIAL


class PreviewFinanceStore:
    """Fictional fee structures, accounts and payments held for this preview session."""
    def __init__(self, portal):
        self.students = []
        self.structures = {}
        self.payments = {}
        self.next_structure_id = 1
        self.next_payment_id = 1
        existing = list(portal.students.values())
        if existing:
            student = existing[0]
            self.students.append({"id": student.number, "name": student.name, "programme": student.programme})
        self.students.extend([
            {"id": "FIN-PREV-002", "name": "Preview Student Two", "programme": "Business Studies"},
            {"id": "FIN-PREV-003", "name": "Preview Student Three", "programme": "Information Technology"},
            {"id": "FIN-PREV-004", "name": "Preview Student Four", "programme": "Business Studies"},
        ])
        self.add_structure({"programme": self.students[0]["programme"], "academic_year": "Preview Academic Year 2026",
                            "semester": "Semester 1", "categories": {"Tuition": 2400, "Registration": 150,
                            "Examination": 100, "ICT": 80, "Library": 50}})
        self.add_structure({"programme": "Business Studies", "academic_year": "Preview Academic Year 2026",
                            "semester": "Semester 1", "categories": {"Tuition": 2100, "Registration": 150,
                            "Examination": 90, "Student Services": 75}})
        self.add_structure({"programme": "Information Technology", "academic_year": "Preview Academic Year 2026",
                            "semester": "Semester 1", "categories": {"Tuition": 2600, "Registration": 150,
                            "ICT": 140, "Library": 60}})
        today = date.today()
        for student, amount, days, method, reference, category in (
            (self.students[0], 2780, 42, "Bank transfer", "PREVIEW-PAY-001", "Tuition"),
            (self.students[1], 900, 20, "Mobile money", "PREVIEW-PAY-002", "Tuition"),
            (self.students[1], 250, 7, "Cash", "PREVIEW-PAY-003", "Registration"),
            (self.students[2], 2940, 11, "Bank transfer", "PREVIEW-PAY-004", "Tuition"),
        ):
            self.record_payment({"student_id": student["id"], "student_name": student["name"],
                                 "programme": student["programme"], "payment_date": (today - timedelta(days=days)).isoformat(),
                                 "amount": amount, "method": method, "reference": reference,
                                 "academic_year": "Preview Academic Year 2026", "semester": "Semester 1",
                                 "category": category, "notes": "Fictional preview transaction.", "recorded_by": "Preview Finance Staff"})

    def add_structure(self, values, structure_id=None):
        categories = {str(name).strip(): float(amount) for name, amount in values["categories"].items()}
        if not values.get("programme", "").strip() or not values.get("academic_year", "").strip() or not values.get("semester", "").strip():
            raise ValueError("Programme, academic year and semester are required.")
        if not categories or any(not name or not math.isfinite(amount) or amount <= 0 for name, amount in categories.items()):
            raise ValueError("Add at least one fee category with an amount greater than zero.")
        if any(s["id"] != structure_id and s["programme"] == values["programme"]
               and s["academic_year"] == values["academic_year"] and s["semester"] == values["semester"]
               for s in self.structures.values()):
            raise ValueError("A fee structure already exists for that programme, academic year and semester.")
        if structure_id is None:
            structure_id = self.next_structure_id
            self.next_structure_id += 1
        self.structures[structure_id] = {**values, "categories": categories, "id": structure_id}
        return self.structures[structure_id]

    def expected(self, student, academic_year="Preview Academic Year 2026", semester="Semester 1"):
        return sum(sum(s["categories"].values()) for s in self.structures.values()
                   if s["programme"] == student["programme"] and s["academic_year"] == academic_year and s["semester"] == semester)

    def student_payments(self, student_id):
        return [p for p in self.payments.values() if p["student_id"] == student_id and p["status"] == "Recorded"]

    def account(self, student, academic_year="Preview Academic Year 2026", semester="Semester 1"):
        structure = next((s for s in self.structures.values() if s["programme"] == student["programme"]
                          and s["academic_year"] == academic_year and s["semester"] == semester), None)
        expected = self.expected(student, academic_year, semester)
        payments = [p for p in self.student_payments(student["id"])
                    if p["academic_year"] == academic_year and p["semester"] == semester]
        paid = sum(p["amount"] for p in payments)
        return {**student, "academic_year": academic_year, "semester": semester,
                "expected": expected, "paid": paid, "balance": max(expected - paid, 0),
                "status": payment_status(expected, paid), "categories": dict((structure or {}).get("categories", {}))}

    def accounts(self, student):
        structures = [s for s in self.structures.values() if s["programme"] == student["programme"]]
        if not structures: return [self.account(student)]
        return [self.account(student, s["academic_year"], s["semester"]) for s in structures]

    def overall_account(self, student):
        accounts = self.accounts(student)
        expected = sum(a["expected"] for a in accounts)
        paid = sum(a["paid"] for a in accounts)
        return {**student, "expected": expected, "paid": paid, "balance": max(expected - paid, 0),
                "status": payment_status(expected, paid)}

    def record_payment(self, values):
        reference = str(values.get("reference", "")).strip()
        if not reference:
            raise ValueError("Enter a payment reference.")
        if any(p["reference"].casefold() == reference.casefold() for p in self.payments.values()):
            raise ValueError("That payment reference has already been used. Check the history before trying again.")
        amount = float(values.get("amount", 0))
        if not math.isfinite(amount) or amount <= 0:
            raise ValueError("The payment amount must be greater than zero.")
        student = next((s for s in self.students if s["id"] == values.get("student_id")), None)
        if student is None:
            raise ValueError("Choose a student from the available preview records.")
        required = ("student_name", "programme", "payment_date", "method", "academic_year", "semester", "category")
        if any(not str(values.get(key, "")).strip() for key in required):
            raise ValueError("Complete all required payment fields.")
        try: date.fromisoformat(values["payment_date"])
        except ValueError: raise ValueError("Choose a valid payment date.") from None
        if values["method"] not in PAYMENT_METHODS:
            raise ValueError("Choose an available payment method.")
        structure = next((s for s in self.structures.values() if s["programme"] == student["programme"]
                          and s["academic_year"] == values["academic_year"] and s["semester"] == values["semester"]), None)
        if structure is None or values["category"] not in structure["categories"]:
            raise ValueError("Select a fee category from the student's fee structure.")
        values = {**values, "student_name": student["name"], "programme": student["programme"]}
        row = {**values, "id": self.next_payment_id, "reference": reference,
               "amount": amount, "status": "Recorded", "created_at": datetime.now().isoformat(timespec="seconds")}
        self.payments[self.next_payment_id] = row
        self.next_payment_id += 1
        return row

    def reverse_payment(self, payment_id, reason):
        row = self.payments[payment_id]
        if row["status"] != "Recorded":
            raise ValueError("Only a recorded preview payment can be reversed.")
        if not reason.strip():
            raise ValueError("Enter a correction reason.")
        row["status"] = "Reversed"
        row["correction_reason"] = reason.strip()
        row["reversed_at"] = datetime.now().isoformat(timespec="seconds")
        return row


class FinanceBarChart(QWidget):
    """Small dependency-free bar chart for finance summaries."""
    def __init__(self, parent=None):
        super().__init__(parent); self.values = []; self.empty_text = "No supported data available."
        self.setMinimumHeight(115); self.setMinimumWidth(180)

    def set_data(self, values, empty_text="No supported data available."):
        self.values = [(str(label), float(value)) for label, value in values if float(value) >= 0]
        self.empty_text = empty_text; self.update()

    def paintEvent(self, event):
        painter = QPainter(self); painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect().adjusted(10, 8, -8, -22)
        if not self.values:
            painter.setPen(self.palette().color(self.foregroundRole())); painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, self.empty_text); return
        maximum = max((value for _, value in self.values), default=0) or 1
        gap = 7; width = max(8, (rect.width() - gap * (len(self.values) + 1)) // len(self.values))
        baseline = rect.bottom() - 20; available_height = max(5, rect.height() - 28)
        painter.setPen(QPen(QColor("#D9E0E8"), 1)); painter.drawLine(rect.left(), baseline, rect.right(), baseline)
        for i, (label, value) in enumerate(self.values):
            x = rect.left() + gap + i * (width + gap)
            height = int(available_height * value / maximum) if value else 2
            painter.setPen(Qt.PenStyle.NoPen); painter.setBrush(QColor("#2874A6" if i % 2 == 0 else "#E4572E"))
            painter.drawRoundedRect(x, baseline - height, width, height, 4, 4)
            painter.setPen(self.palette().color(self.foregroundRole()))
            amount_label = f"{value / 1000:.1f}k" if value >= 1000 else f"{value:.0f}"
            painter.drawText(x - 5, baseline - height - 16, width + 10, 14,
                             Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter, amount_label)
            painter.drawText(x - 3, baseline + 3, width + 6, 16, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, label[:10])


class FeeStructureDialog(QDialog):
    def __init__(self, parent, programmes, current=None):
        super().__init__(parent)
        self.setWindowTitle("Edit preview fee structure" if current else "Create preview fee structure")
        self.categories = dict((current or {}).get("categories", {})) or {name: 100 for name in DEFAULT_CATEGORIES[:3]}
        layout = QVBoxLayout(self); form = QFormLayout()
        self.programme = QComboBox(); self.programme.setEditable(True); self.programme.addItems(sorted(set(programmes) | {"Practice Programme", "Business Studies", "Information Technology"}))
        self.year = QLineEdit((current or {}).get("academic_year", "Preview Academic Year 2026"))
        self.semester = QLineEdit((current or {}).get("semester", "Semester 1"))
        form.addRow("Programme", self.programme); form.addRow("Academic year", self.year); form.addRow("Semester", self.semester)
        layout.addLayout(form)
        self.table = QTableWidget(0, 2); self.table.setHorizontalHeaderLabels(["Fee category", "Amount (SLE)"])
        self.table.horizontalHeader().setStretchLastSection(True); layout.addWidget(self.table)
        controls = QHBoxLayout(); add = QPushButton("Add category"); remove = QPushButton("Remove selected")
        add.clicked.connect(self.add_category); remove.clicked.connect(self.remove_category)
        controls.addWidget(add); controls.addWidget(remove); layout.addLayout(controls)
        self.total = QLabel(); self.total.setObjectName("welcomeHeading"); layout.addWidget(self.total)
        hint = QLabel("Preview only · amounts below are fictional and are not official university fees."); hint.setObjectName("panelDescription"); layout.addWidget(hint)
        buttons = QHBoxLayout(); save = QPushButton("Save preview structure"); cancel = QPushButton("Cancel")
        save.clicked.connect(self.accept); cancel.clicked.connect(self.reject); buttons.addWidget(save); buttons.addWidget(cancel); layout.addLayout(buttons)
        if current: self.programme.setCurrentText(current["programme"])
        for name, amount in self.categories.items(): self._append_row(name, amount)
        self.table.itemChanged.connect(self.update_total); self.update_total()

    def _append_row(self, name="", amount=0):
        row = self.table.rowCount(); self.table.insertRow(row)
        self.table.setItem(row, 0, QTableWidgetItem(str(name)))
        self.table.setItem(row, 1, QTableWidgetItem(f"{float(amount):.2f}"))

    def add_category(self): self._append_row("Other approved fee", 100)

    def remove_category(self):
        rows = sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True)
        for row in rows: self.table.removeRow(row)
        self.update_total()

    def update_total(self, *_):
        total = 0.0
        for row in range(self.table.rowCount()):
            try: total += float(self.table.item(row, 1).text())
            except (AttributeError, ValueError): pass
        self.total.setText(f"Total expected: {money(total)}")

    def values(self):
        categories = {}
        for row in range(self.table.rowCount()):
            name_item, amount_item = self.table.item(row, 0), self.table.item(row, 1)
            name = name_item.text().strip() if name_item else ""
            try: amount = float(amount_item.text()) if amount_item else 0
            except ValueError: amount = 0
            if name in categories: raise ValueError("Fee category names must be unique.")
            categories[name] = amount
        return {"programme": self.programme.currentText().strip(), "academic_year": self.year.text().strip(),
                "semester": self.semester.text().strip(), "categories": categories}


class PaymentDialog(QDialog):
    def __init__(self, parent, store):
        super().__init__(parent); self.setWindowTitle("Record preview payment"); self.store = store
        form = QFormLayout(self)
        self.student = QComboBox()
        for row in store.students: self.student.addItem(f"{row['id']} · {row['name']} · {row['programme']}", row["id"])
        self.student.setEditable(True); self.student.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.date = QDateEdit(QDate.currentDate()); self.date.setCalendarPopup(True); self.date.setDisplayFormat("yyyy-MM-dd")
        self.amount = QDoubleSpinBox(); self.amount.setRange(0, 999999999); self.amount.setDecimals(2); self.amount.setPrefix("SLE ")
        self.method = QComboBox(); self.method.addItems(PAYMENT_METHODS)
        self.reference = QLineEdit(); self.reference.setMaxLength(80)
        self.year = QComboBox(); self.semester = QComboBox(); self.category = QComboBox()
        self._refresh_term_fields()
        self.student.currentIndexChanged.connect(self._refresh_term_fields)
        self.year.currentIndexChanged.connect(self._refresh_categories)
        self.notes = QTextEdit(); self.notes.setMaximumHeight(70)
        for label, widget in (("Student", self.student), ("Payment date", self.date), ("Amount", self.amount),
                              ("Payment method", self.method), ("Transaction reference", self.reference),
                              ("Academic year", self.year), ("Semester", self.semester), ("Fee category", self.category),
                              ("Notes", self.notes)):
            form.addRow(label, widget)
        hint = QLabel("Preview only · this does not process money or confirm a real payment."); hint.setObjectName("panelDescription"); hint.setWordWrap(True); form.addRow(hint)
        buttons = QHBoxLayout(); confirm = QPushButton("Review and record preview payment"); cancel = QPushButton("Cancel")
        confirm.clicked.connect(self.accept); cancel.clicked.connect(self.reject); buttons.addWidget(confirm); buttons.addWidget(cancel); form.addRow(buttons)

    def _refresh_term_fields(self, *_):
        student = next((s for s in self.store.students if s["id"] == self.student.currentData()), None)
        structures = [s for s in self.store.structures.values() if student and s["programme"] == student["programme"]]
        years = sorted({s["academic_year"] for s in structures}) or ["Preview Academic Year 2026"]
        self.year.clear(); self.year.addItems(years)
        self._refresh_categories()

    def _refresh_categories(self, *_):
        self.category.clear()
        student = next((s for s in self.store.students if s["id"] == self.student.currentData()), None)
        structures = [s for s in self.store.structures.values() if student and s["programme"] == student["programme"]
                      and s["academic_year"] == self.year.currentText()]
        semesters = sorted({s["semester"] for s in structures}) or ["Semester 1"]
        chosen = self.semester.currentText(); self.semester.blockSignals(True); self.semester.clear(); self.semester.addItems(semesters)
        if chosen in semesters: self.semester.setCurrentText(chosen)
        self.semester.blockSignals(False)
        categories = sorted({name for s in structures if s["semester"] == self.semester.currentText() for name in s["categories"]})
        self.category.addItems(categories)

    def values(self):
        student = self.store.students[self.student.currentIndex()]
        return {"student_id": student["id"] if student else "", "student_name": student["name"] if student else "",
                "programme": student["programme"] if student else "",
                "payment_date": self.date.date().toString("yyyy-MM-dd"), "amount": self.amount.value(),
                "method": self.method.currentText(), "reference": self.reference.text().strip(),
                "academic_year": self.year.currentText(), "semester": self.semester.currentText(),
                "category": self.category.currentText(), "notes": self.notes.toPlainText().strip(),
                "recorded_by": "Preview Finance Staff"}


class FinanceWindow(QDialog):
    def __init__(self, parent, portal):
        super().__init__(parent); self.portal = portal; self.preview = bool(portal.preview)
        self.user = dict(portal.user); self.roles = set(self.user.get("roles", []))
        self.student_role = "Student" in self.roles
        self.finance_access = "Administrator" in self.roles or (
            self.user.get("staff", False) and bool(self.roles.intersection({"Finance", "Finance Staff"}))
        )
        self.can_manage = self.preview and self.finance_access
        self.store = None
        if self.preview:
            self.store = getattr(portal, "preview_finance", None)
            if self.store is None:
                self.store = PreviewFinanceStore(portal); portal.preview_finance = self.store
        self.setWindowTitle("School Fees and Finance")
        self.resize(1120, 790)
        root = QVBoxLayout(self); top = QHBoxLayout()
        title = QLabel("School Fees and Finance"); title.setObjectName("pageHeading"); top.addWidget(title); top.addStretch()
        self.mode = QLabel("PREVIEW MODE · fictional finance records · session-only" if self.preview else "FINANCE API UNAVAILABLE · integration pending")
        self.mode.setObjectName("panelDescription"); top.addWidget(self.mode); root.addLayout(top)
        self.message = QLabel(self._access_message()); self.message.setWordWrap(True); self.message.setObjectName("panelDescription"); root.addWidget(self.message)
        self.tabs = QTabWidget(); root.addWidget(self.tabs)
        self._build_dashboard(); self._build_structures(); self._build_accounts(); self._build_history(); self._build_reports()
        close = QPushButton("Close"); close.clicked.connect(self.accept); root.addWidget(close, alignment=Qt.AlignmentFlag.AlignRight)
        self._apply_permissions(); self.refresh_all()

    def _access_message(self):
        if not self.preview: return "The current API has no confirmed fee or payment operations. No live balances or transactions are shown."
        if self.student_role: return "Student finance view · only the signed-in student's matching preview account is shown."
        if self.finance_access: return "Fictional examples only · preview changes stay in this application session and are not real university transactions."
        return "Your current role has no finance access. Financial records are restricted to students for their own account and authorised finance staff."

    def _build_dashboard(self):
        page = QWidget(); layout = QVBoxLayout(page)
        grid = QGridLayout(); self.metrics = {}
        labels = (("expected", "Total expected fees"), ("paid", "Payments recorded"), ("balance", "Outstanding balances"),
                  ("owing", "Students with balances"), ("fully", "Fully paid"), ("partial", "Partially paid"), ("unpaid", "Unpaid"))
        for i, (key, label) in enumerate(labels):
            box = QVBoxLayout(); value = QLabel("Unavailable"); value.setObjectName("welcomeHeading")
            caption = QLabel(label); caption.setObjectName("cardTitle"); box.addWidget(value); box.addWidget(caption)
            grid.addLayout(box, i // 4, i % 4); self.metrics[key] = value
        layout.addLayout(grid)
        charts = QGridLayout(); self.chart_labels = {}
        for i, (key, caption) in enumerate((("trend", "Payments received over time"), ("paid_due", "Paid versus outstanding"), ("programme", "Payments by programme"))):
            frame = QVBoxLayout(); title = QLabel(caption); title.setObjectName("cardTitle"); frame.addWidget(title)
            body = FinanceBarChart(); frame.addWidget(body); self.chart_labels[key] = body
            charts.addLayout(frame, 0, i)
        layout.addLayout(charts)
        layout.addWidget(QLabel("Recent payment records"))
        self.recent_table = self._table(["Date", "Student", "Student ID", "Amount", "Method", "Reference", "Status"])
        layout.addWidget(self.recent_table)
        self.tabs.addTab(page, "Finance dashboard")

    def _build_structures(self):
        page = QWidget(); layout = QVBoxLayout(page)
        bar = QHBoxLayout(); add = QPushButton("Create fee structure"); edit = QPushButton("Edit selected structure")
        add.clicked.connect(self.create_structure); edit.clicked.connect(self.edit_structure)
        bar.addWidget(add); bar.addWidget(edit); bar.addStretch(); layout.addLayout(bar)
        self.structure_table = self._table(["Programme", "Academic year", "Semester", "Categories", "Expected total"])
        layout.addWidget(self.structure_table); self.structure_add, self.structure_edit = add, edit
        self.tabs.addTab(page, "Fee structures")

    def _build_accounts(self):
        page = QWidget(); layout = QVBoxLayout(page); filters = QHBoxLayout()
        self.account_search = QLineEdit(); self.account_search.setPlaceholderText("Search student ID or name")
        self.programme_filter = QComboBox(); self.programme_filter.addItem("All programmes", "")
        self.status_filter = QComboBox(); self.status_filter.addItems(["All statuses", UNPAID, PARTIAL, PAID])
        for widget in (self.account_search, self.programme_filter, self.status_filter): filters.addWidget(widget)
        layout.addLayout(filters)
        self.account_table = self._table(["Student ID", "Student name", "Programme", "Year / semester", "Fee categories", "Expected", "Paid", "Balance", "Status"])
        layout.addWidget(self.account_table)
        buttons = QHBoxLayout(); statement = QPushButton("Print fee statement"); statement.clicked.connect(self.export_statement)
        record = QPushButton("Record payment"); record.clicked.connect(self.record_payment)
        buttons.addWidget(statement); buttons.addWidget(record); buttons.addStretch(); layout.addLayout(buttons)
        self.statement_button, self.record_button = statement, record
        self.account_search.textChanged.connect(self.refresh_accounts); self.programme_filter.currentIndexChanged.connect(self.refresh_accounts); self.status_filter.currentIndexChanged.connect(self.refresh_accounts)
        self.tabs.addTab(page, "Student fee accounts")

    def _build_history(self):
        page = QWidget(); layout = QVBoxLayout(page); filters = QHBoxLayout()
        self.payment_search = QLineEdit(); self.payment_search.setPlaceholderText("Search student, ID, reference")
        self.payment_programme = QComboBox(); self.payment_programme.addItem("All programmes", "")
        self.payment_method = QComboBox(); self.payment_method.addItems(["All methods", *PAYMENT_METHODS])
        self.payment_status = QComboBox(); self.payment_status.addItems(["All statuses", "Recorded", "Reversed"])
        self.from_date = QDateEdit(QDate(2000, 1, 1)); self.from_date.setCalendarPopup(True); self.from_date.setDisplayFormat("yyyy-MM-dd")
        self.to_date = QDateEdit(QDate.currentDate()); self.to_date.setCalendarPopup(True); self.to_date.setDisplayFormat("yyyy-MM-dd")
        for widget in (self.payment_search, self.payment_programme, self.payment_method, self.payment_status, self.from_date, self.to_date): filters.addWidget(widget)
        layout.addLayout(filters)
        self.history_table = self._table(["Reference", "Date", "Student", "Student ID", "Amount", "Method", "Category", "Recorded by", "Status"])
        layout.addWidget(self.history_table)
        actions = QHBoxLayout(); receipt = QPushButton("Print selected receipt"); reverse = QPushButton("Correct / reverse preview payment")
        receipt.clicked.connect(self.export_receipt); reverse.clicked.connect(self.reverse_payment)
        actions.addWidget(receipt); actions.addWidget(reverse); actions.addStretch(); layout.addLayout(actions)
        self.receipt_button, self.reverse_button = receipt, reverse
        for widget in (self.payment_search,): widget.textChanged.connect(self.refresh_history)
        for widget in (self.payment_programme, self.payment_method, self.payment_status): widget.currentIndexChanged.connect(self.refresh_history)
        self.from_date.dateChanged.connect(self.refresh_history); self.to_date.dateChanged.connect(self.refresh_history)
        self.history_table.cellDoubleClicked.connect(lambda *_: self.show_payment_details())
        self.tabs.addTab(page, "Payment history")

    def _build_reports(self):
        page = QWidget(); layout = QVBoxLayout(page)
        self.report_type = QComboBox(); self.report_type.addItems(["Fee collection summary", "Outstanding balances", "Programme fee summary", "Payment method summary", "Date-range payment report"])
        self.report_from = QDateEdit(QDate.currentDate().addMonths(-3)); self.report_from.setCalendarPopup(True); self.report_from.setDisplayFormat("yyyy-MM-dd")
        self.report_to = QDateEdit(QDate.currentDate()); self.report_to.setCalendarPopup(True); self.report_to.setDisplayFormat("yyyy-MM-dd")
        controls = QHBoxLayout(); refresh = QPushButton("Generate report"); export = QPushButton("Export report PDF")
        controls.addWidget(self.report_type); controls.addWidget(self.report_from); controls.addWidget(self.report_to); controls.addWidget(refresh); controls.addWidget(export); layout.addLayout(controls)
        self.report_table = self._table(["Summary", "Value"]); layout.addWidget(self.report_table)
        refresh.clicked.connect(self.refresh_report); export.clicked.connect(self.export_report)
        self.report_type.currentIndexChanged.connect(self.refresh_report); self.report_from.dateChanged.connect(self.refresh_report); self.report_to.dateChanged.connect(self.refresh_report)
        self.tabs.addTab(page, "Finance reports")

    @staticmethod
    def _table(headers):
        table = QTableWidget(0, len(headers)); table.setHorizontalHeaderLabels(headers)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.setAlternatingRowColors(True); table.horizontalHeader().setStretchLastSection(True)
        return table

    def _apply_permissions(self):
        staff_allowed = self.finance_access
        student_allowed = self.student_role
        self.structure_add.setEnabled(self.can_manage); self.structure_edit.setEnabled(self.can_manage)
        self.record_button.setEnabled(self.can_manage); self.reverse_button.setEnabled(self.can_manage)
        self.receipt_button.setEnabled(self.preview and (staff_allowed or student_allowed))
        self.statement_button.setEnabled(self.preview and (staff_allowed or student_allowed))
        self.programme_filter.setEnabled(staff_allowed); self.payment_programme.setEnabled(staff_allowed)
        self.tabs.setTabVisible(1, staff_allowed)
        self.tabs.setTabVisible(4, staff_allowed)
        if not (staff_allowed or student_allowed):
            for index in range(self.tabs.count()): self.tabs.setTabVisible(index, False)
        if not self.preview:
            for widget in (self.structure_add, self.structure_edit, self.record_button, self.reverse_button,
                           self.receipt_button, self.statement_button): widget.setEnabled(False)

    def _visible_students(self):
        if not self.store: return []
        if self.student_role:
            student_id = self.user.get("student_number") or self.user.get("student_id")
            return [s for s in self.store.students if student_id and s["id"] == student_id]
        if self.finance_access: return list(self.store.students)
        return []

    def _visible_payments(self):
        if not self.store: return []
        allowed = {s["id"] for s in self._visible_students()}
        return [p for p in self.store.payments.values() if p["student_id"] in allowed]

    def refresh_all(self):
        if not self.store:
            return
        self._refresh_programme_filters()
        self.refresh_dashboard(); self.refresh_structures(); self.refresh_accounts(); self.refresh_history(); self.refresh_report()

    def _refresh_programme_filters(self):
        programmes = sorted({s["programme"] for s in self.store.students})
        for combo in (self.programme_filter, self.payment_programme):
            selected = combo.currentData(); combo.blockSignals(True); combo.clear(); combo.addItem("All programmes", "")
            for programme in programmes: combo.addItem(programme, programme)
            index = combo.findData(selected)
            if index >= 0: combo.setCurrentIndex(index)
            combo.blockSignals(False)

    def refresh_dashboard(self):
        if not self.store: return
        students = self._visible_students()
        if self.student_role and not students:
            for value in self.metrics.values(): value.setText("No matching preview account")
            for chart in self.chart_labels.values(): chart.set_data([], "No matching preview account.")
            self._fill_table(self.recent_table, [], [])
            return
        accounts = [self.store.overall_account(s) for s in students]
        payments = self._visible_payments()
        sums = {"expected": sum(a["expected"] for a in accounts), "paid": sum(p["amount"] for p in payments if p["status"] == "Recorded"),
                "balance": sum(a["balance"] for a in accounts), "owing": sum(a["balance"] > 0 for a in accounts),
                "fully": sum(a["status"] == PAID for a in accounts), "partial": sum(a["status"] == PARTIAL for a in accounts),
                "unpaid": sum(a["status"] == UNPAID for a in accounts)}
        for key in ("expected", "paid", "balance"): self.metrics[key].setText(money(sums[key]))
        for key in ("owing", "fully", "partial", "unpaid"): self.metrics[key].setText(str(sums[key]))
        if self.student_role:
            month_sums = {}
            for p in payments:
                if p["status"] == "Recorded":
                    month = p["payment_date"][:7]; month_sums[month] = month_sums.get(month, 0) + p["amount"]
            self.chart_labels["trend"].set_data(sorted(month_sums.items())[-6:], "No payments in this account.")
            self.chart_labels["paid_due"].set_data([("Paid", sums["paid"]), ("Balance", sums["balance"])])
            self.chart_labels["programme"].set_data([], "Programme-wide data is restricted to finance staff.")
        else:
            month_sums = {}
            for p in payments:
                if p["status"] == "Recorded":
                    month = p["payment_date"][:7]; month_sums[month] = month_sums.get(month, 0) + p["amount"]
            self.chart_labels["trend"].set_data(sorted(month_sums.items())[-6:], "No recorded preview payments.")
            self.chart_labels["paid_due"].set_data([("Paid", sums["paid"]), ("Due", sums["balance"])])
            by_programme = {}
            for p in payments:
                if p["status"] == "Recorded": by_programme[p["programme"]] = by_programme.get(p["programme"], 0) + p["amount"]
            self.chart_labels["programme"].set_data(sorted(by_programme.items()), "No programme balances.")
        recent = sorted(payments, key=lambda p: (p["payment_date"], p["id"]), reverse=True)[:8]
        self._fill_table(self.recent_table, [[p["payment_date"], p["student_name"], p["student_id"], money(p["amount"]), p["method"], p["reference"], p["status"]] for p in recent], recent)

    def refresh_structures(self):
        if not self.store: return
        rows = [[s["programme"], s["academic_year"], s["semester"], ", ".join(s["categories"]), money(sum(s["categories"].values()))]
                for s in self.store.structures.values()]
        self._fill_table(self.structure_table, rows, list(self.store.structures.values()))

    def _filtered_accounts(self):
        query = self.account_search.text().strip().casefold()
        programme = self.programme_filter.currentData() or ""
        status = self.status_filter.currentText()
        return [a for a in (account for student in self._visible_students() for account in self.store.accounts(student))
                if (not query or query in a["id"].casefold() or query in a["name"].casefold())
                and (not programme or a["programme"] == programme) and (status == "All statuses" or a["status"] == status)]

    def refresh_accounts(self, *_):
        if not self.store: return
        rows = self._filtered_accounts()
        self._fill_table(self.account_table, [[a["id"], a["name"], a["programme"], f"{a['academic_year']} / {a['semester']}",
                                               "; ".join(f"{category}: {money(amount)}" for category, amount in a["categories"].items()) or "Unavailable",
                                               money(a["expected"]), money(a["paid"]), money(a["balance"]), a["status"]] for a in rows], rows)

    def _filtered_payments(self):
        query = self.payment_search.text().strip().casefold(); programme = self.payment_programme.currentData() or ""
        method = self.payment_method.currentText(); status = self.payment_status.currentText()
        start, end = self.from_date.date().toString("yyyy-MM-dd"), self.to_date.date().toString("yyyy-MM-dd")
        return [p for p in self._visible_payments() if (not query or any(query in str(p.get(k, "")).casefold() for k in ("student_name", "student_id", "reference")))
                and (not programme or p["programme"] == programme) and (method == "All methods" or p["method"] == method)
                and (status == "All statuses" or p["status"] == status) and start <= p["payment_date"] <= end]

    def refresh_history(self, *_):
        if not self.store: return
        rows = sorted(self._filtered_payments(), key=lambda p: (p["payment_date"], p["id"]), reverse=True)
        self._fill_table(self.history_table, [[p["reference"], p["payment_date"], p["student_name"], p["student_id"], money(p["amount"]), p["method"], p["category"], p["recorded_by"], p["status"]] for p in rows], rows)

    @staticmethod
    def _fill_table(table, data, records):
        table.setRowCount(len(data))
        for i, values in enumerate(data):
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value)); item.setData(Qt.ItemDataRole.UserRole, records[i]); table.setItem(i, column, item)
        table.resizeColumnsToContents()

    def create_structure(self): self._structure_dialog()

    def edit_structure(self):
        row = self.structure_table.currentRow()
        if row < 0: QMessageBox.information(self, "Select a fee structure", "Select a preview fee structure first."); return
        current = self.structure_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        self._structure_dialog(current)

    def _structure_dialog(self, current=None):
        dialog = FeeStructureDialog(self, [s["programme"] for s in self.store.students], current)
        if not dialog.exec(): return
        try: values = dialog.values()
        except ValueError as error: QMessageBox.warning(self, "Fee structure validation", str(error)); return
        try: self.store.add_structure(values, current["id"] if current else None)
        except ValueError as error: QMessageBox.warning(self, "Fee structure validation", str(error)); return
        self.refresh_all()

    def record_payment(self):
        if not self.can_manage: return
        dialog = PaymentDialog(self, self.store)
        if not dialog.exec(): return
        values = dialog.values()
        if not values["student_id"] or not values["category"]:
            QMessageBox.warning(self, "Payment validation", "Choose an available student and fee category."); return
        if not values["reference"]:
            QMessageBox.warning(self, "Payment validation", "Enter a transaction or reference number."); return
        if not math.isfinite(values["amount"]) or values["amount"] <= 0:
            QMessageBox.warning(self, "Payment validation", "The payment amount must be greater than zero."); return
        confirmation = (f"Record this fictional preview payment?\n\nStudent: {values['student_name']} ({values['student_id']})\n"
                        f"Amount: {money(values['amount'])}\nMethod: {values['method']}\nReference: {values['reference']}\n\n"
                        "This will not process money or update the university database.")
        if QMessageBox.question(self, "Confirm preview payment", confirmation) != QMessageBox.StandardButton.Yes: return
        try: self.store.record_payment(values)
        except ValueError as error: QMessageBox.warning(self, "Payment not recorded", str(error)); return
        self.refresh_all()
        QMessageBox.information(self, "Preview payment recorded", "The fictional transaction was added to this local preview session only.")

    def _selected_record(self, table):
        row = table.currentRow()
        return table.item(row, 0).data(Qt.ItemDataRole.UserRole) if row >= 0 and table.item(row, 0) else None

    def show_payment_details(self):
        payment = self._selected_record(self.history_table)
        if not payment: return
        QMessageBox.information(self, "Payment details", self._receipt_text(payment))

    def _receipt_text(self, payment):
        account = next((self.store.account(s, payment["academic_year"], payment["semester"])
                        for s in self.store.students if s["id"] == payment["student_id"]), None)
        balance_line = f"Remaining balance: {money(account['balance'])}\n" if account else ""
        return (f"UNOFFICIAL — PREVIEW DOCUMENT\nUSLP · Learning Portal\n\nReceipt reference: {payment['reference']}\n"
                f"Student: {payment['student_name']}\nStudent ID: {payment['student_id']}\nProgramme: {payment['programme']}\n"
                f"Amount: {money(payment['amount'])}\nMethod: {payment['method']}\nDate: {payment['payment_date']}\n"
                f"Fee category: {payment['category']}\nRecorded by: {payment['recorded_by']}\nStatus: {payment['status']}\n{balance_line}\n"
                "This preview receipt is not proof of a real payment.")

    def _export_pdf(self, filename, title, body_html):
        from PyQt6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getSaveFileName(self, title, filename, "PDF files (*.pdf)")
        if not path: return
        printer = QPrinter(QPrinter.PrinterMode.HighResolution); printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat); printer.setOutputFileName(path)
        doc = QTextDocument(); doc.setHtml(body_html); doc.print(printer)
        QMessageBox.information(self, title, f"Unofficial preview PDF created:\n{path}")

    def export_receipt(self):
        payment = self._selected_record(self.history_table)
        if not payment:
            QMessageBox.information(self, "Select a payment", "Select a payment record first."); return
        if payment["status"] != "Recorded":
            QMessageBox.information(self, "Receipt unavailable", "A reversed payment cannot receive a receipt."); return
        fields = [("Receipt reference", payment["reference"]), ("Student", f"{payment['student_name']} ({payment['student_id']})"),
                  ("Programme", payment["programme"]), ("Amount", money(payment["amount"])), ("Payment method", payment["method"]),
                  ("Payment date", payment["payment_date"]), ("Fee category", payment["category"]), ("Recorded by", payment["recorded_by"])]
        account = next((self.store.account(s, payment["academic_year"], payment["semester"])
                        for s in self.store.students if s["id"] == payment["student_id"]), None)
        if account is not None:
            fields.append(("Remaining balance", money(account["balance"])))
        self._export_pdf("uslp-preview-receipt.pdf", "Export preview receipt", self._document_html("Payment receipt", fields))

    def export_statement(self):
        account = self._selected_record(self.account_table)
        if not account:
            QMessageBox.information(self, "Select an account", "Select a student fee account first."); return
        payments = [p for p in self._visible_payments() if p["student_id"] == account["id"] and p["status"] == "Recorded"
                    and p["academic_year"] == account["academic_year"] and p["semester"] == account["semester"]]
        fields = [("Student", f"{account['name']} ({account['id']})"), ("Programme", account["programme"]),
                  ("Academic year", account["academic_year"]), ("Semester", account["semester"]),
                  ("Fee breakdown", "; ".join(f"{name}: {money(amount)}" for name, amount in account["categories"].items()) or "Unavailable"),
                  ("Expected fees", money(account["expected"])), ("Payments recorded", money(account["paid"])),
                  ("Outstanding balance", money(account["balance"])), ("Payment status", account["status"]),
                  ("Statement issue date", date.today().isoformat())]
        rows = "".join(f"<tr><td>{escape(p['payment_date'])}</td><td>{escape(p['reference'])}</td><td>{money(p['amount'])}</td><td>{escape(p['category'])}</td></tr>" for p in payments)
        extra = f"<h2>Payments</h2><table>{rows}</table>" if rows else "<p>No preview payments recorded.</p>"
        self._export_pdf("uslp-preview-fee-statement.pdf", "Export preview fee statement", self._document_html("Fee statement", fields, extra))

    @staticmethod
    def _document_html(title, fields, extra=""):
        lines = "".join(f"<tr><th>{escape(str(label))}</th><td>{escape(str(value))}</td></tr>" for label, value in fields)
        return ("<html><body><div>[University logo placeholder]</div><h1>USLP · Learning Portal</h1>"
                "<p><b>UNOFFICIAL — PREVIEW DOCUMENT</b></p>"
                f"<h2>{escape(title)}</h2><table border='1' cellspacing='0' cellpadding='7'>{lines}</table>{extra}"
                "<p>This document is fictional preview output and is not proof of a real payment.</p></body></html>")

    def reverse_payment(self):
        if not self.can_manage: return
        payment = self._selected_record(self.history_table)
        if not payment:
            QMessageBox.information(self, "Select a payment", "Select a payment record first."); return
        if payment["status"] != "Recorded":
            QMessageBox.information(self, "Already corrected", "Only a recorded payment can be reversed."); return
        reason, accepted = __import__("PyQt6.QtWidgets", fromlist=["QInputDialog"]).QInputDialog.getText(self, "Correct payment", "Correction reason")
        if not accepted: return
        try: self.store.reverse_payment(payment["id"], reason)
        except ValueError as error: QMessageBox.warning(self, "Correction not recorded", str(error)); return
        self.refresh_all()

    def refresh_report(self, *_):
        if not self.store: return
        payments = self._visible_payments()
        accounts = [account for student in self._visible_students() for account in self.store.accounts(student)]
        start, end = self.report_from.date().toString("yyyy-MM-dd"), self.report_to.date().toString("yyyy-MM-dd")
        payments = [p for p in payments if p["status"] == "Recorded" and start <= p["payment_date"] <= end]
        kind = self.report_type.currentText()
        if kind == "Fee collection summary":
            values = [("Payments recorded in date range", money(sum(p["amount"] for p in payments))), ("Transactions", str(len(payments)))]
        elif kind == "Outstanding balances":
            values = [(f"{a['id']} · {a['name']} · {a['academic_year']} / {a['semester']}", money(a["balance"]))
                      for a in accounts if a["balance"] > 0]
        elif kind == "Programme fee summary":
            programmes = {}
            for a in accounts:
                summary = programmes.setdefault(a["programme"], [0.0, 0.0])
                summary[0] += a["expected"]; summary[1] += a["paid"]
            values = [(name, f"Expected {money(parts[0])} · Paid {money(parts[1])}") for name, parts in sorted(programmes.items())]
        elif kind == "Payment method summary":
            methods = {}
            for p in payments: methods[p["method"]] = methods.get(p["method"], 0) + p["amount"]
            values = [(method, money(amount)) for method, amount in sorted(methods.items())]
        else:
            values = [(f"{p['payment_date']} · {p['reference']} · {p['student_name']}", money(p["amount"])) for p in payments]
        self._fill_table(self.report_table, values, values)

    def export_report(self):
        rows = [(self.report_table.item(i, 0).text(), self.report_table.item(i, 1).text()) for i in range(self.report_table.rowCount())]
        fields = [(label, value) for label, value in rows]
        self._export_pdf("uslp-preview-finance-report.pdf", "Export preview finance report",
                         self._document_html(self.report_type.currentText(), fields))

