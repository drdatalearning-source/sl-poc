"""
Generate synthetic data for POC_DB.DWH and load into Snowflake.

Row targets:
  SOURCE_ARR_WATERFALL_OFFICIAL  10,000 rows
  SOURCE_ARR_DAILY_ARR           50,000 rows

Usage:
  pip install pandas
  python poc/scripts/generate_synthetic.py \
    --account <orgname-accountname> \
    --user <username> \
    --password <password>

Note: "date" column in production SOURCE_ARR_WATERFALL_OFFICIAL is a reserved-word
quoted lowercase column. In the POC we use DATE (uppercase) to avoid quoting
complexity. Downstream models reference it as DATE.
"""

import argparse
import calendar
import random
import uuid
from datetime import date, timedelta

import pandas as pd
import snowflake.connector
from snowflake.connector.pandas_tools import write_pandas

SEED = 42
random.seed(SEED)

N_ACCOUNTS = 200
WATERFALL_TARGET = 10_000
DAILY_ARR_TARGET = 50_000

# --- Vocabularies ---

PRODUCTS = ["Redis Enterprise", "Redis Cloud", "Redis Stack", "Redis Insight"]
SUB_PRODUCTS = {
    "Redis Enterprise": ["Fixed", "Flexible", "Annual"],
    "Redis Cloud": ["Essentials", "Pro", "Ultimate"],
    "Redis Stack": ["Basic", "Pro"],
    "Redis Insight": ["Standard"],
}
CLASS_MAP = [(1, "Contracted"), (2, "On-Demand")]
HT_LT_VALUES = ["HT", "LT"]
SEGMENTS = ["Enterprise", "Mid-Market", "SMB", "Startup"]
REGIONS = ["AMER", "EMEA", "APAC", "LATAM"]
SUB_REGIONS = {
    "AMER": ["US East", "US West", "Canada"],
    "EMEA": ["Western Europe", "Eastern Europe", "MEA"],
    "APAC": ["ANZ", "ASEAN", "Japan", "India"],
    "LATAM": ["Brazil", "Mexico", "Other"],
}
INDUSTRIES = ["Technology", "Finance", "Healthcare", "Retail", "Media", "Manufacturing", "Education"]
CHANNELS = ["Azure", "AWS", "GCP", "Direct"]
SIGNUPSOURCES = ["direct", "partner", "marketplace", "referral", "inbound"]
SRC_VALUES = ["heroku", "vercel", "redis"]
COUNTRY_CODES = ["US", "GB", "DE", "FR", "JP", "AU", "CA", "SG", "BR", "IN"]
COUNTRY_NAMES = {
    "US": "United States", "GB": "United Kingdom", "DE": "Germany",
    "FR": "France", "JP": "Japan", "AU": "Australia", "CA": "Canada",
    "SG": "Singapore", "BR": "Brazil", "IN": "India",
}
NS_DESCS = [
    "Redis Enterprise Annual License", "Redis Cloud Pro Monthly",
    "Redis Cloud Essentials", "Support Premium", "Professional Services",
    "Redis Stack License", "Marketplace AWS", "Marketplace GCP",
]


# --- Account pool (shared between both tables) ---

def make_account_pool():
    accounts = []
    for _ in range(N_ACCOUNTS):
        aid = str(uuid.uuid4())[:8].upper()
        region = random.choice(REGIONS)
        cc = random.choice(COUNTRY_CODES)
        accounts.append({
            "account_id": aid,
            "account_name": f"Account {aid}",
            "sfdc_account_id": "00" + str(uuid.uuid4()).replace("-", "")[:13].upper(),
            "sfdc_account_name": f"SFDC {aid}",
            "segment": random.choice(SEGMENTS),
            "tam": f"TAM {random.randint(1, 20)}",
            "tam_email": f"tam{random.randint(1, 20)}@redis.com",
            "region": region,
            "sub_region": random.choice(SUB_REGIONS[region]),
            "sales_rep": f"Rep {random.randint(1, 30)}",
            "sales_rep_email": f"rep{random.randint(1, 30)}@redis.com",
            "billing_country_code": cc,
            "billing_country_name": COUNTRY_NAMES[cc],
            "industry": random.choice(INDUSTRIES),
            "ht_lt": random.choice(HT_LT_VALUES),
            "signupsource": random.choice(SIGNUPSOURCES),
            "src": random.choice(SRC_VALUES),
            "channel": random.choice(CHANNELS),
            "class_id": random.choice([1, 2]),
        })
    return accounts


# --- Date helpers ---

def monthly_dates(start_year=2022, end_year=2024):
    """Last day of each month from start_year-01 to end_year-12."""
    result = []
    for year in range(start_year, end_year + 1):
        for month in range(1, 13):
            last = calendar.monthrange(year, month)[1]
            result.append(date(year, month, last))
    return result


