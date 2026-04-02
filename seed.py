from app import create_app, db
from app.models import Product, Service


def seed_products():
    samples = [
        {
            "name": "12kg Front Load Washing Machine",
            "slug": "12kg-front-load-washing-machine",
            "category": "Washing Equipment",
            "short_description": "Energy efficient front load washing machine.",
            "description": "Ideal for homes and small businesses with quick wash and eco modes.",
            "price": 650.00,
            "image": "images/products/washing-equipment-real.png",
            "stock_quantity": 12,
            "featured": True,
        },
        {
            "name": "Industrial Dryer 10kg",
            "slug": "industrial-dryer-10kg",
            "category": "Drying Equipment",
            "short_description": "Durable 10kg industrial dryer.",
            "description": "Fast drying with temperature control for commercial laundry use.",
            "price": 820.00,
            "image": "images/products/drying-equipment-real.png",
            "stock_quantity": 7,
            "featured": True,
        },
        {
            "name": "Steam Iron Deluxe",
            "slug": "steam-iron-deluxe",
            "category": "Ironing & Finishing Equipment",
            "short_description": "Heavy-duty steam iron for professional finish.",
            "description": "Ceramic soleplate and adjustable steam pressure.",
            "price": 45.00,
            "image": "images/products/ironing-finishing-real.png",
            "stock_quantity": 30,
            "featured": False,
        },
        {
            "name": "Laundry Basket Large",
            "slug": "laundry-basket-large",
            "category": "Laundry Handling & Storage",
            "short_description": "Large ventilated laundry basket.",
            "description": "Lightweight and durable basket for daily laundry sorting.",
            "price": 12.00,
            "image": "images/products/laundry-basket.svg",
            "stock_quantity": 50,
            "featured": False,
        },
        {
            "name": "Liquid Detergent 5L",
            "slug": "liquid-detergent-5l",
            "category": "Cleaning & Chemical Supplies",
            "short_description": "Concentrated liquid detergent 5 liters.",
            "description": "Removes tough stains and keeps colors bright.",
            "price": 18.00,
            "image": "images/products/cleaning-chemical-real.png",
            "stock_quantity": 100,
            "featured": True,
        },
        {
            "name": "Coin-Operated Washer Pro 15kg",
            "slug": "coin-operated-washer-pro-15kg",
            "category": "Commercial Laundry Equipment",
            "short_description": "Heavy-duty commercial washer with payment module.",
            "description": "Built for laundromats with rugged drum and continuous duty cycle.",
            "price": 1450.00,
            "image": "images/products/commercial-laundry-real.png",
            "stock_quantity": 6,
            "featured": True,
        },
        {
            "name": "Upholstery Spot Extractor",
            "slug": "upholstery-spot-extractor",
            "category": "Specialized Cleaning Equipment",
            "short_description": "Deep extraction cleaner for upholstery and delicate fabrics.",
            "description": "Targeted suction and spray system for premium stain removal.",
            "price": 390.00,
            "image": "images/products/specialized-cleaning-real.png",
            "stock_quantity": 14,
            "featured": False,
        },
        {
            "name": "Universal Spare Parts Kit",
            "slug": "universal-spare-parts-kit",
            "category": "Accessories & Spare Parts",
            "short_description": "Replacement belts, filters, hoses, and fittings.",
            "description": "Essential accessories and spare parts for maintenance and quick repairs.",
            "price": 85.00,
            "image": "images/products/accessories-spares-real.png",
            "stock_quantity": 40,
            "featured": False,
        },
    ]

    for item in samples:
        if not Product.query.filter_by(slug=item["slug"]).first():
            db.session.add(Product(**item, active=True))


def seed_services():
    samples = [
        ("Shirt Washing", "shirt-washing", "Professional shirt washing and finishing.", 1.50),
        ("Trouser Washing", "trouser-washing", "Trouser cleaning and careful pressing.", 1.80),
        ("Suit Dry Cleaning", "suit-dry-cleaning", "Premium dry cleaning for suits.", 6.50),
        ("Duvet Cleaning", "duvet-cleaning", "Deep cleaning and deodorizing for duvets.", 5.50),
        ("Curtain Cleaning", "curtain-cleaning", "Pickup and curtain cleaning service.", 7.00),
    ]

    for name, slug, description, unit_price in samples:
        if not Service.query.filter_by(slug=slug).first():
            db.session.add(
                Service(
                    name=name,
                    slug=slug,
                    description=description,
                    unit_price=unit_price,
                    active=True,
                )
            )


if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        db.create_all()
        seed_products()
        seed_services()
        db.session.commit()
        print("Database seeded successfully.")
