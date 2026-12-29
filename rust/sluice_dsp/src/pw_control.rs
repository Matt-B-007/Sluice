// SPDX-License-Identifier: GPL-3.0-or-later
//! 0.15.0: Sluice's own connection to PipeWire for everything that is not sound: the devices it creates ("Sluice: Desktop",
//! "Sluice: Mic", "Sluice: Broadcast", one per channel), the links between ports, the metadata (the default devices, where an
//! app plays, PipeWire's buffer) and a live picture of the graph (nodes, ports, links). It replaces the PulseAudio modules,
//! the pw-link and pw-metadata helpers and the pw-link watcher of 0.14.
//!
//! The devices are owned by this connection (object.linger is false): if Sluice stops for any reason, crash included,
//! PipeWire removes them and the session manager falls back to your real devices by itself.
//!
//! PipeWire objects are not thread-safe, so they all live on one thread running a PipeWire main loop. The engine talks
//! to it through a channel; the picture of the graph is kept in a shared, locked structure it reads whenever it likes.

use pipewire as pw;
use pw::link::Link;
use pw::metadata::Metadata;
use pw::node::Node;
use pw::types::ObjectType;
use std::cell::RefCell;
use std::collections::{BTreeMap, HashMap};
use std::rc::Rc;
use std::sync::mpsc;
use std::sync::{Arc, Mutex};
use std::time::Duration;

/// The metadata Sluice reads and writes: "default" (default devices, where each app plays), "settings" (PipeWire's clock
/// and buffer) and "sm-settings" (WirePlumber 0.5's own settings).
const METADATA: [&str; 3] = ["default", "settings", "sm-settings"];
const REPLY_WAIT: Duration = Duration::from_secs(5);

#[derive(Default, Clone)]
struct NodeEntry {
    props: BTreeMap<String, String>,
    /// when PipeWire announced it (0.15.0-beta.27: how soon after an app starts playing Sluice moves it, for the log)
    seen: Option<std::time::Instant>,
    /// which appearance this is (0.16.0-beta.7): PipeWire gives a new stream the number of one just closed, and only this
    /// tells the two apart
    born: u64,
    /// its whole list of properties has come (0.16.0-beta.15: the first, short one does not say that it is not to be moved)
    full: bool,
}

#[derive(Default, Clone)]
struct PortEntry {
    node: u32,
    props: BTreeMap<String, String>,
}

#[derive(Default, Clone, Copy)]
struct LinkEntry {
    out_node: u32,
    out_port: u32,
    in_node: u32,
    in_port: u32,
}

/// One metadata's entries: (subject, key) -> (type, value).
type MetaTable = BTreeMap<(u32, String), (String, String)>;
/// Bound node proxies (for their full properties), kept alive with their listeners.
type NodeProxies = Rc<RefCell<HashMap<u32, (Node, Box<dyn pw::proxy::Listener>)>>>;
/// Where a metadata's entries go while it is being read again: None once they go into the shared picture.
type Staging = Rc<RefCell<Option<MetaTable>>>;

/// One bound metadata. (0.16.0-beta.15) `global` is kept to bind it again: see Cmd::Reread.
struct BoundMeta {
    name: String,
    global: Rc<pw::registry::GlobalObject<pw::properties::PropertiesBox>>,
    meta: Metadata,
    _listener: Box<dyn pw::proxy::Listener>,
}
/// Bound metadata proxies: global id -> the proxy with its listener.
type MetaProxies = Rc<RefCell<HashMap<u32, BoundMeta>>>;
/// Metadata being read again: the sync that ends it -> (global id, the new proxy, what it has heard, who waits for it).
type Rereads = Rc<RefCell<HashMap<i32, (u32, BoundMeta, Staging, Option<mpsc::Sender<()>>)>>>;

