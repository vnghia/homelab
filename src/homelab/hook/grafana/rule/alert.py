from typing import Any

import orjson
import pulumiverse_grafana as grafana
from homelab_docker.extract import ExtractorArgs
from homelab_docker.extract.global_ import GlobalExtractor
from pulumi import Output, ResourceOptions

from . import schema


def to_expression(
    model: schema.AlertRuleExpression,
) -> grafana.alerting.v1beta1.AlertRuleSpecExpressionsArgs:
    return grafana.alerting.v1beta1.AlertRuleSpecExpressionsArgs(
        model=orjson.dumps(model.model).decode(),
        datasource_uid=model.datasource_uid.root if model.datasource_uid else None,
        query_type=model.query_type,
        relative_time_range=grafana.alerting.v1beta1.AlertRuleSpecExpressionsRelativeTimeRangeArgs(
            from_=model.relative_time_range.from_.root,
            to=model.relative_time_range.to.root,
        )
        if model.relative_time_range
        else None,
        source=model.source,
    )


def to_args(
    spec: str,
) -> grafana.alerting.v1beta1.AlertRuleSpecArgs:
    model = schema.AlertRuleSpec.model_validate_json(spec)
    return grafana.alerting.v1beta1.AlertRuleSpecArgs(
        annotations={k: v.root for k, v in model.annotations.items()}
        if model.annotations
        else None,
        exec_err_state=model.exec_err_state,
        expressions={k: to_expression(v) for k, v in model.expressions.root.items()},
        for_=model.for_,
        keep_firing_for=model.keep_firing_for,
        labels={k: v.root for k, v in model.labels.items()} if model.labels else None,
        missing_series_evals_to_resolve=model.missing_series_evals_to_resolve,
        no_data_state=model.no_data_state,
        notification_settings=grafana.alerting.v1beta1.AlertRuleSpecNotificationSettingsArgs(
            simplified_routing=grafana.alerting.v1beta1.AlertRuleSpecNotificationSettingsSimplifiedRoutingArgs(
                active_timings=[
                    i.root for i in model.notification_settings.active_time_intervals
                ]
                if model.notification_settings.active_time_intervals
                else None,
                contact_point=model.notification_settings.receiver,
                group_bies=model.notification_settings.group_by,
                group_interval=model.notification_settings.group_interval.root
                if model.notification_settings.group_interval
                else None,
                group_wait=model.notification_settings.group_wait.root
                if model.notification_settings.group_wait
                else None,
                mute_timings=[
                    i.root for i in model.notification_settings.mute_time_intervals
                ]
                if model.notification_settings.mute_time_intervals
                else None,
                repeat_interval=model.notification_settings.repeat_interval.root
                if model.notification_settings.repeat_interval
                else None,
            ),
        )
        if model.notification_settings
        else None,
        panel_ref=grafana.alerting.v1beta1.AlertRuleSpecPanelRefArgs(
            dashboard_uid=model.panel_ref.dashboard_uid,
            panel_id=model.panel_ref.panel_id,
        )
        if model.panel_ref
        else None,
        paused=model.paused,
        title=model.title,
        trigger=grafana.alerting.v1beta1.AlertRuleSpecTriggerArgs(
            interval=model.trigger.interval.root
        ),
    )


def provision_alert_rule(
    uid: str,
    folder_uid: Output[str] | None,
    config: dict[str, Any],
    opts: ResourceOptions,
    extractor_args: ExtractorArgs,
) -> None:
    grafana.alerting.v1beta1.AlertRule(
        uid,
        opts=opts,
        metadata=grafana.alerting.v1beta1.AlertRuleMetadataArgs(
            uid=uid, folder_uid=folder_uid
        ),
        spec=(
            Output.json_dumps(
                GlobalExtractor.extract_recursively(config["spec"], extractor_args)
            ).apply(to_args)
        ),
    )
