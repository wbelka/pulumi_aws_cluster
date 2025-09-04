"""
Network AWS Stack for Pulumi Multi-Stack Architecture

This stack manages AWS VPC networking resources:
- VPC
- Public and private subnets
- Internet Gateway
- NAT Gateways
- Route tables
- VPC Endpoints
"""

import pulumi
import pulumi_aws as aws
from pulumi import Config

# Import configs
config = Config()
environment_name = config.require("environment_name")
target_cloud = config.require("target_cloud")

# Network-specific configuration
cidr_block = config.require("cidr_block")
availability_zones_str = config.require("availability_zones")
availability_zones = availability_zones_str.split(",")
vpc_endpoints_enabled = config.get_bool("vpc_endpoints_enabled") or False

# AWS-specific configuration 
aws_config = Config("aws")
region = aws_config.require("region")

# Load specific AWS networking configuration from cloud_specific if available
enable_nat_gateway = config.get_bool("enable_nat_gateway") or True
single_nat_gateway = config.get_bool("single_nat_gateway")
if single_nat_gateway is None:  # Allow explicit False
    single_nat_gateway = True

# Public/private subnet specific config
public_subnet_tags = config.get_object("public_subnet_tags") or {
    "kubernetes.io/role/elb": "1"
}
private_subnet_tags = config.get_object("private_subnet_tags") or {
    "kubernetes.io/role/internal-elb": "1"
}

# Configure VPC Endpoints
enable_s3_endpoint = config.get_bool("enable_s3_endpoint") or False
enable_dynamodb_endpoint = config.get_bool("enable_dynamodb_endpoint") or False
enable_ec2_endpoint = config.get_bool("enable_ec2_endpoint") or False
enable_eks_endpoint = config.get_bool("enable_eks_endpoint") or False
enable_elb_endpoint = config.get_bool("enable_elb_endpoint") or False
enable_sts_endpoint = config.get_bool("enable_sts_endpoint") or False
enable_kms_endpoint = config.get_bool("enable_kms_endpoint") or False
enable_secretsmanager_endpoint = config.get_bool("enable_secretsmanager_endpoint") or False
enable_logs_endpoint = config.get_bool("enable_logs_endpoint") or False
enable_ssm_endpoint = config.get_bool("enable_ssm_endpoint") or False
enable_ssmmessages_endpoint = config.get_bool("enable_ssmmessages_endpoint") or False
enable_ec2messages_endpoint = config.get_bool("enable_ec2messages_endpoint") or False
enable_rds_endpoint = config.get_bool("enable_rds_endpoint") or False

# Resource suffix for uniqueness
name_prefix = f"{environment_name}"

# Create VPC
vpc = aws.ec2.Vpc(
    f"{name_prefix}-vpc",
    cidr_block=cidr_block,
    enable_dns_hostnames=True,
    enable_dns_support=True,
    tags={
        "Name": f"{name_prefix}-vpc",
        "Environment": environment_name,
        "ManagedBy": "Pulumi",
        f"kubernetes.io/cluster/{environment_name}": "shared"
    }
)

# Create Internet Gateway
igw = aws.ec2.InternetGateway(
    f"{name_prefix}-igw",
    vpc_id=vpc.id,
    tags={
        "Name": f"{name_prefix}-igw",
        "Environment": environment_name
    }
)

# Create route table for public subnets
public_route_table = aws.ec2.RouteTable(
    f"{name_prefix}-public-rt",
    vpc_id=vpc.id,
    routes=[
        aws.ec2.RouteTableRouteArgs(
            cidr_block="0.0.0.0/0",
            gateway_id=igw.id
        )
    ],
    tags={
        "Name": f"{name_prefix}-public-rt",
        "Environment": environment_name
    },
    # Явная зависимость от VPC и Internet Gateway
    opts=pulumi.ResourceOptions(depends_on=[vpc, igw])
)

public_subnets = []
private_subnets = []
nat_gateways = []
private_route_tables = []

