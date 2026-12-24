#!/usr/bin/env bash
# Replace the running data container without refusing requests.
#
#   replace-data.sh -f compose.yaml [-f overlay.yaml ...]
#
# Run it in the deployment folder. The -f files describe the new version. A temporary
# container of that version answers under the live name while compose replaces the live one,
# so the proxy always finds a listening address. It relies on the proxy looking the name up
# again for new requests and trying the next address when a connection is refused. It needs
# root or passwordless sudo, nsenter and iptables.
set -euo pipefail

project=${MEDIA_BRIDGE_PROJECT:-media-bridge}
service=${MEDIA_BRIDGE_SERVICE:-media-bridge-data}
network=${MEDIA_BRIDGE_PROXY_NETWORK:-media-bridge_product}
# Longer than the proxy waits for an answer (115 s), so running requests can finish.
drain=${MEDIA_BRIDGE_DRAIN_SECONDS:-130}
# Longer than the proxy remembers an address (10 s).
settle=${MEDIA_BRIDGE_SETTLE_SECONDS:-15}
port=${MEDIA_BRIDGE_DATA_PORT:-8001}
root=; [ "$(id -u)" = 0 ] || root="sudo -n"
live=${project}-${service}-1
next=${project}-${service}-next

[ $# -gt 0 ] || { echo "usage: $0 -f compose.yaml [-f overlay.yaml ...]" >&2; exit 2; }
compose() { docker compose -p "$project" "${files[@]}" "$@" </dev/null; }
files=("$@")
say() { echo "$(date -u +%FT%TZ) $*"; }
address() {
  docker inspect "$1" --format "{{(index .NetworkSettings.Networks \"$network\").IPAddress}}"
}
# A connection that is accepted just as the server stops is reset, and the proxy does not repeat
# a request it has already sent. Refusing new connections first lets the running ones finish.
refuse_new() {
  $root nsenter -t "$(docker inspect "$1" --format '{{.State.Pid}}')" -n iptables -I INPUT \
    ! -i lo -p tcp --syn --dport "$port" -j REJECT --reject-with tcp-reset
  sleep 1
}
healthy() {
  for _ in $(seq 90); do
    [ "$(docker inspect "$1" --format '{{.State.Health.Status}}' 2>/dev/null)" = healthy ] && return
    sleep 1
  done
  say "$1 did not become healthy"; docker logs --tail 20 "$1" 2>&1 || true
  return 1
}

docker inspect "$live" >/dev/null
$root nsenter --version >/dev/null
$root iptables --version >/dev/null
if docker inspect "$next" >/dev/null 2>&1; then
  echo "$next already exists; look at it before replacing again" >&2; exit 1
fi

say "starting $next"
compose run -d --no-deps --pull never --name "$next" "$service" >/dev/null
if ! healthy "$next"; then
  docker rm -f "$next" >/dev/null
  say "stopped before touching $live"; exit 1
fi
docker network disconnect "$network" "$next"
docker network connect --alias "$live" --alias "$service" "$network" "$next"
sleep "$settle"

say "replacing $live"
# From here on a failure leaves the temporary container answering.
trap 'say "failed; $next still answers under the live name, so keep it until $live is healthy"' ERR
refuse_new "$live"
compose up -d --force-recreate --no-deps --no-build --pull never --timeout "$drain" "$service"
healthy "$live"
sleep "$settle"

say "removing $next"
image=$(docker inspect "$next" --format '{{.Config.Image}}')
old=$(address "$next")
refuse_new "$next"
docker stop --timeout "$drain" "$next" >/dev/null
# The proxy may still try the freed address for a while. Nothing there would mean waiting for
# its connect timeout, so an idle container takes the address and refuses at once.
docker run -d --rm --init --name "$next-address" --network "$network" --entrypoint sleep \
  "$image" "$settle" >/dev/null
[ "$(address "$next-address")" = "$old" ] || say "address $old was not kept; some requests may be slow"
sleep "$settle"
docker rm "$next" >/dev/null
trap - ERR
say "done: $(docker inspect "$live" --format '{{.Config.Image}}')"
