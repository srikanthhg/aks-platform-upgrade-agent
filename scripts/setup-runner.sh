#!/bin/bash
set -e

# Install dependencies if needed (jq, curl, etc.)
apt-get update -y && apt-get install -y curl jq

# Run runner setup as azureuser
sudo -u azureuser bash << 'EOF'
mkdir /home/azureuser/actions-runner && cd /home/azureuser/actions-runner
curl -o actions-runner-linux-x64-2.338.2.tar.gz -L https://github.com/actions/runner/releases/download/v2.338.2/actions-runner-linux-x64-2.338.2.tar.gz
echo "baebf204307bac6193480852732f0aba2ae97b6c5597c244f4d5558390147c40  actions-runner-linux-x64-2.338.2.tar.gz" | shasum -a 256 -c
tar xzf ./actions-runner-linux-x64-2.338.2.tar.gz
./config.sh --url https://github.com/srikanthhg/aks-platform-upgrade-agent --token ${RUNNER_TOKEN} --name "gh-runner-vm-01" --labels "gh-runner-vm-01" --unattended
EOF

# Install and start the systemd service (requires root)
cd /home/azureuser/actions-runner
sudo ./svc.sh install
sudo ./svc.sh start
sleep 5s
sudo ./svc.sh status
