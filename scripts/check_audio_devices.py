"""CLI diagnostic script to inspect Windows audio endpoints and VB-CABLE detection."""

from __future__ import annotations

import json

from linguabridge_audio import build_routing_recommendation, create_audio_backend


def main() -> None:
    backend = create_audio_backend(allow_mock_fallback=True)
    devices = backend.list_devices()
    rec = build_routing_recommendation(devices)
    print(f"Backend: {backend.kind.value}")
    print(f"Detected endpoints: {len(devices)}")
    for d in devices:
        tags = []
        if d.is_default_input:
            tags.append("DEFAULT_IN")
        if d.is_default_output:
            tags.append("DEFAULT_OUT")
        if d.is_loopback:
            tags.append("LOOPBACK")
        if d.is_virtual_cable:
            tags.append("VB_CABLE")
        print(f"  [{d.id}] {d.name} ({d.host_api}) {' '.join(tags)}")
    print("\nRecommendation:")
    print(json.dumps(rec.to_dict(), indent=2))
    backend.close()


if __name__ == "__main__":
    main()
