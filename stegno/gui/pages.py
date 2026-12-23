"""All application pages. Every page talks to the backend ONLY through stegno.core.service."""
import os
import time

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication, QFileDialog, QFrame, QGraphicsDropShadowEffect, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
    QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget, QHeaderView, QAbstractItemView,
)

from stegno.core import service
from stegno.gui import settings, theme, visuals
from stegno.gui.workers import run_task
from stegno.utils import history, passwords

IMG_FILTER = "Supported files (*.png *.bmp *.jpg *.jpeg *.wav *.mp3 *.mp4)"
STEGO_FILTER = "Supported files (*.png *.bmp *.wav *.mp3 *.mp4)"
ANALYZE_FILTER = "Supported files (*.png *.bmp *.jpg *.jpeg *.wav *.mp3 *.mp4)"
LOSSLESS_FILTER = STEGO_FILTER
MEDIA_LABEL = {".wav": "WAV audio", ".mp3": "MP3 audio", ".mp4": "MP4 video"}


# ---------- small building blocks ----------
def label(text="", name=None, wrap=True):
    lb = QLabel(text)
    if name:
        lb.setObjectName(name)
    lb.setWordWrap(wrap)
    return lb


def card(layout_cls=QVBoxLayout, margins=18, spacing=10):
    f = QFrame()
    f.setObjectName("card")
    lay = layout_cls(f)
    lay.setContentsMargins(margins, margins, margins, margins)
    lay.setSpacing(spacing)
    shadow = QGraphicsDropShadowEffect(f)
    shadow.setBlurRadius(26)
    shadow.setOffset(0, 5)
    shadow.setColor(QColor(40, 20, 110, 40))
    f.setGraphicsEffect(shadow)
    return f, lay


def step_header(number, text):
    row = QHBoxLayout()
    row.setSpacing(10)
    n = QLabel(str(number))
    n.setObjectName("stepnum")
    n.setAlignment(Qt.AlignCenter)
    row.addWidget(n)
    row.addWidget(label(text, "h2", wrap=False))
    row.addStretch()
    return row


def badge(icon_name, bg, fg, size=46):
    """Rounded square with a coloured icon, used on stat cards."""
    b = QLabel()
    b.setFixedSize(size, size)
    b.setAlignment(Qt.AlignCenter)
    b.setPixmap(visuals.icon_pixmap(icon_name, fg, 48).scaled(26, 26, Qt.KeepAspectRatio, Qt.SmoothTransformation))
    b.setStyleSheet(f"background: {bg}; border-radius: 14px;")
    return b


def button(text, kind="secondary"):
    b = QPushButton(text)
    b.setObjectName(kind)
    b.setCursor(Qt.PointingHandCursor)
    return b


