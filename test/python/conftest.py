# SPDX-License-Identifier: GPL-3.0-or-later
#
# This file is part of Nominatim. (https://nominatim.org)
#
# Copyright (C) 2026 by the Nominatim developer community.
# For a full list of authors see the git log.
import itertools
import os
import sys
import asyncio
from pathlib import Path
from packaging.version import Version
import pytest_asyncio

if sys.platform == 'win32':
    if Version(pytest_asyncio.__version__) >= Version("1.4.0"):
        # pytest-asyncio hook for event loop factory.
        def pytest_asyncio_loop_factories(config, item):
            return {"selector": asyncio.SelectorEventLoop}
    else:
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import psycopg
from psycopg import sql as pysql
import pytest

# always test against the source
SRC_DIR = (Path(__file__) / '..' / '..' / '..').resolve()
sys.path.insert(0, str(SRC_DIR / 'src'))

from nominatim_db.config import Configuration
from nominatim_db.db import connection, properties
from nominatim_db.db.sql_preprocessor import SQLPreprocessor
import nominatim_db.tokenizer.factory

import dummy_tokenizer
from cursor import CursorForTesting


def pytest_addoption(parser):
    parser.addoption('--fail-on-skip', action='store_true',
                     help='Report skipped tests as failures.')


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.skipped and item.config.getoption('--fail-on-skip'):
        report.outcome = 'failed'


def _with_srid(geom, default=None):
    if geom is None:
        return None if default is None else f"SRID=4326;{default}"

    return f"SRID=4326;{geom}"


@pytest.fixture(scope='session')
def temp_db_template(tmp_path_factory):
    """ Create a template database with all required extensions.
    """
    name = 'test_nominatim_python_unittest_template'

    def _create(conn):
        conn.execute(pysql.SQL('DROP DATABASE IF EXISTS') + pysql.Identifier(name))
        conn.execute(pysql.SQL('CREATE DATABASE') + pysql.Identifier(name))
        with psycopg.connect(dbname=name) as template_conn:
            template_conn.execute('CREATE EXTENSION hstore')
            template_conn.execute('CREATE EXTENSION postgis')
            template_conn.execute('CREATE EXTENSION ltree')

    with psycopg.connect(dbname='postgres', autocommit=True) as conn:
        if 'PYTEST_XDIST_WORKER' not in os.environ:
            _create(conn)
        else:
            marker = tmp_path_factory.getbasetemp().parent / f'{name}.setup_done'
            conn.execute('SELECT pg_advisory_lock(hashtext(%s))', (name,))
            if not marker.exists():
                _create(conn)
                marker.touch()

    return name


def pytest_sessionfinish(session):
    """ Remove the template database. With pytest-xdist, this must only
        be done by the controller, which has no `workerinput`.
    """
    if not hasattr(session.config, 'workerinput'):
        with psycopg.connect(dbname='postgres', autocommit=True) as conn:
            conn.execute('DROP DATABASE IF EXISTS test_nominatim_python_unittest_template')


@pytest.fixture
def src_dir():
    return SRC_DIR


