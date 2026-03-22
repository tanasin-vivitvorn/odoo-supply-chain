# JWL Marketplace - Phase 1

โมดูล JWL Marketplace สำหรับ Odoo 19 ที่อัพเกรด eCommerce (website_sale) ให้เป็น marketplace MVP

## ภาพรวม Phase 1

**เป้าหมายหลัก:**
- **NO multi-vendor checkout** - ตะกร้าสินค้าต้องมีสินค้าจากผู้ขายเพียงคนเดียวเท่านั้น
- ผู้ขายสามารถจัดการสินค้า/ข้อเสนอของตนเองและเห็นเฉพาะคำสั่งซื้อของตนเอง
- Admin อนุมัติผู้ขายและเห็นข้อมูลทั้งหมด

## โครงสร้างโมดูล

```
jwl_marketplace/
├── __init__.py
├── __manifest__.py
├── controllers/
│   ├── __init__.py
│   └── main.py          # Override cart_update และ vendor pages
├── models/
│   ├── __init__.py
│   ├── vendor.py        # jwl.marketplace.vendor
│   ├── product_template.py  # Extend product.template
│   ├── sale_order.py    # Extend sale.order และ sale.order.line
│   ├── commission.py    # jwl.marketplace.commission.line
│   ├── res_users.py     # Extend res.users
│   ├── res_config_settings.py  # Configuration
│   └── website.py       # Extend website.sale_product_domain
├── security/
│   ├── jwl_marketplace_security.xml  # Groups และ record rules
│   └── ir.model.access.csv           # Access rights
├── views/
│   ├── vendor_views.xml
│   ├── product_views.xml
│   ├── sale_order_views.xml
│   ├── commission_views.xml
│   ├── res_config_settings_views.xml
│   ├── menus.xml
│   └── templates.xml    # Website templates
└── data/
    └── res_config_settings_data.xml
```

## ฟีเจอร์หลัก

### 1. Vendor Management
- สร้าง Vendor (`jwl.marketplace.vendor`)
- State workflow: Draft → Pending → Approved → Suspended
- Commission rate configuration
- Vendor users assignment
- Website publication control

### 2. Product Linkage
- Products linked to vendors (`product.template.vendor_id`)
- Only approved vendor products can be sold on website
- Automatic vendor state filtering
- Platform products (optional, via config)

### 3. Single-Vendor Cart Enforcement
- Cart can only contain products from ONE vendor
- Automatic vendor assignment from first product
- Block adding products from different vendors
- Server-side constraints for security

### 4. Commission Tracking
- Automatic commission line creation on order confirmation
- Commission states: Pending → Invoiced → Paid
- Commission calculation based on vendor rate

### 5. Security & Access Control
- **Group: Marketplace Vendor User** - Vendors can only manage their products/orders
- **Group: Marketplace Manager** - Full access to all marketplace data
- Record rules enforce vendor isolation

### 6. Website Pages
- `/vendors` - List of approved vendors
- `/vendor/<id>` - Vendor page with products

## การติดตั้งและตั้งค่า

### 1. ติดตั้งโมดูล
```bash
# Update module list
./odoo-bin -u all -d your_database --stop-after-init

# Install module
./odoo-bin -i jwl_marketplace -d your_database --stop-after-init
```

### 2. ตั้งค่า Configuration
1. ไปที่ **Settings > Marketplace Settings**
2. ตั้งค่า:
   - **Allow Platform Products**: เปิด/ปิดสินค้าแบบ platform (ไม่มี vendor)
   - **Default Commission Rate**: อัตราคอมมิชชั่นเริ่มต้น (%)

### 3. สร้าง Vendor
1. ไปที่ **Marketplace > Vendors**
2. สร้าง Vendor ใหม่:
   - ชื่อ Vendor
   - Partner (เลือกจาก res.partner)
   - Commission Rate (%)
   - Vendor Users (ผู้ใช้ที่สามารถจัดการ vendor นี้)
