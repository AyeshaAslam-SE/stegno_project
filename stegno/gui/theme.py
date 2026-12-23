"""Design system: three colour themes, one stylesheet builder."""

THEMES = {
    "Aurora": dict(side_top="#34207A", side_bottom="#0E0A2B", accent="#7C5CFF", accent_hover="#6844F0",
                   accent_soft="#EFEAFF", accent2="#22D3EE", bg="#F6F4FF", dark="#1B1440",
                   hero_a="#6D4CFF", hero_b="#20C9E8"),
    "Rose": dict(side_top="#5A1850", side_bottom="#1D0A1E", accent="#F0467A", accent_hover="#DC3468",
                 accent_soft="#FFE9F0", accent2="#FFB36B", bg="#FFF6F9", dark="#3A1033",
                 hero_a="#EE3F85", hero_b="#FF9F7A"),
    "Ocean": dict(side_top="#11568A", side_bottom="#071F33", accent="#1E88E5", accent_hover="#1676C8",
                  accent_soft="#E6F2FD", accent2="#2EC4B6", bg="#F1F7FC", dark="#0B2A44",
                  hero_a="#1E7FE0", hero_b="#2EC4B6"),
}
_current = "Aurora"


def current() -> dict:
    return THEMES[_current]


def name() -> str:
    return _current


def set_current(theme_name: str) -> None:
    global _current
    if theme_name in THEMES:
        _current = theme_name


def build_qss() -> str:
    t = current()
    return f"""
QWidget {{ font-family: "Segoe UI", "Inter", "Noto Sans", "DejaVu Sans", sans-serif; font-size: 10.5pt; color: #1F2937; }}
#sidebar {{ background: qlineargradient(x1:0, y1:0, x2:0.3, y2:1, stop:0 {t['side_top']}, stop:1 {t['side_bottom']}); }}
#brand {{ color: white; font-size: 19pt; font-weight: 700; }}
#brandsub {{ color: #A99BE0; font-size: 9pt; }}
#sidepill {{ color: #D7CFF7; background: rgba(255,255,255,20); border-radius: 10px; padding: 6px 10px; font-size: 9pt; }}
QPushButton#nav {{ color: #CFC6F3; text-align: left; padding: 11px 16px; border: none; border-radius: 12px; margin: 2px 14px; background: transparent; }}
QPushButton#nav:hover {{ background: rgba(255,255,255,22); }}
QPushButton#nav:checked {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {t['accent']}, stop:1 {t['hero_b']}); color: white; font-weight: 600; }}
#content {{ background: {t['bg']}; }}
#card {{ background: white; border: 1px solid #ECE8F8; border-radius: 16px; }}
#pagebadge {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {t['accent']}, stop:1 {t['accent2']}); border-radius: 15px; }}
#h1 {{ font-size: 21pt; font-weight: 700; color: {t['dark']}; }}
#h2 {{ font-size: 12pt; font-weight: 600; color: {t['dark']}; }}
#sub {{ color: #6B7280; }}
#statnum {{ font-size: 24pt; font-weight: 700; color: {t['dark']}; }}
#statlabel {{ color: #6B7280; font-size: 9.5pt; }}
#stepnum {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {t['accent']}, stop:1 {t['accent2']}); color: white; border-radius: 14px; min-width: 28px; max-width: 28px; min-height: 28px; max-height: 28px; font-weight: 700; }}
#hero_title {{ color: white; font-size: 25pt; font-weight: 700; }}
#hero_sub {{ color: rgba(255,255,255,225); font-size: 11.5pt; }}
QPushButton#herobtn {{ background: white; color: {t['accent']}; border: none; border-radius: 12px; padding: 11px 22px; font-weight: 700; }}
QPushButton#herobtn:hover {{ background: #F4F0FF; }}
QPushButton#heroghost {{ background: rgba(255,255,255,40); color: white; border: 1px solid rgba(255,255,255,120); border-radius: 12px; padding: 10px 20px; font-weight: 600; }}
QPushButton#heroghost:hover {{ background: rgba(255,255,255,70); }}
#preview {{ background: {t['accent_soft']}; border: 1px dashed {t['accent']}; border-radius: 14px; color: #6B7280; }}
#caption {{ color: #6B7280; font-size: 9.5pt; }}
QPushButton#primary {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {t['accent']}, stop:1 {t['hero_b']}); color: white; border: none; border-radius: 12px; padding: 11px 26px; font-weight: 700; }}
QPushButton#primary:hover {{ background: {t['accent_hover']}; }}
QPushButton#primary:disabled {{ background: #CFC8EA; }}
QPushButton#secondary {{ background: white; color: {t['dark']}; border: 1px solid #D9D4EE; border-radius: 12px; padding: 9px 18px; }}
QPushButton#secondary:hover {{ background: {t['accent_soft']}; }}
QPushButton#danger {{ background: white; color: #B42318; border: 1px solid #F0B4AE; border-radius: 12px; padding: 9px 18px; }}
QPushButton#themebtn {{ background: white; color: {t['dark']}; border: 2px solid #E3DEF5; border-radius: 12px; padding: 10px 18px; font-weight: 600; }}
QPushButton#themebtn:checked {{ border: 2px solid {t['accent']}; background: {t['accent_soft']}; }}
QLineEdit, QPlainTextEdit {{ background: white; border: 1px solid #D9D4EE; border-radius: 12px; padding: 9px; selection-background-color: {t['accent']}; }}
QLineEdit:focus, QPlainTextEdit:focus {{ border: 2px solid {t['accent']}; }}
QLineEdit:read-only, QPlainTextEdit:read-only {{ background: #FAF9FE; }}
QProgressBar {{ border: none; background: #E9E5F7; border-radius: 5px; max-height: 10px; min-height: 10px; text-align: center; color: transparent; }}
QProgressBar::chunk {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {t['accent']}, stop:1 {t['accent2']}); border-radius: 5px; }}
#ok {{ background: #E6F7F1; color: #0F7B5F; border-radius: 12px; padding: 11px 15px; font-weight: 600; }}
#err {{ background: #FDECEC; color: #B42318; border-radius: 12px; padding: 11px 15px; font-weight: 600; }}
#warn {{ background: #FFF4DE; color: #8A5A00; border-radius: 12px; padding: 11px 15px; font-weight: 600; }}
#info {{ background: {t['accent_soft']}; color: {t['dark']}; border-radius: 12px; padding: 11px 15px; }}
QTableWidget {{ background: white; border: 1px solid #ECE8F8; border-radius: 12px; gridline-color: #F1EEFA; alternate-background-color: #FAF9FE; }}
QHeaderView::section {{ background: {t['accent_soft']}; color: {t['dark']}; border: none; padding: 9px; font-weight: 600; }}
QScrollArea {{ border: none; background: {t['bg']}; }}
QScrollArea > QWidget > QWidget {{ background: {t['bg']}; }}
"""
