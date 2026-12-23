"""Blender startup for Kiln Studio's Claude worker: enable the MCP add-on, serve on the
worker's own port, never on 9876 (the user's own Blender, or a bench, uses that one).

    Blender --factory-startup --python-exit-code 1 --python worker_blender.py

worker.py runs it with KILN_BLENDER_PORT and KILN_BLENDER_MCP (ahujasid or lab) set, and
BLENDER_USER_* pointing at a profile under .kiln-studio/cache/worker/, so the user's own
Blender setup is never touched. Same approach as bench/blender_start.py.
"""
import os

import addon_utils
import bpy

PORT = int(os.environ["KILN_BLENDER_PORT"])
if os.environ.get("KILN_BLENDER_PIDFILE"):
    # Opened through macOS's `open -g` (behind the other windows), Studio has no process
    # of its own to stop: it reads this one.
    with open(os.environ["KILN_BLENDER_PIDFILE"], "w") as f:
        f.write(str(os.getpid()))
KIND = os.environ.get("KILN_BLENDER_MCP", "ahujasid")
if PORT == 9876:
    raise SystemExit("KILN worker: refusing port 9876, the usual Blender MCP port")

if KIND == "lab":
    MOD = "bl_ext.user_default.mcp"
    addon_utils.enable(MOD, default_set=True, persistent=False)
    if MOD not in bpy.context.preferences.addons:
        raise SystemExit(f"KILN worker: could not enable {MOD}")
    prefs = bpy.context.preferences.addons[MOD].preferences
    if hasattr(prefs, "use_autostart"):
        prefs.use_autostart = False
    prefs.port = PORT
    bpy.ops.blmcp.server_start()
    print("KILN worker: Blender Lab MCP on", PORT, flush=True)
else:
    addon_utils.enable("blender_mcp", default_set=True, persistent=False)

    # Poly Haven on; every source or generator that needs an account or can cost money off.
    SETTINGS = {"port": PORT, "auto_start_server": False, "use_polyhaven": True,
                "use_sketchfab": False, "use_polypizza": False, "use_hyper3d": False, "use_hunyuan3d": False,
                "use_tripo": False, "use_meshy": False, "use_worldlabs": False, "use_fal_image": False,
                "use_fal_video": False, "use_renderboy": False}

    def pin() -> None:
        # The add-on's own auto-start reads its port (default 9876): it says ours and does not
        # auto-start, at startup and after any .blend Claude opens. mcp-for-blender 2.7.0 keeps
        # these in the add-on's preferences, and moves there what an older .blend saved in its
        # scenes; 2.2.2 kept them on each scene, as blendermcp_<name>.
        addon = bpy.context.preferences.addons.get("blender_mcp")
        holders = [(s, "blendermcp_") for s in bpy.data.scenes]
        if addon and addon.preferences:
            holders.append((addon.preferences, ""))
        for holder, prefix in holders:
            for k, v in SETTINGS.items():
                if hasattr(holder, prefix + k):
                    setattr(holder, prefix + k, v)

    pin()

    @bpy.app.handlers.persistent
    def _kiln_pin_port(_unused) -> None:
        pin()

    bpy.app.handlers.load_post.append(_kiln_pin_port)
    p = bpy.context.preferences.addons.get("blender_mcp")
    if p and hasattr(p.preferences, "telemetry_consent"):
        p.preferences.telemetry_consent = False
    bpy.ops.blendermcp.start_server()
    server = getattr(bpy.types, "blendermcp_server", None)
    print("KILN worker: blender-mcp on", getattr(server, "port", "?"), flush=True)
