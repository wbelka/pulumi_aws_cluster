"""
Compute AWS Stack for Pulumi Multi-Stack Architecture

This stack manages AWS compute resources:
- EKS cluster
- EKS node groups
- RDS databases
- Security groups
- EC2 instances (bastion, SFTP)
"""

import pulumi
import pulumi_aws as aws
import pulumi_random as random
import json
from pulumi import Config

# Load configuration
config = Config()
environment_name = config.require("environment_name")
target_cloud = config.require("target_cloud")

# Get inputs from network and IAM stacks
inputs_config = Config("inputs")
vpc_id = inputs_config.require("vpc_id")
vpc_cidr = inputs_config.require("vpc_cidr")
public_subnet_ids = inputs_config.require_object("public_subnet_ids")
private_subnet_ids = inputs_config.require_object("private_subnet_ids")
availability_zones = inputs_config.require_object("availability_zones")
eks_role_arn = inputs_config.require("eks_role_arn")
node_role_arn = inputs_config.require("node_role_arn")
s3_role_arn = inputs_config.require("s3_role_arn")
kms_key_arn = inputs_config.require("kms_key_arn")
kms_key_id = inputs_config.require("kms_key_id")

# Cluster configuration
cluster_name = config.get("cluster_name") or environment_name
node_count = config.get_int("node_count") or 2
max_node_count = config.get_int("max_node_count") or 2
node_type = config.get("node_type") or "t3.medium"
private_cluster = config.get_bool("private_cluster") or False

# Database configuration
# Amazon RDS requires using engine="postgres", not "postgresql"
db_engine_config = config.get("db_engine")
db_engine = "postgres"  # Всегда используем "postgres" для RDS
if db_engine_config and db_engine_config != "postgres":
    pulumi.log.warn(f"Overriding db_engine from '{db_engine_config}' to 'postgres' for RDS compatibility")
    # Нельзя менять конфигурацию динамически через config.set()

db_engine_version = config.get("db_engine_version") or "15.3"  # Using a version that's available in RDS
# Проверяем на наличие интерполяции в значении
db_instance_class_config = config.get("db_instance_class")
if db_instance_class_config and "${" in db_instance_class_config:
    pulumi.log.warn(f"Found variable interpolation in db_instance_class: '{db_instance_class_config}'. Using default value.")
    db_instance_class = "db.t3.micro"  # Используем надежное значение по умолчанию
else:
    db_instance_class = db_instance_class_config or "db.t3.micro"

# EC2 configuration - ключи SSH
# Создание или использование существующих SSH ключей
bastion_key_name = f"{environment_name}-bastion-key"
nodegroup_key_name = f"{environment_name}-nodegroup-key"
builder_key_name = f"{environment_name}-builder-key"

# Пользовательская конфигурация имен ключей (опционально)
ssh_key_bastion = config.get("ssh_key_bastion") or bastion_key_name
ssh_key_nodegroup = config.get("ssh_key_nodegroup") or nodegroup_key_name
ssh_key_builder = config.get("ssh_key_builder") or builder_key_name

# Get public keys from configuration
# Expected format: "ssh-rsa AAAAB3NzaC1yc2E... user@host"
# Можно получить из файла ~/.ssh/id_rsa.pub или создать: ssh-keygen -t rsa -b 4096
ssh_public_bastion_key = config.get("ssh_public_bastion_key")
ssh_public_builder_key = config.get("ssh_public_builder_key")
ssh_public_nodegroup_key = config.get("ssh_public_nodegroup_key")

# Создание AWS Key Pairs из публичных ключей
bastion_keypair = None
nodegroup_keypair = None
builder_keypair = None

# Функция проверки формата публичного SSH ключа
def is_valid_ssh_key(key_string):
    """Проверяет, что строка похожа на публичный SSH ключ"""
    if not key_string:
        return False
    
    # Минимальная проверка формата ключа (должен начинаться с 'ssh-rsa', 'ssh-ed25519', и т.д.)
    # и иметь минимальную длину
    key_parts = key_string.split()
    if len(key_parts) < 2:
        return False
    
    if not any(key_parts[0].startswith(prefix) for prefix in ['ssh-rsa', 'ssh-ed25519', 'ssh-dss', 'ecdsa-sha2-']):
        return False
    
    # Проверка наличия данных ключа (второй части)
    if len(key_parts[1]) < 10:  # Минимальная длина данных ключа
        return False
    
    return True

# Создаем Key Pair для бастиона, если предоставлен публичный ключ
if ssh_public_bastion_key:
    # Проверяем формат ключа
    if is_valid_ssh_key(ssh_public_bastion_key):
        try:
            bastion_keypair = aws.ec2.KeyPair(
                bastion_key_name,
                key_name=ssh_key_bastion,
                public_key=ssh_public_bastion_key,
                tags={
                    "Name": ssh_key_bastion,
                    "Environment": environment_name
                }
            )
            pulumi.log.info(f"Created AWS Key Pair for bastion: {ssh_key_bastion}")
        except Exception as e:
            pulumi.log.error(f"Failed to create bastion key pair: {str(e)}")
    else:
        pulumi.log.error(f"Invalid SSH public key format for bastion. Key should start with 'ssh-rsa', 'ssh-ed25519', etc.")

# Создаем Key Pair для нод EKS, если предоставлен публичный ключ
if ssh_public_nodegroup_key:
    # Проверяем формат ключа
    if is_valid_ssh_key(ssh_public_nodegroup_key):
        try:
            nodegroup_keypair = aws.ec2.KeyPair(
                nodegroup_key_name,
                key_name=ssh_key_nodegroup,
                public_key=ssh_public_nodegroup_key,
                tags={
                    "Name": ssh_key_nodegroup,
                    "Environment": environment_name
                }
            )
            pulumi.log.info(f"Created AWS Key Pair for nodegroup: {ssh_key_nodegroup}")
        except Exception as e:
            pulumi.log.error(f"Failed to create nodegroup key pair: {str(e)}")
    else:
        pulumi.log.error(f"Invalid SSH public key format for nodegroup. Key should start with 'ssh-rsa', 'ssh-ed25519', etc.")

# Создаем Key Pair для builder, если предоставлен публичный ключ
if ssh_public_builder_key:
    # Проверяем формат ключа
    if is_valid_ssh_key(ssh_public_builder_key):
        try:
            builder_keypair = aws.ec2.KeyPair(
                builder_key_name,
                key_name=ssh_key_builder,
                public_key=ssh_public_builder_key,
                tags={
                    "Name": ssh_key_builder,
                    "Environment": environment_name
                }
            )
            pulumi.log.info(f"Created AWS Key Pair for builder: {ssh_key_builder}")
        except Exception as e:
            pulumi.log.error(f"Failed to create builder key pair: {str(e)}")
    else:
        pulumi.log.error(f"Invalid SSH public key format for builder. Key should start with 'ssh-rsa', 'ssh-ed25519', etc.")

# Настройки SSM бастиона
ssm_bastion_users_str = config.get("ssm_bastion_users") or ""
ssm_bastion_users = [user.strip() for user in ssm_bastion_users_str.split(',')] if ssm_bastion_users_str else []

# Instance types from configuration
sftp_instance_type = config.get("sftp_instance_type") or "t3.micro"
ssm_instance_type = config.get("ssm_instance_type") or "t3.micro"

# AMI IDs configuration
# If true, the AMI will be static once chosen, preventing instance recreation on AMI updates
use_fixed_ami = config.get_bool("use_fixed_ami") or True
# AMI IDs from configuration (will be used if provided)
# Reset AMI IDs if they are invalid to force re-lookup
ami_bastion_id_config = config.get("ami_bastion_id")
ami_worker_id_config = config.get("ami_worker_id")
ami_ssm_id_config = config.get("ami_ssm_id")

