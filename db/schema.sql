-- StyleSense database schema (MySQL 8+). Generated from app/models.py by scripts/export_schema.py.

CREATE TABLE baskets (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	source ENUM('synthetic','wishlist') NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id)
) ENGINE=InnoDB;

CREATE TABLE products (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(150) NOT NULL, 
	brand VARCHAR(80) NOT NULL, 
	description TEXT, 
	category VARCHAR(40) NOT NULL, 
	category_group VARCHAR(40) NOT NULL, 
	colour VARCHAR(30) NOT NULL, 
	style VARCHAR(30) NOT NULL, 
	occasion VARCHAR(30) NOT NULL, 
	season VARCHAR(30) NOT NULL, 
	material VARCHAR(30) NOT NULL, 
	price NUMERIC(10, 2) NOT NULL, 
	image_url VARCHAR(500), 
	cluster_id INTEGER, 
	is_active BOOL NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT chk_products_price CHECK (price > 0)
) ENGINE=InnoDB;

CREATE INDEX idx_products_filters ON products (category_group, style, occasion);

CREATE INDEX ix_products_cluster_id ON products (cluster_id);

CREATE TABLE users (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	email VARCHAR(150) NOT NULL, 
	full_name VARCHAR(100) NOT NULL, 
	password_hash VARCHAR(255) NOT NULL, 
	`role` ENUM('customer','admin') NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (email)
) ENGINE=InnoDB;

CREATE TABLE basket_items (
	basket_id INTEGER NOT NULL, 
	product_id INTEGER NOT NULL, 
	PRIMARY KEY (basket_id, product_id), 
	FOREIGN KEY(basket_id) REFERENCES baskets (id) ON DELETE CASCADE, 
	FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE interactions (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	user_id INTEGER NOT NULL, 
	product_id INTEGER NOT NULL, 
	kind ENUM('view','wishlist_add','wishlist_remove') NOT NULL, 
	source VARCHAR(30) NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE INDEX idx_interactions_user_time ON interactions (user_id, created_at);

CREATE TABLE user_preferences (
	user_id INTEGER NOT NULL, 
	styles JSON NOT NULL, 
	colours JSON NOT NULL, 
	occasions JSON NOT NULL, 
	budget_max INTEGER, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (user_id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE wishlist_items (
	user_id INTEGER NOT NULL, 
	product_id INTEGER NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (user_id, product_id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE CASCADE
) ENGINE=InnoDB;