@pytest.fixture
def temp_db(monkeypatch, temp_db_template):
    """ Create an empty database for the test. The database name is also
        exported into NOMINATIM_DATABASE_DSN.
    """
    name = 'test_nominatim_python_unittest' + os.environ.get('PYTEST_XDIST_WORKER', '')

    with psycopg.connect(dbname='postgres', autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(pysql.SQL('DROP DATABASE IF EXISTS') + pysql.Identifier(name))
            cur.execute(pysql.SQL('CREATE DATABASE {} TEMPLATE {}')
                        .format(pysql.Identifier(name), pysql.Identifier(temp_db_template)))

    monkeypatch.setenv('NOMINATIM_DATABASE_DSN', 'dbname=' + name)

    yield name

    with psycopg.connect(dbname='postgres', autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(pysql.SQL('DROP DATABASE IF EXISTS') + pysql.Identifier(name))


@pytest.fixture
def dsn(temp_db):
    return 'dbname=' + temp_db


@pytest.fixture
def temp_db_conn(temp_db):
    """ Connection to the test database.
    """
    with connection.connect('', autocommit=True, dbname=temp_db) as conn:
        connection.register_hstore(conn)
        yield conn


@pytest.fixture
def temp_db_cursor(temp_db):
    """ Connection and cursor towards the test database. The connection will
        be in auto-commit mode.
    """
    with psycopg.connect(dbname=temp_db, autocommit=True, cursor_factory=CursorForTesting) as conn:
        connection.register_hstore(conn)
        with conn.cursor() as cur:
            yield cur


@pytest.fixture
def table_factory(temp_db_conn):
    """ A fixture that creates new SQL tables, potentially filled with
        content.
    """
    def mk_table(name, definition='id INT', content=None):
        with psycopg.ClientCursor(temp_db_conn) as cur:
            cur.execute(pysql.SQL("CREATE TABLE {} ({})")
                             .format(pysql.Identifier(name),
                                     pysql.SQL(definition)))
            if content:
                sql = pysql.SQL("INSERT INTO {} VALUES ({})")\
                           .format(pysql.Identifier(name),
                                   pysql.SQL(',').join([pysql.Placeholder()
                                                        for _ in range(len(content[0]))]))
                cur.executemany(sql, content)

    return mk_table


@pytest.fixture
def def_config():
    cfg = Configuration(None)
    return cfg


@pytest.fixture
def project_env(tmp_path):
    projdir = tmp_path / 'project'
    projdir.mkdir()
    cfg = Configuration(projdir)
    return cfg


@pytest.fixture
def country_table(table_factory):
    table_factory('country_name', 'partition INT, country_code varchar(2), name hstore')


@pytest.fixture
def country_row(country_table, temp_db_cursor):
    def _add(partition=None, country=None, names=None):
        temp_db_cursor.insert_row('country_name', partition=partition,
                                  country_code=country, name=names)

    return _add


@pytest.fixture
def load_sql(temp_db_conn, country_table):
    conf = Configuration(None)

    def _run(*filename, **kwargs):
        for fn in filename:
            SQLPreprocessor(temp_db_conn, conf).run_sql_file(temp_db_conn, fn, **kwargs)

    return _run


@pytest.fixture
def property_table(load_sql, temp_db_conn):
    load_sql('tables/nominatim_properties.sql')

    class _PropTable:
        def set(self, name, value):
            properties.set_property(temp_db_conn, name, value)

        def get(self, name):
            return properties.get_property(temp_db_conn, name)

    return _PropTable()


@pytest.fixture
def status_table(load_sql):
    """ Create an empty version of the status table and
        the status logging table.
    """
    load_sql('tables/status.sql')


@pytest.fixture
def place_table(temp_db, table_factory):
    """ Create an empty version of the place table.
    """
    table_factory('place',
                  """osm_id int8 NOT NULL,
                     osm_type char(1) NOT NULL,
                     class text NOT NULL,
                     type text NOT NULL,
                     name hstore,
                     admin_level smallint,
                     address HSTORE,
                     extratags HSTORE,
                     categories ltree[],
                     geometry GEOMETRY(Geometry,4326) NOT NULL""")


@pytest.fixture
def place_row(place_table, temp_db_cursor):
    """ A factory for rows in the place table. The table is created as a
        prerequisite to the fixture.
    """
    idseq = itertools.count(1001)

    def _insert(osm_type='N', osm_id=None, cls='amenity', typ='cafe', names=None,
                admin_level=None, address=None, extratags=None, categories=None,
                geom='POINT(0 0)'):
        args = {'osm_type': osm_type, 'osm_id': osm_id or next(idseq),
                'class': cls, 'type': typ, 'name': names,
                'admin_level': admin_level, 'address': address,
                'extratags': extratags, 'categories': categories,
                'geometry': _with_srid(geom)}
        temp_db_cursor.insert_row('place', **args)

    return _insert


@pytest.fixture
def place_postcode_table(temp_db, table_factory):
    """ Create an empty version of the place_postcode table.
    """
    table_factory('place_postcode',
                  """osm_type char(1) NOT NULL,
                     osm_id bigint NOT NULL,
                     postcode text NOT NULL,
                     country_code TEXT,
                     centroid GEOMETRY(Point, 4326) NOT NULL,
                     geometry GEOMETRY(Geometry, 4326)""")


@pytest.fixture
def place_postcode_row(place_postcode_table, temp_db_cursor):
    """ A factory for rows in the place_postcode table. The table is created as a
        prerequisite to the fixture.
    """
    idseq = itertools.count(5001)

    def _insert(osm_type='N', osm_id=None, postcode=None, country=None,
                centroid='POINT(12.0 4.0)', geom=None):
        temp_db_cursor.insert_row('place_postcode',
                                  osm_type=osm_type, osm_id=osm_id or next(idseq),
                                  postcode=postcode, country_code=country,
                                  centroid=_with_srid(centroid),
                                  geometry=_with_srid(geom))

    return _insert


@pytest.fixture
def place_interpolation_table(temp_db, table_factory):
    """ Create an empty version of the place_interpolation table.
    """
    table_factory('place_interpolation',
                  """osm_id bigint NOT NULL,
                     type TEXT,
                     address HSTORE,
                     nodes BIGINT[],
                     geometry GEOMETRY(Geometry, 4326)""")


@pytest.fixture
def place_interpolation_row(place_interpolation_table, temp_db_cursor):
    """ A factory for rows in the place_interpolation table. The table is created as a
        prerequisite to the fixture.
    """
    idseq = itertools.count(30001)

    def _insert(osm_id=None, typ='odd', address=None,
                nodes=None, geom='LINESTRING(0.1 0.21, 0.1 0.2)'):
        params = {'osm_id': osm_id or next(idseq),
                  'type': typ, 'address': address, 'nodes': nodes,
                  'geometry': _with_srid(geom)}
        temp_db_cursor.insert_row('place_interpolation', **params)

    return _insert


@pytest.fixture
def placex_table(temp_db, temp_db_conn, load_sql, place_table):
    """ Create an empty version of the placex table.
    """
    load_sql('tables/placex.sql')
    temp_db_conn.execute("CREATE SEQUENCE IF NOT EXISTS seq_place START 1")


@pytest.fixture
def placex_row(placex_table, temp_db_cursor):
    """ A factory for rows in the placex table. The table is created as a
        prerequisite to the fixture.
    """
    idseq = itertools.count(1001)

    def _add(osm_type='N', osm_id=None, cls='amenity', typ='cafe', names=None,
             admin_level=None, address=None, extratags=None, categories=None,
             geom='POINT(10 4)', country=None, housenumber=None, rank_search=30,
             rank_address=30, centroid='POINT(10 4)', indexed_status=0,
             indexed_date=None, importance=0.00001):
        args = {'place_id': pysql.SQL("nextval('seq_place')"),
                'osm_type': osm_type, 'osm_id': osm_id or next(idseq),
                'class': cls, 'type': typ, 'name': names, 'admin_level': admin_level,
                'address': address, 'housenumber': housenumber,
                'rank_search': rank_search, 'rank_address': rank_address,
                'extratags': extratags, 'categories': categories, 'importance': importance,
                'centroid': _with_srid(centroid), 'geometry': _with_srid(geom),
                'country_code': country,
                'indexed_status': indexed_status, 'indexed_date': indexed_date,
                'partition': pysql.Literal(0), 'geometry_sector': pysql.Literal(1)}
        return temp_db_cursor.insert_row('placex', **args)

    return _add


@pytest.fixture
def osmline_table(temp_db, load_sql):
    load_sql('tables/interpolation.sql')


@pytest.fixture
def osmline_row(osmline_table, temp_db_cursor):
    idseq = itertools.count(20001)

    def _add(osm_id=None, geom='LINESTRING(12.0 11.0, 12.003 11.0)'):
        return temp_db_cursor.insert_row(
            'location_property_osmline',
            place_id=pysql.SQL("nextval('seq_place')"),
            osm_id=osm_id or next(idseq),
            geometry_sector=pysql.Literal(20),
            partition=pysql.Literal(0),
            indexed_status=1,
            linegeo=_with_srid(geom))

    return _add


@pytest.fixture
def postcode_table(temp_db, load_sql):
    load_sql('tables/postcodes.sql')


@pytest.fixture
def postcode_row(postcode_table, temp_db_cursor):
    def _add(country, postcode, x=34.5, y=-9.33, is_area=False):
        geom = _with_srid(f"POINT({x} {y})")
        return temp_db_cursor.insert_row(
            'location_postcodes',
            place_id=pysql.SQL("nextval('seq_place')"),
            indexed_status=pysql.Literal(1),
            country_code=country, postcode=postcode, is_area=is_area,
            centroid=geom,
            rank_search=pysql.Literal(16),
            geometry=('ST_Expand(%s::geometry, 0.005)', geom))

    return _add


@pytest.fixture
def sql_preprocessor_cfg(tmp_path, table_factory, temp_db, country_row):
    for part in range(3):
        country_row(partition=part)

    cfg = Configuration(None)
    cfg.set_libdirs(sql=tmp_path)
    return cfg


@pytest.fixture
def sql_preprocessor(sql_preprocessor_cfg, temp_db_conn):
    return SQLPreprocessor(temp_db_conn, sql_preprocessor_cfg)


@pytest.fixture
def tokenizer_mock(monkeypatch, property_table):
    """ Sets up the configuration so that the test dummy tokenizer will be
        loaded when the tokenizer factory is used. Also returns a factory
        with which a new dummy tokenizer may be created.
    """
    monkeypatch.setenv('NOMINATIM_TOKENIZER', 'dummy')

    def _import_dummy(*args, **kwargs):
        return dummy_tokenizer

    monkeypatch.setattr(nominatim_db.tokenizer.factory,
                        "_import_tokenizer", _import_dummy)
    property_table.set('tokenizer', 'dummy')

    def _create_tokenizer():
        return dummy_tokenizer.DummyTokenizer(None)

    return _create_tokenizer
