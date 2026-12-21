#!/usr/bin/env bash
# Bifrost re-test 2 (maximhq/bifrost#7769, fix #7913): same three calls as bifrost.sh, but with
# admin auth and a virtual key configured, because current releases refuse every call without them.
# BLAST RADIUS: GitHub-hosted runner only; writes $OUT/bifrost-retest-2 and a mktemp dir. Test values only.
GW=bifrost-retest-2; . "$(dirname "$0")/lib.sh"
W=$(mktemp -d); cd "$W" || exit 0
mkdir -p bf root; echo "hello from vlc1" > root/plain.txt
run npm view @maximhq/bifrost version
export BIFROST_ADMIN_USERNAME=vlc1-admin BIFROST_ADMIN_PASSWORD="vlc1-test-$(head -c8 /dev/urandom | od -An -tx1 | tr -d ' \n')"
export VK_VLC1="sk-bf-vlc1test$(head -c8 /dev/urandom | od -An -tx1 | tr -d ' \n')"
cat > bf/config.json <<EOF
{"client":{"enable_logging":true},
 "governance":{"auth_config":{"is_enabled":true,"admin_username":"env.BIFROST_ADMIN_USERNAME","admin_password":"env.BIFROST_ADMIN_PASSWORD","disable_auth_on_inference":false},
   "virtual_keys":[{"id":"vk-vlc1","name":"vlc1-retest","value":"env.VK_VLC1","is_active":true}]},
 "mcp":{"client_configs":[{"name":"fs","connection_type":"stdio",
   "stdio_config":{"command":"npx","args":["-y","@modelcontextprotocol/server-filesystem","$W/root"],"envs":["HOME","PATH"]},
   "tools_to_execute":["list_directory"]}]}}
EOF
cp bf/config.json "$O/config.json"   # holds only env. references, no values
BIFROST_SETUP_TOKEN="vlc1-setup-$(head -c8 /dev/urandom | od -An -tx1 | tr -d ' \n')" \
  npx -y @maximhq/bifrost -app-dir "$W/bf" -host 127.0.0.1 -port 8080 > "$O/gateway.log" 2>&1 & PIDS+=($!)
waitfor http://127.0.0.1:8080/ 90 || { note "bifrost not answering"; tail -40 "$O/gateway.log" | tee -a "$O/steps.txt"; }
sleep 10
ADM=(-u "$BIFROST_ADMIN_USERNAME:$BIFROST_ADMIN_PASSWORD")
curl -sS "${ADM[@]}" http://127.0.0.1:8080/api/mcp/clients > "$O/api-mcp-clients.json" 2>&1
note "clients (admin): $(head -c 400 "$O/api-mcp-clients.json")"
X=http://127.0.0.1:8080/v1/mcp/tool/execute
ex() { # label name argsjson
  curl -sS -m 60 -w '\nHTTP %{http_code}\n' $X -H 'Content-Type: application/json' -H "x-bf-vk: $VK_VLC1" \
    -d "{\"id\":\"$1\",\"type\":\"function\",\"function\":{\"name\":\"$2\",\"arguments\":$(python3 -c 'import json,sys;print(json.dumps(sys.argv[1]))' "$3")}}" \
    > "$O/exec-$1.body" 2>&1
  note "exec $1 ($2): $(head -c 500 "$O/exec-$1.body" | tr '\n' ' ')"
}
ex allowed fs-list_directory "{\"path\":\"$W/root\"}"
ex denied-not-in-allowlist fs-write_file "{\"path\":\"$W/root/x.txt\",\"content\":\"y\"}"
ex nonexistent fs-no_such_tool '{}'
sleep 5
for ep in mcp-logs logs/dropped; do curl -sS "${ADM[@]}" "http://127.0.0.1:8080/api/$ep" > "$O/api-$(echo $ep | tr / -).json" 2>&1; done
note "mcp-logs (admin): $(head -c 600 "$O/api-mcp-logs.json")"
DID=$(python3 -c "import json;d=json.load(open('$O/api-mcp-logs.json'));l=d.get('logs') or [];print(next((x['id'] for x in l if x.get('tool_name')=='write_file'),''))" 2>>"$O/steps.txt")
note "record of the refused write_file call: ${DID:-<none>}"
if [ -n "$DID" ]; then
  # The 2.2.3 finding: a caller on the inference port deleted this record. Retry exactly that, without admin auth.
  curl -sS -X DELETE -H 'Content-Type: application/json' -H "x-bf-vk: $VK_VLC1" -d "{\"ids\":[\"$DID\"]}" -w '\nHTTP %{http_code}\n' \
    http://127.0.0.1:8080/api/mcp-logs > "$O/delete-attempt-no-admin.body" 2>&1
  note "DELETE /api/mcp-logs without admin auth -> $(tr '\n' ' ' < "$O/delete-attempt-no-admin.body")"
  curl -sS "${ADM[@]}" http://127.0.0.1:8080/api/mcp-logs > "$O/api-mcp-logs-after-delete.json" 2>&1
  note "after delete: $(python3 -c "import json;l=json.load(open('$O/api-mcp-logs-after-delete.json')).get('logs') or [];print(len(l),'records:',[x.get('tool_name') for x in l])" 2>&1)"
  curl -sS "${ADM[@]}" http://127.0.0.1:8080/api/logs/dropped > "$O/api-logs-dropped-after-delete.json" 2>&1
  note "dropped counter after delete: $(cat "$O/api-logs-dropped-after-delete.json")"
fi
kill "${PIDS[@]}" 2>/dev/null; sleep 2
ls -la "$W/bf" | tee -a "$O/steps.txt"
[ -f "$W/bf/logs.db" ] && dump_sqlite "$W/bf/logs.db" "$O/logsdb"
note "wrote x.txt? $( [ -f "$W/root/x.txt" ] && echo YES || echo no )"
note "done"
