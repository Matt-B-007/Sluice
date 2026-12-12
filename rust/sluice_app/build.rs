// SPDX-License-Identifier: GPL-3.0-or-later
//! Builds the QML module "Sluice" (the window's QML files) and the Rust objects it uses, against the system's Qt 6
//! (qmake6 is found on the PATH, or set QMAKE).
use cxx_qt_build::{CxxQtBuilder, QmlFile, QmlModule};

const QML: &[&str] = &[
    "qml/Main.qml",
    "qml/Theme.qml",
    "qml/Backdrop.qml",
    "qml/Panel.qml",
    "qml/HudButton.qml",
    "qml/RoundButton.qml",
    "qml/Dial.qml",
    "qml/MicRing.qml",
    "qml/ChainModule.qml",
    "qml/VoiceChain.qml",
    "qml/ChannelCard.qml",
    "qml/OutputBlock.qml",
    "qml/TopBar.qml",
    "qml/SettingsWindow.qml",
    "qml/SettingsPlain.qml",
    "qml/LookCard.qml",
    "qml/SluiceDialog.qml",
    "qml/EffectsWindow.qml",
    "qml/ChannelDialogs.qml",
    "qml/OnAirPanel.qml",
    "qml/Tour.qml",
    "qml/WhatsNew.qml",
    "qml/DesktopWidget.qml",
    "qml/ReportDialog.qml",
    "qml/ControllersDialog.qml",
    "qml/TextDialog.qml",
    "qml/UninstallDialog.qml",
    "qml/MeasureDialog.qml",
    "qml/AppSetupDialog.qml",
    "qml/Readout.qml",
    "qml/ReadoutGallery.qml",
    "qml/HelpPanel.qml",
    "qml/SluiceSwitch.qml",
    "qml/SluiceCheck.qml",
    "qml/SluiceCombo.qml",
];

fn sluice_version() -> String {
    // the version Sluice says it is (sluice/__init__.py), so the window shows the same one
    let init = std::fs::read_to_string("../../sluice/__init__.py").unwrap_or_default();
    init.lines()
        .find_map(|l| {
            l.strip_prefix("__version__ = \"")
                .and_then(|r| r.strip_suffix('"'))
                .map(str::to_owned)
        })
        .unwrap_or_else(|| std::env::var("CARGO_PKG_VERSION").unwrap_or_default())
}

fn main() {
    println!("cargo:rustc-env=SLUICE_VERSION={}", sluice_version());
    // (set only by rust/sluice_cli, for the parts of engine.rs only it uses)
    println!("cargo:rustc-check-cfg=cfg(sluice_cli)");
    println!("cargo:rerun-if-changed=../../sluice/__init__.py");
    let mut module = QmlModule::new("Sluice");
    for file in QML {
        module = module.qml_file(QmlFile::from(*file).singleton(file.ends_with("Theme.qml")));
    }
    CxxQtBuilder::new_qml_module(module)
        .qt_module("Quick")
        .qt_module("Gui")
        .qt_module("Widgets")
        .cpp_file("src/app.cpp")
        .files(["src/mixer.rs"])
        // loaded at run time: the tray (Qt.labs.platform), so Sluice runs where that module is missing
        .qrc_resources(["qml/Tray.qml", "qml/qmldir"])
        .build();
    println!("cargo:rerun-if-changed=qml/qmldir");
    println!("cargo:rerun-if-changed=qml/Tray.qml");
    for file in QML {
        println!("cargo:rerun-if-changed={file}");
    }
}
