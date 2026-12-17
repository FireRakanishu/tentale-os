from PyQt6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap

TITLE = "T E N T A L E   O S"
WINDOW_SIZE = (430, 540)
MINIMUM_SIZE = (320, 340)
FONT_FAMILY = "Consolas"
FONT_SIZE = 10
SCENE_FONT_SIZE = 16
BACKGROUND = "#0f0f0f"
TASK_BACKGROUND = "#191c19"

STYLE = """
QDialog, QWidget#terminal, QWidget#dashboard { background: @BACKGROUND; }
QWidget#dashboard { border: 1px solid #333; }
QLabel { color: #d7ddd7; }
QLabel#title { color: #4dff72; font-weight: bold; }
QLabel#section { color: #5ab8ab; font-weight: bold; }
QLabel#status { color: #8eb995; }
QLineEdit {
    color: #6aff87; background: #080808; border: 1px solid #444;
    padding: 8px; selection-background-color: #235f34;
}
QLineEdit:focus { border-color: #468952; }
QScrollArea { border: none; background: @BACKGROUND; }
QWidget#taskList, QWidget#taskList > QWidget { background: @BACKGROUND; }
QFrame#task { background: @TASK_BACKGROUND; border: 1px solid #333933; border-radius: 4px; }
QPushButton {
    color: #b0d7b6; background: #181e19; border: 1px solid #343e36;
    border-radius: 3px; padding: 4px 8px;
}
QPushButton:hover, QPushButton:focus { border-color: #68a972; }
QPushButton:checked { background:#10321a; color:#75ff94; border-color:#42955d; }
QPushButton#complete { background: #10321a; color: #75ff94; font-weight: bold; }
QWidget#scene { background: #030703; }
QWidget#scene QLabel { color: #4dff72; padding: 6px; }
""".replace("@BACKGROUND", BACKGROUND).replace("@TASK_BACKGROUND", TASK_BACKGROUND)


def terminal_font() -> QFont:
    font = QFont(FONT_FAMILY, FONT_SIZE)
    font.setStyleHint(QFont.StyleHint.Monospace)
    return font


def terminal_icon() -> QIcon:
    pixmap = QPixmap(32, 32)
    pixmap.fill(QColor("#102518"))
    painter = QPainter(pixmap)
    painter.fillRect(5, 6, 22, 4, QColor("#68ff92"))
    painter.fillRect(14, 10, 4, 16, QColor("#68ff92"))
    painter.end()
    return QIcon(pixmap)
