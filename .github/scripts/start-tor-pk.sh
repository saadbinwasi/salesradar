#!/usr/bin/env bash
# Tor chalata hai (port 9150, US exits ke baghair) aur check karta hai ke Khaadi
# pk site de raha hai. GITHUB_OUTPUT mein ok=true/false likhta hai.
# Kabhi fail nahi hota: ok=false ho to sirf Khaadi skip hoga, baqi brands chalte hain.
set +e
sudo apt-get update -qq
sudo apt-get install -y -qq tor || { echo "ok=false" >> "$GITHUB_OUTPUT"; exit 0; }
sudo systemctl stop tor 2>/dev/null
mkdir -p /tmp/tor-data && chmod 700 /tmp/tor-data
printf 'SocksPort 127.0.0.1:9150\nExcludeExitNodes {us}\nStrictNodes 1\nMaxCircuitDirtiness 86400\nDataDirectory /tmp/tor-data\nLog notice file /tmp/tor.log\n' > /tmp/torrc

start_tor() { tor -f /tmp/torrc --RunAsDaemon 1; }
probe_speed() {
  curl -s -m 25 -o /dev/null --socks5-hostname 127.0.0.1:9150 https://pk.khaadi.com/sale/ >/dev/null 2>&1
  for k in 1 2 3; do
    curl -s -m 25 -o /dev/null -w '%{time_total}\n' --socks5-hostname 127.0.0.1:9150 https://pk.khaadi.com/sale/
  done | awk '{s+=$1} END{printf "%.1f", s/NR}'
}

start_tor

for i in $(seq 1 24); do
  out=$(curl -s -m 25 -o /dev/null -w '%{http_code} %{url_effective}' -L --socks5-hostname 127.0.0.1:9150 https://pk.khaadi.com/sale/)
  echo "try $i: $out"
  limit=7
  [ "$i" -gt 6 ] && limit=12
  [ "$i" -gt 14 ] && limit=25
  case "$out" in
    "200 https://pk.khaadi.com/"*)
      avg=$(probe_speed)
      echo "speed probe: avg ${avg}s per page (limit ${limit}s)"
      if awk -v a="$avg" -v l="$limit" 'BEGIN{exit !(a > l)}'; then
        echo "Exit dheema hai, naya circuit ke liye Tor restart..."
        pkill -x tor
        sleep 3
        start_tor
        sleep 8
        continue
      fi
      echo "Exit IP (best effort):"
      curl -s -m 20 --socks5-hostname 127.0.0.1:9150 https://api.ipify.org || echo "lookup failed"
      echo
      tail -n 3 /tmp/tor.log
      echo "ok=true" >> "$GITHUB_OUTPUT"
      exit 0
      ;;
    000*)
      ;;
    *)
      echo "Khaadi ne is exit ko redirect kiya, naya circuit ke liye Tor restart..."
      pkill -x tor
      sleep 3
      start_tor
      ;;
  esac
  sleep 8
done
tail -n 5 /tmp/tor.log
echo "ok=false" >> "$GITHUB_OUTPUT"
echo "Tor/Khaadi tayyar nahi hua, Khaadi is run mein skip hoga."
exit 0
