# -*- coding: utf-8 -*-
"""Disposable-staging pre-upgrade from the previous Addons88 release ONLY.

Use with --pre-upgrade-scripts and -u website,helpdesk,studio,kornte_hotel.
This does not support arbitrary production customizations, partner_workspace,
older vendor versions, or a missing/mismatched source/filestore backup.
Run against a backed-up clone, with workers and network integrations stopped.
The surrounding transaction is expected to roll back if any assertion fails.
"""
import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    cr.execute("SELECT id, state FROM ir_module_module WHERE name = %s", ('user_portal',))
    old = cr.fetchone()
    if not old:
        _logger.info('Portal retirement: no previous user_portal module row; nothing to migrate.')
        return
    cr.execute("SELECT state FROM ir_module_module WHERE name = %s", ('website',))
    website = cr.fetchone()
    if not website or website[0] not in ('installed', 'to upgrade'):
        raise RuntimeError('Portal retirement requires the previous Website module to be installed.')
    if old[1] not in ('installed', 'to upgrade'):
        cr.execute("SELECT count(*) FROM ir_model_data WHERE module = 'user_portal'")
        if cr.fetchone()[0]:
            raise RuntimeError('Unexpected residual user_portal XML IDs; inspect the database manually before migration.')
        _logger.info('Portal retirement: module already retired; no XML IDs remain.')
        return
    cr.execute("""
        SELECT DISTINCT m.name FROM ir_module_module m
        JOIN ir_module_module_dependency d ON d.module_id = m.id
        WHERE d.name = 'user_portal'
          AND m.state IN ('installed','to upgrade','to install')
          AND m.name NOT IN ('helpdesk','studio') ORDER BY m.name
    """)
    unexpected = [row[0] for row in cr.fetchall()]
    if unexpected:
        raise RuntimeError('Unsupported installed user_portal dependents: %s. Port and review these extensions first.' % ', '.join(unexpected))
    cr.execute("""
        SELECT o.name, o.model, o.res_id, n.model, n.res_id
        FROM ir_model_data o JOIN ir_model_data n ON n.module='website' AND n.name=o.name
        WHERE o.module='user_portal' ORDER BY o.name
    """)
    collisions = cr.fetchall()
    different = [row for row in collisions if (row[1], row[2]) != (row[3], row[4])]
    if different:
        raise RuntimeError('Conflicting Website XML IDs; resolve manually before migration: %s' % ', '.join(row[0] for row in different[:20]))
    if collisions:
        # Delete only duplicate aliases to the same record, never the underlying record.
        cr.execute("""DELETE FROM ir_model_data o USING ir_model_data n
                    WHERE o.module='user_portal' AND n.module='website' AND n.name=o.name
                      AND n.model=o.model AND n.res_id IS NOT DISTINCT FROM o.res_id""")
    cr.execute("UPDATE ir_model_data SET module='website' WHERE module='user_portal'")
    moved = cr.rowcount
    cr.execute("UPDATE ir_ui_view SET key='website.' || substr(key, 13) WHERE key LIKE 'user_portal.%'")
    # JavaScript and SCSS must live under Website's /static/src for the asset
    # compiler. Non-src resources (for example description images) retain their
    # separate destination. Rewrite custom stored views in the same order.
    cr.execute("""UPDATE ir_ui_view SET arch_db = replace(replace(replace(arch_db::text,
                    'user_portal/static/src/', 'website/static/src/kornte_portal/'),
                    'user_portal/static/', 'website/static/kornte_portal/'),
                    'user_portal.', 'website.')::jsonb
                  WHERE arch_db::text LIKE '%user_portal.%' OR arch_db::text LIKE '%user_portal/static/%'""")
    cr.execute("""UPDATE ir_ui_view SET arch_fs = 'website/kornte_portal/' || substr(arch_fs, 13)
                  WHERE arch_fs LIKE 'user_portal/%'""")
    cr.execute("""UPDATE ir_act_url SET url=replace(replace(url,
                    '/user_portal/static/src/', '/website/static/src/kornte_portal/'),
                    '/user_portal/static/', '/website/static/kornte_portal/')
                  WHERE url LIKE '%/user_portal/static/%'""")
    # Studio already depended on Website; avoid a duplicate dependency row.
    cr.execute("""DELETE FROM ir_module_module_dependency d USING ir_module_module m
                  WHERE d.module_id=m.id AND m.name IN ('helpdesk','studio') AND d.name='user_portal'
                    AND EXISTS (SELECT 1 FROM ir_module_module_dependency w
                                WHERE w.module_id=d.module_id AND w.name='website')""")
    cr.execute("""UPDATE ir_module_module_dependency d SET name='website'
                  FROM ir_module_module m WHERE d.module_id=m.id
                  AND m.name IN ('helpdesk','studio') AND d.name='user_portal'""")
    cr.execute("UPDATE ir_module_module SET state='uninstalled', latest_version=NULL, demo=FALSE, application=FALSE WHERE id=%s", (old[0],))
    _logger.warning('Portal retirement: transferred %s XML IDs to Website and retired the old module row; historical settings keys remain unchanged.', moved)
