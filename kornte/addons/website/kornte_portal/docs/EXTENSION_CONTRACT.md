# Kornte Portal extension contract

An extension depends on `website`, inherits `portal.workspace.registry`, and cooperatively appends navigation, widgets and quick actions with `super()`. Every URL must be owned by the extension controller. The core never probes or invents routes.
