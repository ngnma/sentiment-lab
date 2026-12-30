locals {
  api_id    = aws_apigatewayv2_api.http_api.id
  namespace = "Sentiment/Hybrid"
  panels = [
    { title = "API requests per minute", metrics = [["AWS/ApiGateway", "Count", "ApiId", local.api_id, { stat = "SampleCount" }]] },
    { title = "API latency (ms)", metrics = [for stat in ["p50", "p95"] : ["AWS/ApiGateway", "Latency", "ApiId", local.api_id, { stat = stat, label = stat }]] },
    { title = "API errors (%)", metrics = [
      ["AWS/ApiGateway", "Count", "ApiId", local.api_id, { id = "requests", stat = "SampleCount", visible = false }],
      ["AWS/ApiGateway", "5xx", "ApiId", local.api_id, { id = "server", stat = "Sum", visible = false }],
      ["AWS/ApiGateway", "4xx", "ApiId", local.api_id, { id = "client", stat = "Sum", visible = false }],
      [{ expression = "100*server/requests", label = "5xx" }],
      [{ expression = "100*client/requests", label = "4xx" }]
    ] },
    { title = "Predictions routed to Lite (%)", metrics = [[local.namespace, "RoutedPercent"]] },
    { title = "Fallback among routed predictions (%)", metrics = [[local.namespace, "FallbackPercent"]] },
    { title = "Estimated Bedrock USD per 1,000 predictions", metrics = [[local.namespace, "UsdPerThousand"]] }
  ]
}

resource "aws_cloudwatch_dashboard" "hybrid" {
  dashboard_name = "sentiment-hybrid"
  dashboard_body = jsonencode({
    widgets = [for i, panel in local.panels : {
      type = "metric", x = i % 2 * 12, y = floor(i / 2) * 6, width = 12, height = 6
      properties = {
        region = "eu-west-2", period = 60, stat = "Average"
        title  = panel.title, metrics = panel.metrics, view = "timeSeries"
      }
    }]
  })
}

# Require enough observations before alerting on a percentage.
resource "aws_cloudwatch_metric_alarm" "rates" {
  for_each = {
    server   = { threshold = 5, minimum = 20 }
    fallback = { threshold = 15, minimum = 10 }
  }
  alarm_name          = "sentiment-hybrid-${each.key}-rate"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 1
  threshold           = each.value.threshold
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]

  metric_query {
    id          = "rate"
    return_data = true
    expression  = "IF(volume>=${each.value.minimum},${each.key == "server" ? "100*errors/volume" : "errors"},0)"
  }

  dynamic "metric_query" {
    for_each = { volume = "Count", errors = "5xx" }
    content {
      id          = metric_query.key
      return_data = false
      metric {
        namespace   = each.key == "server" ? "AWS/ApiGateway" : local.namespace
        metric_name = each.key == "server" ? metric_query.value : "FallbackPercent"
        dimensions  = each.key == "server" ? { ApiId = local.api_id } : {}
        stat        = metric_query.key == "volume" ? "SampleCount" : (each.key == "server" ? "Sum" : "Average")
        period      = 300
      }
    }
  }
}

# Retain the existing Lambda alarm for failures at low traffic.
resource "aws_cloudwatch_metric_alarm" "lambda_errors" {
  alarm_name          = "sentiment-classic-error-rate"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 1
  metric_name         = "Errors"
  namespace           = "AWS/Lambda"
  period              = 300
  statistic           = "Sum"
  threshold           = 1
  alarm_description   = "Two or more Lambda errors in five minutes"
  treat_missing_data  = "notBreaching"
  dimensions          = { FunctionName = aws_lambda_function.classic_ml.function_name }
  alarm_actions       = [aws_sns_topic.alerts.arn]
}