# Create subnets
for i, az in enumerate(availability_zones):
    # Create public subnet
    public_subnet = aws.ec2.Subnet(
        f"{name_prefix}-public-subnet-{i+1}",
        vpc_id=vpc.id,
        cidr_block=f"10.10.{i}.0/24",
        availability_zone=az,
        map_public_ip_on_launch=True,
        tags={
            "Name": f"{name_prefix}-public-subnet-{i+1}",
            "Environment": environment_name,
            f"kubernetes.io/cluster/{environment_name}": "shared",
            **public_subnet_tags
        },
        # Явная зависимость от VPC для корректного удаления
        opts=pulumi.ResourceOptions(depends_on=[vpc])
    )
    public_subnets.append(public_subnet)
    
    # Associate public subnet with public route table
    aws.ec2.RouteTableAssociation(
        f"{name_prefix}-public-rta-{i+1}",
        subnet_id=public_subnet.id,
        route_table_id=public_route_table.id,
        # Явная зависимость от подсети и таблицы маршрутизации
        opts=pulumi.ResourceOptions(depends_on=[public_subnet, public_route_table])
    )
    
    # Create NAT Gateway if enabled
    if enable_nat_gateway and (i == 0 or not single_nat_gateway):
        eip = aws.ec2.Eip(
            f"{name_prefix}-nat-eip-{i+1}",
            domain="vpc",
            tags={
                "Name": f"{name_prefix}-nat-eip-{i+1}",
                "Environment": environment_name
            },
            # Явная зависимость от VPC и Internet Gateway 
            opts=pulumi.ResourceOptions(depends_on=[vpc, igw])
        )
        
        nat_gateway = aws.ec2.NatGateway(
            f"{name_prefix}-nat-{i+1}",
            allocation_id=eip.id,
            subnet_id=public_subnet.id,
            tags={
                "Name": f"{name_prefix}-nat-{i+1}",
                "Environment": environment_name
            },
            # Explicit dependency on EIP and public subnet
            opts=pulumi.ResourceOptions(depends_on=[eip, public_subnet])
        )
        nat_gateways.append(nat_gateway)
    
    # Create private subnet
    private_subnet = aws.ec2.Subnet(
        f"{name_prefix}-private-subnet-{i+1}",
        vpc_id=vpc.id,
        cidr_block=f"10.10.{i+10}.0/24",
        availability_zone=az,
        tags={
            "Name": f"{name_prefix}-private-subnet-{i+1}",
            "Environment": environment_name,
            f"kubernetes.io/cluster/{environment_name}": "shared",
            **private_subnet_tags
        },
        # Явная зависимость от VPC для корректного удаления
        opts=pulumi.ResourceOptions(depends_on=[vpc])
    )
    private_subnets.append(private_subnet)
    
    # Create route table for private subnet with NAT Gateway route
    if enable_nat_gateway:
        nat_gateway_index = 0 if single_nat_gateway else i
        nat_gateway_id = nat_gateways[min(nat_gateway_index, len(nat_gateways)-1)].id if nat_gateways else None
        
        if nat_gateway_id:
            private_route_table = aws.ec2.RouteTable(
                f"{name_prefix}-private-rt-{i+1}",
                vpc_id=vpc.id,
                routes=[
                    aws.ec2.RouteTableRouteArgs(
                        cidr_block="0.0.0.0/0",
                        nat_gateway_id=nat_gateway_id
                    )
                ],
                tags={
                    "Name": f"{name_prefix}-private-rt-{i+1}",
                    "Environment": environment_name
                },
                # Explicit dependency on VPC and NAT Gateway
                opts=pulumi.ResourceOptions(depends_on=[vpc, nat_gateways[min(nat_gateway_index, len(nat_gateways)-1)]])
            )
            private_route_tables.append(private_route_table)
            
            # Associate private subnet with private route table
            aws.ec2.RouteTableAssociation(
                f"{name_prefix}-private-rta-{i+1}",
                subnet_id=private_subnet.id,
                route_table_id=private_route_table.id,
                # Явная зависимость от подсети и таблицы маршрутизации
                opts=pulumi.ResourceOptions(depends_on=[private_subnet, private_route_table])
            )
    else:
        # If NAT Gateway is disabled, create a simple route table for private subnet
        private_route_table = aws.ec2.RouteTable(
            f"{name_prefix}-private-rt-{i+1}",
            vpc_id=vpc.id,
            tags={
                "Name": f"{name_prefix}-private-rt-{i+1}",
                "Environment": environment_name
            },
            # Явная зависимость от VPC
            opts=pulumi.ResourceOptions(depends_on=[vpc])
        )
        private_route_tables.append(private_route_table)
        
        # Associate private subnet with private route table
        aws.ec2.RouteTableAssociation(
            f"{name_prefix}-private-rta-{i+1}",
            subnet_id=private_subnet.id,
            route_table_id=private_route_table.id
        )

