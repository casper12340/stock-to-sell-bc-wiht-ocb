# Base image stays the same
FROM mcr.microsoft.com/devcontainers/python:1-3.10-bullseye

# Core tools and ODBC prereqs
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
      apt-transport-https ca-certificates curl gnupg \
      unixodbc unixodbc-dev g++ && \
    rm -rf /var/lib/apt/lists/*

# Microsoft repo for Debian 11 Bullseye
RUN curl https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor | \
      tee /usr/share/keyrings/microsoft.gpg > /dev/null && \
    echo "deb [arch=amd64,arm64 signed-by=/usr/share/keyrings/microsoft.gpg] https://packages.microsoft.com/debian/11/prod bullseye main" \
      | tee /etc/apt/sources.list.d/mssql-release.list

# Install msodbcsql18 and tools, then add tools to PATH
RUN apt-get update && \
    ACCEPT_EULA=Y apt-get install -y msodbcsql18 mssql-tools18 && \
    echo 'export PATH="$PATH:/opt/mssql-tools18/bin"' >> /etc/bash.bashrc && \
    rm -rf /var/lib/apt/lists/*

# Python dependencies
COPY requirements.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
