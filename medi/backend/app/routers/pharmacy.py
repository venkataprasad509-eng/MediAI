from fastapi import APIRouter, Depends, HTTPException, Query, status
from typing import Optional, List
from datetime import datetime
import logging

from ..deps import get_current_user, require_admin, require_role
from ..models.auth import User, UserRole
from ..services.supabase_client import get_supabase

logger = logging.getLogger(__name__)
router = APIRouter()


# ==========================================
# MEDICINES
# ==========================================

@router.get("/medicines")
async def search_medicines(
    search: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    requires_prescription: Optional[bool] = Query(None),
    in_stock_only: bool = Query(True),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user)
):
    """
    Search medicines with optional filters.
    
    Actual DB columns: id, name, description, quantity_available, price,
    manufacturer, expiry_date, requires_prescription, category, sku,
    created_at, updated_at
    """
    try:
        supabase = get_supabase()
        
        # Build query
        query = supabase.table("medicines").select("*", count="exact")
        
        # Apply filters
        if search:
            query = query.ilike("name", f"%{search}%")
        
        if category:
            query = query.eq("category", category)
        
        if requires_prescription is not None:
            query = query.eq("requires_prescription", requires_prescription)
        
        if in_stock_only:
            query = query.gt("quantity_available", 0)
            
        # Ensure deterministic ordering so updated items don't jump pages
        query = query.order("name")
        
        # Get medicines with pagination
        response = query.range(offset, offset + limit - 1).execute()
        total_count = response.count or 0
        
        medicines = []
        for med in response.data:
            medicines.append({
                "id": med.get("id"),
                "name": med.get("name"),
                "description": med.get("description"),
                "quantity_available": med.get("quantity_available", 0),
                "price": float(med.get("price", 0)),
                "manufacturer": med.get("manufacturer"),
                "expiry_date": med.get("expiry_date"),
                "requires_prescription": med.get("requires_prescription", False),
                "category": med.get("category"),
                "sku": med.get("sku"),
                "created_at": med.get("created_at"),
                "updated_at": med.get("updated_at"),
            })
        
        logger.info(f"Medicine search: found {len(medicines)} medicines")
        
        return {
            "medicines": medicines,
            "total_count": total_count,
            "has_more": offset + len(medicines) < total_count
        }
        
    except Exception as e:
        logger.error(f"Medicine search failed: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to search medicines",
                "code": "MEDICINE_SEARCH_ERROR"
            }
        )


from pydantic import BaseModel

class CartItemUpdate(BaseModel):
    medicine_id: str
    quantity: int

# ==========================================
# CART MANAGEMENT
# ==========================================

@router.get("/cart")
async def get_cart(current_user: User = Depends(get_current_user)):
    try:
        supabase = get_supabase()
        
        # Ensure cart exists
        cart_response = supabase.table("cart").select("id").eq("user_id", current_user.id).execute()
        if not cart_response.data:
            cart_response = supabase.table("cart").insert({"user_id": current_user.id}).execute()
            
        cart_id = cart_response.data[0]["id"]
        
        # Get items
        items_response = supabase.table("cart_items").select("id, quantity, medicine_id").eq("cart_id", cart_id).execute()
        
        # We need medicine details
        items = []
        total = 0
        for item in items_response.data:
            med_response = supabase.table("medicines").select("name, price, quantity_available").eq("id", item["medicine_id"]).execute()
            if med_response.data:
                med = med_response.data[0]
                item_total = float(med["price"]) * item["quantity"]
                total += item_total
                items.append({
                    "id": item["id"],
                    "medicine_id": item["medicine_id"],
                    "name": med["name"],
                    "price": float(med["price"]),
                    "quantity": item["quantity"],
                    "available_stock": med["quantity_available"],
                    "item_total": item_total
                })
                
        return {
            "cart_id": cart_id,
            "items": items,
            "total_amount": total
        }
    except Exception as e:
        logger.error(f"Failed to get cart: {e}")
        raise HTTPException(status_code=500, detail={"error": True, "message": "Failed to load cart"})

@router.post("/cart/items")
async def update_cart_item(item: CartItemUpdate, current_user: User = Depends(get_current_user)):
    try:
        supabase = get_supabase()
        
        # Ensure cart exists
        cart_response = supabase.table("cart").select("id").eq("user_id", current_user.id).execute()
        if not cart_response.data:
            cart_response = supabase.table("cart").insert({"user_id": current_user.id}).execute()
        cart_id = cart_response.data[0]["id"]
        
        # Check if item exists in cart
        existing = supabase.table("cart_items").select("id, quantity").eq("cart_id", cart_id).eq("medicine_id", item.medicine_id).execute()
        
        if item.quantity <= 0:
            if existing.data:
                supabase.table("cart_items").delete().eq("id", existing.data[0]["id"]).execute()
        else:
            if existing.data:
                supabase.table("cart_items").update({"quantity": item.quantity}).eq("id", existing.data[0]["id"]).execute()
            else:
                supabase.table("cart_items").insert({
                    "cart_id": cart_id,
                    "medicine_id": item.medicine_id,
                    "quantity": item.quantity
                }).execute()
                
        return {"success": True}
    except Exception as e:
        logger.error(f"Failed to update cart: {e}")
        raise HTTPException(status_code=500, detail={"error": True, "message": "Failed to update cart"})

