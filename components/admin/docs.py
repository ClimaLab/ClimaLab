from shiny.ui import modal_show, modal, modal_button
from htmltools import tags

from utils.i18n import t


def info_modal():
    """Documentación in-app (ícono ⓘ) del flujo de ingesta y curación."""
    modal_show(
        modal(
            tags.strong(tags.h3(t("admin.docs.title"))),
            tags.p(t("admin.docs.intro")),

            # ── Principio que enmarca todo ──────────────────────────────
            tags.h4(t("admin.docs.principle_h")),
            tags.p(t("admin.docs.principle_p")),

            # ── Grupo Ingesta ───────────────────────────────────────────
            tags.h4(t("admin.docs.ingest_h")),
            tags.ol(
                tags.li(
                    tags.strong(t("admin.nav.upload") + ". "),
                    t("admin.docs.step1_p"),
                ),
                tags.li(
                    tags.strong(t("admin.nav.qc") + ". "),
                    t("admin.docs.step2_p"),
                ),
                tags.li(
                    tags.strong(t("admin.nav.confirm") + ". "),
                    t("admin.docs.step3_p"),
                ),
            ),

            # ── Grupo Base de datos ─────────────────────────────────────
            tags.h4(t("admin.docs.db_h")),
            tags.ul(
                tags.li(
                    tags.strong(t("admin.nav.log") + ". "),
                    t("admin.docs.log_p"),
                ),
                tags.li(
                    tags.strong(t("admin.nav.admin") + ". "),
                    t("admin.docs.admin_p"),
                ),
                tags.li(
                    tags.strong(t("admin.nav.coverage") + ". "),
                    t("admin.docs.coverage_p"),
                ),
                tags.li(
                    tags.strong(t("admin.nav.export") + ". "),
                    t("admin.docs.export_p"),
                ),
            ),

            # ── Taxonomía de etiquetas ──────────────────────────────────
            tags.h4(t("admin.docs.status_h")),
            tags.ul(
                tags.li(tags.strong("valid: "),
                        t("admin.docs.status_valid")),
                tags.li(tags.strong("suspect: "),
                        t("admin.docs.status_suspect")),
                tags.li(tags.strong("bad: "),
                        t("admin.docs.status_bad")),
                tags.li(tags.strong("missing: "),
                        t("admin.docs.status_missing")),
            ),
            tags.p(
                t("admin.docs.status_note"),
                class_="text-muted",
            ),

            # ── Ciclo de vida ───────────────────────────────────────────
            tags.h4(t("admin.docs.lifecycle_h")),
            tags.p(t("admin.docs.lifecycle_p")),

            fade=False,
            size="xl",
            easy_close=True,
            footer=modal_button(t("common.btn.close")),
        )
    )
