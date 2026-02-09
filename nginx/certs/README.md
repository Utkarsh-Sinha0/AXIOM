# SSL/TLS Certificates

Place your SSL certificates here for production HTTPS.

## Development (Self-Signed)

```bash
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout nginx/certs/privkey.pem \
  -out nginx/certs/fullchain.pem \
  -subj "/CN=localhost"
```

## Production (Let's Encrypt)

Use certbot to obtain certificates:

```bash
certbot certonly --standalone -d your-domain.com
cp /etc/letsencrypt/live/your-domain.com/fullchain.pem nginx/certs/
cp /etc/letsencrypt/live/your-domain.com/privkey.pem nginx/certs/
```

## Expected Files

- `fullchain.pem` - Certificate chain
- `privkey.pem` - Private key
