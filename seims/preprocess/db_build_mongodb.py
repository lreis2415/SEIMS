"""Import all model parameters and spatial datasets to MongoDB

    @author   : Liangjun Zhu, Junzhi Liu

    @changelog:
    - 16-12-07  - lj - rewrite for version 2.0
    - 17-06-26  - lj - reformat according to pylint and google style
    - 17-07-07  - lj - remove sqlite3 database file as intermediate data
    - 18-02-08  - lj - compatible with Python3.
"""
from __future__ import absolute_import, unicode_literals

import csv
import hashlib
import json
import os
import sys
from datetime import datetime
from uuid import uuid4

if os.path.abspath(os.path.join(sys.path[0], '..')) not in sys.path:
    sys.path.insert(0, os.path.abspath(os.path.join(sys.path[0], '..')))

import numpy as np
from gridfs import GridFS
from osgeo import gdal
from pygeoc.utils import UtilClass, FileClass
from pymongo import MongoClient

from utility import status_output, DEFAULT_NODATA, mask_rasterio
from preprocess.config import SpatialNamesUtils, PreprocessConfig
from preprocess.db_import_bmpscenario import ImportScenario2Mongo
from preprocess.db_import_interpolation_weights import ImportWeightData
from preprocess.db_import_meteorology import ImportMeteoData
from preprocess.db_import_model_parameters import ImportParam2Mongo
from preprocess.db_import_observed import ImportObservedData
from preprocess.db_import_precipitation import ImportPrecipitation
from preprocess.db_import_sites import ImportHydroClimateSites
from preprocess.db_import_stream_parameters import ImportReaches2Mongo
from preprocess.db_mongodb import ConnectMongoDB, MongoQuery
from preprocess.sp_extraction import extract_spatial_parameters
from preprocess.text import DBTableNames, DataValueFields, FieldNames, RasterMetadata, SubbsnStatsName


