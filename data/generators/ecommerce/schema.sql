-- Source schema for the e-commerce data generator.
-- IDs and timestamps have no defaults on purpose: the generator must supply
-- them, so a missing value fails the load instead of breaking reproducibility.
-- Table names are unqualified so that search_path selects the target schema.

CREATE TABLE customers (
    customer_id     BIGINT PRIMARY KEY,
    email           VARCHAR(255) NOT NULL UNIQUE,
    first_name      VARCHAR(100) NOT NULL,
    last_name       VARCHAR(100) NOT NULL,
    phone           VARCHAR(32),
    status          VARCHAR(20) NOT NULL DEFAULT 'active'
                    CHECK (status IN ('active', 'inactive')),
    created_at      TIMESTAMPTZ NOT NULL,
    updated_at      TIMESTAMPTZ NOT NULL
);

CREATE TABLE products (
    product_id      BIGINT PRIMARY KEY,
    sku             VARCHAR(64) NOT NULL UNIQUE,
    name            VARCHAR(255) NOT NULL,
    description     TEXT,
    category        VARCHAR(100),
    price           NUMERIC(19, 4) NOT NULL CHECK (price >= 0),
    currency        VARCHAR(3) NOT NULL CHECK (currency ~ '^[A-Z]{3}$'),
    stock_quantity  INTEGER NOT NULL DEFAULT 0 CHECK (stock_quantity >= 0),
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL,
    updated_at      TIMESTAMPTZ NOT NULL
);

CREATE TABLE orders (
    order_id            BIGINT PRIMARY KEY,
    customer_id         BIGINT NOT NULL REFERENCES customers (customer_id) ON DELETE RESTRICT,
    order_number        VARCHAR(64) NOT NULL UNIQUE,
    status              VARCHAR(20) NOT NULL DEFAULT 'pending'
                        CHECK (status IN ('pending', 'confirmed', 'processing',
                                          'shipped', 'delivered', 'cancelled')),
    currency            VARCHAR(3) NOT NULL CHECK (currency ~ '^[A-Z]{3}$'),
    subtotal            NUMERIC(19, 4) NOT NULL DEFAULT 0 CHECK (subtotal >= 0),
    discount_amount     NUMERIC(19, 4) NOT NULL DEFAULT 0 CHECK (discount_amount >= 0),
    tax_amount          NUMERIC(19, 4) NOT NULL DEFAULT 0 CHECK (tax_amount >= 0),
    shipping_amount     NUMERIC(19, 4) NOT NULL DEFAULT 0 CHECK (shipping_amount >= 0),
    total_amount        NUMERIC(19, 4) NOT NULL DEFAULT 0,
    shipping_name       VARCHAR(200),
    shipping_address1   VARCHAR(255),
    shipping_address2   VARCHAR(255),
    shipping_city       VARCHAR(100),
    shipping_region     VARCHAR(100),
    shipping_postal     VARCHAR(20),
    shipping_country    VARCHAR(2) CHECK (shipping_country ~ '^[A-Z]{2}$'),
    created_at          TIMESTAMPTZ NOT NULL,
    updated_at          TIMESTAMPTZ NOT NULL,
    CONSTRAINT orders_discount_limit CHECK (discount_amount <= subtotal),
    CONSTRAINT orders_total_matches CHECK (
        total_amount = subtotal - discount_amount + tax_amount + shipping_amount
    )
);

CREATE TABLE order_items (
    order_item_id   BIGINT PRIMARY KEY,
    order_id        BIGINT NOT NULL REFERENCES orders (order_id) ON DELETE RESTRICT,
    product_id      BIGINT NOT NULL REFERENCES products (product_id) ON DELETE RESTRICT,
    product_name    VARCHAR(255) NOT NULL,
    quantity        INTEGER NOT NULL CHECK (quantity > 0),
    unit_price      NUMERIC(19, 4) NOT NULL CHECK (unit_price >= 0),
    line_total      NUMERIC(19, 4) NOT NULL CHECK (line_total = quantity * unit_price),
    created_at      TIMESTAMPTZ NOT NULL,
    updated_at      TIMESTAMPTZ NOT NULL
);

CREATE TABLE payments (
    payment_id          BIGINT PRIMARY KEY,
    order_id            BIGINT NOT NULL REFERENCES orders (order_id) ON DELETE RESTRICT,
    provider            VARCHAR(50) NOT NULL,
    provider_reference  VARCHAR(255),
    payment_method      VARCHAR(30) NOT NULL,
    status              VARCHAR(20) NOT NULL DEFAULT 'pending'
                        CHECK (status IN ('pending', 'authorized', 'captured',
                                          'failed', 'cancelled', 'partially_refunded', 'refunded')),
    amount              NUMERIC(19, 4) NOT NULL CHECK (amount > 0),
    refunded_amount     NUMERIC(19, 4) NOT NULL DEFAULT 0 CHECK (refunded_amount >= 0),
    paid_at             TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL,
    updated_at          TIMESTAMPTZ NOT NULL,
    CONSTRAINT payments_refund_limit CHECK (refunded_amount <= amount),
    CONSTRAINT payments_provider_reference_unique UNIQUE (provider, provider_reference)
);