def month_of_calendar(d):
    return int(d.strftime("%Y%m"))


def quarter_of_calendar(d):
    return int(f"{d.year}{(d.month - 1) // 3 + 1}")


def is_last_month_of_quarter(d):
    return "Y" if d.month in (3, 6, 9, 12) else None


# --- Waterfall generator ---

def generate_waterfall(accounts):
    """
    Grain: account_id x date x product x sub_product x class_name x ht_lt x signupsource
    200 accounts x 36 months x avg 1.6 product lines ≈ 11,500 rows → sample to 10,000.
    """
    dates = monthly_dates()
    rows = []

    for acc in accounts:
        # 40% of accounts get a second product line — reaches target row count
        n_lines = 2 if random.random() < 0.6 else 1
        product_lines = []
        for _ in range(n_lines):
            product = random.choice(PRODUCTS)
            sub_product = random.choice(SUB_PRODUCTS[product])
            class_id, class_name = CLASS_MAP[acc["class_id"] - 1]
            product_lines.append((product, sub_product, class_id, class_name))

        arr_base = round(random.uniform(5_000, 500_000), 2)

        for d in dates:
            for product, sub_product, class_id, class_name in product_lines:
                arr = round(arr_base * random.uniform(0.92, 1.08), 2)
                rows.append({
                    "DATE": d,
                    "MONTH_OF_CALENDAR": month_of_calendar(d),
                    "REDIS_QUARTER_IN_CALENDAR": quarter_of_calendar(d),
                    "IS_LAST_MONTH_REDIS_Q": is_last_month_of_quarter(d),
                    "SM_ACCOUNT_ID": "SM" + acc["account_id"],
                    "ACCOUNT_ID": acc["account_id"],
                    "ACCOUNT_NAME": acc["account_name"],
                    "SEGMENT": acc["segment"],
                    "SEGMENT_SCD": acc["segment"],
                    "TAM": acc["tam"],
                    "TAM_EMAIL": acc["tam_email"],
                    "REGION": acc["region"],
                    "SUB_REGION": acc["sub_region"],
                    "SALES_REP": acc["sales_rep"],
                    "SALES_REP_EMAIL": acc["sales_rep_email"],
                    "BILLING_COUNTRY_CODE": acc["billing_country_code"],
                    "BILLING_COUNTRY_NAME": acc["billing_country_name"],
                    "INDUSTRY": acc["industry"],
                    "PRODUCT": product,
                    "SUB_PRODUCT": sub_product,
                    "CLASS_ID": class_id,
                    "CLASS_NAME": class_name,
                    "HT_LT": acc["ht_lt"],
                    "SOURCE_TAB": acc["src"],
                    "SIGNUPSOURCE": acc["signupsource"],
                    "SRC": acc["src"],
                    "NON_DATA_TRANSFER": random.choice([0, 1]),
                    "ARR": arr,
                    "DW_INSERT_TIMESTAMP": pd.Timestamp.now(),
                })

    df = pd.DataFrame(rows)
    if len(df) > WATERFALL_TARGET:
        df = df.sample(n=WATERFALL_TARGET, random_state=SEED).reset_index(drop=True)
    return df


# --- Daily ARR generator ---

