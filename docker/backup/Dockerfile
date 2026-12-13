FROM postgres:16-alpine

COPY backup.sh /usr/local/bin/wealthpulse-backup
RUN chmod 0755 /usr/local/bin/wealthpulse-backup

ENTRYPOINT ["/usr/local/bin/wealthpulse-backup"]
