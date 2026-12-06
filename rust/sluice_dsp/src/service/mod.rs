// SPDX-License-Identifier: GPL-3.0-or-later
//! 0.15.0-beta.15: Sluice's service: its inner workings in Rust, under the window. Settings, the control socket (your own
//! user only), app routing, updates and their signatures, the bug report's clean-up, controllers and the OBS connection.
//! It runs inside Sluice's own process (no second program to start, stop or update), with threads of its own where it
//! waits for something (the control socket). The window (Python and Qt, until 0.15.0-beta.16) asks it and shows what it
//! says. The functions here are what Python sees; the work is in the modules.

pub mod control;
pub mod controllers;
pub mod obs;
pub mod pyrules;
pub mod redact;
pub mod routing;
pub mod settings;
pub mod updates;

use pyo3::exceptions::{PyOSError, PyValueError};
use pyo3::prelude::*;
use pyo3::types::PyBytes;
use serde_json::Value;
use std::path::Path;

/// The parts that run in the service (the bug report lists them).
pub const PARTS: [&str; 7] = [
    "settings",
    "control socket",
    "app routing",
    "updates",
    "report clean-up",
    "controllers",
    "OBS",
];

fn parse(text: &str, what: &str) -> PyResult<Value> {
    serde_json::from_str(text)
        .map_err(|e| PyValueError::new_err(format!("{what} is not JSON: {e}")))
}

fn os_err(e: std::io::Error) -> PyErr {
    PyOSError::new_err(e.to_string())
}

fn path_text(p: Option<std::path::PathBuf>) -> Option<String> {
    p.map(|x| x.to_string_lossy().into_owned())
}

// ---------------------------------------------------------------------------------------------- settings
#[pyfunction]
fn settings_check(text: &str, rules: &str) -> PyResult<String> {
    let rules = settings::Rules::from_json(rules).map_err(PyValueError::new_err)?;
    let data = parse(text, "the settings")?;
    Ok(settings::check(&data, &rules).to_string())
}

#[pyfunction]
#[pyo3(signature = (path, text, backups=false, now=None))]
fn settings_save(
    py: Python<'_>,
    path: &str,
    text: &str,
    backups: bool,
    now: Option<f64>,
) -> PyResult<Option<String>> {
    let now = now.unwrap_or_else(settings::now_seconds);
    let (path, text) = (path.to_string(), text.to_string());
    py.detach(move || settings::save(Path::new(&path), &text, backups, now))
        .map_err(os_err)
}

#[pyfunction]
#[pyo3(signature = (config, new_text, now=None, keep=settings::BACKUPS_KEPT))]
fn settings_make_backup(
    config: &str,
    new_text: &str,
    now: Option<f64>,
    keep: usize,
) -> PyResult<Option<String>> {
    let now = now.unwrap_or_else(settings::now_seconds);
    settings::make_backup(Path::new(config), new_text, now, keep)
        .map(path_text)
        .map_err(os_err)
}

#[pyfunction]
#[pyo3(signature = (config, version, now=None))]
fn settings_backup_before(
    config: &str,
    version: &str,
    now: Option<f64>,
) -> PyResult<Option<String>> {
    let now = now.unwrap_or_else(settings::now_seconds);
    settings::backup_before(Path::new(config), version, now)
        .map(path_text)
        .map_err(os_err)
}

#[pyfunction]
fn settings_list_backups(config: &str) -> Vec<String> {
    settings::list_backups(Path::new(config))
        .into_iter()
        .map(|p| p.to_string_lossy().into_owned())
        .collect()
}

// ---------------------------------------------------------------------------------------------- control socket
#[pyclass]
struct ControlListener {
    inner: Option<control::Listener>,
}

impl ControlListener {
    fn it(&self) -> PyResult<&control::Listener> {
        self.inner
            .as_ref()
            .ok_or_else(|| PyOSError::new_err("the control socket is closed"))
    }
}

#[pymethods]
impl ControlListener {
    #[new]
    fn new(path: &str) -> PyResult<Self> {
        Ok(ControlListener {
            inner: Some(control::Listener::open(Path::new(path)).map_err(os_err)?),
        })
    }

    fn notify_fd(&self) -> PyResult<i32> {
        Ok(self.it()?.notify_fd())
    }

    fn take(&self) -> PyResult<Vec<(String, u64, String)>> {
        Ok(self.it()?.take())
    }

    fn reply(&self, id: u64, text: &str) -> PyResult<bool> {
        Ok(self.it()?.reply(id, text))
    }

    fn push_watch(&self, py: Python<'_>, line: &str) -> PyResult<usize> {
        let it = self.it()?;
        let line = line.to_string();
        Ok(py.detach(|| it.push_watch(&line)))
    }

    fn open_ids(&self) -> Vec<u64> {
        self.inner
            .as_ref()
            .map(|l| l.open_ids())
            .unwrap_or_default()
    }

