// SPDX-License-Identifier: GPL-3.0-or-later
//! 0.15.0: Sluice's sound, straight through PipeWire (a "filter" node named "sluice"), with no JACK library in between. It
//! does what jack_io.rs did in 0.14: the ports (one stereo pair per channel and per output), the block callback, the
//! measuring of how long each block takes and whose dropouts they are, and the switch between the Rust graph (no Python in
//! the audio path) and the Python one.
//!
//! The node's ports are added and removed while it runs; the process callback runs on PipeWire's real-time thread and never
//! waits for a lock it does not get at once (a block it cannot take is silence, as in 0.14).

use numpy::{PyArray2, PyArrayMethods, PyReadonlyArray2, PyUntypedArrayMethods};
use pipewire as pw;
use pw::spa::sys as spa_sys;
use pw::sys as pw_sys;
use pyo3::exceptions::{PyRuntimeError, PyValueError};
use pyo3::prelude::*;
use pyo3::types::PyDict;
use std::collections::BTreeMap;
use std::ffi::{c_void, CStr, CString};
use std::os::raw::c_char;
use std::ptr;
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::{Arc, Mutex};
use std::time::Instant;

use crate::graph::GraphCore;
use crate::NativeGraph;

const SLOW_BLOCK: f64 = 0.7; // a block that used more than this share of its time counts as Sluice running late
const RECENT: usize = 8; // the last blocks remembered for deciding whose dropout it was
const MAX_FRAMES: usize = 8192;

/// A port's data pointer from pw_filter_add_port (only used under the rules above).
#[derive(Clone, Copy)]
struct PortPtr(*mut c_void);
unsafe impl Send for PortPtr {}
unsafe impl Sync for PortPtr {}

#[derive(Default)]
struct Ports {
    inputs: BTreeMap<String, (PortPtr, PortPtr)>,
    outputs: BTreeMap<String, (PortPtr, PortPtr)>,
}

struct Shared {
    ports: Mutex<Ports>,
    callback: Mutex<Option<Py<PyAny>>>,
    error: Mutex<String>,
    epoch: Instant,
    period_ns: AtomicU64,
    sample_rate: AtomicU64,
    blocksize: AtomicU64,
    xruns: AtomicU64,
    xruns_ours: AtomicU64,
    last_xrun_clock: AtomicU64,
    busy_sum_ns: AtomicU64,
    busy_peak_ns: AtomicU64,
    blocks: AtomicU64,
    recent_start_ns: [AtomicU64; RECENT],
    recent_busy_ns: [AtomicU64; RECENT],
    block_index: AtomicU64,
    wait_ns: AtomicU64,
    wait_sum_ns: AtomicU64,
    wait_peak_ns: AtomicU64,
    peak_block_wait_ns: AtomicU64,
    wait_blocks_seen: AtomicU64,
    native: Mutex<Option<Arc<Mutex<GraphCore>>>>,
    native_on: AtomicBool,
    native_blocks: AtomicU64,
    running: AtomicBool,
    state: Mutex<String>,
}

impl Shared {
    fn now_ns(&self) -> u64 {
        self.epoch.elapsed().as_nanos() as u64
    }
    fn set_error(&self, message: String) {
        if let Ok(mut e) = self.error.lock() {
            *e = message;
        }
    }
}

/// What the C callbacks get as their data pointer.
struct FilterData {
    shared: Arc<Shared>,
    zeros: Vec<f32>,
}

unsafe fn dsp_buffer<'a>(port: PortPtr, frames: usize) -> Option<&'a mut [f32]> {
    let buf = pw_sys::pw_filter_get_dsp_buffer(port.0, frames as u32) as *mut f32;
    if buf.is_null() {
        None
    } else {
        Some(std::slice::from_raw_parts_mut(buf, frames))
    }
}

