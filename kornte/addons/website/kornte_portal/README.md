# Kornte Portal inside Website

The formerly separate `user_portal` functionality now loads as part of Website.
Use `/my`; `/workspace` bookmarks remain available. Extensions depend on
`website`, extend `portal.workspace.registry`, and use `website.workspace_shell`.
See `NOTICE.md` and `docs/EXTENSION_CONTRACT.md`. Existing `user_portal.company_…`
configuration keys and sidebar preference keys are intentionally preserved.
Existing databases require the pre-upgrade procedure in the release guide.