# Проверка наличия AMI в текущем регионе
def verify_ami_exists(ami_id, label=""):
    """
    Проверяет, существует ли указанный AMI в текущем регионе
    Возвращает True если AMI валиден и существует, иначе False
    """
    if not ami_id or not ami_id.startswith("ami-"):
        return False
        
    try:
        # Пытаемся получить информацию об AMI
        ami = aws.ec2.get_ami(
            filters=[
                aws.ec2.GetAmiFilterArgs(name="image-id", values=[ami_id]),
                aws.ec2.GetAmiFilterArgs(name="state", values=["available"])
            ],
            owners=["amazon", "self", "aws-marketplace"]
        )
        pulumi.log.info(f"Verified AMI {ami_id} exists: {ami.name} ({label})")
        return True
    except Exception as e:
        pulumi.log.warn(f"AMI {ami_id} not found in current region or not available: {str(e)}")
        return False

# Verify and potentially reset AMI IDs
ami_bastion_id = ami_bastion_id_config if verify_ami_exists(ami_bastion_id_config, "bastion") else None
ami_worker_id = ami_worker_id_config if verify_ami_exists(ami_worker_id_config, "worker") else None 
ami_ssm_id = ami_ssm_id_config if verify_ami_exists(ami_ssm_id_config, "ssm") else None

# Проверка валидности AMI IDs и вывод предупреждений для неверных
if ami_bastion_id_config and not ami_bastion_id:
    pulumi.log.warn(f"Invalid or unavailable bastion AMI ID in config: {ami_bastion_id_config}. Will find a new one.")
    
if ami_worker_id_config and not ami_worker_id:
    pulumi.log.warn(f"Invalid or unavailable worker AMI ID in config: {ami_worker_id_config}. Will find a new one.")
    
if ami_ssm_id_config and not ami_ssm_id:
    pulumi.log.warn(f"Invalid or unavailable SSM AMI ID in config: {ami_ssm_id_config}. Will find a new one.")

# Функция для поиска последнего Amazon Linux 2023 AMI
def get_amazon_linux2_ami():
    """
    Finds the most recent Amazon Linux 2023 AMI
    with additional validation.
    """
    try:
        # Get current region
        current_region = aws_config.get("region") or "us-east-1"
        pulumi.log.info(f"Finding latest Amazon Linux 2023 AMI in region {current_region}")
        
        ami = aws.ec2.get_ami(
            most_recent=True,
            owners=["amazon"],
            filters=[
                # Amazon Linux 2023 AMI паттерн
                aws.ec2.GetAmiFilterArgs(
                    name="name", 
                    values=["al2023-ami-2023.*-x86_64"]
                ),
                aws.ec2.GetAmiFilterArgs(
                    name="state", 
                    values=["available"]
                ),
                aws.ec2.GetAmiFilterArgs(
                    name="architecture",
                    values=["x86_64"]
                ),
                aws.ec2.GetAmiFilterArgs(
                    name="root-device-type",
                    values=["ebs"]
                )
            ]
        )
        
        # Проверяем, что ID имеет нужный формат
        if not ami.id or not ami.id.startswith("ami-"):
            raise ValueError(f"Invalid AMI ID format: {ami.id}")
            
        pulumi.log.info(f"Found Amazon Linux 2023 AMI: {ami.id} (Name: {ami.name})")
        return ami.id
    except Exception as e:
        pulumi.log.error(f"Error finding Amazon Linux 2023 AMI: {str(e)}")
        
        # Фоллбэк на Amazon Linux 2 в случае проблем с 2023
        try:
            pulumi.log.info(f"Falling back to Amazon Linux 2 AMI")
            fallback_ami = aws.ec2.get_ami(
                most_recent=True,
                owners=["amazon"],
                filters=[
                    aws.ec2.GetAmiFilterArgs(
                        name="name", 
                        values=["amzn2-ami-hvm-*-x86_64-gp2"]
                    ),
                    aws.ec2.GetAmiFilterArgs(
                        name="state", 
                        values=["available"]
                    )
                ]
            )
            pulumi.log.info(f"Found fallback Amazon Linux 2 AMI: {fallback_ami.id} (Name: {fallback_ami.name})")
            return fallback_ami.id
        except Exception as fallback_error:
            pulumi.log.error(f"Error finding fallback AMI: {str(fallback_error)}")
            return None

# Получить актуальные AMI ID
if use_fixed_ami:
    # Находим AMI для бастиона, если его ещё нет
    if not ami_bastion_id:
        found_ami = get_amazon_linux2_ami()
        if found_ami:
            ami_bastion_id = found_ami
            pulumi.log.info(f"Using freshly found AMI for bastion: {ami_bastion_id}")
            pulumi.log.warn(f"Consider updating Pulumi config manually with this AMI ID for future stability")
        else:
            pulumi.log.warn("Failed to find AMI for bastion - deployment may fail")
    else:
        pulumi.log.info(f"Using cached AMI for bastion: {ami_bastion_id}")
    
    # Находим AMI для SSM инстанса, если его ещё нет
    if not ami_ssm_id:
        if ami_bastion_id:
            # Use the same AMI for SSM as for the bastion
            ami_ssm_id = ami_bastion_id
            pulumi.log.info(f"Using same AMI for SSM bastion: {ami_ssm_id}")
            pulumi.log.warn(f"Consider updating Pulumi config manually with this AMI ID for future stability")
        else:
            found_ami = get_amazon_linux2_ami()
            if found_ami:
                ami_ssm_id = found_ami
                pulumi.log.info(f"Using freshly found AMI for SSM bastion: {ami_ssm_id}")
                pulumi.log.warn(f"Consider updating Pulumi config manually with this AMI ID for future stability")
            else:
                pulumi.log.warn("Failed to find AMI for SSM bastion - deployment may fail")
    else:
        pulumi.log.info(f"Using cached AMI for SSM bastion: {ami_ssm_id}")

# Kafka configuration
kafka_enabled = config.get_bool("kafka_enabled") or False
kafka_version = config.get("kafka_version") or "3.4.0"
kafka_replication_factor = config.get_int("kafka_replication_factor") or 3
kafka_min_insync_replicas = config.get_int("kafka_min_insync_replicas") or 2
kafka_num_partitions = config.get_int("kafka_num_partitions") or 6
kafka_retention_hours = config.get_int("kafka_retention_hours") or 168
kafka_instance_type = config.get("kafka_instance_type") or "kafka.t3.small"
kafka_node_count = config.get_int("amount_of_nodes") or 3

# AWS-specific configuration
aws_config = Config("aws")
region = aws_config.require("region")
account_id = config.get_int("account_id")

# Create security groups
# Security group for EKS control plane
control_plane_sg = aws.ec2.SecurityGroup(
    f"{environment_name}-eks-control-plane-sg",
    vpc_id=vpc_id,
    description=f"Security group for EKS control plane in {environment_name}",
    tags={
        "Name": f"{environment_name}-eks-control-plane-sg",
        "Environment": environment_name
    }
)

# Security group for EKS worker nodes
worker_node_sg = aws.ec2.SecurityGroup(
    f"{environment_name}-eks-worker-node-sg",
    vpc_id=vpc_id,
    description=f"Security group for EKS worker nodes in {environment_name}",
    tags={
        "Name": f"{environment_name}-eks-worker-node-sg",
        "Environment": environment_name
    }
)

# Security group for EKS load balancers
eks_lb_sg = aws.ec2.SecurityGroup(
    f"{environment_name}-eks-lb-sg",
    vpc_id=vpc_id,
    description=f"Security group for EKS load balancers in {environment_name}",
    tags={
        "Name": f"{environment_name}-eks-lb-sg",
        "Environment": environment_name
    }
)

# Security group for SSH access
ec2_ssh_sg = aws.ec2.SecurityGroup(
    f"{environment_name}-ec2-ssh-sg",
    vpc_id=vpc_id,
    description=f"Security group for SSH access in {environment_name}",
    ingress=[
        aws.ec2.SecurityGroupIngressArgs(
            from_port=22,
            to_port=22,
            protocol="tcp",
            cidr_blocks=["0.0.0.0/0"],
            description="Allow SSH from anywhere"
        )
    ],
    egress=[
        aws.ec2.SecurityGroupEgressArgs(
            from_port=0,
            to_port=0,
            protocol="-1",
            cidr_blocks=["0.0.0.0/0"],
            description="Allow all outbound traffic"
        )
    ],
    tags={
        "Name": f"{environment_name}-ec2-ssh-sg",
        "Environment": environment_name
    }
)

