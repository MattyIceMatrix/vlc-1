//! seclogcap -- build and verify a small audit log with tegmentum/secure-log's native
//! API and its own SQLite store, for scoring against VLC-1.
//!
//!   seclogcap build  DB PUBKEY_OUT ENTRIES   append ENTRIES/r1/*, close and sign a
//!                                            segment; the same for r2; then append
//!                                            ENTRIES/tail/* and leave it unsealed
//!   seclogcap verify DB PUBKEY               run the library's own verifiers over DB;
//!                                            one JSON line per check on stdout; exit 1
//!                                            if a check that should pass failed
//!
//! What is the library's and what is this harness's:
//!   library   everything in the database: the entries, sequence numbers, canonical
//!             CBOR, entry hashes and chain (NativeSecureLog::append), the segments,
//!             Merkle roots and checkpoint hashes (close_segment, sign_segment), the
//!             storage and schema (SqliteSecureLogStore), and every verification
//!             (verify_chain, verify_checkpoint_chain, inclusion_proof,
//!             verify_inclusion_proof)
//!   harness   reading the statement files, choosing the stream name, and the Ed25519
//!             CheckpointSigner below. The library's native crates define the signer
//!             as a trait and ship software signers only as WASI components, so the
//!             signer here is ed25519-dalek behind that trait.
//! The signing seed is read from /dev/urandom, held in memory and never written.
//! BLAST RADIUS: writes only the DB and PUBKEY_OUT paths it is given.
use ed25519_dalek::{Signature, Signer, SigningKey, Verifier, VerifyingKey};
use secure_log::{
    verify_inclusion_proof, CborEncoder, CheckpointSigner, NativeSecureLog, SecureLog, Severity,
    SignerError,
};
use secure_log_sqlite::SqliteSecureLogStore;
use std::fs;
use std::io::Read;
use std::path::{Path, PathBuf};

const STREAM: &str = "agent-audit";
const IDENTITY: &str = "vlc-1-capture-ed25519";

struct Ed {
    sk: Option<SigningKey>,
    vk: VerifyingKey,
}

impl CheckpointSigner for Ed {
    fn sign_checkpoint(&self, identity: &str, message: &[u8]) -> Result<(Vec<u8>, String), SignerError> {
        let sk = self.sk.as_ref().ok_or_else(|| SignerError::UnknownIdentity(identity.to_string()))?;
        Ok((sk.sign(message).to_bytes().to_vec(), identity.to_string()))
    }
    fn verify_checkpoint(&self, _identity: &str, message: &[u8], signature: &[u8]) -> Result<bool, SignerError> {
        let sig = Signature::from_slice(signature).map_err(|e| SignerError::VerifyFailed(e.to_string()))?;
        Ok(self.vk.verify(message, &sig).is_ok())
    }
}

fn hex(b: &[u8]) -> String {
    b.iter().map(|x| format!("{x:02x}")).collect()
}

fn unhex(s: &str) -> Vec<u8> {
    (0..s.len() / 2).map(|i| u8::from_str_radix(&s[2 * i..2 * i + 2], 16).unwrap()).collect()
}

fn open(db: &Path) -> NativeSecureLog {
    let store = SqliteSecureLogStore::open(db).expect("open sqlite store");
    NativeSecureLog::new(Box::new(store), Box::new(CborEncoder::new()))
}

fn sorted(dir: &Path) -> Vec<PathBuf> {
    let mut v: Vec<PathBuf> = match fs::read_dir(dir) {
        Ok(d) => d.map(|e| e.unwrap().path()).collect(),
        Err(_) => Vec::new(),
    };
    v.sort();
    v
}

fn build(db: &Path, pubkey_out: &Path, entries: &Path) {
    let mut seed = [0u8; 32];
    fs::File::open("/dev/urandom").unwrap().read_exact(&mut seed).unwrap();
    let sk = SigningKey::from_bytes(&seed);
    let vk = sk.verifying_key();
    fs::write(pubkey_out, format!("{}\n", hex(vk.as_bytes()))).unwrap();
    let signer = Ed { sk: Some(sk), vk };
    let log = open(db).with_session_id("capture-session-1").with_boot_id("capture-boot-1");
    println!("signer identity {IDENTITY}, Ed25519 public key {}", hex(vk.as_bytes()));
    for round in ["r1", "r2", "tail"] {
        for f in sorted(&entries.join(round)) {
            let payload = fs::read(&f).unwrap();
            let text = String::from_utf8_lossy(&payload);
            // The statement's own "event" names the event type; a refused call is a warning.
            let event = text.split("\"event\":\"").nth(1).and_then(|s| s.split('"').next()).unwrap_or("event").to_string();
            let sev = if text.contains("\"decision\":\"deny\"") { Severity::Warning } else { Severity::Info };
            let r = log.append(STREAM, &event, sev, "capture-agent", &payload).expect("append");
            println!("{} -> seqno {} entry_hash {}", f.display(), r.seqno, hex(&r.entry_hash));
        }
        if round == "tail" {
            println!("tail left unsealed: no segment closed after it");
            continue;
        }
        let seg = log.close_segment(STREAM).expect("close_segment");
        let (ckpt, sig) = log.sign_segment(&signer, IDENTITY, seg.segment_id).expect("sign_segment");
        println!(
            "segment {} seq {}..{} merkle_root {} checkpoint_hash {} signature {}",
            seg.segment_id, seg.seq_start, seg.seq_end, hex(&seg.merkle_root), hex(&ckpt), hex(&sig)
        );
    }
}

