#!/bin/sh
set -eu

cd /opt/histor-log-v2
test -s witnesses.json || exit 0

exec docker run --rm --name histor-log-v2-witness-push --network host \
    --read-only --tmpfs /tmp --cap-drop ALL --security-opt no-new-privileges \
    --env-file operator.env --entrypoint python \
    -v /opt/histor-log-v2/witnesses.json:/witnesses.json:ro \
    -v /srv/histor-log-v2/witness-push:/state \
    "$(docker inspect histor-log-v2-log-1 --format '{{.Image}}')" \
    -m histor witness-submit --log http://127.0.0.1:9491 \
    --witnesses-file /witnesses.json --state /state/witness-push-state.json \
    --budget-db /state/requests.sqlite --max-qpd 96 --submit-to-log
