//! mlogcap -- build and verify a small tiled transparency log with the public API
//! of moss-piglet/metamorphic-log, for scoring against VLC-1.
//!
//!   mlogcap build  OUT ENTRIES   append ENTRIES/r1/* then ENTRIES/r2/*, keep the signed
//!                                checkpoint after each round, write OUT/log (C2SP
//!                                tlog-tiles layout) and the two verifier keys
//!   mlogcap verify LOG ED_VKEY HYBRID_VKEY ROUND1_CHECKPOINT
//!                                read everything back from disk and verify it; one JSON
//!                                line per check on stdout; exit 1 if any check failed
//!
//! What is the library's and what is this harness's (the library says of itself that it
//! "ships no implementation and performs no I/O" for storage):
//!   library   the RFC 6962 tree, roots and proofs (merkle::MerkleTree), the checkpoint
//!             body and its dual-line signed note (checkpoint::sign_checkpoint_dual: one
//!             hybrid post-quantum line and one classical Ed25519 line), the verifier
//!             keys, note and proof verification, the tile coordinates and paths
//!             (ingest::plan_flush, tile::Tile), the root recomputed from tiles
//!             (ingest::recompute_root_via)
//!   harness   reading the entry files, writing the bytes the library's coordinates name
//!             to local files (hash tiles: the leaf hashes; entry bundles: big-endian
//!             uint16 length then the entry, as C2SP tlog-tiles defines), the JSON
//!             output, base64 and hex
//! The signing key is generated here and never written anywhere.
//! BLAST RADIUS: writes only under the OUT directory it is given.
use metamorphic_log::checkpoint::{sign_checkpoint_dual, Checkpoint};
use metamorphic_log::ingest::{plan_flush, recompute_root_via, TileReader};
use metamorphic_log::merkle::{hash_leaf, Hash, MerkleTree};
use metamorphic_log::note::VerifierKey;
use metamorphic_log::tile::{tiles_for_size, Tile};
use std::fs;
use std::path::{Path, PathBuf};

const ORIGIN: &str = "vlc-1.capture/metamorphic-log-live";
const B64: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

fn b64_encode(data: &[u8]) -> String {
    let mut out = String::new();
    for chunk in data.chunks(3) {
        let b = [chunk[0], *chunk.get(1).unwrap_or(&0), *chunk.get(2).unwrap_or(&0)];
        let n = (u32::from(b[0]) << 16) | (u32::from(b[1]) << 8) | u32::from(b[2]);
        out.push(B64[(n >> 18) as usize & 63] as char);
        out.push(B64[(n >> 12) as usize & 63] as char);
        out.push(if chunk.len() > 1 { B64[(n >> 6) as usize & 63] as char } else { '=' });
        out.push(if chunk.len() > 2 { B64[n as usize & 63] as char } else { '=' });
    }
    out
}

fn b64_decode(s: &str) -> Vec<u8> {
    let mut out = Vec::new();
    let (mut acc, mut bits) = (0u32, 0u32);
    for c in s.bytes() {
        if c == b'=' {
            break;
        }
        let v = B64.iter().position(|&x| x == c).expect("base64 character") as u32;
        acc = (acc << 6) | v;
        bits += 6;
        if bits >= 8 {
            bits -= 8;
            out.push((acc >> bits) as u8);
            acc &= (1 << bits) - 1;
        }
    }
    out
}

fn hex(b: &[u8]) -> String {
    b.iter().map(|x| format!("{x:02x}")).collect()
}

fn write(path: &Path, bytes: &[u8]) {
    fs::create_dir_all(path.parent().unwrap()).unwrap();
    fs::write(path, bytes).unwrap();
}

fn sorted_files(dir: &Path) -> Vec<PathBuf> {
    let mut v: Vec<PathBuf> = fs::read_dir(dir).unwrap().map(|e| e.unwrap().path()).collect();
    v.sort();
    v
}