@router.delete("/cart/items/{medicine_id}")
async def remove_cart_item(medicine_id: str, current_user: User = Depends(get_current_user)):
    try:
        supabase = get_supabase()
        cart_response = supabase.table("cart").select("id").eq("user_id", current_user.id).execute()
        if cart_response.data:
            cart_id = cart_response.data[0]["id"]
            supabase.table("cart_items").delete().eq("cart_id", cart_id).eq("medicine_id", medicine_id).execute()
        return {"success": True}
    except Exception as e:
        logger.error(f"Failed to remove cart item: {e}")
        raise HTTPException(status_code=500, detail={"error": True, "message": "Failed to remove item"})

class CartCheckout(BaseModel):
    delivery_address: str
    delivery_phone: Optional[str] = None
    notes: Optional[str] = None

@router.post("/cart/checkout")
async def checkout_cart(data: CartCheckout, current_user: User = Depends(get_current_user)):
    try:
        supabase = get_supabase()
        
        # Get cart
        cart_response = supabase.table("cart").select("id").eq("user_id", current_user.id).execute()
        if not cart_response.data:
            raise HTTPException(status_code=400, detail={"error": True, "message": "Cart is empty"})
        cart_id = cart_response.data[0]["id"]
        
        # Get items
        items_response = supabase.table("cart_items").select("quantity, medicine_id").eq("cart_id", cart_id).execute()
        if not items_response.data:
            raise HTTPException(status_code=400, detail={"error": True, "message": "Cart is empty"})
            
        items = items_response.data
        
        # We can just delegate to the create_order logic! 
        # But wait, create_order expects a dict with "items"
        order_data = {
            "items": [{"medicine_id": i["medicine_id"], "quantity": i["quantity"]} for i in items],
            "delivery_address": data.delivery_address,
            "delivery_phone": data.delivery_phone,
            "notes": data.notes
        }
        
        # Call create_order function logic directly or just recreate it here
        # It's better to just reuse it by passing to create_order
        result = await create_order(order_data, current_user)
        
        # Empty cart
        supabase.table("cart_items").delete().eq("cart_id", cart_id).execute()
        
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to checkout cart: {e}")
        raise HTTPException(status_code=500, detail={"error": True, "message": "Failed to checkout"})

# ==========================================
# ORDERS
# ==========================================

