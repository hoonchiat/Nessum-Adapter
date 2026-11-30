# Host integration for options B and C

Option C is the selected design, so these are the host files to install.

Options B and C replace the i.MX RT1062 with fixed-function chips (see
[`../../../docs/ALTERNATIVES.md`](../../../docs/ALTERNATIVES.md)). The host side changes:

| File | Purpose |
|---|---|
| [`kernel.config`](kernel.config) | `asix` (AX88772C, v1) and `smsc95xx` (LAN9500Ai, v2.0); for option C, `cp210x` (CP2102N) + the AM62x USB host |
| [`70-nessum-options-bc.rules`](70-nessum-options-bc.rules) | Names the bridge `eth2`; option C: `/dev/nessum-mgmt` for the CP2102N |
| [`nessum-udev-id`](nessum-udev-id) | Option C udev helper: recognises the adapter by USB topology (a hub carrying both the bridge, AX88772C or LAN9500Ai, and the CP2102N), so no custom USB strings are needed. Install to `/usr/local/lib/nessum/`. |

The option A files still apply unchanged: [`../20-nessum.network`](../20-nessum.network)
(networkd config for `eth2`). [`../10-nessum.link`](../10-nessum.link) and
[`../70-nessum.rules`](../70-nessum.rules) are option A only (they match the `cdc_ncm`
driver and our own VID:PID).

Differences the host software will see:

- `ethtool -i eth2` reports driver `asix` (v1, AX88772C) or `smsc95xx` (v2.0 rev 0.7+, LAN9500Ai:
  the AX88772C only comes as a 0…70 °C part, and v2.0 must run at −40…+70 °C).
- **Correction ([v2 review R-E1](../../../docs/v2/REVIEW.md)):** with Reverse-RMII the in-kernel
  `asix` driver finds no PHY, so `eth2` does not come up. The v2.0 board uses the bridge's
  internal PHY (PHY-to-PHY link); there the carrier follows that on-board link. `smsc95xx`
  likewise needs its internal PHY (it refuses to bind without one).
- *(v1 text)* **Carrier is always up at 100 Mbit/s full duplex.** Reverse-RMII has no PHY link, so
  Linux cannot see whether the adapter has joined a Nessum network. Option C can read
  the real state over `/dev/nessum-mgmt` (SC1320A command set TBD). Option B cannot.
- The MAC can be changed by root (`ethtool -E` on the bridge EEPROM, or `ip link set
  address` at runtime). There is no hardware lock in options B and C.