#[derive(Default)]
struct Graph {
    nodes: BTreeMap<u32, NodeEntry>,
    ports: BTreeMap<u32, PortEntry>,
    links: BTreeMap<u32, LinkEntry>,
    // clients (the programs connected): their properties, which carry the process id (0.15.0-beta.21: a Steam game is
    // known by the game id in its process's environment, and a stream names only its client)
    clients: BTreeMap<u32, BTreeMap<String, String>>,
    // metadata name -> (subject, key) -> (type, value)
    metadata: HashMap<String, MetaTable>,
    // metadata name -> how many times it has appeared (a new one after WirePlumber restarts)
    meta_epochs: HashMap<String, u64>,
    // (0.16.0-beta.15) metadata name -> how many times reading it again showed something PipeWire had not said
    meta_missed: HashMap<String, u64>,
    // how many programs have connected so far
    clients_seen: u64,
    generation: u64,
    connected: bool,
    error: String,
}

impl Graph {
    fn changed(&mut self) {
        self.generation = self.generation.wrapping_add(1);
    }
}

enum Cmd {
    CreateNode(
        String,
        Vec<(String, String)>,
        mpsc::Sender<Result<(), String>>,
    ),
    DestroyNode(String, mpsc::Sender<bool>),
    Link(u32, u32, mpsc::Sender<Result<(), String>>),
    Unlink(u32, u32, mpsc::Sender<bool>),
    SetMeta(
        String,
        u32,
        String,
        Option<String>,
        Option<String>,
        mpsc::Sender<bool>,
    ),
    Sync(mpsc::Sender<()>),
    Reread(String, Option<mpsc::Sender<()>>),
    Quit,
}

fn dict_to_map(dict: &pw::spa::utils::dict::DictRef) -> BTreeMap<String, String> {
    dict.iter()
        .map(|(k, v)| (k.to_string(), v.to_string()))
        .collect()
}

fn parse_u32(map: &BTreeMap<String, String>, key: &str) -> u32 {
    map.get(key)
        .and_then(|v| v.parse().ok())
        .unwrap_or(u32::MAX)
}

/// Listens to one metadata: its entries go into `staging` while it is being read again, else into the shared picture.
fn listen_to(
    graph: &Arc<Mutex<Graph>>,
    name: &str,
    meta: &Metadata,
    staging: Staging,
) -> Box<dyn pw::proxy::Listener> {
    fn enter(
        table: &mut MetaTable,
        subject: u32,
        key: Option<&str>,
        type_: Option<&str>,
        value: Option<&str>,
    ) {
        match (key, value) {
            (None, _) => table.retain(|(s, _), _| *s != subject),
            (Some(k), None) => {
                table.remove(&(subject, k.to_string()));
            }
            (Some(k), Some(v)) => {
                table.insert(
                    (subject, k.to_string()),
                    (type_.unwrap_or("").to_string(), v.to_string()),
                );
            }
        }
    }
    let graph = graph.clone();
    let name = name.to_string();
    Box::new(
        meta.add_listener_local()
            .property(move |subject, key, type_, value| {
                if let Some(table) = staging.borrow_mut().as_mut() {
                    enter(table, subject, key, type_, value);
                } else if let Ok(mut g) = graph.lock() {
                    let table = g.metadata.entry(name.clone()).or_default();
                    enter(table, subject, key, type_, value);
                    g.changed();
                }
                0
            })
            .register(),
    )
}