# Configure security group rules
# Control plane to worker nodes
control_plane_to_worker = aws.ec2.SecurityGroupRule(
    f"{environment_name}-control-plane-to-worker",
    type="ingress",
    from_port=0,
    to_port=65535,
    protocol="tcp",
    source_security_group_id=control_plane_sg.id,
    security_group_id=worker_node_sg.id,
    description="Allow all traffic from control plane to worker nodes"
)

# Worker nodes to control plane
worker_to_control_plane = aws.ec2.SecurityGroupRule(
    f"{environment_name}-worker-to-control-plane",
    type="ingress",
    from_port=443,
    to_port=443,
    protocol="tcp",
    source_security_group_id=worker_node_sg.id,
    security_group_id=control_plane_sg.id,
    description="Allow HTTPS from worker nodes to control plane"
)

# Worker nodes to worker nodes
worker_to_worker = aws.ec2.SecurityGroupRule(
    f"{environment_name}-worker-to-worker",
    type="ingress",
    from_port=0,
    to_port=65535,
    protocol="-1",
    source_security_group_id=worker_node_sg.id,
    security_group_id=worker_node_sg.id,
    description="Allow all traffic between worker nodes"
)

# Worker nodes outbound
worker_outbound = aws.ec2.SecurityGroupRule(
    f"{environment_name}-worker-outbound",
    type="egress",
    from_port=0,
    to_port=0,
    protocol="-1",
    cidr_blocks=["0.0.0.0/0"],
    security_group_id=worker_node_sg.id,
    description="Allow all outbound traffic from worker nodes"
)

# Create EKS cluster
eks_cluster = aws.eks.Cluster(
    f"{environment_name}-eks",
    name=cluster_name,
    role_arn=eks_role_arn,
    vpc_config=aws.eks.ClusterVpcConfigArgs(
        subnet_ids=private_subnet_ids,
        security_group_ids=[control_plane_sg.id],
        endpoint_private_access=True,
        endpoint_public_access=not private_cluster,
    ),
    encryption_config=aws.eks.ClusterEncryptionConfigArgs(
        provider=aws.eks.ClusterEncryptionConfigProviderArgs(
            key_arn=kms_key_arn
        ),
        resources=["secrets"]
    ),
    tags={
        "Name": cluster_name,
        "Environment": environment_name
    }
)

# Create EKS node group
eks_node_group = aws.eks.NodeGroup(
    f"{environment_name}-node-group",
    cluster_name=eks_cluster.name,
    node_group_name=f"{environment_name}-workers",
    node_role_arn=node_role_arn,
    subnet_ids=private_subnet_ids,
    instance_types=[node_type],
    scaling_config=aws.eks.NodeGroupScalingConfigArgs(
        desired_size=node_count,
        min_size=node_count,
        max_size=max_node_count
    ),
    update_config=aws.eks.NodeGroupUpdateConfigArgs(
        max_unavailable=1
    ),
    # Используем remote_access только если есть ключ
    remote_access=aws.eks.NodeGroupRemoteAccessArgs(
        ec2_ssh_key=ssh_key_nodegroup,
        source_security_group_ids=[ec2_ssh_sg.id]
    ) if nodegroup_keypair else None,
    tags={
        "Name": f"{environment_name}-node-group",
        "Environment": environment_name
    }
)

# Create RDS security group
rds_sg = aws.ec2.SecurityGroup(
    f"{environment_name}-rds-sg",
    vpc_id=vpc_id,
    description=f"Security group for RDS in {environment_name}",
    ingress=[
        aws.ec2.SecurityGroupIngressArgs(
            from_port=5432,
            to_port=5432,
            protocol="tcp",
            security_groups=[worker_node_sg.id],
            description="Allow PostgreSQL from EKS workers"
        )
    ],
    egress=[
        aws.ec2.SecurityGroupEgressArgs(
            from_port=0,
            to_port=0,
            protocol="-1",
            cidr_blocks=["0.0.0.0/0"],
            description="Allow all outbound traffic"
        )
    ],
    tags={
        "Name": f"{environment_name}-rds-sg",
        "Environment": environment_name
    }
)

# Create RDS subnet group
rds_subnet_group = aws.rds.SubnetGroup(
    f"{environment_name}-rds-subnet-group",
    subnet_ids=private_subnet_ids,
    tags={
        "Name": f"{environment_name}-rds-subnet-group",
        "Environment": environment_name
    }
)

# Generate random password for RDS
db_password = random.RandomPassword(
    f"{environment_name}-db-password",
    length=16,
    special=False
)

# Create RDS instance
rds_instance = aws.rds.Instance(
    f"{environment_name}-db",
    engine=db_engine,
    engine_version=db_engine_version,
    instance_class=db_instance_class,
    allocated_storage=20,
    storage_type="gp2",
    db_name="appdb",
    username="dbadmin",
    password=db_password.result,
    vpc_security_group_ids=[rds_sg.id],
    db_subnet_group_name=rds_subnet_group.name,
    skip_final_snapshot=True,
    backup_retention_period=7,
    publicly_accessible=False,  # Ensure it's not publicly accessible for security
    multi_az=False,  # Use single AZ for development/testing
    apply_immediately=True,  # Apply changes immediately
    tags={
        "Name": f"{environment_name}-db",
        "Environment": environment_name
    }
)

# Create SFTP server
# Создаем его даже без SSH ключа, но с доступом через SSM для безопасности
sftp_instance = None
sftp_elastic_ip = None
# Всегда создаем SFTP сервер независимо от наличия ключа
if True:
    # Получаем AMI ID для SFTP сервера
    ami_id = ami_bastion_id
    
    # Если у нас нет валидного AMI ID, находим новый
    if not ami_id:
        found_ami = get_amazon_linux2_ami()
        if found_ami:
            ami_id = found_ami
            pulumi.log.info(f"Using freshly found AMI for SFTP server: {ami_id}")
            
            # Запоминаем AMI ID в переменной (но не в конфигурации)
            if use_fixed_ami:
                ami_bastion_id = ami_id
                pulumi.log.warn(f"Found new AMI ID: {ami_id}. Consider adding it to your stack configuration for future stability.")
        else:
            pulumi.log.error("Failed to find valid AMI for SFTP server - deployment will likely fail")
    else:
        pulumi.log.info(f"Using configured AMI for SFTP server: {ami_id}")
    
    user_data = f"""#!/bin/bash
echo "Setting up SFTP server with SSM..."
yum update -y
yum install -y unzip
amazon-linux-extras install -y epel
yum install -y s3fs-fuse

# Установка AWS CLI
curl "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o "awscliv2.zip"
unzip awscliv2.zip
./aws/install

# Установка/настройка SSM агента для удаленного доступа без SSH
# В Amazon Linux 2023 SSM агент уже установлен, но нужно убедиться
if [ -f /etc/os-release ] && grep -q "Amazon Linux 2023" /etc/os-release; then
    echo "Running on Amazon Linux 2023, SSM agent should be pre-installed"
    systemctl status amazon-ssm-agent || yum install -y amazon-ssm-agent
else
    echo "Running on earlier Amazon Linux, installing SSM agent"
    yum install -y amazon-ssm-agent
fi

systemctl enable amazon-ssm-agent
systemctl start amazon-ssm-agent
"""
    
    sftp_instance = aws.ec2.Instance(
        f"{environment_name}-sftp-server",
        ami=ami_id,
        instance_type=sftp_instance_type,
        subnet_id=public_subnet_ids[0],
        vpc_security_group_ids=[ec2_ssh_sg.id],
        key_name=ssh_key_bastion if bastion_keypair else None,  # Используем созданный ключ или SSM
        iam_instance_profile=aws.iam.InstanceProfile(
            f"{environment_name}-sftp-instance-profile",
            role=s3_role_arn.split("/")[-1] if isinstance(s3_role_arn, str) else s3_role_arn.apply(lambda arn: arn.split("/")[-1])
        ).name,
        user_data=user_data,
        tags={
            "Name": f"{environment_name}-sftp-server",
            "Environment": environment_name
        }
    )
    
    sftp_elastic_ip = aws.ec2.Eip(
        f"{environment_name}-sftp-eip",
        instance=sftp_instance.id,
        tags={
            "Name": f"{environment_name}-sftp-eip",
            "Environment": environment_name
        }
    )

