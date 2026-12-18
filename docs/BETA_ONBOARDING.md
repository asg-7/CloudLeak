# CloudLeak — External Beta Onboarding Guide (`BETA_ONBOARDING.md`)

Thank you for participating in the CloudLeak read-only AWS beta.

## 1. Setup Steps
1. Create a CloudLeak workspace or open the onboarding wizard (`/onboarding`).
2. In your AWS IAM Console, create a cross-account IAM Role with the three read-only policies (`inventory.json`, `billing.json`, `metrics.json`) and attach the Workspace External ID in the trust relationship.
3. Paste your Role ARN and 12-digit AWS Account ID into CloudLeak and run **Verify read-only permissions**.
4. Trigger an initial sync and review findings in `/findings`.

## 2. What to Expect
- CloudLeak is **strictly read-only** and never modifies, stops, or deletes AWS resources.
- Findings are **review candidates** with explicit observation windows and caveats—never guaranteed savings claims.
- Missing metrics or incomplete billing periods are flagged explicitly.

## 3. Reporting Feedback
- When dismissing a finding, please choose the exact reason (`intentional_standby`, `compliance`, `scheduled_workload`, `inaccurate_cost`, `false_positive`, `other`) and add a short note.
- Record any onboarding friction or missing-permission confusion in your beta feedback issue.