class ImportMongodbClass(object):
    """Separated function to import data into MongoDB."""

    def __init__(self):
        """Empty"""
        pass

    @staticmethod
    def climate_data(cfg):  # type: (PreprocessConfig) -> None
        """Climate data."""
        ImportHydroClimateSites.workflow(cfg)

        ImportMeteoData.workflow(cfg)
        ImportPrecipitation.workflow(cfg)

    @staticmethod
    def spatial_rasters(cfg):  # type: (PreprocessConfig) -> None
        """Mask and decompose spatial raster data to MongoDB
        """
        mask_raster_cfg = list()
        fltpt = cfg.floattype
        # format: <in>, <out>[, <defaultValue>, <updatedNodata>, <outDataType>]
        # from SpatialDelineation.original_delineation()
        mask_raster_cfg.append([cfg.spatials.subbsn, SpatialNamesUtils._SUBBASINOUT,
                                DEFAULT_NODATA, DEFAULT_NODATA, 'INT32'])  # subbasin, aka mask

        mask_raster_cfg.append([cfg.taudems.stream_order, SpatialNamesUtils._STREAMORDERM,
                                DEFAULT_NODATA, DEFAULT_NODATA, 'INT32'])  # stream order
        mask_raster_cfg.append([cfg.spatials.stream_link, SpatialNamesUtils._STREAMLINKOUT,
                                DEFAULT_NODATA, DEFAULT_NODATA, 'INT32'])  # stream link

        mask_raster_cfg.append([cfg.spatials.filldem, SpatialNamesUtils._FILLEDDEMM,
                                DEFAULT_NODATA, DEFAULT_NODATA, fltpt])  # filled dem
        mask_raster_cfg.append([cfg.spatials.slope, SpatialNamesUtils._SLOPEM,
                                DEFAULT_NODATA, DEFAULT_NODATA, fltpt])  # slope
        mask_raster_cfg.append([cfg.spatials.d8flow, SpatialNamesUtils._FLOWDIROUT,
                                DEFAULT_NODATA, DEFAULT_NODATA, 'INT32'])  # flow direction D8
        mask_raster_cfg.append([cfg.spatials.d8acc, SpatialNamesUtils._ACCM,
                                DEFAULT_NODATA, DEFAULT_NODATA, fltpt])  # d8-acc

        mask_raster_cfg.append([cfg.taudems.dinf_d8dir, SpatialNamesUtils._DIRCODEDINFM,
                                DEFAULT_NODATA, DEFAULT_NODATA, 'INT32'])  # dinf compound dir
        mask_raster_cfg.append([cfg.taudems.dinf_weight, SpatialNamesUtils._WEIGHTDINFM,
                                DEFAULT_NODATA, DEFAULT_NODATA, fltpt])  # flow weight, dinf

        mask_raster_cfg.append([cfg.taudems.mfdmd_dir, SpatialNamesUtils._DIRCODEMFDMD,
                                DEFAULT_NODATA, DEFAULT_NODATA, 'INT32'])  # mfdmd compound dir
        mask_raster_cfg.append([[FileClass.add_postfix(cfg.taudems.mfdmd_frac, '%d' % i)
                                for i in range(1, 9, 1)], SpatialNamesUtils._FLOWFRACTIONMFDMD,
                                DEFAULT_NODATA, DEFAULT_NODATA, fltpt])  # flow fraction, mfdmd

        mask_raster_cfg.append([cfg.taudems.dist2stream_d8, SpatialNamesUtils._DIST2STREAMD8M,
                                DEFAULT_NODATA, DEFAULT_NODATA, fltpt])  # dist down V, d8
        mask_raster_cfg.append([cfg.taudems.dist2stream_dinf, SpatialNamesUtils._DIST2STREAMDINFM,
                                DEFAULT_NODATA, DEFAULT_NODATA, fltpt])  # dist down V, dinf


        # from SpatialDelineation.calculate_terrain_related_params()
        mask_raster_cfg.append([cfg.spatials.cell_lat, SpatialNamesUtils._CELLLAT,
                                DEFAULT_NODATA, DEFAULT_NODATA, fltpt])  # latitude

        # from SpatialDelineation.delineate_spatial_units()
        mask_raster_cfg.append([cfg.spatials.hillslope, SpatialNamesUtils._HILLSLOPEOUT,
                                DEFAULT_NODATA, DEFAULT_NODATA, 'INT32'])  # hillslope
        for mgt_fld in cfg.spatials.mgt_field:
            mask_raster_cfg.append([mgt_fld, FileClass.get_core_name_without_suffix(mgt_fld),
                                    DEFAULT_NODATA, DEFAULT_NODATA, 'INT32'])  # mgt fields

        # from TerrainUtilClass.parameters_extraction()
        mask_raster_cfg.append([cfg.spatials.chwidth, SpatialNamesUtils._CHWIDTH,
                                DEFAULT_NODATA, DEFAULT_NODATA, fltpt])  # channel width
        mask_raster_cfg.append([cfg.spatials.chdepth, SpatialNamesUtils._CHDEPTH,
                                DEFAULT_NODATA, DEFAULT_NODATA, fltpt])  # channel depth
        mask_raster_cfg.append([cfg.spatials.init_somo, SpatialNamesUtils._INITSOILMOIST,
                                DEFAULT_NODATA, DEFAULT_NODATA, fltpt])  # initial soil mstr
        mask_raster_cfg.append([cfg.spatials.depression, SpatialNamesUtils._DEPRESSIONFILE,
                                DEFAULT_NODATA, DEFAULT_NODATA, fltpt])  # depression
        mask_raster_cfg.append([cfg.spatials.radius, SpatialNamesUtils._RADIUSFILE,
                                DEFAULT_NODATA, DEFAULT_NODATA, fltpt])  # radius
        mask_raster_cfg.append([cfg.spatials.velocity, SpatialNamesUtils._VELOCITYFILE,
                                DEFAULT_NODATA, DEFAULT_NODATA, fltpt])  # velocity
        mask_raster_cfg.append([cfg.spatials.t0_s, SpatialNamesUtils._T0_SFILE,
                                DEFAULT_NODATA, DEFAULT_NODATA, fltpt])  # flow time to river
        mask_raster_cfg.append([cfg.spatials.delta_s, SpatialNamesUtils._DELTA_SFILE,
                                DEFAULT_NODATA, DEFAULT_NODATA, fltpt])  # std of flow time
        mask_raster_cfg.append([cfg.spatials.dayl_min, SpatialNamesUtils._DAYLMIN,
                                DEFAULT_NODATA, DEFAULT_NODATA, fltpt])  # minimum daylength
        mask_raster_cfg.append([cfg.spatials.dorm_hr, SpatialNamesUtils._DORMHR,
                                DEFAULT_NODATA, DEFAULT_NODATA, fltpt])  # dormancy threshold

        # from SoilUtilClass.
        mask_raster_cfg.append([cfg.spatials.soil_type, SpatialNamesUtils._SOILTYPEMFILE,
                                cfg.default_landuse, DEFAULT_NODATA, 'INT32'])  # soil type
        # from LanduseUtilClass.parameters_extraction()
        mask_raster_cfg.append([cfg.spatials.landuse, SpatialNamesUtils._LANDUSEMFILE,
                                cfg.default_landuse, DEFAULT_NODATA, 'INT32'])  # landuse type
        mask_raster_cfg.append([cfg.spatials.cn2, SpatialNamesUtils._CN2FILE,
                                DEFAULT_NODATA, DEFAULT_NODATA, fltpt])  # minimum daylength
        mask_raster_cfg.append([cfg.spatials.runoff_coef, SpatialNamesUtils._RUNOFF_COEFFILE,
                                DEFAULT_NODATA, DEFAULT_NODATA, fltpt])  # dormancy threshold

        # Additional raster file
        for k, v in cfg.additional_rs.items():
            org_v = v
            if not FileClass.is_file_exists(org_v):
                v = cfg.spatial_dir + os.path.sep + org_v
                if not FileClass.is_file_exists(v):
                    print('WARNING: The additional file %s MUST be located in '
                          'SPATIAL_DATA_DIR, or provided as full file path!' % k)
                    continue
            mask_raster_cfg.append([v, k.upper(), DEFAULT_NODATA, DEFAULT_NODATA, fltpt])

        mongoargs = [cfg.hostname, cfg.port, cfg.spatial_db, 'SPATIAL']
        mask_rasterio(cfg.seims_bin, mask_raster_cfg, mongoargs=mongoargs,
                      maskfile=cfg.spatials.subbsn,
                      include_nodata=False, mode='MASKDEC')

        # We also need to save fullsize raster of subbasin to be used as MASK!
        mask_rasterio(cfg.seims_bin,
                      [[cfg.spatials.subbsn, SpatialNamesUtils._SUBBASINOUT,
                       DEFAULT_NODATA, DEFAULT_NODATA, 'INT32']],
                      mongoargs=mongoargs, include_nodata=True, mode='MASKDEC')

    @staticmethod
    def iuh(cfg, n_subbasins):  # type: (PreprocessConfig, int) -> None
        """Invoke IUH program"""
        dt = 24
        str_cmd = '"%s/iuh" %s %d %s %s %s %d' % (cfg.seims_bin, cfg.hostname, cfg.port,
                                                  cfg.spatial_db,
                                                  DBTableNames.gridfs_spatial,
                                                  dt, n_subbasins)
        UtilClass.run_command(str_cmd)

    @staticmethod
    def grid_layering(cfg, n_subbasins, decimals=4):
        # type: (PreprocessConfig, int, int) -> None
        """Invoke grid layering program."""
        layering_dir = cfg.dirs.layerinfo
        UtilClass.mkdir(layering_dir)
        for alg_args in ['-alg SFD -name D8',
                         '-alg Dinf',
                         '-alg MFD -name MFDmd']:
            str_cmd = ('"%s/grid_layering" %s -stream %s -outdir %s '
                       '-decimals %d '
                       '-mongo %s %d %s %s %d') %\
                      (cfg.seims_bin, alg_args, cfg.vecs.reach, layering_dir,
                       decimals,
                       cfg.hostname, cfg.port,
                       cfg.spatial_db, DBTableNames.gridfs_spatial, n_subbasins)
            UtilClass.run_command(str_cmd)

    @staticmethod
    def _read_prepared_json(path):
        with path.open(encoding='utf-8') as stream:
            return json.load(stream)

    @staticmethod
    def _prepared_input_digest(directory, paths):
        """Record the identity of the files used to build the databases."""
        digest = hashlib.sha256()
        for path in sorted(set(paths)):
            digest.update(path.relative_to(directory).as_posix().encode('utf-8') + b'\0')
            with path.open('rb') as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b''):
                    digest.update(block)
        return digest.hexdigest()

    @staticmethod
    def _prepared_value(value, kind):
        if kind in ('date', 'datetime'):
            return datetime.fromisoformat(value)
        if kind in ('int32', 'int64', 'integer', 'int'):
            return int(value)
        if kind in ('double', 'float32', 'float64', 'float'):
            return float(value)
        if kind in ('bool', 'boolean'):
            return value.lower() in ('true', '1')
        return value

    @staticmethod
    def _insert_prepared_rows(collection, rows, date_columns=()):
        """Write model or time series records without holding a full CSV in memory."""
        batch = []
        count = 0
        for source in rows:
            row = dict(source)
            for field in date_columns:
                if row.get(field) is not None:
                    row[field] = datetime.fromisoformat(row[field])
            batch.append(row)
            count += 1
            if len(batch) == 2000:
                collection.insert_many(batch)
                batch = []
        if batch:
            collection.insert_many(batch)
        if count == 0 and collection.name not in collection.database.list_collection_names():
            collection.database.create_collection(collection.name)
        return count

    @staticmethod
    def _read_prepared_spatial(directory, entry, mask):
        """Reconstruct the original GridFS array from a GeoTIFF or CSV."""
        path = directory / entry['path']
        if entry['encoding'] == 'flat_csv':
            array = np.loadtxt(str(path), delimiter=',', skiprows=1, dtype=entry['dtype'])
        elif entry['encoding'] == 'geotiff':
            raster = gdal.Open(str(path))
            if raster is None:
                raise ValueError('Cannot read prepared raster: %s' % path)
            bands = raster.ReadAsArray()
            if bands.ndim == 2:
                bands = bands[np.newaxis, :, :]
            if entry['metadata'].get(RasterMetadata.inc_nodata) == 'TRUE':
                array = bands.transpose(1, 2, 0)
            else:
                array = bands[:, mask].T
        else:
            raise ValueError('Unsupported prepared spatial format: %s' % entry['encoding'])
        raw = np.ascontiguousarray(array.reshape(entry['shape']), dtype=entry['dtype']).tobytes()
        if hashlib.sha256(raw).hexdigest() != entry['raw_sha256']:
            raise ValueError('Prepared spatial values differ: %s' % entry['filename'])
        return raw

    @classmethod
    def import_prepared_inputs(cls, cf):
        """Build fresh model and climate databases from finalized CSV, GeoTIFF and JSON inputs."""
        from pathlib import Path

        directory = Path(cf.get('PATH', 'BASE_DATA_DIR')).resolve()
        host = cf.get('MONGODB', 'HOSTNAME', fallback='127.0.0.1')
        port = cf.getint('MONGODB', 'PORT', fallback=27017)
        model_name = cf.get('MONGODB', 'SpatialDBName')
        climate_name = cf.get('MONGODB', 'ClimateDBName')
        if model_name == climate_name:
            raise ValueError('Model and climate database names must differ')

        tables_file = directory / 'model/tables.json'
        catalog_file = directory / 'spatial/catalog.json'
        grid_file = directory / 'spatial/grid.json'
        schema_file = directory / 'climate/schema.json'
        model_tables = cls._read_prepared_json(tables_file)
        spatial_catalog = cls._read_prepared_json(catalog_file)
        grid = cls._read_prepared_json(grid_file)
        climate_tables = cls._read_prepared_json(schema_file)['collections']
        observation_paths = sorted((directory / 'observed').glob('observed_*_utc.csv'))
        if not observation_paths:
            raise ValueError('No prepared observation CSV files found in %s' % directory)

        input_paths = [tables_file, catalog_file, grid_file, schema_file]
        input_paths.extend(directory / table['path'] for table in model_tables)
        input_paths.extend(directory / entry['path'] for entry in spatial_catalog)
        input_paths.extend(directory / table['file'] for table in climate_tables.values())
        input_paths.extend(observation_paths)
        identity = cls._prepared_input_digest(directory, input_paths)

        mask_raster = gdal.Open(str(directory / 'spatial/raster/SUBBASIN.tif'))
        if mask_raster is None:
            raise ValueError('Prepared SUBBASIN raster is missing')
        mask = mask_raster.ReadAsArray() != grid['nodata']

        with MongoClient(host, port, serverSelectionTimeoutMS=10000) as client:
            client.admin.command('ping')
            existing = client.list_database_names()
            if model_name in existing or climate_name in existing:
                raise ValueError('Use unused database names for prepared input import')

            model, climate = client[model_name], client[climate_name]
            token = uuid4().hex
            owner = {'_id': 'owner', 'token': token, 'input_sha256': identity}
            attempted = []
            time_series_fields = [(DataValueFields.timestep, 1), (DataValueFields.utc, 1)]
            try:
                # A fixed document ID prevents concurrent imports from claiming the same database.
                for database in (model, climate):
                    attempted.append(database)
                    database.PREPARED_CASE_OWNER.insert_one(dict(owner))

                for table in model_tables:
                    name = table['collection']
                    rows = cls._read_prepared_json(directory / table['path'])
                    if name == DBTableNames.main_sitelist:
                        for row in rows:
                            row[FieldNames.db] = climate_name
                    cls._insert_prepared_rows(model[name], rows, table['date_columns'])

                model.create_collection(DBTableNames.gridfs_spatial)
                spatial_files = GridFS(model, DBTableNames.gridfs_spatial)
                for entry in spatial_catalog:
                    spatial_files.put(cls._read_prepared_spatial(directory, entry, mask),
                                      filename=entry['filename'], metadata=entry['metadata'])

                for name, table in climate_tables.items():
                    path = directory / table['file']
                    if table['format'] == 'csv':
                        fields = table['fields']
                        with path.open(newline='', encoding='utf-8') as stream:
                            rows = ({key: cls._prepared_value(value, fields.get(key, 'string'))
                                     for key, value in row.items()} for row in csv.DictReader(stream))
                            count = cls._insert_prepared_rows(climate[name], rows)
                    else:
                        count = cls._insert_prepared_rows(climate[name], cls._read_prepared_json(path),
                                                          table.get('date_columns', ()))
                    if count != table['rows']:
                        raise ValueError('Prepared table row count differs: %s' % name)
                climate[DBTableNames.data_values].create_index(
                    [(DataValueFields.type, 1), (DataValueFields.id, 1)] + time_series_fields,
                    unique=True)

                # The prepared observation CSVs represent 5-minute discharge at outlet station 1.
                measurement = climate[DBTableNames.observes]
                count = 0
                for path in observation_paths:
                    with path.open(newline='', encoding='utf-8') as stream:
                        rows = ({DataValueFields.id: 1, DataValueFields.type: 'Q',
                                 DataValueFields.timestep: 300,
                                 DataValueFields.utc: datetime.fromisoformat(row['time']),
                                 DataValueFields.value: float(row['obs_q'])}
                                for row in csv.DictReader(stream))
                        count += cls._insert_prepared_rows(measurement, rows)
                measurement.create_index(
                    [(DataValueFields.id, 1), (DataValueFields.type, 1)] + time_series_fields,
                    unique=True)
                print('Prepared model %s and climate %s imported. Observation rows: %d' %
                      (model_name, climate_name, count))
            except BaseException:
                for database in attempted:
                    if database.PREPARED_CASE_OWNER.find_one({'_id': 'owner', 'token': token}):
                        client.drop_database(database.name)
                raise

    @staticmethod
    def workflow(cfg):  # type: (PreprocessConfig) -> None
        """Building MongoDB workflow"""
        f = cfg.logs.build_mongo

        status_output('Import model parameters to MongoDB', 10, f)
        ImportParam2Mongo.workflow(cfg)
        n_subbasins = MongoQuery.get_init_parameter_value(cfg.maindb, SubbsnStatsName.subbsn_num)
        print('Number of subbasins: %d' % n_subbasins)

        status_output('Extract spatial parameters for reaches, landuse, soil, etc...', 20, f)
        extract_spatial_parameters(cfg)

        status_output('Generating reach table with initialized parameters...', 40, f)
        ImportReaches2Mongo.generate_reach_table(cfg)

        status_output('Importing necessary raster to MongoDB....', 50, f)
        ImportMongodbClass.spatial_rasters(cfg)

        status_output('Generating and importing IUH (Instantaneous Unit Hydrograph)....', 60, f)
        ImportMongodbClass.iuh(cfg, 0)
        ImportMongodbClass.iuh(cfg, n_subbasins)

        # Import grid layering data
        status_output('Generating and importing grid layering....', 70, f)
        ImportMongodbClass.grid_layering(cfg, 0)
        ImportMongodbClass.grid_layering(cfg, n_subbasins)

        # Import hydro-climate data
        status_output('Import climate data....', 80, f)
        ImportMongodbClass.climate_data(cfg)

        # Import weight and related data, this should after ImportMongodbClass.climate_data()
        status_output('Generating weight data for interpolation of meteorology data '
                      'and weight dependent parameters....', 85, f)
        ImportWeightData.workflow(cfg, 0)
        ImportWeightData.workflow(cfg, n_subbasins)

        # Measurement Data, such as discharge, sediment yield.
        status_output('Import observed data, such as discharge, sediment yield....', 90, f)
        ImportObservedData.workflow(cfg)

        # Import BMP scenario database to MongoDB
        # status_output('Importing bmp scenario....', 95, f)
        # ImportScenario2Mongo.scenario_from_texts(cfg)

        status_output('Build DB: %s finished!' % cfg.spatial_db, 100, f)

        # close connection to MongoDB
        # client.close()  # No need to explicitly close MongoClient! By lj.


def main():
    """TEST CODE"""
    from preprocess.config import parse_ini_configuration
    seims_cfg = parse_ini_configuration()

    ImportMongodbClass.workflow(seims_cfg)
    n_subbasins = MongoQuery.get_init_parameter_value(seims_cfg.maindb, SubbsnStatsName.subbsn_num)
    print('Number of subbasins: %d' % n_subbasins)
    # ImportWeightData.workflow(seims_cfg, 0)
    # ImportWeightData.workflow(seims_cfg, n_subbasins)
    ImportMongodbClass.grid_layering(seims_cfg, 0)
    ImportMongodbClass.grid_layering(seims_cfg, n_subbasins)


if __name__ == "__main__":
    main()
