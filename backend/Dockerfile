# syntax=docker/dockerfile:1
# =============================================================================
# JIIT Placement — .NET API image.
#
# The API does NOT just talk to the Python placement pipeline, it supervises it
# and spawns it as a child process (WorkerHosts/ImapWorkerHost ->
# ProcessStartInfo.FileName = Workers:Imap:PythonExecutable). Splitting Python
# into a separate container would break that mechanism, so both runtimes ship
# in this one image:
#
#   /app                published .NET API (listens on 5104 inside the network)
#   /opt/pipeline       services/placement_pipeline source
#   /opt/venv           its virtualenv (python + requirements + the package)
#
# Only the reverse proxy ever publishes a host port.
# =============================================================================

ARG DOTNET_SDK_IMAGE=mcr.microsoft.com/dotnet/sdk:10.0
ARG DOTNET_RUNTIME_IMAGE=mcr.microsoft.com/dotnet/aspnet:10.0

# ---------------------------------------------------------------- stage 1 ----
FROM ${DOTNET_SDK_IMAGE} AS build
WORKDIR /src

# Restore first so the dependency layer survives source-only changes.
COPY backend/JIITPlacement.csproj backend/
RUN dotnet restore backend/JIITPlacement.csproj

COPY backend/ backend/
RUN dotnet publish backend/JIITPlacement.csproj \
      --configuration Release \
      --output /app/publish \
      /p:UseAppHost=false

# ---------------------------------------------------------------- stage 2 ----
FROM ${DOTNET_RUNTIME_IMAGE} AS runtime

# Python for the spawned IMAP watcher. python3-venv provides `python3 -m venv`.
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 python3-venv \
 && rm -rf /var/lib/apt/lists/*

# --- pipeline python environment -------------------------------------------
WORKDIR /opt/pipeline
COPY services/placement_pipeline/requirements.txt \
     services/placement_pipeline/pyproject.toml \
     ./
RUN python3 -m venv /opt/venv \
 && /opt/venv/bin/pip install --no-cache-dir --upgrade pip \
 && /opt/venv/bin/pip install --no-cache-dir -r requirements.txt

# Then the sources (layer only rebuilds when pipeline code changes) and the
# package itself, so `import placement_pipeline` works for scripts and app/.
COPY services/placement_pipeline/ ./
RUN /opt/venv/bin/pip install --no-cache-dir -e .

# --- .NET API ---------------------------------------------------------------
WORKDIR /app
COPY --from=build /app/publish .

# Document root. FileStorage:RootPath points here; compose mounts a volume.
RUN mkdir -p /var/lib/jiit/documents

ENV PATH="/opt/venv/bin:${PATH}" \
    ASPNETCORE_URLS=http://+:5104 \
    ASPNETCORE_ENVIRONMENT=Production \
    Workers__Imap__PythonExecutable=/opt/venv/bin/python \
    Workers__Imap__WorkingDirectory=/opt/pipeline

EXPOSE 5104

ENTRYPOINT ["dotnet", "JIITPlacement.dll"]
