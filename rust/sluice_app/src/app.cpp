// SPDX-License-Identifier: GPL-3.0-or-later
// The application object: a full Qt application (with Qt Widgets), so the tray icon works on every desktop that has a tray
// (Qt's platform module needs it where there is no native tray of its own). The window itself is Qt Quick.
#include <cmath>
#include <QApplication>
#include <QFile>
#include <vector>
#include <QImage>
#include <QDateTime>
#include <QFileInfo>
#include <QDir>
#include <QIcon>
#include <QMouseEvent>
#include <QScreen>
#include <QWindow>
#include <string>
#include <QPointer>
#include <QQuickItem>
#include <QQuickWindow>
#include <QSGRendererInterface>
#include <QOffscreenSurface>
#include <QOpenGLContext>
#include <QOpenGLFunctions>
#include <QSize>
#include <QTimer>
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <functional>

// (0.16.0-beta.2) the window's own problems (QML errors and warnings), the last 20, for the bug report: a search that threw
// an error on every key went unseen. They still go to the terminal as before.
#include <deque>
#include <mutex>
static std::deque<std::string> problems_;
static std::mutex problems_lock_;
static QtMessageHandler previous_handler_ = nullptr;
static void sluice_message(QtMsgType type, const QMessageLogContext &ctx, const QString &msg)
{
    const bool qml = (ctx.file && QString::fromUtf8(ctx.file).endsWith(QStringLiteral(".qml"))) || msg.contains(QStringLiteral(".qml:"));
    if (type != QtDebugMsg && type != QtInfoMsg && qml) {
        std::lock_guard<std::mutex> lock(problems_lock_);
        QString where = ctx.file ? QFileInfo(QString::fromUtf8(ctx.file)).fileName() + ":" + QString::number(ctx.line) + ": " : QString();
        problems_.push_back((QDateTime::currentDateTime().toString(QStringLiteral("HH:mm:ss ")) + where + msg).toStdString());
        while (problems_.size() > 20) problems_.pop_front();
    }
    if (previous_handler_) {
        previous_handler_(type, ctx, msg);
    } else {
        std::fprintf(stderr, "%s\n", qUtf8Printable(qFormatLogMessage(type, ctx, msg)));
    }
}

extern "C" const char *sluice_window_problems()
{
    static std::string text;
    std::lock_guard<std::mutex> lock(problems_lock_);
    text.clear();
    for (const auto &p : problems_) text += p + "\n";
    if (text.empty()) text = "none";
    return text.c_str();
}

static int argc_ = 1;
static char arg0_[] = "sluice";
static char *argv_[] = {arg0_, nullptr};

extern "C" void *sluice_app_new(const char *icon_path)
{
    QApplication::setApplicationName(QStringLiteral("Sluice"));
    QApplication::setOrganizationName(QStringLiteral("Sluice"));
    QApplication::setDesktopFileName(QStringLiteral("sluice"));
    previous_handler_ = qInstallMessageHandler(sluice_message);
    auto *app = new QApplication(argc_, argv_);
    app->setQuitOnLastWindowClosed(false); // (closing to the tray keeps Sluice running; Quit ends it)
    // the window's icon at every size (0.15.0-beta.19: only the 256-pixel render was given, and the title bar shrank it to
    // 16 to 24 pixels, where its thin shiny ring and S turned to mush): <icon_path>/sluice-<size>.png, the small ones drawn
    // bolder for small sizes
    if (icon_path && *icon_path) {
        const QString folder = QString::fromUtf8(icon_path);
        QIcon icon;
        for (int size : {16, 24, 32, 48, 64, 128, 256, 512}) {
            const QString file = folder + QStringLiteral("/sluice-%1.png").arg(size);
            if (QFile::exists(file)) {
                icon.addFile(file, QSize(size, size));
            }
        }
        if (!icon.isNull()) {
            app->setWindowIcon(icon);
        }
    }
    return app;
}

// (0.16.0-beta.18) Leaves at once, with everything saved and the sound given back already. On Wayland the window's drawing thread was
// still at work while exit() took Qt's own things apart under it, so quitting ended in a crash that nobody saw but the desktop.
extern "C" void sluice_app_leave(int code)
{
    fflush(nullptr);
    std::_Exit(code);
}

extern "C" int sluice_app_exec(void *)
{
    return QApplication::exec();
}

extern "C" void sluice_app_quit_on_last_window(void *app, bool quit)
{
    static_cast<QApplication *>(app)->setQuitOnLastWindowClosed(quit);
}

// While the window is hidden (in the tray, or minimized), Qt keeps every drawing on the graphics card and the scene that
// makes them, ready to show again. 0.15.0-beta.23: they are let go of when it hides, and made again when it shows (a moment's
// work), so a hidden Sluice holds no graphics memory. Desktop widgets, which show while the window is hidden, are left alone.
extern "C" void sluice_windows_light()
{
    for (QWindow *w : QGuiApplication::topLevelWindows()) {
        auto *quick = qobject_cast<QQuickWindow *>(w);
        if (!quick || quick->objectName().startsWith(QStringLiteral("sluice-widget-"))) {
            continue;
        }
        // Only while it is hidden: left on while the window showed, it cost the open window about a tenth more processor
        // time (measured with tools/measure-cpu.sh). (SLUICE_KEEP_GRAPHICS=1 keeps them always, as before, to compare.)
        if (qEnvironmentVariableIsSet("SLUICE_KEEP_GRAPHICS")) {
            continue;
        }
        QObject::connect(quick, &QWindow::visibilityChanged, quick, [quick](QWindow::Visibility v) {
            const bool hidden = v == QWindow::Hidden || v == QWindow::Minimized;
            quick->setPersistentGraphics(!hidden);
            quick->setPersistentSceneGraph(!hidden);
            if (hidden) {
                quick->releaseResources();
            }
        });
    }
    // (for tools/measure-cpu.sh: SLUICE_TEST_HIDE_AFTER=<seconds> hides the window then, as closing it to the tray does)
    bool ok = false;
    const int hideAfter = qEnvironmentVariableIntValue("SLUICE_TEST_HIDE_AFTER", &ok);
    if (ok && hideAfter > 0) {
        QTimer::singleShot(hideAfter * 1000, [] {
            for (QWindow *w : QGuiApplication::topLevelWindows()) {
                if (w->isVisible() && !w->objectName().startsWith(QStringLiteral("sluice-widget-"))) {
                    w->hide();
                }
            }
        });
    }
}

