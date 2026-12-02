from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime, date
from enum import Enum


class MedicineCategory(str, Enum):
    ANALGESICS = "analgesics"
    ANTIBIOTICS = "antibiotics"
    ANTIHISTAMINES = "antihistamines"
    ANTACIDS = "antacids"
    VITAMINS = "vitamins"
    CARDIOVASCULAR = "cardiovascular"
    DIABETES = "diabetes"
    RESPIRATORY = "respiratory"
    DERMATOLOGY = "dermatology"
    NEUROLOGICAL = "neurological"
    GASTROINTESTINAL = "gastrointestinal"
    HORMONES = "hormones"
    IMMUNOLOGY = "immunology"
    ONCOLOGY = "oncology"
    OTHER = "other"


class DosageForm(str, Enum):
    TABLET = "tablet"
    CAPSULE = "capsule"
    SYRUP = "syrup"
    INJECTION = "injection"
    CREAM = "cream"
    OINTMENT = "ointment"
    DROPS = "drops"
    INHALER = "inhaler"
    PATCH = "patch"
    POWDER = "powder"
    OTHER = "other"


class OrderStatus(str, Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    PACKED = "packed"
    OUT_FOR_DELIVERY = "out_for_delivery"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"
    RETURNED = "returned"


class PaymentMethod(str, Enum):
    CARD = "card"
    UPI = "upi"
    COD = "cod"
    WALLET = "wallet"


class PaymentStatus(str, Enum):
    PENDING = "pending"
    PAID = "paid"
    FAILED = "failed"
    REFUNDED = "refunded"


class Medicine(BaseModel):
    id: str
    name: str
    generic_name: Optional[str] = None
    category: MedicineCategory
    price: float = Field(..., ge=0)
    stock_qty: int = Field(..., ge=0)
    reorder_threshold: int = Field(..., ge=0)
    requires_prescription: bool = False
    dosage_form: Optional[DosageForm] = None
    strength: Optional[str] = None
    manufacturer: Optional[str] = None
    image_url: Optional[str] = None
    description: Optional[str] = None
    side_effects: List[str] = []
    contraindications: List[str] = []
    storage_instructions: Optional[str] = None
    is_active: bool = True
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class MedicineSearch(BaseModel):
    search: Optional[str] = Field(None, description="Search term for medicine name or generic name")
    category: Optional[MedicineCategory] = None
    requires_prescription: Optional[bool] = None
    in_stock_only: bool = Field(default=True, description="Only show medicines in stock")
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


class MedicineList(BaseModel):
    medicines: List[Medicine]
    total_count: int
    has_more: bool


class OrderItem(BaseModel):
    medicine_id: str = Field(..., description="UUID of the medicine")
    quantity: int = Field(..., ge=1, le=100, description="Quantity to order")


class OrderCreate(BaseModel):
    items: List[OrderItem] = Field(..., min_items=1, max_items=50)
    delivery_address: str = Field(..., min_length=10, max_length=500)
    delivery_city: str = Field(..., min_length=2, max_length=100)
    delivery_state: str = Field(..., min_length=2, max_length=100)
    delivery_zip_code: str = Field(..., min_length=5, max_length=10)
    delivery_phone: Optional[str] = Field(None, min_length=10, max_length=15)
    delivery_instructions: Optional[str] = Field(None, max_length=200)
    payment_method: PaymentMethod = PaymentMethod.COD


class OrderItemDetail(BaseModel):
    id: str
    order_id: str
    medicine_id: str
    medicine_name: str
    medicine_generic_name: Optional[str] = None
    unit_price: float
    quantity: int
    total_price: float
    requires_prescription: bool = False
    created_at: datetime

    class Config:
        from_attributes = True


class Order(BaseModel):
    id: str
    customer_id: str
    order_number: str
    status: OrderStatus
    
    # Delivery information
    delivery_address: str
    delivery_city: str
    delivery_state: str
    delivery_zip_code: str
    delivery_phone: Optional[str] = None
    delivery_instructions: Optional[str] = None
    
    # Prescription requirement
    requires_prescription: bool = False
    prescription_id: Optional[str] = None
    prescription_verified: bool = False
    
    # Financial details
    subtotal: float = Field(..., ge=0)
    delivery_fee: float = Field(..., ge=0)
    tax_amount: float = Field(..., ge=0)
    discount_amount: float = Field(default=0, ge=0)
    total_amount: float = Field(..., ge=0)
    
    # Payment information
    payment_method: Optional[PaymentMethod] = None
    payment_status: PaymentStatus = PaymentStatus.PENDING
    payment_id: Optional[str] = None
    
    # Fulfillment details
    packed_at: Optional[datetime] = None
    shipped_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None
    tracking_number: Optional[str] = None
    
    # Estimated delivery
    estimated_delivery_date: Optional[date] = None
    
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class OrderWithItems(Order):
    """Order with item details."""
    items: List[OrderItemDetail]


class OrderStatusUpdate(BaseModel):
    status: OrderStatus
    tracking_number: Optional[str] = None
    notes: Optional[str] = None


class OrderCancel(BaseModel):
    cancellation_reason: str = Field(..., min_length=1, max_length=200)


class InventoryTransaction(BaseModel):
    id: str
    medicine_id: str
    change_qty: int  # Positive for increase, negative for decrease
    reason: str
    reference_id: Optional[str] = None
    reference_type: Optional[str] = None
    previous_stock: int
    new_stock: int
    created_by: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class LowStockMedicine(BaseModel):
    medicine_id: str
    name: str
    generic_name: Optional[str] = None
    current_stock: int
    reorder_threshold: int
    category: MedicineCategory
    stock_percentage: float = Field(..., description="Percentage of stock remaining")


class LowStockReport(BaseModel):
    medicines: List[LowStockMedicine]
    total_low_stock_count: int
    critical_count: int  # Stock below 25% of threshold
    generated_at: datetime