fn run_native(shared: &Shared, ports: &Ports, frames: usize, zeros: &[f32]) -> bool {
    let core = match shared.native.lock() {
        Ok(n) => match n.as_ref() {
            Some(core) => core.clone(),
            None => return false,
        },
        Err(_) => return false,
    };
    let mut graph = core.lock().unwrap_or_else(|e| e.into_inner());
    graph.process(frames, |id| {
        ports.inputs.get(id).map(|(l, r)| unsafe {
            let l = dsp_buffer(*l, frames)
                .map(|s| &*s)
                .unwrap_or(&zeros[..frames]);
            let r = dsp_buffer(*r, frames)
                .map(|s| &*s)
                .unwrap_or(&zeros[..frames]);
            (l, r)
        })
    });
    for (id, (l, r)) in ports.outputs.iter() {
        let source = if let Some(mix) = graph.mixes.iter().find(|m| &m.id == id) {
            Some(&mix.out)
        } else if let Some(cid) = id.strip_prefix("solo_") {
            graph
                .channels
                .iter()
                .find(|c| c.id == cid && c.solo_gain.is_some())
                .map(|c| &c.solo_out)
        } else {
            None
        };
        for (side, port) in [l, r].into_iter().enumerate() {
            if let Some(out) = unsafe { dsp_buffer(*port, frames) } {
                match source {
                    Some(buf) => {
                        for (i, o) in out.iter_mut().enumerate() {
                            *o = buf[side].get(i).copied().unwrap_or(0.0);
                        }
                    }
                    None => out.fill(0.0),
                }
            }
        }
    }
    shared.native_blocks.fetch_add(1, Ordering::Relaxed);
    true
}

fn run_python(shared: &Shared, ports: &Ports, frames: usize, start: u64) -> PyResult<()> {
    Python::attach(|py| {
        shared
            .wait_ns
            .store(shared.now_ns().saturating_sub(start), Ordering::Relaxed);
        let cb = {
            let guard = shared
                .callback
                .lock()
                .map_err(|_| PyRuntimeError::new_err("callback lock poisoned"))?;
            match guard.as_ref() {
                Some(cb) => cb.clone_ref(py),
                None => return Err(PyRuntimeError::new_err("no callback")),
            }
        };
        let inputs = PyDict::new(py);
        for (id, (l, r)) in ports.inputs.iter() {
            let arr = PyArray2::<f32>::zeros(py, [2, frames], false);
            {
                let mut w = unsafe { arr.as_array_mut() };
                for (c, port) in [l, r].into_iter().enumerate() {
                    if let Some(src) = unsafe { dsp_buffer(*port, frames) } {
                        for i in 0..frames {
                            w[[c, i]] = src[i];
                        }
                    }
                }
            }
            inputs.set_item(id, arr)?;
        }
        let result = cb.call1(py, (inputs, frames))?;
        let result = result.bind(py).cast::<PyDict>()?.clone();
        for (id, (l, r)) in ports.outputs.iter() {
            let block = result.get_item(id)?;
            let array: Option<PyReadonlyArray2<f32>> = match block {
                Some(b) => Some(b.extract()?),
                None => None,
            };
            if let Some(a) = array.as_ref() {
                if a.shape()[0] != 2 {
                    return Err(PyValueError::new_err(
                        "a mix block must have shape (2, frames)",
                    ));
                }
            }
            for (side, port) in [l, r].into_iter().enumerate() {
                if let Some(out) = unsafe { dsp_buffer(*port, frames) } {
                    match array.as_ref() {
                        Some(a) => {
                            let v = a.as_array();
                            let n = v.shape()[1];
                            for (i, o) in out.iter_mut().enumerate() {
                                *o = if i < n { v[[side, i]] } else { 0.0 };
                            }
                        }
                        None => out.fill(0.0),
                    }
                }
            }
        }
        Ok(())
    })
}