    fn watcher_ids(&self) -> Vec<u64> {
        self.inner
            .as_ref()
            .map(|l| l.watcher_ids())
            .unwrap_or_default()
    }

    #[pyo3(signature = (uid=None))]
    fn pretend_peer_uid(&self, uid: Option<u32>) -> PyResult<()> {
        self.it()?.pretend_peer_uid(uid);
        Ok(())
    }

    fn close(&mut self, py: Python<'_>) {
        if let Some(mut l) = self.inner.take() {
            py.detach(move || l.close());
        }
    }
}

#[pyfunction]
fn peer_uid(fd: i64) -> Option<u32> {
    if fd < 0 || fd > i32::MAX as i64 {
        return None;
    }
    control::peer_uid(fd as i32)
}

// ---------------------------------------------------------------------------------------------- routing
#[pyfunction]
fn routing_connect(outs: Vec<String>, ins: Vec<String>) -> Vec<(String, String)> {
    routing::connect(&outs, &ins).into_iter().collect()
}

#[pyfunction]
fn routing_desired_links(plan: &str) -> PyResult<(Vec<(String, String)>, bool)> {
    let (links, missing) = routing::desired_links(&parse(plan, "the link plan")?);
    Ok((links.into_iter().collect(), missing))
}

#[pyfunction]
fn routing_plan(world: &str, state: &str, streams: &str, now: f64) -> PyResult<String> {
    let world = routing::World::from_json(&parse(world, "the routing world")?);
    let state = parse(state, "the routing state")?;
    let streams = parse(streams, "the streams")?;
    let list = streams.as_array().cloned().unwrap_or_default();
    Ok(routing::plan(&world, &state, &list, now).to_string())
}

#[pyfunction]
fn routing_record(state: &str, results: &str, now: f64) -> PyResult<String> {
    let state = parse(state, "the routing state")?;
    let results = parse(results, "the move results")?;
    Ok(routing::record_moves(
        &state,
        results.as_array().map(|a| a.as_slice()).unwrap_or(&[]),
        now,
    )
    .to_string())
}

// ---------------------------------------------------------------------------------------------- updates
#[pyfunction]
fn parse_version(text: &str) -> Vec<u64> {
    updates::parse_version(text)
}

#[pyfunction]
fn version_key(text: &str) -> Vec<u64> {
    updates::version_key(text)
}

#[pyfunction]
fn is_prerelease(text: &str) -> bool {
    updates::is_prerelease(text)
}

#[pyfunction]
fn is_newer(latest: &str, current: &str) -> bool {
    updates::is_newer(latest, current)
}

#[pyfunction]
fn pick_release(releases: &str, channel: &str) -> PyResult<Option<usize>> {
    Ok(updates::pick_release(
        &parse(releases, "the releases")?,
        channel,
    ))
}

#[pyfunction]
fn find_assets(release: &str) -> PyResult<(String, String)> {
    Ok(updates::find_assets(&parse(release, "the release")?))
}

#[pyfunction]
fn find_signature(release: &str, checksum_url: &str) -> PyResult<String> {
    Ok(updates::find_signature(
        &parse(release, "the release")?,
        checksum_url,
    ))
}

#[pyfunction]
fn sha256_file(py: Python<'_>, path: &str) -> PyResult<String> {
    let path = path.to_string();
    py.detach(move || updates::sha256_of(Path::new(&path)))
        .map_err(os_err)
}

#[pyfunction]
fn parse_checksum(text: &str, filename: &str) -> String {
    updates::parse_checksum(text, filename)
}

/// A trusted key from Python: (name, key id, key)
type KeyFromPython = (String, Vec<u8>, Vec<u8>);

/// Check data against a minisign signature. ``trusted``: [(name, key id, key)] (default: Sluice's two keys). Returns the
/// key's name; a ValueError says what is wrong.
#[pyfunction]
#[pyo3(signature = (data, signature_file, trusted=None))]
fn minisign_verify(
    data: &[u8],
    signature_file: &str,
    trusted: Option<Vec<KeyFromPython>>,
) -> PyResult<String> {
    let keys = match trusted {
        None => updates::sluice_keys(),
        Some(list) => list
            .into_iter()
            .filter_map(|(name, id, key)| {
                Some(updates::PublicKey {
                    name,
                    key_id: id.try_into().ok()?,
                    key: key.try_into().ok()?,
                })
            })
            .collect(),
    };
    updates::verify(data, signature_file, &keys).map_err(PyValueError::new_err)
}

// ---------------------------------------------------------------------------------------------- report
#[pyfunction]
fn anonymize(py: Python<'_>, text: &str, home: &str, user: &str, host: &str) -> String {
    let (t, h, u, n) = (
        text.to_string(),
        home.to_string(),
        user.to_string(),
        host.to_string(),
    );
    py.detach(move || redact::anonymize(&t, &h, &u, &n))
}

