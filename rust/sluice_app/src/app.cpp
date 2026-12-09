// SPDX-License-Identifier: GPL-3.0-or-later
// The application object: a full Qt application (with Qt Widgets), so the tray icon works on every desktop that has a tray
// (Qt's platform module needs it where there is no native tray of its own). The window itself is Qt Quick.
#include <QApplication>
#include <QFile>
#include <QIcon>
#include <QSize>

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