unsafe extern "C" fn on_process(data: *mut c_void, position: *mut spa_sys::spa_io_position) {
    let fd = &*(data as *const FilterData);
    let s = &fd.shared;
    if position.is_null() {
        return;
    }
    let clock = &(*position).clock;
    let frames = (clock.duration as usize).min(MAX_FRAMES);
    if frames == 0 {
        return;
    }
    let start = s.now_ns();
    let rate = clock.rate.denom.max(1) as u64;
    if s.blocksize.load(Ordering::Relaxed) != frames as u64
        || s.sample_rate.load(Ordering::Relaxed) != rate
    {
        s.blocksize.store(frames as u64, Ordering::Relaxed);
        s.sample_rate.store(rate, Ordering::Relaxed);
        s.period_ns
            .store(frames as u64 * 1_000_000_000 / rate, Ordering::Relaxed);
    }
    // dropouts: PipeWire adds up the time lost to them; any growth since the last block is a new one
    let lost = clock.xrun;
    let before = s.last_xrun_clock.swap(lost, Ordering::Relaxed);
    if lost > before && before != 0 {
        s.xruns.fetch_add(1, Ordering::Relaxed);
        let period = s.period_ns.load(Ordering::Relaxed);
        let mut busy = 0;
        for took in &s.recent_busy_ns {
            busy = busy.max(took.load(Ordering::Relaxed));
        }
        if busy as f64 > SLOW_BLOCK * period as f64 {
            s.xruns_ours.fetch_add(1, Ordering::Relaxed);
        }
    }
    s.wait_ns.store(0, Ordering::Relaxed);
    if let Ok(ports) = s.ports.try_lock() {
        if s.native_on.load(Ordering::Acquire) && run_native(s, &ports, frames, &fd.zeros) {
            // mixed in Rust
        } else if s.callback.lock().map(|c| c.is_some()).unwrap_or(false) {
            if let Err(e) = run_python(s, &ports, frames, start) {
                let text = Python::attach(|py| {
                    format!(
                        "{}: {}",
                        e.get_type(py)
                            .name()
                            .map(|n| n.to_string())
                            .unwrap_or_default(),
                        e.value(py)
                    )
                });
                s.set_error(text);
                for (l, r) in ports.outputs.values() {
                    for port in [l, r] {
                        if let Some(out) = dsp_buffer(*port, frames) {
                            out.fill(0.0);
                        }
                    }
                }
            }
        } else {
            for (l, r) in ports.outputs.values() {
                for port in [l, r] {
                    if let Some(out) = dsp_buffer(*port, frames) {
                        out.fill(0.0);
                    }
                }
            }
        }
    }
    let busy = s.now_ns().saturating_sub(start);
    s.busy_sum_ns.fetch_add(busy, Ordering::Relaxed);
    s.blocks.fetch_add(1, Ordering::Relaxed);
    let wait = s.wait_ns.load(Ordering::Relaxed);
    s.wait_sum_ns.fetch_add(wait, Ordering::Relaxed);
    s.wait_peak_ns.fetch_max(wait, Ordering::Relaxed);
    if s.busy_peak_ns.fetch_max(busy, Ordering::Relaxed) < busy {
        s.peak_block_wait_ns.store(wait, Ordering::Relaxed);
    }
    let slot = (s.block_index.fetch_add(1, Ordering::Relaxed) as usize) % RECENT;
    s.recent_start_ns[slot].store(start, Ordering::Relaxed);
    s.recent_busy_ns[slot].store(busy, Ordering::Relaxed);
}

unsafe extern "C" fn on_state_changed(
    data: *mut c_void,
    _old: pw_sys::pw_filter_state,
    state: pw_sys::pw_filter_state,
    error: *const c_char,
) {
    let fd = &*(data as *const FilterData);
    let name = CStr::from_ptr(pw_sys::pw_filter_state_as_string(state))
        .to_string_lossy()
        .into_owned();
    if let Ok(mut st) = fd.shared.state.lock() {
        *st = name.clone();
    }
    if state == pw_sys::pw_filter_state_PW_FILTER_STATE_ERROR {
        let text = if error.is_null() {
            String::new()
        } else {
            CStr::from_ptr(error).to_string_lossy().into_owned()
        };
        fd.shared.set_error(format!(
            "Audio server shut down: PipeWire stopped Sluice's audio ({text})"
        ));
        fd.shared.running.store(false, Ordering::Release);
    }
}

static EVENTS: pw_sys::pw_filter_events = pw_sys::pw_filter_events {
    version: pw_sys::PW_VERSION_FILTER_EVENTS,
    destroy: None,
    state_changed: Some(on_state_changed),
    io_changed: None,
    param_changed: None,
    add_buffer: None,
    remove_buffer: None,
    process: Some(on_process),
    drained: None,
    command: None,
};

struct Raw {
    thread_loop: *mut pw_sys::pw_thread_loop,
    context: *mut pw_sys::pw_context,
    core: *mut pw_sys::pw_core,
    filter: *mut pw_sys::pw_filter,
    hook: Box<spa_sys::spa_hook>,
    data: *mut FilterData,
    connected: bool,
}
unsafe impl Send for Raw {}

