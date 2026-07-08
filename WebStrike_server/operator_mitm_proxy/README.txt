安装依赖（首次）：
  pip3 install -r operator_mitm_proxy/requirements.txt

启动（粘贴控制台生成的命令，末尾 -k 勿删）：
  python3 -m operator_mitm_proxy --ws "wss://..." -k

首次运行后将 cert/cert.pem 导入系统受信任根证书。
