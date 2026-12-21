#!/usr/bin/env bash
# One-time setup of an Ubuntu 24.04 EC2 instance (t3.xlarge or larger recommended, 30 GB disk).
# Run as:  sudo bash scripts/setup-ec2.sh
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "Run with sudo"; exit 1; }

apt-get update
apt-get install -y fontconfig openjdk-21-jre docker.io docker-compose-v2 docker-buildx git curl wget python3-venv

wget -qO /etc/apt/keyrings/jenkins-keyring.asc https://pkg.jenkins.io/debian-stable/jenkins.io-2026.key
echo "deb [signed-by=/etc/apt/keyrings/jenkins-keyring.asc] https://pkg.jenkins.io/debian-stable binary/" \
    > /etc/apt/sources.list.d/jenkins.list
apt-get update
apt-get install -y jenkins

usermod -aG docker jenkins
systemctl enable --now docker
systemctl restart jenkins

workdir=$(mktemp -d)
cd "$workdir"
KVER=$(curl -fsSL https://dl.k8s.io/release/stable.txt)
curl -fsSLO "https://dl.k8s.io/release/$KVER/bin/linux/amd64/kubectl"
curl -fsSLO "https://dl.k8s.io/release/$KVER/bin/linux/amd64/kubectl.sha256"
echo "$(cat kubectl.sha256)  kubectl" | sha256sum --check
install -m 0755 kubectl /usr/local/bin/kubectl
curl -fsSL -o minikube https://storage.googleapis.com/minikube/releases/latest/minikube-linux-amd64
install -m 0755 minikube /usr/local/bin/minikube

# Jenkins owns the cluster, so the pipeline can use kubectl directly.
cpus=$(( $(nproc) > 2 ? $(nproc) - 1 : 2 ))
mem=$(( $(free -m | awk '/Mem:/{print $2}') * 6 / 10 ))
cd /var/lib/jenkins
sudo -u jenkins -H minikube start --driver=docker --container-runtime=containerd \
    --cpus="$cpus" --memory="${mem}m" \
    --listen-address=0.0.0.0 --ports=30080:30080,30090:30090,30030:30030
sudo -u jenkins -H minikube addons enable metrics-server

# Start the cluster again automatically after an instance reboot
cat > /etc/systemd/system/minikube.service <<'UNIT'
[Unit]
Description=Minikube cluster for Jenkins
After=docker.service
Requires=docker.service

[Service]
Type=oneshot
RemainAfterExit=yes
User=jenkins
Environment=HOME=/var/lib/jenkins
ExecStart=/usr/local/bin/minikube start

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable minikube

echo
echo "Setup finished. Open http://<EC2-public-IP>:8080"
echo "Initial admin password: sudo cat /var/lib/jenkins/secrets/initialAdminPassword"
