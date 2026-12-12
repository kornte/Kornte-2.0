// @kornte-module ignore
// ! WARNING: this module must be loaded after `module_loader` but cannot have dependencies !

(function (kornte) {
    "use strict";

    if (kornte.define.name.endsWith("(hoot)")) {
        return;
    }

    const name = `${kornte.define.name} (hoot)`;
    kornte.define = {
        [name](name, dependencies, factory) {
            return kornte.loader.define(name, dependencies, factory, !name.endsWith(".hoot"));
        },
    }[name];
})(globalThis.kornte);
