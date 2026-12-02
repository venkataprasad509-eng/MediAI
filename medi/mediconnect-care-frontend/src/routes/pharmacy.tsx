import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { Pill, ShoppingCart, X, Plus, Minus, MapPin, Check } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { pharmacyAPI, cartAPI, addressesAPI, authAPI } from "@/lib/api";
import { toast } from "sonner";

export const Route = createFileRoute("/pharmacy")({
  head: () => ({
    meta: [
      { title: "Medicine store — MediConnect" },
      { name: "description", content: "Search medicines, add to cart and track orders." },
    ],
  }),
  component: Pharmacy,
});

const categories = ["All", "Pain Relief", "Diabetes", "Cardiac", "Skincare", "Vitamins"];

function Pharmacy() {
  const [medicines, setMedicines] = useState<any[]>([]);
  const [orders, setOrders] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [category, setCategory] = useState("All");
  
  const [cart, setCart] = useState<any>({ items: [], total_amount: 0 });
  const [isCartOpen, setIsCartOpen] = useState(false);
  
  const [addresses, setAddresses] = useState<any[]>([]);
  const [isCheckoutOpen, setIsCheckoutOpen] = useState(false);
  const [selectedAddressId, setSelectedAddressId] = useState<string | null>(null);
  const [user, setUser] = useState<any>(null);
  
  const [isAddingAddress, setIsAddingAddress] = useState(false);
  const [newAddress, setNewAddress] = useState({ address_line1: "", city: "", state: "", zip_code: "", address_type: "home" });

  const loadData = async () => {
    try {
      const u = await authAPI.getCurrentUser();
      setUser(u);
      
      const [medicinesData, ordersData, cartData, addressData] = await Promise.all([
        pharmacyAPI.listMedicines({ in_stock_only: false, limit: 100 }),
        pharmacyAPI.myOrders(),
        cartAPI.get().catch(() => ({ items: [], total_amount: 0 })),
        addressesAPI.list(u.id).catch(() => [])
      ]);
      setMedicines(Array.isArray(medicinesData) ? medicinesData : medicinesData.medicines ?? []);
      setOrders(Array.isArray(ordersData) ? ordersData : []);
      setCart(cartData);
      setAddresses(addressData);
      if (addressData.length > 0) setSelectedAddressId(addressData[0].id);
    } catch (error: any) {
      toast.error(error.message || 'Failed to load pharmacy data');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => { loadData(); }, []);

  const handleAddToCart = async (medicine_id: string) => {
    try {
      const existing = cart.items?.find((i: any) => i.medicine_id === medicine_id);
      const qty = existing ? existing.quantity + 1 : 1;
      await cartAPI.updateItem(medicine_id, qty);
      const updatedCart = await cartAPI.get();
      setCart(updatedCart);
      toast.success("Added to cart");
    } catch (error: any) {
      toast.error(error.message || "Failed to add to cart");
    }
  };

  const handleUpdateQty = async (medicine_id: string, qty: number) => {
    try {
      if (qty <= 0) {
        await cartAPI.removeItem(medicine_id);
      } else {
        await cartAPI.updateItem(medicine_id, qty);
      }
      const updatedCart = await cartAPI.get();
      setCart(updatedCart);
    } catch (error: any) {
      toast.error("Failed to update cart");
    }
  };

  const handleAddAddress = async () => {
    try {
      await addressesAPI.add(user.id, newAddress);
      const addressData = await addressesAPI.list(user.id);
      setAddresses(addressData);
      setIsAddingAddress(false);
      setNewAddress({ address_line1: "", city: "", state: "", zip_code: "", address_type: "home" });
      if (addressData.length > 0) setSelectedAddressId(addressData[addressData.length - 1].id);
      toast.success("Address added");
    } catch (e: any) {
      toast.error("Failed to add address");
    }
  };
  
  const handleCheckout = async () => {
    if (!selectedAddressId) {
      toast.error("Please select a delivery address");
      return;
    }
    const address = addresses.find(a => a.id === selectedAddressId);
    try {
      toast.loading("Placing order...");
      await cartAPI.checkout({
        delivery_address: `${address.address_line1}, ${address.city}, ${address.state} ${address.zip_code}`,
      });
      toast.dismiss();
      toast.success("Order placed successfully!");
      setIsCheckoutOpen(false);
      setIsCartOpen(false);
      loadData();
    } catch (error: any) {
      toast.dismiss();
      toast.error(error.message || "Failed to place order");
    }
  };

  const list = medicines.filter((m) => category === "All" || m.category === category);

  if (isLoading) {
    return (
      <AppShell>
        <div className="flex items-center justify-center min-h-[60vh]">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary"></div>
        </div>
      </AppShell>
    );
  }

  return (
    <>
      <AppShell>
        <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl">Medicine store</h1>
        <div className="ml-auto">
          <button 
            onClick={() => setIsCartOpen(true)}
            className="inline-flex items-center gap-2 rounded-lg border border-border bg-surface px-4 py-2 text-sm transition hover:bg-surface-alt">
            <ShoppingCart size={18} strokeWidth={1.75} /> Cart
            <span className="data-num font-semibold text-primary">{cart.items?.length || 0}</span>
          </button>
        </div>
      </div>

      <div className="mt-5 flex flex-wrap gap-2">
        {categories.map((c) => (
          <button
            key={c}
            onClick={() => setCategory(c)}
            className={`rounded-full px-3 py-1.5 text-xs transition ${category === c ? "bg-primary text-primary-foreground" : "bg-surface-alt text-muted-foreground"}`}
          >
            {c}
          </button>
        ))}
      </div>

      <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {list.map((m) => (
          <article key={m.id} className="surface-card lift-on-hover flex flex-col p-5">
            <span className="grid size-12 place-items-center rounded-lg bg-accent/10 text-accent">
              <Pill size={22} strokeWidth={1.75} />
            </span>
            <h2 className="mt-4 text-base">{m.name}</h2>
            <p className="text-xs text-muted-foreground">
              {m.category || 'Medicine'} · {m.quantity_available ?? 0} in stock
            </p>
            <div className="mt-4 flex items-center gap-3 border-t border-border pt-4">
              <span className="data-num text-lg font-semibold">
                ₹{(m.price || m.unit_price || 0).toFixed(2)}
              </span>
              <button
                onClick={() => handleAddToCart(m.id)}
                disabled={!m.quantity_available || m.quantity_available <= 0}
                className="ml-auto rounded-lg bg-primary px-4 py-2 text-sm font-medium text-primary-foreground transition active:scale-[0.98] disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {!m.quantity_available || m.quantity_available <= 0 ? 'Out of stock' : 'Add to cart'}
              </button>
            </div>
          </article>
        ))}
      </div>

      <section className="mt-10">
        <h2 className="text-lg">Recent orders</h2>
        {orders.map((order) => (
          <div key={order.id} className="surface-card mt-3 p-5">
            <p className="text-sm text-muted-foreground">
              Order #{order.id} · {order.status} · ₹{order.total_amount || 0}
            </p>
            <p className="mt-2 text-xs text-muted-foreground">
              {new Date(order.created_at).toLocaleDateString()}
            </p>
          </div>
        ))}
      </section>
      </AppShell>

      {/* Cart Drawer Overlay */}
      {isCartOpen && (
        <div className="fixed inset-0 z-50 flex justify-end bg-black/40 backdrop-blur-sm">
          <div className="w-full max-w-md bg-surface p-6 shadow-2xl h-full flex flex-col animate-fade-up">
            <div className="flex items-center justify-between border-b border-border pb-4">
              <h2 className="text-xl font-semibold">Your Cart</h2>
              <button onClick={() => setIsCartOpen(false)} className="p-2 text-muted-foreground hover:bg-surface-alt rounded-lg">
                <X size={20} />
              </button>
            </div>
            
            <div className="flex-1 overflow-y-auto py-4 space-y-4">
              {cart.items?.length === 0 ? (
                <p className="text-center text-muted-foreground">Cart is empty</p>
              ) : (
                cart.items?.map((item: any) => (
                  <div key={item.id} className="flex items-center justify-between p-3 border border-border rounded-lg bg-surface-alt">
                    <div>
                      <p className="font-medium text-sm">{item.name}</p>
                      <p className="text-xs text-primary font-semibold">₹{item.price}</p>
                    </div>
                    <div className="flex items-center gap-3">
                      <button onClick={() => handleUpdateQty(item.medicine_id, item.quantity - 1)} className="p-1 rounded-full bg-surface border border-border">
                        <Minus size={14} />
                      </button>
                      <span className="text-sm font-medium">{item.quantity}</span>
                      <button onClick={() => handleUpdateQty(item.medicine_id, item.quantity + 1)} className="p-1 rounded-full bg-surface border border-border">
                        <Plus size={14} />
                      </button>
                    </div>
                  </div>
                ))
              )}
            </div>
            
            <div className="border-t border-border pt-4">
              <div className="flex justify-between font-semibold mb-4">
                <span>Total</span>
                <span>₹{cart.total_amount?.toFixed(2)}</span>
              </div>
              <button 
                disabled={!cart.items?.length}
                onClick={() => { setIsCartOpen(false); setIsCheckoutOpen(true); }}
                className="w-full rounded-lg bg-primary py-3 font-semibold text-primary-foreground disabled:opacity-50"
              >
                Proceed to Checkout
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Checkout Modal */}
      {isCheckoutOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4">
          <div className="w-full max-w-lg bg-surface p-6 shadow-2xl rounded-2xl animate-fade-up max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b border-border pb-4 mb-4">
              <h2 className="text-xl font-semibold">Checkout</h2>
              <button onClick={() => setIsCheckoutOpen(false)} className="p-2 text-muted-foreground hover:bg-surface-alt rounded-lg">
                <X size={20} />
              </button>
            </div>
            
            <div className="space-y-4">
              <h3 className="font-medium flex items-center gap-2"><MapPin size={18} /> Delivery Address</h3>
              
              {addresses.map(addr => (
                <div 
                  key={addr.id} 
                  onClick={() => setSelectedAddressId(addr.id)}
                  className={`p-3 rounded-lg border cursor-pointer flex justify-between items-center transition ${selectedAddressId === addr.id ? 'border-primary bg-primary/5' : 'border-border'}`}
                >
                  <div>
                    <p className="text-sm font-medium capitalize">{addr.address_type}</p>
                    <p className="text-xs text-muted-foreground">{addr.address_line1}, {addr.city}</p>
                  </div>
                  {selectedAddressId === addr.id && <Check size={18} className="text-primary" />}
                </div>
              ))}
              
              {isAddingAddress ? (
                <div className="p-4 border border-border rounded-lg space-y-3 bg-surface-alt">
                  <input placeholder="Address Line 1" className="w-full p-2 text-sm rounded bg-surface border border-border" value={newAddress.address_line1} onChange={e => setNewAddress({...newAddress, address_line1: e.target.value})} />
                  <div className="grid grid-cols-2 gap-2">
                    <input placeholder="City" className="w-full p-2 text-sm rounded bg-surface border border-border" value={newAddress.city} onChange={e => setNewAddress({...newAddress, city: e.target.value})} />
                    <input placeholder="Zip Code" className="w-full p-2 text-sm rounded bg-surface border border-border" value={newAddress.zip_code} onChange={e => setNewAddress({...newAddress, zip_code: e.target.value})} />
                  </div>
                  <input placeholder="State" className="w-full p-2 text-sm rounded bg-surface border border-border" value={newAddress.state} onChange={e => setNewAddress({...newAddress, state: e.target.value})} />
                  <div className="flex justify-end gap-2 mt-2">
                    <button onClick={() => setIsAddingAddress(false)} className="px-3 py-1 text-sm bg-surface rounded border border-border">Cancel</button>
                    <button onClick={handleAddAddress} className="px-3 py-1 text-sm bg-primary text-primary-foreground rounded">Save Address</button>
                  </div>
                </div>
              ) : (
                <button onClick={() => setIsAddingAddress(true)} className="w-full py-2 border border-dashed border-primary text-primary rounded-lg text-sm font-medium transition hover:bg-primary/5">
                  + Add New Address
                </button>
              )}
              
            </div>
            
            <div className="mt-8 border-t border-border pt-4">
              <button 
                onClick={handleCheckout}
                disabled={!selectedAddressId}
                className="w-full rounded-lg bg-primary py-3 font-semibold text-primary-foreground disabled:opacity-50 transition active:scale-[0.98]"
              >
                Place Order (₹{cart.total_amount?.toFixed(2)})
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
