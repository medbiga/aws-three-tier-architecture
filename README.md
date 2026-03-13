# AWS Three-Tier Architecture — Hands-On Walkthrough

A production-style three-tier web application deployed on AWS from scratch. Built as a portfolio project to demonstrate VPC design, high availability, security group layering, Auto Scaling, and RDS Multi-AZ.

## Architecture Overview

```
                        Internet
                           |
                    [Internet Gateway]
                           |
                 [Application Load Balancer]
                    Public Subnets (2 AZs)
                      /           \
               [EC2 Flask]    [EC2 Flask]
              Private App Subnets (2 AZs)
               Auto Scaling Group (2-4)
                      \           /
                   [RDS MySQL Primary]----[RDS Standby]
                   Private DB Subnets (2 AZs)
                        Multi-AZ
```

**What you'll build:**

| Tier | Components | Subnet Type |
|------|-----------|-------------|
| Web | Application Load Balancer | Public |
| App | EC2 instances running Flask + Gunicorn, Auto Scaling Group | Private |
| Data | RDS MySQL Multi-AZ | Private |

**Key AWS services:** VPC, EC2, ALB, ASG, RDS, NAT Gateway, IAM

---

## Prerequisites

- AWS account (Free Tier eligible components noted where applicable)
- AWS CLI installed and configured (`aws configure`)
- Basic familiarity with the AWS Console
- SSH key pair (we'll create one in Step 1)

**Estimated cost:** ~$2-5/day if you leave it running. Tear it down when done (cleanup instructions at the bottom).

**Estimated time:** 2-3 hours for the full build.

---

## Step 1: Create a Key Pair

You need this to SSH into your EC2 instances for debugging.

**Console:**
1. Go to **EC2 → Key Pairs → Create key pair**
2. Name: `three-tier-key`
3. Type: RSA
4. Format: `.pem`
5. Click **Create key pair** — the file downloads automatically

**CLI alternative:**
```bash
aws ec2 create-key-pair \
  --key-name three-tier-key \
  --query 'KeyMaterial' \
  --output text > three-tier-key.pem

chmod 400 three-tier-key.pem
```

> **Why this matters:** Without a key pair, you can't SSH into your EC2 instances. You'll need this for troubleshooting and deploying the app code.

---

## Step 2: Create the VPC

The VPC is the network foundation. Think of it as your own private data center inside AWS.

**Console:**
1. Go to **VPC → Your VPCs → Create VPC**
2. Select **VPC only** (not "VPC and more" — we're doing it manually to learn)
3. Name: `three-tier-vpc`
4. IPv4 CIDR: `10.0.0.0/16` (65,536 IP addresses)
5. Click **Create VPC**

**CLI alternative:**
```bash
aws ec2 create-vpc \
  --cidr-block 10.0.0.0/16 \
  --tag-specifications 'ResourceType=vpc,Tags=[{Key=Name,Value=three-tier-vpc}]'
```

**After creation, enable DNS hostnames:**
1. Select the VPC → **Actions → Edit VPC settings**
2. Check **Enable DNS hostnames**
3. Save

> **Why /16?** It gives you 65,536 addresses. Way more than you need, but it's standard practice. Each subnet will carve out a /24 (256 addresses) from this block.

---

## Step 3: Create Subnets (6 Total)

You need 6 subnets across 2 Availability Zones. This is what gives you high availability.

| Subnet Name | CIDR | AZ | Type | Purpose |
|------------|------|-----|------|---------|
| `public-subnet-1` | 10.0.1.0/24 | us-east-1a | Public | ALB, NAT Gateway |
| `public-subnet-2` | 10.0.2.0/24 | us-east-1b | Public | ALB |
| `private-app-subnet-1` | 10.0.3.0/24 | us-east-1a | Private | EC2 (App Tier) |
| `private-app-subnet-2` | 10.0.4.0/24 | us-east-1b | Private | EC2 (App Tier) |
| `private-db-subnet-1` | 10.0.5.0/24 | us-east-1a | Private | RDS |
| `private-db-subnet-2` | 10.0.6.0/24 | us-east-1b | Private | RDS |

**Console (repeat for each subnet):**
1. Go to **VPC → Subnets → Create subnet**
2. Select VPC: `three-tier-vpc`
3. Fill in the name, AZ, and CIDR from the table above
4. Click **Create subnet**

**CLI (run all 6):**
```bash
# Public Subnets
aws ec2 create-subnet --vpc-id <VPC_ID> --cidr-block 10.0.1.0/24 \
  --availability-zone us-east-1a \
  --tag-specifications 'ResourceType=subnet,Tags=[{Key=Name,Value=public-subnet-1}]'

aws ec2 create-subnet --vpc-id <VPC_ID> --cidr-block 10.0.2.0/24 \
  --availability-zone us-east-1b \
  --tag-specifications 'ResourceType=subnet,Tags=[{Key=Name,Value=public-subnet-2}]'

# Private App Subnets
aws ec2 create-subnet --vpc-id <VPC_ID> --cidr-block 10.0.3.0/24 \
  --availability-zone us-east-1a \
  --tag-specifications 'ResourceType=subnet,Tags=[{Key=Name,Value=private-app-subnet-1}]'

aws ec2 create-subnet --vpc-id <VPC_ID> --cidr-block 10.0.4.0/24 \
  --availability-zone us-east-1b \
  --tag-specifications 'ResourceType=subnet,Tags=[{Key=Name,Value=private-app-subnet-2}]'

# Private DB Subnets
aws ec2 create-subnet --vpc-id <VPC_ID> --cidr-block 10.0.5.0/24 \
  --availability-zone us-east-1a \
  --tag-specifications 'ResourceType=subnet,Tags=[{Key=Name,Value=private-db-subnet-1}]'

aws ec2 create-subnet --vpc-id <VPC_ID> --cidr-block 10.0.6.0/24 \
  --availability-zone us-east-1b \
  --tag-specifications 'ResourceType=subnet,Tags=[{Key=Name,Value=private-db-subnet-2}]'
```

> **Why 2 AZs?** If one data center (AZ) goes down, the other keeps serving traffic. This is the minimum for production-grade high availability. Interviewers will ask about this.

---

## Step 4: Create and Attach an Internet Gateway

The Internet Gateway (IGW) is the door between your VPC and the public internet.

**Console:**
1. Go to **VPC → Internet Gateways → Create internet gateway**
2. Name: `three-tier-igw`
3. Click **Create**
4. Select it → **Actions → Attach to VPC** → Select `three-tier-vpc`

**CLI:**
```bash
# Create
aws ec2 create-internet-gateway \
  --tag-specifications 'ResourceType=internet-gateway,Tags=[{Key=Name,Value=three-tier-igw}]'

# Attach
aws ec2 attach-internet-gateway \
  --internet-gateway-id <IGW_ID> \
  --vpc-id <VPC_ID>
```

---

## Step 5: Create a NAT Gateway

The NAT Gateway lets your private subnets (app tier) reach the internet for updates and patches, without being directly accessible from the internet. One-way door out, no door in.

**Console:**
1. Go to **VPC → NAT Gateways → Create NAT gateway**
2. Name: `three-tier-nat`
3. Subnet: `public-subnet-1` (must be in a public subnet)
4. Connectivity type: Public
5. Click **Allocate Elastic IP** → then **Create NAT gateway**

**CLI:**
```bash
# Allocate an Elastic IP first
aws ec2 allocate-address --domain vpc

# Create NAT Gateway
aws ec2 create-nat-gateway \
  --subnet-id <PUBLIC_SUBNET_1_ID> \
  --allocation-id <EIP_ALLOCATION_ID> \
  --tag-specifications 'ResourceType=natgateway,Tags=[{Key=Name,Value=three-tier-nat}]'
```

> **Cost note:** NAT Gateways cost ~$0.045/hour (~$32/month). For a portfolio project, you can skip this and use a bastion host instead. But for interview purposes, know that production architectures use NAT Gateways.

---

## Step 6: Configure Route Tables

Route tables tell traffic where to go. You need two: one for public subnets (routes to IGW) and one for private subnets (routes to NAT Gateway).

### Public Route Table

**Console:**
1. Go to **VPC → Route Tables → Create route table**
2. Name: `public-rt`
3. VPC: `three-tier-vpc`
4. Click **Create**
5. Select it → **Routes tab → Edit routes → Add route:**
   - Destination: `0.0.0.0/0`
   - Target: Internet Gateway → `three-tier-igw`
6. **Subnet associations tab → Edit → Associate** both public subnets

### Private Route Table

1. Create another route table: `private-rt`
2. Add route:
   - Destination: `0.0.0.0/0`
   - Target: NAT Gateway → `three-tier-nat`
3. Associate all 4 private subnets (app + db)

**CLI:**
```bash
# Create public route table
aws ec2 create-route-table --vpc-id <VPC_ID> \
  --tag-specifications 'ResourceType=route-table,Tags=[{Key=Name,Value=public-rt}]'

# Add internet route
aws ec2 create-route --route-table-id <PUBLIC_RT_ID> \
  --destination-cidr-block 0.0.0.0/0 \
  --gateway-id <IGW_ID>

# Associate public subnets
aws ec2 associate-route-table --route-table-id <PUBLIC_RT_ID> --subnet-id <PUBLIC_SUBNET_1_ID>
aws ec2 associate-route-table --route-table-id <PUBLIC_RT_ID> --subnet-id <PUBLIC_SUBNET_2_ID>

# Create private route table
aws ec2 create-route-table --vpc-id <VPC_ID> \
  --tag-specifications 'ResourceType=route-table,Tags=[{Key=Name,Value=private-rt}]'

# Add NAT route
aws ec2 create-route --route-table-id <PRIVATE_RT_ID> \
  --destination-cidr-block 0.0.0.0/0 \
  --nat-gateway-id <NAT_GW_ID>

# Associate private subnets
aws ec2 associate-route-table --route-table-id <PRIVATE_RT_ID> --subnet-id <PRIVATE_APP_SUBNET_1_ID>
aws ec2 associate-route-table --route-table-id <PRIVATE_RT_ID> --subnet-id <PRIVATE_APP_SUBNET_2_ID>
aws ec2 associate-route-table --route-table-id <PRIVATE_RT_ID> --subnet-id <PRIVATE_DB_SUBNET_1_ID>
aws ec2 associate-route-table --route-table-id <PRIVATE_RT_ID> --subnet-id <PRIVATE_DB_SUBNET_2_ID>
```

> **Key concept:** A subnet is "public" because its route table has a route to the IGW. A subnet is "private" because it doesn't. The subnet itself doesn't have a "public" setting — it's all about the route table.

---

## Step 7: Create Security Groups

Security groups are your firewall rules. This is where you enforce the three-tier separation. Each tier can only talk to the tier directly next to it.

### ALB Security Group

| Rule | Type | Port | Source |
|------|------|------|--------|
| Inbound | HTTP | 80 | 0.0.0.0/0 (anywhere) |
| Inbound | HTTPS | 443 | 0.0.0.0/0 (anywhere) |

**Console:**
1. Go to **EC2 → Security Groups → Create security group**
2. Name: `alb-sg`
3. Description: `Allow HTTP/HTTPS from internet`
4. VPC: `three-tier-vpc`
5. Add inbound rules per the table above
6. Click **Create**

### App Tier Security Group

| Rule | Type | Port | Source |
|------|------|------|--------|
| Inbound | Custom TCP | 5000 | `alb-sg` (the ALB security group) |
| Inbound | SSH | 22 | Your IP only (for debugging) |

1. Name: `app-sg`
2. Description: `Allow traffic from ALB only`
3. Key: the source for port 5000 is the **ALB security group ID**, not an IP. This is security group chaining.

### Database Security Group

| Rule | Type | Port | Source |
|------|------|------|--------|
| Inbound | MySQL/Aurora | 3306 | `app-sg` (the app security group) |

1. Name: `db-sg`
2. Description: `Allow MySQL from app tier only`
3. Source for 3306: the **App security group ID**

**CLI:**
```bash
# ALB Security Group
aws ec2 create-security-group --group-name alb-sg \
  --description "Allow HTTP/HTTPS from internet" \
  --vpc-id <VPC_ID>

aws ec2 authorize-security-group-ingress --group-id <ALB_SG_ID> \
  --protocol tcp --port 80 --cidr 0.0.0.0/0
aws ec2 authorize-security-group-ingress --group-id <ALB_SG_ID> \
  --protocol tcp --port 443 --cidr 0.0.0.0/0

# App Security Group
aws ec2 create-security-group --group-name app-sg \
  --description "Allow traffic from ALB only" \
  --vpc-id <VPC_ID>

aws ec2 authorize-security-group-ingress --group-id <APP_SG_ID> \
  --protocol tcp --port 5000 --source-group <ALB_SG_ID>
aws ec2 authorize-security-group-ingress --group-id <APP_SG_ID> \
  --protocol tcp --port 22 --cidr <YOUR_IP>/32

# DB Security Group
aws ec2 create-security-group --group-name db-sg \
  --description "Allow MySQL from app tier only" \
  --vpc-id <VPC_ID>

aws ec2 authorize-security-group-ingress --group-id <DB_SG_ID> \
  --protocol tcp --port 3306 --source-group <APP_SG_ID>
```

> **Interview gold:** Security group chaining is the #1 thing interviewers ask about in three-tier architecture. The database NEVER sees the internet. The app tier ONLY accepts traffic from the ALB. Each layer trusts only the layer before it.

---

## Step 8: Launch RDS (Data Tier)

### Create a DB Subnet Group first

RDS needs to know which subnets it can use.

**Console:**
1. Go to **RDS → Subnet groups → Create DB subnet group**
2. Name: `three-tier-db-subnet-group`
3. VPC: `three-tier-vpc`
4. Add subnets: `private-db-subnet-1` and `private-db-subnet-2`

### Launch the RDS Instance

1. Go to **RDS → Create database**
2. Method: Standard create
3. Engine: **MySQL** (Community)
4. Version: MySQL 8.0.x
5. Template: **Free tier** (for learning) or **Production** (for Multi-AZ)
6. Settings:
   - DB instance identifier: `three-tier-db`
   - Master username: `admin`
   - Master password: choose something strong, write it down
7. Instance: `db.t3.micro` (Free Tier eligible)
8. Storage: 20 GB gp3, uncheck auto-scaling for now
9. Connectivity:
   - VPC: `three-tier-vpc`
   - Subnet group: `three-tier-db-subnet-group`
   - Public access: **No** (critical — the DB must not be public)
   - Security group: `db-sg`
10. Additional config:
    - Initial database name: `taskdb`
11. Click **Create database**

Wait 5-10 minutes for the RDS instance to become available.

**Note the endpoint** once it's ready. It looks like: `three-tier-db.xxxxxxxxxxxx.us-east-1.rds.amazonaws.com`

> **Multi-AZ:** If you selected Production template, Multi-AZ is enabled automatically. AWS keeps a standby replica in the other AZ. If the primary fails, AWS automatically fails over. You pay double, but it's the standard for production.

---

## Step 9: Create the Application Load Balancer (Web Tier)

### Create a Target Group first

1. Go to **EC2 → Target Groups → Create target group**
2. Target type: Instances
3. Name: `three-tier-tg`
4. Protocol: HTTP, Port: **5000** (our Flask app port)
5. VPC: `three-tier-vpc`
6. Health check path: `/health`
7. Health check settings: leave defaults
8. Click **Next** → don't register targets yet → **Create**

### Create the ALB

1. Go to **EC2 → Load Balancers → Create Load Balancer**
2. Type: **Application Load Balancer**
3. Name: `three-tier-alb`
4. Scheme: **Internet-facing**
5. IP address type: IPv4
6. Network mapping:
   - VPC: `three-tier-vpc`
   - Mappings: Select both AZs, pick the **public subnets**
7. Security group: `alb-sg`
8. Listener: HTTP:80 → Forward to `three-tier-tg`
9. Click **Create**

Note the ALB DNS name once it's active. That's your application URL.

---

## Step 10: Create a Launch Template

The Launch Template defines what each EC2 instance looks like. The Auto Scaling Group uses this template to spin up instances.

**Console:**
1. Go to **EC2 → Launch Templates → Create launch template**
2. Name: `three-tier-app-template`
3. AMI: **Amazon Linux 2023** (search for it)
4. Instance type: `t2.micro` (Free Tier)
5. Key pair: `three-tier-key`
6. Network settings:
   - Don't include in launch template (ASG will handle this)
7. Security group: `app-sg`
8. Advanced details → User data: paste the contents of `scripts/user-data-web.sh`
   - **Before pasting:** replace `YOUR_RDS_ENDPOINT` with your actual RDS endpoint from Step 8
   - Replace `YOUR_DB_PASSWORD` with your actual password

> **User Data** is a script that runs when the instance first boots. It installs dependencies, deploys the app, and starts the service. This is how you automate deployment without SSHing into every instance.

---

## Step 11: Create the Auto Scaling Group

**Console:**
1. Go to **EC2 → Auto Scaling Groups → Create Auto Scaling group**
2. Name: `three-tier-asg`
3. Launch template: `three-tier-app-template`
4. Click **Next**
5. Network:
   - VPC: `three-tier-vpc`
   - Subnets: `private-app-subnet-1` and `private-app-subnet-2`
6. Click **Next**
7. Load balancing:
   - Select **Attach to an existing load balancer**
   - Choose from target groups: `three-tier-tg`
   - Health check type: **ELB** (so the ASG respects ALB health checks)
8. Click **Next**
9. Group size:
   - Desired: **2**
   - Minimum: **2**
   - Maximum: **4**
10. Scaling policy: **Target tracking**
    - Metric: Average CPU utilization
    - Target value: **70%**
11. Click through to **Create**

The ASG will now launch 2 EC2 instances in your private app subnets.

> **What just happened:** The ASG launched 2 EC2 instances using your Launch Template. Each instance ran the User Data script, installed Flask, and started serving on port 5000. The ALB is health-checking `/health` on each instance. Once healthy, the ALB starts routing traffic.

---

## Step 12: Deploy the Application Code

Since your EC2 instances are in private subnets, you can't SSH directly. You have two options:

### Option A: Bake into User Data (simplest)

The `user-data-web.sh` script can clone your GitHub repo directly. Update the script to:

```bash
cd /opt/taskmanager
git clone https://github.com/YOUR_USERNAME/aws-three-tier-architecture.git .
cd app
pip3 install -r requirements.txt
```

Then update the Launch Template with the new User Data and do an instance refresh on the ASG.

### Option B: Use SSM Session Manager (no SSH needed)

1. Attach an IAM role with `AmazonSSMManagedInstanceCore` policy to the Launch Template
2. Go to **Systems Manager → Session Manager → Start session**
3. Select your instance
4. Run commands to deploy:

```bash
cd /opt/taskmanager
# Copy your app files here
python3 app.py  # or use the systemd service
```

### Initialize the Database

From an instance with access to the DB (any app tier EC2):

```bash
mysql -h <RDS_ENDPOINT> -u admin -p < /opt/taskmanager/scripts/init-db.sql
```

Or install mysql client and run manually:

```bash
sudo yum install -y mysql
mysql -h three-tier-db.xxxxxxxxxxxx.us-east-1.rds.amazonaws.com -u admin -p
# Enter password when prompted
# Then run the SQL commands from scripts/init-db.sql
```

---

## Step 13: Test the Application

1. Go to **EC2 → Load Balancers** → copy the ALB DNS name
2. Open it in your browser: `http://three-tier-alb-XXXXXXX.us-east-1.elb.amazonaws.com`
3. You should see the Task Manager UI
4. Test the full flow:
   - Create a task
   - Start a task (changes status)
   - Complete a task
   - Delete a task

### Verify High Availability

1. Go to **EC2 → Instances** → terminate one of the app instances
2. Watch the ASG launch a replacement within minutes
3. The ALB automatically routes traffic to the healthy instance during recovery
4. Once the new instance is healthy, traffic is balanced again

### Verify Security

- Try accessing the RDS endpoint directly from your local machine — it should fail (not public, wrong security group)
- Try accessing port 5000 directly on the EC2 private IP — you can't reach it from the internet
- The ONLY way in is through the ALB on port 80

---

## Step 14: Cleanup (IMPORTANT — avoid charges)

Delete resources in reverse order to avoid dependency errors:

```bash
# 1. Delete Auto Scaling Group (terminates EC2 instances)
aws autoscaling delete-auto-scaling-group \
  --auto-scaling-group-name three-tier-asg --force-delete

# 2. Delete Launch Template
aws ec2 delete-launch-template --launch-template-name three-tier-app-template

# 3. Delete Load Balancer
aws elbv2 delete-load-balancer --load-balancer-arn <ALB_ARN>

# 4. Delete Target Group
aws elbv2 delete-target-group --target-group-arn <TG_ARN>

# 5. Delete RDS (skip final snapshot for a demo)
aws rds delete-db-instance \
  --db-instance-identifier three-tier-db --skip-final-snapshot

# 6. Delete NAT Gateway
aws ec2 delete-nat-gateway --nat-gateway-id <NAT_GW_ID>

# 7. Wait 5 min for NAT to delete, then release Elastic IP
aws ec2 release-address --allocation-id <EIP_ID>

# 8. Delete subnets (all 6)
# 9. Delete route tables (public-rt and private-rt)
# 10. Detach and delete Internet Gateway
aws ec2 detach-internet-gateway --internet-gateway-id <IGW_ID> --vpc-id <VPC_ID>
aws ec2 delete-internet-gateway --internet-gateway-id <IGW_ID>

# 11. Delete security groups (db-sg, app-sg, alb-sg)
# 12. Delete VPC
aws ec2 delete-vpc --vpc-id <VPC_ID>
```

Or in the Console: delete each resource manually in the order above.

---

## Architecture Decisions — Interview Talking Points

| Decision | Why |
|----------|-----|
| **2 AZs minimum** | Single AZ = single point of failure. Multi-AZ is the baseline for production. |
| **Private subnets for app and DB** | Defense in depth. Only the ALB is internet-facing. |
| **Security group chaining** | DB only accepts traffic from app SG. App only accepts from ALB SG. No hardcoded IPs. |
| **NAT Gateway in public subnet** | Private instances need outbound internet (updates, patches) without being reachable from the internet. |
| **ALB over NLB** | Application-level routing (HTTP/HTTPS), path-based routing support, built-in health checks at the application layer. |
| **ASG with target tracking** | Auto-heals (replaces unhealthy instances) and auto-scales (handles traffic spikes). |
| **RDS Multi-AZ** | Automatic failover. RDS handles replication, monitoring, and failover — you don't manage it. |
| **Separate DB subnet group** | Isolates the data tier. DB has no route to the internet even via NAT. Only talks to app tier. |

---

## Project Structure

```
aws-three-tier-architecture/
├── README.md                    # This walkthrough
├── .gitignore
├── app/
│   ├── app.py                   # Flask application
│   ├── requirements.txt         # Python dependencies
│   └── templates/
│       └── index.html           # Frontend UI
├── scripts/
│   ├── user-data-web.sh         # EC2 bootstrap script
│   └── init-db.sql              # Database initialization
└── diagrams/
    └── architecture.mermaid     # Architecture diagram (Mermaid)
```

---

## What This Project Demonstrates

- **VPC Design:** Custom VPC with public/private subnet architecture across multiple AZs
- **Network Security:** Security group chaining, NAT Gateway, route table configuration
- **High Availability:** Multi-AZ deployment for both app and data tiers
- **Auto Scaling:** Dynamic capacity management with health-check integration
- **Load Balancing:** Application Load Balancer with target group health checks
- **Database Management:** RDS MySQL with Multi-AZ failover
- **Application Deployment:** User Data automation, Gunicorn WSGI server

---

## Next Steps (Enhancements)

If you want to take this further:

- Add **HTTPS** with ACM certificate + Route 53 domain
- Add **CloudFront** CDN in front of the ALB
- Add **WAF** rules on the ALB for basic protection
- Implement **CI/CD** with CodePipeline + CodeDeploy
- Add **CloudWatch** alarms and dashboards for monitoring
- Convert to **Terraform** for Infrastructure as Code
- Add **S3** for static asset storage