/// The loop thread: owns every PipeWire object, applies commands, keeps the shared picture up to date.
fn run_loop(
    app_name: String,
    graph: Arc<Mutex<Graph>>,
    receiver: pw::channel::Receiver<Cmd>,
    ready: mpsc::Sender<Result<(), String>>,
) {
    let fail = |ready: &mpsc::Sender<Result<(), String>>, text: String| {
        let _ = ready.send(Err(text));
    };
    let mainloop = match pw::main_loop::MainLoopRc::new(None) {
        Ok(m) => m,
        Err(e) => return fail(&ready, format!("PipeWire main loop: {e}")),
    };
    let context = match pw::context::ContextRc::new(&mainloop, None) {
        Ok(c) => c,
        Err(e) => return fail(&ready, format!("PipeWire context: {e}")),
    };
    let mut props = pw::properties::PropertiesBox::new();
    props.insert("application.name", app_name.as_str());
    props.insert("media.category", "Manager");
    let core = match context.connect_rc(Some(props)) {
        Ok(c) => c,
        Err(e) => return fail(&ready, format!("could not connect to PipeWire: {e}")),
    };
    let registry = match core.get_registry_rc() {
        Ok(r) => r,
        Err(e) => return fail(&ready, format!("PipeWire registry: {e}")),
    };

    // proxies kept alive: bound nodes (for their full properties), metadata, and what this connection created
    let node_proxies: NodeProxies = Rc::default();
    let meta_proxies: MetaProxies = Rc::default();
    let created_nodes: Rc<RefCell<HashMap<String, Node>>> = Rc::default();
    let created_links: Rc<RefCell<HashMap<(u32, u32), Link>>> = Rc::default();
    let pending_syncs: Rc<RefCell<HashMap<i32, mpsc::Sender<()>>>> = Rc::default();
    let rereads: Rereads = Rc::default();

    let _core_listener = {
        let graph = graph.clone();
        let pending = pending_syncs.clone();
        let rereads = rereads.clone();
        let meta_proxies = meta_proxies.clone();
        let graph_done = graph.clone();
        let mainloop_weak = mainloop.downgrade();
        core.add_listener_local()
            .done(move |id, seq| {
                if id == pw::core::PW_ID_CORE {
                    if let Some(reply) = pending.borrow_mut().remove(&seq.seq()) {
                        let _ = reply.send(());
                    }
                    // a metadata has been read again: what it says now is the truth, and the new proxy listens from here on
                    let read = rereads.borrow_mut().remove(&seq.seq());
                    if let Some((id, bound, staging, reply)) = read {
                        let table = staging.borrow_mut().take().unwrap_or_default();
                        // (gone meanwhile: WirePlumber stopped)
                        let old = match meta_proxies.borrow_mut().get_mut(&id) {
                            Some(place) if place.name == bound.name => {
                                if let Ok(mut g) = graph_done.lock() {
                                    if g.metadata.get(&bound.name) != Some(&table) {
                                        *g.meta_missed.entry(bound.name.clone()).or_insert(0) += 1;
                                        g.metadata.insert(bound.name.clone(), table);
                                        g.changed();
                                    }
                                }
                                std::mem::replace(place, bound)
                            }
                            _ => bound,
                        };
                        drop(old);
                        if let Some(reply) = reply {
                            let _ = reply.send(());
                        }
                    }
                }
            })
            .error(move |id, _seq, res, message| {
                if let Ok(mut g) = graph.lock() {
                    g.error = format!("PipeWire error on object {id}: {message} ({res})");
                    if id == pw::core::PW_ID_CORE && res == -32 {
                        // EPIPE: the connection is gone (PipeWire stopped or restarted)
                        g.connected = false;
                        g.changed();
                        if let Some(m) = mainloop_weak.upgrade() {
                            m.quit();
                        }
                    }
                }
            })
            .register()
    };

    let _registry_listener = {
        let graph_add = graph.clone();
        let graph_remove = graph.clone();
        let registry_weak = registry.downgrade();
        let node_proxies_add = node_proxies.clone();
        let node_proxies_remove = node_proxies.clone();
        let meta_proxies_add = meta_proxies.clone();
        let meta_proxies_remove = meta_proxies.clone();
        registry
            .add_listener_local()
            .global(move |global| {
                let props = global.props.map(dict_to_map).unwrap_or_default();
                match global.type_ {
                    ObjectType::Node => {
                        if let Ok(mut g) = graph_add.lock() {
                            let born = g.generation + 1;
                            g.nodes.insert(
                                global.id,
                                NodeEntry {
                                    props: props.clone(),
                                    seen: Some(std::time::Instant::now()),
                                    born,
                                    full: false,
                                },
                            );
                            g.changed();
                        }
                        // the global's properties are a short list; binding gives the full one (the app's name and binary)
                        if let Some(registry) = registry_weak.upgrade() {
                            if let Ok(node) = registry.bind::<Node, _>(global) {
                                let graph_info = graph_add.clone();
                                let id = global.id;
                                let listener = node
                                    .add_listener_local()
                                    .info(move |info| {
                                        if let Some(dict) = info.props() {
                                            if let Ok(mut g) = graph_info.lock() {
                                                if let Some(entry) = g.nodes.get_mut(&id) {
                                                    entry.props.extend(dict_to_map(dict));
                                                    entry.full = true;
                                                    g.changed();
                                                }
                                            }
                                        }
                                    })
                                    .register();
                                node_proxies_add
                                    .borrow_mut()
                                    .insert(global.id, (node, Box::new(listener)));
                            }
                        }
                    }
                    ObjectType::Client => {
                        if let Ok(mut g) = graph_add.lock() {
                            g.clients.insert(global.id, props);
                            g.clients_seen += 1;
                        }
                    }
                    ObjectType::Port => {
                        if let Ok(mut g) = graph_add.lock() {
                            let node = parse_u32(&props, "node.id");
                            g.ports.insert(global.id, PortEntry { node, props });
                            g.changed();
                        }
                    }
                    ObjectType::Link => {
                        if let Ok(mut g) = graph_add.lock() {
                            g.links.insert(
                                global.id,
                                LinkEntry {
                                    out_node: parse_u32(&props, "link.output.node"),
                                    out_port: parse_u32(&props, "link.output.port"),
                                    in_node: parse_u32(&props, "link.input.node"),
                                    in_port: parse_u32(&props, "link.input.port"),
                                },
                            );
                            g.changed();
                        }
                    }
                    ObjectType::Metadata => {
                        let name = props.get("metadata.name").cloned().unwrap_or_default();
                        if !METADATA.contains(&name.as_str()) {
                            return;
                        }
                        if let Some(registry) = registry_weak.upgrade() {
                            if let Ok(meta) = registry.bind::<Metadata, _>(global) {
                                if let Ok(mut g) = graph_add.lock() {
                                    g.metadata.entry(name.clone()).or_default();
                                    *g.meta_epochs.entry(name.clone()).or_insert(0) += 1;
                                    g.changed();
                                }
                                let listener = listen_to(&graph_add, &name, &meta, Rc::default());
                                let bound = BoundMeta {
                                    name,
                                    global: Rc::new(global.to_owned()),
                                    meta,
                                    _listener: listener,
                                };
                                meta_proxies_add.borrow_mut().insert(global.id, bound);
                            }
                        }
                    }
                    _ => {}
                }
            })
            .global_remove(move |id| {
                node_proxies_remove.borrow_mut().remove(&id);
                if let Some(bound) = meta_proxies_remove.borrow_mut().remove(&id) {
                    if let Ok(mut g) = graph_remove.lock() {
                        g.metadata.remove(&bound.name);
                    }
                }
                if let Ok(mut g) = graph_remove.lock() {
                    let mut hit = g.nodes.remove(&id).is_some();
                    hit |= g.ports.remove(&id).is_some();
                    hit |= g.links.remove(&id).is_some();
                    g.clients.remove(&id);
                    if hit {
                        g.changed();
                    }
                }
            })
            .register()
    };

    let _receiver = {
        let meta_proxies = meta_proxies.clone();
        let core = core.clone();
        let mainloop_weak = mainloop.downgrade();
        let rereads = rereads.clone();
        let registry = registry.clone();
        let graph = graph.clone();
        receiver.attach(mainloop.loop_(), move |cmd| match cmd {
            Cmd::CreateNode(name, pairs, reply) => {
                if let Some(old) = created_nodes.borrow_mut().remove(&name) {
                    let _ = core.destroy_object(old);
                }
                let mut props = pw::properties::PropertiesBox::new();
                for (k, v) in &pairs {
                    props.insert(k.as_str(), v.as_str());
                }
                props.insert("node.name", name.as_str());
                props.insert("object.linger", "false");
                let result = match core.create_object::<Node>("adapter", &props) {
                    Ok(node) => {
                        created_nodes.borrow_mut().insert(name, node);
                        Ok(())
                    }
                    Err(e) => Err(format!("{e}")),
                };
                let _ = reply.send(result);
            }
            Cmd::DestroyNode(name, reply) => {
                let found = created_nodes.borrow_mut().remove(&name);
                let ok = match found {
                    Some(node) => core.destroy_object(node).is_ok(),
                    None => false,
                };
                let _ = reply.send(ok);
            }
            Cmd::Link(out_port, in_port, reply) => {
                let (out_node, in_node) = match graph.lock() {
                    Ok(g) => (
                        g.ports.get(&out_port).map(|p| p.node),
                        g.ports.get(&in_port).map(|p| p.node),
                    ),
                    Err(_) => (None, None),
                };
                let (Some(out_node), Some(in_node)) = (out_node, in_node) else {
                    let _ = reply.send(Err("no such port".into()));
                    return;
                };
                let mut props = pw::properties::PropertiesBox::new();
                props.insert("link.output.node", out_node.to_string());
                props.insert("link.output.port", out_port.to_string());
                props.insert("link.input.node", in_node.to_string());
                props.insert("link.input.port", in_port.to_string());
                props.insert("object.linger", "false");
                let result = match core.create_object::<Link>("link-factory", &props) {
                    Ok(link) => {
                        created_links.borrow_mut().insert((out_port, in_port), link);
                        Ok(())
                    }
                    Err(e) => Err(format!("{e}")),
                };
                let _ = reply.send(result);
            }
            Cmd::Unlink(out_port, in_port, reply) => {
                let ours = created_links.borrow_mut().remove(&(out_port, in_port));
                let ok = match ours {
                    Some(link) => core.destroy_object(link).is_ok(),
                    None => {
                        // made by someone else (the session manager): remove it by its global id
                        let id = graph.lock().ok().and_then(|g| {
                            g.links
                                .iter()
                                .find(|(_, l)| l.out_port == out_port && l.in_port == in_port)
                                .map(|(id, _)| *id)
                        });
                        match id {
                            Some(id) => {
                                let _ = registry.destroy_global(id);
                                true
                            }
                            None => false,
                        }
                    }
                };
                let _ = reply.send(ok);
            }
            Cmd::SetMeta(name, subject, key, type_, value, reply) => {
                let proxies = meta_proxies.borrow();
                let found = proxies.values().find(|b| b.name == name);
                let ok = match found {
                    Some(bound) => {
                        bound
                            .meta
                            .set_property(subject, &key, type_.as_deref(), value.as_deref());
                        true
                    }
                    None => false,
                };
                let _ = reply.send(ok);
            }
            Cmd::Sync(reply) => match core.sync(0) {
                Ok(seq) => {
                    pending_syncs.borrow_mut().insert(seq.seq(), reply);
                }
                Err(_) => {
                    let _ = reply.send(());
                }
            },
            // (0.16.0-beta.15) PipeWire tells the programs that listen to a metadata nothing of a change made while another
            // program is just connecting to it (module-metadata, `pending`: 1.0.5 and 1.6.12 alike), so what was heard
            // can be out of date for good. A new binding is always told everything.
            Cmd::Reread(name, reply) => {
                let found = meta_proxies
                    .borrow()
                    .iter()
                    .find(|(_, b)| b.name == name)
                    .map(|(id, b)| (*id, b.global.clone()));
                let under_way = rereads.borrow().values().any(|(_, b, _, _)| b.name == name);
                let bound = match found {
                    Some((id, global)) if !(under_way && reply.is_none()) => registry
                        .bind::<Metadata, _>(&*global)
                        .ok()
                        .map(|meta| (id, global, meta)),
                    _ => None,
                };
                if let Some((id, global, meta)) = bound {
                    let staging: Staging = Rc::new(RefCell::new(Some(MetaTable::new())));
                    let listener = listen_to(&graph, &name, &meta, staging.clone());
                    let bound = BoundMeta {
                        name,
                        global,
                        meta,
                        _listener: listener,
                    };
                    if let Ok(seq) = core.sync(0) {
                        rereads
                            .borrow_mut()
                            .insert(seq.seq(), (id, bound, staging, reply));
                    }
                } else if let Some(reply) = reply {
                    let _ = reply.send(());
                }
            }
            Cmd::Quit => {
                if let Some(m) = mainloop_weak.upgrade() {
                    m.quit();
                }
            }
        })
    };

    if let Ok(mut g) = graph.lock() {
        g.connected = true;
        g.changed();
    }
    let _ = ready.send(Ok(()));
    mainloop.run();
    if let Ok(mut g) = graph.lock() {
        g.connected = false;
        g.changed();
    }
    // dropping everything here destroys the objects this connection made (devices and links), and disconnects
    node_proxies.borrow_mut().clear();
    meta_proxies.borrow_mut().clear();
    rereads.borrow_mut().clear();
}

