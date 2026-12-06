CREATE TABLE _secure_log_migrations (
                version INTEGER PRIMARY KEY,
                applied TEXT NOT NULL DEFAULT (datetime('now'))
            );
CREATE TABLE secure_log (
    seqno             INTEGER PRIMARY KEY,
    stream_id         TEXT NOT NULL,
    session_id        TEXT NOT NULL,
    boot_id           TEXT NOT NULL,
    timestamp         TEXT NOT NULL,
    event_type        TEXT NOT NULL,
    severity          TEXT NOT NULL,
    producer          TEXT NOT NULL,
    payload_encoding  TEXT NOT NULL,
    payload           BLOB NOT NULL,
    prev_entry_hash   BLOB NOT NULL,
    entry_hash        BLOB NOT NULL
);
CREATE INDEX idx_secure_log_stream ON secure_log(stream_id, seqno);
CREATE INDEX idx_secure_log_type   ON secure_log(event_type);
CREATE TABLE secure_log_segments (
    segment_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    stream_id            TEXT NOT NULL,
    seq_start            INTEGER NOT NULL,
    seq_end              INTEGER NOT NULL,
    merkle_root          BLOB NOT NULL,
    last_entry_hash      BLOB NOT NULL,
    prev_checkpoint_hash BLOB NOT NULL,
    closed_at            TEXT NOT NULL,
    signature            BLOB,
    signer_identity      TEXT
);
CREATE TABLE sqlite_sequence(name,seq);
CREATE INDEX idx_secure_log_segments_stream
    ON secure_log_segments(stream_id, segment_id);
CREATE TABLE secure_log_segment_entries (
    segment_id   INTEGER NOT NULL REFERENCES secure_log_segments(segment_id),
    seqno        INTEGER NOT NULL,
    leaf_index   INTEGER NOT NULL,
    PRIMARY KEY (segment_id, seqno)
);
CREATE INDEX idx_secure_log_segment_entries_seqno
    ON secure_log_segment_entries(seqno);
CREATE TABLE witness_log (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    stream_id            TEXT NOT NULL,
    segment_id           INTEGER NOT NULL,
    seq_start            INTEGER NOT NULL,
    seq_end              INTEGER NOT NULL,
    checkpoint_hash_hex  TEXT NOT NULL,
    signature_hex        TEXT NOT NULL,
    signer_identity      TEXT NOT NULL,
    received_at          TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX idx_witness_log_stream
    ON witness_log(stream_id, segment_id);
CREATE TABLE secure_log_streams (
    name           TEXT PRIMARY KEY,
    tier           TEXT NOT NULL DEFAULT 'public',
    description    TEXT,
    created_at     TEXT NOT NULL DEFAULT (datetime('now')),
    deprecated_at  TEXT
);