// How the window draws, for the bug report (0.15.0-beta.23): the graphics system Qt Quick uses, the screen's scale and the
// window's size. These decide most of what drawing costs the graphics card.
extern "C" const char *sluice_graphics_info()
{
    static std::string text;
    QString api;
    switch (QQuickWindow::graphicsApi()) {
    case QSGRendererInterface::Software: api = QStringLiteral("software (no graphics card)"); break;
    case QSGRendererInterface::OpenGL: api = QStringLiteral("OpenGL"); break;
    case QSGRendererInterface::Vulkan: api = QStringLiteral("Vulkan"); break;
    case QSGRendererInterface::Null: api = QStringLiteral("none (no drawing)"); break;
    default: api = QStringLiteral("other (%1)").arg(int(QQuickWindow::graphicsApi())); break;
    }
    QString window = QStringLiteral("not made");
    for (QWindow *w : QGuiApplication::topLevelWindows()) {
        auto *quick = qobject_cast<QQuickWindow *>(w);
        if (!quick || quick->objectName().startsWith(QStringLiteral("sluice-widget-")) || quick->transientParent()) {
            continue;
        }
        QScreen *screen = quick->screen();
        window = QStringLiteral("%1 x %2, %3, screen scale %4").arg(quick->width()).arg(quick->height())
            .arg(quick->isVisible() ? QStringLiteral("showing") : QStringLiteral("hidden"))
            .arg(quick->devicePixelRatio());
        if (screen) {
            const QString screenName = screen->name().isEmpty() ? QStringLiteral("a screen") : screen->name();
            window += QStringLiteral(", on %1 (%2 x %3, %4 Hz)").arg(screenName).arg(screen->size().width())
                .arg(screen->size().height()).arg(qRound(screen->refreshRate()));
        }
        break;
    }
    // Which graphics card draws (0.15.0-beta.27: a computer with two, AMD and NVIDIA, did not say which). Asked of a
    // small OpenGL context of our own, made once: it is given the same card and driver as the window's.
    static QString card;
    if (card.isEmpty()) {
        card = QStringLiteral("unknown");
        if (QQuickWindow::graphicsApi() == QSGRendererInterface::OpenGL) {
            QOffscreenSurface surface;
            surface.create();
            QOpenGLContext context;
            if (context.create() && context.makeCurrent(&surface)) {
                QOpenGLFunctions *gl = context.functions();
                auto said = [gl](GLenum what) {
                    const GLubyte *v = gl->glGetString(what);
                    return v ? QString::fromLatin1(reinterpret_cast<const char *>(v)) : QStringLiteral("?");
                };
                card = QStringLiteral("%1 (%2), OpenGL %3").arg(said(GL_RENDERER), said(GL_VENDOR), said(GL_VERSION));
                context.doneCurrent();
            }
        } else if (QQuickWindow::graphicsApi() == QSGRendererInterface::Software) {
            card = QStringLiteral("none (drawn by the processor)");
        }
    }
    text = QStringLiteral("Qt Quick draws with %1 (Qt platform %2)\ngraphics card drawing: %3\nwindow %4")
               .arg(api, QGuiApplication::platformName(), card, window).toStdString();
    return text.c_str();
}

extern "C" const char *sluice_qt_version()
{
    return qVersion();
}

// The drag test (0.15.0-beta.20; tools/test-window.sh): SLUICE_TEST_DRAG=<a fader's objectName> drags it upward with
// real mouse events sent through the window, as a hand would, then says how far its level moved and quits (exit code 0
// if it moved, 1 if not). Beta.19's dials sat in a page that scrolls, and the page took the drag: the dial never moved.
extern "C" void sluice_test_drag(void *app, const char *name)
{
    const QString target = QString::fromUtf8(name);
    QTimer::singleShot(1500, static_cast<QApplication *>(app), [target]() {
        QQuickWindow *window = nullptr;
        QQuickItem *dial = nullptr;
        for (QWindow *w : QGuiApplication::topLevelWindows()) {
            auto *quick = qobject_cast<QQuickWindow *>(w);
            if (!quick || !quick->isVisible()) {
                continue;
            }
            // (items a Repeater makes are found through the visual tree, not as QObject children)
            std::function<QQuickItem *(QQuickItem *)> find = [&](QQuickItem *item) -> QQuickItem * {
                if (item->objectName() == target) {
                    return item;
                }
                for (QQuickItem *child : item->childItems()) {
                    if (QQuickItem *hit = find(child)) {
                        return hit;
                    }
                }
                return nullptr;
            };
            if (QQuickItem *found = find(quick->contentItem())) {
                window = quick;
                dial = found;
                break;
            }
        }
        if (!dial) {
            std::fprintf(stderr, "sluice-test: no dial named %s\n", qPrintable(target));
            QCoreApplication::exit(1);
            return;
        }
        const double before = dial->property("db").toDouble();
        const QPointF centre = dial->mapToScene(QPointF(dial->width() / 2, dial->height() / 2));
        auto send = [window](QEvent::Type type, QPointF at, Qt::MouseButton button, Qt::MouseButtons buttons) {
            QMouseEvent event(type, at, at, window->mapToGlobal(at.toPoint()), button, buttons, Qt::NoModifier);
            QCoreApplication::sendEvent(window, &event);
        };
        send(QEvent::MouseButtonPress, centre, Qt::LeftButton, Qt::LeftButton);
        for (int i = 1; i <= 12; i++) {
            send(QEvent::MouseMove, centre - QPointF(0, 5 * i), Qt::NoButton, Qt::LeftButton);
        }
        // (0.15.0-beta.22) while it is held the dial shows the new level, but the settings change only when it is let go
        const double shownHeld = dial->property("shownDb").toDouble(), savedHeld = dial->property("db").toDouble();
        if (!(shownHeld > before + 1.0) || savedHeld != before) {
            std::fprintf(stderr, "sluice-test: while held the dial showed %.2f dB and the settings had %.2f dB (expected the new level shown, %.2f dB kept)\n",
                         shownHeld, savedHeld, before);
            QCoreApplication::exit(1);
            return;
        }
        send(QEvent::MouseButtonRelease, centre - QPointF(0, 60), Qt::LeftButton, Qt::NoButton);
        QPointer<QQuickItem> kept(dial);  // (a dial made again during the drag is gone: that fails the test, it does not crash)
        QTimer::singleShot(600, [kept, before]() {
            if (!kept) {
                std::fprintf(stderr, "sluice-test: the dial was made again during the drag (its drag stopped)\n");
                QCoreApplication::exit(1);
                return;
            }
            const double after = kept->property("db").toDouble();
            if (!std::isnan(kept->property("heldDb").toDouble())) {
                std::fprintf(stderr, "sluice-test: the dial still held its level after it was let go\n");
                QCoreApplication::exit(1);
                return;
            }
            std::fprintf(stderr, "sluice-test: dragged the dial up 60 pixels: %.2f dB -> %.2f dB\n", before, after);
            QCoreApplication::exit(after > before + 1.0 ? 0 : 1);
        });
    });
}

