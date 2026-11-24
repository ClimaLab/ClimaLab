# ClimaLab and related open-source tools

This file holds the evidence behind the table of the ClimaLab article that compares it with other open-source tools. For each tool it gives the version considered, the value of each cell and the passage of the tool's own documentation, repository or reference paper that supports it.

The sources were consulted on 23 November 2026. The criteria below were written before the sources were read. Quotations are verbatim.

## Criteria

| Column | Yes | Partial |
|---|---|---|
| Non-destructive QC | The tool labels the data and keeps every measured value | The tool labels the data, but its default output removes or replaces values |
| Per-measurement provenance | Each value stores which test labeled it | The record is a label without the test, or a line in a separate log |
| Thresholds recorded per run | The thresholds applied are recorded with the results of each run | They stay in a configuration file that the user keeps |
| End-user web UI | The tool includes a web interface that needs no programming | Its interface is a desktop program or a separate configuration tool |
| Persistent labeled record | The tool keeps the labeled data in a store that later runs add to | Its store holds no labels, or consists of files released in versions |

A dash means that the property was not found in the sources.

## Summary

| Tool | Version | Non-destructive QC | Per-measurement provenance | Thresholds recorded per run | End-user web UI | Persistent labeled record |
|---|---|---|---|---|---|---|
| MeteoIO | 2.11.0 | – | Partial | Partial | Partial | – |
| titanlib | 0.4.0 | Yes | Partial | – | – | – |
| SaQC | 2.10.0 | Yes | Yes | Yes | Partial | – |
| GHOST | 1.5 | Yes | Yes | – | – | Partial |
| WeeWX | 5.6.0 | – | Partial | Partial | Yes | Partial |
| ContDataQC | 2.1.0 | Yes | Yes | Yes | Yes | – |
| ClimaLab | this repository | Yes | Yes | Yes | Yes | Yes |

## MeteoIO 2.11.0

Documentation of release 2.11.0 at <https://meteoio.slf.ch/doc-release/html/> and the project site <https://meteoio.slf.ch/>. Reference: Bavay and Egger (2014), Geosci. Model Dev. 7, 3135–3151, <https://doi.org/10.5194/gmd-7-3135-2014>.

