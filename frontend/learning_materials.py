"""Learning materials interface; preview records stay local and in memory."""
from datetime import date, datetime
from pathlib import Path
import shutil
import tempfile
import weakref

from PyQt6.QtCore import QDate, Qt, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QComboBox, QDateEdit, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
    QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
    QStackedWidget, QTabWidget, QTableWidget, QTableWidgetItem, QTextEdit,
    QVBoxLayout, QWidget,
)


CATEGORIES = ("Lecture Notes", "Reading Materials", "Presentation Slides", "Course Materials")


def _write_preview_pdf(path, heading, body):
    """Write a tiny one-page fictional PDF for exercising preview/download UI."""
    safe = lambda text: str(text).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 20 Tf 72 740 Td ({safe(heading)}) Tj /F1 12 Tf 0 -32 Td ({safe(body)}) Tj ET".encode("ascii", "replace")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    content = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, obj in enumerate(objects, 1):
        offsets.append(len(content))
        content.extend(f"{index} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref = len(content)
    content.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        content.extend(f"{offset:010d} 00000 n \n".encode())
    content.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    Path(path).write_bytes(content)


class PreviewMaterialStore:
    """Process-local fictional materials and temporary attachments."""
    def __init__(self, portal):
        self.temp = tempfile.TemporaryDirectory(prefix="uslp-material-preview-")
        # Clean temporary attachments when the preview portal/session ends.
        weakref.finalize(portal, self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.rows = {}
        self.next_id = 1
        courses = list(portal.courses.values())
        course = courses[0] if courses else None
        course_id = course.id if course else None
        code = course.code if course else "DEMO101"
        title = course.title if course else "Sample Course"
        terms = portal.lookups.get("semesters", [])
        semester = terms[0].get("name", "Practice Semester") if terms else "Practice Semester"
        pdf = self.root / "week-one-notes.pdf"
        _write_preview_pdf(pdf, "USLP PREVIEW NOTES", "Fictional learning material for interface testing.")
        self.add(dict(title="Week One Lecture Notes", description="Introduction and course overview. Fictional preview resource.",
                      category="Lecture Notes", course_id=course_id, course_code=code, course_title=title,
                      semester=semester, academic_year="Preview Academic Year", lecturer="Sample Lecturer",
                      published_on=date.today().isoformat(), attachment=str(pdf)))
        txt = self.root / "recommended-reading.txt"
        txt.write_text("USLP PREVIEW RESOURCE\nFictional reading-list sample for interface testing.\n", encoding="utf-8")
        self.add(dict(title="Recommended Reading List", description="A fictional reading list used only in preview mode.",
                      category="Reading Materials", course_id=course_id, course_code=code, course_title=title,
                      semester=semester, academic_year="Preview Academic Year", lecturer="Sample Lecturer",
                      published_on=date.today().isoformat(), attachment=str(txt)))

    def add(self, row):
        row = dict(row)
        row["id"] = self.next_id
        self.next_id += 1
        row["archived"] = False
        row["accessed_at"] = None
        row["uploaded_on"] = datetime.now().isoformat(timespec="seconds")
        self.rows[row["id"]] = row
        return row

    def copy_attachment(self, source):
        source = Path(source)
        target = self.root / f"attachment-{self.next_id}{source.suffix.lower()}"
        shutil.copyfile(source, target)
        return str(target)


class MaterialFormDialog(QDialog):
    def __init__(self, parent, courses, semesters, current=None):
        super().__init__(parent)
        self.setWindowTitle("Edit preview material" if current else "Add preview material")
        self.current = current
        self.file_path = (current or {}).get("attachment", "")
        form = QFormLayout(self)
        self.title = QLineEdit((current or {}).get("title", ""))
        self.title.setMaxLength(180)
        self.description = QTextEdit((current or {}).get("description", ""))
        self.description.setMaximumHeight(90)
        self.category = QComboBox(); self.category.addItems(CATEGORIES)
        if current: self.category.setCurrentText(current["category"])
        self.course = QComboBox()
        for course in courses:
            self.course.addItem(f"{course.code} · {course.title}", course.id)
        if current: self.course.setCurrentIndex(max(0, self.course.findData(current.get("course_id"))))
        self.semester = QComboBox()
        for term in semesters: self.semester.addItem(term.get("name", "Semester"), term.get("name"))
        if not semesters: self.semester.addItem("Preview Semester", "Preview Semester")
        if current: self.semester.setCurrentIndex(max(0, self.semester.findData(current.get("semester"))))
        self.published = QDateEdit(); self.published.setCalendarPopup(True)
        self.published.setDisplayFormat("yyyy-MM-dd")
        self.published.setDate(QDate.fromString(
            (current or {}).get("published_on", date.today().isoformat()), "yyyy-MM-dd"))
        self.attachment = QLabel(Path(self.file_path).name if self.file_path else "No attachment selected")
        self.attachment.setWordWrap(True)
        browse = QPushButton("Choose file…"); browse.clicked.connect(self.choose_file)
        file_row = QHBoxLayout(); file_row.addWidget(self.attachment, 1); file_row.addWidget(browse)
        form.addRow("Material title", self.title)
        form.addRow("Description", self.description)
        form.addRow("Category", self.category)
        form.addRow("Course", self.course)
        form.addRow("Academic semester", self.semester)
        form.addRow("Publication date", self.published)
        form.addRow("Attachment", file_row)
        note = QLabel("Preview only · saved in this window’s temporary local workspace. Nothing is uploaded to USLP.")
        note.setWordWrap(True); note.setObjectName("panelDescription")
        form.addRow(note)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept); buttons.rejected.connect(self.reject); form.addRow(buttons)

    def choose_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choose learning material", "",
                                               "Documents (*.pdf *.doc *.docx *.ppt *.pptx *.txt);;All files (*)")
        if not path: return
        try:
            file_path = Path(path)
            if file_path.stat().st_size == 0:
                raise ValueError("Choose a file that is not empty.")
            if file_path.suffix.lower() not in {".pdf", ".doc", ".docx", ".ppt", ".pptx", ".txt"}:
                raise ValueError("Choose a PDF, Word, PowerPoint or text document.")
        except (OSError, ValueError) as error:
            QMessageBox.warning(self, "Attachment", str(error))
            return
        self.file_path = path
        self.attachment.setText(f"{file_path.name} · {file_path.suffix[1:].upper()} · {file_path.stat().st_size:,} bytes")

    def values(self):
        if not self.title.text().strip():
            QMessageBox.warning(self, "Material details", "Enter a material title.")
            return None
        if self.course.currentData() is None:
            QMessageBox.warning(self, "Material details", "Select a course.")
            return None
        if not self.file_path:
            QMessageBox.warning(self, "Material details", "Choose an attachment.")
            return None
        course = next((c for c in self.parent().portal.courses.values() if c.id == self.course.currentData()), None)
        if course is None:
            return None
        semester = self.semester.currentData()
        return dict(title=self.title.text().strip(), description=self.description.toPlainText().strip(),
                    category=self.category.currentText(), course_id=course.id, course_code=course.code,
                    course_title=course.title, semester=semester, academic_year="Preview Academic Year",
                    lecturer="Sample Lecturer", published_on=self.published.date().toString("yyyy-MM-dd"),
                    attachment=self.file_path)


