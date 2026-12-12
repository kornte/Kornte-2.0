# Kornte Local ONVIF / RTSP CCTV Bridge (`v1.0.0`)

Lightweight, stdlib-only local LAN/VLAN daemon deployed beside customer NVRs, DVRs, and IP cameras (Hikvision, Dahua, Uniview, Axis, ONVIF).

- **Zero video BLOBs sent to Kornte ERP** — strictly probes reachability, sends heartbeats, pushes analytics alerts, and indexes NVR playback metadata.
- **No plaintext camera credentials in ERP** — NVR/RTSP credentials stay on the local LAN/relay vault.
- **Honest browser live-view architecture**: Web browsers cannot play raw RTSP directly. Run a local media relay (e.g. MediaMTX or go2rtc) on the site server to publish authenticated HLS/WebRTC URLs referenced by `cctv.camera.web_hls_url`.

```bash
python3 /opt/kornte/tools/kornte_cctv_bridge/kornte_cctv_bridge.py --self-test
```
