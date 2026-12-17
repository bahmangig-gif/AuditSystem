"""AuditPro desktop application entry point.

Use --revenue-library to open the revenue audit library without loading the
legacy desktop mixins that are absent from this repository checkout.
"""
import argparse


def main():
    parser = argparse.ArgumentParser(description="AuditPro desktop application")
    parser.add_argument(
        "--revenue-library",
        action="store_true",
        help="Launch the standalone AuditPro audit library and workpaper workspace",
    )
    args = parser.parse_args()

    if args.revenue_library:
        from ui.revenue_sales_library_app import launch
    else:
        from ui.main_window import launch

    launch()


if __name__ == "__main__":
    main()
