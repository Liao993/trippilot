# Runbook: release to production

Only the owner approves a release, on the GitHub website.

## Before the first release
Upload `listings.csv.gz`, `neighbourhoods.csv` and `neighbourhoods.geojson` to
`trippilot_prod` > `raw` > `airbnb` > `toronto/2026-09-16`.

## Files of a new city
1. Save the Inside Airbnb "Get the Data" page (Cmd + S, format Page Source) into `data/airbnb` in the repo folder (ignored by git). Another folder: set `TRIPPILOT_SOURCE_FILES`.
2. `just city-files <city>` or `just city-files batch-1` makes the folders and prints the links. Click them and save each city's three files into the folder it names. A batch holds only the cities not switched on yet. Another quarter: add it, such as `2026-Q4`.
3. `just check-files <city or batch>` checks them by the rules of the release and makes one zip per city in `data/airbnb/inbox`.
4. Upload the zips from `data/airbnb/inbox` to `trippilot_prod` > `raw` > `inbox`. The job unpacks it and compares the hashes.

## Stops of a city
1. Check the airports and main stations in `config/transport.yml`.
2. `just stops test` downloads six very different cities. Compare the counts with public lists.
3. `just stops all` downloads the rest into `data/transport`, one city at a time, and makes one zip per city in `data/transport/inbox`. It skips cities already downloaded, so run it again if it stops. The city files must be downloaded first: the area of a city comes from its `neighbourhoods.geojson`.
4. Upload the zips to `trippilot_prod` > `raw` > `inbox`. Their names end in `-stops.zip`.
5. Before the first stops release, `trippilot_prod` > `raw` needs a volume `transit`. The job creates it when it is missing; if the production account may not, the release fails there: create the volume in Catalog > `trippilot_prod` > `raw` > **Create** > **Volume**, and run it again.
6. A city's stops are loaded only when it has `stops: true` in `config/city_registry.yml`. The release prints its number of stops. Switching it off again stops new loads but keeps what was loaded. A change to its line in `config/transport.yml` reloads that city on the next release. A change to the cleaning rules in the code needs `cities`: `all`. A city whose listed main stations are all missing fails its stops load: fix the name (as the map writes it) and release again.

The map server can be changed with `TRIPPILOT_OVERPASS_URL`. The data is © OpenStreetMap contributors (ODbL): it stays out of the repo.

## Release
1. A merge to `main` that changes code, settings or dbt starts **Release to production** and waits.
   The run page shows what would be deployed since the last deploy: pull requests, areas, and cities switched on or off.
2. GitHub > Actions > the waiting run > **Review deployments** > `production` > **Approve and deploy**.
3. Green means: deployed, every enabled city with new files ran, and each final count check passed. Upload the zip of a new city before you approve. The run summary shows the counts and minutes.
4. After a rule change, run it on all cities: Actions > Release to production > **Run workflow** > `cities`: `all`.

A failed city does not stop the others. The summary ends with `FAILED: <cities>`, the run is red, and Gold leaves out a city that did not finish Silver.

At most one full load a day. At a quota message, stop and try again the next day.

## When a run fails
The GitHub log hides details on purpose. A failed deploy shows its error there, without addresses or IDs. For a failed job, in Databricks open **Jobs & Pipelines** >
`trippilot-pipeline` > the failed run > the red task.

- **A file is missing or refused:** fix the file in the `raw` volume. A changed file for a loaded date is refused: put it in a new date folder.
- **Anything else:** fix it in a pull request. To run the same code again: Actions > Release to production > **Run workflow**, then approve. Finished cities are skipped.

## Go back
- **Code:** on GitHub open the merged pull request > **Revert** > merge the new pull request > approve its run.
- **One table:** in the SQL editor, `DESCRIBE HISTORY <table>` shows the versions, then `RESTORE TABLE <table> TO VERSION AS OF <n>`.

Rehearsed in the sandbox on 2026-12-25: 500 Vancouver rows were deleted from the validated listings table and brought back with `RESTORE TABLE`. The counts matched and the whole exercise took 11 seconds. Steps:

1. Count the rows per city and note them.
2. `DESCRIBE HISTORY <table>`: take the version just before the damage.
3. `RESTORE TABLE <table> TO VERSION AS OF <n>`.
4. Count again and compare with step 1.

Reverting code does not change data until the job runs again. A rerun replaces one city and date, so it is safe to repeat. Choose `cities`: `all`, or finished cities are skipped.
