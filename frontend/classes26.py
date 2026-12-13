"""Class registry via the normal authenticated portal. No database driver."""

from PyQt6.QtCore import QThreadPool, Qt
from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QAbstractItemView,
    QInputDialog,
    QMessageBox,
    QLineEdit,
)
from .academic_progress import AuthorizedReadTask


class Classes(QDialog):
    def __init__(self, parent, portal):
        super().__init__(parent)
        self.portal = portal
        self.busy = False
        self.roster = None
        self.setWindowTitle("Class allocation")
        self.resize(990, 590)
        self.body = QVBoxLayout(self)
        self.title = QLabel("Academic classes")
        self.title.setStyleSheet("font-size:20px;font-weight:600;padding:8px")
        self.body.addWidget(self.title)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Filter these rows by name, ID or programme")
        self.search.textChanged.connect(self.filter)
        self.body.addWidget(self.search)
        self.grid = QTableWidget()
        self.grid.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.grid.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.grid.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.grid.setAlternatingRowColors(True)
        self.grid.horizontalHeader().sectionClicked.connect(
            self.grid.resizeColumnToContents
        )
        self.body.addWidget(self.grid)
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.body.addWidget(self.note)
        self.bar = QHBoxLayout()
        self.body.addLayout(self.bar)
        self.controls = []
        for caption, callback, permission, mode in [
            ("Classes", self.home, None, True),
            ("View students", self.open_members, "class_students", False),
            ("New class", self.create, "create_class", False),
            ("Edit", self.edit, "edit_class", False),
            ("Archive", self.archive, "archive_class", False),
            ("Add student", self.add, "add_class_student", True),
            ("Transfer", self.transfer, "transfer_class_student", True),
            ("Remove", self.remove, "remove_class_student", True),
            ("Refresh", self.refresh, None, None),
            ("Close", self.reject, None, None),
        ]:
            if permission and permission not in portal.actions:
                continue
            b = QPushButton(caption)
            b.clicked.connect(lambda checked=False, fn=callback: self.run(fn))
            self.bar.addWidget(b)
            self.controls.append((b, mode))
        self.home()

    def run(self, fn):
        if self.busy:
            return
        try:
            fn()
        except (ValueError, KeyError) as e:
            self.note.setText(str(e))

    def reject(self):
        if not self.busy:
            super().reject()

    def send(self, op, cb, **data):
        self.busy = True
        self.note.setText("Please wait…")
        for b, _ in self.controls:
            b.setEnabled(False)
        self.next = cb
        self.op = op
        self.args = data
        self.items = []
        self.launch()

    def launch(self):
        self.task = AuthorizedReadTask(self.portal, self.op, self.args.copy())
        self.task.signals.finished.connect(self.done_task)
        QThreadPool.globalInstance().start(self.task)

    def done_task(self, result):
        if isinstance(result, dict) and "items" in result:
            self.items.extend(result["items"])
            if result.get("next_offset") is not None:
                self.args["offset"] = result["next_offset"]
                self.launch()
                return
            result = self.items
        self.busy = False
        for b, _ in self.controls:
            b.setEnabled(True)
        if isinstance(result, Exception):
            self.note.setText(str(result) + "  Refresh before retrying.")
            return
        self.note.setText("")
        self.run(lambda: self.next(result))

    def home(self):
        self.send("list_classes", self.directory)

    def directory(self, items):
        self.groups = items
        self.roster = None
        self.show_rows(
            "Academic classes",
            items,
            [
                "id",
                "name",
                "programme_name",
                "semester_name",
                "academic_year",
                "members",
                "capacity",
                "available",
                "archived",
            ],
        )

    def show_rows(self, title, items, cols):
        self.title.setText(title)
        self.rows = items
        self.grid.clearSelection()
        self.grid.setCurrentCell(-1, -1)
        self.grid.setColumnCount(len(cols))
        self.grid.setHorizontalHeaderLabels([k.replace("_", " ").title() for k in cols])
        self.grid.setRowCount(len(items))
        for i, item in enumerate(items):
            for j, k in enumerate(cols):
                cell = QTableWidgetItem(str(item.get(k, "")))
                cell.setToolTip(cell.text())
                self.grid.setItem(i, j, cell)
        self.grid.resizeColumnsToContents()
        for j in range(len(cols)):
            self.grid.setColumnWidth(j, self.grid.columnWidth(j) + 22)
        self.search.clear()
        self.filter("")
        for b, mode in self.controls:
            b.setVisible(mode is None or mode == (self.roster is not None))
        self.note.setText(f"{len(items)} records. Select a row to work with it.")

    def filter(self, q):
        for i in range(self.grid.rowCount()):
            self.grid.setRowHidden(
                i,
                not any(
                    q.casefold() in self.grid.item(i, j).text().casefold()
                    for j in range(self.grid.columnCount())
                    if self.grid.item(i, j)
                ),
            )

    def selected(self):
        i = self.grid.currentRow()
        if i < 0 or self.grid.isRowHidden(i):
            raise ValueError("Select a visible row first.")
        return self.rows[i]

    def pick(self, title, items):
        if not items:
            raise ValueError(
                "No eligible choices. Refresh or check the selected programme and semester."
            )
        options = [f"{r['name']}  ·  #{r['id']}" for r in items]
        val, ok = QInputDialog.getItem(self, title, title, options, 0, False)
        if not ok:
            raise ValueError("Cancelled.")
        return items[options.index(val)]["id"]

    def ask(self, label, default=""):
        v, ok = QInputDialog.getText(self, "Class allocation", label, text=default)
        if not ok or not v.strip():
            raise ValueError("Cancelled or empty value.")
        return v.strip()

    def save(self, op, **kw):
        self.send(op, lambda r: self.refresh(), **kw)

    def create(self):
        p = self.pick("Programme", self.portal.lookups.get("programmes", []))
        t = self.pick("Semester", self.portal.lookups.get("semesters", []))
        self.meta(None, programme_id=p, term_id=t)

    def meta(self, g, **args):
        name = self.ask("Class name", g["name"] if g else "")
        capacity, ok = QInputDialog.getInt(
            self,
            "Class allocation",
            "Maximum students",
            g["capacity"] if g else 30,
            1,
            10000,
        )
        if ok:
            self.save(
                "edit_class" if g else "create_class",
                name=name,
                capacity=capacity,
                **args,
            )

    def edit(self):
        g = self.selected()
        self.meta(g, class_id=g["id"], version=g["version"])

    def archive(self):
        g = self.selected()
        if (
            QMessageBox.question(self, "Archive", f"Archive empty class {g['name']}?")
            == QMessageBox.StandardButton.Yes
        ):
            self.save("archive_class", id=g["id"], version=g["version"])

    def open_members(self):
        self.load_members(self.selected())

    def load_members(self, g):
        def display(items):
            self.roster = g
            self.show_rows(
                g["name"] + "  ·  " + g["programme_name"],
                items,
                ["official_id", "full_name", "joined_at", "membership_id"],
            )

        self.send("class_students", display, class_id=g["id"])

    def refresh(self):
        if self.roster:
            self.send(
                "get_class_details", self.load_members, class_id=self.roster["id"]
            )
        else:
            self.home()

    def add(self):
        def choose(items):
            i = self.pick(
                "Student",
                [
                    dict(
                        id=r["student_id"],
                        name=f"{r['official_id']}  {r['first_name']} {r['last_name']}",
                    )
                    for r in items
                ],
            )
            self.save(
                "add_class_student",
                student_id=i,
                class_id=self.roster["id"],
                version=self.roster["version"],
            )

        self.send("eligible_class_students", choose, class_id=self.roster["id"])

    def remove(self):
        m = self.selected()
        self.save(
            "remove_class_student",
            membership_id=m["membership_id"],
            version=m["version"],
            reason=self.ask("Reason to end membership for " + m["full_name"]),
        )

    def transfer(self):
        m = self.selected()
        g = self.roster

        def choose(groups):
            dest = self.pick(
                "Destination class",
                [
                    r
                    for r in groups
                    if r["id"] != g["id"]
                    and not r["archived"]
                    and r["available"] > 0
                    and r["semester_id"] == g["semester_id"]
                    and r["programme_id"] == g["programme_id"]
                ],
            )
            self.save(
                "transfer_class_student",
                membership_id=m["membership_id"],
                version=m["version"],
                destination_class_id=dest,
                reason=self.ask("Reason to transfer " + m["full_name"]),
            )

        self.send("list_classes", choose)