/// Sluice's control connection to PipeWire (see the module comment). A call that waits for PipeWire gives up after five seconds.
pub struct ControlCore {
    sender: Mutex<Option<pw::channel::Sender<Cmd>>>,
    graph: Arc<Mutex<Graph>>,
    thread: Mutex<Option<std::thread::JoinHandle<()>>>,
}

/// Why a control call did not work: the connection is closed, or PipeWire did not answer in time.
#[derive(Debug, PartialEq)]
pub enum ControlError {
    Closed(String),
    Timeout,
}

impl std::fmt::Display for ControlError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            ControlError::Closed(e) => write!(f, "{e}"),
            ControlError::Timeout => write!(f, "PipeWire did not answer"),
        }
    }
}

impl ControlCore {
    pub fn new(app_name: &str) -> Result<Self, String> {
        pw::init();
        let graph: Arc<Mutex<Graph>> = Arc::default();
        let (sender, receiver) = pw::channel::channel::<Cmd>();
        let (ready_tx, ready_rx) = mpsc::channel();
        let name = app_name.to_string();
        let graph_thread = graph.clone();
        let thread = std::thread::Builder::new()
            .name("sluice-pipewire".into())
            .spawn(move || run_loop(name, graph_thread, receiver, ready_tx))
            .map_err(|e| format!("could not start the PipeWire thread: {e}"))?;
        let started = ready_rx
            .recv_timeout(REPLY_WAIT)
            .map_err(|_| "PipeWire did not answer".to_string())?;
        started?;
        let control = ControlCore {
            sender: Mutex::new(Some(sender)),
            graph,
            thread: Mutex::new(Some(thread)),
        };
        control.sync().map_err(|e| e.to_string())?; // the first full picture of the graph
        control.sync().map_err(|e| e.to_string())?; // (a second round trip: the node details asked for in the first)
        Ok(control)
    }

