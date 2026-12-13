# jp-pool

Auto-refreshed Japan-only Mihomo proxy-provider pool built from the public
[VPN Gate](https://www.vpngate.net/) volunteer node list, using
[erick-hj010/vpngate-auto-sub](https://github.com/erick-hj010/vpngate-auto-sub)
(MIT, see `LICENSE.upstream`).

- `jp-pool.yaml` — provider file, refreshed every 6 hours by GitHub Actions.
  `HOME-` nodes are residential exits; `SPARE-` nodes are the shared
  public-vpn relay segment, kept only as last-resort spares. TCP only.
- Contains only public node data (VPN Gate nodes use the public `vpn`/`vpn`
  login). No personal subscription, token, or credential is stored here.
- Intended to sit behind a front proxy via Mihomo `dialer-proxy`
  (`proxy-providers.<name>.override.dialer-proxy`). Direct OpenVPN
  handshakes from mainland China are interfered with and will mostly fail.
- Volunteer nodes die without notice; the pool is a best-effort exit for
  browsing and region checks, not for important accounts or payments.
