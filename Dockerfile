# https://hub.docker.com/_/python
FROM python:3.10

# Allow statements and log messages to immediately appear in the Knative logs
ENV PYTHONUNBUFFERED True
# Define the app directory
ENV APP_HOME /app

# Install pyodbc drivers
RUN apt-get update && apt-get -y install curl g++ unixodbc-dev
RUN apt-get --allow-releaseinfo-change update
RUN apt-get update && apt-get install -y apt-utils apt-transport-https unixodbc unixodbc-dev
RUN curl https://packages.microsoft.com/keys/microsoft.asc | apt-key add -
RUN curl https://packages.microsoft.com/config/debian/9/prod.list > /etc/apt/sources.list.d/mssql-release.list
RUN apt-get update
RUN ACCEPT_EULA=Y apt-get install -y msodbcsql18
RUN ACCEPT_EULA=Y apt-get install -y mssql-tools
RUN echo 'export PATH="$PATH:/opt/mssql-tools/bin"' >> ~/.bash_profile
RUN echo 'export PATH="$PATH:/opt/mssql-tools/bin"' >> ~/.bashrc

# Copy local code to the app directory
WORKDIR $APP_HOME
COPY . .

# Install dependencies
RUN pip install -r requirements.txt

# Expose the webserver port
EXPOSE 8080

# Run the app
ENTRYPOINT ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]