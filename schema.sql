-- Schema SQL pour l'entrepôt de données météorologiques du Cameroun

-- 1. Dimensions (à créer en premier)
CREATE TABLE IF NOT EXISTS dim_temps (
    id_temps SERIAL PRIMARY KEY,
    date_complete DATE NOT NULL,
    heure TIME,
    jour SMALLINT,
    mois SMALLINT,
    trimestre SMALLINT,
    annee SMALLINT,
    saison VARCHAR(20),
    heure_locale SMALLINT,
    est_week_end BOOLEAN,
    CONSTRAINT unique_temps UNIQUE (date_complete, heure)
);

CREATE TABLE IF NOT EXISTS dim_lieu (
    id_lieu SERIAL PRIMARY KEY,
    ville VARCHAR(100) NOT NULL,
    region VARCHAR(100),
    pays VARCHAR(100) NOT NULL,
    latitude DECIMAL(9,6) NOT NULL,
    longitude DECIMAL(9,6) NOT NULL,
    altitude DECIMAL(7,2),
    fuseau_horaire VARCHAR(50),
    CONSTRAINT unique_lieu UNIQUE (latitude, longitude)
);

CREATE TABLE IF NOT EXISTS dim_condition_meteo (
    id_condition SERIAL PRIMARY KEY,
    libelle_condition VARCHAR(50) NOT NULL,
    categorie VARCHAR(50),
    est_pluvieux BOOLEAN,
    intensite VARCHAR(20),
    description VARCHAR(255),
    CONSTRAINT unique_condition UNIQUE (libelle_condition, intensite)
);

CREATE TABLE IF NOT EXISTS dim_source_donnee (
    id_source SERIAL PRIMARY KEY,
    nom_source VARCHAR(100) NOT NULL,
    type_source VARCHAR(50),
    url_ou_fichier VARCHAR(255),
    fiabilite VARCHAR(20),
    CONSTRAINT unique_source UNIQUE (nom_source)
);

-- 2. Table de faits (créée après les dimensions)
CREATE TABLE IF NOT EXISTS fact_mesures_meteo (
    id_mesure BIGSERIAL PRIMARY KEY,
    id_temps INT NOT NULL REFERENCES dim_temps(id_temps) ON DELETE CASCADE,
    id_lieu INT NOT NULL REFERENCES dim_lieu(id_lieu) ON DELETE CASCADE,
    id_condition INT REFERENCES dim_condition_meteo(id_condition) ON DELETE SET NULL,
    id_source INT NOT NULL REFERENCES dim_source_donnee(id_source) ON DELETE CASCADE,
    temperature DECIMAL(5,2),
    temperature_min DECIMAL(5,2),
    temperature_max DECIMAL(5,2),
    humidite DECIMAL(5,2),
    pression DECIMAL(6,2),
    vent DECIMAL(5,2),
    direction_vent SMALLINT,
    precipitation DECIMAL(6,2),
    couverture_nuageuse DECIMAL(5,2),
    visibilite DECIMAL(5,2),
    CONSTRAINT unique_mesure UNIQUE (id_temps, id_lieu, id_source)
);

-- 3. Index recommandés pour la performance des requêtes analytiques
CREATE INDEX IF NOT EXISTS idx_fact_temps ON fact_mesures_meteo(id_temps);
CREATE INDEX IF NOT EXISTS idx_fact_lieu ON fact_mesures_meteo(id_lieu);
CREATE INDEX IF NOT EXISTS idx_fact_source ON fact_mesures_meteo(id_source);