    fn send(&self, cmd: Cmd) -> Result<(), ControlError> {
        let guard = self
            .sender
            .lock()
            .map_err(|_| ControlError::Closed("control lock poisoned".into()))?;
        match guard.as_ref() {
            Some(s) => s
                .send(cmd)
                .map_err(|_| ControlError::Closed("the PipeWire connection is closed".into())),
            None => Err(ControlError::Closed(
                "the PipeWire connection is closed".into(),
            )),
        }
    }

    fn wait<T: Send>(rx: mpsc::Receiver<T>) -> Result<T, ControlError> {
        rx.recv_timeout(REPLY_WAIT)
            .map_err(|_| ControlError::Timeout)
    }

    /// Wait until PipeWire has handled everything sent so far (and its replies have reached the picture of the graph).
    pub fn sync(&self) -> Result<(), ControlError> {
        let (tx, rx) = mpsc::channel();
        self.send(Cmd::Sync(tx))?;
        Self::wait(rx)
    }

    /// Whether the connection to PipeWire is up.
    pub fn connected(&self) -> bool {
        self.graph.lock().map(|g| g.connected).unwrap_or(false)
    }

    /// Goes up by one whenever anything in the graph changes: a cheap way to know whether to look again.
    pub fn generation(&self) -> u64 {
        self.graph.lock().map(|g| g.generation).unwrap_or(0)
    }

