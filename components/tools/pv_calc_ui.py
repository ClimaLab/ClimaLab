from shiny import App, ui, render, reactive
from shinywidgets import output_widget, render_widget
from utils.config import latitude, longitude
from utils.i18n import t


modules_pv = {
    "Longi 620W Mono": {
        "pdc0": 620,
        "gamma_pdc": -0.0028,
        "area_mod": 2.701
    },
    "Canadian Solar 665W Mono PERC": {
        "pdc0": 665,
        "gamma_pdc": -0.0034,
        "area_mod": 3.106
    },
    "JA Solar 605W Mono": {
        "pdc0": 605,
        "gamma_pdc": -0.0035,
        "area_mod": 2.795
    },
    "Trina Solar 605W Mono": {
        "pdc0": 605,
        "gamma_pdc": -0.0034,
        "area_mod": 2.830
    }
}

# {valor técnico pvlib: etiqueta visible}; el select entrega el valor técnico
assembly_options = {
    "open_rack_glass_polymer": t("pv.assembly.open_rack"),
    "insulated_back_glass_polymer": t("pv.assembly.insulated"),
}

inverters = {
    "Huawei SUN2000 480V (98.8%)": 0.988,
    "Solis GC20K 600V (98.3%)": 0.983,
    "Growatt MIN 4200TL-X2 360V (98.4%)":0.984
}

# Interfaz de usuario
pv_calc_ui = ui.page_fluid(
    ui.h2(t("pv.title")),
    ui.p(t("common.note.mean_year"), class_="text-muted"),
    ui.output_ui("pv_note_mean_year_years"),
    ui.layout_sidebar(
        ui.sidebar(
            ui.input_select("model_pv", t("pv.input.module"), choices = list(modules_pv.keys()), selected = "Longi 620W Mono"),
            ui.input_select("assembly", t("pv.input.assembly"), choices = assembly_options, selected = "open_rack_glass_polymer"),
            ui.input_select("inverter_model", t("pv.input.inverter"), choices = list(inverters.keys()), selected = "Huawei SUN2000 480V (98.8%)"),
            ui.input_numeric("losses", t("pv.input.losses"), value = 3, min = 0, max = 99),
            ui.input_numeric("tilt", t("pv.input.tilt"), value = latitude, min = 0, max = 90),
            ui.input_numeric("azimuth", t("pv.input.azimuth"), value = 180, min = 0, max = 360),
            ui.input_task_button("run_pv_sim", t("common.btn.calculate"), class_="mb-4"),
            ui.popover(
            ui.input_action_button("btn_info_azimuth", t("common.btn.help"), size="sm"),
            ui.HTML(t("pv.help.html")),
            title=t("pv.help.title"),
            id="popover_info",
            placement="right"
            )
        ),
        ui.div(
        output_widget("graph_energy_month"),
        ),
        ui.div(
            # output_widget("graph_irradiances"),  # Parte de la figura comentada temporalmente
            # output_widget("graph_ac_power"),      # Parte de la figura comentada temporalmente
            ui.download_button("download_data_poa", t("pv.btn.download_poa"))
        ),
        ui.div(
            ui.h4(t("pv.table.hsp_title")),
            ui.output_table("table_hsp"),
            ui.download_button("download_table_hsp", t("pv.btn.download_hsp"))
        ),
        ui.div(
            output_widget("graph_hsp")
        )

    )
)
