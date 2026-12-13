"""Staggered entrance for the existing portal widgets. No backend dependencies."""
from html import escape
import math
import os
from PyQt6.QtCore import QEvent, QObject, QPoint, Qt, QVariantAnimation, QEasingCurve
from PyQt6.QtGui import QPainter
from PyQt6.QtWidgets import QGraphicsEffect, QLabel, QWidget, QToolTip


class Entrance(QGraphicsEffect):
    """Translate and fade a single surface, leaving the layout in charge of geometry."""
    def __init__(self, widget, dx, dy):
        super().__init__(widget)
        self.dx, self.dy, self.amount = dx, dy, 0.0

    def boundingRectFor(self, rect):
        return rect.united(rect.translated(self.dx, self.dy))

    def draw(self, painter):
        if self.amount <= 0:
            return
        painter.save()
        painter.setOpacity(self.amount)
        painter.translate(round(self.dx * (1-self.amount)), round(self.dy * (1-self.amount)))
        image, offset = self.sourcePixmap(Qt.CoordinateSystem.LogicalCoordinates,
                                           QGraphicsEffect.PixmapPadMode.NoPad)
        painter.drawPixmap(offset, image)
        painter.restore()


def hint(chart, pos):
    kind = type(chart).__name__
    if kind == "EnrollmentChart":
        rows = list(zip(chart.LABELS, chart.counts))
        i = (pos.y()-8)//43
    elif kind == "BreakdownChart":
        rows = chart.items
        i = (pos.y()-6)//34
    else:
        rows = chart.items
        if not rows:
            return ""
        size = min(146, max(100, chart.height()-16), max(100, chart.width()//2-12))
        x, y = pos.x()-8-size/2, pos.y()-chart.height()/2
        if pos.x() >= size + 22:
            i = (pos.y()-6)//min(26, max(19, (chart.height()-10)//len(rows)))
        elif size*.23 <= math.hypot(x,y) <= size*.5:
            angle = math.atan2(x,-y) % math.tau
            value = angle / math.tau * chart.total
            i = 0
            while i < len(rows) and value >= rows[i][1]:
                value -= rows[i][1]
                i += 1
        else:
            return ""
    if not 0 <= i < len(rows):
        return ""
    name, n = rows[i]
    total = sum(count for _,count in rows)
    return f"{name} · {n} of {total} ({100*n/total:.1f}%)" if total else ""


class FirstPaint(QObject):
    """Animate only when visible. Never change the label text used by reports."""
    def __init__(self, widget, counter=False):
        super().__init__(widget)
        self.target = widget
        self.counter = counter
        self.started = False
        self.progress = 0.
        self.animation = QVariantAnimation(self)
        self.animation.setDuration(1050)
        self.animation.setStartValue(0.)
        self.animation.setEndValue(1.)
        self.animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.animation.valueChanged.connect(self.step)
        widget.installEventFilter(self)
        if not counter:
            widget._chart_fraction = 0.
            widget.setMouseTracking(True)

    def step(self, amount):
        self.progress = amount
        if not self.counter:
            self.target._chart_fraction = amount
        self.target.update()

    def eventFilter(self, w, event):
        if not self.counter and event.type() == QEvent.Type.MouseMove:
            text = hint(w, event.position().toPoint())
            if text:
                QToolTip.showText(event.globalPosition().toPoint(), "<span>"+escape(text)+"</span>", w)
            else:
                QToolTip.hideText()
        if event.type() != QEvent.Type.Paint or self.progress >= 1:
            return False
        if not self.started:
            if w.visibleRegion().isEmpty():
                return False
            self.started = True
            self.animation.start()
        if self.counter and w.text().isascii() and w.text().isdigit() and len(w.text()) <= 8:
            painter = QPainter(w)
            painter.setPen(w.palette().color(w.foregroundRole()))
            painter.setFont(w.font())
            painter.drawText(w.contentsRect(), w.alignment(), str(round(int(w.text())*self.progress)))
            painter.end()
            return True
        return False


class DashboardMotion(QObject):
    def __init__(self, page):
        super().__init__(page)
        self.page = page
        self.layers = []
        self.ring = getattr(page, "hero_ring", None)
        if self.ring is not None:
            self.goal = self.ring.animation.endValue()
            self.ring.animation.stop()
            self.ring.progress = 0.
        self.clock = QVariantAnimation(self)
        self.clock.setDuration(2300)
        self.clock.setStartValue(0)
        self.clock.setEndValue(2300)
        self.clock.valueChanged.connect(self.step)
        self.clock.finished.connect(self.finish)
        self.surface(page.sidebar, 690, -54, 0)
        canvas = page.pages.parentWidget()
        for widget in children(canvas):
            if widget is not page.pages:
                self.surface(widget, 780 + int(170*widget.x()/max(1,canvas.width())), 0, -16)
        body = page.dashboard_scroll.widget()
        for widget in children(body):
            if widget.isHidden():
                continue
            pos = widget.mapTo(page, QPoint())
            if pos.y() >= page.height():
                continue
            delay = 930 + min(550, int(.86*pos.y())) + int(230*pos.x()/max(1,page.width()))
            self.surface(widget, delay, 0, 22)
        excluded = None
        if not page.user.get("staff") and not page.lecturer and getattr(page, "stats", []):
            excluded = page.stats[0]
        for label in page.findChildren(QLabel, "cardValue"):
            if label is not excluded:
                label._first_paint = FirstPaint(label, True)
        for widget in page.findChildren(QWidget):
            if type(widget).__name__ in ("BreakdownChart", "EnrollmentChart", "DonutChart"):
                widget._first_paint = FirstPaint(widget)
        page.pages.currentChanged.connect(self.finish)
        self.clock.start()

    def surface(self, widget, delay, x, y):
        if widget.graphicsEffect() or widget.findChildren(QGraphicsEffect):
            return
        effect = Entrance(widget, x, y)
        widget.setGraphicsEffect(effect)
        self.layers.append((widget, effect, delay))
        widget.installEventFilter(self)

    def eventFilter(self, widget, event):
        if event.type() == QEvent.Type.MouseButtonPress and self.layers:
            self.finish()
        return False

    def step(self, ms):
        if self.ring is not None and ms >= 1470:
            self.start_ring()
        for widget, effect, delay in self.layers[:]:
            if ms < delay:
                continue
            t = min(1., (ms-delay)/525)
            effect.amount = 1-(1-t)**3
            effect.update()
            if t >= 1:
                self.layers.remove((widget, effect, delay))
                widget.removeEventFilter(self)
                if widget.graphicsEffect() is effect:
                    widget.setGraphicsEffect(None)

    def start_ring(self):
        ring, self.ring = self.ring, None
        if self.goal is not None and ring.animation.endValue() == self.goal:
            ring.animation.setDuration(1100)
            ring.set_value(self.goal)

    def finish(self, *_):
        self.clock.stop()
        self.step(2300)


def children(parent):
    return parent.findChildren(QWidget, options=Qt.FindChildOption.FindDirectChildrenOnly)


def start(page):
    if not os.environ.get("USLP_REDUCED_MOTION"):
        page._dashboard_motion = DashboardMotion(page)
