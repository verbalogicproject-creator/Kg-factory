# aria-core

Aria voice/audio/persona/knowledge orchestrator. Lifts the production-validated `src/lib/aria-core/` from ARIA-Therapeutic (live at aria.verbalogix.com) into `modules/aria-core/src/`, augments with a SAG adapter that routes every command through `POST /api/sag/operation`.

This is the layer that turns Aria into Atlas: same engine, equipped with the map.

See `start-here.md` for routing, `aria-core.ctx` for cluster topology, `aria-core.md` for node detail.

**Status:** Stage 1 scaffold (docs + alias). Source lift pending follow-up commits.