struct LoopLock(*mut pw_sys::pw_thread_loop);
impl LoopLock {
    unsafe fn new(l: *mut pw_sys::pw_thread_loop) -> Self {
        pw_sys::pw_thread_loop_lock(l);
        LoopLock(l)
    }
}
impl Drop for LoopLock {
    fn drop(&mut self) {
        unsafe { pw_sys::pw_thread_loop_unlock(self.0) };
    }
}

fn cstring(text: &str) -> CString {
    CString::new(text.replace('\0', "")).unwrap_or_default()
}

unsafe fn properties(pairs: &[(&str, String)]) -> *mut pw_sys::pw_properties {
    let props = pw_sys::pw_properties_new_string(c"".as_ptr());
    for (k, v) in pairs {
        let (k, v) = (cstring(k), cstring(v));
        pw_sys::pw_properties_set(props, k.as_ptr(), v.as_ptr());
    }
    props
}

#[pyclass]
pub struct PwEngine {
    raw: Mutex<Option<Raw>>,
    shared: Arc<Shared>,
}

#[pymethods]
impl PwEngine {
    /// Connect to PipeWire as the node ``client_name`` ("sluice"). ``sample_rate`` and ``blocksize`` are what PipeWire is
    /// expected to run at (read from its settings); the real ones are taken from each block once it runs.
    #[new]
    #[pyo3(signature = (client_name = "sluice", sample_rate = 48000, blocksize = 1024))]
    fn new(py: Python<'_>, client_name: &str, sample_rate: u32, blocksize: u32) -> PyResult<Self> {
        pw::init();
        let rate = sample_rate.max(1) as u64;
        let shared = Arc::new(Shared {
            ports: Mutex::new(Ports::default()),
            callback: Mutex::new(None),
            error: Mutex::new(String::new()),
            epoch: Instant::now(),
            period_ns: AtomicU64::new(blocksize as u64 * 1_000_000_000 / rate),
            sample_rate: AtomicU64::new(rate),
            blocksize: AtomicU64::new(blocksize as u64),
            xruns: AtomicU64::new(0),
            xruns_ours: AtomicU64::new(0),
            last_xrun_clock: AtomicU64::new(0),
            busy_sum_ns: AtomicU64::new(0),
            busy_peak_ns: AtomicU64::new(0),
            blocks: AtomicU64::new(0),
            recent_start_ns: std::array::from_fn(|_| AtomicU64::new(0)),
            recent_busy_ns: std::array::from_fn(|_| AtomicU64::new(0)),
            block_index: AtomicU64::new(0),
            wait_ns: AtomicU64::new(0),
            wait_sum_ns: AtomicU64::new(0),
            wait_peak_ns: AtomicU64::new(0),
            peak_block_wait_ns: AtomicU64::new(0),
            wait_blocks_seen: AtomicU64::new(0),
            native: Mutex::new(None),
            native_on: AtomicBool::new(false),
            native_blocks: AtomicU64::new(0),
            running: AtomicBool::new(false),
            state: Mutex::new("unconnected".into()),
        });
        let name = client_name.to_string();
        let shared_c = shared.clone();
        let raw = py.detach(move || -> Result<Raw, String> {
            unsafe {
                let loop_name = cstring("sluice-audio");
                let thread_loop = pw_sys::pw_thread_loop_new(loop_name.as_ptr(), ptr::null());
                if thread_loop.is_null() {
                    return Err("could not make PipeWire's audio loop".into());
                }
                let context = pw_sys::pw_context_new(
                    pw_sys::pw_thread_loop_get_loop(thread_loop),
                    ptr::null_mut(),
                    0,
                );
                if context.is_null() {
                    pw_sys::pw_thread_loop_destroy(thread_loop);
                    return Err("could not make a PipeWire context".into());
                }
                if pw_sys::pw_thread_loop_start(thread_loop) < 0 {
                    pw_sys::pw_context_destroy(context);
                    pw_sys::pw_thread_loop_destroy(thread_loop);
                    return Err("could not start PipeWire's audio loop".into());
                }
                let guard = LoopLock::new(thread_loop);
                let core = pw_sys::pw_context_connect(context, ptr::null_mut(), 0);
                if core.is_null() {
                    drop(guard);
                    pw_sys::pw_thread_loop_stop(thread_loop);
                    pw_sys::pw_context_destroy(context);
                    pw_sys::pw_thread_loop_destroy(thread_loop);
                    return Err("could not connect to PipeWire (is it running?)".into());
                }
                let props = properties(&[
                    ("media.type", "Audio".into()),
                    ("media.category", "Filter".into()),
                    ("media.role", "DSP".into()),
                    ("node.name", name.clone()),
                    ("node.description", "Sluice".into()),
                    ("node.autoconnect", "false".into()),
                    ("node.always-process", "true".into()),
                    ("application.name", "Sluice".into()),
                ]);
                let c_name = cstring(&name);
                let filter = pw_sys::pw_filter_new(core, c_name.as_ptr(), props);
                if filter.is_null() {
                    pw_sys::pw_core_disconnect(core);
                    drop(guard);
                    pw_sys::pw_thread_loop_stop(thread_loop);
                    pw_sys::pw_context_destroy(context);
                    pw_sys::pw_thread_loop_destroy(thread_loop);
                    return Err("could not make Sluice's audio node".into());
                }
                let data = Box::into_raw(Box::new(FilterData {
                    shared: shared_c,
                    zeros: vec![0.0; MAX_FRAMES],
                }));
                let mut hook: Box<spa_sys::spa_hook> = Box::new(std::mem::zeroed());
                pw_sys::pw_filter_add_listener(filter, &mut *hook, &EVENTS, data as *mut c_void);
                drop(guard);
                Ok(Raw {
                    thread_loop,
                    context,
                    core,
                    filter,
                    hook,
                    data,
                    connected: false,
                })
            }
        });
        let raw = raw.map_err(PyRuntimeError::new_err)?;
        Ok(PwEngine {
            raw: Mutex::new(Some(raw)),
            shared,
        })
    }