- **Non-destructive QC: –.** "In soft mode, all value that is rejected is replaced by the filter parameter's value." "In hard mode, all rejected values are replaced by nodata." (<https://meteoio.slf.ch/doc-release/html/processing.html>, "Modes of operation")
- **Per-measurement provenance: Partial.** "there is a special mode of operation where MeteoIO writes on the screen a line for each data point that gets modified (either filtered, resampled or generated). This is enabled by setting the DATA_QA_LOGS key to true in the [General] section." (same page). No flag columns were found in the output formats.
- **Thresholds recorded per run: Partial.** "it is possible to simply archive the raw data and the configuration file that then acts as a representation of the preprocessing workflow." (reference paper, Sect. 2.4)
- **End-user web UI: Partial.** "it comes with a command line application (meteoio_timeseries, see below) and can be directly used from within the Inishell Graphical User Interface." (<https://meteoio.slf.ch/Getting-started/>) "Finally, a web service is in development in order to use MeteoIO on the web." (<https://meteoio.slf.ch/>)
- **Persistent labeled record: –.** "The data access is handled by a system of plugins." (<https://meteoio.slf.ch/doc-release/html/data_sources.html>) The `meteoio_timeseries` program "reads what to do on the data from a provided ini file and produces timeseries as output." (<https://meteoio.slf.ch/doc-release/html/mio_standalone.html>)

## titanlib 0.4.0

Repository <https://github.com/metno/titanlib>, release 0.4.0 of 1 October 2026, and its wiki. Reference: Båserud et al. (2020), Adv. Sci. Res. 17, 153–163, <https://doi.org/10.5194/asr-17-153-2020>. The article describes Titan, an earlier program written in R, whose repository now points to titanlib.

- **Non-destructive QC: Yes.** "Each function returns a vector of flags, where a value of 0 means the observation passed the test and a value of 1 meaning it was flagged. The size of the output is the same as the number of stations in the input." (<https://github.com/metno/titanlib/wiki/Titanlib-documentation>, "Return values")
- **Per-measurement provenance: Partial.** "The dataset object also keeps track of which observations have been flagged by earlier tests and only uses non-flagged observations in subsequent tests." (same page, "Dataset interface"). The dataset holds a single vector of flags (`ivec flags;` in <https://github.com/metno/titanlib/blob/v0.4.0/include/titanlib.h>). In the earlier R program "each test gets its own code" (<https://github.com/metno/TITAN/wiki>).
- **Thresholds recorded per run: –.** The parameters are arguments of each function, and no record of them was found in the library.
- **End-user web UI: –.** "The library consists of a set of functions that perform tests on data." "We have also another package, Titantuner, that is for tuning the many parameters of quality control methods in titanlib and provides a graphical interface for visualizing flagged data." (README)
- **Persistent labeled record: –.** No database or file store was found in release 0.4.0; station data and observations "are stored in the dataset object" (wiki, "Dataset interface").

## SaQC 2.10.0

Documentation at <https://rdm-software.pages.ufz.de/saqc/> and repository <https://git.ufz.de/rdm-software/saqc>, release 2.10.0 of 24 August 2026. Reference: Schmidt et al. (2023), Environ. Model. Softw. 169, 105809, <https://doi.org/10.1016/j.envsoft.2023.105809>.

- **Non-destructive QC: Yes.** "Masking is implemented by temporarily replacing the corresponding observational values with numpy.nan." "After the function has completed, the original values are restored." (<https://rdm-software.pages.ufz.de/saqc/documentation/FlaggingTranslation.html>, "Filtering"). The saved output is "a dataframe that contains both the original data and the quality flags" (<https://rdm-software.pages.ufz.de/saqc/gettingstarted/TutorialCLI.html>).
- **Per-measurement provenance: Yes.** "A pandas.DataFrame with the same index as the associated time series and one column per executed QC function" (FlaggingTranslation, "Histories")
- **Thresholds recorded per run: Yes.** "A list of Python dictionaries storing metadata about the executed functions (e.g., function name and parameters)." The annotated flagging scheme "augments the flag representation with detailed information about the SaQC function that produced the flag, including its name and the concrete arguments used." (same page)
- **End-user web UI: Partial.** "A web-based user interface for interactive exploration" (README, <https://git.ufz.de/rdm-software/saqc/-/blob/v2.10.0/README.md>). The interface is the SaQC Configurator, hosted separately at <https://web.app.ufz.de/saqc-config-app/>.
- **Persistent labeled record: –.** "The definition of a SaQC test suite starts with some data as a pandas.DataFrame and the selection of an appropriate flagging scheme." (<https://rdm-software.pages.ufz.de/saqc/gettingstarted/TutorialAPI.html>) "If you want the final results to be saved to a csv-file, you can do so by the use of the -o option" (TutorialCLI)

## GHOST 1.5

Reference: Bowdalo et al. (2024), Earth Syst. Sci. Data 16, 4417–4495, <https://doi.org/10.5194/essd-16-4417-2024>. Dataset version 1.5 (<https://zenodo.org/records/10637450>); version 1.5.1 followed on 30 April 2025.

- **Non-destructive QC: Yes.** "Unlike other major synthesis efforts, no data are screened out. Rather, each measurement is associated with a number of standardised QA flags, providing users with a way of flexibly subsetting data." (Sect. 1)
- **Per-measurement provenance: Yes.** "GHOST's own QA flags are also set, with each flag relating to a GHOST-implemented quality control check. These flags are stored as a list of numerical codes per measurement in the “qa” data variable." (Sect. 3.2.5)
- **Thresholds recorded per run: –.** The limits of the checks are given in the article (Table A3); a statement that they are stored in the data files was not found.
- **End-user web UI: –.** None is described in the article or in the dataset records. Providentia, a separate product of the same institution, can download and display GHOST data.
- **Persistent labeled record: Partial.** "The data are separated out by network, temporal resolution, and component and are saved as netCDF4 files by year and month." (Sect. 6)

## WeeWX 5.6.0

Documentation of version 5.6 at <https://weewx.com/docs/5.6/> and repository <https://github.com/weewx/weewx>, release 5.6.0 of 21 November 2026. The project states no reference publication.

- **Non-destructive QC: –.** "if a temperature should fall outside the inclusive range -40 °F through 120 °F, then it will be set to the null value, None, and ignored." (<https://weewx.com/docs/5.6/reference/weewx-options/stdqc/>)
- **Per-measurement provenance: Partial.** "you will be alerted through a log entry similar to: … Archive value 'outTemp' 194.34 outside limits (0.0, 120.0)" (<https://weewx.com/docs/5.6/utilities/weectl-import-config-opt/#csv_qc>). The default database schema has no flag column.
- **Thresholds recorded per run: Partial.** "In this section you list the observation types you wish to have checked, along with their minimum and maximum values." (stdqc page; the limits are kept in the configuration file)
- **End-user web UI: Yes.** "this report generates a single HTML file with day, week, month and year "to-date" summaries, as well as the plot images to go along with them." (<https://weewx.com/docs/5.6/custom/introduction/>) "The reports generated by WeeWX can be served by a web server running on the same machine as WeeWX." (<https://weewx.com/docs/5.6/usersguide/webserver/>)
- **Persistent labeled record: Partial.** "WeeWX uses a single database to store and retrieve the records it needs. It can be implemented by using either SQLite, an open-source, lightweight SQL database, or MySQL, an open-source, full-featured database server." (<https://weewx.com/docs/5.6/custom/introduction/>) A value that fails a check is stored as null, without a label.

WeeWX has no checks specific to solar irradiance: "The StdQC service offers a very simple Quality Control that only checks that values are within a minimum and maximum range." (stdqc page)

## ContDataQC 2.1.0

Repository <https://github.com/USEPA/ContDataQC> (version 2.1.0 of 7 October 2024; release tag `202410_SoftwareX_paper`) and the application at <https://shiny.epa.gov/ContDataQC/>. Reference: Pennino et al. (2025), SoftwareX 30, 102124, <https://doi.org/10.1016/j.softx.2025.102124>, which describes version 2.0.7.

- **Non-destructive QC: Yes.** "Currently there are no automated corrections programmed into the QC function. The user must make the changes manually." The output keeps "a duplicate set of the original ‘raw’ data values (e.g., RAW.Water.Temp.C)". (<https://github.com/USEPA/ContDataQC/blob/202410_SoftwareX_paper/inst/shiny-examples/ContDataQC/rmd/App_3a2_QCReports.rmd>)
- **Per-measurement provenance: Yes.** "The CSV file contains the time series data from the sensor plus additional data columns with flags for each test and parameter (e.g., Flag.Spike.Water.Temp.C, Flag.Flat.Water.Temp.C)" (same file)
- **Thresholds recorded per run: Yes.** "The thresholds used in the tests are defined in the config file and are listed below." (template of the report written by each run, <https://github.com/USEPA/ContDataQC/blob/202410_SoftwareX_paper/inst/rmd/Report_QC.rmd>)
- **End-user web UI: Yes.** "A web app version, built with R Shiny, is also available within the package or via a URL (https://shiny.epa.gov/ContDataQC)." (reference paper, Sect. 2)
- **Persistent labeled record: –.** "The raw continuous data files are examined for multiple QC tests and the results saved in a new data file (CSV) and a summary report (DOCX file) are generated." (<https://leppott.github.io/ContDataQC/articles/Vignette_ContDataQC.html>) In the hosted application, "Once the browser is closed, that version is removed from the server along with all of the uploaded data." (<https://github.com/USEPA/ContDataQC/blob/202410_SoftwareX_paper/inst/shiny-examples/ContDataQC/rmd/App_1c_FAQ.rmd>)

## ClimaLab

- **Non-destructive QC: Yes.** `utils/qc.py` assigns a label to every reading and never changes its value.
- **Per-measurement provenance: Yes.** Each reading stores a bitmask, `qc_flags`, with one bit per test (`QC_TESTS` in `utils/config.py`).
- **Thresholds recorded per run: Yes.** Every ingestion writes a snapshot of the quality-control parameters to the audit log (`qc_snapshot` in `utils/bitacora.py`).
- **End-user web UI: Yes.** `app_explorer.py` is the public, read-only application; `app_admin.py` is the application of the station operator.
- **Persistent labeled record: Yes.** The tables `readings` and `audit_log` of the DuckDB file. An ingestion adds rows and never overwrites a stored reading.

## Radiation tests

The tests of QCRad and BSRN for the global, diffuse and direct irradiance components, which ClimaLab applies through pvanalytics, were not found in the other tools. The function reference and the source of SaQC 2.10.0 have no match for radiation, solar, zenith, BSRN, QCRad or diffuse. WeeWX offers only minimum and maximum checks. MeteoIO has a filter that compares shortwave radiation with the potential radiation.

## Not read

- The full text of the SaQC article: the publisher's site refused automated access. The entries on SaQC come from its documentation and repository.
- The release date of MeteoIO 2.11.0: its documentation was generated on 26 April 2024.
- The repository of the GHOST processing software; the article and the Zenodo records were read.