class Preview(QLabel):
    def __init__(self, w=300, h=190):
        super().__init__("No image selected")
        self.setObjectName("preview")
        self.setAlignment(Qt.AlignCenter)
        self.setFixedSize(w, h)

    def show_path(self, path):
        ext = os.path.splitext(path)[1].lower()
        if ext in MEDIA_LABEL:
            size = os.path.getsize(path) / (1024 * 1024)
            self.setPixmap(QPixmap())
            self.setText(f"{MEDIA_LABEL[ext]}\n{os.path.basename(path)}\n{size:.1f} MB")
            return
        pm = QPixmap(path)
        if pm.isNull():
            self.setText("Cannot preview this file")
            return
        self.setPixmap(pm.scaled(self.width() - 4, self.height() - 4, Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def show_pixmap(self, pm):
        self.setPixmap(pm)

    def clear_preview(self):
        self.setPixmap(QPixmap())
        self.setText("No image selected")


class PasswordEdit(QLineEdit):
    """Password box with a show/hide (eye) button inside it."""

    def __init__(self, placeholder):
        super().__init__()
        self.setEchoMode(QLineEdit.Password)
        self.setPlaceholderText(placeholder)
        self._visible = False
        self._action = self.addAction(self._icon(False), QLineEdit.TrailingPosition)
        self._action.setToolTip("Show password")
        self._action.triggered.connect(self.toggle_visibility)

    @staticmethod
    def _icon(visible):
        return QIcon(visuals.icon_pixmap("eyeoff" if visible else "eye", "#6B7280", 48))

    def toggle_visibility(self):
        self._visible = not self._visible
        self.setEchoMode(QLineEdit.Normal if self._visible else QLineEdit.Password)
        self._action.setIcon(self._icon(self._visible))
        self._action.setToolTip("Hide password" if self._visible else "Show password")

    def hide_text(self):
        if self._visible:
            self.toggle_visibility()


def password_field(placeholder):
    return PasswordEdit(placeholder)


class Page(QWidget):
    """Common header + banner + progress handling."""
    title = ""
    subtitle = ""
    icon_name = "info"

    def __init__(self):
        super().__init__()
        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(32, 28, 32, 28)
        self.root.setSpacing(16)
        head = QHBoxLayout()
        head.setSpacing(14)
        pb = QLabel()
        pb.setObjectName("pagebadge")
        pb.setFixedSize(50, 50)
        pb.setAlignment(Qt.AlignCenter)
        pb.setPixmap(visuals.icon_pixmap(self.icon_name, "#FFFFFF", 48).scaled(
            28, 28, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        titles = QVBoxLayout()
        titles.setSpacing(2)
        titles.addWidget(label(self.title, "h1", wrap=False))
        titles.addWidget(label(self.subtitle, "sub"))
        head.addWidget(pb)
        head.addLayout(titles, 1)
        self.root.addLayout(head)
        self.banner = label("", "ok")
        self.banner.hide()
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.hide()
        self.progress_text = label("", "sub", wrap=False)
        self.progress_text.hide()

    def show_banner(self, kind, text):
        self.banner.setObjectName(kind)
        self.banner.setText(text)
        self.banner.style().unpolish(self.banner)
        self.banner.style().polish(self.banner)
        self.banner.show()

    def start(self, fn, *args):
        # Ignore the SAME request repeated within 1 second (held key, double click).
        key, now = (fn.__name__, args), time.monotonic()
        if key == getattr(self, "_last_key", None) and now - getattr(self, "_last_time", 0.0) < 1.0:
            return
        self._last_key, self._last_time = key, now
        self.banner.hide()
        self.progress.setValue(0)
        self.progress.show()
        self.progress_text.show()
        self.action_button.setEnabled(False)
        run_task(fn, args, self._on_progress, self._on_done, self._on_failed)

    def _on_progress(self, pct, text):
        self.progress.setValue(pct)
        self.progress_text.setText(text)

    def _finish(self):
        self.action_button.setEnabled(True)
        self.progress.hide()
        self.progress_text.hide()

    def _on_done(self, result):
        self._finish()
        self.handle_done(result)

    def _on_failed(self, message):
        self._finish()
        self.show_banner("err", message)

    def refresh(self):
        pass


# ---------- Dashboard ----------
class DashboardPage(Page):
    title = "Dashboard"
    subtitle = "Your private workspace for hiding and detecting secret messages."
    icon_name = "home"

    def __init__(self, main):
        super().__init__()
        self.main = main
        # hero banner
        self.hero = visuals.Hero()
        self.hero.setMinimumHeight(205)
        hl = QVBoxLayout(self.hero)
        hl.setContentsMargins(34, 26, 34, 26)
        hl.setSpacing(8)
        hl.addWidget(label("Hide secrets in plain sight.", "hero_title", wrap=False))
        sub = label("Encrypt a message, tuck it into a photo, a song or a video, and check files for hidden data. "
                    "Everything stays on your computer.", "hero_sub")
        sub.setMaximumWidth(480)
        hl.addWidget(sub)
        row = QHBoxLayout()
        row.setSpacing(10)
        for text, idx, kind in [("Hide a message", 1, "herobtn"), ("Extract", 2, "heroghost"),
                                ("Analyze an image", 3, "heroghost")]:
            bt = button(text, kind)
            bt.clicked.connect(lambda _=False, i=idx: self.main.go(i))
            row.addWidget(bt)
        row.addStretch()
        hl.addSpacing(6)
        hl.addLayout(row)
        self.root.addWidget(self.hero)

        # stats
        grid = QGridLayout()
        grid.setSpacing(14)
        self.stat_labels = {}
        stats = [("total", "Operations", "list", "#EFEAFF", "#6D4CFF"), ("ok", "Successful", "check", "#E7F8EE", "#16A34A"),
                 ("failed", "Failed", "cross", "#FDECEC", "#DC2626"), ("log", "Log integrity", "shieldcheck", "#E0F7FA", "#0891B2")]
        for i, (key, text, icon, bg, fg) in enumerate(stats):
            c, lay = card(QHBoxLayout, margins=16, spacing=14)
            lay.addWidget(badge(icon, bg, fg))
            col = QVBoxLayout()
            col.setSpacing(0)
            num = label("-", "statnum", wrap=False)
            col.addWidget(num)
            col.addWidget(label(text, "statlabel", wrap=False))
            lay.addLayout(col, 1)
            self.stat_labels[key] = num
            grid.addWidget(c, 0, i)
        self.root.addLayout(grid)

        # pipeline
        steps = QHBoxLayout()
        steps.setSpacing(14)
        for n, head, body in [(1, "Encrypt", "AES-256-GCM with a key made from your password. Wrong password or any change is detected."),
                              (2, "Hide", "Bits go into pixels or audio samples at secret positions. MP3 and MP4 get a hidden block."),
                              (3, "Detect", "A signature check, an appended-data check and a statistical test look for hidden data.")]:
            c, lay = card(spacing=8)
            lay.addLayout(step_header(n, head))
            lay.addWidget(label(body, "sub"))
            steps.addWidget(c, 1)
        self.root.addLayout(steps)

        c, lay = card()
        lay.addWidget(label("Recent activity", "h2", wrap=False))
        self.recent_box = QVBoxLayout()
        self.recent_box.setSpacing(4)
        lay.addLayout(self.recent_box)
        self.root.addWidget(c)
        self.root.addStretch()

    def refresh(self):
        events = history.read_events(100000)
        ok, n, _ = history.verify_chain()
        self.stat_labels["total"].setText(str(len(events)))
        self.stat_labels["ok"].setText(str(sum(e["status"] == "ok" for e in events)))
        self.stat_labels["failed"].setText(str(sum(e["status"] == "failed" for e in events)))
        self.stat_labels["log"].setText("OK" if ok else "BROKEN")
        while self.recent_box.count():
            item = self.recent_box.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)
                w.deleteLater()
        lines = [f"{e['ts']}   -   {e['op']} {e['status']}   -   {e['file']}" for e in events[:5]]
        for text in lines or ["No activity yet."]:
            self.recent_box.addWidget(label(text, "sub", wrap=False))
        self.hero.update()


# ---------- Encode ----------
class EncodePage(Page):
    title = "Hide a message"
    subtitle = "Choose an image, WAV, MP3 or MP4 file, type your message, set a password."
    icon_name = "lock"
    DEFAULT_INFO = "PNG, BMP, JPEG (image) or WAV, MP3, MP4 (audio/video)."

    def __init__(self):
        super().__init__()
        self.cover_path = ""
        self.capacity = 0
        self.kind = "image"
        cols = QHBoxLayout()
        cols.setSpacing(16)

        left, ll = card()
        ll.addLayout(step_header(1, "Cover file"))
        self.preview = Preview()
        ll.addWidget(self.preview, alignment=Qt.AlignHCenter)
        pick = button("Choose file...")
        pick.clicked.connect(self.browse_cover)
        ll.addWidget(pick)
        self.info = label(self.DEFAULT_INFO, "sub")
        ll.addWidget(self.info)
        ll.addStretch()
        cols.addWidget(left, 0)

        right, rl = card()
        rl.addLayout(step_header(2, "Message and password"))
        self.message_edit = QPlainTextEdit()
        self.message_edit.setPlaceholderText("Type the confidential message...")
        self.message_edit.setMinimumHeight(100)
        self.message_edit.textChanged.connect(self.update_counter)
        rl.addWidget(self.message_edit)
        self.counter = label("0 bytes", "sub", wrap=False)
        rl.addWidget(self.counter)
        self.password_edit = PasswordEdit("Password (min. 8 characters)")
        self.password_edit.textChanged.connect(self.update_password_feedback)
        self.confirm_edit = PasswordEdit("Confirm password")
        rl.addWidget(self.password_edit)
        rl.addWidget(self.confirm_edit)
        self.strength_label = label("", "sub", wrap=False)
        rl.addWidget(self.strength_label)
        self.rules_label = label("", "sub", wrap=False)
        self.rules_label.setTextFormat(Qt.RichText)
        rl.addWidget(self.rules_label)
        rl.addWidget(label("Need a strong password?", "h2", wrap=False))
        self.suggest_edit = QLineEdit()
        self.suggest_edit.setReadOnly(True)
        self.suggest_edit.setStyleSheet("font-family: Consolas, 'Courier New', monospace; font-size: 12pt;")
        rl.addWidget(self.suggest_edit)
        srow = QHBoxLayout()
        b_new = button("Suggest another")
        b_use = button("Use this")
        b_copy = button("Copy")
        b_new.clicked.connect(self.new_suggestion)
        b_use.clicked.connect(self.use_suggestion)
        b_copy.clicked.connect(lambda: QApplication.clipboard().setText(self.suggest_edit.text()))
        for b in (b_new, b_use, b_copy):
            srow.addWidget(b)
        srow.addStretch()
        rl.addLayout(srow)
        rl.addWidget(label("Write it down somewhere safe. Stegno cannot recover a lost password.", "caption"))
        cols.addWidget(right, 1)
        self.root.addLayout(cols)

        out, ol = card()
        ol.addLayout(step_header(3, "Save and hide"))
        row = QHBoxLayout()
        self.output_edit = QLineEdit()
        self.output_edit.setPlaceholderText("Output file path")
        browse = button("Browse...")
        browse.clicked.connect(self.browse_output)
        row.addWidget(self.output_edit, 1)
        row.addWidget(browse)
        ol.addLayout(row)
        arow = QHBoxLayout()
        self.action_button = button("Encrypt and hide", "primary")
        self.action_button.clicked.connect(self.start_encode)
        self.new_button = button("New message (clear all)")
        self.new_button.clicked.connect(self.reset_form)
        arow.addWidget(self.action_button)
        arow.addWidget(self.new_button)
        arow.addStretch()
        ol.addLayout(arow)
        ol.addWidget(self.progress)
        ol.addWidget(self.progress_text)
        ol.addWidget(self.banner)
        self.root.addWidget(out)

        self.compare_card, cl = card()
        cl.addWidget(label("What changed in the picture?", "h2", wrap=False))
        crow = QHBoxLayout()
        crow.setSpacing(16)
        self.cmp_previews = []
        self.cmp_captions = []
        for _ in range(3):
            col = QVBoxLayout()
            pv = Preview(250, 160)
            cap = label("", "caption")
            cap.setFixedSize(250, 78)          # fixed height: the text can never be cut off
            cap.setAlignment(Qt.AlignTop | Qt.AlignLeft)
            col.addWidget(pv, alignment=Qt.AlignHCenter)
            col.addWidget(cap, alignment=Qt.AlignHCenter | Qt.AlignTop)
            col.addStretch()
            crow.addLayout(col)
            self.cmp_previews.append(pv)
            self.cmp_captions.append(cap)
        cl.addLayout(crow)
        self.compare_card.hide()
        self.root.addWidget(self.compare_card)
        self.root.addStretch()
        self.new_suggestion()
        self.update_password_feedback()

    # ----- password help -----
    def update_password_feedback(self):
        pw = self.password_edit.text()
        rules = passwords.check_rules(pw)
        lines = []
        for key, text in passwords.RULES:
            ok = rules[key]
            mark = '<span style="color:#16A34A">&#10003;</span>' if ok else '<span style="color:#9CA3AF">&#9675;</span>'
            col = "#1F2937" if ok else "#6B7280"
            lines.append(f'{mark}&nbsp; <span style="color:{col}">{text}</span>')
        self.rules_label.setText("<b>A strong password has:</b><br>" + "<br>".join(lines))
        st = passwords.strength(pw)
        colors = {"Weak": "#DC2626", "Fair": "#B45309", "Good": "#16A34A", "Strong": "#15803D"}
        if not st:
            self.strength_label.setText("")
        elif st == "Weak":
            self.strength_label.setText(f"Strength: {st}. You can still use it, but a stronger password is safer.")
        else:
            self.strength_label.setText(f"Strength: {st}")
        self.strength_label.setStyleSheet(f"color: {colors.get(st, '#6B7280')}; font-weight: 600;")

    def new_suggestion(self):
        self.suggest_edit.setText(passwords.generate(16))

    def use_suggestion(self):
        self.password_edit.setText(self.suggest_edit.text())
        self.confirm_edit.setText(self.suggest_edit.text())
        self.password_edit.hide_text()

    # ----- cover file -----
    def _clear_inputs(self):
        self.message_edit.clear()
        self.password_edit.clear()
        self.confirm_edit.clear()
        self.banner.hide()
        self.compare_card.hide()
        self.new_suggestion()

    def reset_form(self):
        """Start again: clears the file, message, passwords and results."""
        self._clear_inputs()
        self.cover_path, self.capacity = "", 0
        self.preview.clear_preview()
        self.info.setText(self.DEFAULT_INFO)
        self.output_edit.clear()
        self.update_counter()

    def browse_cover(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select cover file", "", IMG_FILTER)
        if path:
            self.set_cover(path)

    def set_cover(self, path):
        self._clear_inputs()          # a new file means a new message
        try:
            cap = service.capacity(path)
        except Exception as err:
            self.cover_path, self.capacity = "", 0
            self.preview.clear_preview()
            self.info.setText(str(err))
            return
        self.cover_path, self.capacity, self.kind = path, cap.max_message_bytes, cap.kind
        self.preview.show_path(path)
        head = f"{os.path.basename(path)}\n"
        if cap.kind == "image":
            note = "  Transparency will be discarded." if cap.alpha_discarded else ""
            head += f"{cap.width} x {cap.height} px, {cap.format}\n"
            body = f"Can hold up to {cap.max_message_bytes:,} bytes of text.{note}"
        else:
            body = f"Can hold up to {cap.max_message_bytes:,} bytes of text.\n{cap.note}"
        self.info.setText(head + body)
        stem = os.path.splitext(os.path.basename(path))[0]
        self.output_edit.setText(os.path.join(settings.output_dir(), f"{stem}_stego{service.OUT_EXT[cap.kind]}"))
        self.update_counter()

    def update_counter(self):
        n = len(self.message_edit.toPlainText().encode("utf-8"))
        if self.capacity:
            self.counter.setText(f"{n:,} / {self.capacity:,} bytes")
            self.counter.setStyleSheet("color: #B42318;" if n > self.capacity else "")
        else:
            self.counter.setText(f"{n:,} bytes")

    def browse_output(self):
        ext = service.OUT_EXT.get(self.kind, ".png")
        path, _ = QFileDialog.getSaveFileName(self, "Save stego file", self.output_edit.text(),
                                              f"{ext[1:].upper()} (*{ext})")
        if path:
            self.output_edit.setText(path if path.lower().endswith(ext) else path + ext)

    def start_encode(self):
        if not self.cover_path:
            return self.show_banner("err", "Please choose a cover file first.")
        if self.password_edit.text() != self.confirm_edit.text():
            return self.show_banner("err", "The two passwords do not match.")
        self.start(service.encode, self.cover_path, self.message_edit.toPlainText(),
                   self.password_edit.text(), self.output_edit.text().strip())

    def handle_done(self, r):
        self.password_edit.clear()
        self.confirm_edit.clear()
        self.password_edit.hide_text()
        self.confirm_edit.hide_text()
        what = f"{r.width} x {r.height} image" if r.kind == "image" else service.KIND_NAME[r.kind] + " file"
        self.show_banner("ok", f"Saved: {r.output_path}\n{r.message_bytes} bytes hidden in the {what}. "
                               f"{r.detail} Time {r.seconds:.2f} s.")
        if r.kind != "image":
            self.compare_card.hide()
            return
        pm, changed, total = visuals.diff_pixmap(self.cover_path, r.output_path)
        self.cmp_previews[0].show_path(self.cover_path)
        self.cmp_previews[1].show_path(r.output_path)
        self.cmp_previews[2].show_pixmap(pm)
        self.cmp_captions[0].setText("Original")
        self.cmp_captions[1].setText("With the hidden message (looks identical)")
        self.cmp_captions[2].setText(f"Changed colour values (highlighted): {changed:,} of {total:,} "
                                     f"({changed / total:.3%}). Largest change: 1 out of 255.")
        self.compare_card.show()


# ---------- Decode ----------
class DecodePage(Page):
    title = "Extract a message"
    subtitle = "Choose the stego file and enter the password used to hide the message."
    icon_name = "unlock"
    DEFAULT_INFO = "PNG or BMP image, WAV, MP3 or MP4. A JPEG copy of an image would have lost the message."

    def __init__(self):
        super().__init__()
        self.stego_path = ""
        cols = QHBoxLayout()
        cols.setSpacing(16)
        left, ll = card()
        ll.addLayout(step_header(1, "Stego file"))
        self.preview = Preview()
        ll.addWidget(self.preview, alignment=Qt.AlignHCenter)
        pick = button("Choose file...")
        pick.clicked.connect(self.browse)
        ll.addWidget(pick)
        self.info = label(self.DEFAULT_INFO, "sub")
        ll.addWidget(self.info)
        ll.addStretch()
        cols.addWidget(left, 0)

        right, rl = card()
        rl.addLayout(step_header(2, "Password"))
        self.password_edit = PasswordEdit("Password")
        rl.addWidget(self.password_edit)
        arow = QHBoxLayout()
        self.action_button = button("Extract and decrypt", "primary")
        self.action_button.clicked.connect(self.start_decode)
        self.clear_button = button("Clear")
        self.clear_button.clicked.connect(self.reset_form)
        arow.addWidget(self.action_button)
        arow.addWidget(self.clear_button)
        arow.addStretch()
        rl.addLayout(arow)
        rl.addWidget(self.progress)
        rl.addWidget(self.progress_text)
        rl.addWidget(self.banner)
        rl.addWidget(label("Recovered message", "h2", wrap=False))
        self.result_edit = QPlainTextEdit()
        self.result_edit.setReadOnly(True)
        self.result_edit.setMinimumHeight(120)
        rl.addWidget(self.result_edit)
        copy = button("Copy message")
        copy.clicked.connect(lambda: QApplication.clipboard().setText(self.result_edit.toPlainText()))
        rl.addWidget(copy, alignment=Qt.AlignLeft)
        cols.addWidget(right, 1)
        self.root.addLayout(cols)
        self.root.addStretch()

    def reset_form(self):
        self.stego_path = ""
        self.password_edit.clear()
        self.password_edit.hide_text()
        self.result_edit.clear()
        self.banner.hide()
        self.preview.clear_preview()
        self.info.setText(self.DEFAULT_INFO)

    def browse(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select stego file", "", STEGO_FILTER)
        if path:
            self.set_stego(path)

    def set_stego(self, path):
        self.stego_path = path
        self.banner.hide()
        self.result_edit.clear()
        self.password_edit.clear()
        self.preview.show_path(path)
        self.info.setText(os.path.basename(path))

    def start_decode(self):
        if not self.stego_path:
            return self.show_banner("err", "Please choose a stego file first.")
        self.result_edit.clear()
        self.start(service.decode, self.stego_path, self.password_edit.text())

    def handle_done(self, r):
        self.password_edit.clear()
        self.password_edit.hide_text()
        self.result_edit.setPlainText(r.message)
        self.show_banner("ok", f"Message decrypted and verified ({r.message_bytes} bytes, {r.seconds:.2f} s).")


# ---------- Analyze ----------
class AnalyzePage(Page):
    title = "Analyze a file"
    subtitle = "Check whether a file contains hidden data (signature, appended data, RS statistics)."
    VERDICT = {
        "hidden_data_found": ("warn", "Hidden data FOUND (Stegno signature)"),
        "trailing_data": ("warn", "Extra data FOUND after the end of the image"),
        "likely": ("warn", "Hidden data LIKELY (statistical)"),
        "possible": ("info", "Hidden data POSSIBLE (weak signs)"),
        "no_evidence": ("ok", "No evidence of hidden data"),
    }
    icon_name = "search"

    def __init__(self):
        super().__init__()
        self.path = ""
        cols = QHBoxLayout()
        cols.setSpacing(16)
        left, ll = card()
        self.preview = Preview()
        ll.addWidget(self.preview, alignment=Qt.AlignHCenter)
        pick = button("Choose file...")
        pick.clicked.connect(self.browse)
        ll.addWidget(pick)
        self.info = label("Image, WAV, MP3 or MP4.", "sub")
        ll.addWidget(self.info)
        ll.addStretch()
        cols.addWidget(left, 0)

        right, rl = card()
        self.action_button = button("Analyze", "primary")
        self.action_button.clicked.connect(self.start_analyze)
        rl.addWidget(self.action_button, alignment=Qt.AlignLeft)
        rl.addWidget(self.progress)
        rl.addWidget(self.progress_text)
        rl.addWidget(self.banner)
        self.sig_label = label("", "sub")
        rl.addWidget(self.sig_label)
        self.rs_bar = QProgressBar()
        self.rs_bar.setRange(0, 100)
        self.rs_bar.hide()
        rl.addWidget(self.rs_bar)
        self.detail = label("", "sub")
        rl.addWidget(self.detail)
        rl.addWidget(label(
            "Limits: the signature check only finds files made by this tool. The appended-data check finds extra bytes "
            "after the end of a PNG, JPEG or BMP. The RS test works on any LSB tool for images but cannot see small "
            "messages (below roughly 25% of the image's capacity).", "sub"))
        rl.addStretch()
        cols.addWidget(right, 1)
        self.root.addLayout(cols)
        self.root.addStretch()

    def browse(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select file", "", ANALYZE_FILTER)
        if path:
            self.set_image(path)

    def set_image(self, path):
        self.path = path
        self.banner.hide()
        self.rs_bar.hide()
        self.sig_label.setText("")
        self.detail.setText("")
        self.preview.show_path(path)
        self.info.setText(os.path.basename(path))

    def start_analyze(self):
        if not self.path:
            return self.show_banner("err", "Please choose a file first.")
        self.start(service.analyze, self.path)

    def handle_done(self, r):
        kind, text = self.VERDICT[r.verdict]
        self.show_banner(kind, text)
        self.sig_label.setText(f"Signature check: {'FOUND' if r.signature_found else 'not found'}")
        if r.kind == "image":
            self.rs_bar.setValue(int(max(0, min(1, r.rs_estimate)) * 100))
            self.rs_bar.show()
            self.detail.setText(f"Appended data after the image end: {r.trailing_bytes:,} bytes\n"
                                f"RS estimate of capacity in use: {max(0.0, r.rs_estimate):.0%} "
                                f"(very small messages read as about 0%)\n{r.explanation}")
        else:
            self.rs_bar.hide()
            self.detail.setText("RS statistical bar: not used for audio/video (the RS test works on image pixels only).\n"
                                + r.explanation)


# ---------- History ----------
class HistoryPage(Page):
    title = "Activity history"
    subtitle = "Every operation is logged without messages or passwords. The log is hash-chained."
    icon_name = "clock"

    def __init__(self):
        super().__init__()
        self.action_button = button("Verify log integrity", "primary")
        self.action_button.clicked.connect(self.verify)
        clear = button("Clear history", "danger")
        clear.clicked.connect(self.clear)
        row = QHBoxLayout()
        row.addWidget(self.action_button)
        row.addWidget(clear)
        row.addStretch()
        self.root.addLayout(row)
        self.root.addWidget(self.banner)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Time (UTC)", "Operation", "Status", "File", "Details", "Output SHA-256"])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().hide()
        self.table.setMinimumHeight(380)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.table.horizontalHeader().setStretchLastSection(True)
        for i, w in enumerate([150, 80, 70, 170, 230, 120]):
            self.table.setColumnWidth(i, w)
        self.root.addWidget(self.table)

    def refresh(self):
        events = history.read_events(500)
        self.table.setRowCount(len(events))
        for r, e in enumerate(events):
            vals = [e["ts"], e["op"], e["status"], e["file"], e["detail"], (e["out_sha256"] or "")[:16]]
            for c, v in enumerate(vals):
                self.table.setItem(r, c, QTableWidgetItem(v))

    def verify(self):
        ok, n, bad = history.verify_chain()
        if ok:
            self.show_banner("ok", f"Log integrity verified: {n} entries, hash chain unbroken.")
        else:
            self.show_banner("err", f"Log TAMPERED: chain breaks at entry #{bad}.")

    def clear(self):
        if QMessageBox.question(self, "Clear history", "Delete all history entries?") == QMessageBox.Yes:
            history.clear()
            self.refresh()
            self.banner.hide()


# ---------- Security / Settings / About ----------
class InfoPage(Page):
    def __init__(self, title, subtitle, sections, icon="info"):
        self.title, self.subtitle, self.icon_name = title, subtitle, icon
        super().__init__()
        for head, body in sections:
            c, lay = card()
            lay.addWidget(label(head, "h2", wrap=False))
            lay.addWidget(label(body))
            self.root.addWidget(c)
        self.root.addStretch()


def security_page():
    return InfoPage("Security information", "What protects your message, and what does not.", [
        ("Encryption vs steganography",
         "Encryption makes a message unreadable, but everyone can see that a secret exists. "
         "Steganography hides that the secret exists at all, but hiding alone is weak once someone suspects it. "
         "Stegno does both: the message is encrypted first, then hidden."),
        ("Mechanisms used",
         "Key derivation: PBKDF2-HMAC-SHA256, 600,000 rounds, random 16-byte salt.\n"
         "Keys: HKDF-SHA256 splits the result into an encryption key and a position key.\n"
         "Encryption + integrity: AES-256-GCM with a random 12-byte nonce; the 16-byte tag detects wrong passwords "
         "and any modification (the header is authenticated too).\n"
         "Hiding (images, WAV): 1 bit per pixel colour value or audio sample (LSB), at positions picked by a key-driven random order.\n"
         "Hiding (MP3, MP4): the encrypted block is added where players skip it (an ID3 frame or an MP4 box).\n"
         "Detection: exact signature check, appended-data check, RS statistical analysis."),
        ("Limits",
         "Images and WAV must stay lossless: saving an image as JPEG (many chat apps do this) destroys the message. "
         "MP3/MP4 files keep playing exactly as before, but the hidden block is lost if the file is re-encoded or uploaded "
         "to a site that converts it, and it is easy to find in the file structure (the content stays encrypted). "
         "A short tag identifies Stegno files, so the signature check can find them. "
         "A wrong password and a modified file give the same error. Passwords cannot be recovered."),
    ], icon="shieldcheck")


class SettingsPage(Page):
    title = "Settings"
    subtitle = "Preferences are stored on this computer only."
    icon_name = "gear"

    def __init__(self, main):
        super().__init__()
        self.main = main
        c, lay = card()
        lay.addWidget(label("Colour theme", "h2", wrap=False))
        row = QHBoxLayout()
        row.setSpacing(12)
        self.theme_buttons = {}
        for name, t in theme.THEMES.items():
            b = QPushButton(name)
            b.setObjectName("themebtn")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            sw = QPixmap(22, 22)
            sw.fill(Qt.transparent)
            p = QPainter(sw)
            p.setRenderHint(QPainter.Antialiasing)
            p.setBrush(QColor(t["accent"]))
            p.setPen(Qt.NoPen)
            p.drawEllipse(1, 1, 20, 20)
            p.end()
            b.setIcon(sw)
            b.setIconSize(QSize(20, 20))
            b.clicked.connect(lambda _=False, n=name: self.pick_theme(n))
            self.theme_buttons[name] = b
            row.addWidget(b)
        row.addStretch()
        lay.addLayout(row)
        self.root.addWidget(c)

        c, lay = card()
        lay.addWidget(label("Default output folder", "h2", wrap=False))
        row = QHBoxLayout()
        self.dir_edit = QLineEdit(settings.output_dir())
        self.dir_edit.setReadOnly(True)
        b = button("Change...")
        b.clicked.connect(self.change)
        row.addWidget(self.dir_edit, 1)
        row.addWidget(b)
        lay.addLayout(row)
        lay.addWidget(label(f"Activity log location: {history.home() / 'history.db'}", "sub"))
        lay.addWidget(label("Minimum password length: 8 characters (fixed).", "sub"))
        self.root.addWidget(c)
        self.root.addStretch()
        self.refresh()

    def pick_theme(self, name):
        self.main.apply_theme(name)
        self.refresh()

    def change(self):
        d = QFileDialog.getExistingDirectory(self, "Choose output folder", self.dir_edit.text())
        if d:
            settings.set_output_dir(d)
            self.dir_edit.setText(d)

    def refresh(self):
        self.dir_edit.setText(settings.output_dir())
        for name, b in self.theme_buttons.items():
            b.setChecked(name == theme.name())


def about_page():
    return InfoPage("About", "Information Security PBL: Practical Security Tools and Simulators.", [
        ("Stegno 0.1",
         "A desktop tool that encrypts a message with AES-256-GCM and hides it inside an image, a WAV file, an MP3 or an MP4, "
         "with a built-in detector for hidden data. The GUI and the command line use the same backend module."),
        ("Not built into this version",
         "Hiding that survives re-encoding of audio/video, other audio formats (only 16-bit WAV, MP3, MP4), and detection of other tools at low message sizes."),
    ], icon="info")
