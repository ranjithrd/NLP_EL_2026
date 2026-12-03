"""Script to assemble the 30-incident pilot dataset representing all edge cases
from Section 5.4 and run it through the data filtering pipeline.
"""

import json
from pathlib import Path
from src.data.pipeline import process_dataset
from src.paths import DATA_DIR

PILOT_RAW_INCIDENTS = [
    {
        "incident_id": "INC-001",
        "company_id": "cloudflare",
        "title": "Cloudflare Network Degradation - London Datacenter",
        "impact": "minor",
        "created_at": "2026-03-01T10:00:00Z",
        "resolved_at": "2026-03-01T11:15:00Z",
        "updates": [
            {"update_id": "u1", "status": "investigating", "created_at": "2026-03-01T10:00:00Z", "body": "We are investigating degraded performance in the London facility."},
            {"update_id": "u2", "status": "identified", "created_at": "2026-03-01T10:30:00Z", "body": "Identified - The issue has been identified and a fix is being implemented."},
            {"update_id": "u3", "status": "resolved", "created_at": "2026-03-01T11:15:00Z", "body": "This incident has been resolved. Service is operating normally."}
        ]
    },
    {
        "incident_id": "INC-002",
        "company_id": "cloudflare",
        "title": "Cloudflare Network Degradation - Manchester Datacenter",
        "impact": "minor",
        "created_at": "2026-03-01T10:05:00Z",
        "resolved_at": "2026-03-01T11:15:00Z",
        "updates": [
            {"update_id": "u1", "status": "investigating", "created_at": "2026-03-01T10:05:00Z", "body": "We are investigating degraded performance in the Manchester facility."},
            {"update_id": "u2", "status": "identified", "created_at": "2026-03-01T10:30:00Z", "body": "Identified - The issue has been identified and a fix is being implemented."},
            {"update_id": "u3", "status": "resolved", "created_at": "2026-03-01T11:15:00Z", "body": "This incident has been resolved. Service is operating normally."}
        ]
    },
    {
        "incident_id": "INC-003",
        "company_id": "github",
        "title": "Planned Network Maintenance for GitHub Packages",
        "impact": "maintenance",
        "created_at": "2026-03-02T02:00:00Z",
        "resolved_at": "2026-03-02T04:00:00Z",
        "updates": [
            {"update_id": "u1", "status": "in_progress", "created_at": "2026-03-02T02:00:00Z", "body": "Scheduled maintenance is currently in progress. During this maintenance window, Packages will be read-only."},
            {"update_id": "u2", "status": "completed", "created_at": "2026-03-02T04:00:00Z", "body": "The scheduled network maintenance has been completed successfully."}
        ]
    },
    {
        "incident_id": "INC-004",
        "company_id": "github",
        "title": "Degraded Performance with GitHub Actions",
        "impact": "major",
        "created_at": "2026-03-03T14:00:00Z",
        "resolved_at": "2026-03-03T16:30:00Z",
        "updates": [
            {"update_id": "u1", "status": "investigating", "created_at": "2026-03-03T14:00:00Z", "body": "We are investigating delays in GitHub Actions job queues."},
            {"update_id": "u2", "status": "identified", "created_at": "2026-03-03T15:10:00Z", "body": "Actions job queuing is degraded due to an upstream service interruption in Microsoft Azure US-East region."},
            {"update_id": "u3", "status": "resolved", "created_at": "2026-03-03T16:30:00Z", "body": "Azure services have recovered and all queued Actions jobs have completed."}
        ]
    },
    {
        "incident_id": "INC-005",
        "company_id": "digitalocean",
        "title": "Connectivity issues in NYC3",
        "impact": "major",
        "created_at": "2026-03-04T08:00:00Z",
        "resolved_at": "2026-03-04T09:45:00Z",
        "updates": [
            {"update_id": "u1", "status": "investigating", "created_at": "2026-03-04T08:00:00Z", "body": "Our engineers are investigating packet loss affecting Droplets in NYC3."},
            {"update_id": "u2", "status": "monitoring", "created_at": "2026-03-04T09:15:00Z", "body": "We rolled back a routing configuration change and network latency has stabilized."},
            {"update_id": "u3", "status": "resolved", "created_at": "2026-03-04T09:45:00Z", "body": "All network links are healthy and the issue is resolved."}
        ]
    },
    {
        "incident_id": "INC-006",
        "company_id": "anthropic",
        "title": "Elevated Error Rates on Claude API",
        "impact": "critical",
        "created_at": "2026-03-05T18:00:00Z",
        "resolved_at": "2026-03-05T20:10:00Z",
        "updates": [
            {"update_id": "u1", "status": "investigating", "created_at": "2026-03-05T18:00:00Z", "body": "We are experiencing elevated 500 errors across Claude API endpoints."},
            {"update_id": "u2", "status": "identified", "created_at": "2026-03-05T18:45:00Z", "body": "The root cause has been identified and our team is deploying a mitigation."},
            {"update_id": "u3", "status": "resolved", "created_at": "2026-03-05T20:10:00Z", "body": "The mitigation is complete and API error rates have returned to baseline."}
        ]
    },
    {
        "incident_id": "INC-007",
        "company_id": "stripe",
        "title": "Elevated API Latency on Checkout",
        "impact": "major",
        "created_at": "2026-03-06T12:00:00Z",
        "resolved_at": "2026-03-06T13:40:00Z",
        "updates": [
            {"update_id": "u1", "status": "investigating", "created_at": "2026-03-06T12:00:00Z", "body": "We are observing increased response times for Checkout session creation."},
            {"update_id": "u2", "status": "identified", "created_at": "2026-03-06T12:40:00Z", "body": "A sudden latency spike from an upstream card network partner caused connection pool exhaustion in our checkout service."},
            {"update_id": "u3", "status": "resolved", "created_at": "2026-03-06T13:40:00Z", "body": "Upstream partner latency resolved and connection pools have drained."}
        ]
    },
    {
        "incident_id": "INC-008",
        "company_id": "slack",
        "title": "Issues sending messages and loading channels",
        "impact": "critical",
        "created_at": "2026-03-07T15:20:00Z",
        "resolved_at": "2026-03-07T17:00:00Z",
        "updates": [
            {"update_id": "u1", "status": "investigating", "created_at": "2026-03-07T15:20:00Z", "body": "Customers may be experiencing difficulties sending messages in Slack."},
            {"update_id": "u2", "status": "identified", "created_at": "2026-03-07T16:05:00Z", "body": "We believe the connection errors are related to an automated database index failover that stalled under heavy traffic."},
            {"update_id": "u3", "status": "resolved", "created_at": "2026-03-07T17:00:00Z", "body": "Database nodes have re-synchronized and messaging is fully operational."}
        ]
    },
    {
        "incident_id": "INC-009",
        "company_id": "openai",
        "title": "API Outage due to Expired TLS Certificate",
        "impact": "critical",
        "created_at": "2026-03-08T09:00:00Z",
        "resolved_at": "2026-03-08T09:45:00Z",
        "updates": [
            {"update_id": "u1", "status": "resolved", "created_at": "2026-03-08T09:45:00Z", "body": "API requests failed between 09:00 UTC and 09:40 UTC due to an expired TLS certificate on the main API ingress gateway. A renewed certificate was installed."}
        ]
    },
    {
        "incident_id": "INC-010",
        "company_id": "circleci",
        "title": "Build Runner Delays across Linux Workflows",
        "impact": "major",
        "created_at": "2026-03-09T11:00:00Z",
        "resolved_at": "2026-03-09T13:15:00Z",
        "updates": [
            {"update_id": "u1", "status": "investigating", "created_at": "2026-03-09T11:00:00Z", "body": "We are investigating an issue preventing new compute containers from provisioning."},
            {"update_id": "u2", "status": "identified", "created_at": "2026-03-09T11:50:00Z", "body": "Container provisioning failures were caused by an EC2 API throttling error on our underlying AWS host infrastructure."},
            {"update_id": "u3", "status": "resolved", "created_at": "2026-03-09T13:15:00Z", "body": "AWS quota limits were raised and build backlogs have cleared."}
        ]
    },
    {
        "incident_id": "INC-011",
        "company_id": "datadog",
        "title": "Metrics ingestion delays",
        "impact": "minor",
        "created_at": "2026-03-10T14:10:00Z",
        "resolved_at": "2026-03-10T15:00:00Z",
        "updates": [
            {"update_id": "u1", "status": "investigating", "created_at": "2026-03-10T14:10:00Z", "body": "We are investigating delayed graph updates for metrics in US1."},
            {"update_id": "u2", "status": "monitoring", "created_at": "2026-03-10T14:35:00Z", "body": "This event was not caused by a security breach or malicious intrusion. We have verified our systems are secure."},
            {"update_id": "u3", "status": "resolved", "created_at": "2026-03-10T15:00:00Z", "body": "Metric pipelines have caught up. Full postmortem will be shared on our engineering blog."}
        ]
    },
    {
        "incident_id": "INC-012",
        "company_id": "atlassian",
        "title": "Jira Service Management Portal Inaccessible",
        "impact": "major",
        "created_at": "2026-03-11T16:00:00Z",
        "resolved_at": "2026-03-11T18:20:00Z",
        "updates": [
            {"update_id": "u1", "status": "investigating", "created_at": "2026-03-11T16:00:00Z", "body": "Users are encountering HTTP 503 errors when accessing customer portals."},
            {"update_id": "u2", "status": "identified", "created_at": "2026-03-11T16:45:00Z", "body": "A configuration change was made to the edge routing table without required parameter validation."},
            {"update_id": "u3", "status": "resolved", "created_at": "2026-03-11T18:20:00Z", "body": "The bad configuration was reverted and traffic has normalized."}
        ]
    },
    {
        "incident_id": "INC-013",
        "company_id": "twilio",
        "title": "SMS Delivery Failures to UK Numbers",
        "impact": "major",
        "created_at": "2026-03-12T07:30:00Z",
        "resolved_at": "2026-03-12T09:10:00Z",
        "updates": [
            {"update_id": "u1", "status": "investigating", "created_at": "2026-03-12T07:30:00Z", "body": "We are monitoring increased message delivery delays for UK mobile carriers."},
            {"update_id": "u2", "status": "identified", "created_at": "2026-03-12T08:15:00Z", "body": "Delivery failures are due to an unplanned hardware reboot at a major downstream carrier's signaling gateway."},
            {"update_id": "u3", "status": "resolved", "created_at": "2026-03-12T09:10:00Z", "body": "The telecommunications carrier resolved their gateway reboot and delivery receipts are normal."}
        ]
    },
    {
        "incident_id": "INC-014",
        "company_id": "fastly",
        "title": "Global CDN Degradation",
        "impact": "critical",
        "created_at": "2026-03-13T10:00:00Z",
        "resolved_at": "2026-03-13T11:00:00Z",
        "updates": [
            {"update_id": "u1", "status": "investigating", "created_at": "2026-03-13T10:00:00Z", "body": "We are investigating global traffic anomalies and 503 errors across our CDN POPs."},
            {"update_id": "u2", "status": "identified", "created_at": "2026-03-13T10:25:00Z", "body": "The service disruption was triggered by a valid customer configuration change that exposed a dormant software bug in our caching proxy daemon."},
            {"update_id": "u3", "status": "resolved", "created_at": "2026-03-13T11:00:00Z", "body": "A configuration patch was deployed globally to deactivate the buggy codepath."}
        ]
    },
    {
        "incident_id": "INC-015",
        "company_id": "vercel",
        "title": "Build Queue Backlog",
        "impact": "minor",
        "created_at": "2026-03-14T19:00:00Z",
        "resolved_at": "2026-03-14T20:15:00Z",
        "updates": [
            {"update_id": "u1", "status": "investigating", "created_at": "2026-03-14T19:00:00Z", "body": "Build deployments are taking longer than expected to start."},
            {"update_id": "u2", "status": "monitoring", "created_at": "2026-03-14T19:40:00Z", "body": "Queue times were caused by an unexpected surge in deployment traffic."},
            {"update_id": "u3", "status": "resolved", "created_at": "2026-03-14T20:15:00Z", "body": "Additional worker capacity was allocated and build times are back to normal."}
        ]
    },
    {
        "incident_id": "INC-016",
        "company_id": "supabase",
        "title": "Authentication Errors in ap-southeast-1",
        "impact": "major",
        "created_at": "2026-03-15T04:00:00Z",
        "resolved_at": "2026-03-15T05:30:00Z",
        "updates": [
            {"update_id": "u1", "status": "investigating", "created_at": "2026-03-15T04:00:00Z", "body": "We are observing elevated error rates for GoTrue authentication requests in Singapore."},
            {"update_id": "u2", "status": "identified", "created_at": "2026-03-15T04:45:00Z", "body": "Authentication failures resulted from a race condition in the connection pooler introduced in version 0.24.1."},
            {"update_id": "u3", "status": "resolved", "created_at": "2026-03-15T05:30:00Z", "body": "Version 0.24.2 with the concurrency fix has been deployed across all Singapore nodes."}
        ]
    },
    {
        "incident_id": "INC-017",
        "company_id": "gitlab",
        "title": "GitLab.com CI/CD Shared Runners Unavailable",
        "impact": "critical",
        "created_at": "2026-03-16T13:00:00Z",
        "resolved_at": "2026-03-16T15:20:00Z",
        "updates": [
            {"update_id": "u1", "status": "investigating", "created_at": "2026-03-16T13:00:00Z", "body": "Shared runners are failing to pick up new pipeline jobs."},
            {"update_id": "u2", "status": "identified", "created_at": "2026-03-16T14:00:00Z", "body": "Runner manager nodes lost connectivity due to a fiber line cut between two Google Cloud datacenters in us-central1."},
            {"update_id": "u3", "status": "resolved", "created_at": "2026-03-16T15:20:00Z", "body": "Google engineers rerouted redundant fiber links and runner capacity is restored."}
        ]
    },
    {
        "incident_id": "INC-018",
        "company_id": "hashicorp",
        "title": "Terraform Cloud State API Latency",
        "impact": "minor",
        "created_at": "2026-03-17T11:00:00Z",
        "resolved_at": "2026-03-17T12:00:00Z",
        "updates": [
            {"update_id": "u1", "status": "investigating", "created_at": "2026-03-17T11:00:00Z", "body": "We are investigating reports of slow run triggers on Terraform Cloud."},
            {"update_id": "u2", "status": "resolved", "created_at": "2026-03-17T12:00:00Z", "body": "Performance has recovered. The issue was transient and no further degradation is observed."}
        ]
    },
    {
        "incident_id": "INC-019",
        "company_id": "pagerduty",
        "title": "Push Notification Delays on iOS",
        "impact": "major",
        "created_at": "2026-03-18T16:00:00Z",
        "resolved_at": "2026-03-18T17:45:00Z",
        "updates": [
            {"update_id": "u1", "status": "investigating", "created_at": "2026-03-18T16:00:00Z", "body": "We are investigating reports of delayed mobile push notifications for iOS users."},
            {"update_id": "u2", "status": "identified", "created_at": "2026-03-18T16:40:00Z", "body": "Push delays were caused by connection timeouts communicating with Apple's Push Notification Service (APNs)."},
            {"update_id": "u3", "status": "resolved", "created_at": "2026-03-18T17:45:00Z", "body": "Apple APNs connection stability recovered and notification queues have drained."}
        ]
    },
    {
        "incident_id": "INC-020",
        "company_id": "mongodb",
        "title": "Atlas Cluster Provisioning Stalled",
        "impact": "major",
        "created_at": "2026-03-19T08:00:00Z",
        "resolved_at": "2026-03-19T10:10:00Z",
        "updates": [
            {"update_id": "u1", "status": "investigating", "created_at": "2026-03-19T08:00:00Z", "body": "New Atlas cluster creations in Azure regions are experiencing timeouts."},
            {"update_id": "u2", "status": "identified", "created_at": "2026-03-19T09:00:00Z", "body": "A bug in the open-source terraform-provider-azure library caused failed resource registrations when handling tags with special characters."},
            {"update_id": "u3", "status": "resolved", "created_at": "2026-03-19T10:10:00Z", "body": "A hotfix patching the library dependency was applied to our orchestration service."}
        ]
    },
    {
        "incident_id": "INC-021",
        "company_id": "cloudflare",
        "title": "Intermittent Dashboard 502 Bad Gateway",
        "impact": "minor",
        "created_at": "2026-03-20T21:00:00Z",
        "resolved_at": "2026-03-20T22:00:00Z",
        "updates": [
            {"update_id": "u1", "status": "investigating", "created_at": "2026-03-20T21:00:00Z", "body": "We are investigating intermittent errors when accessing the Cloudflare dashboard."},
            {"update_id": "u2", "status": "monitoring", "created_at": "2026-03-20T21:30:00Z", "body": "We have determined that this issue is not related to any upstream ISP or transit provider."},
            {"update_id": "u3", "status": "resolved", "created_at": "2026-03-20T22:00:00Z", "body": "Dashboard operations are normal."}
        ]
    },
    {
        "incident_id": "INC-022",
        "company_id": "github",
        "title": "GitHub Copilot Service Degradation",
        "impact": "major",
        "created_at": "2026-03-21T14:00:00Z",
        "resolved_at": "2026-03-21T15:30:00Z",
        "updates": [
            {"update_id": "u1", "status": "investigating", "created_at": "2026-03-21T14:00:00Z", "body": "Copilot code completions are currently returning errors in IDE plugins."},
            {"update_id": "u2", "status": "identified", "created_at": "2026-03-21T14:35:00Z", "body": "The root cause was an unhandled exception in our token serialization pipeline triggered by an update to model tokenizer weights."},
            {"update_id": "u3", "status": "resolved", "created_at": "2026-03-21T15:30:00Z", "body": "The tokenizer configuration was rolled back and completions are operational."}
        ]
    },
    {
        "incident_id": "INC-023",
        "company_id": "aws",
        "title": "Elevated Error Rates for Amazon S3 Requests in US-EAST-1",
        "impact": "critical",
        "created_at": "2026-03-22T06:00:00Z",
        "resolved_at": "2026-03-22T09:00:00Z",
        "updates": [
            {"update_id": "u1", "status": "investigating", "created_at": "2026-03-22T06:00:00Z", "body": "We are investigating increased error rates for S3 API calls in US-EAST-1."},
            {"update_id": "u2", "status": "identified", "created_at": "2026-03-22T07:15:00Z", "body": "An authorized S3 administrative command was executed with incorrect parameters, inadvertently removing a larger number of subsystem servers than intended."},
            {"update_id": "u3", "status": "resolved", "created_at": "2026-03-22T09:00:00Z", "body": "Subsystem servers were restarted and S3 request processing has fully recovered."}
        ]
    },
    {
        "incident_id": "INC-024",
        "company_id": "googlecloud",
        "title": "Cloud Spanner API Elevated Latency",
        "impact": "minor",
        "created_at": "2026-03-23T11:00:00Z",
        "resolved_at": "2026-03-23T12:15:00Z",
        "updates": [
            {"update_id": "u1", "status": "investigating", "created_at": "2026-03-23T11:00:00Z", "body": "We are experiencing elevated read latencies for Cloud Spanner instances in europe-west3."},
            {"update_id": "u2", "status": "identified", "created_at": "2026-03-23T11:35:00Z", "body": "We believe the latency was caused by a localized electrical utility fault that forced a backup generator switchover at our Frankfurt data facility."},
            {"update_id": "u3", "status": "resolved", "created_at": "2026-03-23T12:15:00Z", "body": "Grid power has stabilized and Spanner read latency is back to normal."}
        ]
    },
    {
        "incident_id": "INC-025",
        "company_id": "stripe",
        "title": "Webhook Delivery Latency",
        "impact": "minor",
        "created_at": "2026-03-24T18:00:00Z",
        "resolved_at": "2026-03-24T19:30:00Z",
        "updates": [
            {"update_id": "u1", "status": "investigating", "created_at": "2026-03-24T18:00:00Z", "body": "We are observing delays in dispatching webhook events to merchant endpoints."},
            {"update_id": "u2", "status": "identified", "created_at": "2026-03-24T18:40:00Z", "body": "Webhook queues were backed up because a customer script entered an infinite loop of creating test charges, triggering rate limits on shared dispatch workers."},
            {"update_id": "u3", "status": "resolved", "created_at": "2026-03-24T19:30:00Z", "body": "The offending account was isolated and backlog queues have cleared."}
        ]
    },
    {
        "incident_id": "INC-026",
        "company_id": "datadog",
        "title": "Synthetics Test Execution Delay",
        "impact": "minor",
        "created_at": "2026-03-25T13:00:00Z",
        "resolved_at": "2026-03-25T14:10:00Z",
        "updates": [
            {"update_id": "u1", "status": "investigating", "created_at": "2026-03-25T13:00:00Z", "body": "Synthetic monitoring tests are executing with delayed schedules in EU region."},
            {"update_id": "u2", "status": "resolved", "created_at": "2026-03-25T14:10:00Z", "body": "Execution queues have normalized. Root cause analysis will be published in a postmortem report next week."}
        ]
    },
    {
        "incident_id": "INC-027",
        "company_id": "digitalocean",
        "title": "App Platform Build Failures",
        "impact": "major",
        "created_at": "2026-03-26T17:00:00Z",
        "resolved_at": "2026-03-26T18:40:00Z",
        "updates": [
            {"update_id": "u1", "status": "investigating", "created_at": "2026-03-26T17:00:00Z", "body": "App Platform deployments are failing during the Docker build stage."},
            {"update_id": "u2", "status": "identified", "created_at": "2026-03-26T17:45:00Z", "body": "We found the issue. It was an expired SSL certificate on our internal container registry."},
            {"update_id": "u3", "status": "resolved", "created_at": "2026-03-26T18:40:00Z", "body": "Certificates were refreshed across all builders."}
        ]
    },
    {
        "incident_id": "INC-028",
        "company_id": "atlassian",
        "title": "Bitbucket Pipelines Processing Outage",
        "impact": "critical",
        "created_at": "2026-03-27T08:00:00Z",
        "resolved_at": "2026-03-27T10:30:00Z",
        "updates": [
            {"update_id": "u1", "status": "investigating", "created_at": "2026-03-27T08:00:00Z", "body": "Pipelines builds are failing to start across all repositories."},
            {"update_id": "u2", "status": "identified", "created_at": "2026-03-27T09:10:00Z", "body": "The outage was caused by an unexpected DDoS attack targeting our public webhook receiver endpoints."},
            {"update_id": "u3", "status": "resolved", "created_at": "2026-03-27T10:30:00Z", "body": "DDoS mitigation rules were engaged and malicious traffic was dropped."}
        ]
    },
    {
        "incident_id": "INC-029",
        "company_id": "slack",
        "title": "Slack Huddles Disconnections",
        "impact": "minor",
        "created_at": "2026-03-28T19:00:00Z",
        "resolved_at": "2026-03-28T20:00:00Z",
        "updates": [
            {"update_id": "u1", "status": "investigating", "created_at": "2026-03-28T19:00:00Z", "body": "Users are reporting dropped audio in Slack Huddles."},
            {"update_id": "u2", "status": "monitoring", "created_at": "2026-03-28T19:35:00Z", "body": "Audio drops were initially suspected to be a carrier routing issue. However, our investigation confirmed it was caused by a memory leak in our WebRTC gateway cluster."},
            {"update_id": "u3", "status": "resolved", "created_at": "2026-03-28T20:00:00Z", "body": "Gateway servers were patched and audio connections are stable."}
        ]
    },
    {
        "incident_id": "INC-030",
        "company_id": "circleci",
        "title": "Scheduled Infrastructure Upgrade",
        "impact": "maintenance",
        "created_at": "2026-03-29T01:00:00Z",
        "resolved_at": "2026-03-29T03:00:00Z",
        "updates": [
            {"update_id": "u1", "status": "in_progress", "created_at": "2026-03-29T01:00:00Z", "body": "We are performing scheduled maintenance on our database infrastructure."},
            {"update_id": "u2", "status": "completed", "created_at": "2026-03-29T03:00:00Z", "body": "The routine maintenance has been completed."}
        ]
    }
]


def main():
    data_dir = DATA_DIR
    data_dir.mkdir(parents=True, exist_ok=True)
    raw_path = data_dir / "pilot_raw_30.json"
    with open(raw_path, "w", encoding="utf-8") as f:
        json.dump(PILOT_RAW_INCIDENTS, f, indent=2)
    print(f"Saved {len(PILOT_RAW_INCIDENTS)} raw pilot incidents to {raw_path}")

    # Process through pipeline
    result = process_dataset(PILOT_RAW_INCIDENTS)
    
    with open(data_dir / "pilot_analysable.json", "w", encoding="utf-8") as f:
        json.dump(result["analysable"], f, indent=2)
    with open(data_dir / "pilot_maintenance.json", "w", encoding="utf-8") as f:
        json.dump(result["maintenance"], f, indent=2)
    with open(data_dir / "pilot_templated.json", "w", encoding="utf-8") as f:
        json.dump(result["templated"], f, indent=2)
    with open(data_dir / "pilot_funnel.json", "w", encoding="utf-8") as f:
        json.dump(result["funnel"], f, indent=2)

    print("Pipeline execution completed:")
    print(json.dumps(result["funnel"], indent=2))


if __name__ == "__main__":
    main()