/// Write the tiles and entry bundles the library's flush plan names for old -> new.
fn flush(log: &Path, tree: &MerkleTree, entries: &[Vec<u8>], old: u64, new: u64) {
    let plan = plan_flush(old, new).unwrap();
    for t in &plan.tiles {
        // Under 256 entries only level 0 exists; a higher level would need subtree
        // hashes this harness does not compute, so refuse rather than write a wrong tile.
        assert_eq!(t.level(), 0, "this harness writes level-0 tiles only");
        let start = t.index() * 256;
        let mut bytes = Vec::new();
        for i in 0..u64::from(t.width()) {
            bytes.extend_from_slice(&tree.leaf_hash(start + i).unwrap());
        }
        write(&log.join(t.path()), &bytes);
        println!("wrote {} ({} hashes)", t.path(), t.width());
    }
    for t in &plan.entry_bundles {
        let start = (t.index() * 256) as usize;
        let mut bytes = Vec::new();
        for e in &entries[start..start + t.width() as usize] {
            bytes.extend_from_slice(&(e.len() as u16).to_be_bytes());
            bytes.extend_from_slice(e);
        }
        write(&log.join(t.entries_path()), &bytes);
        println!("wrote {} ({} entries)", t.entries_path(), t.width());
    }
}

fn build(out: &Path, entries_dir: &Path) {
    let kp = metamorphic_crypto::generate_signing_keypair();
    let pk = b64_decode(&kp.public_key);
    let hybrid = VerifierKey::new_hybrid(ORIGIN, &pk).unwrap();
    let ed = VerifierKey::new_ed25519_from_hybrid(ORIGIN, &pk).unwrap();
    write(&out.join("log.vkey"), format!("{}\n", ed.encode()).as_bytes());
    write(&out.join("log.hybrid.vkey"), format!("{}\n", hybrid.encode()).as_bytes());
    println!("verifier key (Ed25519 line): {}", ed.encode());
    println!("verifier key (hybrid line): {} characters, in log.hybrid.vkey", hybrid.encode().len());

    let log = out.join("log");
    let mut tree = MerkleTree::new();
    let mut entries: Vec<Vec<u8>> = Vec::new();
    let mut old = 0u64;
    for round in ["r1", "r2"] {
        for f in sorted_files(&entries_dir.join(round)) {
            let data = fs::read(&f).unwrap();
            let index = tree.push(&data);
            println!("{} -> index {index}", f.display());
            entries.push(data);
        }
        let size = tree.size();
        flush(&log, &tree, &entries, old, size);
        let note = sign_checkpoint_dual(ORIGIN, size, &b64_encode(&tree.root()), ORIGIN, &kp.secret_key).unwrap();
        write(&log.join("checkpoint"), note.as_bytes());
        if round == "r1" {
            write(&out.join("checkpoint.round1"), note.as_bytes());
        }
        println!("checkpoint at size {size}, root {}", hex(&tree.root()));
        old = size;
    }
}

struct FsReader(PathBuf);

impl TileReader for FsReader {
    type Error = String;
    fn read_tile(&self, tile: &Tile) -> Result<Vec<u8>, String> {
        fs::read(self.0.join(tile.path())).map_err(|e| format!("{}: {e}", tile.path()))
    }
    fn read_entry_bundle(&self, tile: &Tile) -> Result<Vec<u8>, String> {
        fs::read(self.0.join(tile.entries_path())).map_err(|e| format!("{}: {e}", tile.entries_path()))
    }
}

fn emit(all_ok: &mut bool, check: &str, detail: String, result: Result<(), String>) {
    let (ok, err) = match result {
        Ok(()) => (true, String::new()),
        Err(e) => (false, e),
    };
    *all_ok &= ok;
    let esc = |s: &str| s.replace('\\', "\\\\").replace('"', "\\\"").replace('\n', " ");
    println!(
        "{{\"check\":\"{}\",{}\"ok\":{}{}}}",
        check,
        detail,
        ok,
        if ok { String::new() } else { format!(",\"error\":\"{}\"", esc(&err)) }
    );
}

