#!/usr/bin/env bash
# Tor ko Pakistan ke exit par chalata hai (port 9150) aur check karta hai ke
# Khaadi pk site de raha hai. GITHUB_OUTPUT mein ok=true/false likhta hai.
# Kabhi fail nahi hota: ok=false ho to sirf Khaadi skip hoga, baqi brands chalte hain.
set +e
sudo apt-get update -qq
sudo apt-get install -y -qq tor || { echo "ok=false" >> "$GITHUB_OUTPUT"; exit 0; }
sudo systemctl stop tor 2>/dev/null
mkdir -p /tmp/tor-data && chmod 700 /tmp/tor-data
printf 'SocksPort 127.0.0.1:9150\nExitNodes {pk}\nStrictNodes 1\nDataDirectory /tmp/tor-data\nLog notice file /tmp/tor.log\n' > /tmp/torrc
tor -f /tmp/torrc --RunAsDaemon 1
for i in $(seq 1 30); do
  out=$(curl -s -m 25 -o /dev/null -w '%{http_code} %{url_effective}' -L --socks5-hostname 127.0.0.1:9150 https://pk.khaadi.com/sale/)
  echo "try $i: $out"
  case "$out" in
    "200 https://pk.khaadi.com/"*)
      echo "Exit country (best effort):"
      curl -s -m 20 --socks5-hostname 127.0.0.1:9150 https://ipinfo.io/country || echo "lookup blocked"
      tail -n 3 /tmp/tor.log
      echo "ok=true" >> "$GITHUB_OUTPUT"
      exit 0
      ;;
  esac
  sleep 10
done
tail -n 5 /tmp/tor.log
echo "ok=false" >> "$GITHUB_OUTPUT"
echo "Tor/Khaadi tayyar nahi hua, Khaadi is run mein skip hoga."
exit 0