def generate_daily_arr(accounts):
    """
    Grain: account_id x validity_date x invoice_id x item_line
    200 accounts x ~250 sampled dates x avg 1 invoice x avg 1.5 lines ≈ 75,000 → sample to 50,000.
    """
    start = date(2022, 1, 1)
    end = date(2024, 12, 31)
    all_dates = [start + timedelta(days=i) for i in range((end - start).days + 1)]

    dates_per_account = (DAILY_ARR_TARGET // N_ACCOUNTS) + 10

    rows = []
    for acc in accounts:
        product = random.choice(PRODUCTS)
        sub_product = random.choice(SUB_PRODUCTS[product])
        class_name = "Contracted" if acc["class_id"] == 1 else "On-Demand"
        sampled_dates = random.sample(all_dates, min(dates_per_account, len(all_dates)))

        for d in sampled_dates:
            last_day = calendar.monthrange(d.year, d.month)[1]
            is_last = "Y" if d.day == last_day else "N"
            invoice_id = "INV-" + str(uuid.uuid4())[:8].upper()
            n_lines = random.choices([1, 2], weights=[70, 30])[0]

            for line in range(1, n_lines + 1):
                rows.append({
                    "VALIDITY_DATE": d,
                    "IS_LAST_DAY_OF_MONTH": is_last,
                    "ACCOUNT_ID": acc["account_id"],
                    "ACCOUNT_NAME": acc["account_name"],
                    "SFDC_ACCOUNT_ID": None if random.random() < 0.05 else acc["sfdc_account_id"],
                    "SFDC_ACCOUNT_NAME": None if random.random() < 0.05 else acc["sfdc_account_name"],
                    "CLASS_NAME": class_name,
                    "CHANNEL": acc["channel"],
                    "PRODUCT": product,
                    "SUB_PRODUCT": sub_product,
                    "INVOICE_ID": invoice_id,
                    "ITEM_LINE": line,
                    "GP_IND": random.choices([0, 1], weights=[95, 5])[0],
                    "ARR": round(random.uniform(1_000, 500_000), 2),
                    "IS_PS": "Y" if random.random() < 0.05 else "N",
                    "IS_ESSENTIAL": random.choice(["Y", "N", "Essential Flex"]),
                    "NS_INVOICE_DESC": random.choice(NS_DESCS),
                })

    df = pd.DataFrame(rows)
    if len(df) > DAILY_ARR_TARGET:
        df = df.sample(n=DAILY_ARR_TARGET, random_state=SEED).reset_index(drop=True)
    return df


# --- Snowflake load ---

def load(df, table_name, conn):
    success, _, num_rows, _ = write_pandas(
        conn=conn,
        df=df,
        table_name=table_name,
        database="POC_DB",
        schema="DWH",
        overwrite=True,
        auto_create_table=True,
        quote_identifiers=False,
    )
    print(f"  {table_name}: {num_rows} rows loaded (success={success})")


# --- Validation ---

def validate(conn):
    cur = conn.cursor()
    print("\nValidation:")

    for tbl, minimum in [("SOURCE_ARR_WATERFALL_OFFICIAL", WATERFALL_TARGET), ("SOURCE_ARR_DAILY_ARR", DAILY_ARR_TARGET)]:
        cur.execute(f"SELECT COUNT(*) FROM POC_DB.DWH.{tbl}")
        count = cur.fetchone()[0]
        status = "OK" if count >= minimum else "FAIL"
        print(f"  [{status}] {tbl}: {count} rows (min {minimum})")

    cur.execute("SELECT COUNT(*) FROM POC_DB.DWH.SOURCE_ARR_WATERFALL_OFFICIAL WHERE ACCOUNT_ID IS NULL")
    null_w = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM POC_DB.DWH.SOURCE_ARR_DAILY_ARR WHERE ACCOUNT_ID IS NULL")
    null_d = cur.fetchone()[0]
    print(f"  [{'OK' if null_w == 0 else 'FAIL'}] Null ACCOUNT_ID in waterfall: {null_w}")
    print(f"  [{'OK' if null_d == 0 else 'FAIL'}] Null ACCOUNT_ID in daily ARR: {null_d}")

    cur.execute("""
        SELECT
            COUNT(DISTINCT d.ACCOUNT_ID) AS overlap,
            (SELECT COUNT(DISTINCT ACCOUNT_ID) FROM POC_DB.DWH.SOURCE_ARR_DAILY_ARR) AS total_d
        FROM POC_DB.DWH.SOURCE_ARR_DAILY_ARR d
        WHERE d.ACCOUNT_ID IN (
            SELECT DISTINCT ACCOUNT_ID FROM POC_DB.DWH.SOURCE_ARR_WATERFALL_OFFICIAL
        )
    """)
    overlap, total_d = cur.fetchone()
    pct = overlap / total_d * 100 if total_d else 0
    print(f"  [{'OK' if pct >= 80 else 'FAIL'}] Account ID overlap: {overlap}/{total_d} = {pct:.1f}% (need ≥80%)")

    cur.close()


# --- Entry point ---

def main():
    parser = argparse.ArgumentParser(description="Load synthetic data into POC_DB.DWH")
    parser.add_argument("--account", required=True, help="Snowflake account identifier (orgname-accountname)")
    parser.add_argument("--user", required=True, help="Snowflake username")
    parser.add_argument("--password", required=True, help="Snowflake password")
    args = parser.parse_args()

    print("Generating account pool (200 accounts)...")
    accounts = make_account_pool()

    print("Generating SOURCE_ARR_WATERFALL_OFFICIAL...")
    df_waterfall = generate_waterfall(accounts)
    print(f"  {len(df_waterfall)} rows ready")

    print("Generating SOURCE_ARR_DAILY_ARR...")
    df_daily = generate_daily_arr(accounts)
    print(f"  {len(df_daily)} rows ready")

    print("Connecting to Snowflake...")
    conn = snowflake.connector.connect(
        account=args.account,
        user=args.user,
        password=args.password,
        role="POC_ENGINEER",
        warehouse="POC_WH",
        database="POC_DB",
        schema="DWH",
    )

    print("Loading tables...")
    load(df_waterfall, "SOURCE_ARR_WATERFALL_OFFICIAL", conn)
    load(df_daily, "SOURCE_ARR_DAILY_ARR", conn)

    validate(conn)
    conn.close()
    print("\nDone.")


if __name__ == "__main__":
    main()