class LearningMaterialsWindow(QDialog):
    """Materials browser with preview-only editing until a storage API exists."""
    def __init__(self, parent, portal):
        super().__init__(parent)
        self.portal = portal
        self.preview = bool(portal.preview)
        self.setWindowTitle("Learning Materials and Course Notes")
        self.resize(1080, 720)
        self.store = None
        if self.preview:
            self.store = getattr(portal, "learning_material_store", None)
            if self.store is None:
                self.store = PreviewMaterialStore(portal)
                portal.learning_material_store = self.store
        self.role = self._default_role()
        root = QVBoxLayout(self)
        header = QHBoxLayout()
        title = QLabel("Learning Materials")
        title.setObjectName("welcomeHeading")
        header.addWidget(title)
        header.addStretch()
        self.mode = QLabel("PREVIEW MODE · fictional records · local only" if self.preview else "LIVE MODE · materials service unavailable")
        self.mode.setObjectName("noticeSummary")
        header.addWidget(self.mode)
        root.addLayout(header)
        self.role_picker = QComboBox()
        self.role_picker.addItem("Lecturer view", "lecturer")
        self.role_picker.addItem("Student view", "student")
        self.role_picker.setCurrentIndex(0 if self.role == "lecturer" else 1)
        self.role_picker.setEnabled(self.preview)
        self.role_picker.currentIndexChanged.connect(self.role_changed)
        root.addWidget(self.role_picker, alignment=Qt.AlignmentFlag.AlignRight)
        if not self.preview:
            notice = QLabel("The current API contract has no learning-materials or private file-storage operations. No live resources are shown and no upload, download or save is attempted.")
            notice.setWordWrap(True); notice.setObjectName("panelDescription")
            root.addWidget(notice)
        self.search = QLineEdit(); self.search.setPlaceholderText("Search title, course or description")
        self.search.setClearButtonEnabled(True); self.search.textChanged.connect(self.refresh_tables)
        filters = QHBoxLayout(); self.course_filter = QComboBox(); self.semester_filter = QComboBox()
        self.course_filter.currentIndexChanged.connect(self.refresh_tables)
        self.semester_filter.currentIndexChanged.connect(self.refresh_tables)
        self.category_filter = QComboBox(); self.category_filter.addItem("All categories", "all")
        for item in CATEGORIES: self.category_filter.addItem(item, item)
        self.category_filter.currentIndexChanged.connect(self.refresh_tables)
        filters.addWidget(self.search, 2); filters.addWidget(self.course_filter, 1)
        filters.addWidget(self.semester_filter, 1); filters.addWidget(self.category_filter, 1)
        root.addLayout(filters)
        self.tabs = QTabWidget(); root.addWidget(self.tabs, 1)
        self.tables = {}
        self.overview = self._overview_tab()
        self.tabs.addTab(self.overview, "Overview")
        for label, category in (("Resource Library", None), ("Course Materials", "Course Materials"),
                                ("Lecture Notes", "Lecture Notes"), ("Reading Materials", "Reading Materials"),
                                ("Presentation Slides", "Presentation Slides")):
            self.tabs.addTab(self._list_tab(category), label)
        actions = QHBoxLayout()
        self.details_btn = QPushButton("View details"); self.details_btn.clicked.connect(self.view_details)
        self.preview_btn = QPushButton("Preview PDF"); self.preview_btn.clicked.connect(self.preview_pdf)
        self.download_btn = QPushButton("Download"); self.download_btn.clicked.connect(self.download)
        self.add_btn = QPushButton("Add material"); self.add_btn.clicked.connect(self.add_material)
        self.edit_btn = QPushButton("Edit details"); self.edit_btn.clicked.connect(self.edit_material)
        self.archive_btn = QPushButton("Archive"); self.archive_btn.clicked.connect(self.archive_material)
        for button in (self.details_btn, self.preview_btn, self.download_btn, self.add_btn, self.edit_btn, self.archive_btn): actions.addWidget(button)
        root.addLayout(actions)
        if self.preview:
            self.course_filter.addItem("All courses", None)
            for course in portal.courses.values(): self.course_filter.addItem(f"{course.code} · {course.title}", course.id)
            self.semester_filter.addItem("All semesters", None)
            for term in portal.lookups.get("semesters", []): self.semester_filter.addItem(term.get("name", "Semester"), term.get("name"))
        else:
            for control in (self.course_filter, self.semester_filter, self.category_filter,
                            self.add_btn, self.edit_btn, self.archive_btn, self.download_btn, self.preview_btn):
                control.setEnabled(False)
        self.role_changed()

    def _default_role(self):
        roles = self.portal.user.get("roles", [])
        return "student" if "Student" in roles and "Lecturer" not in roles else "lecturer"

    def _overview_tab(self):
        page = QWidget(); layout = QVBoxLayout(page); grid = QGridLayout()
        self.total_label, self.course_total_label = QLabel("0"), QLabel("0")
        for col, (caption, value) in enumerate((("Available materials", self.total_label), ("Courses with materials", self.course_total_label))):
            card = QFrame(); card.setObjectName("panelCard"); box = QVBoxLayout(card)
            name = QLabel(caption); name.setObjectName("cardTitle"); value.setObjectName("cardValue")
            box.addWidget(name); box.addWidget(value); grid.addWidget(card, 0, col)
        layout.addLayout(grid)
        layout.addWidget(QLabel("Recently added"))
        self.recent_list = QTableWidget(0, 4); self.recent_list.setHorizontalHeaderLabels(["Title", "Course", "Category", "Published"])
        self.recent_list.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers); self.recent_list.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.recent_list, 1)
        self.category_summary = QLabel(); self.category_summary.setWordWrap(True); layout.addWidget(self.category_summary)
        layout.addWidget(QLabel("Recently accessed · this preview session"))
        self.accessed_list = QTableWidget(0, 3)
        self.accessed_list.setHorizontalHeaderLabels(["Title", "Course", "Accessed"])
        self.accessed_list.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.accessed_list.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.accessed_list, 1)
        return page

    def _list_tab(self, category):
        page = QWidget(); layout = QVBoxLayout(page)
        table = QTableWidget(0, 9); table.setHorizontalHeaderLabels(["Title", "Course", "Semester", "Category", "Lecturer", "Published", "File", "Size", "Added"])
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers); table.setAlternatingRowColors(True)
        table.horizontalHeader().setStretchLastSection(True); table.doubleClicked.connect(self.view_details)
        layout.addWidget(table, 1)
        empty = QLabel("No learning resources match these filters."); empty.setObjectName("emptyState"); empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(empty)
        self.tables[category] = (table, empty)
        return page

    def role_changed(self, *_):
        self.role = self.role_picker.currentData() or self.role
        is_lecturer = self.role == "lecturer"
        for button in (self.add_btn, self.edit_btn, self.archive_btn): button.setVisible(is_lecturer)
        self.refresh_tables()

    def visible_materials(self):
        if not self.preview or self.store is None: return []
        rows = [row for row in self.store.rows.values() if not row["archived"]]
        if self.role == "student":
            enrolled = {row.course_code for row in self.portal.enrollments.values()
                        if row.status.casefold() in {"enrolled", "active", "completed"}}
            rows = [row for row in rows if row["course_code"] in enrolled]
        return rows

    def _filtered(self, category):
        query = self.search.text().strip().casefold()
        course = self.course_filter.currentData()
        semester = self.semester_filter.currentData()
        selected_category = self.category_filter.currentData()
        rows = self.visible_materials()
        if category: rows = [row for row in rows if row["category"] == category]
        if selected_category and selected_category != "all": rows = [row for row in rows if row["category"] == selected_category]
        if course is not None: rows = [row for row in rows if row["course_id"] == course]
        if semester is not None: rows = [row for row in rows if row["semester"] == semester]
        if query: rows = [row for row in rows if query in " ".join(str(row.get(key, "")) for key in ("title", "description", "course_code", "course_title", "category")).casefold()]
        return sorted(rows, key=lambda row: (row["uploaded_on"], row["id"]), reverse=True)

    def refresh_tables(self, *_):
        if not hasattr(self, "tables"): return
        for category, (table, empty) in self.tables.items():
            records = self._filtered(category)
            table.setRowCount(len(records))
            for r, material in enumerate(records):
                path = Path(material["attachment"])
                try: size = f"{path.stat().st_size:,} bytes"
                except OSError: size = "Unavailable"
                values = [material["title"], f"{material['course_code']} · {material['course_title']}", material["semester"], material["category"], material["lecturer"], material["published_on"], f"{path.name} · {path.suffix.upper().lstrip('.')}", size, material["uploaded_on"][:10]]
                for c, value in enumerate(values):
                    cell = QTableWidgetItem(str(value)); cell.setData(Qt.ItemDataRole.UserRole, material["id"]); table.setItem(r, c, cell)
            empty.setVisible(not records)
        if not self.preview:
            self.total_label.setText("Unavailable")
            self.course_total_label.setText("Unavailable")
            self.category_summary.setText("Materials data and category counts are unavailable until the materials API is added.")
            return
        records = self._filtered(None)
        self.total_label.setText(str(len(records)))
        self.course_total_label.setText(str(len({row["course_id"] for row in records})))
        recent = self.recent_list; latest = records[:5]; recent.setRowCount(len(latest))
        for r, row in enumerate(latest):
            for c, value in enumerate((row["title"], f"{row['course_code']} · {row['course_title']}", row["category"], row["published_on"])):
                recent.setItem(r, c, QTableWidgetItem(value))
        counts = {category: sum(row["category"] == category for row in records) for category in CATEGORIES}
        self.category_summary.setText("Materials by category: " + " · ".join(f"{key}: {value}" for key, value in counts.items()))
        accessed = sorted((row for row in records if row.get("accessed_at")),
                          key=lambda row: row["accessed_at"], reverse=True)[:5]
        self.accessed_list.setRowCount(len(accessed))
        for r, row in enumerate(accessed):
            for c, value in enumerate((row["title"], f"{row['course_code']} · {row['course_title']}", row["accessed_at"])):
                self.accessed_list.setItem(r, c, QTableWidgetItem(value))
        live = self.preview
        for button in (self.add_btn, self.edit_btn, self.archive_btn): button.setEnabled(live and self.role == "lecturer")
        for button in (self.details_btn, self.download_btn): button.setEnabled(live)
        selected = self.selected_material()
        self.preview_btn.setEnabled(bool(live and selected and Path(selected["attachment"]).suffix.lower() == ".pdf"))

    def selected_material(self):
        index = self.tabs.currentIndex()
        table_pair = self.tables.get(None if index == 1 else {2:"Course Materials",3:"Lecture Notes",4:"Reading Materials",5:"Presentation Slides"}.get(index))
        if table_pair is None: return None
        table = table_pair[0]
        row = table.currentRow()
        if row < 0: return None
        cell = table.item(row, 0)
        ident = cell.data(Qt.ItemDataRole.UserRole) if cell else None
        return self.store.rows.get(ident) if self.store and ident else None

    def add_material(self): self._edit_material(None)

    def edit_material(self):
        current = self.selected_material()
        if current is None: QMessageBox.information(self, "Learning materials", "Select a material first."); return
        self._edit_material(current)

    def _edit_material(self, current):
        form = MaterialFormDialog(self, list(self.portal.courses.values()), self.portal.lookups.get("semesters", []), current)
        if not form.exec(): return
        values = form.values()
        if values is None: return
        if form.file_path != (current or {}).get("attachment"):
            try: values["attachment"] = self.store.copy_attachment(form.file_path)
            except OSError as error: QMessageBox.warning(self, "Attachment", f"Could not copy the preview attachment: {error}"); return
        if current:
            current.update(values)
        else:
            self.store.add(values)
        self.refresh_tables()

    def archive_material(self):
        material = self.selected_material()
        if material is None: QMessageBox.information(self, "Learning materials", "Select a material first."); return
        if QMessageBox.question(self, "Archive material", f"Archive ‘{material['title']}’ in this preview session?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel) == QMessageBox.StandardButton.Yes:
            material["archived"] = True; self.refresh_tables()

    def view_details(self):
        material = self.selected_material()
        if material is None: QMessageBox.information(self, "Material details", "Select a resource first."); return
        path = Path(material["attachment"])
        size = path.stat().st_size if path.exists() else None
        message = (f"{material['title']}\n\n{material['description'] or 'No description'}\n\n"
                   f"{material['course_code']} · {material['course_title']}\n{material['academic_year']} · {material['semester']}\n"
                   f"{material['category']} · Published {material['published_on']}\n"
                   f"{path.name} · {path.suffix.upper().lstrip('.')} · {size if size is not None else 'Unavailable'} bytes\n\n"
                   "Preview resource · not stored on the university server")
        QMessageBox.information(self, "Material details", message)
        material["accessed_at"] = datetime.now().isoformat(timespec="seconds")
        self.refresh_tables()

    def preview_pdf(self):
        material = self.selected_material()
        if material is None or Path(material["attachment"]).suffix.lower() != ".pdf":
            QMessageBox.information(self, "PDF preview", "Select a PDF resource."); return
        path = Path(material["attachment"])
        if not path.is_file(): QMessageBox.warning(self, "PDF preview", "The preview file is no longer available."); return
        material["accessed_at"] = datetime.now().isoformat(timespec="seconds")
        self.refresh_tables()
        QMessageBox.information(self, "PDF preview", "Opening this preview PDF in your device’s default PDF viewer. It is a local fictional preview file.")
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def download(self):
        material = self.selected_material()
        if material is None: QMessageBox.information(self, "Download", "Select a resource first."); return
        source = Path(material["attachment"])
        if not source.is_file(): QMessageBox.warning(self, "Download", "This preview attachment is not available."); return
        destination, _ = QFileDialog.getSaveFileName(self, "Save preview material", source.name, "All files (*)")
        if not destination: return
        try: shutil.copyfile(source, destination)
        except OSError as error: QMessageBox.warning(self, "Download", f"Could not save this local preview file: {error}"); return
        material["accessed_at"] = datetime.now().isoformat(timespec="seconds")
        self.refresh_tables()
        QMessageBox.information(self, "Download", "Local preview file copied. No server download occurred.")
