# Cost Estimate

Approximate costs if you leave this running in us-east-1.

| Resource | Spec | Cost/Hour | Cost/Day | Free Tier? |
|----------|------|-----------|----------|------------|
| EC2 (x2) | t2.micro | $0.0116 each | $0.56 | Yes (750 hrs/mo for 1 instance) |
| RDS | db.t3.micro | $0.017 | $0.41 | Yes (750 hrs/mo) |
| RDS Multi-AZ | db.t3.micro | $0.034 | $0.82 | No |
| ALB | - | $0.0225 | $0.54 | No |
| NAT Gateway | - | $0.045 | $1.08 | No |
| Elastic IP | (if unattached) | $0.005 | $0.12 | No |

**Total with Free Tier (single AZ RDS):** ~$1.70/day
**Total without Free Tier (Multi-AZ):** ~$3.00/day

**Recommendation:** Build it, test it, screenshot everything, then tear it down within the same day. Total cost: under $5.
