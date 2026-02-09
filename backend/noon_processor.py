"""
Noon CSV Processor module.
Handles validation, generation, and processing of Noon-compatible CSV files.
"""

import csv
import io
import logging
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime
import re

from config import config

logger = logging.getLogger(__name__)


class NoonCSVError(Exception):
    """Custom exception for Noon CSV processing errors."""
    pass


class NoonCSVProcessor:
    """
    Processor for Noon-compatible CSV files.
    Validates and generates CSV files according to Noon's specifications.
    """

    # Required columns for product catalog export
    REQUIRED_COLUMNS = config.NOON_REQUIRED_COLUMNS

    # Optional columns that can be included
    OPTIONAL_COLUMNS = [
        'sku',
        'barcode',
        'name',
        'name_ar',
        'description',
        'description_ar',
        'brand',
        'category',
        'price_discounted',
        'price_compare_at',
        'quantity',
        'quantity_alarm',
        'weight',
        'weight_unit',
        'length',
        'width',
        'height',
        'dimension_unit',
        'images',
        'status',
        'vat_included',
        'vat_percentage'
    ]

    # All valid columns
    VALID_COLUMNS = REQUIRED_COLUMNS + OPTIONAL_COLUMNS

    def __init__(self, region: str = 'sa'):
        """
        Initialize the Noon CSV processor.
        
        Args:
            region: Noon region (sa, ae, eg, kw, bh, qa)
        """
        self.region = region
        self.region_config = config.NOON_REGIONS.get(region, config.NOON_REGIONS['sa'])

    def validate_columns(self, columns: List[str]) -> Tuple[bool, List[str], List[str]]:
        """
        Validate that required columns are present.
        
        Args:
            columns: List of column names from the CSV
        
        Returns:
            Tuple of (is_valid, missing_columns, invalid_columns)
        """
        columns_lower = [col.lower().strip() for col in columns]
        missing = []
        invalid = []

        # Check required columns
        for required in self.REQUIRED_COLUMNS:
            if required.lower() not in columns_lower:
                missing.append(required)

        # Check for invalid columns
        for col in columns:
            col_lower = col.lower().strip()
            if col_lower not in self.VALID_COLUMNS and col_lower.lower() not in [c.lower() for c in self.REQUIRED_COLUMNS]:
                invalid.append(col)

        return (len(missing) == 0, missing, invalid)

    def validate_row(self, row: Dict[str, Any], row_number: int) -> List[str]:
        """
        Validate a single row of data.
        
        Args:
            row: Row data as dictionary
            row_number: Row number for error reporting
        
        Returns:
            List of validation errors (empty if valid)
        """
        errors = []

        # Validate partner_sku
        if 'partner_sku' not in row or not row.get('partner_sku'):
            errors.append(f"Row {row_number}: partner_sku is required")
        elif len(str(row['partner_sku'])) > 100:
            errors.append(f"Row {row_number}: partner_sku exceeds maximum length (100)")

        # Validate stock_gross
        stock_gross = row.get('stock_gross')
        if stock_gross is None or stock_gross == '':
            errors.append(f"Row {row_number}: stock_gross is required")
        else:
            try:
                value = float(stock_gross)
                if value < 0:
                    errors.append(f"Row {row_number}: stock_gross cannot be negative")
            except (ValueError, TypeError):
                errors.append(f"Row {row_number}: stock_gross must be a valid number")

        # Validate price
        price = row.get('price')
        if price is None or price == '':
            errors.append(f"Row {row_number}: price is required")
        else:
            try:
                value = float(price)
                if value < 0:
                    errors.append(f"Row {row_number}: price cannot be negative")
            except (ValueError, TypeError):
                errors.append(f"Row {row_number}: price must be a valid number")

        # Validate barcode if present
        if 'barcode' in row and row['barcode']:
            barcode = str(row['barcode'])
            if not re.match(r'^[A-Za-z0-9\-]+$', barcode):
                errors.append(f"Row {row_number}: barcode contains invalid characters")

        return errors

    def process_csv(self, csv_content: str, encoding: str = None) -> Tuple[List[Dict], List[str]]:
        """
        Process and validate CSV content.
        
        Args:
            csv_content: CSV content as string
            encoding: CSV encoding (defaults to config setting)
        
        Returns:
            Tuple of (validated_rows, all_errors)
        """
        encoding = encoding or config.NOON_ENCODING
        
        try:
            if isinstance(csv_content, bytes):
                csv_content = csv_content.decode(encoding)
        except UnicodeDecodeError as e:
            raise NoonCSVError(f"Failed to decode CSV: {str(e)}")

        reader = csv.DictReader(io.StringIO(csv_content))
        
        # Validate columns
        if reader.fieldnames is None:
            raise NoonCSVError("CSV has no headers")

        is_valid, missing, invalid = self.validate_columns(reader.fieldnames)
        if not is_valid:
            raise NoonCSVError(f"Missing required columns: {', '.join(missing)}")

        if invalid:
            logger.warning(f"Ignoring unknown columns: {', '.join(invalid)}")

        # Validate each row
        validated_rows = []
        all_errors = []

        for i, row in enumerate(reader, start=2):
            normalized_row = {k.strip().lower(): v for k, v in row.items()}
            errors = self.validate_row(normalized_row, i)
            if errors:
                all_errors.extend(errors)
                continue
            validated_rows.append(normalized_row)

        return validated_rows, all_errors

    def generate_csv(self, rows: List[Dict], columns: List[str] = None) -> str:
        """
        Generate Noon-compatible CSV content.
        
        Args:
            rows: List of row data dictionaries
            columns: List of columns to include
        
        Returns:
            CSV content as string
        """
        columns = columns or self.REQUIRED_COLUMNS + [
            'sku', 'barcode', 'name', 'brand', 'price_compare_at', 'quantity', 'status'
        ]
        
        valid_columns = [col for col in columns if col.lower() in self.VALID_COLUMNS]
        
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=valid_columns)
        writer.writeheader()
        
        for row in rows:
            # Ensure all columns exist
            output_row = {}
            for col in valid_columns:
                value = row.get(col, '')
                # Convert to string
                if value is None:
                    value = ''
                output_row[col] = str(value)
            writer.writerow(output_row)
        
        return output.getvalue()

    def generate_filename(self, file_type: str = 'inventory') -> str:
        """
        Generate a Noon-compatible filename.
        
        Args:
            file_type: Type of file (inventory, price, orders)
        
        Returns:
            Filename with timestamp
        """
        timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
        return f"{file_type}_{self.region}_{timestamp}.csv"

    def parse_noon_order_csv(self, csv_content: str) -> Tuple[List[Dict], List[str]]:
        """
        Parse and validate Noon order CSV.
        
        Args:
            csv_content: CSV content from Noon
        
        Returns:
            Tuple of (orders, errors)
        """
        try:
            if isinstance(csv_content, bytes):
                csv_content = csv_content.decode('utf-8')
        except UnicodeDecodeError:
            csv_content = csv_content.decode('latin-1')

        reader = csv.DictReader(io.StringIO(csv_content))
        orders = []
        errors = []

        for i, row in enumerate(reader, start=2):
            # Normalize
            normalized = {k.strip().lower(): v for k, v in row.items()}
            orders.append(normalized)

        return orders, errors