    #[getter]
    fn sample_rate(&self) -> u64 {
        self.shared.sample_rate.load(Ordering::Relaxed)
    }
    #[getter]
    fn blocksize(&self) -> u64 {
        self.shared.blocksize.load(Ordering::Relaxed)
    }
    /// PipeWire's word for the node's state ("streaming", "paused", "error", ...).
    #[getter]
    fn state(&self) -> String {
        self.shared
            .state
            .lock()
            .map(|s| s.clone())
            .unwrap_or_default()
    }

    #[pyo3(signature = (graph))]
    fn set_native(&self, graph: Option<PyRef<NativeGraph>>) {
        if graph.is_none() {
            self.shared.native_on.store(false, Ordering::Release);
        }
        if let Ok(mut n) = self.shared.native.lock() {
            *n = graph.map(|g| g.core.clone());
        }
    }
    fn use_native(&self, on: bool) {
        self.shared.native_on.store(on, Ordering::Release);
    }
    #[getter]
    fn native_on(&self) -> bool {
        self.shared.native_on.load(Ordering::Acquire)
    }
    #[getter]
    fn native_blocks(&self) -> u64 {
        self.shared.native_blocks.load(Ordering::Relaxed)
    }
    #[getter]
    fn xruns(&self) -> u64 {
        self.shared.xruns.load(Ordering::Relaxed)
    }
    #[getter]
    fn xruns_ours(&self) -> u64 {
        self.shared.xruns_ours.load(Ordering::Relaxed)
    }
    #[getter]
    fn error(&self) -> String {
        self.shared
            .error
            .lock()
            .map(|e| e.clone())
            .unwrap_or_default()
    }
    #[setter]
    fn set_error(&self, value: String) {
        self.shared.set_error(value);
    }
    /// How many blocks have run so far (a running node keeps counting; the checks use it to see sound is flowing).
    #[getter]
    fn block_count(&self) -> u64 {
        self.shared.block_index.load(Ordering::Relaxed)
    }