3. ส่งให้อนุมัติ: คลิก **Submit for Approval**
4. Admin อนุมัติ: คลิก **Approve**

### 4. ผูกสินค้ากับ Vendor
1. ไปที่ **Products**
2. แก้ไขสินค้า
3. เลือก **Vendor** field
4. เผยแพร่บนเว็บไซต์ (Website Published = True)

## ขั้นตอนการทดสอบ (Acceptance Test)

### Test 1: Vendor Creation & Approval
**วัตถุประสงค์**: ทดสอบการสร้าง vendor และอนุมัติ

**ขั้นตอน**:
1. สร้าง Partner ใหม่: **Contacts > Create**
2. สร้าง Vendor ใหม่: **Marketplace > Vendors > Create**
   - Name: "Test Vendor A"
   - Partner: เลือก Partner ที่สร้าง
   - Commission Rate: 10%
   - State: Draft
3. คลิก **Submit for Approval** → State ควรเป็น "Pending"
4. Login เป็น Admin → คลิก **Approve** → State ควรเป็น "Approved"

**ผลลัพธ์ที่คาดหวัง**:
- ✅ Vendor state เปลี่ยนตาม workflow
- ✅ Vendor แสดงในหน้า `/vendors` เมื่อ approved และ website_published = True

---

### Test 2: Vendor Product Management
**วัตถุประสงค์**: ทดสอบการจัดการสินค้าของ vendor

**ขั้นตอน**:
1. Login เป็น Vendor User (user ที่อยู่ใน vendor.user_ids)
2. ไปที่ **My Marketplace > My Products**
3. สร้างสินค้าใหม่:
   - Name: "Product from Vendor A"
   - Vendor: Vendor A (ควร auto-select)
   - Saleable: True
   - Website Published: True
4. ดูสินค้าของ vendor อื่น → ควรไม่เห็นสินค้าของ vendor อื่น

**ผลลัพธ์ที่คาดหวัง**:
- ✅ Vendor user สร้างสินค้าได้
- ✅ Vendor user เห็นเฉพาะสินค้าของตนเอง
- ✅ สินค้าปรากฏบน website เมื่อ vendor.state = 'approved'

---

### Test 3: Shop Filtering
**วัตถุประสงค์**: ทดสอบการกรองสินค้าบน website

**ขั้นตอน**:
1. เปิด website (`/shop`)
2. ตรวจสอบสินค้าที่แสดง:
   - สินค้าที่มี vendor.state = 'approved' → แสดง
   - สินค้าที่มี vendor.state = 'pending' → ไม่แสดง
   - สินค้าที่ไม่มี vendor (ถ้า allow_platform_products = False) → ไม่แสดง

**ผลลัพธ์ที่คาดหวัง**:
- ✅ เฉพาะสินค้าที่ vendor approved แสดงบน website
- ✅ สินค้าที่ vendor ไม่ได้ publish ไม่แสดง

---

### Test 4: Single-Vendor Cart Enforcement
**วัตถุประสงค์**: ทดสอบการบังคับตะกร้าให้มีสินค้าจาก vendor เดียว

**ขั้นตอน**:
1. สร้าง Vendor A และ Vendor B (ทั้งคู่ approved)
2. สร้างสินค้าสำหรับ Vendor A และ Vendor B
3. เปิด website:
   - เพิ่มสินค้าจาก Vendor A ลงตะกร้า → สำเร็จ
   - เพิ่มสินค้าอื่นจาก Vendor A → สำเร็จ
   - พยายามเพิ่มสินค้าจาก Vendor B → **ควรแสดง error message**: "Your cart can only contain items from one vendor..."
4. เช็ค cart → ควรมีเฉพาะสินค้าจาก Vendor A

**ผลลัพธ์ที่คาดหวัง**:
- ✅ ตะกร้าสามารถมีสินค้าจาก vendor เดียว
- ✅ การเพิ่มสินค้าจาก vendor อื่นถูกบล็อก
- ✅ แสดง error message ที่ชัดเจน

---