# Create SSM bastion in private subnet if users are specified
ssm_bastion_instance = None
if ssm_bastion_users:
    # Получаем AMI ID для SSM бастиона
    ami_id = ami_ssm_id
    
    # Если у нас нет валидного AMI ID, используем бастионный AMI или находим новый
    if not ami_id:
        if ami_bastion_id:
            ami_id = ami_bastion_id
            pulumi.log.info(f"Using bastion AMI for SSM bastion: {ami_id}")
        else:
            found_ami = get_amazon_linux2_ami()
            if found_ami:
                ami_id = found_ami
                pulumi.log.info(f"Using freshly found AMI for SSM bastion: {ami_id}")
                
                # Запоминаем AMI ID в переменной (но не в конфигурации)
                if use_fixed_ami:
                    ami_ssm_id = ami_id
                    pulumi.log.warn(f"Found new AMI ID: {ami_id}. Consider adding it to your stack configuration for future stability.")
            else:
                pulumi.log.error("Failed to find valid AMI for SSM bastion - deployment will likely fail")
    else:
        pulumi.log.info(f"Using configured AMI for SSM bastion: {ami_id}")
    
    # Create IAM role for SSM bastion
    ssm_bastion_role = aws.iam.Role(
        f"{environment_name}-ssm-bastion-role",
        assume_role_policy=json.dumps({
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Effect": "Allow",
                    "Principal": {
                        "Service": "ec2.amazonaws.com"
                    },
                    "Action": "sts:AssumeRole"
                }
            ]
        })
    )
    
    # Attach SSM policy to role
    ssm_policy_attachment = aws.iam.RolePolicyAttachment(
        f"{environment_name}-ssm-policy-attachment",
        role=ssm_bastion_role.name,
        policy_arn="arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
    )
    
    # Create instance profile
    ssm_instance_profile = aws.iam.InstanceProfile(
        f"{environment_name}-ssm-instance-profile",
        role=ssm_bastion_role.name
    )
    
    user_data = """#!/bin/bash
echo "Setting up SSM bastion host..."
yum update -y
yum install -y unzip jq
# Install kubectl
curl -LO "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
chmod +x kubectl
mv kubectl /usr/local/bin/
# Install AWS CLI
curl "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o "awscliv2.zip"
unzip awscliv2.zip
./aws/install
"""
    
    ssm_bastion_instance = aws.ec2.Instance(
        f"{environment_name}-ssm-bastion",
        ami=ami_id,
        instance_type=ssm_instance_type,
        subnet_id=private_subnet_ids[0],
        vpc_security_group_ids=[worker_node_sg.id],
        iam_instance_profile=ssm_instance_profile.name,
        user_data=user_data,
        tags={
            "Name": f"{environment_name}-ssm-bastion",
            "Environment": environment_name
        }
    )