    fn take_wait(&self) -> (f64, f64, f64) {
        let s = &self.shared;
        let total = s.wait_sum_ns.swap(0, Ordering::Relaxed);
        let peak = s.wait_peak_ns.swap(0, Ordering::Relaxed);
        let in_slowest = s.peak_block_wait_ns.swap(0, Ordering::Relaxed);
        let blocks = s.block_index.load(Ordering::Relaxed).max(1);
        let counted = s.wait_blocks_seen.swap(blocks, Ordering::Relaxed);
        let n = blocks.saturating_sub(counted).max(1);
        let p = s.period_ns.load(Ordering::Relaxed);
        if p == 0 {
            return (0.0, 0.0, 0.0);
        }
        let p = p as f64;
        (
            total as f64 / n as f64 / p,
            peak as f64 / p,
            in_slowest as f64 / p,
        )
    }

    fn take_load(&self) -> (f64, f64) {
        let s = &self.shared;
        let blocks = s.blocks.swap(0, Ordering::Relaxed);
        let total = s.busy_sum_ns.swap(0, Ordering::Relaxed);
        let peak = s.busy_peak_ns.swap(0, Ordering::Relaxed);
        let p = s.period_ns.load(Ordering::Relaxed);
        if blocks == 0 || p == 0 {
            return (0.0, 0.0);
        }
        let p = p as f64;
        (total as f64 / blocks as f64 / p, peak as f64 / p)
    }

    /// Make the node's ports match: in_<id>_L/R for each channel, out_<id>_L/R for each output.
    fn sync_ports(
        &self,
        py: Python<'_>,
        channel_ids: Vec<String>,
        mix_ids: Vec<String>,
    ) -> PyResult<()> {
        let shared = self.shared.clone();
        let raw = &self.raw;
        py.detach(move || -> PyResult<()> {
            let guard = raw
                .lock()
                .map_err(|_| PyRuntimeError::new_err("engine lock poisoned"))?;
            let raw = guard
                .as_ref()
                .ok_or_else(|| PyRuntimeError::new_err("the audio connection is closed"))?;
            let (missing_in, missing_out) = {
                let ports = shared
                    .ports
                    .lock()
                    .map_err(|_| PyRuntimeError::new_err("ports lock poisoned"))?;
                (
                    channel_ids
                        .iter()
                        .filter(|id| !ports.inputs.contains_key(*id))
                        .cloned()
                        .collect::<Vec<_>>(),
                    mix_ids
                        .iter()
                        .filter(|id| !ports.outputs.contains_key(*id))
                        .cloned()
                        .collect::<Vec<_>>(),
                )
            };
            let add = |direction: spa_sys::spa_direction,
                       name: String,
                       channel: &str|
             -> PyResult<PortPtr> {
                unsafe {
                    let props = properties(&[
                        ("format.dsp", "32 bit float mono audio".into()),
                        ("port.name", name.clone()),
                        ("audio.channel", channel.into()),
                    ]);
                    let p = pw_sys::pw_filter_add_port(
                        raw.filter,
                        direction,
                        pw_sys::pw_filter_port_flags_PW_FILTER_PORT_FLAG_MAP_BUFFERS,
                        8,
                        props,
                        ptr::null_mut(),
                        0,
                    );
                    if p.is_null() {
                        Err(PyRuntimeError::new_err(format!(
                            "could not add the port {name}"
                        )))
                    } else {
                        Ok(PortPtr(p))
                    }
                }
            };
            let mut new_in = BTreeMap::new();
            let mut new_out = BTreeMap::new();
            {
                let _lock = unsafe { LoopLock::new(raw.thread_loop) };
                for id in &missing_in {
                    let l = add(spa_sys::SPA_DIRECTION_INPUT, format!("in_{id}_L"), "FL")?;
                    let r = add(spa_sys::SPA_DIRECTION_INPUT, format!("in_{id}_R"), "FR")?;
                    new_in.insert(id.clone(), (l, r));
                }
                for id in &missing_out {
                    let l = add(spa_sys::SPA_DIRECTION_OUTPUT, format!("out_{id}_L"), "FL")?;
                    let r = add(spa_sys::SPA_DIRECTION_OUTPUT, format!("out_{id}_R"), "FR")?;
                    new_out.insert(id.clone(), (l, r));
                }
            }
            let (old_in, old_out) = {
                let mut ports = shared
                    .ports
                    .lock()
                    .map_err(|_| PyRuntimeError::new_err("ports lock poisoned"))?;
                ports.inputs.extend(new_in);
                ports.outputs.extend(new_out);
                let stale_in: Vec<String> = ports
                    .inputs
                    .keys()
                    .filter(|k| !channel_ids.contains(*k))
                    .cloned()
                    .collect();
                let stale_out: Vec<String> = ports
                    .outputs
                    .keys()
                    .filter(|k| !mix_ids.contains(*k))
                    .cloned()
                    .collect();
                let old_in: Vec<_> = stale_in
                    .iter()
                    .filter_map(|k| ports.inputs.remove(k))
                    .collect();
                let old_out: Vec<_> = stale_out
                    .iter()
                    .filter_map(|k| ports.outputs.remove(k))
                    .collect();
                (old_in, old_out)
            };
            if !old_in.is_empty() || !old_out.is_empty() {
                let _lock = unsafe { LoopLock::new(raw.thread_loop) };
                for (l, r) in old_in.into_iter().chain(old_out) {
                    unsafe {
                        pw_sys::pw_filter_remove_port(l.0);
                        pw_sys::pw_filter_remove_port(r.0);
                    }
                }
            }
            Ok(())
        })
    }

