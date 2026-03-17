FROM python:3.11-slim

WORKDIR /app

# Install dependencies - using fastmcp package (not mcp)
RUN pip install --no-cache-dir fastmcp meraki

# Copy server code
COPY meraki_mcp_server.py .

# Expose port
EXPOSE 3000

# Run server
CMD ["python", "meraki_mcp_server.py"]
