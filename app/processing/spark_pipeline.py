"""
PySpark is the processing engine for both stages the brief calls for:

  1. event-level risk scores   -> min(100, severity * 20 * confidence * recency_weight)
  2. company-level aggregation -> average of each company's five highest event scores,
                                   classified Low / Medium / High

Everything from "load the cleaned records" onward runs as Spark DataFrame
operations - no pandas anywhere in this file.
"""
import os
import sys
from datetime import datetime, timezone

from pyspark.sql import SparkSession, DataFrame, Window
from pyspark.sql import functions as F
from pyspark.sql.types import (
    StructType, StructField, StringType, IntegerType, DoubleType,
)

from app.config import TOP_N_EVENTS_FOR_COMPANY_SCORE
from app.models.event import CleanEvent

# PySpark launches worker subprocesses by shelling out to a bare "python"/
# "python3" on PATH. On Windows that can hit the Microsoft Store alias stub
# instead of the actual (venv) interpreter, which fails with "Python was not
# found". Pinning both vars to sys.executable makes Spark use exactly the
# interpreter this process is already running under - works the same on
# macOS/Linux, and is a no-op there since PATH is usually correct anyway.
os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
os.environ.setdefault("PYSPARK_DRIVER_PYTHON", sys.executable)

EVENT_SCHEMA = StructType([
    StructField("event_id", StringType(), True),
    StructField("company_name", StringType(), False),
    StructField("category", StringType(), False),
    StructField("severity", IntegerType(), False),
    StructField("confidence", DoubleType(), False),
    StructField("published_at", StringType(), False),
    StructField("country", StringType(), True),
    StructField("source", StringType(), True),
    StructField("description", StringType(), True),
    StructField("origin", StringType(), True),
])


def get_spark(app_name: str = "SignalWatch") -> SparkSession:
    return (
        SparkSession.builder
        .appName(app_name)
        .master("local[*]")
        .config("spark.sql.shuffle.partitions", "4")   # small dataset, no need for 200
        .config("spark.ui.showConsoleProgress", "false")
        .getOrCreate()
    )


def events_to_dataframe(spark: SparkSession, events: list[CleanEvent]) -> DataFrame:
    rows = [
        (e.event_id, e.company_name, e.category, e.severity, e.confidence,
         e.published_at, e.country, e.source, e.description, e.origin)
        for e in events
    ]
    return spark.createDataFrame(rows, schema=EVENT_SCHEMA)


def add_event_risk_scores(df: DataFrame, as_of: datetime | None = None) -> DataFrame:
    """Event Risk Score = min(100, severity * 20 * confidence * recency_weight)."""
    as_of = as_of or datetime.now(timezone.utc)

    published_ts = F.to_timestamp("published_at")
    days_old = (F.lit(as_of).cast("timestamp").cast("long") - published_ts.cast("long")) / 86400.0

    recency_weight = (
        F.when(days_old <= 7, F.lit(1.0))
         .when(days_old <= 30, F.lit(0.8))
         .otherwise(F.lit(0.6))
    )

    raw_score = F.col("severity") * F.lit(20.0) * F.col("confidence") * recency_weight
    event_risk_score = F.round(F.least(F.lit(100.0), raw_score), 2)

    return (
        df.withColumn("days_old", F.round(days_old, 2))
          .withColumn("recency_weight", recency_weight)
          .withColumn("event_risk_score", event_risk_score)
    )


def classify(score_col: str = "risk_score"):
    return (
        F.when(F.col(score_col) < 40, F.lit("Low"))
         .when(F.col(score_col) < 70, F.lit("Medium"))
         .otherwise(F.lit("High"))
    )


def aggregate_by_company(scored_df: DataFrame) -> DataFrame:
    """
    Company Risk Score = average of that company's five highest event scores
    (all of them if the company has fewer than five events).
    """
    ranked = Window.partitionBy("company_name").orderBy(F.col("event_risk_score").desc())
    top_events = (
        scored_df
        .withColumn("rank", F.row_number().over(ranked))
        .filter(F.col("rank") <= TOP_N_EVENTS_FOR_COMPANY_SCORE)
    )

    scores = (
        top_events.groupBy("company_name")
        .agg(F.round(F.avg("event_risk_score"), 2).alias("risk_score"))
    )

    event_counts = scored_df.groupBy("company_name").agg(
        F.count("*").alias("event_count"),
        F.first("country", ignorenulls=True).alias("country"),
    )

    category_counts = (
        scored_df.groupBy("company_name", "category")
        .agg(F.count("*").alias("n"))
    )
    top_categories = (
        category_counts
        .withColumn("rank", F.row_number().over(
            Window.partitionBy("company_name").orderBy(F.col("n").desc())))
        .filter(F.col("rank") <= 3)
        .groupBy("company_name")
        .agg(F.collect_list("category").alias("top_categories"))
    )

    result = (
        scores
        .join(event_counts, "company_name")
        .join(top_categories, "company_name")
        .withColumn("risk_level", classify("risk_score"))
        .select("company_name", "risk_score", "risk_level", "event_count",
                "top_categories", "country")
        .orderBy(F.col("risk_score").desc())
    )
    return result