# Create MSK cluster if enabled
msk_cluster = None
if kafka_enabled:
    # Create MSK security group
    msk_sg = aws.ec2.SecurityGroup(
        f"{environment_name}-msk-sg",
        vpc_id=vpc_id,
        description=f"Security group for MSK in {environment_name}",
        ingress=[
            aws.ec2.SecurityGroupIngressArgs(
                from_port=9092,
                to_port=9094,
                protocol="tcp",
                security_groups=[worker_node_sg.id],
                description="Allow Kafka from EKS workers"
            )
        ],
        egress=[
            aws.ec2.SecurityGroupEgressArgs(
                from_port=0,
                to_port=0,
                protocol="-1",
                cidr_blocks=["0.0.0.0/0"],
                description="Allow all outbound traffic"
            )
        ],
        tags={
            "Name": f"{environment_name}-msk-sg",
            "Environment": environment_name
        }
    )
    
    # Create MSK configuration
    msk_config = aws.msk.Configuration(
        f"{environment_name}-msk-config",
        kafka_versions=[kafka_version],
        server_properties=f"""
"""
Compute AWS Stack for Pulumi Multi-Stack Architecture

This stack manages AWS compute resources:
- EKS cluster
- EKS node groups
- RDS databases
- Security groups
- EC2 instances (bastion, SFTP)
"""

import pulumi
import pulumi_aws as aws
import pulumi_random as random
import json
from pulumi import Config

# Load configuration
config = Config()
environment_name = config.require("environment_name")
target_cloud = config.require("target_cloud")

# Get inputs from network and IAM stacks
inputs_config = Config("inputs")
vpc_id = inputs_config.require("vpc_id")
vpc_cidr = inputs_config.require("vpc_cidr")
public_subnet_ids = inputs_config.require_object("public_subnet_ids")
private_subnet_ids = inputs_config.require_object("private_subnet_ids")
availability_zones = inputs_config.require_object("availability_zones")
eks_role_arn = inputs_config.require("eks_role_arn")
node_role_arn = inputs_config.require("node_role_arn")
s3_role_arn = inputs_config.require("s3_role_arn")
kms_key_arn = inputs_config.require("kms_key_arn")
kms_key_id = inputs_config.require("kms_key_id")

# Cluster configuration
cluster_name = config.get("cluster_name") or environment_name
node_count = config.get_int("node_count") or 2
max_node_count = config.get_int("max_node_count") or 2
node_type = config.get("node_type") or "t3.medium"
private_cluster = config.get_bool("private_cluster") or False

# Database configuration
# Amazon RDS requires using engine="postgres", not "postgresql"
db_engine_config = config.get("db_engine")
db_engine = "postgres"  # Always use "postgres" for RDS
if db_engine_config and db_engine_config != "postgres":
    pulumi.log.warn(f"Overriding db_engine from '{{db_engine_config}}' to 'postgres' for RDS compatibility")
    # Cannot change configuration dynamically via config.set()

db_engine_version = config.get("db_engine_version") or "15.3"  # Using a version that's available in RDS
# Check for interpolation in the value
db_instance_class_config = config.get("db_instance_class")
if db_instance_class_config and "${" in db_instance_class_config:
    pulumi.log.warn(f"Found variable interpolation in db_instance_class: '{{db_instance_class_config}}'. Using default value.")
    db_instance_class = "db.t3.micro"  # Use a reliable default value
else:
    db_instance_class = db_instance_class_config or "db.t3.micro"

# EC2 configuration - SSH keys
# Create or use existing SSH keys
bastion_key_name = f"{{environment_name}}-bastion-key"
nodegroup_key_name = f"{{environment_name}}-nodegroup-key"
builder_key_name = f"{{environment_name}}-builder-key"

# Custom configuration of key names (optional)
ssh_key_bastion = config.get("ssh_key_bastion") or bastion_key_name
ssh_key_nodegroup = config.get("ssh_key_nodegroup") or nodegroup_key_name
ssh_key_builder = config.get("ssh_key_builder") or builder_key_name

# Get public keys from configuration
# Expected format: "ssh-rsa AAAAB3NzaC1yc2E... user@host"
# Can be obtained from the file ~/.ssh/id_rsa.pub or created: ssh-keygen -t rsa -b 4096
ssh_public_bastion_key = config.get("ssh_public_bastion_key")
ssh_public_builder_key = config.get("ssh_public_builder_key")
ssh_public_nodegroup_key = config.get("ssh_public_nodegroup_key")

# Create AWS Key Pairs from public keys
bastion_keypair = None
nodegroup_keypair = None
builder_keypair = None

# Function to check the format of a public SSH key
def is_valid_ssh_key(key_string):
    """Checks if a string looks like a public SSH key"""
    if not key_string:
        return False
    
    # Minimal check of the key format (must start with 'ssh-rsa', 'ssh-ed25519', etc.)
    # and have a minimum length
    key_parts = key_string.split()
    if len(key_parts) < 2:
        return False
    
    if not any(key_parts[0].startswith(prefix) for prefix in ['ssh-rsa', 'ssh-ed25519', 'ssh-dss', 'ecdsa-sha2-']):
        return False
    
    # Check for the presence of key data (the second part)
    if len(key_parts[1]) < 10:  # Minimum length of key data
        return False
    
    return True

# Create a Key Pair for the bastion if a public key is provided
if ssh_public_bastion_key:
    # Check the key format
    if is_valid_ssh_key(ssh_public_bastion_key):
        try:
            bastion_keypair = aws.ec2.KeyPair(
                bastion_key_name,
                key_name=ssh_key_bastion,
                public_key=ssh_public_bastion_key,
                tags={
                    "Name": ssh_key_bastion,
                    "Environment": environment_name
                }
            )
            pulumi.log.info(f"Created AWS Key Pair for bastion: {{ssh_key_bastion}}")
        except Exception as e:
            pulumi.log.error(f"Failed to create bastion key pair: {{str(e)}}")
    else:
        pulumi.log.error(f"Invalid SSH public key format for bastion. Key should start with 'ssh-rsa', 'ssh-ed25519', etc.")

# Create a Key Pair for the EKS nodes if a public key is provided
if ssh_public_nodegroup_key:
    # Check the key format
    if is_valid_ssh_key(ssh_public_nodegroup_key):
        try:
            nodegroup_keypair = aws.ec2.KeyPair(
                nodegroup_key_name,
                key_name=ssh_key_nodegroup,
                public_key=ssh_public_nodegroup_key,
                tags={
                    "Name": ssh_key_nodegroup,
                    "Environment": environment_name
                }
            )
            pulumi.log.info(f"Created AWS Key Pair for nodegroup: {{ssh_key_nodegroup}}")
        except Exception as e:
            pulumi.log.error(f"Failed to create nodegroup key pair: {{str(e)}}")
    else:
        pulumi.log.error(f"Invalid SSH public key format for nodegroup. Key should start with 'ssh-rsa', 'ssh-ed25519', etc.")

# Create a Key Pair for the builder if a public key is provided
if ssh_public_builder_key:
    # Check the key format
    if is_valid_ssh_key(ssh_public_builder_key):
        try:
            builder_keypair = aws.ec2.KeyPair(
                builder_key_name,
                key_name=ssh_key_builder,
                public_key=ssh_public_builder_key,
                tags={
                    "Name": ssh_key_builder,
                    "Environment": environment_name
                }
            )
            pulumi.log.info(f"Created AWS Key Pair for builder: {{ssh_key_builder}}")
        except Exception as e:
            pulumi.log.error(f"Failed to create builder key pair: {{str(e)}}")
    else:
        pulumi.log.error(f"Invalid SSH public key format for builder. Key should start with 'ssh-rsa', 'ssh-ed25519', etc.")

# SSM bastion settings
ssm_bastion_users_str = config.get("ssm_bastion_users") or ""
ssm_bastion_users = [user.strip() for user in ssm_bastion_users_str.split(',')] if ssm_bastion_users_str else []

# Instance types from configuration
sftp_instance_type = config.get("sftp_instance_type") or "t3.micro"
ssm_instance_type = config.get("ssm_instance_type") or "t3.micro"

# AMI IDs configuration
# If true, the AMI will be static once chosen, preventing instance recreation on AMI updates
use_fixed_ami = config.get_bool("use_fixed_ami") or True
# AMI IDs from configuration (will be used if provided)
# Reset AMI IDs if they are invalid to force re-lookup
ami_bastion_id_config = config.get("ami_bastion_id")
ami_worker_id_config = config.get("ami_worker_id")
ami_ssm_id_config = config.get("ami_ssm_id")

# Check if the AMI exists in the current region
def verify_ami_exists(ami_id, label=""):
    """
    Checks if the specified AMI exists in the current region
    Returns True if the AMI is valid and exists, otherwise False
    """
    if not ami_id or not ami_id.startswith("ami-"):
        return False
        
    try:
        # Try to get information about the AMI
        ami = aws.ec2.get_ami(
            filters=[
                aws.ec2.GetAmiFilterArgs(name="image-id", values=[ami_id]),
                aws.ec2.GetAmiFilterArgs(name="state", values=["available"])
            ],
            owners=["amazon", "self", "aws-marketplace"]
        )
        pulumi.log.info(f"Verified AMI {{ami_id}} exists: {{ami.name}} ({{label}})")
        return True
    except Exception as e:
        pulumi.log.warn(f"AMI {{ami_id}} not found in current region or not available: {{str(e)}}")
        return False

# Verify and potentially reset AMI IDs
ami_bastion_id = ami_bastion_id_config if verify_ami_exists(ami_bastion_id_config, "bastion") else None
ami_worker_id = ami_worker_id_config if verify_ami_exists(ami_worker_id_config, "worker") else None 
ami_ssm_id = ami_ssm_id_config if verify_ami_exists(ami_ssm_id_config, "ssm") else None

# Check the validity of AMI IDs and issue warnings for invalid ones
if ami_bastion_id_config and not ami_bastion_id:
    pulumi.log.warn(f"Invalid or unavailable bastion AMI ID in config: {{ami_bastion_id_config}}. Will find a new one.")
    
if ami_worker_id_config and not ami_worker_id:
    pulumi.log.warn(f"Invalid or unavailable worker AMI ID in config: {{ami_worker_id_config}}. Will find a new one.")
    
if ami_ssm_id_config and not ami_ssm_id:
    pulumi.log.warn(f"Invalid or unavailable SSM AMI ID in config: {{ami_ssm_id_config}}. Will find a new one.")

# Function to find the latest Amazon Linux 2023 AMI
def get_amazon_linux2_ami():
    """
    Finds the most recent Amazon Linux 2023 AMI
    with additional validation.
    """
    try:
        # Get current region
        current_region = aws_config.get("region") or "us-east-1"
        pulumi.log.info(f"Finding latest Amazon Linux 2023 AMI in region {{current_region}}")
        
        ami = aws.ec2.get_ami(
            most_recent=True,
            owners=["amazon"],
            filters=[
                # Amazon Linux 2023 AMI pattern
                aws.ec2.GetAmiFilterArgs(
                    name="name", 
                    values=["al2023-ami-2023.*-x86_64"]
                ),
                aws.ec2.GetAmiFilterArgs(
                    name="state", 
                    values=["available"]
                ),
                aws.ec2.GetAmiFilterArgs(
                    name="architecture",
                    values=["x86_64"]
                ),
                aws.ec2.GetAmiFilterArgs(
                    name="root-device-type",
                    values=["ebs"]
                )
            ]
        )
        
        # Check that the ID has the correct format
        if not ami.id or not ami.id.startswith("ami-"):
            raise ValueError(f"Invalid AMI ID format: {{ami.id}}")
            
        pulumi.log.info(f"Found Amazon Linux 2023 AMI: {{ami.id}} (Name: {{ami.name}})")
        return ami.id
    except Exception as e:
        pulumi.log.error(f"Error finding Amazon Linux 2023 AMI: {{str(e)}}")
        
        # Fallback to Amazon Linux 2 in case of problems with 2023
        try:
            pulumi.log.info(f"Falling back to Amazon Linux 2 AMI")
            fallback_ami = aws.ec2.get_ami(
                most_recent=True,
                owners=["amazon"],
                filters=[
                    aws.ec2.GetAmiFilterArgs(
                        name="name", 
                        values=["amzn2-ami-hvm-*-x86_64-gp2"]
                    ),
                    aws.ec2.GetAmiFilterArgs(
                        name="state", 
                        values=["available"]
                    )
                ]
            )
            pulumi.log.info(f"Found fallback Amazon Linux 2 AMI: {{fallback_ami.id}} (Name: {{fallback_ami.name}})")
            return fallback_ami.id
        except Exception as fallback_error:
            pulumi.log.error(f"Error finding fallback AMI: {{str(fallback_error)}}")
            return None

# Get current AMI IDs
if use_fixed_ami:
    # Find an AMI for the bastion if it doesn't exist yet
    if not ami_bastion_id:
        found_ami = get_amazon_linux2_ami()
        if found_ami:
            ami_bastion_id = found_ami
            pulumi.log.info(f"Using freshly found AMI for bastion: {{ami_bastion_id}}")
            pulumi.log.warn(f"Consider updating Pulumi config manually with this AMI ID for future stability")
        else:
            pulumi.log.warn("Failed to find AMI for bastion - deployment may fail")
    else:
        pulumi.log.info(f"Using cached AMI for bastion: {{ami_bastion_id}}")
    
    # Find an AMI for the SSM instance if it doesn't exist yet
    if not ami_ssm_id:
        if ami_bastion_id:
            # Use the same AMI for SSM as for the bastion
            ami_ssm_id = ami_bastion_id
            pulumi.log.info(f"Using same AMI for SSM bastion: {{ami_ssm_id}}")
            pulumi.log.warn(f"Consider updating Pulumi config manually with this AMI ID for future stability")
        else:
            found_ami = get_amazon_linux2_ami()
            if found_ami:
                ami_ssm_id = found_ami
                pulumi.log.info(f"Using freshly found AMI for SSM bastion: {{ami_ssm_id}}")
                pulumi.log.warn(f"Consider updating Pulumi config manually with this AMI ID for future stability")
            else:
                pulumi.log.warn("Failed to find AMI for SSM bastion - deployment may fail")
    else:
        pulumi.log.info(f"Using cached AMI for SSM bastion: {{ami_ssm_id}}")

# Kafka configuration
kafka_enabled = config.get_bool("kafka_enabled") or False
kafka_version = config.get("kafka_version") or "3.4.0"
kafka_replication_factor = config.get_int("kafka_replication_factor") or 3
kafka_min_insync_replicas = config.get_int("kafka_min_insync_replicas") or 2
kafka_num_partitions = config.get_int("kafka_num_partitions") or 6
kafka_retention_hours = config.get_int("kafka_retention_hours") or 168
kafka_instance_type = config.get("kafka_instance_type") or "kafka.t3.small"
kafka_node_count = config.get_int("amount_of_nodes") or 3

# AWS-specific configuration
aws_config = Config("aws")
region = aws_config.require("region")
account_id = config.get_int("account_id")

# Create security groups
# Security group for EKS control plane
control_plane_sg = aws.ec2.SecurityGroup(
    f"{{environment_name}}-eks-control-plane-sg",
    vpc_id=vpc_id,
    description=f"Security group for EKS control plane in {{environment_name}}",
    tags={
        "Name": f"{{environment_name}}-eks-control-plane-sg",
        "Environment": environment_name
    }
)

# Security group for EKS worker nodes
worker_node_sg = aws.ec2.SecurityGroup(
    f"{{environment_name}}-eks-worker-node-sg",
    vpc_id=vpc_id,
    description=f"Security group for EKS worker nodes in {{environment_name}}",
    tags={
        "Name": f"{{environment_name}}-eks-worker-node-sg",
        "Environment": environment_name
    }
)

# Security group for EKS load balancers
eks_lb_sg = aws.ec2.SecurityGroup(
    f"{{environment_name}}-eks-lb-sg",
    vpc_id=vpc_id,
    description=f"Security group for EKS load balancers in {{environment_name}}",
    tags={
        "Name": f"{{environment_name}}-eks-lb-sg",
        "Environment": environment_name
    }
)

# Security group for SSH access
ec2_ssh_sg = aws.ec2.SecurityGroup(
    f"{{environment_name}}-ec2-ssh-sg",
    vpc_id=vpc_id,
    description=f"Security group for SSH access in {{environment_name}}",
    ingress=[
        aws.ec2.SecurityGroupIngressArgs(
            from_port=22,
            to_port=22,
            protocol="tcp",
            cidr_blocks=["0.0.0.0/0"],
            description="Allow SSH from anywhere"
        )
    ],
    egress=[
        aws.ec2.SecurityGroupEgressArgs(
            from_port=0,
            to_port=0,
            protocol="-1",
            cidr_blocks=["0.0.0.0/0"],
            description="Allow all outbound traffic"
        )
    ],
    tags={
        "Name": f"{{environment_name}}-ec2-ssh-sg",
        "Environment": environment_name
    }
)

# Configure security group rules
# Control plane to worker nodes
control_plane_to_worker = aws.ec2.SecurityGroupRule(
    f"{{environment_name}}-control-plane-to-worker",
    type="ingress",
    from_port=0,
    to_port=65535,
    protocol="tcp",
    source_security_group_id=control_plane_sg.id,
    security_group_id=worker_node_sg.id,
    description="Allow all traffic from control plane to worker nodes"
)

# Worker nodes to control plane
worker_to_control_plane = aws.ec2.SecurityGroupRule(
    f"{{environment_name}}-worker-to-control-plane",
    type="ingress",
    from_port=443,
    to_port=443,
    protocol="tcp",
    source_security_group_id=worker_node_sg.id,
    security_group_id=control_plane_sg.id,
    description="Allow HTTPS from worker nodes to control plane"
)

# Worker nodes to worker nodes
worker_to_worker = aws.ec2.SecurityGroupRule(
    f"{{environment_name}}-worker-to-worker",
    type="ingress",
    from_port=0,
    to_port=65535,
    protocol="-1",
    source_security_group_id=worker_node_sg.id,
    security_group_id=worker_node_sg.id,
    description="Allow all traffic between worker nodes"
)

# Worker nodes outbound
worker_outbound = aws.ec2.SecurityGroupRule(
    f"{{environment_name}}-worker-outbound",
    type="egress",
    from_port=0,
    to_port=0,
    protocol="-1",
    cidr_blocks=["0.0.0.0/0"],
    security_group_id=worker_node_sg.id,
    description="Allow all outbound traffic from worker nodes"
)

# Create EKS cluster
eks_cluster = aws.eks.Cluster(
    f"{{environment_name}}-eks",
    name=cluster_name,
    role_arn=eks_role_arn,
    vpc_config=aws.eks.ClusterVpcConfigArgs(
        subnet_ids=private_subnet_ids,
        security_group_ids=[control_plane_sg.id],
        endpoint_private_access=True,
        endpoint_public_access=not private_cluster,
    ),
    encryption_config=aws.eks.ClusterEncryptionConfigArgs(
        provider=aws.eks.ClusterEncryptionConfigProviderArgs(
            key_arn=kms_key_arn
        ),
        resources=["secrets"]
    ),
    tags={
        "Name": cluster_name,
        "Environment": environment_name
    }
)

# Create EKS node group
eks_node_group = aws.eks.NodeGroup(
    f"{{environment_name}}-node-group",
    cluster_name=eks_cluster.name,
    node_group_name=f"{{environment_name}}-workers",
    node_role_arn=node_role_arn,
    subnet_ids=private_subnet_ids,
    instance_types=[node_type],
    scaling_config=aws.eks.NodeGroupScalingConfigArgs(
        desired_size=node_count,
        min_size=node_count,
        max_size=max_node_count
    ),
    update_config=aws.eks.NodeGroupUpdateConfigArgs(
        max_unavailable=1
    ),
    # Use remote_access only if there is a key
    remote_access=aws.eks.NodeGroupRemoteAccessArgs(
        ec2_ssh_key=ssh_key_nodegroup,
        source_security_group_ids=[ec2_ssh_sg.id]
    ) if nodegroup_keypair else None,
    tags={
        "Name": f"{{environment_name}}-node-group",
        "Environment": environment_name
    }
)

# Create RDS security group
rds_sg = aws.ec2.SecurityGroup(
    f"{{environment_name}}-rds-sg",
    vpc_id=vpc_id,
    description=f"Security group for RDS in {{environment_name}}",
    ingress=[
        aws.ec2.SecurityGroupIngressArgs(
            from_port=5432,
            to_port=5432,
            protocol="tcp",
            security_groups=[worker_node_sg.id],
            description="Allow PostgreSQL from EKS workers"
        )
    ],
    egress=[
        aws.ec2.SecurityGroupEgressArgs(
            from_port=0,
            to_port=0,
            protocol="-1",
            cidr_blocks=["0.0.0.0/0"],
            description="Allow all outbound traffic"
        )
    ],
    tags={
        "Name": f"{{environment_name}}-rds-sg",
        "Environment": environment_name
    }
)

# Create RDS subnet group
rds_subnet_group = aws.rds.SubnetGroup(
    f"{{environment_name}}-rds-subnet-group",
    subnet_ids=private_subnet_ids,
    tags={
        "Name": f"{{environment_name}}-rds-subnet-group",
        "Environment": environment_name
    }
)

# Generate random password for RDS
db_password = random.RandomPassword(
    f"{{environment_name}}-db-password",
    length=16,
    special=False
)

# Create RDS instance
rds_instance = aws.rds.Instance(
    f"{{environment_name}}-db",
    engine=db_engine,
    engine_version=db_engine_version,
    instance_class=db_instance_class,
    allocated_storage=20,
    storage_type="gp2",
    db_name="appdb",
    username="dbadmin",
    password=db_password.result,
    vpc_security_group_ids=[rds_sg.id],
    db_subnet_group_name=rds_subnet_group.name,
    skip_final_snapshot=True,
    backup_retention_period=7,
    publicly_accessible=False,  # Ensure it's not publicly accessible for security
    multi_az=False,  # Use single AZ for development/testing
    apply_immediately=True,  # Apply changes immediately
    tags={
        "Name": f"{{environment_name}}-db",
        "Environment": environment_name
    }
)

# Create SFTP server
# Create it even without an SSH key, but with access via SSM for security
sftp_instance = None
sftp_elastic_ip = None
# Always create an SFTP server regardless of the presence of a key
if True:
    # Get the AMI ID for the SFTP server
    ami_id = ami_bastion_id
    
    # If we don't have a valid AMI ID, find a new one
    if not ami_id:
        found_ami = get_amazon_linux2_ami()
        if found_ami:
            ami_id = found_ami
            pulumi.log.info(f"Using freshly found AMI for SFTP server: {{ami_id}}")
            
            # Store the AMI ID in a variable (but not in the configuration)
            if use_fixed_ami:
                ami_bastion_id = ami_id
                pulumi.log.warn(f"Found new AMI ID: {{ami_id}}. Consider adding it to your stack configuration for future stability.")
        else:
            pulumi.log.error("Failed to find valid AMI for SFTP server - deployment will likely fail")
    else:
        pulumi.log.info(f"Using configured AMI for SFTP server: {{ami_id}}")
    
    user_data = f"""#!/bin/bash
echo "Setting up SFTP server with SSM..."
yum update -y
yum install -y unzip
amazon-linux-extras install -y epel
yum install -y s3fs-fuse

# Install AWS CLI
curl "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o "awscliv2.zip"
unzip awscliv2.zip
./aws/install

# Install/configure SSM agent for remote access without SSH
# In Amazon Linux 2023, the SSM agent is already installed, but we need to make sure
if [ -f /etc/os-release ] && grep -q "Amazon Linux 2023" /etc/os-release; then
    echo "Running on Amazon Linux 2023, SSM agent should be pre-installed"
    systemctl status amazon-ssm-agent || yum install -y amazon-ssm-agent
else
    echo "Running on earlier Amazon Linux, installing SSM agent"
    yum install -y amazon-ssm-agent
fi

systemctl enable amazon-ssm-agent
systemctl start amazon-ssm-agent
"""
    
    sftp_instance = aws.ec2.Instance(
        f"{{environment_name}}-sftp-server",
        ami=ami_id,
        instance_type=sftp_instance_type,
        subnet_id=public_subnet_ids[0],
        vpc_security_group_ids=[ec2_ssh_sg.id],
        key_name=ssh_key_bastion if bastion_keypair else None,  # Use the created key or SSM
        iam_instance_profile=aws.iam.InstanceProfile(
            f"{{environment_name}}-sftp-instance-profile",
            role=s3_role_arn.split("/")[-1] if isinstance(s3_role_arn, str) else s3_role_arn.apply(lambda arn: arn.split("/")[-1])
        ).name,
        user_data=user_data,
        tags={
            "Name": f"{{environment_name}}-sftp-server",
            "Environment": environment_name
        }
    )
    
    sftp_elastic_ip = aws.ec2.Eip(
        f"{{environment_name}}-sftp-eip",
        instance=sftp_instance.id,
        tags={
            "Name": f"{{environment_name}}-sftp-eip",
            "Environment": environment_name
        }
    )

# Create SSM bastion in private subnet if users are specified
ssm_bastion_instance = None
if ssm_bastion_users:
    # Get the AMI ID for the SSM bastion
    ami_id = ami_ssm_id
    
    # If we don't have a valid AMI ID, use the bastion AMI or find a new one
    if not ami_id:
        if ami_bastion_id:
            ami_id = ami_bastion_id
            pulumi.log.info(f"Using bastion AMI for SSM bastion: {{ami_id}}")
        else:
            found_ami = get_amazon_linux2_ami()
            if found_ami:
                ami_id = found_ami
                pulumi.log.info(f"Using freshly found AMI for SSM bastion: {{ami_id}}")
                
                # Store the AMI ID in a variable (but not in the configuration)
                if use_fixed_ami:
                    ami_ssm_id = ami_id
                    pulumi.log.warn(f"Found new AMI ID: {{ami_id}}. Consider adding it to your stack configuration for future stability.")
            else:
                pulumi.log.error("Failed to find valid AMI for SSM bastion - deployment will likely fail")
    else:
        pulumi.log.info(f"Using configured AMI for SSM bastion: {{ami_id}}")
    
    # Create IAM role for SSM bastion
    ssm_bastion_role = aws.iam.Role(
        f"{{environment_name}}-ssm-bastion-role",
        assume_role_policy=json.dumps({
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Effect": "Allow",
                    "Principal": {
                        "Service": "ec2.amazonaws.com"
                    },
                    "Action": "sts:AssumeRole"
                }
            ]
        })
    )
    
    # Attach SSM policy to role
    ssm_policy_attachment = aws.iam.RolePolicyAttachment(
        f"{{environment_name}}-ssm-policy-attachment",
        role=ssm_bastion_role.name,
        policy_arn="arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
    )
    
    # Create instance profile
    ssm_instance_profile = aws.iam.InstanceProfile(
        f"{{environment_name}}-ssm-instance-profile",
        role=ssm_bastion_role.name
    )
    
    user_data = """#!/bin/bash
echo "Setting up SSM bastion host..."
yum update -y
yum install -y unzip jq
# Install kubectl
curl -LO "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
chmod +x kubectl
mv kubectl /usr/local/bin/
# Install AWS CLI
curl "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o "awscliv2.zip"
unzip awscliv2.zip
./aws/install
"""
    
    ssm_bastion_instance = aws.ec2.Instance(
        f"{{environment_name}}-ssm-bastion",
        ami=ami_id,
        instance_type=ssm_instance_type,
        subnet_id=private_subnet_ids[0],
        vpc_security_group_ids=[worker_node_sg.id],
        iam_instance_profile=ssm_instance_profile.name,
        user_data=user_data,
        tags={
            "Name": f"{{environment_name}}-ssm-bastion",
            "Environment": environment_name
        }
    )

# Create MSK cluster if enabled
msk_cluster = None
if kafka_enabled:
    # Create MSK security group
    msk_sg = aws.ec2.SecurityGroup(
        f"{{environment_name}}-msk-sg",
        vpc_id=vpc_id,
        description=f"Security group for MSK in {{environment_name}}",
        ingress=[
            aws.ec2.SecurityGroupIngressArgs(
                from_port=9092,
                to_port=9094,
                protocol="tcp",
                security_groups=[worker_node_sg.id],
                description="Allow Kafka from EKS workers"
            )
        ],
        egress=[
            aws.ec2.SecurityGroupEgressArgs(
                from_port=0,
                to_port=0,
                protocol="-1",
                cidr_blocks=["0.0.0.0/0"],
                description="Allow all outbound traffic"
            )
        ],
        tags={
            "Name": f"{{environment_name}}-msk-sg",
            "Environment": environment_name
        }
    )
    
    # Create MSK configuration
    msk_config = aws.msk.Configuration(
        f"{{environment_name}}-msk-config",
        kafka_versions=[kafka_version],
        server_properties=f"""
auto.create.topics.enable=true
delete.topic.enable=true
default.replication.factor={{kafka_replication_factor}}
min.insync.replicas={{kafka_min_insync_replicas}}
num.partitions={{kafka_num_partitions}}
log.retention.hours={{kafka_retention_hours}}
"""
    )
    
    # Create MSK cluster
    msk_cluster = aws.msk.Cluster(
        f"{{environment_name}}-msk",
        cluster_name=f"{{cluster_name}}-msk",
        kafka_version=kafka_version,
        number_of_broker_nodes=kafka_node_count,
        broker_node_group_info=aws.msk.ClusterBrokerNodeGroupInfoArgs(
            instance_type=kafka_instance_type,
            client_subnets=private_subnet_ids,
            security_groups=[msk_sg.id],
            storage_info=aws.msk.ClusterBrokerNodeGroupInfoStorageInfoArgs(
                ebs_storage_info=aws.msk.ClusterBrokerNodeGroupInfoStorageInfoEbsStorageInfoArgs(
                    volume_size=100
                )
            )
        ),
        encryption_info=aws.msk.ClusterEncryptionInfoArgs(
            encryption_in_transit=aws.msk.ClusterEncryptionInfoEncryptionInTransitArgs(
                client_broker="TLS",
                in_cluster=True
            )
        ),
        configuration_info=aws.msk.ClusterConfigurationInfoArgs(
            arn=msk_config.arn,
            revision=1
        ),
        tags={
            "Name": f"{{environment_name}}-msk",
            "Environment": environment_name
        }
    )

# Export outputs
# EKS outputs
pulumi.export("cluster_name", eks_cluster.name)
pulumi.export("cluster_endpoint", eks_cluster.endpoint)
pulumi.export("kubeconfig", pulumi.Output.all(eks_cluster.name, eks_cluster.endpoint, eks_cluster.certificate_authority).apply(
    lambda args: json.dumps({
        "apiVersion": "v1",
        "clusters": [{
            "cluster": {
                "server": args[1],
                "certificate-authority-data": args[2]["data"] if isinstance(args[2], dict) and "data" in args[2] else args[2]
            },
            "name": "kubernetes",
        }],
        "contexts": [{
            "context": {
                "cluster": "kubernetes",
                "user": "aws",
            },
            "name": "aws",
        }],
        "current-context": "aws",
        "kind": "Config",
        "users": [{
            "name": "aws",
            "user": {
                "exec": {
                    "apiVersion": "client.authentication.k8s.io/v1beta1",
                    "command": "aws",
                    "args": [
                        "eks",
                        "get-token",
                        "--cluster-name",
                        args[0]
                    ],
                }
            },
        }],
    })
))

# RDS outputs
pulumi.export("rds_endpoint", rds_instance.endpoint)
pulumi.export("rds_username", "dbadmin")
pulumi.export("rds_password", db_password.result)
pulumi.export("rds_database", "appdb")

# SFTP outputs
if sftp_instance and sftp_elastic_ip:
    pulumi.export("sftp_server_id", sftp_instance.id)
    pulumi.export("sftp_server_elastic_ip", sftp_elastic_ip.public_ip)

# SSM bastion outputs
if ssm_bastion_instance:
    pulumi.export("ssm_bastion_instance_id", ssm_bastion_instance.id)

# MSK outputs
if msk_cluster:
    pulumi.export("msk_bootstrap_brokers", msk_cluster.bootstrap_brokers)
    pulumi.export("msk_bootstrap_brokers_tls", msk_cluster.bootstrap_brokers_tls)
    pulumi.export("msk_zookeeper_connect_string", msk_cluster.zookeeper_connect_string)
"""
    )
    
    # Create MSK cluster
    msk_cluster = aws.msk.Cluster(
        f"{environment_name}-msk",
        cluster_name=f"{cluster_name}-msk",
        kafka_version=kafka_version,
        number_of_broker_nodes=kafka_node_count,
        broker_node_group_info=aws.msk.ClusterBrokerNodeGroupInfoArgs(
            instance_type=kafka_instance_type,
            client_subnets=private_subnet_ids,
            security_groups=[msk_sg.id],
            storage_info=aws.msk.ClusterBrokerNodeGroupInfoStorageInfoArgs(
                ebs_storage_info=aws.msk.ClusterBrokerNodeGroupInfoStorageInfoEbsStorageInfoArgs(
                    volume_size=100
                )
            )
        ),
        encryption_info=aws.msk.ClusterEncryptionInfoArgs(
            encryption_in_transit=aws.msk.ClusterEncryptionInfoEncryptionInTransitArgs(
                client_broker="TLS",
                in_cluster=True
            )
        ),
        configuration_info=aws.msk.ClusterConfigurationInfoArgs(
            arn=msk_config.arn,
            revision=1
        ),
        tags={
            "Name": f"{environment_name}-msk",
            "Environment": environment_name
        }
    )

