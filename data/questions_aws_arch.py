"""50 Principal Solution Architect (20+ Yrs) interview scenarios for AWS Solution Architecture."""

QUESTIONS: list[dict] = [
    {
        "id": "AWS-01",
        "section": "aws_arch",
        "number": 1,
        "title": "Data Perimeter Enforcement Against Confused Deputy & Credential Exfiltration",
        "domain_tag": "Multi-Account & Security Perimeter",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A regulated fintech runs 140 AWS accounts under AWS Organizations managed by Control Tower. "
            "During a red-team exercise, an attacker compromised an EC2 instance role credential in a staging account "
            "and exfiltrated 420 GB of Parquet files from a production S3 bucket by invoking `aws s3 cp` from an external "
            "AWS account using valid temporary STS credentials, and separately tricked a third-party SaaS analytics vendor "
            "into writing logs into an internal bucket via a misconfigured cross-account role. "
            "Compliance mandates a zero-exception data perimeter within 30 days without breaking 18 AWS-managed services "
            "(CloudTrail, Config, GuardDuty, Athena) or introducing a centralized proxy bottleneck for 80 Gbps of S3 traffic."
        ),
        "options": [
            (
                "Route all S3 traffic across all 140 accounts through a centralized Inspection VPC running Squid proxy "
                "behind a Gateway Load Balancer, and enforce IP allowlisting on every S3 bucket policy."
            ),
            (
                "Attach an AWS Organizations Service Control Policy (SCP) denying `s3:*` unless `aws:SourceVpc` matches "
                "an approved corporate VPC ID across every OU including the Security and Management accounts."
            ),
            (
                "Combine an Organizations Resource Control Policy (RCP) on S3/SQS/KMS restricting external principal access "
                "using `aws:PrincipalOrgID` and `aws:PrincipalIsAWSService`, paired with an SCP enforcing "
                "`aws:ResourceOrgID` / `aws:SourceVpce` with `aws:PrincipalIsAWSService` and `aws:ViaAWSService` exceptions."
            ),
            (
                "Enable S3 Block Public Access account-wide, turn on Amazon Macie automated discovery across all buckets, "
                "and require MFA Delete on every bucket in the Production OU."
            ),
        ],
        "correct_index": 2,
        "architect_answer": (
            "Correct option (index 2): A true AWS Data Perimeter protects three axes simultaneously: trusted identities, "
            "trusted resources, and expected networks. Resource Control Policies (RCPs) at the AWS Organizations level "
            "enforce a resource-side boundary across all S3 buckets, KMS keys, and SQS queues so external principals outside "
            "`aws:PrincipalOrgID` (unless `aws:PrincipalIsAWSService` is true or specific vendor `aws:SourceAccount` is "
            "explicitly allowed for confused-deputy defense) cannot access internal resources—even if a developer misconfigures "
            "a bucket policy. Simultaneously, an SCP enforces that corporate identities can only access resources belonging to "
            "`aws:ResourceOrgID` and only from corporate `aws:SourceVpce` / `aws:SourceIp`, with `aws:ViaAWSService` and "
            "`aws:PrincipalIsAWSService` exemptions so CloudTrail, Athena, and Config continue functioning natively at line rate.\n\n"
            "Why other options fail:\n"
            "- Option 0 forces 80 Gbps of S3 traffic through an Inspection VPC proxy, exploding NAT/GWLB costs, creating a "
            "massive latency and availability bottleneck, and failing to stop STS credential exfiltration used from an attacker's own AWS account.\n"
            "- Option 1 breaks AWS services (CloudTrail, Config, GuardDuty) that write to S3 outside your VPC without `aws:ViaAWSService` "
            "and `aws:PrincipalIsAWSService` conditions, and SCPs do not govern resource-based policies against external principals.\n"
            "- Option 3 only prevents public anonymous access and detects sensitive data after the fact; it does nothing against "
            "valid stolen IAM credentials used from another AWS account or cross-account confused-deputy writes."
        ),
        "tradeoffs": (
            "SCP + RCP perimeter policies require careful condition-key testing in dry-run/CloudTrail before enforcement because "
            "legacy third-party integrations, AWS CloudFormation custom resources, and cross-account CI/CD runners must be "
            "explicitly allowlisted via `aws:PrincipalArn` or `aws:SourceAccount`."
        ),
        "followup_probe": (
            "How do you handle a third-party SaaS vendor whose AWS service needs to assume a role or read from one S3 bucket "
            "without opening your entire Organization to confused-deputy attacks from that vendor's other customers?"
        ),
    },
    {
        "id": "AWS-02",
        "section": "aws_arch",
        "number": 2,
        "title": "EKS Pod IPv4 Exhaustion Under Burst Scaling in Hybrid Enterprise VPC",
        "domain_tag": "VPC Design & IPv4 Exhaustion",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "An e-commerce platform runs Amazon EKS across 3 AZs in a `/20` VPC (4,096 IPs) connected via AWS Direct Connect "
            "to an on-premises ERP system that strictly prohibits overlapping RFC 1918 CIDRs across 60 enterprise VPCs. "
            "During peak checkout bursts (45,000 RPS), Karpenter scales from 40 to 260 `c6i.4xlarge` nodes running 50 pods/node "
            "(13,000 pods). Nodes fail to schedule with `FailedCreatePodSandBox: VPC CNI failed to allocate IP`, and the "
            "enterprise IPAM team refuses to allocate another RFC 1918 `/16` block because corporate address space is 94% exhausted."
        ),
        "options": [
            (
                "Enable AWS VPC CNI Prefix Delegation (`ENABLE_PREFIX_DELEGATION=true`) on the existing `/20` subnets "
                "so each ENI requests `/28` blocks instead of single secondary IPs."
            ),
            (
                "Attach a non-routable RFC 6598 CGNAT secondary CIDR (`100.64.0.0/14`) to the VPC, configure VPC CNI "
                "Custom Networking with `ENIConfig` so pods receive CGNAT IPs while nodes stay in RFC 1918, and enable "
                "SNAT (`AWS_VPC_K8S_CNI_EXTERNALSNAT=false`) for pod egress to on-premises ERP."
            ),
            (
                "Migrate all EKS pods to Fargate profiles in the same `/20` subnets because AWS Fargate allocates pods "
                "outside the customer VPC CIDR."
            ),
            (
                "Change Kubernetes `kube-proxy` from `iptables` to `ipvs` mode and lower `WARM_IP_TARGET` to 1 to reclaim "
                "unused ENI addresses."
            ),
        ],
        "correct_index": 1,
        "architect_answer": (
            "Correct option (index 1): A `/20` VPC only has 4,096 total IPs (~4,081 usable), which mathematically cannot hold "
            "13,000 pods + 260 nodes regardless of ENI allocation mechanics. Attaching a secondary RFC 6598 CIDR (`100.64.0.0/14`, "
            "262,144 IPs) provides non-routable pod address space that does not collide with enterprise RFC 1918 IPAM. With VPC CNI "
            "Custom Networking (`AWS_VPC_K8S_CNI_CUSTOM_NETWORK_CFG=true`) and per-AZ `ENIConfig` CRDs, worker node primary ENIs "
            "stay in the routable `/20` subnets while pod ENIs draw from `100.64.0.0/14` subnets. Keeping external SNAT disabled "
            "causes worker nodes to SNAT pod traffic destined for on-premises RFC 1918 ranges to the node's routable RFC 1918 IP.\n\n"
            "Why other options fail:\n"
            "- Option 0 improves ENI density per instance, not total VPC IP capacity; 4,081 IPs still cannot address 13,000 pods, "
            "and `/28` prefix allocation actually worsens fragmentation in small subnets.\n"
            "- Option 2 is factually false: EKS Fargate pods each consume a dedicated ENI and IP directly from the VPC subnet.\n"
            "- Option 3 only trims warm-pool buffer waste (saving ~100-300 IPs) and does nothing when total required IPs exceed 3x the subnet size."
        ),
        "tradeoffs": (
            "With Custom Networking, the primary ENI (`eth0`) is reserved for host-network pods/node traffic, reducing max pods "
            "per instance by one ENI's worth of IPs unless paired with Prefix Delegation on the secondary ENIs. Also, on-premises "
            "firewalls see the node IP rather than individual pod IPs due to SNAT, which requirespod-level mTLS or service-mesh identity for auditing."
        ),
        "followup_probe": (
            "If the organization decides to adopt IPv6 EKS clusters next year while the on-premises ERP remains IPv4-only, "
            "how does NAT64/DNS64 or ALB dual-stack change your VPC and Direct Connect design?"
        ),
    },
    {
        "id": "AWS-03",
        "section": "aws_arch",
        "number": 3,
        "title": "Eliminating $180k/Month NAT Gateway & Cross-AZ Data Transfer Explosion",
        "domain_tag": "FinOps & VPC Networking",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A clickstream analytics platform runs 120 Spark workers on EC2 across 3 AZs in private subnets, ingesting "
            "4.2 PB/month from S3, checkpointing state to DynamoDB, pulling container images from ECR, and streaming "
            "aggregated metrics to CloudWatch and external partner APIs. Monthly AWS billing shows $189,000 for NAT Gateway "
            "Data Processing ($0.045/GB) plus $42,000 in inter-AZ Regional Data Transfer ($0.02/GB round-trip). "
            "The CTO demands cutting networking costs by >80% in two sprints without degrading 99.95% availability."
        ),
        "options": [
            (
                "Deploy free S3 and DynamoDB Gateway VPC Endpoints in every private route table, provision Interface VPC Endpoints "
                "for ECR/CloudWatch Logs (where endpoint cost < NAT processing), pin Spark shuffle/executor groups to single-AZ "
                "ephemeral clusters per job, and ensure zonal NAT Gateways stay local to each AZ's route table."
            ),
            (
                "Delete two of the three NAT Gateways and route all 3 AZs' `0.0.0.0/0` traffic through one centralized NAT Gateway "
                "to eliminate two hourly NAT Gateway charges."
            ),
            (
                "Replace all NAT Gateways with AWS Transit Gateway attached to an Egress VPC, routing S3 and DynamoDB traffic "
                "through the Transit Gateway to a single NAT Gateway."
            ),
            (
                "Move the 120 Spark workers into public subnets with Elastic IPs so S3 and DynamoDB traffic bypasses NAT Gateways "
                "completely at zero AWS data transfer cost."
            ),
        ],
        "correct_index": 0,
        "architect_answer": (
            "Correct option (index 0): S3 and DynamoDB Gateway VPC Endpoints are completely free ($0/hr and $0/GB data processing) "
            "and keep all 4.2 PB/month of S3/DynamoDB traffic on the private AWS backbone, immediately erasing ~$189,000/month in NAT "
            "Gateway data processing charges ($0.045/GB * 4,200,000 GB). Interface Endpoints (PrivateLink) for ECR and CloudWatch "
            "cost $0.01/GB + ~$7.20/AZ/mo—4.5x cheaper than NAT Gateway processing for high-volume private AWS API traffic. For Spark, "
            "shuffling TBs across AZs incurs $0.02/GB ($0.01 out + $0.01 in); running a given Spark cluster within a single AZ (with "
            "multi-AZ failover at job-submission/orchestration level) removes the $42k inter-AZ shuffle bill while keeping zonal NAT "
            "Gateways strictly per-AZ avoids cross-AZ egress for external partner APIs.\n\n"
            "Why other options fail:\n"
            "- Option 1 saves only ~$65/mo in hourly NAT fees while introducing a cross-AZ data transfer penalty ($0.02/GB on 4.2 PB = $84k/mo!) "
            "and creating a single-AZ blast radius.\n"
            "- Option 2 adds Transit Gateway data processing ($0.02/GB) ON TOP of NAT Gateway processing ($0.045/GB) plus cross-AZ charges, "
            "making the bill higher, not lower.\n"
            "- Option 3 violates security posture by exposing compute workers directly on public IPs and still forces traffic over public "
            "internet gateways unless Gateway Endpoints are used (though public S3 calls remain free of NAT, security risk is unacceptable)."
        ),
        "tradeoffs": (
            "Gateway Endpoints must be added to every route table associated with private subnets, and S3 bucket policies relying on "
            "public NAT Elastic IPs (`aws:SourceIp`) will break once traffic switches to private VPC endpoints (`aws:SourceVpce` must be added). "
            "Single-AZ Spark job placement trades intra-job AZ redundancy for massive shuffle savings, mitigated by automated AZ-fallback retry."
        ),
        "followup_probe": (
            "After deploying Interface Endpoints for ECR (`ecr.api` and `ecr.dkr`), why do image pulls still incur NAT Gateway "
            "charges if you forgot the S3 Gateway Endpoint?"
        ),
    },
    {
        "id": "AWS-04",
        "section": "aws_arch",
        "number": 4,
        "title": "Connecting 400 Overlapping-CIDR Enterprise Customers to Multi-Tenant SaaS APIs",
        "domain_tag": "PrivateLink & Transit Gateway",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A B2B healthcare data platform in AWS needs to expose 12 internal REST/gRPC microservices to 400 enterprise customers "
            "running in their own AWS accounts across the same region. Over 65% of customers use overlapping `10.0.0.0/16` or "
            "`172.16.0.0/12` VPC CIDRs, and security mandates unilateral network isolation: customers must initiate connections "
            "to the SaaS provider without the SaaS provider ever having L3 IP reachability back into any customer VPC."
        ),
        "options": [
            (
                "Create 400 AWS VPC Peering connections from the SaaS provider VPC to each customer VPC and manage non-overlapping "
                "route tables via Terraform."
            ),
            (
                "Deploy a centralized AWS Transit Gateway in the SaaS account, attach all 400 customer VPCs, and enable "
                "Transit Gateway appliance mode."
            ),
            (
                "Expose the microservices through a public internet-facing ALB protected by mTLS and IP allowlists for each customer's "
                "NAT Gateway Elastic IP."
            ),
            (
                "Front the SaaS microservices with internal Network Load Balancers (or Gateway/ALB behind NLB) exposed as an "
                "AWS PrivateLink VPC Endpoint Service, allowing each customer to attach an Interface VPC Endpoint in their own VPC."
            ),
        ],
        "correct_index": 3,
        "architect_answer": (
            "Correct option (index 3): AWS PrivateLink (VPC Endpoint Service backed by NLB) is purpose-built for B2B SaaS provider-to-consumer "
            "connectivity at scale. It supports thousands of consumer Interface Endpoints without requiring non-overlapping CIDRs (traffic "
            "is NAT'd onto the endpoint's local VPC IP in the customer's subnet), enforces strict unidirectional initiation (provider cannot "
            "reach consumer VPCs), keeps all traffic on the AWS private backbone, and preserves client identity via Proxy Protocol v2 or "
            "`aws:SourceVpce` / endpoint-specific TLS SNI.\n\n"
            "Why other options fail:\n"
            "- Option 0 fails hard limits (max 125 VPC peering connections per VPC) and completely breaks with overlapping `10.0.0.0/16` CIDRs.\n"
            "- Option 1 fails on overlapping CIDRs (TGW cannot route between identical overlapping prefixes without complex NAT middleboxes "
            "per customer) and grants bidirectional L3 routing risk.\n"
            "- Option 2 traverses the public internet rather than private AWS backbone connectivity, violating healthcare customer private-link "
            "mandates and breaking whenever customers add/rotate NAT IPs."
        ),
        "tradeoffs": (
            "PrivateLink is regional by default (cross-region requires inter-region VPC peering or PrivateLink cross-region support where "
            "available, plus extra data transfer fees). You also lose direct source IP visibility at L4 unless you enable Proxy Protocol v2 "
            "on the NLB or inspect the PrivateLink connection ID via AWS PrivateLink/ALB target patterns."
        ),
        "followup_probe": (
            "If your SaaS needs to support L7 path-based routing and AWS WAF inspection behind PrivateLink, how do you chain "
            "NLB and ALB cleanly without breaking health checks or client TLS?"
        ),
    },
    {
        "id": "AWS-05",
        "section": "aws_arch",
        "number": 5,
        "title": "Global Accelerator vs CloudFront for Multi-Region gRPC & Static Anycast Ingestion",
        "domain_tag": "Edge Networking & Global Routing",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A real-time logistics telematics platform ingests persistent bidirectional gRPC (HTTP/2) streams and custom UDP "
            "telemetry packets from 2.5 million IoT gateways across 40 countries into three active AWS Regions (`us-east-1`, "
            "`eu-central-1`, `ap-southeast-1`). Enterprise firewall administrators at 1,200 customer warehouses refuse to allowlist "
            "FQDNs and require exactly two static IPv4 addresses for outbound firewall rules, with sub-30-second regional failover "
            "and zero TCP/UDP payload caching."
        ),
        "options": [
            (
                "Deploy Amazon CloudFront with an Anycast IP option, route UDP over HTTP/3 QUIC, and configure Origin Groups "
                "for 30-second multi-region failover."
            ),
            (
                "Deploy AWS Global Accelerator with two static Anycast IPv4 addresses fronting NLBs/ALBs across the three regions, "
                "using TCP/UDP endpoint groups with traffic dials and continuous 10-second health checks."
            ),
            (
                "Use Amazon Route 53 Geoproximity routing with Alias records pointing directly to regional NLBs and set DNS TTL "
                "to 5 seconds for rapid failover."
            ),
            (
                "Provision Elastic IPs on cross-region AWS Transit Gateways and advertise them globally using Bring Your Own IP (BYOIP) "
                "over Site-to-Site VPN."
            ),
        ],
        "correct_index": 1,
        "architect_answer": (
            "Correct option (index 1): AWS Global Accelerator provides exactly two static Anycast IPv4 addresses globally, natively "
            "supports non-HTTP protocols (arbitrary TCP and custom UDP telemetry alongside gRPC/HTTP2), terminates TCP close to the client "
            "at AWS edge locations to ride the congestion-free AWS private backbone, and performs sub-30-second health-checked failover across "
            "regional endpoint groups without relying on client DNS cache expiration.\n\n"
            "Why other options fail:\n"
            "- Option 0 fails because CloudFront is an L7 HTTP/S/WebSocket CDN—it does not proxy arbitrary custom UDP telemetry protocols, "
            "and CloudFront standard distributions use rotating edge IP ranges rather than two static Anycast IPs for customer firewalls.\n"
            "- Option 2 fails because Route 53 cannot satisfy the hard requirement of two static IPv4 addresses (each regional NLB has "
            "3+ zonal IPs), and recursive DNS resolvers / embedded IoT Java/C libraries routinely ignore 5-second TTLs.\n"
            "- Option 3 is architecturally invalid: Transit Gateways do not accept public Elastic IPs as Anycast internet ingress."
        ),
        "tradeoffs": (
            "Global Accelerator incurs hourly fees (~$0.025/hr) plus Data Transfer-Premium (DT-Premium) per GB over standard EC2 egress, "
            "and does not provide edge caching or native AWS WAF attachment directly on the Accelerator (WAF must live on an ALB behind it, "
            "meaning L7 DDoS inspection happens regionally rather than at the edge unless paired with Shield Advanced)."
        ),
        "followup_probe": (
            "How would you protect the HTTP/2 gRPC endpoints behind Global Accelerator with AWS WAF while preserving client IP "
            "visibility and avoiding double-hop latency?"
        ),
    },
    {
        "id": "AWS-06",
        "section": "aws_arch",
        "number": 6,
        "title": "Surviving an Availability Zone Grey Failure Without DNS Failover Delays",
        "domain_tag": "Reliability & Route 53 / ARC",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A Tier-0 banking API runs across 3 AZs in `us-east-1` behind an internet-facing ALB with 99.995% SLA. "
            "During an incident, `use1-az2` experienced a 'grey failure': packet loss jumped to 18% and database connection "
            "timeouts spiked to p99 = 14 seconds, yet EC2 instances remained up and ALB HTTP `/health` checks (which only checked "
            "process liveness) continued returning `200 OK`. Meanwhile, Route 53 DNS changes took 45+ minutes to propagate to mobile "
            "carrier resolvers, causing a 52-minute Sev-1 outage."
        ),
        "options": [
            (
                "Lower Route 53 health check interval to 10 seconds and set the ALB record TTL to 1 second so mobile clients "
                "evict the impaired AZ immediately."
            ),
            (
                "Remove ALB cross-zone load balancing and increase Auto Scaling Group minimum capacity by 50% in all three AZs "
                "simultaneously."
            ),
            (
                "Implement deep dependency-aware health checks or zonal Canary alarms, enable Amazon Application Recovery Controller "
                "(ARC) Zonal Shift (and Zonal Autoshift) on the ALB/ASG to drop the impaired AZ from DNS/routing in <60 seconds, "
                "and disable cross-zone traffic into impaired zonal targets."
            ),
            (
                "Switch from ALB to Classic Load Balancer with EC2-Classic health checks and enable Route 53 Latency-Based Routing "
                "between AZs."
            ),
        ],
        "correct_index": 2,
        "architect_answer": (
            "Correct option (index 2): Grey failures bypass shallow liveness probes and expose DNS TTL limits. Enabling Amazon ARC "
            "Zonal Shift / Zonal Autoshift lets AWS or your automated CloudWatch canary shift 100% of traffic away from an impaired AZ's "
            "ALB/NLB nodes and ASG capacity within seconds at the AWS control/data plane edge (with static stability, independent of "
            "external customer DNS TTL behavior on ALB IP removal, as ALB stops advertising the shifted AZ's IP and shifts active connections/new "
            "flows cleanly—especially when combined with Pre-allocated capacity / static stability of N+1 AZ headroom). Simultaneously, "
            "making target health checks reflect local AZ dependency health (or avoiding cross-AZ cascading calls via zonal isolation) stops "
            "healthy AZs from hitting degraded dependencies in `use1-az2`.\n\n"
            "Why other options fail:\n"
            "- Option 0 fails on two fronts: shallow `/health` checks still pass during a grey failure, and carrier/OS DNS resolvers "
            "frequently clamp minimum TTLs to 30–300 seconds regardless of a 1-second Route 53 TTL.\n"
            "- Option 1 scales capacity *into* the broken AZ too, still routing 33% of client traffic to `use1-az2`.\n"
            "- Option 3 uses deprecated Classic Load Balancer and misapplies Route 53 LBR (which routes across Regions, not AZs)."
        ),
        "tradeoffs": (
            "Running with Zonal Shift requires maintaining at least 50% excess capacity across the remaining two AZs (e.g., 33% -> 50% per AZ) "
            "so evacuating one AZ does not trigger an overload cascade before Auto Scaling reacts—a deliberate FinOps vs. static-stability trade-off."
        ),
        "followup_probe": (
            "How do you design your RDS/Aurora and ElastiCache read path so that evacuating `use1-az2` via ARC Zonal Shift does not "
            "leave remaining AZs reading from an Aurora Reader or Redis node still stuck in `use1-az2`?"
        ),
    },
    {
        "id": "AWS-07",
        "section": "aws_arch",
        "number": 7,
        "title": "Cell-Based Architecture & Shuffle Sharding to Contain Poison-Pill Tenants",
        "domain_tag": "Cell-Based Architecture & Blast Radius",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A multi-tenant B2B workflow SaaS serving 4,000 enterprise tenants runs on a single shared regional EKS cluster and "
            "shared Aurora PostgreSQL writer. Twice this quarter, a single tenant sent malformed recursive payloads ('poison pills') "
            "or ran 200x normal traffic spikes, exhausting shared worker threads and database IOPS and taking down all 4,000 customers. "
            "Dedicated single-tenant stacks for 4,000 customers would increase AWS spend by 12x ($1.8M/month), which is unacceptable."
        ),
        "options": [
            (
                "Adopt a Cell-Based Architecture with 20 isolated shared-nothing Cells (200 tenants/cell, or Shuffle Sharded across "
                "virtualized worker shards where each tenant maps to `k=2` of `N=16` worker shards via deterministic hashing), "
                "fronted by a thin stateless Cell Router at the edge."
            ),
            (
                "Increase the Aurora instance class to `db.r6g.16xlarge`, enable RDS Performance Insights, and add Horizontal Pod "
                "Autoscaler (HPA) maxReplicas from 100 to 1,000 on the shared EKS cluster."
            ),
            (
                "Deploy one dedicated VPC, EKS cluster, and Aurora cluster per tenant (4,000 isolated accounts) using AWS Control Tower "
                "Account Factory."
            ),
            (
                "Place Amazon CloudFront in front of the shared ALB and enable AWS WAF rate-based rules at 2,000 requests per 5 minutes "
                "per source IP."
            ),
        ],
        "correct_index": 0,
        "architect_answer": (
            "Correct option (index 0): Cell-Based Architecture bounds the maximum blast radius to `1/N` (e.g., 5% of tenants per cell, "
            "each with its own independent compute, queue, and database/storage shard, and a thin, failure-free deterministic Cell Router). "
            "Combining this with Shuffle Sharding at the compute/queue layer (assigning each tenant to a unique subset of `k=2` out of `N=16` "
            "workers/shards yields `C(16,2) = 120` combinations; with `N=20, k=3`, `C(20,3) = 1,140` combinations) ensures that even if a "
            "poison-pill tenant crashes both of its assigned shards, the probability that any other random tenant shares *both* impacted "
            "shards drops dramatically, letting healthy shards absorb unaffected tenants while keeping infrastructure cost near shared-pool levels.\n\n"
            "Why other options fail:\n"
            "- Option 1 leaves a 100% single blast radius: a poison pill crashing worker processes or locking DB tables still takes out all 4,000 tenants.\n"
            "- Option 2 violates the FinOps constraint (12x cost explosion) and hits AWS Organizations/Control Tower operational management limits.\n"
            "- Option 3 only throttles by client IP (failing for corporate NATs or distributed tenant APIs) and cannot stop low-RPS CPU/DB poison-pill payloads."
        ),
        "tradeoffs": (
            "Cell-based architectures complicate cross-tenant global reporting (requiring async ETL aggregation into a central lakehouse), "
            "tenant migration/rebalancing across cells when one tenant outgrows a cell, and CI/CD wave deployments (canary cell -> 10% -> 100% cells)."
        ),
        "followup_probe": (
            "What makes the Cell Router itself a potential single point of failure, and how do you keep the router layer statically stable "
            "if its tenant-to-cell lookup datastore becomes unavailable?"
        ),
    },
    {
        "id": "AWS-08",
        "section": "aws_arch",
        "number": 8,
        "title": "Active-Active Multi-Region Write Conflicts & Split-Brain Prevention",
        "domain_tag": "Disaster Recovery & Active-Active",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A global retail loyalty ledger serves 120,000 writes/sec across `us-east-1` and `eu-west-1` with a strict 99.999% "
            "availability SLA (max 5.26 min downtime/year) and regional RTO < 15 seconds. Product demands active-active writes "
            "in both regions, zero double-spending of loyalty points if a customer submits concurrent redemptions to US and EU "
            "endpoints within 200 ms, and automated regional evacuation without manual DBA promotion."
        ),
        "options": [
            (
                "Use Amazon Aurora Global Database across `us-east-1` and `eu-west-1` with write forwarding enabled, allowing both "
                "regions to commit strongly consistent concurrent point redemptions locally."
            ),
            (
                "Deploy self-managed PostgreSQL with bidirectional logical replication (BDR) on EC2 across both regions and rely on "
                "Route 53 active-active weighted DNS."
            ),
            (
                "Use Amazon RDS Multi-AZ DB Cluster across `us-east-1` and `eu-west-1` for synchronous cross-region Quorum commits."
            ),
            (
                "Use Amazon DynamoDB Global Tables for multi-region active-active replication, paired with home-region affinity routing "
                "(routing each user's writes to their deterministic home region via token/cell header) or DynamoDB conditional writes "
                "restricted to home-region ownership to prevent Last-Writer-Wins double-spend."
            ),
        ],
        "correct_index": 3,
        "architect_answer": (
            "Correct option (index 3): DynamoDB Global Tables deliver true active-active multi-region writes with <1-second typical replication "
            "and 99.999% SLA without DBA failover. However, DynamoDB Global Tables use Last-Writer-Wins (LWW) conflict resolution across regions; "
            "concurrent conditional writes in two different regions within the replication window (~500–1,000 ms) can overwrite each other and "
            "cause a loyalty double-spend! Therefore, a Principal Architect pairs DynamoDB Global Tables with deterministic *user home-region "
            "affinity* (e.g., odd/US-homed accounts always route writes to `us-east-1`, EU-homed to `eu-west-1`, using conditional expressions "
            "and idempotency keys) and only fails over home-region ownership via Route 53/ARC routing controls during an actual regional outage.\n\n"
            "Why other options fail:\n"
            "- Option 0 misunderstands Aurora Global Database: it is single-writer (only one primary region); write forwarding forwards writes "
            "across the ocean to the primary region (adding 80–150 ms latency) and still fails if the primary region goes dark until manual/automated failover completes.\n"
            "- Option 1 introduces async multi-master conflict hell, split-brain risk, and massive operational fragility under network partitions.\n"
            "- Option 2 is factually impossible: RDS Multi-AZ DB Clusters span AZs within a single AWS Region, not across continents (where speed-of-light RTT would destroy commit latency)."
        ),
        "tradeoffs": (
            "Home-region routing means a US user traveling in Europe incurs ~80 ms cross-Atlantic hop for writes (reads can still be served locally "
            "if eventual consistency is acceptable), and during a regional failover, any in-flight asynchronous replication from the failed region "
            "(RPO ~1 sec) requires reconciliation/compensating ledger entries."
        ),
        "followup_probe": (
            "During an abrupt ungraceful failure of `us-east-1`, up to 1 second of committed DynamoDB writes might not have replicated to `eu-west-1`. "
            "How do you detect and reconcile those orphaned ledger entries when `us-east-1` recovers?"
        ),
    },
    {
        "id": "AWS-09",
        "section": "aws_arch",
        "number": 9,
        "title": "Right-Sizing Disaster Recovery: Pilot Light vs Warm Standby vs Active-Active",
        "domain_tag": "Disaster Recovery & FinOps",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A hospital network runs an Electronic Health Record (EHR) platform in `us-west-2` costing $110,000/month: 40 `m6i.2xlarge` "
            "app nodes behind ALB, an `r6i.8xlarge` Aurora PostgreSQL cluster (4 TB), and OpenSearch (12 nodes). "
            "Regulatory DR SLA requires **RPO <= 60 seconds** and **RTO <= 10 minutes** in `us-east-1`. "
            "The CFO rejected an Active-Active mirror ($220,000/month total) and capped incremental DR spend at $25,000/month."
        ),
        "options": [
            (
                "Backup and Restore: take hourly Aurora snapshots copied to `us-east-1` and store CloudFormation templates in S3 "
                "to spin up the full stack during a disaster."
            ),
            (
                "Warm Standby: run Aurora Global Database with a minimal headless/small reader in `us-east-1` (RPO < 1s), maintain "
                "a scaled-down always-on OpenSearch/app baseline (10% capacity) continuously receiving automated smoke tests, and "
                "trigger Step Functions/Lambda + ASG scale-out and headless-cluster promotion within 10 minutes."
            ),
            (
                "Pilot Light with zero running compute and manual RDS snapshot restoration into `us-east-1` triggered by PagerDuty."
            ),
            (
                "Active-Active across `us-west-2` and `us-east-1` using Spot Instances for 100% of the secondary region's database "
                "and stateful OpenSearch nodes to stay under $25,000/month."
            ),
        ],
        "correct_index": 1,
        "architect_answer": (
            "Correct option (index 1): Restoring a 4 TB Aurora snapshot or spinning up a 12-node OpenSearch cluster from scratch takes "
            "30–90+ minutes, blowing past the 10-minute RTO. A Warm Standby architecture keeps stateful data continuously warm via Aurora "
            "Global Database (RPO < 1 second, well inside 60s) and cross-region OpenSearch replication/snapshot-streamed standby at minimal "
            "node sizing (10–15% baseline), plus a minimal always-on app tier behind an ALB so health checks, AMI baking, IAM, and secrets "
            "are constantly verified. During failover, Route 53 ARC shifts DNS while automated runbooks promote Aurora (<1 min) and scale "
            "the pre-warmed ASG/ECS tasks to 100% within 4–7 minutes—fitting comfortably inside both the 10-minute RTO and $25k/mo DR budget.\n\n"
            "Why other options fail:\n"
            "- Option 0 violates both RPO (hourly snapshots = 60-minute RPO worst-case, plus async copy delay) and RTO (restoring 4 TB + cold IaC provisioning takes >45 minutes).\n"
            "- Option 2 fails RTO because manual snapshot restoration of 4 TB + OpenSearch cluster initialization takes far longer than 10 minutes.\n"
            "- Option 3 is catastrophic: Spot Instances cannot run RDS/Aurora and running stateful OpenSearch primary/data nodes on Spot risks sudden 2-minute mass eviction."
        ),
        "tradeoffs": (
            "Warm Standby still incurs baseline compute/replication cost (~15–22% of primary spend) and requires continuous synthetic testing "
            "and monthly game-days to ensure the scaled-down region doesn't drift in IAM, KMS key policies, or capacity reservations (ODCRs)."
        ),
        "followup_probe": (
            "During a major regional outage in `us-west-2`, hundreds of AWS customers fail over to `us-east-1` simultaneously. "
            "How do you guarantee `us-east-1` actually has 40 `m6i.2xlarge` EC2 instances available for your Warm Standby scale-out?"
        ),
    },
    {
        "id": "AWS-10",
        "section": "aws_arch",
        "number": 10,
        "title": "250,000 RPS WebSocket + Mutual TLS Gateway: API Gateway vs ALB vs NLB",
        "domain_tag": "Compute & Load Balancing",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A connected-vehicle platform maintains 1.2 million concurrent long-lived TLS 1.3 WebSocket connections and handles "
            "250,000 sustained RPS (peaking at 450,000 RPS) of small 512-byte telemetry frames. Every vehicle authenticates with "
            "device X.509 certificates (mTLS) against a custom private CA, and connections stay open for 12+ hours. "
            "The team initially prototyped Amazon API Gateway WebSocket API, which projected $420,000/month at this volume and "
            "dropped connections at the 2-hour idle/connection duration cap."
        ),
        "options": [
            (
                "Keep API Gateway WebSocket API and move to HTTP API with a Lambda authorizer to reduce connection-minute billing."
            ),
            (
                "Use Amazon CloudFront in front of API Gateway REST API with long-polling every 500 ms instead of persistent WebSockets."
            ),
            (
                "Terminate mTLS at an Application Load Balancer (ALB mTLS with Trust Store, or NLB TLS passthrough to Envoy/Netty "
                "on EKS Graviton nodes) to eliminate per-million-message API Gateway fees, support 12+ hour connections, and cut "
                "ingress cost by >85%."
            ),
            (
                "Front the EKS cluster with an AWS AppSync GraphQL WebSocket subscription endpoint backed by DynamoDB Streams."
            ),
        ],
        "correct_index": 2,
        "architect_answer": (
            "Correct option (index 2): At 250k RPS + 1.2M concurrent connections (1.2M * 43,200 min/mo = 51.8B connection-minutes + "
            "648B messages/mo), API Gateway WebSocket per-message ($1/M) and connection-minute ($0.25/B) pricing explodes past $400k–$650k/mo, "
            "AND API Gateway enforces a hard 2-hour maximum WebSocket connection duration and 10-minute idle timeout. Replacing it with "
            "either ALB (native mTLS with ACM Private CA / Trust Store and WebSocket support without hard 2-hour cutoffs) or NLB with TLS "
            "passthrough directly into high-density Envoy/Rust/Netty WebSocket pods on EKS Graviton (`c7g`) scales linearly to millions of "
            "connections and 450k RPS at LCU/EC2 pricing (<$45k/month).\n\n"
            "Why other options fail:\n"
            "- Option 0 is invalid: API Gateway HTTP APIs do not support WebSockets, and WebSocket APIs still bill per-message/per-minute with a 2-hour max connection limit.\n"
            "- Option 1 turns 1.2M persistent connections into 2.4M HTTP polls/sec, multiplying TLS/HTTP header overhead and latency.\n"
            "- Option 3 uses AppSync, which imposes GraphQL payload framing overhead, per-million operation/connection-minute charges, and lacks native device X.509 mTLS."
        ),
        "tradeoffs": (
            "Moving off API Gateway means your team owns WebSocket connection state management, graceful draining during pod rolling updates "
            "(connection draining / `preStop` hooks + client exponential-backoff jitter so 1.2M vehicles don't thundering-herd reconnect on deploy), "
            "and horizontal pod memory tuning (`ulimit -n`, ephemeral port/conntrack tuning)."
        ),
        "followup_probe": (
            "If you deploy a rolling update to your Envoy/Netty WebSocket pods carrying 1.2 million active mTLS connections, how do you "
            "prevent a massive TLS-handshake CPU spike from overwhelming the newly launched pods?"
        ),
    },
    {
        "id": "AWS-11",
        "section": "aws_arch",
        "number": 11,
        "title": "Lambda + SQS Concurrency Stampede & Accidental Throttling Into DLQ",
        "domain_tag": "Serverless & Event-Driven",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "An order-processing pipeline uses an SQS Standard queue triggering an AWS Lambda function (account concurrency limit: "
            "1,000; function had no `MaximumConcurrency` on the Event Source Mapping). During a flash sale, 800,000 messages landed "
            "in SQS while a separate team's unthrottled analytics Lambda consumed 750 concurrent executions in the same account. "
            "The order Lambda hit `429 TooManyRequestsException` from the SQS poller, burned through its `maxReceiveCount=3` on "
            "messages it never even executed, and dumped 94,000 valid orders into the Dead-Letter Queue (DLQ)."
        ),
        "options": [
            (
                "Set `MaximumConcurrency` on the SQS Event Source Mapping (ESM) to match downstream capacity, assign Reserved "
                "Concurrency to isolate the order Lambda's concurrency pool from noisy-neighbor Lambdas, raise account concurrency "
                "quotas, and set SQS `maxReceiveCount` >= 5 with a `VisibilityTimeout` >= 6x Lambda timeout."
            ),
            (
                "Set Reserved Concurrency on the order Lambda to 0 during spikes so SQS holds messages safely until the analytics "
                "Lambda finishes."
            ),
            (
                "Reduce the SQS `VisibilityTimeout` to 5 seconds and `maxReceiveCount` to 1 so failed polls fail fast to the DLQ for "
                "manual inspection."
            ),
            (
                "Switch from SQS Standard to SNS directly invoking the Lambda function asynchronously because SNS bypasses account-level "
                "Lambda concurrency limits."
            ),
        ],
        "correct_index": 0,
        "architect_answer": (
            "Correct option (index 0): By default, the SQS Lambda poller scales up to 60 concurrent invocations/minute up to 1,000 "
            "concurrent executions; when account concurrency is exhausted by another Lambda (or if Reserved Concurrency is lower than "
            "what the poller requests), the poller receives a message from SQS, fails to invoke Lambda (429 throttle), and returns it to "
            "the queue—incrementing `ApproximateReceiveCount`! Once `maxReceiveCount=3` is hit by repeated throttles, valid orders go "
            "straight to the DLQ without ever running user code. Setting `MaximumConcurrency` (2–1000) on the ESM caps poller scaling; "
            "allocating Reserved Concurrency (at or above ESM `MaximumConcurrency`) guarantees the order Lambda cannot be starved by "
            "other functions; and `maxReceiveCount >= 5` + `VisibilityTimeout >= 6x` Lambda timeout prevents premature retries.\n\n"
            "Why other options fail:\n"
            "- Option 1 sets Reserved Concurrency to 0, which completely disables the function (100% throttling!) and accelerates DLQ dumping.\n"
            "- Option 2 makes the problem far worse: a 5-second visibility timeout causes in-flight messages to become visible again mid-execution, "
            "and `maxReceiveCount=1` sends every throttled message directly to the DLQ on first failure.\n"
            "- Option 3 is false: asynchronous SNS-to-Lambda invocations share the exact same regional account concurrency quota and still throttle."
        ),
        "tradeoffs": (
            "Reserving concurrency carves capacity out of the shared account pool (reducing headroom for other functions until AWS Support "
            "raises the account limit, and leaving a minimum of 100 unreserved concurrency required by AWS). Also, in-place DLQ redrive via "
            "SQS StartMessageMoveTask should be automated in runbooks after fixing downstream bottlenecks."
        ),
        "followup_probe": (
            "If one batch of 10 SQS messages contains 9 valid orders and 1 malformed message that always crashes Lambda, how do you avoid "
            "re-processing the 9 valid orders or sending them to the DLQ with the poison message?"
        ),
    },
    {
        "id": "AWS-12",
        "section": "aws_arch",
        "number": 12,
        "title": "Compute Platform Selection: Lambda vs ECS Fargate vs EKS + Karpenter for ML Inference",
        "domain_tag": "Compute & Containers",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A computer-vision SaaS executes real-time inference using a 14 GB PyTorch model requiring NVIDIA L4/A10G GPUs, "
            "processing 200 requests/sec steady-state during business hours and surging to 2,200 requests/sec for 90 minutes "
            "every evening, with strict p95 inference latency <= 180 ms and model weights cached on fast NVMe storage."
        ),
        "options": [
            (
                "Package the 14 GB PyTorch model in an AWS Lambda container image (max 10 GB? Wait: use EFS) mounted over Amazon EFS "
                "and run inference on Lambda with Provisioned Concurrency."
            ),
            (
                "Run the inference containers on AWS Fargate for ECS using ARM64 Graviton tasks so Fargate automatically attaches "
                "dedicated GPUs on demand."
            ),
            (
                "Provision static On-Demand `g5.12xlarge` EC2 instances behind a Classic Load Balancer sized permanently for 2,200 RPS."
            ),
            (
                "Run the inference pods on Amazon EKS (or ECS on EC2 Capacity Providers) with Karpenter provisioning `g5`/`g6` GPU "
                "EC2 nodes backed by EBS `gp3` / local NVMe caching and pre-pulled Bottlerocket AMIs, paired with Savings Plans for "
                "the 200 RPS baseline and multi-instance Spot/On-Demand fallback for the evening surge."
            ),
        ],
        "correct_index": 3,
        "architect_answer": (
            "Correct option (index 3): Lambda has no GPU support and caps container images at 10 GB (and EFS cold reads of 14 GB models "
            "would violate the 180 ms p95 SLA). AWS Fargate also does not currently support GPU instances. Running on EKS with Karpenter "
            "(or ECS with EC2 ASG Capacity Providers) gives direct access to NVIDIA `g5`/`g6` GPU instances and local NVMe instance store "
            "for sub-second model loading. Using custom Bottlerocket/EKS AMIs with pre-cached container layers/weights cuts node-ready time "
            "to ~45 seconds, while blending Savings Plans for the steady 200 RPS baseline and Karpenter Spot diversification (`g5.xlarge`, "
            "`g5.2xlarge`, `g6.xlarge`, `g6.2xlarge`) with On-Demand fallback handles the 11x evening surge economically.\n\n"
            "Why other options fail:\n"
            "- Option 0 fails hard platform constraints: AWS Lambda provides CPU-only execution (no GPUs), caps container images at 10 GB, "
            "and loading 14 GB over EFS breaks 180 ms SLA.\n"
            "- Option 1 fails because AWS Fargate does not offer GPU-accelerated compute tasks.\n"
            "- Option 2 wastes ~85% of compute budget paying 24/7 On-Demand prices for a 90-minute evening peak."
        ),
        "tradeoffs": (
            "GPU Spot capacity in a single AZ can become scarce during peak evening hours; Karpenter must be configured across multiple AZs "
            "and multiple GPU instance generations (`g5` + `g6`) with graceful pod draining, and you must pre-warm nodes 10 minutes before "
            "predictable evening peaks (or maintain a small buffer headroom) so 45-second GPU node boot times don't breach p95 latency."
        ),
        "followup_probe": (
            "If `g6` and `g5` Spot GPU capacity dries up simultaneously in `us-east-1` during your 90-minute surge, how do you configure "
            "Karpenter NodePools so it falls back to On-Demand automatically without causing Spot instances to sit idle afterward?"
        ),
    },
    {
        "id": "AWS-13",
        "section": "aws_arch",
        "number": 13,
        "title": "SQS FIFO Throughput Ceiling & MessageGroupId Hot-Key Bottleneck",
        "domain_tag": "Event-Driven & Messaging",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A stock-brokerage order router uses Amazon SQS FIFO with `MessageGroupId=\"ALL_ORDERS\"` to preserve strict global "
            "ordering. Trading volume grew from 150 msg/sec to 8,500 msg/sec. Even after enabling SQS FIFO High Throughput mode "
            "(quota 3,000 msg/sec without batching, up to 30,000 with batching of 10), consumer throughput collapsed to 120 msg/sec "
            "with queue depth climbing by 500,000 messages per minute."
        ),
        "options": [
            (
                "Keep `MessageGroupId=\"ALL_ORDERS\"` and add 500 more ECS consumer containers polling the FIFO queue in parallel."
            ),
            (
                "Partition `MessageGroupId` by natural ordering entity (e.g., `account_id` or `symbol:account_id`), enable SQS FIFO "
                "High Throughput mode (`perMessageGroupId` deduplication + `highThroughputFifo`), and batch messages in groups of 10 "
                "on producer/consumer paths."
            ),
            (
                "Disable Content-Based Deduplication and switch the queue to SQS Standard while adding a `timestamp` column to sort "
                "downstream in DynamoDB."
            ),
            (
                "Enable Long Polling (`ReceiveMessageWaitTimeSeconds=20`) on the FIFO queue and increase `MaxNumberOfMessages` to 100 "
                "per `ReceiveMessage` call."
            ),
        ],
        "correct_index": 1,
        "architect_answer": (
            "Correct option (index 1): In SQS FIFO, only *one* consumer thread can process in-flight messages for a given `MessageGroupId` "
            "at any moment until that message is deleted—regardless of how many consumers you deploy or whether High Throughput mode is on! "
            "With `MessageGroupId=\"ALL_ORDERS\"`, the entire 8,500 msg/sec stream is serialized single-file at `1 / avg_processing_time` "
            "(here ~8 ms -> 120 msg/sec). Partitioning `MessageGroupId` by the true business ordering domain (e.g., `account_id`) preserves "
            "strict per-account FIFO ordering while unlocking thousands of parallel consumer streams. Combined with High Throughput FIFO mode "
            "and 10-message batching (the SQS API max batch size), throughput scales past 30,000+ msg/sec per queue.\n\n"
            "Why other options fail:\n"
            "- Option 0 leaves all 500 consumers idle because SQS FIFO locks the single `ALL_ORDERS` message group to one in-flight consumer at a time.\n"
            "- Option 2 breaks strict per-account order execution (out-of-order fills/cancels on Standard queues cannot simply be sorted after side-effects occurred).\n"
            "- Option 3 uses an invalid SQS parameter (`MaxNumberOfMessages` has a hard AWS limit of 10, not 100) and doesn't fix the single-MessageGroupId lock."
        ),
        "tradeoffs": (
            "Global cross-account ordering is sacrificed in favor of per-entity (`account_id`) causal ordering. Additionally, in High Throughput "
            "FIFO mode, deduplication scope must be set to `messageGroup` (not `queue`) and `fifoThroughputLimit` to `perMessageGroupId`; "
            "if one whale account still generates >300 msg/s alone, it remains bounded by single-group sequential processing."
        ),
        "followup_probe": (
            "What happens if a single institutional trading account (`account_id=INST-01`) generates 2,500 orders/sec across 500 ticker symbols "
            "and hits the single-MessageGroupId bottleneck again?"
        ),
    },
    {
        "id": "AWS-14",
        "section": "aws_arch",
        "number": 14,
        "title": "Kinesis Data Streams Hot-Shard Throttling & Multi-Consumer Fan-Out Limits",
        "domain_tag": "Streaming & Event-Driven",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "An ad-tech pipeline ingests 85 MB/sec (90,000 records/sec) into an Amazon Kinesis Data Stream (100 provisioned shards) "
            "and feeds 6 independent microservice consumer groups (billing, fraud, attribution, ML features, archiving, real-time UI). "
            "Two anomalies hit production: (1) `ProvisionedThroughputExceededException` occurs on `PutRecords` even though total stream "
            "utilization is only 45%, and (2) consumers experience 4-second read throttling spikes because all 6 consumer groups share "
            "the 2 MB/sec per-shard read limit."
        ),
        "options": [
            (
                "Switch the Kinesis stream to On-Demand mode and replace all 6 consumer apps with AWS Lambda polling the shared shard "
                "read throughput."
            ),
            (
                "Increase Kinesis data retention from 24 hours to 365 days and reduce producer batch sizes from 500 records to 1 record "
                "using `PutRecord`."
            ),
            (
                "Eliminate hot-shard skew by using high-cardinality randomized/composite `PartitionKey`s (e.g., `campaign_id#shard_salt` "
                "via KPL aggregation), and enable Kinesis Enhanced Fan-Out (EFO) with HTTP/2 `SubscribeToShard` so each of the 6 "
                "consumers gets a dedicated 2 MB/sec pipe per shard with ~70 ms latency."
            ),
            (
                "Replace Kinesis Data Streams with Amazon Kinesis Data Firehose for all 6 real-time fraud and billing consumers."
            ),
        ],
        "correct_index": 2,
        "architect_answer": (
            "Correct option (index 2): A single Kinesis shard is strictly capped at 1 MB/sec (or 1,000 records/sec) ingress and 2 MB/sec "
            "shared egress across *all* standard `GetRecords` consumers. When `PartitionKey` has low cardinality (e.g., a few large ad campaigns "
            "or `tenant_id` for a whale customer), 100 shards won't help because MD5 hashing maps that key to one hot shard, triggering "
            "`ProvisionedThroughputExceededException` at 45% stream utilization. Adding uniform high-cardinality `PartitionKey` salting (and "
            "Kinesis Producer Library record aggregation) spreads writes evenly across all 100 shards. Simultaneously, Kinesis Enhanced Fan-Out "
            "(EFO) gives each registered consumer (up to 20 per stream) a dedicated 2 MB/sec/shard HTTP/2 push pipe instead of sharing a single "
            "2 MB/sec pool across 6 consumers (which only gave 0.33 MB/sec each).\n\n"
            "Why other options fail:\n"
            "- Option 0 fails because On-Demand mode still enforces the exact same 1 MB/sec / 1,000 rec/sec per-shard write cap for hot keys, "
            "and standard Lambda polling still shares the 2 MB/sec per-shard read ceiling.\n"
            "- Option 1 increases storage retention cost and destroys write efficiency (switching from batched `PutRecords` to single `PutRecord` "
            "blows past the 1,000 records/sec per-shard quota).\n"
            "- Option 3 breaks real-time fraud/UI SLAs because Firehose buffers 60–900 seconds (or 1–128 MB) before delivery and cannot act as a "
            "general-purpose pub/sub broker for 6 microservices."
        ),
        "tradeoffs": (
            "Salting `PartitionKey` destroys strict per-campaign ordering in Kinesis (though if strict per-entity ordering isn't required or "
            "can be bounded to `N` sub-shards, it's ideal). EFO also adds per-consumer-shard-hour charges (~$0.015/hr) and $0.013/GB data "
            "retrieval fees compared to standard shared polling."
        ),
        "followup_probe": (
            "At 85 MB/sec and 6 EFO consumers, what is the approximate monthly cost difference vs. Amazon MSK (Managed Streaming for Kafka), "
            "and when would you recommend migrating to MSK?"
        ),
    },
    {
        "id": "AWS-15",
        "section": "aws_arch",
        "number": 15,
        "title": "Step Functions Standard vs Express Workflows for 40k RPS & 7-Day Payment Saga",
        "domain_tag": "Serverless Orchestration",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A global checkout orchestrator processes 40,000 transactions/sec during peak traffic. Each checkout has two phases: "
            "(1) a synchronous 800 ms fraud-scoring and card-authorization flow requiring <1.5 s p99 response to the user, and "
            "(2) an asynchronous post-authorization settlement, warehouse hold, and 7-day delayed shipment-capture Saga with strict "
            "exactly-once execution guarantees and compensating refunds on failure. Deploying everything on Step Functions Standard "
            "Workflows hit the regional `StartExecution` burst/sustained limit and projected $1.4M/month in state-transition fees."
        ),
        "options": [
            (
                "Split the orchestration: use Step Functions Synchronous Express Workflows (up to 100k+ transitions/sec, <5 min max, "
                "$1/M requests + duration pricing) for the 800 ms fraud/auth path with idempotent API checks, and hand off post-auth "
                "settlement to Step Functions Standard Workflows (up to 1-year duration, exactly-once execution, Wait states) only once per order."
            ),
            (
                "Run the entire 7-day checkout and settlement Saga in a single Step Functions Express Workflow using a DynamoDB TTL "
                "trigger to wake up after 7 days."
            ),
            (
                "Keep everything in a single Step Functions Standard Workflow and request an AWS Support limit increase to 250,000 "
                "state transitions/sec."
            ),
            (
                "Replace Step Functions entirely with nested Lambda-to-Lambda `sleep()` calls running up to 15 minutes and SQS delay "
                "queues limited to 15 minutes chained 672 times for the 7-day wait."
            ),
        ],
        "correct_index": 0,
        "architect_answer": (
            "Correct option (index 0): Step Functions Standard Workflows charge $25 per million state transitions and guarantee exactly-once "
            "execution with up to 1-year duration, making them ideal for long-running financial Sagas, but prohibitively expensive and "
            "rate-limited for high-RPS sub-second synchronous flows. Express Workflows scale past 100,000+ transitions/sec at $1.00 per "
            "million executions + GB-sec duration (~20–30x cheaper for short multi-step flows) and support synchronous `StartSyncExecution` "
            "responses, though capped at 5 minutes and at-least-once semantics (requiring idempotent fraud/auth calls). Splitting into Express "
            "for the 800 ms synchronous path and handing off to Standard for the 7-day asynchronous Saga optimizes latency, throughput, exact "
            "semantics, and cost.\n\n"
            "Why other options fail:\n"
            "- Option 1 breaks on Express's hard 5-minute maximum execution timeout and lacks built-in long-lived Wait/Task Token callbacks.\n"
            "- Option 2 keeps the $1.4M/month state-transition cost and still adds Standard Workflow startup latency to the synchronous <1.5 s user path.\n"
            "- Option 3 is an anti-pattern ('Lambda pinball') with brittle retry loops, huge Lambda duration billing while sleeping, and broken Saga state visibility."
        ),
        "tradeoffs": (
            "Synchronous Express Workflows use at-least-once execution semantics internally, so the card-authorization step MUST carry a "
            "deterministic idempotency key; additionally, Express Workflow history is logged to CloudWatch Logs rather than stored in the "
            "Step Functions DescribeExecution API."
        ),
        "followup_probe": (
            "If you have 40,000 *completed* authorizations per second entering the 7-day Standard Workflow Saga, does Step Functions Standard "
            "handle 40,000 `StartExecution` calls/sec, and how would you smooth or shard if it exceeds regional quotas?"
        ),
    },
    {
        "id": "AWS-16",
        "section": "aws_arch",
        "number": 16,
        "title": "Enterprise Cross-Account EventBridge Mesh, Schema Governance & Backpressure",
        "domain_tag": "Event-Driven Architecture",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "An enterprise runs 35 domain microservices across 18 AWS accounts emitting 15,000 domain events/sec onto a central "
            "Amazon EventBridge bus. Recently, a producer team shipped a breaking JSON field rename (`customerId` -> `cust_id`), "
            "silently breaking 4 downstream consumer Lambdas, and an unexpected downstream RDS outage caused EventBridge target "
            "retries to drop events after the 24-hour retry window expired with no recovery trail."
        ),
        "options": [
            (
                "Switch all microservices to synchronous REST calls over ALB and enforce OpenAPI validation inside every producer's "
                "EC2 instances."
            ),
            (
                "Enable EventBridge API Destinations with a 1-second timeout and set EventBridge archive retention to 0 days to "
                "prevent storage charges."
            ),
            (
                "Grant every consumer account direct IAM `rds:ExecuteStatement` access to query producer databases on a 1-minute "
                "EventBridge Scheduler cron."
            ),
            (
                "Enable EventBridge Schema Registry + automated Schema Discovery with CI/CD contract validation, route EventBridge "
                "rules to per-consumer SQS queues (with DLQs) instead of direct Lambda/API targets for durable buffering, and enable "
                "an EventBridge Event Archive with 30-day replay capability."
            ),
        ],
        "correct_index": 3,
        "architect_answer": (
            "Correct option (index 3): EventBridge provides built-in Schema Registry & Discovery (generating strongly typed OpenAPI/JSON "
            "Schema/Java/TS bindings) so breaking schema changes can be gated in CI/CD before deployment. Crucially, EventBridge rules "
            "should target consumer-owned SQS queues (configured with `DeadLetterConfig` on the EventBridge target rule too, in case the "
            "target queue policy breaks) rather than hitting downstream services/Lambdas directly—giving each consumer independent backpressure "
            "buffering (up to 14 days in SQS) and isolated DLQ inspection. Finally, turning on EventBridge Archive & Replay allows surgical "
            "time-window replay of events after an outage or consumer bug fix.\n\n"
            "Why other options fail:\n"
            "- Option 0 replaces loosely coupled pub/sub with tight synchronous coupling, turning any single consumer outage into upstream cascading failures.\n"
            "- Option 1 explicitly disables Archive & Replay and leaves no durability when downstream services are slow.\n"
            "- Option 2 creates the classic shared-database anti-pattern, destroying microservice autonomy and overloading producer OLTP databases."
        ),
        "tradeoffs": (
            "At 15,000 events/sec (~39B events/month), EventBridge custom events ($1.00/M) + cross-account delivery + Archive storage + SQS "
            "hops adds measurable cost (~$40k–$70k/mo) and ~100–300 ms extra median latency vs. direct Kinesis/Kafka. Also, EventBridge does "
            "not guarantee strict global event ordering."
        ),
        "followup_probe": (
            "How do you prevent an infinite event-loop ('echo storm') when Account A publishes `OrderUpdated` to the central bus, Account B "
            "transforms it, and accidentally re-emits an event that matches Account A's rule?"
        ),
    },
    {
        "id": "AWS-17",
        "section": "aws_arch",
        "number": 17,
        "title": "Preventing IAM Privilege Escalation in Self-Service Developer Accounts",
        "domain_tag": "IAM & Least Privilege",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A platform team gives 300 product developers autonomy to deploy Lambda, ECS, and Step Functions via Terraform inside "
            "sandbox and dev AWS accounts. Because developers need `iam:CreateRole` and `iam:AttachRolePolicy` to create execution "
            "roles for their Lambdas, a security audit found that any developer can create a new IAM role with `AdministratorAccess` "
            "attached and call `lambda:CreateFunction` + `lambda:InvokeFunction` (PassRole escalation) to gain full account admin."
        ),
        "options": [
            (
                "Grant developers `iam:CreateRole` with a condition requiring `aws:RequestTag/Team` and rely on an hourly AWS Config "
                "rule to delete roles that have `AdministratorAccess`."
            ),
            (
                "Attach an IAM Permissions Boundary policy to developer roles/users capping maximum allowed permissions, AND enforce "
                "via SCP/IAM policy that developers may only call `iam:CreateRole` / `iam:PutRolePolicy` / `iam:AttachRolePolicy` "
                "if the target role carries that exact Permissions Boundary (`iam:PermissionsBoundary` condition) and cannot detach "
                "or modify the boundary policy itself."
            ),
            (
                "Remove all `iam:*` permissions from developers and require a 5-day manual ticket to the central InfoSec team for "
                "every Lambda execution role change."
            ),
            (
                "Use IAM Access Analyzer to generate weekly reports and ask engineering managers to review Terraform PRs manually."
            ),
        ],
        "correct_index": 1,
        "architect_answer": (
            "Correct option (index 1): IAM Permissions Boundaries set the *maximum effective permissions* an IAM entity can ever possess "
            "(effective permission = intersection of Identity Policy AND Permissions Boundary). Simply putting a boundary on the developer "
            "isn't enough if the developer can create a *new* unbounded role and pass it to Lambda (`iam:PassRole`). Therefore, the classic "
            "AWS delegated-IAM pattern enforces via IAM/SCP that: (1) developers can only create roles if `iam:PermissionsBoundary` equals the "
            "approved boundary ARN, (2) developers are denied `iam:DeleteRolePermissionsBoundary`, `iam:PutRolePermissionsBoundary` (to "
            "anything else), and modifying the boundary policy itself, and (3) `iam:PassRole` is restricted to roles carrying the boundary/path prefix.\n\n"
            "Why other options fail:\n"
            "- Option 0 is detective, not preventive: an attacker can escalate to `AdministratorAccess`, exfiltrate secrets, and disable AWS Config "
            "within 5 seconds—long before an hourly Config rule fires.\n"
            "- Option 2 destroys developer velocity and forces teams into Shadow IT or sharing oversized pre-created roles.\n"
            "- Option 3 is purely detective and easily bypassed via inline policies or console edits."
        ),
        "tradeoffs": (
            "Permissions Boundaries only restrict identity-based policies attached to IAM users/roles—they do NOT restrict resource-based "
            "policies (such as an S3 bucket policy granting access) or service-linked roles, so they must be paired with SCPs and RCPs for "
            "complete account governance. Also, every Terraform `aws_iam_role` module must standardize the `permissions_boundary` parameter."
        ),
        "followup_probe": (
            "Even with this Permissions Boundary pattern in place, what happens if you forget to deny `iam:CreateAccessKey` or "
            "`iam:CreateUser` or allow `iam:AttachUserPolicy` on pre-existing unbounded CI/CD service accounts?"
        ),
    },
    {
        "id": "AWS-18",
        "section": "aws_arch",
        "number": 18,
        "title": "CI/CD OIDC Federation & Eliminating the 1-Hour STS Role-Chaining Limit",
        "domain_tag": "IAM, STS & Federation",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A deployment pipeline uses GitHub Actions OIDC to assume an IAM role (`DeployOrchestratorRole`) in a Shared Services "
            "account, which then calls `sts:AssumeRole` into 12 target Production accounts (`TargetDeployRole`) to apply a 95-minute "
            "Terraform + EKS blue/green rollout. Every deployment fails at minute 60 with `ExpiredToken: The security token included "
            "in the request is expired`, even though `MaxSessionDuration` on `TargetDeployRole` was raised to 12 hours."
        ),
        "options": [
            (
                "Raise `MaxSessionDuration` on `DeployOrchestratorRole` in the Shared Services account to 12 hours as well."
            ),
            (
                "Store long-lived IAM User `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` in GitHub Secrets because IAM Users are "
                "exempt from STS session limits."
            ),
            (
                "Eliminate IAM role chaining by having the GitHub Actions OIDC workflow assume each target account's `TargetDeployRole` "
                "directly via `AssumeRoleWithWebIdentity` (scoped to `repo:org/app:environment:prod` subject claims), or use an "
                "STS-refreshing credential provider / IAM Roles Anywhere rather than chaining `AssumeRole -> AssumeRole`."
            ),
            (
                "Convert the GitHub Actions job to run inside an EC2 instance using IMDSv1, which issues permanent non-expiring credentials."
            ),
        ],
        "correct_index": 2,
        "architect_answer": (
            "Correct option (index 2): By hard AWS STS design, **role chaining** (using temporary credentials from Role A to call `sts:AssumeRole` "
            "into Role B) caps the resulting session duration at a strict **1 hour maximum**, completely ignoring any `MaxSessionDuration` "
            "configured up to 12 hours on Role B! By configuring the OIDC Identity Provider (or IAM Identity Center / GitHub OIDC trust policy "
            "with strict `token.actions.githubusercontent.com:sub` and `aud` conditions) in each target account so the runner directly calls "
            "`sts:AssumeRoleWithWebIdentity`, you break the role chain and unlock up to 12-hour `MaxSessionDuration` (or let the AWS SDK/Terraform "
            "re-fetch fresh OIDC tokens per step).\n\n"
            "Why other options fail:\n"
            "- Option 0 still hits the hard 1-hour AWS STS role-chaining ceiling regardless of what `MaxSessionDuration` is set on Role A or Role B.\n"
            "- Option 1 violates zero-standing-credential security best practices by introducing static long-lived IAM user keys.\n"
            "- Option 3 is both false (IMDSv1/v2 instance profiles also rotate temporary STS tokens, though SDK auto-refreshes them) and insecure "
            "(IMDSv1 is vulnerable to SSRF attacks)."
        ),
        "tradeoffs": (
            "Direct OIDC federation requires managing an OIDC provider and trust policy across 12 target accounts (easily automated via "
            "Terraform/StackSets), whereas a central hub role is slightly simpler to audit if deployments stay under 1 hour or if the runner "
            "re-assumes per-module."
        ),
        "followup_probe": (
            "What security vulnerability occurs if your GitHub OIDC IAM trust policy only checks `StringLike` on "
            "`token.actions.githubusercontent.com:sub: repo:my-org/*` without checking branch, tag, or environment?"
        ),
    },
    {
        "id": "AWS-19",
        "section": "aws_arch",
        "number": 19,
        "title": "KMS Quota Bottleneck, Envelope Data Key Caching & Multi-Region Key DR",
        "domain_tag": "Cryptography & KMS",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A high-throughput document vault encrypts 35,000 small JSON payloads/sec using AWS KMS `GenerateDataKey` per payload "
            "in `us-east-1` and writes them to an S3 bucket replicated via CRR to `us-west-2`. Production hits two critical failures: "
            "(1) `KMS.ThrottlingException` destroys p99 latency once traffic crosses the default regional KMS cryptographic quota, "
            "and (2) during a DR drill in `us-west-2`, restored consumers cannot decrypt the replicated objects because the original "
            "single-region KMS key in `us-east-1` is unavailable."
        ),
        "options": [
            (
                "Adopt AWS Encryption SDK Data Key Caching (envelope encryption reusing a single KMS-generated data key for up to "
                "N minutes or M messages with per-message random IVs), and replace the single-region CMK with an AWS KMS Multi-Region "
                "Key (`mrk-*`) replicated into `us-west-2` so CRR-replicated ciphertext can be decrypted locally in `us-west-2`."
            ),
            (
                "Switch from customer-managed KMS keys to the default `aws/s3` AWS-managed key and disable S3 encryption during DR drills."
            ),
            (
                "Call `kms:Encrypt` directly on every 4 KB JSON payload without envelope encryption and replicate the raw plaintext "
                "before encrypting in `us-west-2`."
            ),
            (
                "Request a KMS quota increase to 500,000 `GenerateDataKey` calls/sec and export the raw KMS key material to store in "
                "a plaintext environment variable in `us-west-2`."
            ),
        ],
        "correct_index": 0,
        "architect_answer": (
            "Correct option (index 0): Calling `kms:GenerateDataKey` 35,000 times/sec exceeds default regional KMS symmetric request quotas "
            "(typically 5,500–30,000 req/s depending on region) and adds unnecessary network round-trip latency + $0.03 per 10,000 KMS calls "
            "(~$27k/mo!). Implementing AWS Encryption SDK local **Data Key Caching** (bounding max age, e.g., 5 minutes, and max bytes/messages "
            "encrypted per data key) cuts KMS API calls by 99.9% while preserving strong cryptographic security via unique AES-GCM IVs. "
            "For cross-region DR, S3 CRR with KMS normally decrypts and re-encrypts during replication—OR if client-side envelope encryption is "
            "used inside the JSON payload itself, S3 CRR copies ciphertext untouched; in that case, an AWS KMS Multi-Region Key (`mrk-*`) allows "
            "the identical key ID and key material in `us-west-2` to decrypt `us-east-1` ciphertext locally even if `us-east-1` is completely dark.\n\n"
            "Why other options fail:\n"
            "- Option 1 breaks cross-account/DR flexibility (AWS-managed `aws/s3` keys cannot be shared across accounts or replicated as MRKs) and violates compliance.\n"
            "- Option 2 hits the exact same KMS API throttling (worse, `kms:Encrypt` caps payloads at 4 KB) and exposes unencrypted data.\n"
            "- Option 3 is impossible (AWS KMS does not permit exporting AWS-generated key material) and insecure."
        ),
        "tradeoffs": (
            "Data key caching widens the blast radius of a single compromised worker's memory from 1 message to up to M messages/N minutes "
            "(mitigated by strict cache limits and Nitro Enclaves/memory zeroing). Multi-Region Keys also increase KMS key monthly fees ($1/replica/mo) "
            "and require synchronized key-policy management across regions."
        ),
        "followup_probe": (
            "When configuring S3 Bucket Keys alongside SSE-KMS on a bucket receiving 40,000 PUTs/sec, how does S3 Bucket Key reduce KMS calls "
            "and what happens to CloudTrail `kms:GenerateDataKey` visibility per object?"
        ),
    },
    {
        "id": "AWS-20",
        "section": "aws_arch",
        "number": 20,
        "title": "Zero-Downtime RDS Credential Rotation Without Dropping Active Connections",
        "domain_tag": "Secrets & Security Operations",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A financial API running across 180 ECS tasks connects to Aurora PostgreSQL using a single shared DB username/password "
            "stored in AWS Secrets Manager. Security requires automatic 24-hour password rotation. Previously, when single-user "
            "rotation ran at 02:00 UTC, long-lived ECS connection pools holding the old password threw `28P01 password authentication "
            "failed` for 12 minutes until ECS tasks slowly recycled or crashed."
        ),
        "options": [
            (
                "Keep single-user rotation and add a CloudWatch EventBridge rule that force-restarts all 180 ECS tasks simultaneously "
                "whenever `SecretsManager:RotationSucceeded` fires."
            ),
            (
                "Disable Secrets Manager rotation and rotate the password manually during a monthly 2-hour maintenance window."
            ),
            (
                "Cache the DB password in EC2 UserData at container startup and mount it read-only to avoid calling Secrets Manager."
            ),
            (
                "Implement the Secrets Manager Alternating-Users rotation strategy (two DB roles `app_user_a` and `app_user_b` alternating "
                "between `AWSCURRENT` and `AWSPREVIOUS`), or migrate ECS tasks to IAM Database Authentication via RDS Proxy / short-lived "
                "STS-signed auth tokens."
            ),
        ],
        "correct_index": 3,
        "architect_answer": (
            "Correct option (index 3): Single-user rotation overwrites the active database user's password immediately, instantly breaking any "
            "app node still caching the old secret or opening new pool connections before its local secret cache expires. The AWS Secrets "
            "Manager **Alternating-Users** strategy maintains two users (`user_a` and `user_b`); rotation only updates the *inactive* user "
            "(`AWSPENDING` -> `AWSCURRENT`) while leaving the previous user (`AWSPREVIOUS`) valid for the entire rotation interval so existing "
            "ECS tasks seamlessly pick up the new user on cache refresh (~15–60 min) with zero auth errors. Even cleaner for RDS/Aurora is "
            "IAM DB Authentication (via RDS Proxy or direct TLS auth tokens valid for 15 minutes), which eliminates static DB passwords altogether.\n\n"
            "Why other options fail:\n"
            "- Option 0 causes a self-inflicted midnight outage by restarting all 180 production tasks simultaneously and still fails during the gap "
            "between secret update and task restart.\n"
            "- Option 1 violates the 24-hour automated rotation mandate and reintroduces downtime.\n"
            "- Option 2 freezes stale credentials for the lifetime of the container, breaking any rotation."
        ),
        "tradeoffs": (
            "Alternating-Users requires DB schema objects owned by a shared role (so `user_a` and `user_b` inherit identical table ownership/privileges "
            "via `GRANT app_role TO user_a, user_b`), and IAM DB Auth has a soft quota of ~200 new connections/sec per DB instance unless fronted "
            "by Amazon RDS Proxy."
        ),
        "followup_probe": (
            "If you adopt IAM Database Authentication without RDS Proxy on an Aurora cluster receiving 800 new Lambda connections/sec, "
            "what CPU bottleneck occurs on the PostgreSQL engine and how does RDS Proxy solve it?"
        ),
    },
    {
        "id": "AWS-21",
        "section": "aws_arch",
        "number": 21,
        "title": "Preventing Origin-Bypass Attacks Behind CloudFront + AWS WAF + Shield Advanced",
        "domain_tag": "Perimeter Security & DDoS",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A high-profile ticketing site sits behind Amazon CloudFront, AWS WAF (bot control & rate limiting), and AWS Shield "
            "Advanced, fronting an internet-facing Application Load Balancer (ALB) in `us-east-1`. During a scalper bot attack, "
            "attackers discovered the ALB's public IP/FQDN via historical DNS records and hammered the ALB directly at 180,000 RPS, "
            "completely bypassing CloudFront caching and CloudFront-attached AWS WAF rules."
        ),
        "options": [
            (
                "Configure the ALB Security Group to allow TCP 443 only from `0.0.0.0/0` and attach an ALB listener rule blocking "
                "the `User-Agent: python-requests` header."
            ),
            (
                "Restrict the ALB Security Group ingress exclusively to the AWS-managed CloudFront origin-facing Prefix List "
                "(`com.amazonaws.global.cloudfront.origin-facing`), enforce a rotating custom secret header (`X-Origin-Verify`) "
                "injected by CloudFront and validated in an ALB listener rule (rotating via Secrets Manager/Lambda), and enable "
                "Shield Advanced on CloudFront (or ALB with VPC Origin where supported)."
            ),
            (
                "Move the ALB into a private subnet with no Internet Gateway and point CloudFront's public origin DNS directly at "
                "the ALB's private `10.x.x.x` IP."
            ),
            (
                "Replace the ALB with an NLB and configure Route 53 DNSSEC so attackers cannot resolve the ALB's IP address."
            ),
        ],
        "correct_index": 1,
        "architect_answer": (
            "Correct option (index 1): Origin cloaking requires *defense-in-depth* at both L3/L4 and L7. First, locking the ALB's Security "
            "Group exclusively to the AWS-managed `com.amazonaws.global.cloudfront.origin-facing` Prefix List drops direct internet attacker "
            "packets at the VPC hypervisor before they ever reach the ALB. Second, because *any* other AWS customer's CloudFront distribution "
            "shares those same AWS CloudFront origin IPs, an attacker could point their own CloudFront distribution at your ALB IP unless you "
            "also validate a rotating cryptographic custom header (`X-Origin-Verify`) in an ALB listener rule (or use CloudFront VPC Origins "
            "to keep the ALB completely private inside the VPC!).\n\n"
            "Why other options fail:\n"
            "- Option 0 leaves the ALB wide open to the entire internet and uses trivial-to-spoof User-Agent filtering.\n"
            "- Option 2 fails because standard CloudFront public origins cannot route directly to `10.x.x.x` private VPC IPs without "
            "explicitly deploying the CloudFront VPC Origin feature.\n"
            "- Option 3 is a misconception: DNSSEC signs DNS responses to prevent spoofing; it does not hide public IP addresses or block direct IP connections."
        ),
        "tradeoffs": (
            "Note that the AWS CloudFront origin-facing managed prefix list consumes ~50–60 security group rules, so you may need a quota "
            "increase if combining with other SG rules (default 60 rules per SG). Alternatively, CloudFront VPC Origins removes the public IP "
            "from the ALB altogether, eliminating prefix-list management at the cost of being a newer architectural pattern to validate with compliance."
        ),
        "followup_probe": (
            "Why does allowing only the CloudFront AWS-managed Prefix List on your ALB Security Group still leave you vulnerable to WAF bypass "
            "if you omit the `X-Origin-Verify` header (or CloudFront VPC Origin)?"
        ),
    },
    {
        "id": "AWS-22",
        "section": "aws_arch",
        "number": 22,
        "title": "Enterprise FinOps Strategy: Savings Plans, Spot Diversification & Graviton Migration",
        "domain_tag": "FinOps & Cost Optimization",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "An enterprise spends $900,000/month on EC2, Fargate, and Lambda across 40 accounts: 60% is steady-state `x86_64` "
            "microservices on EKS (`m5`/`c5`) planning a 6-month migration to Graviton4 (`c8g`/`m8g`) and ECS Fargate; 25% is "
            "fault-tolerant batch rendering; and 15% is unpredictable daytime traffic bursts. Finance insists on 1-year commitments "
            "only (no 3-year lock-in) with zero risk of stranded commitments during the Graviton/Fargate migration."
        ),
        "options": [
            (
                "Purchase 1-year All-Upfront EC2 Instance Savings Plans covering 95% of current `m5`/`c5` spend to lock in the highest "
                "discount across the EKS fleet."
            ),
            (
                "Buy Standard Regional Reserved Instances for `m5.2xlarge` in `us-east-1` covering 85% of total compute spend."
            ),
            (
                "Cover the steady 55% baseline with 1-year **Compute Savings Plans** (portable across EC2 x86 -> Graviton4 `c8g`/`m8g`, "
                "Fargate, and Lambda, and across regions), run the 25% fault-tolerant batch on diversified EC2 **Spot** (`price-capacity-optimized`) "
                "across >=6 instance families/AZs, and handle the 15% daytime bursts with On-Demand/Spot."
            ),
            (
                "Convert 100% of steady-state EKS production microservices and stateful databases to EC2 Spot Instances with 1-year "
                "Convertible Reserved Instances as backup."
            ),
        ],
        "correct_index": 2,
        "architect_answer": (
            "Correct option (index 2): EC2 Instance Savings Plans and Standard RIs lock you into a specific instance family (e.g., `c5`) "
            "and region, which would become **stranded waste** as soon as the team migrates from `c5`/`m5` to Graviton4 (`c8g`/`m8g`) or "
            "Fargate! **Compute Savings Plans** automatically float across instance families (`c5` -> `c8g`), OSs, regions, EC2, Fargate, "
            "and Lambda—protecting the 6-month modernization roadmap while delivering ~30–40% 1-year savings. Sizing the commitment at ~55% "
            "(below the 60% valley) prevents over-commitment during weekend troughs, while diversified Spot (`price-capacity-optimized`) cuts "
            "the 25% batch bill by 60–80%.\n\n"
            "Why other options fail:\n"
            "- Option 0 locks the company into `m5`/`c5` families, creating hundreds of thousands in stranded Savings Plan spend when migrating "
            "to Graviton4 and Fargate, and 95% coverage over-commits into the Spot/burst tiers.\n"
            "- Option 1 locks into `m5` x86 EC2 only (cannot cover Fargate, Lambda, or Graviton) and over-commits at 85%.\n"
            "- Option 3 violates reliability by placing stateful databases and steady baseline services onto interruptible Spot capacity."
        ),
        "tradeoffs": (
            "Compute Savings Plans yield roughly 5–10% lower discount than EC2 Instance Savings Plans for the same term in exchange for full "
            "architectural agility across Graviton, Fargate, and Lambda. Graviton migration also requires multi-arch CI/CD builds (`linux/arm64`) "
            "and verifying native C/JNI/Go dependencies before flipping production traffic."
        ),
        "followup_probe": (
            "Why should the FinOps team purchase Compute Savings Plans inside dedicated non-compute or management payer accounts with "
            "discount sharing turned on—and when would you use `capacity-optimized` vs `price-capacity-optimized` for Spot?"
        ),
    },
    {
        "id": "AWS-23",
        "section": "aws_arch",
        "number": 23,
        "title": "Slashing $95k/Month Cross-AZ Data Transfer in Kafka/MSK & Distributed Caches",
        "domain_tag": "FinOps & High-Throughput Architecture",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A streaming telemetry platform runs a 15-broker Amazon MSK (Kafka) cluster across 3 AZs (`us-east-1a/b/c`) with "
            "Replication Factor=3 (`min.insync.replicas=2`) and 90 microservices on EKS consuming 1.8 PB/month from MSK and querying "
            "an ElastiCache Redis cluster. AWS Cost Explorer reveals $95,000/month in `DataTransfer-Regional-Bytes` ($0.01/GB out + "
            "$0.01/GB in = $0.02/GB round-trip across AZs) purely from consumers and microservices reading across AZ boundaries."
        ),
        "options": [
            (
                "Enable Kafka rack-aware follower fetching (`RackAwareReplicaSelector`) on MSK + client `client.rack` set to the "
                "consumer pod's AZ (`topology.kubernetes.io/zone`), enable Kubernetes Topology Aware Routing (`trafficDistribution: "
                "PreferClose`) for service-to-service traffic, and configure ElastiCache Read-from-Replica / AZ-local node affinity."
            ),
            (
                "Reduce MSK Replication Factor from 3 to 1 and place all 15 MSK brokers inside a single Availability Zone."
            ),
            (
                "Deploy a Transit Gateway between the 3 AZs inside the same VPC so intra-VPC cross-AZ traffic becomes free."
            ),
            (
                "Switch EKS worker nodes from `m6i` to `m7g` Graviton instances because Graviton instances waive inter-AZ data transfer fees."
            ),
        ],
        "correct_index": 0,
        "architect_answer": (
            "Correct option (index 0): Historically, Kafka consumers *always* fetched from the partition leader broker—meaning 67% of all "
            "consumer reads in a 3-AZ cluster crossed AZ boundaries at $0.02/GB! Enabling Kafka's **Follower Fetching** (`replica.selector.class = "
            "org.apache.kafka.common.replica.RackAwareReplicaSelector`) on MSK and injecting the pod's local AZ into `client.rack` lets "
            "consumers read from the *in-sync follower broker in the same AZ* ($0.00/GB intra-AZ data transfer) while preserving RF=3 multi-AZ "
            "durability. Pairing this with Kubernetes Topology Aware Routing (`PreferClose`) and AZ-local ElastiCache replica reads cuts "
            "cross-AZ read egress by ~60–67% ($55k–$65k/mo saved) without sacrificing multi-AZ resilience.\n\n"
            "Why other options fail:\n"
            "- Option 1 destroys durability and availability: RF=1 in a single AZ loses data on disk failure and goes completely down during any AZ event.\n"
            "- Option 2 is completely false: Transit Gateway adds $0.02/GB processing fees *on top of* cross-AZ costs and doesn't route intra-VPC traffic.\n"
            "- Option 3 is false: inter-AZ EC2 data transfer ($0.01/GB each way) applies identically to x86 and Graviton instances."
        ),
        "tradeoffs": (
            "Follower fetching adds slight replication lag (~few milliseconds) to consumer reads and increases network load if consumer groups "
            "are heavily skewed into one AZ (so pod distribution across the 3 AZs must remain balanced via `topologySpreadConstraints`). Also, "
            "producer-to-leader and leader-to-follower replication writes still incur unavoidable cross-AZ transfer for RF=3 durability."
        ),
        "followup_probe": (
            "What happens to consumer latency and cross-AZ costs if an AZ imbalance leaves 70% of your EKS consumer pods running in `us-east-1a` "
            "while MSK brokers are split 33/33/33 across `1a/1b/1c`?"
        ),
    },
    {
        "id": "AWS-24",
        "section": "aws_arch",
        "number": 24,
        "title": "PCI DSS 4.0 Cardholder Data Environment (CDE) Segmentation & Key Custody",
        "domain_tag": "Compliance & PCI DSS",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A payment processor must achieve PCI DSS 4.0 Level 1 certification while keeping 90% of its corporate SaaS engineering "
            "platform *out of PCI audit scope*. Currently, raw PANs (Primary Account Numbers) flow through the main shared EKS cluster "
            "and shared logging/OpenSearch pipelines. The QSA (Qualified Security Assessor) insists on strict network/account isolation, "
            "FIPS 140-3 Level 3 HSM-backed encryption for PIN/PAN key material, and zero raw PAN persistence in general application tiers."
        ),
        "options": [
            (
                "Keep everything in one production AWS account, tag CDE EKS pods with `pci=true`, and encrypt EBS volumes with the "
                "default `aws/ebs` KMS key."
            ),
            (
                "Create a dedicated PCI CDE AWS Account (isolated OU with strict SCPs, VPC without direct internet egress, PrivateLink-only "
                "ingress), terminate card ingestion in a minimal Tokenization Vault backed by **AWS Payment Cryptography** or **AWS CloudHSM** "
                "(FIPS 140-3 Level 3), and return irreversible surrogate tokens to the out-of-scope SaaS accounts."
            ),
            (
                "Store raw encrypted PANs inside S3 Standard in the main analytics account and rely on IAM Deny policies for non-PCI developers."
            ),
            (
                "Use AWS WAF regex rules to mask PAN digits in transit and run OpenSearch across the CDE and non-CDE accounts over a shared "
                "Transit Gateway full-mesh."
            ),
        ],
        "correct_index": 1,
        "architect_answer": (
            "Correct option (index 1): To keep 90% of your engineering platform out of PCI DSS 4.0 scope, you must create clean, provable "
            "segmentation: a dedicated **CDE AWS Account** under its own PCI OU with restrictive SCPs (blocking non-PCI services, public S3, "
            "and unauthorized IAM principals), isolated VPC with PrivateLink-only API exposure, and a tiny Tokenization Vault. Replacing raw "
            "PANs immediately at the edge with surrogate tokens removes every downstream EKS microservice, database, and OpenSearch log cluster "
            "from CDE scope. For FIPS 140-3 Level 3 key custody (required for PIN translation/payment HSM workloads vs standard KMS Level 2/3), "
            "**AWS Payment Cryptography** or **AWS CloudHSM** (or KMS Custom Key Store backed by CloudHSM) satisfies strict HSM custody.\n\n"
            "Why other options fail:\n"
            "- Option 0 drags the entire shared AWS account, EKS control plane, worker nodes, and developers into full PCI audit scope.\n"
            "- Option 2 keeps raw PANs in the analytics account—pulling the entire analytics account and S3 pipelines into PCI CDE scope.\n"
            "- Option 3 bridges CDE and non-CDE networks via full-mesh TGW and shared OpenSearch, exploding scope and violating segmentation."
        ),
        "tradeoffs": (
            "Dedicated CDE accounts add operational overhead (separate CI/CD runners, isolated CloudTrail/GuardDuty ingestion into a Security "
            "account with strict PAN-scrubbing, and CloudHSM multi-AZ cluster fees ~$1.45/hr per HSM vs serverless AWS Payment Cryptography)."
        ),
        "followup_probe": (
            "When an engineering microservice in the out-of-scope account logs an HTTP exception that accidentally prints a raw PAN inside "
            "CloudWatch Logs, how do you detect and prevent scope contamination automatically?"
        ),
    },
    {
        "id": "AWS-25",
        "section": "aws_arch",
        "number": 25,
        "title": "GDPR Schrems II Data Residency & EU-Only Cryptographic Control",
        "domain_tag": "Compliance & Data Residency",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A German healthcare-insurance SaaS must prove to BaFin and EU regulators under GDPR/Schrems II that PII/PHI for German "
            "citizens never leaves `eu-central-1` (Frankfurt), cannot be accessed in plaintext even via AWS support or cross-region "
            "replication mistakes, and that any global analytics in `us-east-1` operates strictly on irreversible anonymized aggregates."
        ),
        "options": [
            (
                "Deploy a CloudFront distribution with Lambda@Edge in US edge locations and store EU customer tables in DynamoDB "
                "Global Tables replicated to `us-east-1` for disaster recovery."
            ),
            (
                "Enforce an AWS Organizations Region-Deny SCP allowing only `eu-central-1` (and `eu-west-1` for EU-only DR) on EU "
                "OUs, keep all KMS keys in `eu-central-1` (or AWS KMS External Key Store `XKS` hosted in an EU-sovereign HSM for "
                "customer-held root keys), block cross-region S3 replication outside EU via SCP/RCP, and emit only k-anonymized/aggregated "
                "metrics (no PII/re-identifiable IDs) to US analytics."
            ),
            (
                "Enable AWS Control Tower in `us-east-1` and replicate EU CloudTrail logs and S3 buckets to `us-east-1` encrypted with "
                "default SSE-S3 AES-256 keys."
            ),
            (
                "Set `aws:RequestedRegion` in an IAM user policy only, while leaving global services like Route 53 and IAM unconstrained "
                "and storing backups in `us-west-2` Glacier Deep Archive."
            ),
        ],
        "correct_index": 1,
        "architect_answer": (
            "Correct option (index 1): Achieving auditable EU data residency requires preventive technical guardrails, not promises. "
            "An AWS Organizations SCP using `aws:RequestedRegion` `StringNotEquals` `[\"eu-central-1\", \"eu-west-1\"]` (with explicit "
            "exemptions for required global control-plane services like IAM, STS, Support, Route 53) blocks engineers from spinning up "
            "buckets or RDS replicas in US regions. Pair this with S3/KMS SCPs denying `s3:PutReplicationConfiguration` outside EU, and "
            "for maximum Schrems II assurance, use customer-managed KMS keys in `eu-central-1` or **AWS KMS External Key Store (XKS)** so "
            "key material resides outside AWS on an EU-jurisdiction HSM. Global analytics in `us-east-1` receives strictly anonymized aggregates "
            "with no direct or indirect identifiers.\n\n"
            "Why other options fail:\n"
            "- Option 0 replicates EU personal data straight into `us-east-1` via DynamoDB Global Tables and processes requests in US edge locations.\n"
            "- Option 2 centralizes EU CloudTrail/S3 data in `us-east-1`, directly violating EU residency.\n"
            "- Option 3 stores backups in `us-west-2` (US soil), directly violating GDPR residency."
        ),
        "tradeoffs": (
            "Using AWS KMS XKS introduces external network latency and availability coupling between AWS KMS and your EU-hosted HSM proxy "
            "(if your XKS proxy goes down, KMS `Decrypt` fails—requiring multi-AZ redundant XKS proxies and Envelope Data Key Caching). "
            "Also, the AWS Control Tower home region itself stores some metadata, so selecting `eu-central-1` as the Control Tower home region is critical."
        ),
        "followup_probe": (
            "If an EU customer exercises their GDPR 'Right to Erasure' (Article 17) across 10 TB of immutable Parquet files in an S3 data lake "
            "and 7 years of backups, how do you architect erasure without rewriting 10 TB daily?"
        ),
    },
    {
        "id": "AWS-26",
        "section": "aws_arch",
        "number": 26,
        "title": "HIPAA Architecture: BAA Scope, End-to-End Encryption & PHI Leak Prevention",
        "domain_tag": "Compliance & HIPAA",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A telemedicine startup processes patient ePHI (electronic Protected Health Information) across ECS, RDS Aurora, S3, and "
            "SQS. During a pre-audit readiness check, engineers discover three gaps: (1) an internal microservice uses Amazon SimpleDB "
            "for legacy session state, (2) developers accidentally logged patient names and SSNs in SQS attributes and ALB access logs, "
            "and (3) internal VPC service-to-service traffic between ALB and ECS runs over plaintext HTTP/80 inside the private subnet."
        ),
        "options": [
            (
                "Sign the AWS BAA and leave internal ALB-to-ECS traffic on HTTP/80 because AWS VPCs are logically isolated by Nitro."
            ),
            (
                "Keep SimpleDB since it is an AWS service, encrypt SQS with SSE-SQS, and manually grep CloudWatch Logs weekly for SSNs."
            ),
            (
                "Verify every AWS service handling ePHI is **HIPAA-eligible** under the signed AWS BAA (migrate off non-eligible SimpleDB "
                "to DynamoDB), enforce TLS 1.2+ end-to-end (ALB-to-ECS mTLS/HTTPS and KMS encryption on RDS/S3/SQS), strip PHI from "
                "URL query strings/SQS metadata attributes, and run Amazon Macie + CloudWatch Logs Data Protection to mask/alert on PHI leaks."
            ),
            (
                "Move the entire platform onto single-tenant EC2 Dedicated Hosts so HIPAA eligibility rules and BAA service lists no longer apply."
            ),
        ],
        "correct_index": 2,
        "architect_answer": (
            "Correct option (index 2): Under the AWS Business Associate Addendum (BAA), *only* designated **HIPAA-eligible services** may "
            "process, store, or transmit ePHI—SimpleDB is NOT HIPAA-eligible and must be replaced (e.g., DynamoDB). HIPAA Security Rule "
            "addressable/required encryption standards mandate encryption at rest (KMS on S3, Aurora, SQS, EBS) and encryption in transit "
            "end-to-end (ALB-to-target HTTPS/TLS 1.2+, avoiding plaintext HTTP even inside private VPCs). Crucially, SQS message attributes "
            "and URL query strings are often logged unencrypted in CloudTrail/ALB access logs/APM tools, so PHI must stay out of URLs and "
            "metadata—backed by automated **CloudWatch Logs Data Protection** (inline masking) and **Amazon Macie** on S3.\n\n"
            "Why other options fail:\n"
            "- Option 0 leaves plaintext ePHI traversing internal VPC hops (violating strict defense-in-depth / auditor end-to-end TLS expectations) "
            "and ignores the non-eligible SimpleDB and log-leak gaps.\n"
            "- Option 1 violates the AWS BAA by keeping ePHI/session tokens in a non-HIPAA-eligible service (SimpleDB) and relies on manual log grepping.\n"
            "- Option 3 is false: Dedicated Hosts do not exempt an account from BAA requirements or fix PHI leakage in logs/SQS."
        ),
        "tradeoffs": (
            "Enforcing TLS from ALB to ECS targets requires distributing/rotating internal certificates (via ACM Private CA or self-signed "
            "VPC certs since ALB doesn't validate backend cert chains natively—if strict backend verification is needed, use Envoy/service mesh "
            "or NLB passthrough). CloudWatch Logs Data Protection also adds per-GB log scanning fees."
        ),
        "followup_probe": (
            "If an SQS queue is encrypted with KMS, why does putting a patient's SSN inside an SQS `MessageAttribute` or DynamoDB primary key "
            "still create a subtle compliance risk?"
        ),
    },
    {
        "id": "AWS-27",
        "section": "aws_arch",
        "number": 27,
        "title": "Static Stability & Control-Plane Independence During IAM/EC2 Degradation",
        "domain_tag": "Well-Architected: Reliability",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A stock-market data feed serving 180,000 RPS suffered a 35-minute outage when a regional AWS control-plane incident "
            "degraded `ec2:RunInstances`, `autoscaling:*`, and `iam:CreateServiceLinkedRole` APIs. Although existing EC2 instances "
            "were healthy, the service crashed because (1) a scale-out trigger failed to launch new instances, (2) a Kubernetes operator "
            "tried calling `ec2:DescribeInstances` on the critical request path, and (3) a single unhealthy AZ caused the remaining two "
            "AZs to hit 110% CPU waiting for Auto Scaling."
        ),
        "options": [
            (
                "Design for **Static Stability**: pre-provision each AZ with sufficient headroom so N-1 AZs handle 100% peak load "
                "without invoking `ec2:RunInstances` during an AZ loss; eliminate all AWS control-plane API calls (`Describe*`, `Get*`, "
                "`List*`) from the request data plane; and replace dynamic scaling reliance with pre-warmed immutable capacity or "
                "data-plane-only health routing."
            ),
            (
                "Increase Auto Scaling cooldown timers from 300 seconds to 30 seconds and add exponential backoff retries on `ec2:DescribeInstances` "
                "inside the API handler."
            ),
            (
                "Enable AWS Auto Scaling Predictive Scaling so Auto Scaling invokes `ec2:RunInstances` every 60 seconds continuously."
            ),
            (
                "Run all instances on EC2 Spot Fleet with `lowestPrice` allocation so Auto Scaling pulls from deeper Spot pools during "
                "EC2 control-plane outages."
            ),
        ],
        "correct_index": 0,
        "architect_answer": (
            "Correct option (index 0): AWS Well-Architected Reliability Pillar emphasizes **Static Stability**—the principle that a system "
            "continues operating cleanly without needing to invoke AWS *control-plane* APIs (`RunInstances`, `AttachVolume`, `UpdateStack`, "
            "`DescribeInstances`) when a failure occurs. By sizing a 3-AZ fleet at ~60–65% max utilization per AZ (or 50% excess capacity), "
            "losing an entire AZ leaves the remaining 2 AZs able to absorb 100% of load immediately on the *data plane* alone. Equally critical, "
            "data-plane code must never depend on control-plane `Describe*` calls (which have lower rate limits and depend on regional control "
            "planes), relying instead on local configuration caches or data-plane health checks.\n\n"
            "Why other options fail:\n"
            "- Option 1 still depends on the broken EC2 control plane (`RunInstances` and `DescribeInstances`), causing retry storms and cascading timeouts.\n"
            "- Option 2 still fails whenever the EC2/Auto Scaling control plane is impaired.\n"
            "- Option 3 uses EC2 Spot Fleet, which *also* requires the EC2 control plane to launch replacement capacity and increases volatility."
        ),
        "tradeoffs": (
            "Static stability costs more than tight reactive auto-scaling (~33–50% extra baseline compute capacity to survive N-1 AZ loss "
            "with zero scale-out). Architects reserve strict static stability for Tier-0/Tier-1 revenue-critical services while letting Tier-2/3 "
            "workloads rely on dynamic scaling."
        ),
        "followup_probe": (
            "Give an example of how AWS S3, IAM STS, or Route 53 itself applies Static Stability, and how your application should handle "
            "STS `AssumeRole` if the regional STS control/signing endpoint experiences elevated error rates."
        ),
    },
    {
        "id": "AWS-28",
        "section": "aws_arch",
        "number": 28,
        "title": "Progressive Canary Deployments with Automated Metric-Driven Rollback",
        "domain_tag": "Well-Architected: Operational Excellence",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "An e-commerce checkout team deploys 18 times/day to ECS Fargate behind an ALB. Twice this month, bad releases passed "
            "unit/integration tests and `/health` HTTP 200 checks, rolled out to 100% of tasks via ECS rolling update, and silently "
            "dropped checkout conversion by 40% (5xx errors on `POST /pay` only) for 28 minutes before on-call engineers noticed and "
            "manually reverted in GitHub."
        ),
        "options": [
            (
                "Keep ECS rolling deployments at `minimumHealthyPercent=100, maximumPercent=200` and reduce the ALB health check "
                "interval from 30 seconds to 5 seconds."
            ),
            (
                "Mandate manual Change Advisory Board (CAB) approval every Tuesday at 02:00 UTC and freeze deployments to once per week."
            ),
            (
                "Switch to ECS Blue/Green with all-at-once 100% traffic cutover and wait 60 minutes before terminating the Blue task set."
            ),
            (
                "Adopt **AWS CodeDeploy ECS Canary/Linear deployments** (e.g., `Canary10Percent15Minutes` shifting 10% traffic to Green "
                "test/prod listener rules) wired to **CloudWatch Composite Alarms** monitoring business & golden metrics (`POST /pay` 5xx "
                "rate, p99 latency, and custom checkout-success-rate EMF metric) to trigger **automatic sub-minute rollback**."
            ),
        ],
        "correct_index": 3,
        "architect_answer": (
            "Correct option (index 3): Shallow `/health` endpoints never catch business-logic regressions on `POST /pay`. CodeDeploy "
            "progressive canary traffic shifting (e.g., 10% for 10–15 minutes before advancing to 100%) limits blast radius to 10% of "
            "requests during bake time. Wiring CodeDeploy's `AutoRollbackConfiguration` directly to **CloudWatch Composite Alarms** evaluating "
            "real golden signals (ALB `HTTPCode_Target_5XX_Count`, p99 `TargetResponseTime`, and Embedded Metric Format `CheckoutSuccessRate`) "
            "reverts traffic back to the intact Blue target group in seconds with zero human intervention.\n\n"
            "Why other options fail:\n"
            "- Option 0 still routes 100% of traffic through the broken release because `/health` returns 200 OK.\n"
            "- Option 1 destroys deployment velocity (18/day -> 1/week), creating huge risky batch deployments without fixing blast radius or auto-rollback.\n"
            "- Option 2 shifts 100% of users onto the broken Green environment immediately, still causing a full outage."
        ),
        "tradeoffs": (
            "Canary deployments lengthen total CI/CD pipeline duration by the bake period (e.g., 15 minutes), temporarily run Blue + Green "
            "side-by-side (slight compute overlap cost), and require backward/forward-compatible DB schema migrations (expand-and-contract "
            "pattern) so Blue and Green code versions coexist safely."
        ),
        "followup_probe": (
            "Why can a 10% canary miss a low-volume critical bug during off-peak hours (e.g., 2 checkout errors out of 10 requests), and "
            "how do you configure CloudWatch alarms (`TreatMissingData`, `DatapointsToAlarm`) to avoid false rollbacks or missed regressions?"
        ),
    },
    {
        "id": "AWS-29",
        "section": "aws_arch",
        "number": 29,
        "title": "Sustainability & Carbon Footprint Optimization for High-Scale ML & Data Platforms",
        "domain_tag": "Well-Architected: Sustainability",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "An ESG-committed media company runs 650 `c5.4xlarge` EC2 instances at 14% average CPU utilization 24/7, stores 18 PB of "
            "uncompressed raw video logs in S3 Standard forever (92% never accessed after 14 days), and processes batch transcoding "
            "in `us-east-1` regardless of grid carbon intensity. The board set a 2027 target to cut cloud carbon emissions (MTCO2e) "
            "and energy consumption by >=60% without degrading SLAs."
        ),
        "options": [
            (
                "Keep the 650 `c5.4xlarge` instances running at 14% utilization and purchase Carbon Offset credits inside AWS Billing."
            ),
            (
                "Right-size and migrate workloads to **AWS Graviton4/3** (`c7g`/`c8g`, up to 60% less energy per unit of compute), "
                "increase utilization via Karpenter bin-packing & auto-scaling to zero off-hours, apply **S3 Lifecycle / Intelligent-Tiering** "
                "plus Zstd/Parquet compression on the 18 PB archive, and schedule flexible batch transcoding in AWS regions powered by "
                "higher renewable-energy grids (`eu-north-1` / `ca-central-1` / `us-west-2`)."
            ),
            (
                "Convert all 650 `c5.4xlarge` instances to `c5.24xlarge` bare-metal instances running at 4% utilization to reduce server count."
            ),
            (
                "Move the 18 PB of S3 Standard data into EBS `gp3` volumes attached to EC2 instances because EBS uses SSDs instead of HDDs."
            ),
        ],
        "correct_index": 1,
        "architect_answer": (
            "Correct option (index 1): The AWS Well-Architected Sustainability Pillar focuses on maximizing utilization and minimizing "
            "provisioned resources per unit of business output: (1) Graviton3/4 processors use up to 60% less energy for the same performance "
            "than comparable x86 instances; (2) bin-packing 14%-utilized fleets via Karpenter/ASG + shutting down non-prod off-hours eliminates "
            "massive idle server power draw; (3) compressing 18 PB and tiering cold data (92% untouched after 14 days) to Glacier Instant/Flexible "
            "Retrieval avoids unnecessary spinning storage/replication energy; and (4) shifting batch jobs (where data residency allows) to "
            "hydro/wind-heavy AWS regions (`eu-north-1`, `us-west-2`, `ca-central-1`) lowers Scope 2/3 MTCO2e directly.\n\n"
            "Why other options fail:\n"
            "- Option 0 does not reduce actual energy consumption or embodied hardware waste.\n"
            "- Option 2 keeps massive idle compute running at 4% utilization.\n"
            "- Option 3 dramatically increases cost, limits durability, and increases provisioned SSD hardware footprint vs. multi-tenant S3 Glacier."
        ),
        "tradeoffs": (
            "Moving batch transcoding to a greener region (`us-west-2` or `eu-north-1`) only helps sustainability if cross-region transfer "
            "of raw 18 PB video doesn't negate compute savings—ideally ingest/transcode happens directly in the green region where data originates. "
            "Also, S3 Glacier tiers introduce minimum storage duration charges (90–180 days) and retrieval latency."
        ),
        "followup_probe": (
            "How do you verify using the AWS Customer Carbon Footprint Tool (CCFT) and internal proxy metrics (e.g., vCPU-hours per 1M "
            "transcoded minutes) that your architectural changes actually lowered emissions rather than just shifting spend?"
        ),
    },
    {
        "id": "AWS-30",
        "section": "aws_arch",
        "number": 30,
        "title": "S3 at 120,000 GET/s & 40,000 PUT/s: KMS Bottlenecks & S3 Express One Zone",
        "domain_tag": "Storage & High-Throughput S3",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A genomic AI training cluster of 2,000 GPUs reads 120,000 small objects/sec and writes 40,000 checkpoints/sec to S3 "
            "encrypted with SSE-KMS. Two issues appear: (1) S3 returns `503 Slow Down` bursts during initial ramp-up on a single "
            "`/train-run-99/` prefix, and (2) even after spreading prefixes, GPU utilization stalls at 48% due to 15–40 ms S3 object "
            "TTFB (time-to-first-byte) latency and KMS `503` throttling at 160,000 combined KMS calls/sec."
        ),
        "options": [
            (
                "Prepend a 4-character hex hash in front of every S3 key on S3 Standard and disable all encryption to eliminate KMS "
                "throttling."
            ),
            (
                "Enable S3 Transfer Acceleration across CloudFront edge locations for the in-VPC GPU cluster."
            ),
            (
                "Move the hot AI training/checkpoint dataset into an **S3 Express One Zone** directory bucket in the same AZ as the "
                "GPU cluster (single-digit-millisecond latency, 200k+ req/s scaling out-of-the-box without prefix partitioning), and "
                "use **S3 Bucket Keys** (or SSE-S3 where policy permits) on S3 Standard buckets to slash KMS API calls by >99%."
            ),
            (
                "Enable S3 Versioning and Cross-Region Replication on the checkpoint bucket to double available read partitions."
            ),
        ],
        "correct_index": 2,
        "architect_answer": (
            "Correct option (index 2): S3 Standard supports 3,500 PUT and 5,500 GET req/s *per partitioned prefix*, taking time to auto-split "
            "partitions during sudden 0->160k req/s spikes (triggering `503 Slow Down`), and still exhibits 10–40 ms TTFB plus a massive "
            "160k/s KMS request storm if SSE-KMS is used without Bucket Keys. **S3 Express One Zone** directory buckets co-located in the "
            "GPU compute AZ deliver consistent single-digit millisecond latency (up to 10x faster than S3 Standard) and support hundreds of "
            "thousands of requests/sec immediately without prefix warming. For S3 Standard buckets requiring SSE-KMS, enabling **S3 Bucket Keys** "
            "caches short-lived bucket-level keys inside S3, cutting KMS API calls by ~99%.\n\n"
            "Why other options fail:\n"
            "- Option 0 violates security mandates by disabling encryption, and S3 Standard still cannot hit single-digit ms GPU training latency.\n"
            "- Option 1 routes intra-AZ traffic out through CloudFront edge POPs—increasing latency and cost rather than reducing it.\n"
            "- Option 3 adds replication overhead and does not double read throughput on the primary bucket."
        ),
        "tradeoffs": (
            "S3 Express One Zone stores data in a *single Availability Zone* (99.95% availability SLA, lower resilience to AZ loss than "
            "3-AZ S3 Standard) and bills ~7x higher storage $/GB ($0.16/GB vs $0.023/GB) while cutting request fees by 50%. Therefore, use it "
            "strictly as a hot ephemeral/training cache backed by S3 Standard as the durable system of record."
        ),
        "followup_probe": (
            "Because S3 Express One Zone is single-AZ, how do you protect your training run against losing 6 hours of GPU progress if that AZ "
            "suffers an outage?"
        ),
    },
    {
        "id": "AWS-31",
        "section": "aws_arch",
        "number": 31,
        "title": "Surviving 15,000 Lambda Invocations Hitting Aurora PostgreSQL Connection Limits",
        "domain_tag": "Databases & Serverless",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "An insurance claims API runs on AWS Lambda scaling to 15,000 concurrent executions during storm surges, connecting directly "
            "to an Aurora PostgreSQL `db.r6g.4xlarge` writer (`max_connections` ~3,400). During storms, Aurora crashes with `FATAL: "
            "remaining connection slots are reserved`, DB CPU spikes to 100% from TLS/process fork overhead, and after failing over "
            "to a reader, Lambda functions hold stale DNS connections to the demoted old writer for 3 minutes (`read-only transaction`)."
        ),
        "options": [
            (
                "Place **Amazon RDS Proxy** between the Lambdas and Aurora PostgreSQL to multiplex 15,000 Lambda connections onto "
                "a bounded warm DB connection pool, enforce IAM DB Authentication at the proxy, and cut Aurora failover detection "
                "time by up to 66% by bypassing stale DNS caches."
            ),
            (
                "Upgrade Aurora PostgreSQL to `db.r6g.16xlarge` and manually force `max_connections = 20000` in the DB Parameter Group."
            ),
            (
                "Add 5 Aurora Read Replicas and point Lambda write transactions (`INSERT`/`UPDATE`) at the Cluster Reader Endpoint."
            ),
            (
                "Set `pool.max = 1` inside each Lambda function and disable TCP keepalives so Aurora keeps all 15,000 sockets open indefinitely."
            ),
        ],
        "correct_index": 0,
        "architect_answer": (
            "Correct option (index 0): PostgreSQL forks an OS process (~5–10 MB RAM + context-switch overhead) per client connection; setting "
            "`max_connections=20000` starves shared buffers and crashes the DB under TLS handshake storms. **Amazon RDS Proxy** terminates "
            "15,000 short-lived/bursty Lambda TCP+TLS connections at a managed proxy tier and multiplexes queries onto a steady, warm pool of "
            "say 300–500 backend Aurora connections. Equally important, RDS Proxy continuously tracks Aurora cluster topology via internal "
            "metadata and drains/re-routes connections to the newly promoted writer within ~10–15 seconds—eliminating the 3-minute stale DNS "
            "`read-only transaction` outage.\n\n"
            "Why other options fail:\n"
            "- Option 1 still blows past safe PostgreSQL process limits (15k processes + TLS handshakes at 100% CPU) and doesn't fix failover DNS caching.\n"
            "- Option 2 fails immediately because Aurora Read Replicas are strictly read-only (`INSERT`/`UPDATE` throws an error).\n"
            "- Option 3 still creates 15,000 simultaneous connections (`15,000 * 1 = 15,000`) when 15,000 Lambdas run concurrently."
        ),
        "tradeoffs": (
            "RDS Proxy adds ~1–3 ms extra network hop and hourly per-vCPU billing aligned to the DB instance size. Also, certain session-level "
            "PostgreSQL features (`SET` session variables, advisory locks, prepared statements) cause **connection pinning** in RDS Proxy, "
            "reducing multiplexing efficiency if application code isn't written transactionally."
        ),
        "followup_probe": (
            "You deploy RDS Proxy, yet CloudWatch shows `DatabaseConnectionsCurrentlyInSessionPinned` is at 98% and connection multiplexing "
            "stopped working. Which 3 common SQL/ORM patterns cause pinning in PostgreSQL, and how do you fix them?"
        ),
    },
    {
        "id": "AWS-32",
        "section": "aws_arch",
        "number": 32,
        "title": "ElastiCache Redis Hot-Key Saturation & Cache Stampede (Thundering Herd)",
        "domain_tag": "Caching & Performance",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A live sports-betting app uses a 6-shard Amazon ElastiCache for Redis (Cluster Mode Enabled) cluster serving 350,000 ops/sec. "
            "Whenever a major goal occurs, 95% of traffic hits a single key (`match:9912:odds`) on Shard 3, driving Shard 3's single-threaded "
            "Redis engine CPU to 100% (`p99 = 900 ms`) while Shards 1, 2, 4, 5, 6 sit at 8% CPU. Worse, when that key's 30-second TTL "
            "expires, 4,000 app pods miss cache simultaneously and stampede the backing Aurora database."
        ),
        "options": [
            (
                "Add 6 more shards to the ElastiCache Redis cluster (total 12 shards) so Redis automatically splits `match:9912:odds` "
                "across all 12 primary shards."
            ),
            (
                "Switch from Redis Cluster Mode Enabled to Cluster Mode Disabled and set the key TTL to 1 second."
            ),
            (
                "Disable Redis persistence (AOF/RDB) and force all 4,000 app pods to issue `KEYS *` before reading `match:9912:odds`."
            ),
            (
                "Split the hot key across all shards using **key salting** (`match:9912:odds#{0..15}` written in parallel or read randomly) "
                "plus **ElastiCache read replicas** with `READFROM=REPLICA`, combine with short-TTL **in-process L1 caching** (e.g., 1–2 s), "
                "and prevent stampedes via **probabilistic early expiration (XFetch)** or **write-through** updates."
            ),
        ],
        "correct_index": 3,
        "architect_answer": (
            "Correct option (index 3): In Redis Cluster Mode Enabled, a single key maps deterministically via `CRC16(key) % 16384` to "
            "*exactly one* hash slot on *one* primary shard—adding more shards never splits a single hot key! Fixing hot-key saturation "
            "requires: (1) **Key Salting** (`match:9912:odds#0`..`#15`), distributing reads across all 6 primary shards (and their read replicas "
            "via `READFROM=REPLICA`), and/or (2) a tiny 1-second **in-process L1 cache** inside the 4,000 app pods (absorbing 99% of reads locally). "
            "Fixing the TTL expiration stampede requires either **write-through / async background refresh** (no hard expiry miss on hot keys) "
            "or **probabilistic early expiration / single-flight coalescing** so only one worker refreshes the key before TTL=0.\n\n"
            "Why other options fail:\n"
            "- Option 0 misunderstands Redis hash-slot sharding: a single key still hashes to 1 slot on 1 shard even in a 100-shard cluster.\n"
            "- Option 1 funnels *all* keys onto a single primary node and increases stampede frequency by 30x (1-second TTL).\n"
            "- Option 2 is catastrophic: `KEYS *` is an O(N) blocking command that freezes the single-threaded Redis event loop."
        ),
        "tradeoffs": (
            "Key salting multiplies write work by N (16 salted keys must be updated on odds changes, or updated via Redis Lua/pipeline), "
            "and L1 in-process caching introduces up to 1–2 seconds of stale odds between pods—requiring careful business sign-off on staleness bounds."
        ),
        "followup_probe": (
            "If you use ElastiCache Valkey / Redis with Client-Side Caching (`CLIENT TRACKING`), how does it improve upon blind 2-second L1 "
            "TTL caching for odds updates, and what network overhead must you watch out for at 4,000 app pods?"
        ),
    },
    {
        "id": "AWS-33",
        "section": "aws_arch",
        "number": 33,
        "title": "Enterprise Hybrid DNS Across 50 VPCs and On-Premises Active Directory",
        "domain_tag": "Hybrid Networking & DNS",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A manufacturing enterprise connects 50 AWS workload VPCs (attached to a central Transit Gateway) to two on-premises data "
            "centers over redundant Direct Connect links. Workloads in all 50 VPCs must resolve internal `corp.internal` Active Directory "
            "zones hosted on-prem, AND on-prem servers must resolve AWS PrivateLink and Route 53 Private Hosted Zones (`aws.internal`). "
            "Deploying DNS forwarders inside every single VPC would create 100+ EC2 forwarders to patch and monitor."
        ),
        "options": [
            (
                "Create a Route 53 Public Hosted Zone for `corp.internal` and `aws.internal` so both VPCs and on-prem resolve them "
                "over the public internet."
            ),
            (
                "Deploy a centralized **Shared Network Services VPC** containing one **Route 53 Resolver Inbound Endpoint** and one "
                "**Outbound Endpoint**, share a single set of **Resolver Forwarding Rules** (`corp.internal` -> on-prem DNS IPs) across "
                "all 50 VPCs via **AWS RAM (Resource Access Manager)**, and associate all Private Hosted Zones with the Shared Services VPC."
            ),
            (
                "Run Bind9 DNS EC2 instances in all 50 VPCs and update DHCP Option Sets on every VPC to point to those EC2 IPs."
            ),
            (
                "Enable VPC DNS Hostnames in all 50 VPCs; AWS automatically forwards `.internal` DNS queries across Transit Gateway to "
                "on-premises Active Directory."
            ),
        ],
        "correct_index": 1,
        "architect_answer": (
            "Correct option (index 1): The AWS Hub-and-Spoke Centralized Hybrid DNS architecture places managed **Route 53 Resolver Inbound "
            "and Outbound Endpoints** (multi-AZ ENIs) strictly in a single Shared Network Services VPC. Via **AWS RAM**, Route 53 Resolver "
            "Forwarding Rules are shared centrally with all 50 workload VPCs—so any EC2/ECS/Lambda querying `corp.internal` hits its native "
            "VPC `.2` resolver, which seamlessly forwards via the central Outbound Endpoint over Direct Connect without deploying a single "
            "EC2 DNS server. Conversely, on-prem AD DNS forwards `aws.internal` to the central Inbound Endpoint, which resolves all associated "
            "Route 53 Private Hosted Zones.\n\n"
            "Why other options fail:\n"
            "- Option 0 leaks internal corporate topology and PrivateLink endpoint names onto the public internet and fails for private IPs.\n"
            "- Option 2 creates massive operational toil (100+ self-managed Bind9 servers across 50 VPCs) and loses native `.2` resolver resilience.\n"
            "- Option 3 is false: VPC `.2` resolvers have zero automatic visibility into on-prem AD DNS without Route 53 Resolver Outbound Rules."
        ),
        "tradeoffs": (
            "Route 53 Resolver endpoints cost ~$0.125/hr per ENI (~$180/mo per HA pair of 2 ENIs) plus per-million query fees—negligible at "
            "enterprise scale compared to managing 100 EC2 instances. Note that every Private Hosted Zone must still be associated with the "
            "central Inbound Resolver VPC (automated via Lambda/EventBridge on PHZ creation) so on-prem servers can resolve them."
        ),
        "followup_probe": (
            "What happens if an on-premises server resolves a PrivateLink Interface Endpoint name (`vpce-xxx.s3.us-east-1.vpce.amazonaws.com`) "
            "via your Inbound Endpoint—does it work if the Inbound Endpoint VPC has a different S3 endpoint than the spoke VPC?"
        ),
    },
    {
        "id": "AWS-34",
        "section": "aws_arch",
        "number": 34,
        "title": "High-Resiliency Direct Connect Design & Avoiding Hidden Single Points of Failure",
        "domain_tag": "Hybrid Networking & Direct Connect",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A trading clearinghouse connects its Chicago data center to `us-east-1` over two 10 Gbps AWS Direct Connect circuits "
            "to support 8 Gbps steady replication and sub-15 ms latency. An audit uncovered a hidden catastrophe: both 10 Gbps circuits "
            "terminate in the *same* Direct Connect Location (`Equinix CH1`) on the same customer router, and the backup is a single "
            "1.25 Gbps IPSec VPN tunnel—meaning a single Equinix CH1 facility power event or BGP hold-timer wait (90s) breaks SLA."
        ),
        "options": [
            (
                "Keep both circuits in `Equinix CH1` and enable Link Aggregation Group (LAG) across them to achieve 20 Gbps and instant "
                "location-level redundancy."
            ),
            (
                "Replace both 10 Gbps Direct Connect circuits with 10 parallel Site-to-Site IPSec VPN tunnels over public broadband."
            ),
            (
                "Deploy **Maximum Resiliency** Direct Connect architecture: four connections across **two physically separate Direct Connect "
                "Locations** (e.g., two circuits in Chicago CH1 and two in a geographically diverse DX location) terminating on redundant "
                "on-prem routers, enable **BFD (Bidirectional Forwarding Detection)** on BGP for sub-second link failure detection, and "
                "enable **MACsec** for L2 wire-speed encryption."
            ),
            (
                "Set BGP Keepalive to 60 seconds and Hold Time to 180 seconds on the Direct Connect Virtual Interfaces to prevent route flapping."
            ),
        ],
        "correct_index": 2,
        "architect_answer": (
            "Correct option (index 2): A true **99.99% Direct Connect SLA (Maximum Resiliency)** requires at least two connections in each of "
            "**two geographically diverse Direct Connect Locations** terminating on independent customer routers—eliminating single-facility, "
            "single-fiber-path, and single-router SPOFs. A 1.25 Gbps VPN backup cannot carry 8 Gbps of replication anyway! Furthermore, default "
            "BGP Hold Timers (90s) cause 90-second blackholes on silent optical failures; enabling **BFD** cuts BGP reconvergence to sub-second "
            "intervals, while **MACsec** provides 10/100 Gbps line-rate L2 encryption without VPN throughput ceilings.\n\n"
            "Why other options fail:\n"
            "- Option 0 puts all eggs in one basket: a LAG *cannot* span multiple Direct Connect Locations, so an `Equinix CH1` outage kills 100% of connectivity.\n"
            "- Option 1 fails AWS Direct Connect SLA/determinism: public internet VPN introduces jitter, packet loss, and 1.25 Gbps per-tunnel caps (even ECMP across 10 tunnels cannot match DX line determinism).\n"
            "- Option 3 *increases* failover blackhole duration to 3 full minutes (180 seconds) instead of failing over fast."
        ),
        "tradeoffs": (
            "Maximum Resiliency (4 circuits across 2 DX locations) doubles port and telecom cross-connect spend and requires careful ECMP/AS-Path "
            "prepending design to avoid asymmetric routing across stateful on-prem firewalls. MACsec requires 10G/100G Dedicated Connections "
            "(not Hosted Connections)."
        ),
        "followup_probe": (
            "If you connect two geographically separate DX locations to a Direct Connect Gateway attached to Transit Gateway, how do you "
            "avoid asymmetric routing issues if your on-premises side uses stateful firewalls?"
        ),
    },
    {
        "id": "AWS-35",
        "section": "aws_arch",
        "number": 35,
        "title": "Centralized East-West & Egress Inspection Without Breaking Symmetric Routing",
        "domain_tag": "Network Security & GWLB",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "InfoSec mandates deep L7 TLS-SNI and Suricata IDS/IPS inspection for all east-west traffic between 30 spoke VPCs and "
            "all internet egress traffic. The team attached a centralized Inspection VPC with stateful third-party firewall appliances "
            "across 3 AZs to AWS Transit Gateway. Immediately after cutover, 66% of cross-VPC TCP flows stalled after the SYN-ACK "
            "because return packets entered a *different* AZ's firewall appliance than the outbound SYN."
        ),
        "options": [
            (
                "Enable **Transit Gateway Appliance Mode** on the Inspection VPC attachment, AND place the stateful firewall appliances "
                "behind an **AWS Gateway Load Balancer (GWLB)** using GENEVE encapsulation (`UDP 6081`) with GWLB Endpoints (`gwlbe`) "
                "so bidirectional 5-tuple flows always hit the exact same firewall appliance in the exact same AZ."
            ),
            (
                "Disable stateful packet inspection on all firewalls and switch to stateless Security Group rules only."
            ),
            (
                "Force all 30 spoke VPCs to deploy workloads in `us-east-1a` only so traffic never crosses Availability Zones."
            ),
            (
                "Replace the Transit Gateway with an Application Load Balancer between all 30 spoke VPCs."
            ),
        ],
        "correct_index": 0,
        "architect_answer": (
            "Correct option (index 0): By default, AWS Transit Gateway keeps traffic inside the source AZ as long as possible—meaning a packet "
            "from Spoke A (`az1`) -> Inspection (`az1`) -> Spoke B (`az2`) returns via Spoke B (`az2`) -> Inspection (`az2`) -> Spoke A (`az1`), "
            "hitting *two different* stateful firewall instances in `az1` and `az2` and causing asymmetric-routing TCP drops! Enabling **TGW "
            "Appliance Mode** (`appliance-mode-support=enable`) ensures TGW hashes the 5-tuple to pin *both* directions of a flow to the *same* "
            "Inspection AZ. Inside the Inspection VPC, **Gateway Load Balancer (GWLB)** uses GENEVE (`UDP 6081`) stickiness across its firewall "
            "target group so both forward and return packets hit the exact same healthy firewall appliance, while supporting transparent auto-scaling.\n\n"
            "Why other options fail:\n"
            "- Option 1 violates InfoSec's deep L7 IDS/IPS inspection mandate.\n"
            "- Option 2 destroys multi-AZ high availability across 30 production VPCs.\n"
            "- Option 3 is architecturally impossible for arbitrary east-west TCP/UDP/DB traffic across 30 VPCs."
        ),
        "tradeoffs": (
            "TGW Appliance Mode intentionally introduces a cross-AZ hop when Spoke A (`az1`) talks to Spoke B (`az2`) via an Inspection AZ "
            "selected by flow hash (incurring TGW processing + slight latency), and GWLB appliances must support GENEVE encapsulation (`UDP 6081`) "
            "(or use **AWS Network Firewall**, which wraps GWLB natively under the hood)."
        ),
        "followup_probe": (
            "If you choose AWS Network Firewall instead of third-party appliances behind GWLB, do you still need Transit Gateway Appliance Mode "
            "enabled on the Inspection VPC attachment—and why?"
        ),
    },
    {
        "id": "AWS-36",
        "section": "aws_arch",
        "number": 36,
        "title": "API Gateway Lambda Authorizer Cache Pitfall & Private API Endpoint Lockout",
        "domain_tag": "API Design & Security",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "An internal B2B platform exposes an Amazon API Gateway REST API (`Private` endpoint type via Interface VPC Endpoint) "
            "using a Lambda Authorizer (TOKEN mode) with `authorizerResultTtlInSeconds = 300`. Two production incidents occurred: "
            "(1) when Tenant A sent an `Authorization` token for `/orders` (denied) and then immediately sent the *same* token for "
            "`/catalog` (allowed), API Gateway returned `403 Forbidden` for 5 minutes; and (2) another team in the same VPC could "
            "invoke a *different* account's public API Gateway directly through the shared VPC Endpoint."
        ),
        "options": [
            (
                "Set `authorizerResultTtlInSeconds = 0` on the Lambda Authorizer and remove the VPC Endpoint Resource Policy."
            ),
            (
                "Switch from Private API Gateway to an Edge-Optimized API Gateway so VPC endpoints are not needed."
            ),
            (
                "Hardcode `Resource: \"*\"` in the Lambda Authorizer IAM response and keep `authorizerResultTtlInSeconds = 3600` for "
                "every endpoint without checking scopes."
            ),
            (
                "In the TOKEN Lambda Authorizer, return an IAM policy covering *all* allowed route ARNs (`arn:aws:execute-api:...:/*/*/*` "
                "or explicit list of permitted stage/method/paths for that token) rather than just `event.methodArn` (or switch to REQUEST "
                "authorizer keyed on `methodArn` + `Authorization`), and lock down both the **API Gateway Resource Policy** (`aws:SourceVpce`) "
                "and the **VPC Endpoint Policy** (`aws:PrincipalOrgID` / specific API IDs)."
            ),
        ],
        "correct_index": 3,
        "architect_answer": (
            "Correct option (index 3): This is the #1 API Gateway Lambda Authorizer production bug: a **TOKEN Authorizer** caches the returned "
            "IAM policy keyed *strictly by the `Authorization` header string* for `300` seconds—ignoring which URL path was requested! If the "
            "authorizer constructs `Deny` or `Allow` using only `event.methodArn` (e.g., `GET/orders`), that narrow policy gets cached for *all* "
            "routes (`/catalog`) for 5 minutes. Fixing it requires returning a broad IAM policy enumerating all permitted methods/paths for that "
            "token (or using a **REQUEST Authorizer** whose cache key includes `$context.routeKey` / `methodArn` or Cognito/JWT Authorizer). "
            "Meanwhile, locking the **VPC Endpoint Policy** to specific `execute-api` ARNs (`aws:ResourceOrgID`) prevents lateral exfiltration or "
            "shadow-API calls out of the VPC.\n\n"
            "Why other options fail:\n"
            "- Option 0 removes caching (invoking Lambda on *every* single API call, exploding Lambda cost/latency and hitting concurrency limits) "
            "and leaves the VPC Endpoint completely open.\n"
            "- Option 1 exposes an internal Private API onto the public internet.\n"
            "- Option 2 grants `Allow *` blindly without enforcing path/method-level authorization scopes, creating a privilege bypass."
        ),
        "tradeoffs": (
            "Returning a multi-route policy from a TOKEN authorizer means you must respect the 8 KB IAM policy size limit (don't list 500 "
            "granular resource IDs; keep scopes coarse at service/verb level and enforce fine-grained object ownership inside the backend). "
            "Also, a 300-second cache means revoked tokens stay valid up to 5 minutes unless paired with an active revocation check."
        ),
        "followup_probe": (
            "How does an API Gateway Private VPC Endpoint (`execute-api`) behave with Private DNS enabled if a workload inside that same "
            "VPC needs to call an external partner's *public* Regional API Gateway URL?"
        ),
    },
    {
        "id": "AWS-37",
        "section": "aws_arch",
        "number": 37,
        "title": "Rescuing a 12% CloudFront Cache Hit Ratio & Origin Stampede",
        "domain_tag": "CDN & Edge Caching",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A global e-commerce storefront sits behind Amazon CloudFront fronting an ALB + EKS cluster. Even for static product "
            "catalog JSON and images, CloudFront Cache Hit Ratio (CHR) dropped to **12%**, hitting the origin ALB at 65,000 RPS and "
            "causing $140,000/month in CloudFront-to-origin egress + EKS compute costs. Investigation shows mobile apps attach unique "
            "`utm_click_id` / `_fbclid` query strings, browsers send 14 marketing cookies, and `Cache-Control` varies per regional edge."
        ),
        "options": [
            (
                "Configure CloudFront to forward `All` query strings, `All` cookies, and `All` viewer headers so origin EKS pods can "
                "compute personalized cache keys."
            ),
            (
                "Create a **CloudFront Cache Policy** that forwards only the exact cache-relevant query parameters (stripping `utm_*` / "
                "`fbclid` via Cache Policy or CloudFront Functions), sets Cookies = `None` and Headers = `None` (moving `Accept-Encoding` "
                "normalization automatically), and enable **CloudFront Origin Shield** in the origin region to collapse edge cache misses."
            ),
            (
                "Disable CloudFront caching completely (`CachingDisabled`) and rely on ALB HTTP/2 multiplexing to absorb the 65,000 RPS."
            ),
            (
                "Attach a Lambda@Edge function on `origin-response` for every single cached asset to manually re-upload HTML into S3."
            ),
        ],
        "correct_index": 1,
        "architect_answer": (
            "Correct option (index 1): CloudFront computes its cache key from every forwarded query string, cookie, and header. Forwarding "
            "`utm_click_id` or 14 marketing cookies fragments the cache into millions of unique 1-hit entries, collapsing CHR to 12%! "
            "By configuring a strict **Cache Policy** (whitelist *only* semantic keys like `currency` or `page`; ignore all marketing/tracking "
            "params and cookies; let CloudFront normalize `Accept-Encoding` gzip/br automatically) and normalizing URL casing/params in a "
            "sub-millisecond **CloudFront Function** on `viewer-request`, CHR typically jumps from 12% to >90–97%. Adding **CloudFront Origin "
            "Shield** in the origin's region introduces a centralized regional L2 caching layer that collapses misses from 400+ global edge POPs "
            "into a single origin request.\n\n"
            "Why other options fail:\n"
            "- Option 0 is the exact root cause of the 12% CHR—forwarding `All` cookies/query strings destroys cacheability.\n"
            "- Option 2 drops CHR to 0% and keeps the $140k/mo origin compute overload.\n"
            "- Option 3 uses heavyweight Lambda@Edge on every origin response instead of fixing the cache key, adding cost and latency."
        ),
        "tradeoffs": (
            "Origin Shield adds a tiny extra request fee (~$0.0075–$0.009 per 10,000 requests) and ~1–5 ms when a cold miss transits the "
            "regional Shield POP, which easily pays for itself when protecting expensive origin compute or dynamic catalog APIs. If the origin "
            "still needs marketing params/cookies for analytics, pass them via an **Origin Request Policy** (not the Cache Policy!) or async "
            "client beacons—though note Origin Request Policy headers only pass on cache misses."
        ),
        "followup_probe": (
            "What is the critical difference between a CloudFront **Cache Policy** and an **Origin Request Policy**, and when does an "
            "Origin Request Policy silently fail to deliver a cookie or header you expected at your origin?"
        ),
    },
    {
        "id": "AWS-38",
        "section": "aws_arch",
        "number": 38,
        "title": "AWS Organizations SCP Nuances: Root User, Service-Linked Roles & Explicit Allow Trap",
        "domain_tag": "Multi-Account Governance & SCPs",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A cloud platform architect replaced the default `FullAWSAccess` SCP on the `Production` OU with a custom allow-list SCP "
            "permitting only 14 approved AWS services (`ec2:*`, `s3:*`, `rds:*`, `ecs:*`, etc.). Immediately, three surprises occurred: "
            "(1) AWS Config and GuardDuty (using service-linked roles) kept running fine, (2) a forgotten **Management Account** admin role "
            "was unaffected, and (3) *every* IAM user and role in the Production accounts lost access to KMS, CloudWatch Logs, and STS "
            "`AssumeRole`, halting CI/CD."
        ),
        "options": [
            (
                "Leave `FullAWSAccess` detached and tell teams to grant `sts:*` and `logs:*` inside their IAM Role identity policies "
                "to override the SCP."
            ),
            (
                "Move the Production accounts into the Management Account so SCPs continue enforcing KMS and CloudWatch Logs cleanly."
            ),
            (
                "Adopt a **Deny-List SCP strategy** (keep `FullAWSAccess` attached and explicitly `Deny` disallowed regions/services/actions), "
                "or if using an Allow-List SCP, explicitly include mandatory baseline services (`sts:*`, `logs:*`, `kms:*`, `iam:*`, "
                "`cloudwatch:*`)—while recognizing that SCPs *never* restrict the Management Account or Service-Linked Roles."
            ),
            (
                "Attach the SCP directly to the Production accounts' IAM Roles instead of the OU so Service-Linked Roles are blocked too."
            ),
        ],
        "correct_index": 2,
        "architect_answer": (
            "Correct option (index 2): SCPs act as an *intersection filter* (not a grant): an action in a member account is only permitted "
            "if **both** the SCP allows it AND the identity/resource IAM policy allows it. Detaching `FullAWSAccess` and writing a narrow "
            "14-service allow-list inadvertently implicitly denies foundational services like `sts:*`, `logs:*`, and `kms:*`—and no IAM "
            "identity policy inside the account can override an SCP! Moreover, by AWS design, SCPs **never** apply to the Management Account "
            "or **AWS Service-Linked Roles** (which is why Config/GuardDuty kept working while member IAM roles broke). Therefore, AWS best "
            "practice is keeping `FullAWSAccess` attached and layering explicit `Deny` SCP guardrails (unless an explicit allow-list includes "
            "all core plumbing services).\n\n"
            "Why other options fail:\n"
            "- Option 0 fails fundamentally: IAM policies cannot override an implicit or explicit SCP deny.\n"
            "- Option 1 is an anti-pattern: never run production workloads inside the Organizations Management Account, precisely because SCPs "
            "do not govern it.\n"
            "- Option 3 is impossible: SCPs attach only to Organization Root, OUs, or AWS Accounts—never to individual IAM roles—and never restrict SLRs."
        ),
        "tradeoffs": (
            "An explicit Deny-list SCP approach is far safer operationally than an Allow-list (since AWS frequently introduces prerequisite "
            "sub-services/APIs), though Allow-lists are occasionally mandated by strict compliance teams—requiring continuous maintenance of "
            "a baseline-services list and 20 KB SCP size limits (max 5 SCPs per OU/account)."
        ),
        "followup_probe": (
            "If an SCP explicitly denies `s3:DeleteBucket` across an OU, does it block the member account's **Root User** from deleting "
            "an S3 bucket, and what about an external account's IAM role granted access via an S3 bucket policy?"
        ),
    },
    {
        "id": "AWS-39",
        "section": "aws_arch",
        "number": 39,
        "title": "DynamoDB GSI Throttling Backpressure & Hot Partition Key Design",
        "domain_tag": "NoSQL & DynamoDB",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A ride-hailing dispatch table in Amazon DynamoDB (`On-Demand` mode) stores trip events with partition key `city_id` "
            "(~40 cities total; New York City alone generates 4,500 writes/sec = 4.5 MB/s) and a Global Secondary Index (GSI) on "
            "`driver_status` (`AVAILABLE`, `BUSY`, `OFFLINE`). During Friday evening rush, `PutItem` and `UpdateItem` calls on the "
            "**base table** for unrelated small cities suddenly fail with `ProvisionedThroughputExceededException`, even though the "
            "table is in On-Demand mode."
        ),
        "options": [
            (
                "Fix the two partition-key bottlenecks: (1) change the base table partition key from low-cardinality `city_id` to high-cardinality "
                "`trip_id` (or write-sharded `city_id#0..N`) so writes never exceed the 1,000 WCU / 10 GB physical partition ceiling, and "
                "(2) eliminate the low-cardinality 3-value `driver_status` GSI (or make it a sparse index / compound key `city_id#bucket` + "
                "`driver_status` sort key) because **GSI throttling propagates backpressure to stall base-table writes**."
            ),
            (
                "Enable DynamoDB Accelerator (DAX) in front of the table because DAX absorbs `PutItem` write throttling and repairs "
                "GSI partition skew."
            ),
            (
                "Switch the DynamoDB table from On-Demand to Provisioned mode with 100,000 WCUs so `city_id=NYC` receives 100,000 WCUs "
                "on its single partition."
            ),
            (
                "Add a Local Secondary Index (LSI) on `driver_status` instead of a GSI to remove the 10 GB item collection limit and "
                "eliminate backpressure."
            ),
        ],
        "correct_index": 0,
        "architect_answer": (
            "Correct option (index 0): Two fatal DynamoDB laws collide here: (1) A single physical DynamoDB partition has a hard ceiling of "
            "**1,000 WCUs (1 KB/s) and 3,000 RCUs** regardless of On-Demand or Provisioned capacity—NYC at 4,500 writes/sec saturates one "
            "partition (~4.5x over the 1,000 WCU limit); (2) A GSI with only 3 distinct partition values (`AVAILABLE`, `BUSY`, `OFFLINE`) "
            "cramming all global writes into 3 physical GSI partitions throttles massively—and in DynamoDB, **when a GSI's write buffer fills "
            "up due to GSI throttling, DynamoDB applies backpressure and throttles writes to the ENTIRE base table**, impacting small cities "
            "too! Using high-cardinality `trip_id` or write-sharded keys + a sparse/high-cardinality GSI removes both bottlenecks.\n\n"
            "Why other options fail:\n"
            "- Option 1 fails because DAX is a read-through/write-through cache—it forwards writes synchronously to DynamoDB and does nothing for GSI throttling.\n"
            "- Option 2 misunderstands DynamoDB physical partitions: even with 100,000 table WCUs, a single partition key (`NYC`) maxes out at ~1,000 WCUs.\n"
            "- Option 3 is backwards: LSIs *impose* the 10 GB item collection limit per partition key (breaking `city_id` immediately) and share the base partition's WCUs."
        ),
        "tradeoffs": (
            "Write-sharding (`city_id#0..15`) spreads writes evenly across 16 partitions (unlocking 16,000 WCUs per city) at the cost of "
            "requiring fan-out scatter-gather queries across all 16 suffixes when reading city-wide listings (or maintaining a sparse index)."
        ),
        "followup_probe": (
            "Suppose `driver_status` must still be queried to find all `AVAILABLE` drivers in a geohash quickly. How do you design a sparse "
            "GSI in DynamoDB so `OFFLINE` and `BUSY` drivers consume zero GSI storage and zero GSI write capacity?"
        ),
    },
    {
        "id": "AWS-40",
        "section": "aws_arch",
        "number": 40,
        "title": "EKS Multi-Tenant Security: Pod Identity, Network Isolation & IMDS Hardening",
        "domain_tag": "Containers & EKS Security",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A fintech runs 35 microservices from different product squads inside a shared Amazon EKS cluster. During a penetration "
            "test, a compromised web-tier pod exploited an SSRF bug to query `http://169.254.169.254/latest/meta-data/iam/security-credentials/` "
            "and steal the EKS worker node's IAM role (`AmazonEKSWorkerNodePolicy` + S3 node logging access), and laterally scanned "
            "every internal pod across all namespaces because pod-to-pod traffic was unrestricted."
        ),
        "options": [
            (
                "Grant the EKS worker node IAM role `AdministratorAccess` and rely on Kubernetes RBAC `ClusterRole` rules to block SSRF "
                "calls to `169.254.169.254`."
            ),
            (
                "Keep IMDSv1 enabled so legacy SDKs continue working and deploy an AWS WAF on the external ALB only."
            ),
            (
                "Attach IAM policies directly to the EC2 instance profile with `Resource: *` conditioned on Kubernetes namespace labels."
            ),
            (
                "Enforce **IMDSv2 with `HttpPutResponseHopLimit=1`** on all worker node Launch Templates (blocking containers from reaching "
                "node IMDS over the bridge hop), adopt **EKS Pod Identity** (or IRSA) with strictly scoped per-pod IAM roles, and enforce "
                "default-deny **Kubernetes NetworkPolicies** (via VPC CNI native NetworkPolicy or Cilium) between namespaces."
            ),
        ],
        "correct_index": 3,
        "architect_answer": (
            "Correct option (index 3): Setting `HttpTokens=required` (IMDSv2) AND `HttpPutResponseHopLimit=1` on EKS worker nodes is the "
            "critical AWS defense: because pod network traffic passes through an extra Linux veth/bridge hop before reaching the host, "
            "a hop limit of `1` causes IMDS responses to drop TTL before reaching any container—completely preventing pods from stealing "
            "the worker node's EC2 IAM role (even without SSRF, any pod could otherwise curl IMDS!). Meanwhile, **EKS Pod Identity** "
            "(or IRSA) injects short-lived scoped STS credentials strictly per Kubernetes `ServiceAccount` via the node pod-identity agent/OIDC, "
            "and default-deny **NetworkPolicies** (supported natively in AWS VPC CNI >=1.14 without needing extra CNI overlays, or via Cilium) "
            "block lateral pod-to-pod scanning across namespaces.\n\n"
            "Why other options fail:\n"
            "- Option 0 makes the compromise catastrophic (`AdministratorAccess` stolen via SSRF), and Kubernetes RBAC only governs Kubernetes API calls—not pod HTTP traffic to IMDS.\n"
            "- Option 1 leaves IMDSv1 vulnerable to trivial single-GET SSRF credential theft.\n"
            "- Option 2 cannot enforce Kubernetes namespace isolation because EC2 instance profiles are shared identically across all pods on a host."
        ),
        "tradeoffs": (
            "With `HttpPutResponseHopLimit=1`, pods that legitimately need AWS credentials *must* migrate to EKS Pod Identity or IRSA (and "
            "any pod needing instance-metadata AZ/region info should receive it via Kubernetes Downward API/Node labels instead of IMDS). "
            "EKS Pod Identity simplifies cross-account role sharing vs IRSA by avoiding per-cluster OIDC trust-policy sprawl, though it requires "
            "the `eks-pod-identity-agent` DaemonSet."
        ),
        "followup_probe": (
            "Why does `HttpPutResponseHopLimit=2` (the AWS default on many EKS AMIs to accommodate container runtime setups) still leave your "
            "worker node IAM role exposed to pods, and what is the difference between EKS Pod Identity and IRSA when scaling to 50 EKS clusters?"
        ),
    },
    {
        "id": "AWS-41",
        "section": "aws_arch",
        "number": 41,
        "title": "Zero-Downtime 40 TB RDS-to-Aurora PostgreSQL Migration with CDC Validation",
        "domain_tag": "Data Migration & Databases",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A SaaS platform must migrate a live 40 TB self-managed PostgreSQL 13 database (`35,000 IOPS`, `12,000 writes/sec`) into "
            "Amazon Aurora PostgreSQL 16 across regions with **<= 5 minutes total write cutover downtime**, zero data loss, and "
            "verified row-level parity before switching application traffic."
        ),
        "options": [
            (
                "Run `pg_dump` over Direct Connect into S3 and run `pg_restore` into Aurora PostgreSQL while keeping the app offline "
                "until restore finishes."
            ),
            (
                "Use **AWS Database Migration Service (DMS)** in Full-Load + **CDC (Change Data Capture)** mode using `pglogical`/logical "
                "replication slots (with parallel table-load threads, dropped secondary indexes during full load, and DMS Data Validation "
                "enabled), verify replication lag < 1 second, pause writes briefly (1–2 min) to drain CDC + reset sequences, and flip DNS/proxy."
            ),
            (
                "Enable Aurora Blue/Green Deployment directly on the self-managed on-premises PostgreSQL 13 server."
            ),
            (
                "Take an EBS volume snapshot of the on-premises PostgreSQL data directory and attach it directly to an Aurora Serverless v2 "
                "writer instance."
            ),
        ],
        "correct_index": 1,
        "architect_answer": (
            "Correct option (index 1): Dumping and restoring 40 TB (`pg_dump`/`pg_restore`) takes 18–48+ hours, completely violating the "
            "5-minute cutover SLA. **AWS DMS Full-Load + CDC** (or native PostgreSQL logical replication into Aurora when version-compatible, "
            "though DMS handles 13->16 cross-engine/LOB transformations and built-in **Data Validation** checksum comparisons seamlessly) "
            "copies the 40 TB baseline while continuously streaming live `INSERT`/`UPDATE`/`DELETE` WAL changes from a logical replication "
            "slot. Dropping non-unique secondary indexes/FKs during Full Load and rebuilding them before CDC catch-up maximizes ingest speed. "
            "Once DMS validation reports 100% parity and CDC lag approaches zero, a 1–2 minute write pause drains final WAL bytes, syncs "
            "`SERIAL`/sequence values (which logical replication does NOT replicate!), and cuts over.\n\n"
            "Why other options fail:\n"
            "- Option 0 incurs 24+ hours of production downtime.\n"
            "- Option 2 is unsupported: RDS/Aurora Blue/Green Deployments only operate on AWS-managed RDS/Aurora instances, not external on-prem servers.\n"
            "- Option 3 is impossible: Aurora uses a proprietary distributed log-structured storage engine, not standard PostgreSQL EBS data pages."
        ),
        "tradeoffs": (
            "Long-running DMS Full Load on a busy 12,000-writes/sec PostgreSQL source holds a **logical replication slot** open for days, "
            "causing WAL files to accumulate on source disks if DMS stalls—requiring strict CloudWatch alarms on `pg_replication_slots` disk "
            "growth and partitioned parallel DMS tasks for multi-TB tables. Also, DMS does not migrate DDL, triggers, or sequence states automatically."
        ),
        "followup_probe": (
            "Why do `SERIAL` / `IDENTITY` primary-key sequences silently cause `duplicate key value violates unique constraint` errors right "
            "after cutting over a PostgreSQL logical/DMS migration, and how do you prevent it?"
        ),
    },
    {
        "id": "AWS-42",
        "section": "aws_arch",
        "number": 42,
        "title": "Taming a $300k/Month 20 TB/Day Observability & Log Ingestion Pipeline",
        "domain_tag": "Observability & FinOps",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "An enterprise ingests 20 TB/day (600 TB/month) of container, VPC Flow, and application JSON logs into CloudWatch Logs "
            "and forwards 100% of them via a Lambda Subscription Filter into an Amazon OpenSearch hot cluster with 90-day retention. "
            "Monthly logging spend exploded past $310,000/month ($0.50/GB CloudWatch ingestion + Lambda + massive OpenSearch EBS storage), "
            "and 85% of stored logs are noisy `INFO` health-check/debug chatter never queried after 48 hours."
        ),
        "options": [
            (
                "Turn off VPC Flow Logs and delete CloudWatch Logs across all production accounts to save 100% of the bill."
            ),
            (
                "Upgrade all OpenSearch data nodes to `i3en.24xlarge` NVMe instances and keep 90 days of `INFO` logs in hot OpenSearch."
            ),
            (
                "Filter/drop noisy `INFO`/healthcheck logs at the edge (Fluent Bit / OTel Collector on EKS) before shipping, route bulk "
                "compliance/VPC Flow Logs directly to **S3 Parquet** (queried on-demand via Athena / CloudWatch Logs **Infrequent Access** "
                "class at 50% lower ingest), stream only actionable `WARN`/`ERROR`/security logs through **Data Firehose** into OpenSearch "
                "with **UltraWarm + Cold** ISM tiering (7d hot -> 30d warm -> S3 archive)."
            ),
            (
                "Replace the Lambda Subscription Filter with an EC2 Python script polling `FilterLogEvents` every second across 400 log groups."
            ),
        ],
        "correct_index": 2,
        "architect_answer": (
            "Correct option (index 2): Shipping 20 TB/day blindly through CloudWatch Logs ($0.50/GB = $300k/mo ingest alone!) -> Lambda -> "
            "90-day Hot OpenSearch is the single most common enterprise FinOps bleed. Fixing it uses a tiered telemetry architecture: "
            "(1) Drop redundant `200 OK /health` and noisy `DEBUG`/`INFO` chatter at the node collector (Fluent Bit/OpenTelemetry) before AWS "
            "ingest; (2) Route bulk audit/VPC Flow Logs directly to **S3 in Zstd-compressed Parquet** ($0.023/GB/mo + zero CW ingest fee, "
            "queried serverless via Athena) or use **CloudWatch Logs Infrequent Access** ($0.25/GB ingest) for rarely searched logs; and "
            "(3) Stream only high-value operational/security logs via **Amazon Data Firehose** (eliminating Lambda glue code) into OpenSearch "
            "with Index State Management (7d hot, 23d UltraWarm, S3 cold/archive)—cutting spend by 70–85%.\n\n"
            "Why other options fail:\n"
            "- Option 0 blinds incident response and breaks SOC2/PCI/HIPAA audit logging mandates.\n"
            "- Option 1 increases OpenSearch compute/storage costs dramatically.\n"
            "- Option 3 still pays full CloudWatch ingest fees and slams into `FilterLogEvents` 5 TPS/account API throttling."
        ),
        "tradeoffs": (
            "Filtering logs at the Fluent Bit edge reduces visibility if an incident requires retroactive `DEBUG` logs—mitigated by dynamic "
            "log-level toggles or retaining 24-hour raw ring buffers in cheap S3/Infrequent Access. Also, CloudWatch Logs Infrequent Access "
            "does not support Subscription Filters or Metric Filters, so only route non-alarmed bulk logs there."
        ),
        "followup_probe": (
            "How can you use **CloudWatch Embedded Metric Format (EMF)** so your microservices emit high-cardinality operational metrics "
            "without paying for expensive custom `PutMetricData` calls OR keeping verbose logs in OpenSearch?"
        ),
    },
    {
        "id": "AWS-43",
        "section": "aws_arch",
        "number": 43,
        "title": "Event-Driven Fan-Out Backpressure Protecting a Legacy Downstream RDBMS",
        "domain_tag": "Event-Driven & Resilience",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "An order-fulfillment platform broadcasts `OrderPlaced` events via Amazon SNS at up to 25,000 events/sec during promotions "
            "to 4 downstream subscribers. Three subscribers are modern DynamoDB/Lambda services that scale effortlessly, but the fourth "
            "subscriber is a legacy ERP backed by a single-node on-premises Oracle database that crashes if it receives more than **120 "
            "writes/sec**. Directly subscribing the ERP's API or an unbounded Lambda to SNS repeatedly took down the Oracle ERP."
        ),
        "options": [
            (
                "Subscribe a dedicated **SQS queue** for the ERP to the SNS topic (fan-out isolation), and place a rate-limited consumer "
                "between SQS and Oracle—either **EventBridge Pipes / Lambda with `MaximumConcurrency` tuned to <=120 RPS** or a fixed-size "
                "ECS worker pool (e.g., 6 workers) with a token-bucket rate limiter—absorbing 25k/sec bursts safely in SQS."
            ),
            (
                "Throttle the upstream SNS topic itself to 120 messages/sec globally so all 4 downstream services slow down together."
            ),
            (
                "Subscribe an HTTP endpoint on the Oracle ERP directly to SNS and set SNS Delivery Retry Policy `maxDelayTarget` to 1 second."
            ),
            (
                "Enable SNS FIFO and attach a Lambda function with `ProvisionedConcurrency = 500` directly to SNS."
            ),
        ],
        "correct_index": 0,
        "architect_answer": (
            "Correct option (index 0): The **SNS-to-SQS Fan-Out with Shock-Absorber Buffering** pattern decouples fast producers (25k/s) "
            "and fast DynamoDB consumers from slow legacy RDBMS subscribers. SNS delivers all 25k/s instantly into the ERP's dedicated SQS "
            "queue (which buffers millions of messages up to 14 days for pennies), while a strictly bounded consumer—such as a small fixed "
            "ECS worker pool or Lambda with `MaximumConcurrency` + batching tuned so concurrent DB writes never exceed 120/s—drains the "
            "backlog steadily at Oracle's safe capacity. Notice that Lambda's minimum ESM `MaximumConcurrency` is 2 (and with a 100 ms DB call, "
            "2 concurrent * 10 batch = 200 RPS unless throttled inside code or processed serially via small ECS workers/Step Functions rate limit).\n\n"
            "Why other options fail:\n"
            "- Option 1 slows down the 3 modern real-time services to the speed of the slowest legacy bottleneck (and SNS has no global 120/s knob).\n"
            "- Option 2 blasts the ERP HTTP endpoint at 25,000 req/sec, instantly crashing Oracle.\n"
            "- Option 3 uses Provisioned Concurrency of 500 *unbounded*, which drives thousands of concurrent DB writes into Oracle."
        ),
        "tradeoffs": (
            "Queue depth on the ERP SQS queue will temporarily lag behind real-time during 25k/s promotions (if a 1-hour promotion adds "
            "90M messages, 120/sec would take days to drain—so verify peak *sustained* volume vs. *burst* volume, and consider batching 10–50 "
            "rows per Oracle `INSERT ALL` statement to raise effective rows/sec without exceeding Oracle connection/CPU limits)."
        ),
        "followup_probe": (
            "If a 30-minute flash sale drops 15 million messages into the ERP SQS queue and 120 single-row writes/sec would take 34 hours "
            "to drain, how do you redesign the SQS consumer to drain 10x–20x faster without exceeding Oracle's 120 transactions/sec limit?"
        ),
    },
    {
        "id": "AWS-44",
        "section": "aws_arch",
        "number": 44,
        "title": "Immutable Ransomware-Proof Backups Across Compromised Admin Accounts",
        "domain_tag": "Security & Immutable Backups",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "Following a sophisticated supply-chain breach in which attackers obtained `AdministratorAccess` inside a company's "
            "primary Production AWS account, the attackers deleted RDS automated backups, emptied S3 snapshot buckets (even bypassing "
            "S3 Versioning by deleting object versions), and scheduled KMS keys for deletion. The CISO mandates an architecture where "
            "**not even a compromised Production account admin or Root user** can delete or encrypt backups for at least 90 days."
        ),
        "options": [
            (
                "Enable S3 Versioning and S3 Object Lock in **Governance Mode** inside the Production account and add an IAM Deny policy "
                "against `s3:DeleteObjectVersion`."
            ),
            (
                "Store backups in an S3 bucket inside the Production account with MFA Delete enabled and daily snapshots copied to "
                "a second bucket in the same Production account."
            ),
            (
                "Replicate EBS snapshots to a second region within the Production account and tag them `Backup=Immutable`."
            ),
            (
                "Establish an air-gapped **Isolated Backup Account** in a restricted Organizations OU (blocking Production principals from "
                "admin access, using an SCP preventing vault/lock tampering), copy all RDS/EBS/DynamoDB backups into an **AWS Backup "
                "Vault with Vault Lock in Compliance Mode** (`Air-gapped` or cross-account copy), and protect S3 backups with **S3 Object "
                "Lock in Compliance Mode**."
            ),
        ],
        "correct_index": 3,
        "architect_answer": (
            "Correct option (index 3): A compromised `AdministratorAccess` (or Root user) in the Production account can undo Governance Mode "
            "(`s3:BypassGovernanceRetention`), edit IAM policies, and wipe same-account resources. True ransomware immutability requires "
            "two layers: (1) **Account isolation**—pushing backups into a separate **Isolated Backup Account** (e.g., AWS Backup Logically "
            "Air-Gapped Vault or cross-account destination vault) where Production roles only have append/copy permissions and zero delete "
            "or IAM-admin rights; and (2) **Compliance Mode immutability**—both **S3 Object Lock (Compliance Mode)** and **AWS Backup Vault "
            "Lock (Compliance Mode)** cannot be deleted, shortened, or bypassed by *any* user, including the AWS account Root user or AWS "
            "Support, until the retention period (90 days) expires.\n\n"
            "Why other options fail:\n"
            "- Option 0 uses Governance Mode inside the compromised Production account—an attacker with `AdministratorAccess` simply calls `s3:BypassGovernanceRetention` and deletes the IAM deny policy.\n"
            "- Option 1 leaves backups inside the Production account where the attacker can disable/destroy the KMS keys encrypting them (`ScheduleKeyDeletion`), rendering backups unreadable even if MFA Delete slows S3 deletion.\n"
            "- Option 2 uses cosmetic tagging inside the same compromised account."
        ),
        "tradeoffs": (
            "Compliance Mode immutability is irreversible: if an engineer accidentally writes 500 TB of junk data under a 7-year Compliance "
            "lock, you are legally/technically obligated to pay storage bills for 7 years! Always enforce strict min/max retention bounds "
            "and test Vault Lock with short durations before locking production vaults."
        ),
        "followup_probe": (
            "Why is encrypting cross-account immutable backups with a KMS key owned by the *Production* account a subtle ransomware fatal flaw, "
            "and which account must own the backup KMS key instead?"
        ),
    },
    {
        "id": "AWS-45",
        "section": "aws_arch",
        "number": 45,
        "title": "Active-Active Distributed Inventory Locking Across Two Continents",
        "domain_tag": "Distributed Systems & Multi-Region",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A global flash-sale ticketing platform runs active-active in `us-east-1` and `eu-west-1` selling limited-edition concert "
            "seats (e.g., 500 VIP seats per show). Currently, both regions read and decrement an ElastiCache Global Datastore counter "
            "locally before async cross-region replication, resulting in 12% overselling of VIP seats during high-concurrency drops "
            "(50,000 concurrent buyers)."
        ),
        "options": [
            (
                "Switch ElastiCache Global Datastore to synchronous cross-Atlantic replication on every `DECR` command across both regions."
            ),
            (
                "Eliminate distributed cross-region shared-counter races by **partitioning/allocating seat inventory buckets per region** "
                "(e.g., 300 seats owned by `us-east-1`, 200 by `eu-west-1` with async dynamic rebalancing of unsold blocks) OR routing "
                "strictly serializable reservations for a given `event_id` to its single authoritative home region using **DynamoDB "
                "conditional writes (`attribute_exists` / `qty >= :req`)**."
            ),
            (
                "Use DynamoDB Global Tables and let both `us-east-1` and `eu-west-1` execute local `UpdateItem` decrements concurrently "
                "with `SET seats = seats - :n`."
            ),
            (
                "Store seat inventory in Amazon S3 Standard and rely on S3's strong read-after-write consistency across both regions."
            ),
        ],
        "correct_index": 1,
        "architect_answer": (
            "Correct option (index 1): By the CAP/PACELC theorems, you cannot have *both* active-active zero-latency local writes in two "
            "continents *and* strict linearizable zero-oversell invariants on a single shared counter across an 80 ms WAN! There are two "
            "proven Principal-level solutions: (1) **Inventory Sharding / Bucket Allocation** (assigning disjoint seat blocks—Seats 1..300 "
            "owned exclusively by `us-east-1`, Seats 301..500 by `eu-west-1`—so each region processes local atomic decrements at 50,000 RPS "
            "with zero cross-region races, transferring unallocated blocks asynchronously as one region sells out), or (2) **Home-Region "
            "Routing per `event_id`** using DynamoDB atomic conditional writes (`ConditionExpression: available_seats >= :qty`).\n\n"
            "Why other options fail:\n"
            "- Option 0 is impossible: ElastiCache Global Datastore replication is strictly asynchronous (and synchronous WAN locking at 50k RPS would crawl to a halt).\n"
            "- Option 2 causes *severe overselling*: DynamoDB Global Tables replicate asynchronously using Last-Writer-Wins; concurrent `seats - 1` "
            "updates in US and EU overwrite each other rather than summing decrements across regions.\n"
            "- Option 3 uses S3 (not a transactional high-concurrency seat-locking store, and cross-region replication is asynchronous)."
        ),
        "tradeoffs": (
            "Regional inventory partitioning allows massive local scale and sub-10 ms UX, at the cost of block-rebalancing complexity when "
            "one region sells out faster (and during an abrupt region loss, the lost region's unreserved seats remain temporarily frozen until "
            "lease/ownership transfer). Home-region routing per `event_id` is simpler and exact, at the cost of ~80 ms WAN latency for remote buyers."
        ),
        "followup_probe": (
            "If you choose DynamoDB atomic conditional writes in the event's authoritative home region at 50,000 concurrent buyers all trying "
            "to decrement the *same* `event_id=CONCERT-1` item, what DynamoDB partition limit will you immediately hit and how do you fix it?"
        ),
    },
    {
        "id": "AWS-46",
        "section": "aws_arch",
        "number": 46,
        "title": "10,000-vCPU Genomics Pipeline on EC2 Spot With 2-Minute Interruption Resilience",
        "domain_tag": "HPC, Batch & Spot Architecture",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A bioinformatics lab runs 6-hour whole-genome alignment jobs across 10,000 vCPUs on **AWS Batch** using EC2 Spot. "
            "Recently, Spot interruptions wiped out jobs at hour 5.5, forcing full 6-hour restarts and wasting 40% of compute spend. "
            "Their AWS Batch Compute Environment currently specifies only `c5.9xlarge` in `us-east-1a` with `BEST_FIT` allocation."
        ),
        "options": [
            (
                "Switch the AWS Batch Compute Environment to `SPOT_CAPACITY_OPTIMIZED` (or `PRICE_CAPACITY_OPTIMIZED`) diversified across "
                ">=8 instance families/sizes (`c5`, `c5a`, `c6i`, `c6a`, `c7i`, `c7a`, `m6i`, `r6i`) and all 3–6 AZs, break 6-hour monoliths "
                "into **step-level checkpoints / AWS Batch Array Jobs** writing intermediate BAM/FASTQ shards to S3 every 15 minutes, "
                "and catch the **EC2 Spot 2-Minute Interruption Notice** (EventBridge/IMDSv2) to flush final state and auto-retry."
            ),
            (
                "Purchase Spot Blocks (6-hour guaranteed duration Spot instances) in `us-east-1a` so AWS guarantees zero interruptions for "
                "6 hours."
            ),
            (
                "Increase the AWS Batch job `attempts` retry count to 20 while keeping the 6-hour monolithic job and single `c5.9xlarge` "
                "instance type in `us-east-1a`."
            ),
            (
                "Move the 6-hour alignment jobs into AWS Lambda functions triggered in a loop."
            ),
        ],
        "correct_index": 0,
        "architect_answer": (
            "Correct option (index 0): Specifying a single instance type (`c5.9xlarge`) in one AZ (`us-east-1a`) with `BEST_FIT` concentrates "
            "10,000 vCPUs into a single shallow Spot pool—maximizing interruption rates. Using `SPOT_CAPACITY_OPTIMIZED` / `PRICE_CAPACITY_OPTIMIZED` "
            "across many vCPU-flexible families (`c6i`/`c6a`/`c7i`/`m6i`/`r6i`) and all AZs taps the deepest Spot capacity pools with <2–5% "
            "interruption rates. Crucially, breaking 6-hour monoliths into 15-minute **checkpointed stages / Batch Array Jobs** (or trapping "
            "the 2-minute Spot interruption notice via EventBridge/SIGTERM to checkpoint to S3/FSx for Lustre) ensures an interruption loses "
            "at most a few minutes of work rather than 5.5 hours.\n\n"
            "Why other options fail:\n"
            "- Option 1 fails because AWS **retired/deprecated Spot Blocks** (defined-duration Spot instances) for new workloads.\n"
            "- Option 2 simply retries the 6-hour monolith 20 times inside the exact same high-interruption single-AZ pool, burning even more money.\n"
            "- Option 3 fails because Lambda has a 15-minute max execution limit and lacks high-core HPC memory/network ratios."
        ),
        "tradeoffs": (
            "Diversifying into `m6i` and `r6i` (more RAM/vCPU than `c5`) slightly raises Spot cost per vCPU if memory isn't needed, so set "
            "`PRICE_CAPACITY_OPTIMIZED` to balance deep pool stability with price. Checkpointing every 15 minutes also adds minor S3/FSx I/O "
            "overhead (~1–3% runtime), which is negligible compared to losing 5.5-hour runs."
        ),
        "followup_probe": (
            "If your alignment jobs need a shared POSIX filesystem at >50 GB/s across all 10,000 vCPUs rather than individual S3 `GetObject` "
            "calls, which AWS storage service integrates natively with S3 for high-throughput scratch + durable checkpointing?"
        ),
    },
    {
        "id": "AWS-47",
        "section": "aws_arch",
        "number": 47,
        "title": "VPC Lattice vs Transit Gateway + ALB for Cross-Account Zero-Trust Microservices",
        "domain_tag": "Service Networking & VPC Lattice",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "An enterprise operates 85 microservices spread across 25 AWS accounts (a mix of EKS, ECS Fargate, and Lambda functions). "
            "Many dev/staging/prod VPCs have overlapping `10.10.0.0/16` CIDRs from legacy acquisitions. The platform team currently "
            "maintains 25 internal ALBs, Transit Gateway attachments, Route 53 private DNS glue, and custom JWT validation code in "
            "every service—creating massive Terraform sprawl and blocking Lambda-to-EKS zero-trust IAM auth."
        ),
        "options": [
            (
                "Adopt **Amazon VPC Lattice**: publish services into a shared **Service Network** (shared via AWS RAM across the 25 accounts), "
                "using **IAM Auth Policies** (`aws:PrincipalOrgID`, SigV4) for zero-trust service-to-service authorization, native L7 HTTP/gRPC "
                "routing across EKS, ECS, and Lambda targets, and built-in handling of **overlapping VPC CIDRs** without requiring TGW peering."
            ),
            (
                "Force-renumber all 25 legacy acquired VPCs simultaneously over a weekend so a single Transit Gateway can route L3 traffic."
            ),
            (
                "Expose all 85 internal microservices through a single public-facing API Gateway with VPC Link back into every overlapping VPC."
            ),
            (
                "Deploy Istio service mesh across all 25 accounts and bridge the overlapping VPCs using site-to-site IPSec tunnels inside pods."
            ),
        ],
        "correct_index": 0,
        "architect_answer": (
            "Correct option (index 0): **Amazon VPC Lattice** is an AWS-managed application-layer (L7) service networking fabric designed "
            "explicitly for cross-account, cross-compute (EKS + ECS + Lambda + EC2), overlapping-CIDR microservice connectivity. Each "
            "consumer VPC simply associates with a shared **VPC Lattice Service Network** via AWS RAM; Lattice resolves service domains into "
            "non-overlapping link-local/managed IPs (`169.254.171.x` / `fd00:ec2:80::/64`), performs L7 HTTP/HTTPS/gRPC load balancing without "
            "provisioning 25 separate ALBs + TGW routes, and enforces **IAM SigV4 Auth Policies** directly at the Lattice data plane.\n\n"
            "Why other options fail:\n"
            "- Option 1 causes severe outage risk and months of network re-IPing across acquired subsidiaries, and still leaves ALB/JWT boilerplate.\n"
            "- Option 2 pushes internal microservice traffic out to public regional API Gateway endpoints and still hits VPC Link scale limits.\n"
            "- Option 3 cannot include Lambda functions cleanly in Istio, and running overlay IPSec tunnels between pods across overlapping VPCs creates massive operational fragility."
        ),
        "tradeoffs": (
            "VPC Lattice charges per service-hour (~$0.025/hr), per-GB data processed ($0.025/GB), and per-million requests—which can exceed "
            "raw Transit Gateway/VPC peering costs for ultra-high-bandwidth bulk data transfers (e.g., Kafka/video streams; keep bulk L4 streams "
            "off Lattice). Also, clients utilizing IAM Auth Policies must sign HTTP requests with AWS SigV4 (or use an Envoy/Lattice sidecar)."
        ),
        "followup_probe": (
            "When should you *avoid* routing traffic through Amazon VPC Lattice and instead stick to VPC Peering, Transit Gateway, or PrivateLink?"
        ),
    },
    {
        "id": "AWS-48",
        "section": "aws_arch",
        "number": 48,
        "title": "Serverless Lakehouse Governance: Apache Iceberg, Lake Formation & Row/Column Security",
        "domain_tag": "Analytics & Data Lakehouse",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A retail data lake stores 2.5 PB of sales and customer clickstream data in S3 queried by 400 analysts via Amazon Athena, "
            "Amazon EMR Spark, and Redshift Spectrum. Three major problems surfaced: (1) GDPR updates/deletes require rewriting huge "
            "static Parquet partitions, (2) managing 1,200 bucket/IAM prefix policies per analyst team has hit IAM policy size limits, "
            "and (3) PII columns (`email`, `ssn`) and regional rows (`country='DE'`) must be masked/filtered identically across Athena, EMR, and Redshift."
        ),
        "options": [
            (
                "Create 400 duplicated copies of the 2.5 PB S3 dataset—one pre-filtered copy per analyst group—using daily Glue Spark jobs."
            ),
            (
                "Load all 2.5 PB into a single Amazon RDS PostgreSQL instance so SQL `GRANT` and Row-Level Security (RLS) handle governance."
            ),
            (
                "Grant every analyst `s3:GetObject` on the entire 2.5 PB bucket and rely on Athena SQL `VIEW` definitions inside their local "
                "notebooks to hide `ssn`."
            ),
            (
                "Standardize S3 tables on **Apache Iceberg** (enabling ACID `UPDATE`/`DELETE`/time-travel via AWS Glue Data Catalog / S3 Tables), "
                "and centralize governance in **AWS Lake Formation** using **LF-Tags (TBAC)** + **Cell/Column/Row-Level Security** enforced "
                "consistently across Athena, EMR, and Redshift Spectrum without granting raw S3 IAM permissions to analysts."
            ),
        ],
        "correct_index": 3,
        "architect_answer": (
            "Correct option (index 3): **Apache Iceberg** (supported natively in Glue Data Catalog, Athena, EMR, Redshift, and Amazon S3 Tables) "
            "adds ACID transactions, row-level `DELETE`/`MERGE INTO` for GDPR erasures, schema evolution, and partition evolution directly on S3 "
            "object storage—eliminating full-partition rewrites. Simultaneously, **AWS Lake Formation** replaces brittle IAM S3 prefix policies "
            "with **LF-Tag-Based Access Control (TBAC)** and fine-grained **Data Cells Filters** (row filters like `country='DE'` + column "
            "exclusions hiding `ssn`), vending short-lived scoped credentials directly to Athena/EMR/Redshift so analysts never hold direct "
            "`s3:GetObject` rights.\n\n"
            "Why other options fail:\n"
            "- Option 0 multiplies storage to 1,000 PB (costing >$20M/month!) and breaks governance consistency.\n"
            "- Option 1 fails completely at 2.5 PB scale (RDS max storage is 64–128 TB).\n"
            "- Option 2 is a classic security bypass: any analyst with `s3:GetObject` can skip the SQL view and download the raw `ssn` Parquet files directly."
        ),
        "tradeoffs": (
            "Apache Iceberg generates small delete files (`position`/`equality` deletes) and metadata snapshots on frequent streaming updates, "
            "requiring automated **compaction & snapshot expiration** (via AWS Glue Table Optimization or S3 Tables managed compaction) to prevent "
            "query read-amplification. Lake Formation also requires disabling legacy `IAMAllowedPrincipals` defaults on databases/tables."
        ),
        "followup_probe": (
            "If an analyst opens an Amazon EMR Spark notebook configured with Lake Formation integration, how does Lake Formation prevent that "
            "analyst from running `spark.read.parquet('s3://raw-bucket/...')` to bypass row-level filters?"
        ),
    },
    {
        "id": "AWS-49",
        "section": "aws_arch",
        "number": 49,
        "title": "Automated Chaos Engineering & Incident Remediation With AWS FIS and SSM",
        "domain_tag": "Well-Architected: Reliability & Chaos",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A streaming video platform claims its multi-AZ architecture survives AZ failures automatically, yet during a real AZ "
            "power event, their Redis sentinel election hung and an untested SSM remediation script failed due to a missing IAM permission. "
            "The VP of Engineering mandates continuous production-grade fault injection in staging and game-days in production with "
            "strict automated abort guardrails."
        ),
        "options": [
            (
                "Have engineers randomly `ssh` into production EC2 boxes on Friday afternoons and run `kill -9` without monitoring alarms."
            ),
            (
                "Use **AWS Fault Injection Service (FIS)** scenario templates (e.g., AZ Power Interruption / Network Blackhole / Throttle EC2 "
                "APIs / Spot Interruption) integrated with **Stop Conditions** backed by CloudWatch Alarms (aborting the experiment immediately "
                "if error rate > 1%), paired with automated **AWS Systems Manager (SSM) Automation Runbooks** tested in-band during FIS game-days."
            ),
            (
                "Disconnect Direct Connect cables manually in the data center once a year and observe whether CloudWatch emails arrive."
            ),
            (
                "Run chaos experiments only in a single-node local Docker Compose environment on developer laptops."
            ),
        ],
        "correct_index": 1,
        "architect_answer": (
            "Correct option (index 1): **AWS Fault Injection Service (FIS)** provides controlled, repeatable real-world fault injection—including "
            "multi-resource **AZ Availability Power Interruption scenarios** that simultaneously sever subnet routes, stop EC2 instances, pause "
            "ASG scaling, and fail over RDS/ElastiCache in one AZ—verifying both the architecture *and* SSM Automation recovery runbooks under "
            "realistic conditions. Crucially, FIS enforces **Stop Conditions** tied directly to CloudWatch Alarms (error budgets, p99 latency, "
            "synthetic canaries), instantly rolling back injected network ACLs/faults if blast radius exceeds predefined thresholds.\n\n"
            "Why other options fail:\n"
            "- Option 0 is reckless ad-hoc destruction lacking Stop Conditions, repeatability, or auditability, and misses control-plane/AZ-level failure modes.\n"
            "- Option 2 tests only hybrid WAN disconnect once a year and doesn't validate intra-region AZ or Redis failover paths.\n"
            "- Option 3 misses all AWS distributed infrastructure behavior (ALB, IAM, RDS failover, Route 53, ElastiCache)."
        ),
        "tradeoffs": (
            "Running FIS AZ-level experiments in production requires mature observability, pre-verified rollback SLAs, and clear blast-radius "
            "scoping (starting in pre-prod/canary cells before graduated production game-days). Also, FIS Stop Conditions cannot magically undo "
            "terminated non-ASG stateful instances, so target scoping via resource tags (`ChaosEligible=true`) is vital."
        ),
        "followup_probe": (
            "When designing an FIS Stop Condition alarm for a 10-minute chaos experiment, why is using a standard 5-minute CloudWatch evaluation "
            "period dangerous, and how should you configure the alarm instead?"
        ),
    },
    {
        "id": "AWS-50",
        "section": "aws_arch",
        "number": 50,
        "title": "Enterprise FinOps Tag Governance, Showback & Storage Waste Elimination",
        "domain_tag": "FinOps & Governance",
        "difficulty": "Principal (20+ Yrs)",
        "scenario": (
            "A 200-account AWS organization spends $620,000/month, yet 42% of spend shows as `Untagged` in Cost Explorer, preventing "
            "accurate business-unit chargeback. Additionally, a FinOps audit discovered 1.4 PB of legacy `gp2` EBS volumes (many "
            "unattached `available` volumes from terminated EC2s) and 900 TB of orphaned EBS snapshots from decommissioned dev boxes "
            "costing $185,000/month combined."
        ),
        "options": [
            (
                "Send a quarterly spreadsheet to engineering managers asking them to manually tag running resources in the AWS Console."
            ),
            (
                "Run a one-time script deleting every unattached EBS volume and snapshot across all 200 accounts without warning or backups."
            ),
            (
                "Enforce preventive **AWS Organizations Tag Policies + SCPs** requiring `CostCenter`, `Environment`, and `Owner` (`aws:RequestTag`) "
                "at resource creation (`ec2:RunInstances`, `rds:CreateDBInstance`, etc.) combined with **Account-level Cost Allocation** / "
                "CUR + Athena/QuickSight (CUDOS) dashboards; migrate all `gp2` volumes in-place with zero downtime to **`gp3`** (20% cheaper "
                "and decoupled IOPS); and automate **AWS Compute Optimizer / Lambda/SSM** lifecycle quarantine for unattached volumes and aged snapshots."
            ),
            (
                "Convert all `gp2` volumes to `io2` Block Express to save money per GB and hide `Untagged` costs inside the Management Account."
            ),
        ],
        "correct_index": 2,
        "architect_answer": (
            "Correct option (index 2): Reliable FinOps requires combining **preventive tag guardrails** with automated storage hygiene. "
            "AWS Organizations **Tag Policies** standardize allowed tag key casing/values, while **SCPs** checking `Null` on `aws:RequestTag/CostCenter` "
            "block launching untagged EC2/EBS/RDS resources (note: account-per-team/service boundaries in Control Tower also give 100% deterministic "
            "chargeback via Cost and Usage Reports `CUR` + CUDOS dashboards even for untaggable shared fees!). Converting `gp2` -> **`gp3`** via "
            "EBS Elastic Volumes happens online with zero downtime, cuts baseline $/GB by 20% ($0.08 vs $0.10/GB), and unlocks 3,000 baseline IOPS "
            "free of volume-size padding. Finally, unattached EBS volumes should be snapshotted/tagged and deleted after a 14-day grace period.\n\n"
            "Why other options fail:\n"
            "- Option 0 fails chronically; manual spreadsheets never keep pace with Terraform/CI/CD churn.\n"
            "- Option 1 risks catastrophic irreversible data loss if a stopped disaster-recovery or forensic volume was temporarily detached.\n"
            "- Option 3 is backwards: `io2` costs significantly *more* per GB ($0.125/GB + provisioned IOPS fees) than `gp2` or `gp3`."
        ),
        "tradeoffs": (
            "Strict `aws:RequestTag` SCPs on `ec2:RunInstances` can break AWS Auto Scaling, EKS Karpenter, or CloudFormation if those automation "
            "roles/Launch Templates don't propagate tags (`TagSpecifications`) at launch time—so deploy Tag Policies + IaC CI/CD linting first, "
            "verify in CloudTrail, and Exempt/configure Auto Scaling `PropagateAtLaunch` before enforcing hard SCP denials."
        ),
        "followup_probe": (
            "Why do AWS Cost Allocation Tags *still* leave ~10–15% of enterprise AWS spend (such as AWS Support fees, Transit Gateway data "
            "processing, and Savings Plan upfront amortization) untagged—and how do you allocate those fairly in a CUR/CUDOS FinOps model?"
        ),
    },
]
