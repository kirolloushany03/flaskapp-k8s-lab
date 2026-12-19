import logging
import os

from opentelemetry import metrics, trace
from opentelemetry.exporter.otlp.proto.grpc.log_exporter import OTLPLogExporter
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.flask import FlaskInstrumentor
from opentelemetry.instrumentation.logging.handler import LoggingHandler
from opentelemetry.instrumentation.pymysql import PyMySQLInstrumentor
from opentelemetry.logs import set_logger_provider
from opentelemetry.sdk.logs import LoggerProvider
from opentelemetry.sdk.logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor


def configure_otel(app):
    if os.getenv("OTEL_ENABLED", "false").lower() != "true":
        return None

    service_name = os.getenv("OTEL_SERVICE_NAME", "flaskapp")
    endpoint = os.getenv(
        "OTEL_EXPORTER_OTLP_ENDPOINT",
        "http://my-collector-collector.telemetry.svc.cluster.local:4317",
    )

    resource = Resource.create(
        {
            "service.name": service_name,
            "deployment.environment": os.getenv("FLASK_ENV", "lab"),
        }
    )

    # 1. Traces -> OTLP/gRPC -> Collector -> Jaeger
    tracer_provider = TracerProvider(resource=resource)
    tracer_provider.add_span_processor(
        BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint, insecure=True))
    )
    trace.set_tracer_provider(tracer_provider)

    # 2. Metrics -> OTLP/gRPC -> Collector -> Prometheus
    metric_reader = PeriodicExportingMetricReader(
        OTLPMetricExporter(endpoint=endpoint, insecure=True),
        export_interval_millis=15000,
    )
    meter_provider = MeterProvider(resource=resource, metric_readers=[metric_reader])
    metrics.set_meter_provider(meter_provider)

    # 3. Logs -> OTLP/gRPC -> Collector -> Loki
    logger_provider = LoggerProvider(resource=resource)
    logger_provider.add_log_record_processor(
        BatchLogRecordProcessor(OTLPLogExporter(endpoint=endpoint, insecure=True))
    )
    set_logger_provider(logger_provider)
    otel_handler = LoggingHandler(level=logging.INFO, logger_provider=logger_provider)
    app.logger.addHandler(otel_handler)
    app.logger.setLevel(logging.INFO)

    # Auto-instrument Flask HTTP requests and PyMySQL database calls
    FlaskInstrumentor().instrument_app(app)
    PyMySQLInstrumentor().instrument()

    meter = metrics.get_meter("BucketListMeter")
    return meter.create_counter(
        "wishes_added_total",
        description="Total bucket list wishes added by users",
    )