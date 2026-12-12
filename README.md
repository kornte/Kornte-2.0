# Kornte Server 2.0 — fresh-install source

This distribution is a coordinated technical rebrand for **new installations**.
The Python package and source directory are `kornte`, and the source and installed
launcher is `kornte-bin`. This is a clean namespace break: existing databases,
third-party add-ons, old commands, configuration keys and old web routes are not
supported or aliased. Do not run it against an existing production database.

## Get started (Linux / WSL)

1. Install a supported Python (3.10–3.13), PostgreSQL 13 or later, and any native
   build dependencies listed by the packages in `requirements.txt`. Use a
   dedicated, restricted operating-system account and PostgreSQL role.
2. Create and activate a virtual environment, then install the package:

   ```sh
   python3 -m venv .venv
   . .venv/bin/activate
   python -m pip install --upgrade pip setuptools wheel
   python -m pip install -r requirements.txt
   python -m pip install --no-deps .
   kornte-bin --version
   ```

3. Copy `kornte.conf.example` to a protected location. Set database access and
   an appropriate `addons_path`. The example disables the database manager;
   if enabling it, set a unique strong master password and restrict access.
   Keep passwords outside source control and restrict config-file permissions.
4. Create a **new empty** database whose ownership/access matches the PostgreSQL
   role, then initialize the application (replace placeholders):

   ```sh
   kornte-bin -c /secure/path/kornte.conf -d NEW_DATABASE \
     -i web,website,point_of_sale --without-demo=True --stop-after-init
   kornte-bin -c /secure/path/kornte.conf -d NEW_DATABASE
   ```

   Configure HTTPS, firewall, reverse proxy and outbound integrations before
   production. Change initial application-user credentials immediately and
   deploy behind trusted network controls. Consult `--help` for CLI options.

## Important limitations

* The Windows/IoT installer scripts are present for source completeness but
  intentionally fail to compile until reviewed and tested. Use the manual
  installation path; Windows native installation has not been validated.
* Hosted integrations are not automatically transferred. Configure and test
  your own providers. The IAP guard requires an explicitly configured,
  non-legacy HTTPS service; see `KORNTE_FRESH_INSTALL_NOTES.md`.
* Licenses and original authorship are preserved. Some supplied theme components
  have proprietary notices. Confirm rights to modify and redistribute them.
* No upgrade or data migration is provided. Existing company/customer data is
  not modified by this source package. Some upstream URLs and old names remain
  solely for notices, attribution, historic tests and security blocking.

See `KORNTE_FRESH_INSTALL_NOTES.md` and the included licensing files.