    /// The last error PipeWire reported ("" for none).
    pub fn error(&self) -> String {
        self.graph
            .lock()
            .map(|g| g.error.clone())
            .unwrap_or_default()
    }

    /// The whole graph as JSON: {"nodes": [{"id", props...}], "ports": [{"id", "node", props...}], "links": [{"id",
    /// "out_node", "out_port", "in_node", "in_port"}], "generation"}.
    pub fn snapshot(&self) -> serde_json::Value {
        use serde_json::{json, Map, Value};
        let Ok(g) = self.graph.lock() else {
            return json!({"nodes": [], "ports": [], "links": [], "clients": [], "generation": 0});
        };
        let nodes: Vec<Value> = g
            .nodes
            .iter()
            .map(|(id, node)| {
                let mut d: Map<String, Value> = node
                    .props
                    .iter()
                    .map(|(k, v)| (k.clone(), Value::from(v.as_str())))
                    .collect();
                d.insert("id".into(), Value::from(*id));
                d.insert("born".into(), Value::from(node.born));
                d.insert("full".into(), Value::from(node.full));
                if let Some(seen) = node.seen {
                    d.insert(
                        "seen_ms_ago".into(),
                        Value::from(seen.elapsed().as_millis() as u64),
                    );
                }
                Value::Object(d)
            })
            .collect();
        let ports: Vec<Value> = g
            .ports
            .iter()
            .map(|(id, port)| {
                let mut d: Map<String, Value> = port
                    .props
                    .iter()
                    .map(|(k, v)| (k.clone(), Value::from(v.as_str())))
                    .collect();
                d.insert("id".into(), Value::from(*id));
                d.insert("node".into(), Value::from(port.node));
                Value::Object(d)
            })
            .collect();
        let links: Vec<Value> = g
            .links
            .iter()
            .map(|(id, l)| {
                json!({"id": id, "out_node": l.out_node, "out_port": l.out_port, "in_node": l.in_node,
                       "in_port": l.in_port})
            })
            .collect();
        let clients: Vec<Value> = g
            .clients
            .iter()
            .map(|(id, props)| {
                let mut d: Map<String, Value> = props
                    .iter()
                    .map(|(k, v)| (k.clone(), Value::from(v.as_str())))
                    .collect();
                d.insert("id".into(), Value::from(*id));
                Value::Object(d)
            })
            .collect();
        json!({"nodes": nodes, "ports": ports, "links": links, "clients": clients, "generation": g.generation})
    }