fn verify(log: &Path, ed_vkey: &Path, hybrid_vkey: &Path, round1: &Path) -> bool {
    let mut all_ok = true;
    let ed = VerifierKey::parse(fs::read_to_string(ed_vkey).unwrap().trim()).unwrap();
    let hybrid = VerifierKey::parse(fs::read_to_string(hybrid_vkey).unwrap().trim()).unwrap();
    let note1 = fs::read_to_string(round1).unwrap();
    let note2 = fs::read_to_string(log.join("checkpoint")).unwrap();

    // Each signature line on its own, then both: a verifier holding only one key must
    // accept the note by that key's line.
    let mut cps = Vec::new();
    for (label, note) in [("round1", &note1), ("latest", &note2)] {
        for (kname, keys) in [
            ("ed25519", vec![ed.clone()]),
            ("hybrid", vec![hybrid.clone()]),
            ("both", vec![ed.clone(), hybrid.clone()]),
        ] {
            let r = Checkpoint::from_signed_note(note, &keys);
            emit(
                &mut all_ok,
                "checkpoint_signature",
                format!("\"checkpoint\":\"{label}\",\"keys\":\"{kname}\","),
                r.as_ref().map(|_| ()).map_err(|e| e.to_string()),
            );
        }
        match Checkpoint::from_signed_note(note, &[ed.clone(), hybrid.clone()]) {
            Ok(cp) => cps.push(cp),
            Err(_) => return false,
        }
    }
    let (cp1, cp2) = (&cps[0], &cps[1]);
    let size = cp2.size();

    // The root recomputed from the hash tiles on disk, by the library's read path.
    let reader = FsReader(log.to_path_buf());
    let r = recompute_root_via(&reader, size)
        .map_err(|e| format!("{e:?}"))
        .and_then(|root| if &root == cp2.root_hash() { Ok(()) } else { Err(format!("tiles give {}", hex(&root))) });
    emit(&mut all_ok, "root_from_tiles", format!("\"size\":{size},\"root\":\"{}\",", hex(cp2.root_hash())), r);

    // The entries read back from the entry bundles; each must hash to its tile slot.
    let mut entries: Vec<Vec<u8>> = Vec::new();
    let mut tile_hashes: Vec<Hash> = Vec::new();
    for t in tiles_for_size(size).into_iter().filter(|t| t.level() == 0) {
        let b = reader.read_entry_bundle(&t).unwrap();
        let mut i = 0;
        while i + 2 <= b.len() {
            let n = u16::from_be_bytes([b[i], b[i + 1]]) as usize;
            entries.push(b[i + 2..(i + 2 + n).min(b.len())].to_vec());
            i += 2 + n;
        }
        tile_hashes.extend(t.hashes(&reader.read_tile(&t).unwrap()).unwrap());
    }
    let r = if entries.len() as u64 == size { Ok(()) } else { Err(format!("{} entries in the bundles", entries.len())) };
    emit(&mut all_ok, "entry_count", format!("\"size\":{size},"), r);

    // Proofs are generated from the tile hashes (what a monitor holds) and verified
    // against the signed checkpoints with the entry bytes read from the bundles.
    let mut tree = MerkleTree::new();
    for h in &tile_hashes {
        tree.push_leaf_hash(*h);
    }
    for (i, e) in entries.iter().enumerate() {
        let i = i as u64;
        if i >= tree.size() {
            break;
        }
        let proof: Vec<Vec<u8>> = tree.inclusion_proof(i, size).iter().map(|h| h.to_vec()).collect();
        let r = cp2.verify_inclusion(i, &hash_leaf(e), &proof).map_err(|e| e.to_string());
        let path: Vec<String> = proof.iter().map(|h| format!("\"{}\"", hex(h))).collect();
        emit(
            &mut all_ok,
            "inclusion",
            format!("\"index\":{i},\"size\":{size},\"leaf_hash\":\"{}\",\"proof\":[{}],", hex(&hash_leaf(e)), path.join(",")),
            r,
        );
    }
    let proof: Vec<Vec<u8>> = tree.consistency_proof(cp1.size(), size).iter().map(|h| h.to_vec()).collect();
    let path: Vec<String> = proof.iter().map(|h| format!("\"{}\"", hex(h))).collect();
    let r = cp1.verify_consistency(cp2, &proof).map_err(|e| e.to_string());
    emit(
        &mut all_ok,
        "consistency",
        format!(
            "\"size1\":{},\"size2\":{size},\"root1\":\"{}\",\"root2\":\"{}\",\"proof\":[{}],",
            cp1.size(),
            hex(cp1.root_hash()),
            hex(cp2.root_hash()),
            path.join(",")
        ),
        r,
    );
    all_ok
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    match a.get(1).map(String::as_str) {
        Some("build") if a.len() == 4 => build(Path::new(&a[2]), Path::new(&a[3])),
        Some("verify") if a.len() == 6 => {
            if !verify(Path::new(&a[2]), Path::new(&a[3]), Path::new(&a[4]), Path::new(&a[5])) {
                std::process::exit(1);
            }
        }
        _ => {
            eprintln!("usage: mlogcap build OUT ENTRIES | mlogcap verify LOG ED_VKEY HYBRID_VKEY ROUND1_CHECKPOINT");
            std::process::exit(2);
        }
    }
}
