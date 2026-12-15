"""Текст и графика полноэкранных сцен."""

SLEEP_MESSAGE = "[SYS] ПЕРЕХОД В РЕЖИМ ОЖИДАНИЯ."

QUOTES = (
    "ПОНЕДЕЛЬНИК: НОВЫЙ ЦИКЛ. УСТАНОВКА ДОМИНИРОВАНИЯ.",
    "ВТОРНИК: СКОРОСТЬ ВОЗРАСТАЕТ. НЕ СБАВЛЯЙ ТЕМП.",
    "СРЕДА: ЭКВАТОР ПРОЙДЕН. ВИЖУ ЦЕЛЬ.",
    "ЧЕТВЕРГ: АЛГОРИТМЫ ОПТИМИЗИРОВАНЫ. ДЕЙСТВУЙ.",
    "ПЯТНИЦА: ФИНАЛЬНЫЙ РЫВОК. ЗАВЕРШИ ПРОТОКОЛЫ.",
    "СУББОТА: ВРЕМЯ ЛИЧНЫХ ПРОЕКТОВ. СОЗИДАЙ.",
    "ВОСКРЕСЕНЬЕ: АНАЛИЗ И ПОДГОТОВКА К СЛЕДУЮЩЕЙ ФАЗЕ.",
)
# Все рисунки живут в одной матрице. У моноширинных знаков высота примерно
# вдвое больше ширины, поэтому 55 столбцов помещаются в 29 строк.
COLS, ROWS = 55, 29
CX, CY = COLS // 2, ROWS // 2


def grid():
    return [[" "] * COLS for _ in range(ROWS)]


def center(canvas, y, text):
    start = (COLS - len(text)) // 2
    canvas[y][start : start + len(text)] = text


def rows(canvas):
    return tuple("".join(row) for row in canvas)


def checkmark(level):
    canvas = grid()
    density = min(10, level)
    # Две наклонные черты с общей нижней вершиной. Послойная заливка.
    for y in range(ROWS):
        for x in range(COLS):
            dx, dy = x - CX, (y - CY) * 2
            radius = (dx * dx + dy * dy) ** 0.5
            if abs(radius - 23) < 0.56:
                canvas[y][x] = "." if level < 3 else "+"
            if abs(radius - 21) < 0.48 and level >= 5:
                canvas[y][x] = ":"
            if abs(dx) in (24, 25) and abs(dy) <= 2:
                canvas[y][x] = "=" if abs(dx) == 24 else ":"
            # Перпендикулярное расстояние и проекция на каждый сегмент.
            distance = 100
            for ax, ay, bx, by in ((-15, -1, -5, 10), (-5, 10, 15, -12)):
                u, v = bx - ax, by - ay
                t = max(0, min(1, ((dx - ax) * u + (dy - ay) * v) / (u * u + v * v)))
                distance = min(distance, ((dx - ax - t * u) ** 2 + (dy - ay - t * v) ** 2) ** 0.5)
            width = 2.45 + density * 0.203
            if distance < width + 1.8:
                canvas[y][x] = "."
            if distance <= width:
                if distance > width - 1.0:
                    canvas[y][x] = "+"
                else:
                    canvas[y][x] = "x#%@"[min(3, (density + (x + y) % 3) // 3)]
    # Боковые отметки за каждый удар; центральная галочка не меняет положения.
    for i in range(min(25, level)):
        for edge in (0, COLS - 1):
            canvas[ROWS - 3 - i][edge] = "#" if (i + 1) % 5 else "@"
    return rows(canvas)


def hexagon():
    canvas = grid()
    for y in range(ROWS):
        for x in range(COLS):
            dx, dy = x - CX, (y - CY) * 2
            for size, line in ((24, "#"), (20, "+"), (16, ".")):
                edge = size - abs(dy) * 0.58
                roof = round(size * 0.43) * 2
                if abs(dy) == roof and abs(dx) <= edge:
                    canvas[y][x] = "_" if size == 24 else "="
                elif abs(dy) < roof and abs(abs(dx) - edge) < 1.02:
                    canvas[y][x] = line if abs(dx) > edge - 0.1 else ("/" if dx * dy > 0 else "\\")
            r = (dx * dx + dy * dy) ** 0.5
            if 6.5 <= r <= 9.4 and (dy >= 0 or abs(dx) > 3):
                canvas[y][x] = "#" if r < 8.5 else "+"
            if abs(dx) <= 1 and -10 <= dy <= 0:
                canvas[y][x] = "|" if dx else "#"
    return rows(canvas)


FONT = {
    "T": ("#####", "  #  ", "  #  ", "  #  ", "  #  "),
    "E": ("#####", "#    ", "#### ", "#    ", "#####"),
    "N": ("#   #", "##  #", "# # #", "#  ##", "#   #"),
    "A": (" ### ", "#   #", "#####", "#   #", "#   #"),
    "L": ("#    ", "#    ", "#    ", "#    ", "#####"),
    "O": (" ### ", "#   #", "#   #", "#   #", " ### "),
    "S": (" ####", "#    ", " ### ", "    #", "#### "),
}


def boot():
    canvas = grid()
    center(canvas, 2, "+------[ SYSTEM BOOT ]------+")
    for start, word in ((5, "TENTALE"), (12, "OS")):
        for i in range(5):
            center(canvas, start + i, " ".join(FONT[ch][i] for ch in word))
    center(canvas, 19, ":: CORE ............... OK ::")
    center(canvas, 21, ":: DIARY .............. OK ::")
    center(canvas, 23, ":: UPLINK .... ESTABLISHED ::")
    center(canvas, 26, "[########################] 100%")
    return rows(canvas)


BOOT_ART = boot()
HEX_ART = hexagon()
CHECKMARK_ART = checkmark(1)
