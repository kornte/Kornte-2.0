# -*- coding: utf-8 -*-
# Part of Kornte Open Source (LGPL-3). Zero dependency on Pro Engine or doc_design.
"""Enhanced Community / Open Source Default Document Layout Manager (v6.0.0 §9).

Delivers professional, reusable, company-specific document layout customization
directly in core ``web`` without requiring any commercial licence:
  * Reusable saved layout presets per company (``web.document.layout.preset``)
  * Typography controls (font family, base size, heading weight)
  * Color palette (primary, secondary, accent, body text)
  * Logo positioning & sizing (left / center / right, height px)
  * Page format (A4 / Letter / A5), orientation, and mm margins
  * Table formatting (striped / bordered / minimal / clean, header colors)
  * Block spacing, page numbering, and bank / payment details block
  * Real-time preview CSS injection inside ``base.document.layout``
"""
import html
import re

from markupsafe import Markup

from kornte import _, api, fields, models
from kornte.exceptions import ValidationError

_HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def _safe_hex(val, fallback):
    s = (val or "").strip()
    return s if _HEX_COLOR_RE.match(s) else fallback


class WebDocumentLayoutPreset(models.Model):
    """Reusable Open Source (Community) company document layout preset."""

    _name = "web.document.layout.preset"
    _description = "Reusable Document Layout Preset"
    _order = "is_default desc, name, id"

    name = fields.Char(required=True, index=True)
    active = fields.Boolean(default=True)
    is_default = fields.Boolean(string="Default for Company", default=False)
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        required=True,
        default=lambda self: self.env.company,
        ondelete="cascade",
        index=True,
    )
    report_layout_id = fields.Many2one("report.layout", string="Base Layout")
    font = fields.Char(string="Font Family", default="Lato")
    font_size_pt = fields.Float(string="Base Font Size (pt)", default=10.0)
    heading_weight = fields.Selection(
        [("500", "Medium"), ("600", "Semi-Bold"), ("700", "Bold"), ("800", "Extra Bold")],
        default="700",
        required=True,
    )
    primary_color = fields.Char(string="Primary Color", default="#123B5D")
    secondary_color = fields.Char(string="Secondary Color", default="#1FA6A8")
    accent_color = fields.Char(string="Accent Color", default="#0284C7")
    text_color = fields.Char(string="Body Text Color", default="#1E293B")

    logo_position = fields.Selection(
        [("left", "Left"), ("center", "Center"), ("right", "Right")],
        default="left",
        required=True,
    )
    logo_height_px = fields.Integer(string="Logo Max Height (px)", default=52)

    page_size = fields.Selection(
        [("A4", "A4 (210 × 297 mm)"), ("Letter", "US Letter (216 × 279 mm)"), ("A5", "A5 (148 × 210 mm)")],
        default="A4",
        required=True,
    )
    orientation = fields.Selection(
        [("Portrait", "Portrait"), ("Landscape", "Landscape")],
        default="Portrait",
        required=True,
    )
    margin_top_mm = fields.Float(string="Top Margin (mm)", default=25.0)
    margin_bottom_mm = fields.Float(string="Bottom Margin (mm)", default=20.0)
    margin_left_mm = fields.Float(string="Left Margin (mm)", default=10.0)
    margin_right_mm = fields.Float(string="Right Margin (mm)", default=10.0)

    block_spacing = fields.Selection(
        [("compact", "Compact"), ("normal", "Balanced"), ("spacious", "Spacious")],
        default="normal",
        required=True,
    )
    table_style = fields.Selection(
        [
            ("striped", "Striped Rows"),
            ("bordered", "Full Borders"),
            ("minimal", "Minimal Bottom Rules"),
            ("clean", "Clean Open Grid"),
        ],
        default="striped",
        required=True,
    )
    table_header_bg = fields.Char(string="Table Header Fill", default="#123B5D")
    table_header_color = fields.Char(string="Table Header Text", default="#FFFFFF")
    show_page_numbers = fields.Boolean(string="Show Page Numbers", default=True)
    report_header = fields.Html(string="Header / Tagline")
    report_footer = fields.Html(string="Footer")
    payment_details = fields.Text(
        string="Bank / Payment Details",
        help="Optional payment instructions shown below commercial documents (Community feature).",
    )
    notes = fields.Char(string="Description")

    @api.constrains("font_size_pt", "logo_height_px", "margin_top_mm", "margin_bottom_mm", "margin_left_mm", "margin_right_mm")
    def _check_bounds(self):
        for rec in self:
            if not (7.0 <= rec.font_size_pt <= 18.0):
                raise ValidationError(_("Base font size must be between 7 pt and 18 pt."))
            if not (16 <= rec.logo_height_px <= 160):
                raise ValidationError(_("Logo height must be between 16 px and 160 px."))
            for m in (rec.margin_top_mm, rec.margin_bottom_mm, rec.margin_left_mm, rec.margin_right_mm):
                if m < 0 or m > 80:
                    raise ValidationError(_("Margins must be between 0 mm and 80 mm."))

    def action_apply_to_company(self):
        """Apply this reusable preset onto the company's active layout & paper format."""
        self.ensure_one()
        company = self.company_id
        vals = {
            "primary_color": _safe_hex(self.primary_color, "#123B5D"),
            "secondary_color": _safe_hex(self.secondary_color, "#1FA6A8"),
        }
        if self.report_layout_id and self.report_layout_id.view_id:
            vals["external_report_layout_id"] = self.report_layout_id.view_id.id
        if self.font and self.font in dict(company._fields["font"].selection):
            vals["font"] = self.font
        if self.report_header:
            vals["report_header"] = self.report_header
        if self.report_footer:
            vals["report_footer"] = self.report_footer
        company.write(vals)

        if company.paperformat_id:
            company.paperformat_id.sudo().write({
                "format": self.page_size,
                "orientation": self.orientation,
                "margin_top": self.margin_top_mm,
                "margin_bottom": self.margin_bottom_mm,
                "margin_left": self.margin_left_mm,
                "margin_right": self.margin_right_mm,
            })

        # Mark as sole default for this company
        others = self.search([("company_id", "=", company.id), ("id", "!=", self.id), ("is_default", "=", True)])
        if others:
            others.write({"is_default": False})
        self.write({"is_default": True})
        return True

    def build_css_override(self):
        """Generate sanitized inline CSS matching this Community preset for preview & print."""
        self.ensure_one()
        primary = _safe_hex(self.primary_color, "#123B5D")
        accent = _safe_hex(self.accent_color, "#0284C7")
        text = _safe_hex(self.text_color, "#1E293B")
        th_bg = _safe_hex(self.table_header_bg, primary)
        th_fg = _safe_hex(self.table_header_color, "#FFFFFF")
        pad = {"compact": "4px 6px", "normal": "7px 10px", "spacious": "11px 14px"}.get(self.block_spacing, "7px 10px")
        lh = {"compact": "1.28", "normal": "1.45", "spacious": "1.65"}.get(self.block_spacing, "1.45")
        justify = {"left": "flex-start", "center": "center", "right": "flex-end"}.get(self.logo_position, "flex-start")

        tbl_css = ""
        if self.table_style == "striped":
            tbl_css = "table.o_main_table tbody tr:nth-child(even) { background-color: #f8fafc !important; }"
        elif self.table_style == "bordered":
            tbl_css = "table.o_main_table th, table.o_main_table td { border: 1px solid #cbd5e1 !important; }"
        elif self.table_style == "minimal":
            tbl_css = "table.o_main_table th, table.o_main_table td { border: none !important; border-bottom: 1px solid #e2e8f0 !important; }"
        else:
            tbl_css = "table.o_main_table td { border: none !important; }"

        return (
            f".article, .page {{ font-size: {self.font_size_pt:.1f}pt !important; line-height: {lh} !important; color: {text} !important; }}\n"
            f".page h1, .page h2, .page h3, .page h4 {{ font-weight: {self.heading_weight} !important; color: {primary} !important; }}\n"
            f".header img {{ max-height: {int(self.logo_height_px)}px !important; }}\n"
            f".header .row {{ justify-content: {justify} !important; }}\n"
            f"table.o_main_table thead th {{ background-color: {th_bg} !important; color: {th_fg} !important; padding: {pad} !important; }}\n"
            f"table.o_main_table tbody td {{ padding: {pad} !important; }}\n"
            f"{tbl_css}\n"
            f".k_accent_rule {{ border-top: 2px solid {accent}; margin-top: 10px; padding-top: 6px; font-size: 0.88em; color: #334155; }}\n"
        )


