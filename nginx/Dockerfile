# AXIOM Urban V4.0 - Nginx Reverse Proxy Dockerfile

FROM nginx:alpine

# Install wget for healthcheck
RUN apk add --no-cache wget curl

# Remove default config
RUN rm /etc/nginx/conf.d/default.conf

# Copy custom config
COPY nginx.conf /etc/nginx/nginx.conf

# Create directory for static files and error pages
RUN mkdir -p /usr/share/nginx/html/static && \
    echo '<html><body><h1>429 Too Many Requests</h1><p>Rate limit exceeded. Please try again later.</p></body></html>' \
      > /usr/share/nginx/html/429.html && \
    echo '<html><body><h1>Server Error</h1><p>Something went wrong. Please try again later.</p></body></html>' \
      > /usr/share/nginx/html/50x.html

# Expose ports
EXPOSE 80 443

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD wget --no-verbose --tries=1 --spider http://localhost/health || exit 1

CMD ["nginx", "-g", "daemon off;"]