// ---------------------------------------------------------------------------------------------- controllers
#[pyclass]
#[derive(Default)]
struct MidiParser {
    inner: controllers::MidiParser,
}

#[pymethods]
impl MidiParser {
    #[new]
    fn new() -> Self {
        MidiParser::default()
    }

    fn feed(&mut self, data: &[u8]) -> Vec<(String, u8, u8, u8)> {
        self.inner.feed(data)
    }
}

#[pyfunction]
fn midi_fader_to_db(value: i64) -> f64 {
    controllers::fader_to_db(value)
}

#[pyfunction]
fn midi_encoder_delta(value: i64) -> i64 {
    controllers::encoder_delta(value)
}

#[pyfunction]
fn midi_request_for(binding: &str, kind: &str, value: i64) -> PyResult<Option<String>> {
    Ok(
        controllers::request_for(&parse(binding, "the binding")?, kind, value)
            .map(|v| v.to_string()),
    )
}

// ---------------------------------------------------------------------------------------------- OBS
#[pyfunction]
fn obs_auth_string(password: &str, salt: &str, challenge: &str) -> String {
    obs::auth_string(password, salt, challenge)
}

#[pyfunction]
fn obs_accept_key(key: &str) -> String {
    obs::accept_key(key)
}

#[pyfunction]
fn obs_check_handshake(reply: &[u8], key: &str) -> Option<String> {
    obs::check_handshake(reply, key)
}

#[pyfunction]
fn obs_encode_frame<'py>(
    py: Python<'py>,
    opcode: u8,
    payload: &[u8],
    mask: &[u8],
) -> Bound<'py, PyBytes> {
    PyBytes::new(py, &obs::encode_frame(opcode, payload, mask))
}

#[pyclass]
#[derive(Default)]
struct ObsFrameReader {
    inner: obs::FrameReader,
}

#[pymethods]
impl ObsFrameReader {
    #[new]
    fn new() -> Self {
        ObsFrameReader::default()
    }

    #[getter]
    fn error(&self) -> String {
        self.inner.error.clone()
    }

    fn feed<'py>(&mut self, py: Python<'py>, data: &[u8]) -> Vec<(u8, Bound<'py, PyBytes>)> {
        self.inner
            .feed(data)
            .into_iter()
            .map(|(op, p)| (op, PyBytes::new(py, &p)))
            .collect()
    }
}

pub fn register(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add("SERVICE_PARTS", PARTS.to_vec())?;
    m.add_function(wrap_pyfunction!(settings_check, m)?)?;
    m.add_function(wrap_pyfunction!(settings_save, m)?)?;
    m.add_function(wrap_pyfunction!(settings_make_backup, m)?)?;
    m.add_function(wrap_pyfunction!(settings_backup_before, m)?)?;
    m.add_function(wrap_pyfunction!(settings_list_backups, m)?)?;
    m.add_class::<ControlListener>()?;
    m.add_function(wrap_pyfunction!(peer_uid, m)?)?;
    m.add_function(wrap_pyfunction!(routing_connect, m)?)?;
    m.add_function(wrap_pyfunction!(routing_desired_links, m)?)?;
    m.add_function(wrap_pyfunction!(routing_plan, m)?)?;
    m.add_function(wrap_pyfunction!(routing_record, m)?)?;
    m.add_function(wrap_pyfunction!(parse_version, m)?)?;
    m.add_function(wrap_pyfunction!(version_key, m)?)?;
    m.add_function(wrap_pyfunction!(is_prerelease, m)?)?;
    m.add_function(wrap_pyfunction!(is_newer, m)?)?;
    m.add_function(wrap_pyfunction!(pick_release, m)?)?;
    m.add_function(wrap_pyfunction!(find_assets, m)?)?;
    m.add_function(wrap_pyfunction!(find_signature, m)?)?;
    m.add_function(wrap_pyfunction!(sha256_file, m)?)?;
    m.add_function(wrap_pyfunction!(parse_checksum, m)?)?;
    m.add_function(wrap_pyfunction!(minisign_verify, m)?)?;
    m.add_function(wrap_pyfunction!(anonymize, m)?)?;
    m.add_class::<MidiParser>()?;
    m.add_function(wrap_pyfunction!(midi_fader_to_db, m)?)?;
    m.add_function(wrap_pyfunction!(midi_encoder_delta, m)?)?;
    m.add_function(wrap_pyfunction!(midi_request_for, m)?)?;
    m.add_function(wrap_pyfunction!(obs_auth_string, m)?)?;
    m.add_function(wrap_pyfunction!(obs_accept_key, m)?)?;
    m.add_function(wrap_pyfunction!(obs_check_handshake, m)?)?;
    m.add_function(wrap_pyfunction!(obs_encode_frame, m)?)?;
    m.add_class::<ObsFrameReader>()?;
    Ok(())
}