    /// Start the node: ``callback(inputs, frames)`` mixes each block unless the Rust graph does.
    fn start(&self, py: Python<'_>, callback: Py<PyAny>) -> PyResult<()> {
        *self
            .shared
            .callback
            .lock()
            .map_err(|_| PyRuntimeError::new_err("callback lock poisoned"))? = Some(callback);
        let raw = &self.raw;
        let shared = self.shared.clone();
        py.detach(move || -> PyResult<()> {
            let mut guard = raw
                .lock()
                .map_err(|_| PyRuntimeError::new_err("engine lock poisoned"))?;
            let raw = guard
                .as_mut()
                .ok_or_else(|| PyRuntimeError::new_err("the audio connection is closed"))?;
            if raw.connected {
                return Err(PyRuntimeError::new_err("already started"));
            }
            let _lock = unsafe { LoopLock::new(raw.thread_loop) };
            let res = unsafe {
                pw_sys::pw_filter_connect(
                    raw.filter,
                    pw_sys::pw_filter_flags_PW_FILTER_FLAG_RT_PROCESS,
                    ptr::null_mut(),
                    0,
                )
            };
            if res < 0 {
                return Err(PyRuntimeError::new_err(format!(
                    "PipeWire would not start Sluice's audio ({res})"
                )));
            }
            raw.connected = true;
            shared.running.store(true, Ordering::Release);
            Ok(())
        })
    }

    /// Stop and close the node (its ports and links go with it).
    fn stop(&self, py: Python<'_>) -> PyResult<()> {
        let raw = self
            .raw
            .lock()
            .map_err(|_| PyRuntimeError::new_err("engine lock poisoned"))?
            .take();
        self.shared.running.store(false, Ordering::Release);
        if let Some(raw) = raw {
            py.detach(move || unsafe { close_raw(raw) });
        }
        if let Ok(mut p) = self.shared.ports.lock() {
            *p = Ports::default();
        }
        *self
            .shared
            .callback
            .lock()
            .map_err(|_| PyRuntimeError::new_err("callback lock poisoned"))? = None;
        Ok(())
    }
}

impl Drop for PwEngine {
    fn drop(&mut self) {
        let raw = self.raw.lock().ok().and_then(|mut r| r.take());
        if let Some(raw) = raw {
            unsafe { close_raw(raw) };
        }
    }
}

/// Disconnect and free everything one audio connection holds.
unsafe fn close_raw(raw: Raw) {
    {
        let _lock = LoopLock::new(raw.thread_loop);
        if raw.connected {
            pw_sys::pw_filter_disconnect(raw.filter);
        }
        pw_sys::pw_filter_destroy(raw.filter);
        pw_sys::pw_core_disconnect(raw.core);
    }
    pw_sys::pw_thread_loop_stop(raw.thread_loop);
    pw_sys::pw_context_destroy(raw.context);
    pw_sys::pw_thread_loop_destroy(raw.thread_loop);
    drop(raw.hook);
    drop(Box::from_raw(raw.data));
}