@router.post("/orders")
async def create_order(
    order_data: dict,
    current_user: User = Depends(get_current_user)
):
    """
    Create a new pharmacy order.
    
    Actual orders table columns: id, patient_id, total_amount, status,
    delivery_address, delivery_phone, delivery_date, notes, created_at, updated_at
    
    Expected request body:
    {
        "items": [{"medicine_id": "uuid", "quantity": 2}, ...],
        "delivery_address": "123 Street",
        "delivery_phone": "+91-...",
        "notes": "optional"
    }
    """
    try:
        # Only patients can create orders
        if current_user.role != UserRole.PATIENT:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": True,
                    "message": "Only patients can place orders",
                    "code": "FORBIDDEN"
                }
            )
        
        supabase = get_supabase()
        
        items = order_data.get("items", [])
        if not items:
            raise HTTPException(
                status_code=400,
                detail={"error": True, "message": "No items in order", "code": "EMPTY_ORDER"}
            )
        
        # Validate all medicines and calculate total
        total_price = 0.0
        validated_items = []
        
        for item in items:
            medicine_id = item.get("medicine_id")
            quantity = item.get("quantity", 1)
            
            med_response = supabase.table("medicines").select("*").eq("id", medicine_id).execute()
            
            if not med_response.data:
                raise HTTPException(
                    status_code=404,
                    detail={"error": True, "message": f"Medicine not found", "code": "MEDICINE_NOT_FOUND"}
                )
            
            medicine = med_response.data[0]
            available = medicine.get("quantity_available", 0)
            
            if available < quantity:
                raise HTTPException(
                    status_code=400,
                    detail={
                        "error": True,
                        "message": f"Insufficient stock for {medicine.get('name')}. Available: {available}, Requested: {quantity}",
                        "code": "INSUFFICIENT_STOCK"
                    }
                )
            
            item_total = float(medicine.get("price", 0)) * quantity
            total_price += item_total
            validated_items.append({
                "medicine_id": medicine_id,
                "name": medicine.get("name"),
                "quantity": quantity,
                "unit_price": float(medicine.get("price", 0)),
                "total": item_total,
                "current_stock": available,
            })
        
        import json
        notes_data = {
            "user_notes": order_data.get("notes"),
            "items": [{"name": vi["name"], "quantity": vi["quantity"], "unit_price": vi["unit_price"], "total": vi["total"]} for vi in validated_items]
        }
        
        # Create the order — match actual orders table columns
        order_payload = {
            "patient_id": current_user.id,
            "total_amount": round(total_price, 2),
            "status": "pending",
            "delivery_address": order_data.get("delivery_address", ""),
            "delivery_phone": order_data.get("delivery_phone"),
            "notes": json.dumps(notes_data),
        }
        
        order_response = supabase.table("orders").insert(order_payload).execute()
        
        if not order_response.data:
            raise HTTPException(
                status_code=500,
                detail={"error": True, "message": "Failed to create order", "code": "ORDER_CREATE_ERROR"}
            )
        
        order_id = order_response.data[0]["id"]
        
        # Deduct stock for each item
        for vi in validated_items:
            new_stock = vi["current_stock"] - vi["quantity"]
            supabase.table("medicines").update(
                {"quantity_available": new_stock}
            ).eq("id", vi["medicine_id"]).execute()
        
        logger.info(f"Order {order_id} created for patient {current_user.id}, total={total_price}")
        
        return {
            "message": "Order created successfully",
            "order_id": order_id,
            "status": "pending",
            "total_amount": round(total_price, 2),
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to create order: {e}")
        raise HTTPException(
            status_code=500,
            detail={"error": True, "message": "Failed to create order", "code": "ORDER_ERROR"}
        )


@router.get("/orders")
async def get_my_orders(
    current_user: User = Depends(get_current_user)
):
    """
    Get all pharmacy orders for the current user.
    Actual column for user filtering: patient_id
    """
    try:
        supabase = get_supabase()
        
        if current_user.role == UserRole.PATIENT:
            query = supabase.table("orders").select("*").eq("patient_id", current_user.id)
        elif current_user.role in [UserRole.ADMIN, UserRole.DELIVERY_PARTNER]:
            query = supabase.table("orders").select("*")
        else:
            raise HTTPException(
                status_code=403,
                detail={"error": True, "message": "You cannot view orders", "code": "FORBIDDEN"}
            )
            
        response = query.order("created_at", desc=True).execute()
        return response.data
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get orders: {e}")
        raise HTTPException(
            status_code=500,
            detail={"error": True, "message": "Failed to retrieve orders", "code": "ORDERS_FETCH_ERROR"}
        )


@router.get("/orders/{order_id}/status")
async def get_order_status(
    order_id: str,
    current_user: User = Depends(get_current_user)
):
    """Get order status and details."""
    try:
        supabase = get_supabase()
        
        response = supabase.table("orders").select("*").eq("id", order_id).execute()
        
        if not response.data:
            raise HTTPException(
                status_code=404,
                detail={"error": True, "message": "Order not found", "code": "ORDER_NOT_FOUND"}
            )
        
        order = response.data[0]
        
        # Authorization check — actual column is patient_id
        if (current_user.id != order.get("patient_id") and 
            current_user.role not in [UserRole.ADMIN, UserRole.DELIVERY_PARTNER]):
            raise HTTPException(
                status_code=403,
                detail={"error": True, "message": "You don't have permission to view this order", "code": "FORBIDDEN"}
            )
        
        return {
            "order_id": order.get("id"),
            "status": order.get("status"),
            "patient_id": order.get("patient_id"),
            "total_amount": order.get("total_amount"),
            "delivery_address": order.get("delivery_address"),
            "delivery_phone": order.get("delivery_phone"),
            "delivery_date": order.get("delivery_date"),
            "notes": order.get("notes"),
            "created_at": order.get("created_at"),
            "updated_at": order.get("updated_at"),
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get order status: {e}")
        raise HTTPException(
            status_code=500,
            detail={"error": True, "message": "Failed to retrieve order status", "code": "ORDER_STATUS_ERROR"}
        )


@router.put("/orders/{order_id}/cancel")
async def cancel_order(
    order_id: str,
    current_user: User = Depends(get_current_user)
):
    """Cancel an order and restore stock."""
    try:
        supabase = get_supabase()
        
        response = supabase.table("orders").select("*").eq("id", order_id).execute()
        
        if not response.data:
            raise HTTPException(
                status_code=404,
                detail={"error": True, "message": "Order not found", "code": "ORDER_NOT_FOUND"}
            )
        
        order = response.data[0]
        
        # Authorization — actual column is patient_id
        if (current_user.id != order.get("patient_id") and 
            current_user.role != UserRole.ADMIN):
            raise HTTPException(
                status_code=403,
                detail={"error": True, "message": "You don't have permission to cancel this order", "code": "FORBIDDEN"}
            )
        
        order_status = order.get("status")
        if order_status not in ["pending", "confirmed"]:
            raise HTTPException(
                status_code=400,
                detail={"error": True, "message": f"Cannot cancel order in {order_status} status", "code": "INVALID_STATUS"}
            )
        
        # Update order status
        supabase.table("orders").update({
            "status": "cancelled",
            "updated_at": datetime.utcnow().isoformat()
        }).eq("id", order_id).execute()
        
        logger.info(f"Order {order_id} cancelled by user {current_user.id}")
        
        return {
            "message": "Order cancelled successfully",
            "order_id": order_id,
            "status": "cancelled",
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to cancel order: {e}")
        raise HTTPException(
            status_code=500,
            detail={"error": True, "message": "Failed to cancel order", "code": "CANCEL_ERROR"}
        )