// ======================================================================================== the test robot (0.16.0-beta.2)
// For tools/test-robot.sh only: with SLUICE_TEST_ROBOT=1 the window presses every button it shows, then every button
// that opened, drags each slider, scrolls, types into and resets each level, types into each text field and presses the
// shortcuts, as a person would (real mouse and key events). It prints "ROBOT: <what>" before each action, so a QML error
// in the log can be traced to it, and "ROBOT: CHECK <name> ok|FAIL" for what must hold. SLUICE_ROBOT_DO picks what it does
// (buttons, typing, sliders, faders, keys). Without SLUICE_TEST_ROBOT nothing here runs.
#include <set>
#include <QKeyEvent>
#include <QQmlComponent>
#include <QQmlContext>
#include <QQmlExpression>
#include <QQmlEngine>
#include <QWheelEvent>
#include <QVariant>

namespace robot {
static QQuickWindow *win = nullptr;
static std::deque<std::function<int()>> steps;
static int failures = 0;

static void run()
{
    if (steps.empty()) {
        std::fprintf(stderr, "ROBOT: done, %d check(s) failed\n", failures);
        QCoreApplication::exit(failures ? 3 : 0);
        return;
    }
    auto step = steps.front();
    steps.pop_front();
    const int wait = step();
    QTimer::singleShot(wait, [] { run(); });
}
// (the waits after a press: long enough for a popup to open; SLUICE_ROBOT_PACE stretches them on a slow computer, 2 is
// twice as long. The faders' waits stay above the 400 ms a move takes to be saved.)
static int pace(int ms)
{
    static const double f = qEnvironmentVariableIsSet("SLUICE_ROBOT_PACE") ? qEnvironmentVariable("SLUICE_ROBOT_PACE").toDouble() : 1.0;
    return int(ms * (f > 0 ? f : 1.0));
}
static void check(const char *name, bool ok, const QString &detail = QString())
{
    if (!ok) failures++;
    std::fprintf(stderr, "ROBOT: CHECK %s %s%s%s\n", name, ok ? "ok" : "FAIL", detail.isEmpty() ? "" : ": ", qPrintable(detail));
}
static double opacityOf(QQuickItem *i)
{
    double o = 1;
    for (; i; i = i->parentItem()) o *= i->opacity();
    return o;
}
static bool clickable(QQuickItem *i)
{
    const QMetaObject *m = i->metaObject();
    return m->indexOfSignal("clicked()") >= 0 || m->indexOfSignal("clicked(QQuickMouseEvent*)") >= 0;
}
static QString cls(QQuickItem *i)
{
    QString c = QString::fromLatin1(i->metaObject()->className());
    const int u = c.indexOf("_QML");
    return u > 0 ? c.left(u) : c;
}
static QPointF centre(QQuickItem *i) { return i->mapToScene(QPointF(i->width() / 2, i->height() / 2)); }
static QString label(QQuickItem *i)
{
    QString t;
    for (const char *p : {"text", "label", "title", "displayText"}) {
        const QVariant v = i->property(p);
        if (v.isValid() && v.canConvert<QString>() && !v.toString().isEmpty()) { t = v.toString(); break; }
    }
    if (t.isEmpty() && !i->objectName().isEmpty()) t = "#" + i->objectName();
    QString ctx;
    for (QQuickItem *p = i->parentItem(); p && ctx.isEmpty(); p = p->parentItem()) {
        if (!p->objectName().isEmpty()) ctx = "#" + p->objectName();
        else {
            const QVariant v = p->property("text");
            if (v.isValid() && !v.toString().isEmpty() && v.toString().size() < 30) ctx = "in '" + v.toString() + "'";
        }
    }
    const QPointF c = centre(i);
    return QString("%1 '%2' %3 @%4,%5").arg(cls(i), t.left(40).replace('\n', ' '), ctx).arg(int(c.x())).arg(int(c.y()));
}
static bool shown(QQuickItem *i)
{
    if (!i->isVisible() || !i->isEnabled() || i->width() < 3 || i->height() < 3 || opacityOf(i) < 0.05) return false;
    const QPointF c = centre(i);
    return c.x() >= 0 && c.y() >= 0 && c.x() < win->width() && c.y() < win->height();
}
static void collect(QQuickItem *i, std::vector<QQuickItem *> &out, const std::function<bool(QQuickItem *)> &want)
{
    if (!i->isVisible()) return;
    if (shown(i) && want(i)) out.push_back(i);
    for (QQuickItem *c : i->childItems()) collect(c, out, want);
}
static QQuickItem *root() { return win->contentItem()->parentItem() ? win->contentItem()->parentItem() : win->contentItem(); }
static std::vector<QQuickItem *> find(const std::function<bool(QQuickItem *)> &want)
{
    std::vector<QQuickItem *> out;
    collect(root(), out, want);
    return out;
}
static std::vector<QQuickItem *> buttons() { return find(clickable); }
static QQuickItem *named(const QString &name)
{
    for (auto *b : buttons()) if (label(b) == name) return b;
    return nullptr;
}
static void mouse(QEvent::Type t, QPointF at, Qt::MouseButton b, Qt::MouseButtons bs)
{
    QMouseEvent e(t, at, at, win->mapToGlobal(at.toPoint()), b, bs, Qt::NoModifier);
    QCoreApplication::sendEvent(win, &e);
}
static void click(QPointF at)
{
    mouse(QEvent::MouseButtonPress, at, Qt::LeftButton, Qt::LeftButton);
    mouse(QEvent::MouseButtonRelease, at, Qt::LeftButton, Qt::NoButton);
}
static void dblclick(QPointF at)
{
    // (as a mouse sends it: press, release, press, the double-click, release)
    click(at);
    mouse(QEvent::MouseButtonPress, at, Qt::LeftButton, Qt::LeftButton);
    mouse(QEvent::MouseButtonDblClick, at, Qt::LeftButton, Qt::LeftButton);
    mouse(QEvent::MouseButtonRelease, at, Qt::LeftButton, Qt::NoButton);
}
static void key(int k, Qt::KeyboardModifiers mods = Qt::NoModifier, const QString &text = QString())
{
    QKeyEvent p(QEvent::KeyPress, k, mods, text);
    QCoreApplication::sendEvent(win, &p);
    QKeyEvent r(QEvent::KeyRelease, k, mods, text);
    QCoreApplication::sendEvent(win, &r);
}
static void type(const QString &s)
{
    for (QChar ch : s) {
        const int k = ch.isDigit() ? Qt::Key_0 + ch.digitValue() : ch == ' ' ? Qt::Key_Space : Qt::Key_A + (ch.toUpper().unicode() - 'A');
        key(k, Qt::NoModifier, QString(ch));
    }
}
static void wheel(QPointF at, int notches, Qt::KeyboardModifiers mods = Qt::NoModifier)
{
    QWheelEvent e(at, win->mapToGlobal(at.toPoint()), QPoint(), QPoint(0, 120 * notches), Qt::NoButton, mods, Qt::NoScrollPhase, false);
    QCoreApplication::sendEvent(win, &e);
}
// what the robot never presses: quitting, uninstalling, updating, going back, restarting
static bool dangerous(const QString &l)
{
    const QString low = l.toLower();
    for (const char *w : {"quit", "uninstall", "remove sluice", "update ready", "an update is ready", " is out", "go back", "restart", "remove everything"})
        if (low.contains(QString::fromUtf8(w))) return true;
    return false;
}
static QVariant startTab;
static void reset_state()
{
    key(Qt::Key_Escape);
    key(Qt::Key_Escape);
    if (startTab.isValid() && win->property("tab") != startTab) win->setProperty("tab", startTab);
    QMetaObject::invokeMethod(win, "applySnapView");
}
static void press_everything()
{
    std::vector<QString> names;
    for (auto *b : buttons()) names.push_back(label(b));
    std::fprintf(stderr, "ROBOT: %zu buttons\n", names.size());
    for (const QString &name : names) {
        steps.push_back([name]() -> int {
            if (dangerous(name)) { std::fprintf(stderr, "ROBOT: skip %s\n", qPrintable(name)); return 0; }
            QQuickItem *hit = named(name);
            if (!hit) { std::fprintf(stderr, "ROBOT: gone %s\n", qPrintable(name)); return 0; }
            std::fprintf(stderr, "ROBOT: click %s\n", qPrintable(name));
            std::set<QString> before;
            for (auto *b : buttons()) before.insert(label(b));
            click(centre(hit));
            // then each button that opened, the opener pressed again before each if it closed
            steps.push_front([before, name]() -> int {
                std::vector<QString> fresh;
                for (auto *b : buttons()) { const QString k = label(b); if (!before.count(k)) fresh.push_back(k); }
                std::deque<std::function<int()>> inner;
                for (const QString &f : fresh) {
                    if (inner.size() >= 30) break;
                    inner.push_back([f, name]() -> int {
                        if (dangerous(f)) { std::fprintf(stderr, "ROBOT:   skip %s\n", qPrintable(f)); return 0; }
                        QQuickItem *hit = named(f);
                        if (!hit) {
                            if (QQuickItem *opener = named(name)) click(centre(opener));
                            QCoreApplication::processEvents();
                            hit = named(f);
                        }
                        if (!hit) { std::fprintf(stderr, "ROBOT:   gone %s\n", qPrintable(f)); return 0; }
                        std::fprintf(stderr, "ROBOT:   click %s\n", qPrintable(f));
                        click(centre(hit));
                        return pace(130);
                    });
                }
                inner.push_back([]() -> int { reset_state(); return pace(140); });
                for (auto it = inner.rbegin(); it != inner.rend(); ++it) steps.push_front(*it);
                return 0;
            });
            return pace(180);
        });
    }
}
static void type_everywhere()
{
    steps.push_back([]() -> int {
        auto fields = find([](QQuickItem *i) { return cls(i).contains("TextField") || cls(i).contains("TextInput"); });
        std::fprintf(stderr, "ROBOT: %zu text fields\n", fields.size());
        for (auto *t : fields) {
            std::fprintf(stderr, "ROBOT: type into %s\n", qPrintable(label(t)));
            click(centre(t));
            type("robot 7");
            key(Qt::Key_Return, Qt::NoModifier, "\r");
            QCoreApplication::processEvents();
        }
        return 400;
    });
    steps.push_back([]() -> int { reset_state(); return pace(140); });
}
static QString ask_window(const char *code);
static void slide_everything()
{
    steps.push_back([]() -> int {
        // (while the On air panel is open, only its own: the others are behind it)
        const bool over = !find([](QQuickItem *i) { return cls(i) == "OnAirPanel"; }).empty();
        auto sliders = find([over](QQuickItem *i) {
            if (cls(i) != "PlainSlider" || !i->isEnabled()) return false;
            for (QQuickItem *p = i->parentItem(); p; p = p->parentItem()) if (cls(p) == "OnAirPanel") return true;
            return !over;
        });
        std::fprintf(stderr, "ROBOT: %zu sliders\n", sliders.size());
        for (auto *s : sliders) {
            // the wheel over a slider not chosen scrolls the panel and leaves the value (0.16.0-beta.2)
            const double v0 = s->property("value").toDouble();
            win->contentItem()->forceActiveFocus();
            wheel(centre(s), 3);
            QCoreApplication::processEvents();
            check("wheel-leaves-an-unchosen-slider", std::abs(s->property("value").toDouble() - v0) < 1e-9, label(s));
            if (!shown(s)) continue;   // (the wheel scrolled it away)
            const double w = s->width();
            const QPointF a = s->mapToScene(QPointF(w * 0.2, s->height() / 2)), b = s->mapToScene(QPointF(w * 0.8, s->height() / 2));
            mouse(QEvent::MouseButtonPress, a, Qt::LeftButton, Qt::LeftButton);
            for (int k = 1; k <= 10; k++) mouse(QEvent::MouseMove, a + (b - a) * (k / 10.0), Qt::NoButton, Qt::LeftButton);
            mouse(QEvent::MouseButtonRelease, b, Qt::LeftButton, Qt::NoButton);
            QCoreApplication::processEvents();
            const double v1 = s->property("value").toDouble(), from = s->property("from").toDouble(), to = s->property("to").toDouble();
            std::fprintf(stderr, "ROBOT: slide %s: %.3f -> %.3f\n", qPrintable(label(s)), v0, v1);
            // (the demo has no OBS behind its sources, so theirs go back)
            if (!s->property("bare").toBool()) check("a-slider-goes-where-it-is-dragged", std::abs((v1 - from) / (to - from) - 0.8) < 0.06, label(s));
        }
        return 400;
    });
}
// (0.16.0-beta.10) every level slider: the wheel, a double-click (100%), typing its number, a drag; it does not jump to where it
// is pressed, and moved together the other one follows
static void faders()
{
    steps.push_back([]() -> int {
        auto all = find([](QQuickItem *i) { return cls(i) == "Fader"; });
        std::fprintf(stderr, "ROBOT: %zu faders\n", all.size());
        check("there-are-faders", all.size() >= 10, QString::number(all.size()));
        std::deque<std::function<int()>> inner;
        for (auto *f : all) {
            QPointer<QQuickItem> p(f);
            const QString n = f->objectName(), channel = f->property("channel").toString(), which = f->property("which").toString();
            const bool up = f->property("upright").toBool();
            auto db = [p]() { return p->property("db").toDouble(); };
            inner.push_back([p, n, channel]() -> int {
                if (!p) return 0;
                std::fprintf(stderr, "ROBOT: fader %s\n", qPrintable(n));
                // (more channels than fit: this one into view)
                ask_window(qPrintable(QStringLiteral("mixerPage.reveal('%1')").arg(channel)));
                mouse(QEvent::MouseMove, centre(p), Qt::NoButton, Qt::NoButton);
                wheel(centre(p), 3);
                wheel(centre(p), -2, Qt::ShiftModifier);
                return pace(600);
            });
            if (!up) inner.push_back([p, n, db]() -> int {
                if (!p) return 0;
                // (0.16.0-beta.12) lying in a list it leaves the wheel to the list until it is chosen
                win->contentItem()->forceActiveFocus();
                const double was = db();
                wheel(centre(p), 3);
                QCoreApplication::processEvents();
                check("the-wheel-scrolls-past-a-level-not-chosen", std::abs(db() - was) < 1e-9, n);
                return pace(100);
            });
            inner.push_back([p, n, db]() -> int {
                if (!p) return 0;
                dblclick(centre(p));
                QCoreApplication::processEvents();
                check("double-click-puts-it-back-at-100", std::abs(db()) < 0.05, n);
                const double was = db();
                const QPointF at = p->mapToScene(QPointF(p->width() * 0.3, p->height() * 0.7));
                click(at);
                QCoreApplication::processEvents();
                check("a-press-does-not-move-it", std::abs(db() - was) < 1e-9, n);
                return pace(450);   // (so the next press is not a double-click)
            });
            inner.push_back([p, n, db, up]() -> int {
                if (!p) return 0;
                const QPointF at = centre(p), step = up ? QPointF(0, -3) : QPointF(3, 0);
                mouse(QEvent::MouseButtonPress, at, Qt::LeftButton, Qt::LeftButton);
                for (int k = 1; k <= 8; k++) mouse(QEvent::MouseMove, at + step * k, Qt::NoButton, Qt::LeftButton);
                check("held-it-shows-and-does-not-save", p->property("shownDb").toDouble() > 0.5 && std::abs(db()) < 0.05, n);
                mouse(QEvent::MouseButtonRelease, at + step * 8, Qt::LeftButton, Qt::NoButton);
                QCoreApplication::processEvents();
                check("dragging-up-raises-it", db() > 0.5, n + QString(" at %1 dB").arg(db()));
                return pace(450);
            });
            inner.push_back([p, n, channel, which]() -> int {
                if (!p) return 0;
                // its number, wherever it stands beside it
                auto numbers = find([&](QQuickItem *i) { return i->objectName() == "number-" + channel + "-" + which; });
                check("it-has-its-number", !numbers.empty(), n);
                for (auto *num : numbers) {
                    dblclick(centre(num));
                    QCoreApplication::processEvents();
                    check("double-click-the-number-types", num->property("editing").toBool(), n);
                    key(Qt::Key_5, Qt::NoModifier, "5");
                    key(Qt::Key_0, Qt::NoModifier, "0");
                    key(Qt::Key_Return, Qt::NoModifier, "\r");
                    QCoreApplication::processEvents();
                    // Enter sets the level and closes the box (0.16.0-beta.2: it opened again at once)
                    check("enter-closes-the-typing-box", !num->property("editing").toBool(), n);
                    check("typed-50-is-50-percent", std::abs(p->property("db").toDouble() + 18.06) < 0.2, n + QString(" at %1 dB").arg(p->property("db").toDouble()));
                }
                reset_state();
                return pace(450);
            });
        }
        for (auto it = inner.rbegin(); it != inner.rend(); ++it) steps.push_front(*it);
        return 0;
    });
}
static QString ask_window(const char *code);
static void special_checks()
{
    steps.push_back([]() -> int {
        // Escape closes Fine-tune (0.16.0-beta.2: it never did)
        if (win->property("tuning").toString() != "") {
            win->contentItem()->forceActiveFocus();
            key(Qt::Key_Escape);
            QCoreApplication::processEvents();
            check("escape-closes-fine-tune", win->property("tuning").toString() == "");
            QMetaObject::invokeMethod(win, "applySnapView");
        }
        // a narrow window's way to Settings and back (0.16.0-beta.2: there was none), from whichever it shows
        if (win->property("layout").toString() == "rows") {
            auto press = []() {
                for (auto *b : buttons()) {
                    if (b->objectName() == "other-tab") {
                        click(centre(b));
                        QCoreApplication::processEvents();
                        return true;
                    }
                }
                return false;
            };
            const int was = win->property("tab").toInt();
            check("rows-have-a-way-to-the-other-tab", press());
            check("rows-reach-the-other-tab", win->property("tab").toInt() == 1 - was);
            check("rows-come-back", press() && win->property("tab").toInt() == was);
        }
        // (0.16.0-beta.18) a channel's effects, each with its switch, and Mute me at the bottom
        auto press_named = [](const char *name) {
            for (auto *b : buttons()) {
                if (b->objectName() == QLatin1String(name)) {
                    click(centre(b));
                    QCoreApplication::processEvents();
                    return true;
                }
            }
            return false;
        };
        if (qEnvironmentVariable("SLUICE_SNAPSHOT_VIEW") == "channel") {
            auto cut = []() { return ask_window("(function() { var e = channelById(selected).effects.find(function(x) { return x.type === 'highpass' }); return !!e && !e.bypass })()"); };
            const QString was = cut();
            check("a-switch-in-the-panel-turns-its-effect", press_named("fx-highpass") && cut() != was, was);
            check("and-back", press_named("fx-highpass") && cut() == was, cut());
            check("lower-while-i-talk-is-the-channels-own", press_named("fx-duck") && ask_window("!!channelById(selected).duck + ' ' + !!settings.duck_music") == "true false");
            press_named("fx-duck");
        }
        if (qEnvironmentVariable("SLUICE_SNAPSHOT_VIEW").isEmpty()) {
            check("mute-me-mutes-everywhere", press_named("mute-me") && ask_window("micMuted") == "true");
            check("and-unmutes", press_named("mute-me") && ask_window("micMuted") == "false");
        }
        // (0.16.0-beta.10) the letters and the icons are there: without its font a button would be empty
        const QString icons = ask_window("Theme.iconFamily + '|' + Theme.textFamily + '|' + Theme.boldFamily");
        check("the-fonts-are-loaded", icons == "Sluice Icons|Sluice Sans|Sluice Sans SemiBold", icons);
        return 200;
    });
}
static void keys()
{
    steps.push_back([]() -> int {
        std::fprintf(stderr, "ROBOT: keys M, B, shift+M, L, Tab x3, ctrl+H x2, ctrl+M x2, F1, Escape, ctrl+K, ctrl+comma\n");
        win->contentItem()->forceActiveFocus();
        ask_window("win.selected = 'game'");
        auto state = []() { return ask_window("isMuted('game', 'monitor') + ' ' + isMuted('game', 'stream') + ' ' + !!channelById('game').linked"); };
        const QStringList was = state().split(' ');
        auto flipped = [](const QString &v) { return v == "true" ? QString("false") : QString("true"); };
        key(Qt::Key_M, Qt::NoModifier, "m");
        key(Qt::Key_B, Qt::NoModifier, "b");
        key(Qt::Key_L, Qt::NoModifier, "l");
        QCoreApplication::processEvents();
        const QStringList now = state().split(' ');
        check("m-b-and-l-act-on-the-chosen-channel", was.size() == 3 && now.size() == 3 && now[0] == flipped(was[0]) && now[1] == flipped(was[1]) && now[2] == flipped(was[2]), was.join(' ') + " -> " + now.join(' ') + ask_window("' (tab ' + tab + ', ' + layout + ', mixing ' + mixing + ', dialogs ' + Theme.openDialogs + ', focus ' + win.activeFocusItem + ', chosen ' + selected + ')'"));
        key(Qt::Key_M, Qt::ShiftModifier, "M");
        QCoreApplication::processEvents();
        check("shift-m-still-mutes-on-stream", state().split(' ').value(1) == was.value(1), state());
        key(Qt::Key_Tab); key(Qt::Key_Tab); key(Qt::Key_Tab);
        key(Qt::Key_H, Qt::ControlModifier); key(Qt::Key_H, Qt::ControlModifier);
        key(Qt::Key_M, Qt::ControlModifier);
        QCoreApplication::processEvents();
        check("ctrl-m-mutes-everywhere", ask_window("micMuted") == "true");
        key(Qt::Key_M, Qt::ControlModifier);
        key(Qt::Key_F1);
        return 300;
    });
    steps.push_back([]() -> int { reset_state(); key(Qt::Key_K, Qt::ControlModifier); return 300; });
    steps.push_back([]() -> int {
        check("ctrl-k-opens-the-search", ask_window("searchBox.visible") == "true");
        // (typing in it types: the letters are not the mixer's keys)
        const QString was = ask_window("isMuted(selected, 'monitor')");
        type("mb");
        check("letters-in-the-search-only-type", ask_window("isMuted(selected, 'monitor')") == was && ask_window("searchBox.query") == "mb", ask_window("searchBox.query"));
        key(Qt::Key_Escape);
        QCoreApplication::processEvents();
        check("escape-closes-the-search", ask_window("searchBox.visible") == "false");
        // every setting is found by its own name, and the search opens the section it is in
        const QString lost = ask_window(
            "(function() { var lost = [], rows = settingsPage.allRows(); if (rows.length < 20) return 'only ' + rows.length + ' settings';"
            " rows.forEach(function(r) { searchBox.all = searchable(); searchBox.query = r.name; var h = searchBox.hits.find(function(x) { return x.kind === 'setting' && x.title === r.name });"
            " if (!h) { lost.push(r.name); return } if (!h.stays) { h.run(); if (tab !== 1 || settingsPage.section !== r.section) lost.push(r.name + ' opened the wrong section') } });"
            " searchBox.query = ''; tab = 0; return lost.join(', ') })()");
        check("the-search-finds-every-setting", lost.isEmpty(), lost);
        const QString nothing = ask_window("(function() { searchBox.query = 'zzqx'; var n = searchBox.hits.length; searchBox.query = 'mute music'; var m = searchBox.hits.length; searchBox.query = ''; return n + ' ' + (m >= 1) })()");
        check("the-search-finds-things-to-do", nothing == "0 true", nothing);
        reset_state();
        key(Qt::Key_Comma, Qt::ControlModifier);
        return 300;
    });
    steps.push_back([]() -> int { reset_state(); return 200; });
}
// (0.16.0-beta.3) a meter whose sound stops falls to empty: it stayed lit, because silence is 0 again and again, which is
// no change, and the fall ran only on a change. A meter of its own, so the demo's sound cannot move it.
static QPointer<QQuickItem> meter;
static void silent_meter()
{
    steps.push_back([]() -> int {
        QQmlEngine *engine = qmlEngine(win->contentItem());
        if (!engine) { check("a-silent-meter-empties", false, "no engine"); return 0; }
        QQmlComponent c(engine);
        // (next to the window's own files, so MeterFall is found)
        c.setData("import QtQuick\nimport Sluice\nMeterFall { width: 80; height: 80; live: 0.6 }", QUrl("qrc:/qt/qml/Sluice/qml/RobotMeter.qml"));
        auto *item = qobject_cast<QQuickItem *>(c.create());
        if (!item) { check("a-silent-meter-empties", false, c.errorString()); return 0; }
        item->setParentItem(win->contentItem());
        meter = item;
        return pace(300);
    });
    steps.push_back([]() -> int {
        if (!meter) return 0;
        check("a-meter-lights-with-sound", meter->property("shown").toDouble() > 0.3,
              QString("shown %1").arg(meter->property("shown").toDouble()));
        meter->setProperty("live", 0.0);
        return pace(5000);   // (a full meter falls in about 3 seconds)
    });
    steps.push_back([]() -> int {
        if (!meter) return 0;
        check("a-silent-meter-empties", meter->property("shown").toDouble() == 0.0,
              QString("shown %1").arg(meter->property("shown").toDouble()));
        meter->deleteLater();
        return 0;
    });
}
// (0.16.0-beta.7) which new apps Sluice places by itself, asks about or leaves alone, with the window's own functions (the
// demo's settings, which are never saved)
static QString ask_window(const char *code)
{
    QQmlExpression e(qmlContext(win), win, QString::fromUtf8(code));
    const QVariant v = e.evaluate();
    return e.hasError() ? "error: " + e.error().toString() : v.toString();
}
static void new_apps()
{
    steps.push_back([]() -> int {
        const auto is = [](const char *name, const char *code, const char *want) {
            const QString got = ask_window(code);
            check(name, got == want, got);
        };
        is("a-desktop-service-without-a-system-channel-is-left-alone",
           "(function() { notice.visible = false; var n = appsPlaced.length, seen = (settings.hints_seen || []).length;"
           " win.channels.forEach(function(c) { if (c.label.toLowerCase() === 'system') edit('remove_channel', [c.id]) });"
           " for (var i = 0; i < 3; i++) askAboutDesktop([['kwin_x11', 'KWin']]);"
           " return (appsPlaced.length - n) + ' ' + ((settings.hints_seen || []).length - seen) + ' ' + notice.visible })()",
           "0 0 false");
        is("a-desktop-service-goes-to-system-once",
           "(function() { var n = appsPlaced.length; edit('add_channel', ['System']);"
           " for (var i = 0; i < 3; i++) { askAboutDesktop([['kwin_x11', 'KWin']]); edit('assign_app', ['kwin_x11', '']) }"
           " var seen = settings.hints_seen; win.channels.forEach(function(c) { if (c.label === 'System') edit('remove_channel', [c.id]) });"
           " return (appsPlaced.length - n) + ' ' + (seen.indexOf('placed-app:kwin_x11') >= 0) + ' ' + (seen.indexOf('desktop-service:kwin_x11') >= 0) })()",
           "1 true true");
        is("a-wine-helper-is-not-asked-about",
           "(function() { askAboutDesktop([['svchost.exe', 'svchost.exe']]); return String(notice.visible) })()", "false");
        is("a-new-app-is-asked-about-only-where-you-can-see-it",
           "(function() { win.visible = false; askAboutDesktop([['robotapp', 'Robot App']]); var hidden = notice.visible;"
           " win.visible = true; askAboutDesktop([['robotapp', 'Robot App']]); var shown = notice.visible; notice.visible = false;"
           " return hidden + ' ' + shown })()", "false true");
        is("a-very-quiet-microphone-is-not-a-silent-one", "noSound(-100) + ' ' + noSound(-90)", "false true");
        // (0.16.0-beta.10) a game from Epic, Lutris or Bottles plays under its program's name and is known by it
        is("a-launchers-game-is-known-by-its-program",
           "(function() { var was = appAliases; appAliases = { 'rocketleague.exe': 'epic:sugar' }; edit('assign_app', ['epic:sugar', 'game']);"
           " var on = onAChannel('RocketLeague.exe', 'RocketLeague.exe'), other = onAChannel('else.exe', 'else.exe'); edit('assign_app', ['epic:sugar', '']); appAliases = was;"
           " return on + ' ' + other })()", "true false");
        // the microphone's three mutes are apart, and nothing moves under "muted everywhere"
        is("the-mics-three-mutes-are-apart",
           "(function() { setMicMuted(false); var m = micChannel.id, now = function() { var x = micChannel.mutes; return [!!x.monitor, !!x.stream, !!x.chat].join() }, was = now(), out = [];"
           " setMuted(m, 'monitor', true); setMuted(m, 'stream', false); setMuted(m, 'chat', true); out.push(now()); setMuted(m, 'chat', false); setMuted(m, 'stream', true); out.push(now());"
           " setMicMuted(true); setMuted(m, 'stream', false); out.push(now()); setMicMuted(false); setMuted(m, 'stream', false);"
           " return out.join(' ') })()", "true,false,true true,true,false true,true,false");
        // (0.16.0-beta.12) a second microphone is silenced by Mute me everywhere as well, and its strip says so; what an output
        // plays is no microphone
        is("a-second-microphone-shows-muted-everywhere",
           "(function() { setMuted('game', 'stream', false); edit('set_devices', ['music', ['alsa_input.guest']]); edit('set_devices', ['game', ['alsa_output.x.monitor']]); setMicMuted(true);"
           " var out = isMuted('music', 'stream') + ' ' + stripInfo('music').locked + ' ' + isMuted('game', 'stream') + ' ' + stripInfo('game').locked;"
           " setMicMuted(false); edit('set_devices', ['music', []]); edit('set_devices', ['game', []]); return out })()", "true true false false");
        // the channel's menu knows the channel as it is now, not as it was when it opened
        is("the-menu-follows-its-channel",
           "(function() { var c = channelById('music'); cardMenu.asked = c; var was = cardMenu.channel.linked; mixer.set_linked('music', !was); var now = cardMenu.channel.linked;"
           " mixer.set_linked('music', was); return (now === !was) + ' ' + (cardMenu.channel.linked === was) })()", "true true");
        // a game typed by its name is the game, and OBS stays out
        is("a-game-typed-by-its-name-is-the-game",
           "(function() { addSheetItem.start(); addSheetItem.findText(\"Baldur's Gate 3\"); addSheetItem.findText('obs'); addSheetItem.findText('mytool');"
           " var out = addSheetItem.chosen.join(); addSheetItem.close(); return out })()", "steam:1086940,mytool");
        // (0.16.0-beta.13) Mic without a microphone says so, and is itself again with one
        is("mic-without-a-microphone-says-so",
           "(function() { var had = win.channels.map(function(c) { return [c.id, c.devices || []] });"
           // (the robot may have put a microphone on another channel by now, which then is yours: only Mic has one here)
           " had.forEach(function(d) { edit('set_devices', [d[0], []]) }); var out = stripInfo('mic').sub + ' ' + !!stripInfo('mic').empty;"
           " edit('set_devices', ['mic', ['']]); out += ' ' + !!stripInfo('mic').empty;"
           " had.forEach(function(d) { edit('set_devices', d) }); return out })()", "No microphone true false");
        // no sound is said across the top, and goes when the sound is back
        is("no-sound-is-said-across-the-top",
           "(function() { var was = engineLive; demoStopped = true; engineLive = { running: false }; stoppedShown = true; var on = bannerHeight > 0; engineLive = was; demoStopped = false;"
           " return on + ' ' + bannerHeight })()", "true 0");
        // closing one dialog gives the keys back to the one under it
        is("a-dialog-under-another-gets-the-keys-back",
           "(function() { dialogs.openRename(channelById('music')); say('robot'); var two = Theme.openDialogs; textDialog.close(); var one = Theme.openDialogs, f = win.activeFocusItem;"
           " while (f && f !== dialogs) f = f.parent; var inside = f === dialogs; Theme.openStack[0].close(); return two + ' ' + one + ' ' + inside + ' ' + Theme.openDialogs })()", "2 1 true 0");
        return pace(300);
    });
}
// (0.16.0-beta.13) a name that is cut short is shown whole while the mouse rests on it, and goes when the mouse does
static void whole_names()
{
    steps.push_back([]() -> int {
        ask_window("(function() { edit('rename_channel', ['game', 'A channel with a rather long name']); return '' })()");
        return pace(400);
    });
    steps.push_back([]() -> int {
        QQuickItem *cut = nullptr;
        for (auto *i : find([](QQuickItem *i) { return i->property("text").toString().startsWith("A channel with a rather") && i->property("truncated").toBool(); })) { cut = i; break; }
        check("a-long-name-is-cut-short", cut != nullptr);
        if (!cut) return 0;
        mouse(QEvent::MouseMove, QPointF(3, 3), Qt::NoButton, Qt::NoButton);
        mouse(QEvent::MouseMove, centre(cut), Qt::NoButton, Qt::NoButton);
        return pace(900);
    });
    steps.push_back([]() -> int {
        const QString got = ask_window("(tipBox.visible ? Theme.tip : 'no tip')");
        check("resting-on-it-shows-it-whole", got.startsWith("A channel with a rather"), got);
        mouse(QEvent::MouseMove, QPointF(3, 3), Qt::NoButton, Qt::NoButton);
        return pace(300);
    });
    steps.push_back([]() -> int {
        const QString got = ask_window("String(tipBox.visible)");
        check("and-it-goes-with-the-mouse", got == "false", got);
        ask_window("(function() { edit('rename_channel', ['game', 'Game']); return '' })()");
        return pace(200);
    });
}
void start();
}  // namespace robot