### Test 5: Order Confirmation & Commission
**วัตถุประสงค์**: ทดสอบการสร้าง commission line เมื่อ confirm order

**ขั้นตอน**:
1. สร้าง Order ที่มีสินค้าจาก Vendor A
2. Confirm Order (action_confirm)
3. ไปที่ **Marketplace > Commission Lines**
4. ตรวจสอบ commission line ที่สร้าง:
   - Order ID: ตรงกับ order ที่ confirm
   - Vendor: Vendor A
   - Amount Subtotal: ตรงกับ order amount_untaxed
   - Commission Rate: ตรงกับ vendor.commission_rate
   - Commission Amount: คำนวณถูกต้อง (subtotal * rate / 100)
   - State: Pending

**ผลลัพธ์ที่คาดหวัง**:
- ✅ Commission line สร้างอัตโนมัติเมื่อ confirm order
- ✅ ค่าต่างๆ ถูกต้องตามที่คาดหวัง

---

### Test 6: Vendor Order Visibility
**วัตถุประสงค์**: ทดสอบ vendor เห็นเฉพาะคำสั่งซื้อของตนเอง

**ขั้นตอน**:
1. Login เป็น Vendor A User
2. ไปที่ **My Marketplace > My Orders**
3. ตรวจสอบ:
   - ควรเห็นเฉพาะ orders ที่ vendor_id = Vendor A
   - ไม่เห็น orders ของ vendor อื่น
4. Login เป็น Admin:
   - ไปที่ **Sales > Orders**
   - ควรเห็น orders ทั้งหมด (รวม vendor orders)

**ผลลัพธ์ที่คาดหวัง**:
- ✅ Vendor user เห็นเฉพาะ orders ของตนเอง
- ✅ Admin เห็น orders ทั้งหมด

---

## หมายเหตุสำคัญ

### Security
- ✅ ใช้ record rules สำหรับ server-side security
- ✅ ใช้ constraints สำหรับ data validation
- ✅ UI enforcement เป็นเพียง convenience

### Extensibility for Phase 2
- โครงสร้างรองรับการ split orders เป็น vendor sub-orders
- Commission lines แยกตาม vendor
- Vendor field ใน order และ order line พร้อมสำหรับ multi-vendor checkout

### Known Limitations (Phase 1)
- ❌ ไม่รองรับ multi-vendor checkout (ตาม design Phase 1)
- ❌ ไม่มีการจัดการ inventory per vendor
- ❌ ไม่มีการจัดการ shipping per vendor
- ❌ ไม่มีการจัดการ payment per vendor

## การแก้ไขปัญหา (Troubleshooting)

### ปัญหา: สินค้าไม่แสดงบน website
**แก้ไข**:
1. ตรวจสอบ vendor.state = 'approved'
2. ตรวจสอบ vendor.website_published = True
3. ตรวจสอบ product.website_published = True
4. ตรวจสอบ product.sale_ok = True

### ปัญหา: ไม่สามารถเพิ่มสินค้าลงตะกร้า
**แก้ไข**:
1. ตรวจสอบ vendor.state = 'approved'
2. ตรวจสอบ product.website_published = True
3. ตรวจสอบตะกร้ามีสินค้าจาก vendor อื่นหรือไม่ (ต้อง empty cart ก่อน)

### ปัญหา: Vendor user ไม่เห็นสินค้า/orders ของตนเอง
**แก้ไข**:
1. ตรวจสอบ user อยู่ใน vendor.user_ids หรือไม่
2. ตรวจสอบ user มี group_marketplace_vendor
3. ตรวจสอบ record rules ใน security/jwl_marketplace_security.xml

## การอัพเกรดเป็น Phase 2

เมื่อพร้อมสำหรับ Phase 2 (multi-vendor checkout):
1. แก้ไข cart logic ให้รองรับหลาย vendors
2. แยก orders เป็น vendor sub-orders
3. จัดการ shipping/payment per vendor
4. อัพเดต commission calculation

---

**Version**: 19.0.1.0.0  
**License**: LGPL-3  
**Author**: Your Company