fn emit(all_ok: &mut bool, counted: bool, check: &str, detail: String, result: Result<String, String>) {
    let esc = |s: &str| s.replace('\\', "\\\\").replace('"', "\\\"").replace('\n', " ");
    let (ok, tail) = match result {
        Ok(s) if s.is_empty() => (true, String::new()),
        Ok(s) => (true, format!(",\"result\":\"{}\"", esc(&s))),
        Err(e) => (false, format!(",\"error\":\"{}\"", esc(&e))),
    };
    if counted {
        *all_ok &= ok;
    }
    println!("{{\"check\":\"{check}\",{detail}\"ok\":{ok}{tail}}}");
}

fn verify(db: &Path, pubkey: &Path) -> bool {
    let vk_bytes: [u8; 32] = unhex(fs::read_to_string(pubkey).unwrap().trim()).try_into().unwrap();
    let signer = Ed { sk: None, vk: VerifyingKey::from_bytes(&vk_bytes).unwrap() };
    let log = open(db);
    let mut all_ok = true;
    let head = log.head(STREAM).ok().flatten().unwrap_or(0);
    emit(&mut all_ok, true, "verify_chain", format!("\"from\":1,\"to\":{head},"),
         log.verify_chain(STREAM, 1, head).map(|_| String::new()).map_err(|e| e.to_string()));
    emit(&mut all_ok, true, "verify_checkpoint_chain", String::new(),
         log.verify_checkpoint_chain(&signer, STREAM).map(|n| format!("{n} segments")).map_err(|e| e.to_string()));
    let segments = log.list_segments(STREAM).unwrap_or_default();
    let sealed_end = segments.iter().map(|s| s.seq_end).max().unwrap_or(0);
    let mut kept = None;
    for seqno in 1..=head {
        let r = log.inclusion_proof(seqno);
        if seqno > sealed_end {
            // Reported, not counted: an entry after the last closed segment has no proof.
            emit(&mut all_ok, false, "inclusion_unsealed", format!("\"seqno\":{seqno},"),
                 r.map(|_| "a proof exists".to_string()).map_err(|e| e.to_string()));
            continue;
        }
        let res = r.map_err(|e| e.to_string()).and_then(|p| {
            let root = log.read_segment(p.segment_id).map_err(|e| e.to_string())?.merkle_root;
            let steps = p.path.len();
            let seg = p.segment_id;
            verify_inclusion_proof(&p, &root).map_err(|e| e.to_string())?;
            if seqno == 3 { kept = Some((p, root)); }
            Ok(format!("segment {seg}, {steps} steps"))
        });
        emit(&mut all_ok, true, "inclusion", format!("\"seqno\":{seqno},"), res);
    }
    // Observation, not counted: the standalone verifier is given the genuine proof for
    // seqno 3 with its seqno and segment_id fields rewritten. Reported as it comes out.
    if let Some((mut p, root)) = kept {
        p.seqno = 5;
        p.segment_id = 99;
        let r = verify_inclusion_proof(&p, &root);
        emit(&mut all_ok, false, "inclusion_relabelled",
             "\"proof_of_seqno\":3,\"relabelled_seqno\":5,\"relabelled_segment_id\":99,".to_string(),
             r.map(|_| "accepted".to_string()).map_err(|e| e.to_string()));
    }
    all_ok
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    match a.get(1).map(String::as_str) {
        Some("build") if a.len() == 5 => build(Path::new(&a[2]), Path::new(&a[3]), Path::new(&a[4])),
        Some("verify") if a.len() == 4 => {
            if !verify(Path::new(&a[2]), Path::new(&a[3])) {
                std::process::exit(1);
            }
        }
        _ => {
            eprintln!("usage: seclogcap build DB PUBKEY_OUT ENTRIES | seclogcap verify DB PUBKEY");
            std::process::exit(2);
        }
    }
}