extern "C" void sluice_test_robot(void *app)
{
    QTimer::singleShot(1800, static_cast<QApplication *>(app), []() {
        for (QWindow *w : QGuiApplication::topLevelWindows()) {
            auto *quick = qobject_cast<QQuickWindow *>(w);
            if (quick && quick->isVisible() && quick->contentItem()) { robot::win = quick; break; }
        }
        if (!robot::win) { std::fprintf(stderr, "ROBOT: no window\n"); QCoreApplication::exit(1); return; }
        // the view asked for (SLUICE_SNAPSHOT_VIEW) first
        QMetaObject::invokeMethod(robot::win, "applySnapView");
        QTimer::singleShot(700, [] { robot::start(); });
    });
}

void robot::start()
{
    {
        robot::startTab = robot::win->property("tab");
        // SLUICE_ROBOT_DO: what to do, of buttons, typing, sliders, faders and keys (all of them when it is not set)
        const QString todo = qEnvironmentVariable("SLUICE_ROBOT_DO", "buttons,typing,sliders,faders,keys");
        robot::special_checks();
        if (todo.contains("buttons")) robot::press_everything();
        if (todo.contains("typing")) robot::type_everywhere();
        if (todo.contains("sliders")) robot::slide_everything();
        if (todo.contains("faders")) { robot::silent_meter(); robot::new_apps(); if (!qEnvironmentVariableIsSet("SLUICE_SNAPSHOT_VIEW") || qEnvironmentVariable("SLUICE_SNAPSHOT_VIEW").isEmpty()) robot::whole_names(); robot::faders(); }
        if (todo.contains("keys")) robot::keys();
        robot::run();
    }
}
