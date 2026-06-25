-- ============================================================
-- create_schema.sql
-- ------------------
-- Creation du schema en etoile de l'entrepot de donnees meteo
-- Conforme au dictionnaire de donnees (section 3 du document d'analyse)
--
-- A executer UNE SEULE FOIS (ou via le script load_to_postgres.py
-- qui l'execute automatiquement) sur la base PostgreSQL "meteo_dw"
-- ============================================================

-- ---------- DIMENSION TEMPS ----------
CREATE TABLE IF NOT EXISTS dim_temps (
    id_temps        SERIAL PRIMARY KEY,
    date_heure      TIMESTAMP NOT NULL,
    jour            INTEGER,
    mois            INTEGER,
    trimestre       INTEGER,
    annee           INTEGER,
    saison          VARCHAR(20),
    heure_locale    INTEGER,
    est_week_end    BOOLEAN,
    UNIQUE (date_heure)
);

-- ---------- DIMENSION GEOGRAPHIE ----------
CREATE TABLE IF NOT EXISTS dim_geographie (
    id_geo          SERIAL PRIMARY KEY,
    ville           VARCHAR(100) NOT NULL,
    region          VARCHAR(100),
    pays            VARCHAR(100),
    latitude        DECIMAL(9,6),
    longitude       DECIMAL(9,6),
    altitude        DECIMAL(7,2),
    fuseau_horaire  VARCHAR(50),
    UNIQUE (ville, latitude, longitude)
);

-- ---------- DIMENSION CONDITION METEOROLOGIQUE ----------
CREATE TABLE IF NOT EXISTS dim_condition (
    id_condition    SERIAL PRIMARY KEY,
    libelle         VARCHAR(50),
    est_pluvieux    BOOLEAN,
    intensite       VARCHAR(20),
    description     VARCHAR(255),
    UNIQUE (libelle, intensite, description)
);

-- ---------- DIMENSION SOURCE DE DONNEES ----------
CREATE TABLE IF NOT EXISTS dim_source (
    id_source       SERIAL PRIMARY KEY,
    nom_source      VARCHAR(100) NOT NULL,
    type_source     VARCHAR(20),
    url_ou_fichier  VARCHAR(500),
    fiabilite       VARCHAR(20),
    UNIQUE (nom_source, type_source)
);

-- ---------- TABLE DE FAITS : MESURES METEOROLOGIQUES ----------
CREATE TABLE IF NOT EXISTS fait_mesures_meteo (
    id_mesure           BIGSERIAL PRIMARY KEY,
    id_temps            INTEGER NOT NULL REFERENCES dim_temps(id_temps),
    id_geo              INTEGER NOT NULL REFERENCES dim_geographie(id_geo),
    id_condition        INTEGER REFERENCES dim_condition(id_condition),
    id_source           INTEGER NOT NULL REFERENCES dim_source(id_source),
    temperature         DECIMAL(5,2),
    temperature_min     DECIMAL(5,2),
    temperature_max     DECIMAL(5,2),
    humidite            DECIMAL(5,2),
    pression            DECIMAL(7,2),
    vitesse_vent        DECIMAL(6,2),
    direction_vent      INTEGER,
    precipitation       DECIMAL(7,2),
    couverture_nuageuse INTEGER,
    visibilite          DECIMAL(6,2),
    date_chargement     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (id_temps, id_geo, id_source)
);

-- Index pour accelerer les requetes analytiques courantes
-- (besoin non fonctionnel "Performance")
CREATE INDEX IF NOT EXISTS idx_fait_temps ON fait_mesures_meteo(id_temps);
CREATE INDEX IF NOT EXISTS idx_fait_geo ON fait_mesures_meteo(id_geo);
CREATE INDEX IF NOT EXISTS idx_dim_temps_annee_mois ON dim_temps(annee, mois);
CREATE INDEX IF NOT EXISTS idx_dim_geo_ville ON dim_geographie(ville);