    /// One metadata's entries: [(subject, key, type, value)].
    pub fn metadata(&self, name: &str) -> Vec<(u32, String, String, String)> {
        match self.graph.lock() {
            Ok(g) => g
                .metadata
                .get(name)
                .map(|t| {
                    t.iter()
                        .map(|((s, k), (ty, v))| (*s, k.clone(), ty.clone(), v.clone()))
                        .collect()
                })
                .unwrap_or_default(),
            Err(_) => Vec::new(),
        }
    }

    /// How many times this metadata has appeared since Sluice connected (0 = never). WirePlumber makes "default" again
    /// when it restarts, so a higher number means Sluice must take the defaults again.
    pub fn metadata_epoch(&self, name: &str) -> u64 {
        self.graph
            .lock()
            .map(|g| g.meta_epochs.get(name).copied().unwrap_or(0))
            .unwrap_or(0)
    }

    /// (0.16.0-beta.15) Read this metadata again, all of it: PipeWire does not tell of every change (Cmd::Reread). With
    /// `wait`, returns once it has been read.
    pub fn reread_metadata(&self, name: &str, wait: bool) -> Result<(), ControlError> {
        if !wait {
            return self.send(Cmd::Reread(name.to_string(), None));
        }
        let (tx, rx) = mpsc::channel();
        self.send(Cmd::Reread(name.to_string(), Some(tx)))?;
        Self::wait(rx)
    }

