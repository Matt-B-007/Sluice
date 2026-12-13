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
#include <QSGRendererInterface>
#include <QOffscreenSurface>
#include <QOpenGLContext>
#include <QOpenGLFunctions>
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
    // Which graphics card draws (0.15.0-beta.25: a computer with two, AMD and NVIDIA, did not say which). Asked of a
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

// The Glass look's frost (0.15.0-beta.24): the background picture, softly blurred, made once and kept in Sluice's cache
// folder (it was the picture read 120 pixels wide and stretched, which came out muddy). Three box blurs one after another
// are close to a Gaussian blur; at 480 pixels wide they take a few milliseconds. Returns the cached file's path, or "" if
// the picture cannot be read.
static void box_blur(QImage &img, int r)
{
    if (r < 1) {
        return;
    }
    const int w = img.width(), h = img.height();
    auto pass = [&](bool horizontal) {
        const int lines = horizontal ? h : w, len = horizontal ? w : h;
        for (int l = 0; l < lines; ++l) {
            std::vector<QRgb> line(len);
            for (int i = 0; i < len; ++i) {
                line[i] = horizontal ? reinterpret_cast<QRgb *>(img.scanLine(l))[i] : reinterpret_cast<QRgb *>(img.scanLine(i))[l];
            }
            std::vector<int> acc(4 * (len + 1), 0);
            for (int i = 0; i < len; ++i) {
                const QRgb p = line[i];
                acc[4 * (i + 1) + 0] = acc[4 * i + 0] + qRed(p);
                acc[4 * (i + 1) + 1] = acc[4 * i + 1] + qGreen(p);
                acc[4 * (i + 1) + 2] = acc[4 * i + 2] + qBlue(p);
                acc[4 * (i + 1) + 3] = acc[4 * i + 3] + qAlpha(p);
            }
            for (int i = 0; i < len; ++i) {
                const int a = std::max(0, i - r), z = std::min(len - 1, i + r), n = z - a + 1;
                int v[4];
                for (int c = 0; c < 4; ++c) {
                    v[c] = (acc[4 * (z + 1) + c] - acc[4 * a + c]) / n;
                }
                const QRgb out = qRgba(v[0], v[1], v[2], v[3]);
                if (horizontal) {
                    reinterpret_cast<QRgb *>(img.scanLine(l))[i] = out;
                } else {
                    reinterpret_cast<QRgb *>(img.scanLine(i))[l] = out;
                }
            }
        }
    };
    for (int k = 0; k < 3; ++k) {
        pass(true);
        pass(false);
    }
}

extern "C" const char *sluice_frost_picture(const char *source, int radius)
{
    static std::string text;
    const QString src = QString::fromUtf8(source);
    const QFileInfo info(src);
    if (!info.isFile()) {
        text.clear();
        return text.c_str();
    }
    QString cache = qEnvironmentVariable("XDG_CACHE_HOME");
    if (cache.isEmpty()) {
        cache = QDir::homePath() + QStringLiteral("/.cache");
    }
    cache += QStringLiteral("/sluice");
    QDir().mkpath(cache);
    const QString key = QString::number(qHash(info.absoluteFilePath() + QString::number(info.lastModified().toSecsSinceEpoch())), 16);
    const QString out = QStringLiteral("%1/frost-%2-%3.png").arg(cache, key).arg(radius);
    if (!QFileInfo::exists(out)) {
        QImage img(src);
        if (img.isNull()) {
            text.clear();
            return text.c_str();
        }
        img = img.scaledToWidth(480, Qt::SmoothTransformation).convertToFormat(QImage::Format_ARGB32);
        box_blur(img, radius);
        img.save(out);
    }
    text = out.toStdString();
    return text.c_str();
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