class BaseDocumentLayoutCommunityV6(models.TransientModel):
    """Enrich default Document Layout Manager cleanly for Community / Open Source users."""

    _inherit = "base.document.layout"

    preset_id = fields.Many2one(
        "web.document.layout.preset",
        string="Saved Preset",
        domain="[('company_id', '=', company_id)]",
    )
    preset_save_name = fields.Char(string="Save As Preset Name", help="e.g. Corporate Invoice A4")

    doc_font_size_pt = fields.Float(string="Font Size (pt)", default=10.0)
    doc_heading_weight = fields.Selection(
        [("500", "Medium"), ("600", "Semi-Bold"), ("700", "Bold"), ("800", "Extra Bold")],
        string="Heading Weight",
        default="700",
    )
    doc_accent_color = fields.Char(string="Accent Color", default="#0284C7")
    doc_text_color = fields.Char(string="Text Color", default="#1E293B")
    doc_logo_position = fields.Selection(
        [("left", "Left"), ("center", "Center"), ("right", "Right")],
        string="Logo Alignment",
        default="left",
    )
    doc_logo_height_px = fields.Integer(string="Logo Height (px)", default=52)
    doc_page_size = fields.Selection(
        [("A4", "A4"), ("Letter", "US Letter"), ("A5", "A5")],
        string="Page Size",
        default="A4",
    )
    doc_orientation = fields.Selection(
        [("Portrait", "Portrait"), ("Landscape", "Landscape")],
        string="Orientation",
        default="Portrait",
    )
    doc_margin_top_mm = fields.Float(string="Margin Top (mm)", default=25.0)
    doc_margin_bottom_mm = fields.Float(string="Margin Bottom (mm)", default=20.0)
    doc_margin_left_mm = fields.Float(string="Margin Left (mm)", default=10.0)
    doc_margin_right_mm = fields.Float(string="Margin Right (mm)", default=10.0)
    doc_block_spacing = fields.Selection(
        [("compact", "Compact"), ("normal", "Balanced"), ("spacious", "Spacious")],
        string="Spacing",
        default="normal",
    )
    doc_table_style = fields.Selection(
        [
            ("striped", "Striped"),
            ("bordered", "Bordered"),
            ("minimal", "Minimal"),
            ("clean", "Clean"),
        ],
        string="Table Style",
        default="striped",
    )
    doc_table_header_bg = fields.Char(string="Table Header Bg", default="#123B5D")
    doc_table_header_color = fields.Char(string="Table Header Text", default="#FFFFFF")
    doc_show_page_numbers = fields.Boolean(string="Page Numbers", default=True)
    doc_payment_details = fields.Text(string="Payment / Bank Details")
    doc_studio_installed = fields.Boolean(compute="_compute_doc_studio_installed")

    def _compute_doc_studio_installed(self):
        installed = "doc.credential.template" in self.env.registry.models
        for wiz in self:
            wiz.doc_studio_installed = installed

    @api.onchange("company_id")
    def _onchange_company_id(self):
        parent = super()
        res = parent._onchange_company_id() if hasattr(parent, "_onchange_company_id") else None
        for wiz in self:
            pf = wiz.company_id.paperformat_id
            if pf:
                if pf.format in ("A4", "Letter", "A5"):
                    wiz.doc_page_size = pf.format
                if pf.orientation in ("Portrait", "Landscape"):
                    wiz.doc_orientation = pf.orientation
                wiz.doc_margin_top_mm = pf.margin_top or 25.0
                wiz.doc_margin_bottom_mm = pf.margin_bottom or 20.0
                wiz.doc_margin_left_mm = pf.margin_left or 10.0
                wiz.doc_margin_right_mm = pf.margin_right or 10.0
            default_preset = self.env["web.document.layout.preset"].search(
                [("company_id", "=", wiz.company_id.id), ("is_default", "=", True)], limit=1
            )
            if default_preset:
                wiz.preset_id = default_preset
                wiz._load_from_preset(default_preset)
        return res

    @api.onchange("preset_id")
    def _onchange_preset_id(self):
        for wiz in self:
            if wiz.preset_id:
                wiz._load_from_preset(wiz.preset_id)

    def _load_from_preset(self, preset):
        if preset.report_layout_id:
            self.report_layout_id = preset.report_layout_id
        self.doc_font_size_pt = preset.font_size_pt
        self.doc_heading_weight = preset.heading_weight
        self.primary_color = preset.primary_color
        self.secondary_color = preset.secondary_color
        self.doc_accent_color = preset.accent_color
        self.doc_text_color = preset.text_color
        self.doc_logo_position = preset.logo_position
        self.doc_logo_height_px = preset.logo_height_px
        self.doc_page_size = preset.page_size
        self.doc_orientation = preset.orientation
        self.doc_margin_top_mm = preset.margin_top_mm
        self.doc_margin_bottom_mm = preset.margin_bottom_mm
        self.doc_margin_left_mm = preset.margin_left_mm
        self.doc_margin_right_mm = preset.margin_right_mm
        self.doc_block_spacing = preset.block_spacing
        self.doc_table_style = preset.table_style
        self.doc_table_header_bg = preset.table_header_bg
        self.doc_table_header_color = preset.table_header_color
        self.doc_show_page_numbers = preset.show_page_numbers
        self.doc_payment_details = preset.payment_details

    def _preset_vals(self, name):
        return {
            "name": name,
            "company_id": self.company_id.id,
            "report_layout_id": self.report_layout_id.id or False,
            "font": self.font or "Lato",
            "font_size_pt": self.doc_font_size_pt or 10.0,
            "heading_weight": self.doc_heading_weight or "700",
            "primary_color": _safe_hex(self.primary_color, "#123B5D"),
            "secondary_color": _safe_hex(self.secondary_color, "#1FA6A8"),
            "accent_color": _safe_hex(self.doc_accent_color, "#0284C7"),
            "text_color": _safe_hex(self.doc_text_color, "#1E293B"),
            "logo_position": self.doc_logo_position or "left",
            "logo_height_px": self.doc_logo_height_px or 52,
            "page_size": self.doc_page_size or "A4",
            "orientation": self.doc_orientation or "Portrait",
            "margin_top_mm": self.doc_margin_top_mm,
            "margin_bottom_mm": self.doc_margin_bottom_mm,
            "margin_left_mm": self.doc_margin_left_mm,
            "margin_right_mm": self.doc_margin_right_mm,
            "block_spacing": self.doc_block_spacing or "normal",
            "table_style": self.doc_table_style or "striped",
            "table_header_bg": _safe_hex(self.doc_table_header_bg or self.primary_color, "#123B5D"),
            "table_header_color": _safe_hex(self.doc_table_header_color, "#FFFFFF"),
            "show_page_numbers": bool(self.doc_show_page_numbers),
            "report_header": self.report_header,
            "report_footer": self.report_footer,
            "payment_details": self.doc_payment_details,
        }

    @api.depends(
        "doc_font_size_pt", "doc_heading_weight", "doc_accent_color", "doc_text_color",
        "doc_logo_position", "doc_logo_height_px", "doc_block_spacing",
        "doc_table_style", "doc_table_header_bg", "doc_table_header_color",
        "doc_payment_details",
    )
    def _compute_preview(self):
        super()._compute_preview()
        Preset = self.env["web.document.layout.preset"]
        for wiz in self:
            if not wiz.preview:
                continue
            draft = Preset.new(wiz._preset_vals("preview"))
            style_tag = f"<style>{draft.build_css_override()}</style>"
            raw = str(wiz.preview)
            if "</head>" in raw:
                raw = raw.replace("</head>", f"{style_tag}</head>", 1)
            else:
                raw = style_tag + raw
            if wiz.doc_payment_details and "</body>" in raw:
                safe_pay = html.escape(wiz.doc_payment_details).replace("\n", "<br/>")
                pay_block = f"<div class='k_accent_rule' style='padding:8px 18px;'><strong>Payment Details:</strong><br/>{safe_pay}</div>"
                raw = raw.replace("</body>", f"{pay_block}</body>", 1)
            wiz.preview = Markup(raw)

    def action_save_as_preset(self):
        self.ensure_one()
        name = (self.preset_save_name or "").strip() or _("%s Layout") % (self.report_layout_id.name or "Custom")
        preset = self.env["web.document.layout.preset"].create(self._preset_vals(name))
        preset.action_apply_to_company()
        self.preset_id = preset
        self.preset_save_name = False
        return {
            "type": "ir.actions.act_window",
            "res_model": self._name,
            "res_id": self.id,
            "view_mode": "form",
            "target": "new",
            "context": {"dialog_size": "extra-large"},
        }

    def document_layout_save(self):
        for wiz in self:
            if wiz.company_id.paperformat_id:
                wiz.company_id.paperformat_id.sudo().write({
                    "format": wiz.doc_page_size or "A4",
                    "orientation": wiz.doc_orientation or "Portrait",
                    "margin_top": wiz.doc_margin_top_mm,
                    "margin_bottom": wiz.doc_margin_bottom_mm,
                    "margin_left": wiz.doc_margin_left_mm,
                    "margin_right": wiz.doc_margin_right_mm,
                })
            # Persist active company styling inside default Community preset automatically
            Preset = self.env["web.document.layout.preset"]
            active_preset = wiz.preset_id or Preset.search(
                [("company_id", "=", wiz.company_id.id), ("is_default", "=", True)], limit=1
            )
            if active_preset:
                active_preset.write(wiz._preset_vals(active_preset.name))
            else:
                Preset.create(dict(wiz._preset_vals(f"{wiz.company_id.name} Default"), is_default=True))
        return super().document_layout_save()

    def action_open_preset_library(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Saved Document Layout Presets"),
            "res_model": "web.document.layout.preset",
            "view_mode": "list,form",
            "domain": [("company_id", "=", self.company_id.id)],
            "target": "current",
        }
