#!/bin/sh
################################################################################
# Laravel API Entrypoint Script
# - Install dependencies if vendor folder doesn't exist
# - Generate app key if not set
# - Run migrations
# - Set proper permissions
# - Start PHP-FPM
################################################################################

set -e

echo "================================================"
echo "Starting Laravel API Container"
echo "================================================"

cd /var/www/html

# Install composer dependencies if vendor folder doesn't exist
if [ ! -d "vendor" ] || [ ! -f "vendor/autoload.php" ]; then
    echo "Installing Composer dependencies..."
    composer install --optimize-autoloader --no-interaction
    echo "Composer dependencies installed!"
fi

# Create .env if it doesn't exist (only if no .env exists)
if [ ! -f ".env" ]; then
    if [ -f ".env.example" ]; then
        echo "Creating .env from .env.example..."
        cp .env.example .env
    else
        echo "Warning: No .env.example found!"
    fi
fi

# Check if APP_KEY is empty or placeholder in .env and generate if needed
if grep -qE "^APP_KEY=$|^APP_KEY=your-|^APP_KEY=base64:your-" .env 2>/dev/null; then
    echo "APP_KEY is empty or placeholder, generating new key..."
    NEW_KEY=$(php artisan key:generate --show)
    sed -i "s|^APP_KEY=.*$|APP_KEY=$NEW_KEY|" .env
    echo "New APP_KEY set: $NEW_KEY"
fi

# Wait for database to be ready
echo "Waiting for database connection..."
max_attempts=30
attempt=1
while [ $attempt -le $max_attempts ]; do
    if php artisan tinker --execute="try { DB::connection()->getPdo(); echo 'connected'; } catch(Exception \$e) { exit(1); }" 2>/dev/null | grep -q "connected"; then
        echo "Database connection successful!"
        break
    fi
    
    if [ $attempt -eq $max_attempts ]; then
        echo "Warning: Could not connect to database after $max_attempts attempts"
        echo "Continuing anyway - migrations may fail"
    else
        echo "Attempt $attempt/$max_attempts: Waiting for database..."
        sleep 2
    fi
    attempt=$((attempt + 1))
done

# Run migrations
echo "Running database migrations..."
php artisan migrate --force --no-interaction 2>&1 || echo "Migration completed (or failed)"

# Clear old caches first
php artisan config:clear --no-interaction 2>/dev/null || true
php artisan route:clear --no-interaction 2>/dev/null || true
php artisan view:clear --no-interaction 2>/dev/null || true

# Note: Don't cache config in Docker as env vars override .env
# and the cache would store stale values
echo "Configuration cleared (using environment variables)"

# Create storage link if not exists
php artisan storage:link --no-interaction 2>/dev/null || true

# Set proper permissions for storage and cache
echo "Setting directory permissions..."
chmod -R 775 storage bootstrap/cache 2>/dev/null || true
chown -R www-data:www-data storage bootstrap/cache 2>/dev/null || true

echo "================================================"
echo "Laravel API Ready!"
echo "Starting PHP-FPM..."
echo "================================================"

# Execute the main command (php-fpm)
exec "$@"
