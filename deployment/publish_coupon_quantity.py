from publish_coupon_redemption import main, ROOT

if __name__ == "__main__":
    main(output=ROOT / "output/backoffice-v2/coupon-quantity", files=[
        "core/models.py", "core/serializers.py", "core/coupon_redemption.py",
        "core/migrations/0020_coupon_issued_count_coupon_quantity.py",
    ], migration_target="0020")
