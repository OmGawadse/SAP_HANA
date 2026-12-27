"""Offline checks for these BAS models only. Uses Python 3.9+ and SQLite, without SAP credentials."""
import argparse
import csv
import json
import sqlite3
import xml.etree.ElementTree as ET
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / 'db' / 'src'
XSI_TYPE = '{http://www.w3.org/2001/XMLSchema-instance}type'
REGIONS = dict(enumerate(['North', 'South', 'East', 'West', 'Central'], 1))
CATEGORIES = dict(enumerate(['Electronics', 'Clothing', 'Sports and Fitness', 'Groceries', 'Self Care'], 1))
FIELDS = {
    'CUSTOMER': 'CUSTOMER_ID NAME CITY REGION_ID',
    'PRODUCT': 'PRODUCT_ID PRODUCT_NAME CATEGORY_ID',
    'SALES': 'SALES_ID CUSTOMER_ID PURCHASE_DATE PAYMENT_METHOD ORDER_STATUS',
    'SALES_ITEMS': 'SALES_ITEM_ID SALES_ID PRODUCT_ID QUANTITY UNIT_PRICE DISCOUNT_PERCENT',
}
# Two customers with the same name, two lines in one order, and one cancellation.
# Include a null discount and a fractional percentage. Only the line price is historical.
SAMPLE = {
    'CUSTOMER': [(1, 'A Rao', 'Pune', 4), (2, 'A Rao', 'Kochi', 2)],
    'PRODUCT': [(8, 'Charger', 1), (9, 'Tea', 4)],
    'SALES': [(11, 1, '2024-12-31', 'UPI', 'Delivered'),
              (12, 2, '2025-01-01', 'Debit Card', 'Cancelled'),
              (13, 1, '2025-01-01', 'UPI', 'Delivered')],
    'SALES_ITEMS': [(91, 11, 8, 2, '100.00', '10'), (92, 11, 9, 1, '50.00', None),
                    (93, 12, 9, 1, '50.00', '0'), (94, 13, 8, 3, '19.99', '2.50')],
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_tables(db, folder):
    synonyms = json.loads((SRC / 'PROJECT_TABLES.hdbsynonym').read_text(encoding='utf-8'))
    tables = dict(FIELDS, CATEGORY='CATEGORY_ID CATEGORY_NAME', REGION='REGION_ID REGION_NAME COUNTRY')
    require(set(synonyms) == {t + '_EXT' for t in tables}, 'Expected six _EXT synonyms')
    for table, field_list in tables.items():
        local = table + '_EXT'
        require(synonyms[local]['target'] == {'object': table, 'schema': 'MAIN_PROJECT'}, local)
        fields = field_list.split()
        if table == 'CATEGORY':
            rows = list(CATEGORIES.items())
        elif table == 'REGION':
            rows = [(k, v, 'India') for k, v in REGIONS.items()]
        elif folder:
            with (folder / (table.lower() + '_data.csv')).open(encoding='utf-8-sig', newline='') as f:
                rows = [[r[k] or None for k in fields] for r in csv.DictReader(f)]
        else:
            rows = SAMPLE[table]
        types = ['INTEGER' if f.endswith('_ID') or f == 'QUANTITY' else 'TEXT' for f in fields]
        columns = ', '.join(f'{k} {t}' for k, t in zip(fields, types))
        db.execute(f'CREATE TABLE {local} ({columns}, PRIMARY KEY ({fields[0]}))')
        db.executemany(f'INSERT INTO {local} VALUES ({",".join("?" for _ in fields)})', rows)


def model(db, path):
    """Translate this project's projections, joins and logical SUM measures to SQLite."""
    root = ET.parse(path).getroot()
    name = root.get('id')
    require(name == path.stem and root.get('dataCategory') == 'CUBE', path.name)
    refs = {s.get('id'): s.findtext('resourceUri') for s in root.find('dataSources')}
    for node in root.find('calculationViews'):
        node_id = node.get('id')
        inputs = node.findall('input')
        kind = node.get(XSI_TYPE)
        cols, sources = {}, []
        for i, inp in enumerate(inputs):
            sources.append(refs[inp.get('node')] + f' t{i}')
            for m in inp.findall('mapping'):
                cols.setdefault(m.get('target'), []).append(f"t{i}.{m.get('source')}")
        require(set(cols) == {c.get('id') for c in node.find('viewAttributes')}, node_id)
        source = sources[0]
        if kind == 'Calculation:JoinView':
            key = node.find('joinAttribute').get('name')
            require(len(inputs) == 2 and node.get('joinType') == 'inner', node_id)
            require([k for k in cols if len(cols[k]) > 1] == [key], key)
            source += ' INNER JOIN ' + sources[1] + ' ON ' + ' = '.join(cols[key])
        else:
            require(kind == 'Calculation:ProjectionView' and len(inputs) == 1, node_id)
        select = [v[0] + ' AS ' + k for k, v in cols.items()]
        for c in node.find('calculatedViewAttributes'):
            require(c.get('expressionLanguage') == 'SQL', c.get('id'))
            select.append(c.findtext('formula') + ' AS ' + c.get('id'))
        refs[node_id] = name + '_' + node_id
        db.execute(f"CREATE TEMP VIEW {refs[node_id]} AS SELECT {', '.join(select)} FROM {source}")

    logical = root.find('logicalModel')
    output = logical.get('id')
    select, dims = [], []
    for a in logical.find('attributes'):
        key = a.find('keyMapping')
        require(key.get('columnObjectName') == output, name)
        dims.append(key.get('columnName'))
        select.append(dims[-1] + ' AS ' + a.get('id'))
    for measure in logical.find('baseMeasures'):
        key = measure.find('measureMapping')
        require(measure.get('aggregationType') == 'sum' and key.get('columnObjectName') == output, name)
        select.append('SUM(' + key.get('columnName') + ') AS ' + measure.get('id'))
    db.execute(f"CREATE TEMP TABLE {name} AS SELECT {', '.join(select)} FROM {refs[output]} "
               f"GROUP BY {', '.join(dims)}")


def verify(db):
    # Independent reference built from master data, order headers and individual item prices.
    def index(table):
        return {r[0]: r for r in db.execute('SELECT * FROM ' + table + '_EXT')}
    sales, products, customers = index('SALES'), index('PRODUCT'), index('CUSTOMER')
    expected = defaultdict(lambda: defaultdict(lambda: [0, Decimal(0)]))
    days, orders = set(), set()
    reports = {
        'CV_SALES_REVENUE': 'PURCHASE_DATE SALES_ID SALES_ITEM_ID CUSTOMER_ID PRODUCT_ID PAYMENT_METHOD ORDER_STATUS',
        'CV_PRODUCT_CATEGORY_ANALYTICS': 'PRODUCT_ID PRODUCT_NAME CATEGORY_ID CATEGORY_NAME PURCHASE_DATE ORDER_STATUS',
        'CV_CUSTOMER_REGION_ANALYTICS': 'CUSTOMER_ID CUSTOMER_NAME CITY REGION_ID REGION_NAME COUNTRY PURCHASE_DATE ORDER_STATUS',
        'CV_TIME_BASED_ANALYTICS': 'SALES_YEAR SALES_MONTH PURCHASE_DATE ORDER_STATUS',
        'CV_PAYMENT_ORDER_ANALYTICS': 'PAYMENT_METHOD ORDER_STATUS SALES_ID PURCHASE_DATE',
    }
    for item, oid, pid, qty, price, discount in db.execute('SELECT * FROM SALES_ITEMS_EXT'):
        _, cid, date, payment, status = sales[oid]
        _, person, city, region = customers[cid]
        _, product, category = products[pid]
        net = qty * Decimal(price) * (1 - Decimal(discount or '0') / 100)
        keys = [(date, oid, item, cid, pid, payment, status),
                (pid, product, category, CATEGORIES[category], date, status),
                (cid, person, city, region, REGIONS[region], 'India', date, status),
                (int(date[:4]), int(date[5:7]), date, status), (payment, status, oid, date)]
        for name, key in zip(reports, keys):
            values = expected[name][key]
            values[0] += qty
            values[1] += net
        days.add(date)
        orders.add(oid)
    require(orders and orders == set(sales), 'Every order must have at least one line')
    for name, fields in reports.items():
        cols = ', '.join(fields.split())
        rows = db.execute(f'SELECT {cols}, QUANTITY, NET_REVENUE FROM {name}').fetchall()
        goal = expected[name]
        require(len(rows) == len(goal), f'{name} group count mismatch')
        for row in rows:
            key, units, net = row[:-2], row[-2], Decimal(str(row[-1]))
            reference = goal.pop(key)
            require(reference[0] == units and abs(reference[1] - net) < Decimal('0.0000005'),
                    f'{name} mismatch for {key}')
        print(f'PASS  {name}  ({len(rows):,} groups)')
    overview = dict(db.execute('SELECT SALES_ID, ORDER_COUNT FROM CV_SALES_OVERVIEW'))
    require(overview == dict.fromkeys(orders, 1), 'Overview order counts')
    print('PASS  CV_SALES_OVERVIEW  (separate example)')
    count, units, amount = db.execute('SELECT COUNT(*), SUM(QUANTITY), SUM(NET_REVENUE) FROM CV_SALES_REVENUE').fetchone()
    print(f'{len(orders):,} orders | {count:,} lines | {len(days):,} dates | {units:,} units | INR {amount:,.2f}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path, nargs='?', help='Main_Datasets folder with four CSVs')
    args = parser.parse_args()
    print('Offline model checks using', args.folder or 'four synthetic sales items')
    db = sqlite3.connect(':memory:')
    db.create_function('YEAR', 1, lambda d: int(d[:4]))
    db.create_function('MONTH', 1, lambda d: int(d[5:7]))
    load_tables(db, args.folder)
    views = sorted(SRC.glob('*.hdbcalculationview'), key=lambda p: p.stem != 'CV_SALES_REVENUE')
    require(len(views) == 5, 'Expected five deployment views')
    for view in views + [ROOT / 'examples' / 'CV_SALES_OVERVIEW.hdbcalculationview']:
        model(db, view)
    verify(db)
    db.close()


if __name__ == '__main__':
    main()