# Export outputs
# EKS outputs
pulumi.export("cluster_name", eks_cluster.name)
pulumi.export("cluster_endpoint", eks_cluster.endpoint)
pulumi.export("kubeconfig", pulumi.Output.all(eks_cluster.name, eks_cluster.endpoint, eks_cluster.certificate_authority).apply(
    lambda args: json.dumps({
        "apiVersion": "v1",
        "clusters": [{
            "cluster": {
                "server": args[1],
                "certificate-authority-data": args[2]["data"] if isinstance(args[2], dict) and "data" in args[2] else args[2]
            },
            "name": "kubernetes",
        }],
        "contexts": [{
            "context": {
                "cluster": "kubernetes",
                "user": "aws",
            },
            "name": "aws",
        }],
        "current-context": "aws",
        "kind": "Config",
        "users": [{
            "name": "aws",
            "user": {
                "exec": {
                    "apiVersion": "client.authentication.k8s.io/v1beta1",
                    "command": "aws",
                    "args": [
                        "eks",
                        "get-token",
                        "--cluster-name",
                        args[0]
                    ],
                }
            },
        }],
    })
))

# RDS outputs
pulumi.export("rds_endpoint", rds_instance.endpoint)
pulumi.export("rds_username", "dbadmin")
pulumi.export("rds_password", db_password.result)
pulumi.export("rds_database", "appdb")

# SFTP outputs
if sftp_instance and sftp_elastic_ip:
    pulumi.export("sftp_server_id", sftp_instance.id)
    pulumi.export("sftp_server_elastic_ip", sftp_elastic_ip.public_ip)

# SSM bastion outputs
if ssm_bastion_instance:
    pulumi.export("ssm_bastion_instance_id", ssm_bastion_instance.id)

# MSK outputs
if msk_cluster:
    pulumi.export("msk_bootstrap_brokers", msk_cluster.bootstrap_brokers)
    pulumi.export("msk_bootstrap_brokers_tls", msk_cluster.bootstrap_brokers_tls)
    pulumi.export("msk_zookeeper_connect_string", msk_cluster.zookeeper_connect_string)
 msk_cluster.zookeeper_connect_string)
ing)
keeper_connect_string)
ng)

tring)
ing)
keeper_connect_string)
ng)



ng)
ng)


ng)

g)