    /// How many times reading this metadata again showed something PipeWire had not said.
    pub fn metadata_missed(&self, name: &str) -> u64 {
        self.graph
            .lock()
            .map(|g| g.meta_missed.get(name).copied().unwrap_or(0))
            .unwrap_or(0)
    }

    /// How many programs have connected to PipeWire since Sluice did.
    pub fn clients_seen(&self) -> u64 {
        self.graph.lock().map(|g| g.clients_seen).unwrap_or(0)
    }

    /// Whether this metadata exists (WirePlumber 0.5 has "sm-settings"; 0.4 does not).
    pub fn has_metadata(&self, name: &str) -> bool {
        self.graph
            .lock()
            .map(|g| g.metadata.contains_key(name))
            .unwrap_or(false)
    }

    /// Set (or with value None, remove) one metadata entry. False when that metadata does not exist.
    pub fn set_metadata(
        &self,
        name: &str,
        subject: u32,
        key: &str,
        type_: Option<String>,
        value: Option<String>,
    ) -> Result<bool, ControlError> {
        let (tx, rx) = mpsc::channel();
        self.send(Cmd::SetMeta(
            name.to_string(),
            subject,
            key.to_string(),
            type_,
            value,
            tx,
        ))?;
        Self::wait(rx)
    }

    /// Create a device of Sluice's own: an "adapter" node with these properties (factory.name, media.class, node.description,
    /// audio.position...). It lives as long as this connection; creating one with the same name replaces it.
    pub fn create_node(
        &self,
        name: &str,
        props: Vec<(String, String)>,
    ) -> Result<Result<(), String>, ControlError> {
        let (tx, rx) = mpsc::channel();
        self.send(Cmd::CreateNode(name.to_string(), props, tx))?;
        Self::wait(rx)
    }

    /// Remove a device this connection created. False if it made none by that name.
    pub fn destroy_node(&self, name: &str) -> Result<bool, ControlError> {
        let (tx, rx) = mpsc::channel();
        self.send(Cmd::DestroyNode(name.to_string(), tx))?;
        Self::wait(rx)
    }

    /// Link two ports by their ids. The link lives as long as this connection (or until unlinked).
    pub fn link(&self, out_port: u32, in_port: u32) -> Result<Result<(), String>, ControlError> {
        let (tx, rx) = mpsc::channel();
        self.send(Cmd::Link(out_port, in_port, tx))?;
        Self::wait(rx)
    }

    /// Remove the link between two ports (one this connection made, or anyone's). False if there was none.
    pub fn unlink(&self, out_port: u32, in_port: u32) -> Result<bool, ControlError> {
        let (tx, rx) = mpsc::channel();
        self.send(Cmd::Unlink(out_port, in_port, tx))?;
        Self::wait(rx)
    }

    /// Close the connection: everything it created (devices and links) goes with it.
    pub fn close(&self) {
        if let Ok(mut s) = self.sender.lock() {
            if let Some(sender) = s.take() {
                let _ = sender.send(Cmd::Quit);
            }
        }
        let handle = self.thread.lock().ok().and_then(|mut t| t.take());
        if let Some(h) = handle {
            let _ = h.join();
        }
    }
}

impl Drop for ControlCore {
    fn drop(&mut self) {
        if let Ok(mut s) = self.sender.lock() {
            if let Some(sender) = s.take() {
                let _ = sender.send(Cmd::Quit);
            }
        }
    }
}