# Create VPC Endpoints if enabled
vpc_endpoints = {}
if vpc_endpoints_enabled:
    # Create security group for VPC endpoints
    endpoint_sg = aws.ec2.SecurityGroup(
        f"{name_prefix}-endpoint-sg",
        vpc_id=vpc.id,
        description="Security group for VPC Endpoints",
        ingress=[
            aws.ec2.SecurityGroupIngressArgs(
                from_port=443,
                to_port=443,
                protocol="tcp",
                cidr_blocks=[cidr_block]
            )
        ],
        egress=[
            aws.ec2.SecurityGroupEgressArgs(
                from_port=0,
                to_port=0,
                protocol="-1",
                cidr_blocks=["0.0.0.0/0"]
            )
        ],
        tags={"Name": f"{name_prefix}-endpoint-sg"},
        # Явная зависимость от VPC
        opts=pulumi.ResourceOptions(depends_on=[vpc])
    )
    
    # Create gateway endpoints (free)
    if enable_s3_endpoint:
        vpc_endpoints["s3"] = aws.ec2.VpcEndpoint(
            f"{name_prefix}-s3-endpoint",
            vpc_id=vpc.id,
            service_name=f"com.amazonaws.{region}.s3",
            vpc_endpoint_type="Gateway",
            route_table_ids=[rt.id for rt in private_route_tables],
            # Explicit dependency on VPC and route tables
            opts=pulumi.ResourceOptions(depends_on=[vpc, *private_route_tables])
        )
    
    if enable_dynamodb_endpoint:
        vpc_endpoints["dynamodb"] = aws.ec2.VpcEndpoint(
            f"{name_prefix}-dynamodb-endpoint",
            vpc_id=vpc.id,
            service_name=f"com.amazonaws.{region}.dynamodb",
            vpc_endpoint_type="Gateway",
            route_table_ids=[rt.id for rt in private_route_tables],
            # Explicit dependency on VPC and route tables
            opts=pulumi.ResourceOptions(depends_on=[vpc, *private_route_tables])
        )
    
    # Create interface endpoints (paid)
    interface_endpoints = {
        "ec2": enable_ec2_endpoint,
        "eks": enable_eks_endpoint,
        "elasticloadbalancing": enable_elb_endpoint,
        "sts": enable_sts_endpoint,
        "kms": enable_kms_endpoint,
        "secretsmanager": enable_secretsmanager_endpoint,
        "logs": enable_logs_endpoint,
        "ssm": enable_ssm_endpoint,
        "ssmmessages": enable_ssmmessages_endpoint,
        "ec2messages": enable_ec2messages_endpoint,
        "rds": enable_rds_endpoint
    }
    
    private_subnet_ids = [subnet.id for subnet in private_subnets]
    
    for service, enabled in interface_endpoints.items():
        if enabled:
            vpc_endpoints[service] = aws.ec2.VpcEndpoint(
                f"{name_prefix}-{service}-endpoint",
                vpc_id=vpc.id,
                service_name=f"com.amazonaws.{region}.{service}",
                vpc_endpoint_type="Interface",
                subnet_ids=private_subnet_ids,
                security_group_ids=[endpoint_sg.id],
                private_dns_enabled=True,
                # Explicit dependency on VPC, subnets and security group
                opts=pulumi.ResourceOptions(depends_on=[vpc, *private_subnets, endpoint_sg])
            )

# Export the outputs
pulumi.export("vpc_id", vpc.id)
pulumi.export("vpc_cidr", vpc.cidr_block)
pulumi.export("public_subnet_ids", [subnet.id for subnet in public_subnets])
pulumi.export("private_subnet_ids", [subnet.id for subnet in private_subnets])
pulumi.export("availability_zones", availability_zones)
