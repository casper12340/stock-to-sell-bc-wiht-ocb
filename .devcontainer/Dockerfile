# https://hub.docker.com/_/python
FROM mcr.microsoft.com/devcontainers/python:1-3.10-bullseye

# Install pyodbc drivers
RUN apt-get update && apt-get -y install g++ unixodbc-dev
RUN apt-get --allow-releaseinfo-change update
RUN apt-get update && apt-get install -y apt-utils apt-transport-https unixodbc unixodbc-dev
RUN curl https://packages.microsoft.com/keys/microsoft.asc | apt-key add -
RUN curl https://packages.microsoft.com/config/debian/9/prod.list > /etc/apt/sources.list.d/mssql-release.list
RUN apt-get update
RUN ACCEPT_EULA=Y apt-get install -y msodbcsql18
RUN ACCEPT_EULA=Y apt-get install -y mssql-tools
RUN echo 'export PATH="$PATH:/opt/mssql-tools/bin"' >> ~/.bash_profile
RUN echo 'export PATH="$PATH:/opt/mssql-tools/bin"' >> ~/.bashrc

COPY requirements.txt requirements.txt
RUN pip install -r requirements.txt