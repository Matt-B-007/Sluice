// SPDX-License-Identifier: GPL-3.0-or-later
// The application object: a full Qt application (with Qt Widgets), so the tray icon works on every desktop that has a tray
// (Qt's platform module needs it where there is no native tray of its own). The window itself is Qt Quick.
#include <cmath>
#include <QApplication>
#include <QFile>
#include <QIcon>
#include <QMargins>
#include <QMouseEvent>
#include <QScreen>
#include <QWindow>
#include <dlfcn.h>
#include <map>
#include <string>
#include <QPointer>
#include <QQuickItem>
#include <QQuickWindow>
#include <QSize>
#include <QTimer>
#include <algorithm>
#include <cstdio>
#include <functional>

static int argc_ = 1;
static char arg0_[] = "sluice";
static char *argv_[] = {arg0_, nullptr};

extern "C" void *sluice_app_new(const char *icon_path)
{
    QApplication::setApplicationName(QStringLiteral("Sluice"));
    QApplication::setOrganizationName(QStringLiteral("Sluice"));
    QApplication::setDesktopFileName(QStringLiteral("sluice"));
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

extern "C" int sluice_app_exec(void *)
{
    return QApplication::exec();
}

extern "C" void sluice_app_quit_on_last_window(void *app, bool quit)
{
    static_cast<QApplication *>(app)->setQuitOnLastWindowClosed(quit);
}

extern "C" const char *sluice_qt_version()
{
    return qVersion();
}

// The drag test (0.15.0-beta.20; tools/test-window.sh): SLUICE_TEST_DRAG=<dial's objectName> drags that dial upward with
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

// KDE's layer-shell for desktop widgets (0.15.0-beta.21; desktop_place.py in the Python window). Wayland does not let an
// ordinary window place itself, and "keep on top" is only a request there. KDE's own panels and widgets use the
// layer-shell protocol: a widget window on the top layer, anchored to the top left of its screen, with margins that say
// where it is. KDE's LayerShellQt library has no C binding, so its functions are looked up by their exported C++ names,
// only on KDE under Wayland and only if every function needed is there; otherwise widgets are ordinary windows.
namespace {
struct LayerShell {
    bool tried = false;
    std::string reason = "not looked for yet";
    void *(*get)(QWindow *) = nullptr;
    void (*setLayer)(void *, int) = nullptr;
    void (*setAnchors)(void *, int) = nullptr;
    void (*setMargins)(void *, const QMargins &) = nullptr;
    void (*setKeyboardInteractivity)(void *, int) = nullptr;
    void (*setExclusiveZone)(void *, int) = nullptr;
    void (*setWantsToBeOnActiveScreen)(void *, bool) = nullptr;
    void (*setActivateOnShow)(void *, bool) = nullptr;
    std::map<std::string, void *> attached;  // the widget window's objectName -> its LayerShellQt::Window

    bool ready()
    {
        if (tried) {
            return get != nullptr;
        }
        tried = true;
        const QByteArray desktop = qgetenv("XDG_CURRENT_DESKTOP").toUpper() + ":" + qgetenv("XDG_SESSION_DESKTOP").toUpper();
        if (QGuiApplication::platformName() != QStringLiteral("wayland") || !desktop.contains("KDE")) {
            reason = "not KDE Plasma under Wayland";
            return false;
        }
        // Only the Qt 6 build (0.15.0-beta.22). The ".so.5" build, and an unversioned name that can point to it, is for Qt 5:
        // loaded into this Qt 6 program it brings Qt 5 in beside it, which can crash. Plasma 6 ships the Qt 6 one.
        void *lib = dlopen("libLayerShellQtInterface.so.6", RTLD_NOW | RTLD_LOCAL);
        if (!lib) {
            reason = "KDE's layer-shell library for Qt 6 (LayerShellQt, libLayerShellQtInterface.so.6) is not installed";
            return false;
        }
        auto need = [&](const char *symbol) { return dlsym(lib, symbol); };
        get = reinterpret_cast<void *(*)(QWindow *)>(need("_ZN12LayerShellQt6Window3getEP7QWindow"));
        setLayer = reinterpret_cast<void (*)(void *, int)>(need("_ZN12LayerShellQt6Window8setLayerENS0_5LayerE"));
        setAnchors = reinterpret_cast<void (*)(void *, int)>(need("_ZN12LayerShellQt6Window10setAnchorsE6QFlagsINS0_6AnchorEE"));
        setMargins = reinterpret_cast<void (*)(void *, const QMargins &)>(need("_ZN12LayerShellQt6Window10setMarginsERK8QMargins"));
        setKeyboardInteractivity = reinterpret_cast<void (*)(void *, int)>(need("_ZN12LayerShellQt6Window24setKeyboardInteractivityENS0_21KeyboardInteractivityE"));
        setExclusiveZone = reinterpret_cast<void (*)(void *, int)>(need("_ZN12LayerShellQt6Window16setExclusiveZoneEi"));
        setWantsToBeOnActiveScreen = reinterpret_cast<void (*)(void *, bool)>(need("_ZN12LayerShellQt6Window26setWantsToBeOnActiveScreenEb"));
        setActivateOnShow = reinterpret_cast<void (*)(void *, bool)>(need("_ZN12LayerShellQt6Window17setActivateOnShowEb"));
        if (!get || !setLayer || !setAnchors || !setMargins) {
            // (say which, so a bug report shows what a new LayerShellQt changed)
            std::string missing;
            if (!get) missing += " Window::get";
            if (!setLayer) missing += " setLayer";
            if (!setAnchors) missing += " setAnchors";
            if (!setMargins) missing += " setMargins";
            get = nullptr;
            reason = "LayerShellQt is missing what Sluice needs:" + missing;
            return false;
        }
        reason = "in use";
        return true;
    }
};
LayerShell shell;

QWindow *window_named(const char *name)
{
    const QString wanted = QString::fromUtf8(name);
    for (QWindow *w : QGuiApplication::allWindows()) {
        if (w->objectName() == wanted) {
            return w;
        }
    }
    return nullptr;
}

QMargins margins_for(QWindow *w, int x, int y)
{
    const QPoint origin = w->screen() ? w->screen()->geometry().topLeft() : QPoint();
    return QMargins(std::max(0, x - origin.x()), std::max(0, y - origin.y()), 0, 0);
}
}  // namespace

// Make a widget window that has not been shown yet a top-layer widget at (x, y). 1 if it is one now, 0 if it stays an
// ordinary window (not KDE under Wayland, no library, or the window was shown already).
extern "C" int sluice_layer_attach(const char *name, int x, int y)
{
    QWindow *w = window_named(name);
    if (!w || w->handle() || !shell.ready()) {
        return 0;
    }
    void *handle = shell.get(w);
    if (!handle) {
        return 0;
    }
    shell.setLayer(handle, 2);       // LayerTop
    shell.setAnchors(handle, 1 | 4); // AnchorTop | AnchorLeft
    if (shell.setKeyboardInteractivity) {
        shell.setKeyboardInteractivity(handle, 0);  // never takes the keyboard from your game
    }
    if (shell.setExclusiveZone) {
        shell.setExclusiveZone(handle, -1);  // never pushes panels or windows aside
    }
    if (shell.setWantsToBeOnActiveScreen) {
        shell.setWantsToBeOnActiveScreen(handle, false);  // stays on its own screen
    }
    if (shell.setActivateOnShow) {
        shell.setActivateOnShow(handle, false);
    }
    shell.setMargins(handle, margins_for(w, x, y));
    shell.attached[name] = handle;
    return 1;
}

// Move a top-layer widget to (x, y) on its screen. 1 if it moved.
extern "C" int sluice_layer_place(const char *name, int x, int y)
{
    auto found = shell.attached.find(name);
    QWindow *w = window_named(name);
    if (found == shell.attached.end() || !w) {
        return 0;
    }
    shell.setMargins(found->second, margins_for(w, x, y));
    return 1;
}

// Whether desktop widgets use the layer-shell, and why not, for the bug report.
extern "C" const char *sluice_layer_status()
{
    shell.ready();
    static std::string line;
    line = shell.get ? "KDE layer-shell (they place themselves and stay on top)" : "ordinary windows (" + shell.reason + ")";
    return line.c_str();
}
