-- F12 step 15b. PERMANENT: this deletes the old catalogs with all their data
-- and files. Run it yourself, only after docs/sql/compare_release.sql showed no
-- difference and the source files are in both places (step 15a).
-- reviews.csv.gz is only in the old catalog: download it first to keep it.
DROP CATALOG trippilot_dev CASCADE;
DROP CATALOG trippilot_test CASCADE;
