# -*- coding: utf-8 -*-
import base64
import io
import json
import logging
import re

from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)


class CustomerAuthController(http.Controller):
    """Sign-up and login for marketplace customers (portal; not vendors)."""

    @http.route('/marketplace/customer/register', auth='public', website=True, methods=['GET', 'POST'], sitemap=False)
    def customer_register(self, **post):
        if not request.env.user._is_public():
            return request.redirect('/marketplace')

        if request.httprequest.method == 'POST':
            name = (post.get('name') or '').strip()
            email = (post.get('email') or '').strip().lower()
            password = (post.get('password') or '').strip()
            confirm = (post.get('password_confirm') or '').strip()
            phone = (post.get('phone') or '').strip()

            errors = {}
            if not name:
                errors['name'] = 'Your name is required.'
            if not email or '@' not in email:
                errors['email'] = 'A valid email is required.'
            if len(password) < 8:
                errors['password'] = 'Password must be at least 8 characters.'
            if password != confirm:
                errors['password_confirm'] = 'Passwords do not match.'

            if not errors:
                if request.env['res.users'].sudo().search([('login', '=', email)], limit=1):
                    errors['email'] = 'An account with this email already exists. Try logging in.'

            if errors:
                return request.render(
                    'supply_chain_marketplace.customer_register',
                    {'errors': errors, 'post': post},
                )

            Partner = request.env['res.partner'].sudo()
            partner = Partner.search([('email', '=', email)], limit=1)
            if not partner:
                partner = Partner.create({
                    'name': name,
                    'email': email,
                    'phone': phone,
                })
            else:
                partner.write({'name': name or partner.name, 'phone': phone or partner.phone})

            customer_group = request.env.ref('supply_chain_marketplace.group_marketplace_customer')
            user = request.env['res.users'].sudo().create({
                'name': name,
                'login': email,
                'email': email,
                'password': password,
                'partner_id': partner.id,
                'active': True,
            })
            user.sudo().write({'group_ids': [(6, 0, [customer_group.id])]})

            try:
                request.session.authenticate(request.db, email, password)
            except Exception:
                _logger.exception('Customer auto-login failed after register for %s', email)

            return request.redirect('/marketplace')

        return request.render(
            'supply_chain_marketplace.customer_register',
            {'errors': {}, 'post': {}},
        )

    @http.route('/marketplace/customer/login', auth='public', website=True, methods=['GET', 'POST'], sitemap=False)
    def customer_login(self, redirect=None, **kwargs):
        redir_query = redirect or request.httprequest.args.get('redirect') or ''

        if not request.env.user._is_public():
            safe = redir_query if redir_query.startswith('/') else '/marketplace'
            return request.redirect(safe)

        if request.httprequest.method == 'POST':
            login = (kwargs.get('login') or '').strip()
            password = (kwargs.get('password') or '').strip()
            redir = (kwargs.get('redirect') or redir_query or '').strip()
            try:
                uid = request.session.authenticate(request.db, login, password)
                if uid:
                    vendor = request.env['marketplace.vendor'].sudo().search([
                        ('user_id', '=', uid),
                        ('state', '=', 'approved'),
                    ], limit=1)
                    if vendor:
                        return request.redirect('/marketplace/dashboard')
                    target = redir if redir.startswith('/') else '/marketplace'
                    return request.redirect(target)
            except Exception:
                pass
            return request.render(
                'supply_chain_marketplace.customer_login',
                {
                    'error': 'Invalid email or password.',
                    'login': login,
                    'redirect': redir,
                },
            )

        return request.render(
            'supply_chain_marketplace.customer_login',
            {
                'error': None,
                'login': kwargs.get('login', ''),
                'redirect': redir_query,
            },
        )


class VendorAuthController(http.Controller):
    """Redirect approved vendors to dashboard after login."""

    @http.route('/marketplace/login', auth='public', website=True, methods=['GET', 'POST'], sitemap=False)
    def vendor_login(self, redirect=None, **kwargs):
        """Dedicated login page for vendors that redirects to dashboard."""
        if not request.env.user._is_public():
            # Already logged in — check if vendor
            vendor = request.env['marketplace.vendor'].sudo().search([
                ('user_id', '=', request.env.user.id),
                ('state', '=', 'approved'),
            ], limit=1)
            if vendor:
                return request.redirect('/marketplace/dashboard')

        if request.httprequest.method == 'POST':
            login    = kwargs.get('login', '').strip()
            password = kwargs.get('password', '').strip()
            try:
                uid = request.session.authenticate(request.db, login, password)
                if uid:
                    vendor = request.env['marketplace.vendor'].sudo().search([
                        ('user_id', '=', uid), ('state', '=', 'approved'),
                    ], limit=1)
                    if vendor:
                        return request.redirect('/marketplace/dashboard')
                    pending = request.env['marketplace.vendor'].sudo().search([
                        ('user_id', '=', uid), ('state', '=', 'pending'),
                    ], limit=1)
                    if pending:
                        return request.render('supply_chain_marketplace.vendor_login',
                            {'error': 'Your application is still pending approval.', 'login': login})
                    return request.redirect('/marketplace/dashboard')
            except Exception:
                pass
            return request.render('supply_chain_marketplace.vendor_login',
                {'error': 'Invalid email or password.', 'login': login})

        return request.render('supply_chain_marketplace.vendor_login',
            {'error': None, 'login': kwargs.get('login', '')})


class MarketplaceController(http.Controller):

    # ── Helpers ───────────────────────────────────────────────────────────
    def _get_active_flash_sales(self):
        from odoo.fields import Datetime
        now = Datetime.now()
        return request.env['marketplace.flash.sale'].sudo().search([
            ('active', '=', True), ('date_start', '<=', now), ('date_end', '>=', now),
        ])

    def _get_product_discount(self, product, flash_sales):
        for fs in flash_sales:
            if fs.vendor_id == product.marketplace_vendor_id:
                return fs.discount
        return 0

    def _current_vendor(self):
        """Return approved vendor for the logged-in user, or None."""
        if request.env.user._is_public():
            return None
        return request.env['marketplace.vendor'].sudo().search([
            ('user_id', '=', request.env.user.id),
            ('state', '=', 'approved'),
        ], limit=1) or request.env['marketplace.vendor'].sudo().search([
            ('partner_id', '=', request.env.user.partner_id.id),
            ('state', '=', 'approved'),
        ], limit=1)

    # ── Homepage ──────────────────────────────────────────────────────────
    @http.route(['/', '/marketplace'], auth='public', website=True, sitemap=True)
    def marketplace_home(self, search='', category_id=None, **kwargs):
        Vendor   = request.env['marketplace.vendor'].sudo()
        Product  = request.env['product.template'].sudo()

        base_domain = [('marketplace_listed', '=', True), ('website_published', '=', True)]
        flash_sales = self._get_active_flash_sales()

        def make_pd(products):
            result = []
            for p in products:
                disc = self._get_product_discount(p, flash_sales)
                result.append({
                    'product':          p,
                    'discount':         disc,
                    'discounted_price': p.list_price * (1 - disc / 100) if disc else p.list_price,
                    'vendor':           p.marketplace_vendor_id,
                })
            return result

        all_vendors = Vendor.search([('state', '=', 'approved'), ('active', '=', True)])
        top_vendors = sorted(all_vendors, key=lambda v: (v.rating_avg or 0, v.review_count or 0), reverse=True)[:8]

        all_products = Product.search(base_domain, limit=200)
        cat_counts = {}
        for p in all_products:
            for cat in p.public_categ_ids:
                cat_counts[cat] = cat_counts.get(cat, 0) + 1
        top_categories = sorted(cat_counts.items(), key=lambda x: x[1], reverse=True)[:8]

        newest = Product.search(base_domain, order='create_date desc', limit=10)
        all_listed = Product.search(base_domain, limit=100)
        best_sellers = sorted(all_listed, key=lambda p: p.sales_count or 0, reverse=True)[:10]

        flash_products = []
        if flash_sales:
            fs_domain = base_domain + [('marketplace_vendor_id.flash_sale_ids', 'in', flash_sales.ids)]
            flash_products = make_pd(Product.search(fs_domain, limit=10))

        search_results = []
        if search:
            s_domain = base_domain + [('name', 'ilike', search)]
            search_results = make_pd(Product.search(s_domain, limit=24))

        return request.render('supply_chain_marketplace.marketplace_home', {
            'top_vendors':    top_vendors,
            'top_categories': top_categories,
            'newest':         make_pd(newest),
            'best_sellers':   make_pd(best_sellers),
            'flash_products': flash_products,
            'flash_sales':    flash_sales,
            'search':         search,
            'search_results': search_results,
        })

    # ── Vendor Storefront ─────────────────────────────────────────────────
    @http.route('/marketplace/vendor/<string:slug>', auth='public', website=True, sitemap=True)
    def vendor_storefront(self, slug, search='', **kwargs):
        vendor = request.env['marketplace.vendor'].sudo().search([
            ('slug', '=', slug), ('state', '=', 'approved'),
        ], limit=1)
        if not vendor:
            return request.not_found()

        domain = [
            ('marketplace_vendor_id', '=', vendor.id),
            ('marketplace_listed',    '=', True),
            ('website_published',     '=', True),
        ]
        if search:
            domain.append(('name', 'ilike', search))

        products    = request.env['product.template'].sudo().search(domain)
        flash_sales = self._get_active_flash_sales()
        product_data = []
        for p in products:
            discount = self._get_product_discount(p, flash_sales)
            product_data.append({
                'product':          p,
                'discount':         discount,
                'discounted_price': p.list_price * (1 - discount / 100) if discount else p.list_price,
            })

        return request.render('supply_chain_marketplace.vendor_storefront', {
            'vendor':       vendor,
            'product_data': product_data,
            'flash_sales':  flash_sales.filtered(lambda s: s.vendor_id == vendor),
            'search':       search,
            'reviews':      vendor.review_ids.filtered('active').sorted('create_date', reverse=True)[:20],
        })

    # ── Vendor Registration ───────────────────────────────────────────────
    @http.route('/marketplace/register', auth='public', website=True, methods=['GET', 'POST'])
    def vendor_register(self, **post):
        if request.httprequest.method == 'POST':
            name     = post.get('store_name', '').strip()
            email    = post.get('email', '').strip().lower()
            password = post.get('password', '').strip()
            confirm  = post.get('password_confirm', '').strip()

            # Validation
            errors = {}
            if not name:
                errors['store_name'] = 'Store name is required.'
            if not email or '@' not in email:
                errors['email'] = 'A valid email is required.'
            if len(password) < 8:
                errors['password'] = 'Password must be at least 8 characters.'
            if password != confirm:
                errors['password_confirm'] = 'Passwords do not match.'

            # Duplicate checks
            if not errors:
                if request.env['res.users'].sudo().search([('login', '=', email)], limit=1):
                    errors['email'] = 'An account with this email already exists.'
                if request.env['marketplace.vendor'].sudo().search([('email', '=', email)], limit=1):
                    errors['email'] = 'A vendor with this email is already registered.'

            if errors:
                return request.render('supply_chain_marketplace.vendor_register',
                                      {'errors': errors, 'post': post})

            # Create partner
            partner = request.env['res.partner'].sudo().search([('email', '=', email)], limit=1)
            if not partner:
                partner = request.env['res.partner'].sudo().create({
                    'name': name, 'email': email,
                    'phone': post.get('phone', ''),
                })

            # Create portal user — set groups first, then deactivate
            # Odoo 19: cannot write groups_id on archived users, so create active,
            # set group, then archive until admin approves
            user = request.env['res.users'].sudo().create({
                'name':       name,
                'login':      email,
                'email':      email,
                'password':   password,
                'partner_id': partner.id,
                'active':     True,
            })
            portal_group = request.env.ref('base.group_portal')
            user.sudo().write({'group_ids': [(6, 0, [portal_group.id])]})
            user.sudo().write({'active': False})  # archive after groups set

            # Generate slug
            slug = re.sub(r'[^a-z0-9]+', '-', name.lower().strip()).strip('-')
            base_slug, i = slug, 1
            while request.env['marketplace.vendor'].sudo().search([('slug', '=', slug)]):
                slug = f'{base_slug}-{i}'; i += 1

            # Create vendor in pending state
            request.env['marketplace.vendor'].sudo().create({
                'name':        name,
                'slug':        slug,
                'tagline':     post.get('tagline', ''),
                'email':       email,
                'phone':       post.get('phone', ''),
                'website_url': post.get('website_url', ''),
                'description': post.get('description', ''),
                'partner_id':  partner.id,
                'user_id':     user.id,
                'state':       'pending',
            })

            # Notify admins
            _logger.info('New vendor application: %s <%s>', name, email)

            return request.render('supply_chain_marketplace.vendor_register_success',
                                  {'store_name': name, 'email': email})

        return request.render('supply_chain_marketplace.vendor_register',
                              {'errors': {}, 'post': {}})

    # ── Vendor Dashboard ──────────────────────────────────────────────────
    @http.route('/marketplace/dashboard', auth='user', website=True)
    def vendor_dashboard(self, **kwargs):
        vendor = self._current_vendor()
        if not vendor:
            # Check if pending
            pending = request.env['marketplace.vendor'].sudo().search([
                ('user_id', '=', request.env.user.id),
                ('state', '=', 'pending'),
            ], limit=1)
            if pending:
                return request.render('supply_chain_marketplace.vendor_pending', {'vendor': pending})
            return request.redirect('/marketplace/register')
        orders  = request.env['sale.order'].sudo().search(
            [('marketplace_vendor_id', '=', vendor.id), ('state', '=', 'sale')])
        products = request.env['product.template'].sudo().search(
            [('marketplace_vendor_id', '=', vendor.id)])
        return request.render('supply_chain_marketplace.vendor_dashboard', {
            'vendor':        vendor,
            'products':      products,
            'orders':        orders,
            'flash_sales':   request.env['marketplace.flash.sale'].sudo().search(
                             [('vendor_id', '=', vendor.id)]),
            'chats':         request.env['marketplace.chat'].sudo().search(
                             [('vendor_id', '=', vendor.id), ('state', '=', 'open')]),
            'total_revenue': sum(orders.mapped('amount_total')),
        })

    # ── Product Setup Form (GET) ──────────────────────────────────────────
    @http.route('/marketplace/product/new', auth='user', website=True, methods=['GET'])
    def product_new(self, **kwargs):
        vendor = self._current_vendor()
        if not vendor:
            return request.redirect('/marketplace/dashboard')
        categories = request.env['product.public.category'].sudo().search([])
        attributes = request.env['product.attribute'].sudo().search([])
        return request.render('supply_chain_marketplace.vendor_product_form', {
            'vendor': vendor, 'product': None, 'categories': categories,
            'attributes': attributes, 'errors': {}, 'post': {},
        })

    @http.route('/marketplace/product/<int:product_id>/edit', auth='user', website=True, methods=['GET'])
    def product_edit(self, product_id, **kwargs):
        vendor = self._current_vendor()
        if not vendor:
            return request.redirect('/marketplace/dashboard')
        product = request.env['product.template'].sudo().browse(product_id)
        if not product.exists() or product.marketplace_vendor_id.id != vendor.id:
            return request.not_found()
        categories = request.env['product.public.category'].sudo().search([])
        attributes = request.env['product.attribute'].sudo().search([])
        attachments = request.env['ir.attachment'].sudo().search([
            ('res_model', '=', 'product.template'), ('res_id', '=', product.id),
        ])
        return request.render('supply_chain_marketplace.vendor_product_form', {
            'vendor': vendor, 'product': product, 'categories': categories,
            'attributes': attributes, 'attachments': attachments,
            'errors': {}, 'post': {},
        })

    # ── Product Setup Form (POST) ─────────────────────────────────────────
    @http.route('/marketplace/product/save', auth='user', website=True, methods=['POST'])
    def product_save(self, **post):
        vendor = self._current_vendor()
        if not vendor:
            return request.redirect('/marketplace/dashboard')

        errors = {}
        name  = post.get('name', '').strip()
        price = post.get('list_price', '').strip()
        if not name:
            errors['name'] = 'Product name is required.'
        try:
            price = float(price)
            if price < 0:
                raise ValueError
        except (ValueError, TypeError):
            errors['list_price'] = 'Enter a valid price.'

        if errors:
            product_id = post.get('product_id')
            product = request.env['product.template'].sudo().browse(int(product_id)) if product_id else None
            categories = request.env['product.public.category'].sudo().search([])
            attributes = request.env['product.attribute'].sudo().search([])
            return request.render('supply_chain_marketplace.vendor_product_form', {
                'vendor': vendor, 'product': product,
                'categories': categories, 'attributes': attributes,
                'errors': errors, 'post': post,
            })

        # Categories
        cat_ids = [(6, 0, [int(c) for c in request.httprequest.form.getlist('public_categ_ids') if c])]

        # Primary image (first upload)
        image_vals = {}
        files = request.httprequest.files
        primary_img = files.get('image_1920')
        if primary_img and primary_img.filename:
            image_vals['image_1920'] = base64.b64encode(primary_img.read())

        vals = {
            'name':                  name,
            'list_price':            price,
            'description_sale':      post.get('description_sale', ''),
            'description_ecommerce': post.get('description_ecommerce', ''),
            'marketplace_vendor_id': vendor.id,
            'marketplace_listed':    post.get('marketplace_listed') == 'on',
            'website_published':     post.get('website_published') == 'on',
            'public_categ_ids':      cat_ids,
            **image_vals,
        }

        product_id = post.get('product_id')
        if product_id:
            product = request.env['product.template'].sudo().browse(int(product_id))
            if not (product.exists() and product.marketplace_vendor_id.id == vendor.id):
                return request.not_found()
            product.write(vals)
        else:
            product = request.env['product.template'].sudo().create(vals)

        # Extra gallery images → ir.attachment
        extra_images = files.getlist('gallery_images')
        for img_file in extra_images:
            if img_file and img_file.filename:
                request.env['ir.attachment'].sudo().create({
                    'name':     img_file.filename,
                    'res_model': 'product.template',
                    'res_id':   product.id,
                    'datas':    base64.b64encode(img_file.read()),
                    'mimetype': img_file.content_type,
                    'type':     'binary',
                })

        # File attachments (PDFs, docs, etc.)
        file_uploads = files.getlist('product_files')
        for f in file_uploads:
            if f and f.filename:
                request.env['ir.attachment'].sudo().create({
                    'name':     f.filename,
                    'res_model': 'product.template',
                    'res_id':   product.id,
                    'datas':    base64.b64encode(f.read()),
                    'mimetype': f.content_type,
                    'type':     'binary',
                })

        # Variants — attribute lines
        # Format from form: attr_name_0, attr_values_0 (comma-separated), attr_name_1, ...
        Attribute = request.env['product.attribute'].sudo()
        AttrValue = request.env['product.attribute.value'].sudo()
        AttrLine  = request.env['product.template.attribute.line'].sudo()

        attr_names  = request.httprequest.form.getlist('attr_name')
        attr_values = request.httprequest.form.getlist('attr_values')

        if attr_names:
            # Remove old attribute lines and rebuild
            product.attribute_line_ids.unlink()
            for attr_name, values_str in zip(attr_names, attr_values):
                attr_name = attr_name.strip()
                if not attr_name or not values_str.strip():
                    continue
                # Get or create attribute
                attr = Attribute.search([('name', '=ilike', attr_name)], limit=1)
                if not attr:
                    attr = Attribute.create({'name': attr_name, 'create_variant': 'always'})
                # Get or create values
                value_ids = []
                for v in values_str.split(','):
                    v = v.strip()
                    if not v:
                        continue
                    val = AttrValue.search([('name', '=ilike', v), ('attribute_id', '=', attr.id)], limit=1)
                    if not val:
                        val = AttrValue.create({'name': v, 'attribute_id': attr.id})
                    value_ids.append(val.id)
                if value_ids:
                    AttrLine.create({
                        'product_tmpl_id': product.id,
                        'attribute_id':    attr.id,
                        'value_ids':       [(6, 0, value_ids)],
                    })

        return request.redirect('/marketplace/dashboard')

    # ── Delete attachment ─────────────────────────────────────────────────
    @http.route('/marketplace/product/attachment/delete', auth='user', type='jsonrpc', methods=['POST'])
    def delete_attachment(self, attachment_id, product_id, **kwargs):
        vendor = self._current_vendor()
        if not vendor:
            return {'error': 'Not authorized'}
        product = request.env['product.template'].sudo().browse(int(product_id))
        if not product.exists() or product.marketplace_vendor_id.id != vendor.id:
            return {'error': 'Not authorized'}
        att = request.env['ir.attachment'].sudo().browse(int(attachment_id))
        if att.exists() and att.res_model == 'product.template' and att.res_id == product.id:
            att.unlink()
            return {'success': True}
        return {'error': 'Not found'}

    # ── Bulk Upload — Template Download ──────────────────────────────────
    @http.route('/marketplace/product/bulk/template', auth='user', website=False)
    def bulk_template(self, **kwargs):
        vendor = self._current_vendor()
        if not vendor:
            return request.redirect('/marketplace/dashboard')

        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill, Alignment
        except ImportError:
            return request.make_response(
                'openpyxl not installed', headers=[('Content-Type', 'text/plain')])

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = 'Products'

        headers = [
            'name*', 'price*', 'description_ecommerce',
            'description_sale', 'category', 'listed(yes/no)', 'published(yes/no)',
        ]
        examples = [
            'Silver Ring', '299.00', 'Beautiful handcrafted silver ring.',
            'Classic design', 'Rings', 'yes', 'yes',
        ]

        # Style headers
        header_fill = PatternFill('solid', fgColor='EE4D2D')
        for col, h in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=h)
            cell.font      = Font(bold=True, color='FFFFFF')
            cell.fill      = header_fill
            cell.alignment = Alignment(horizontal='center')
            ws.column_dimensions[cell.column_letter].width = max(18, len(h) + 4)

        # Example row
        for col, val in enumerate(examples, 1):
            ws.cell(row=2, column=col, value=val)

        # Instructions sheet
        ws2 = wb.create_sheet('Instructions')
        instructions = [
            ('Column', 'Description', 'Required'),
            ('name*',             'Product name',                         'Yes'),
            ('price*',            'Selling price (number)',               'Yes'),
            ('description_ecommerce', 'eCommerce description text',      'No'),
            ('description_sale',  'Internal sales description',           'No'),
            ('category',          'Category name (must exist in system)', 'No'),
            ('listed(yes/no)',     'Show in marketplace listing',          'No'),
            ('published(yes/no)', 'Publish on website',                   'No'),
        ]
        for row_i, row in enumerate(instructions, 1):
            for col_i, val in enumerate(row, 1):
                cell = ws2.cell(row=row_i, column=col_i, value=val)
                if row_i == 1:
                    cell.font = Font(bold=True)
                ws2.column_dimensions[cell.column_letter].width = 36

        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)

        return request.make_response(buf.read(), headers=[
            ('Content-Type',        'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'),
            ('Content-Disposition', 'attachment; filename="palmyra_product_template.xlsx"'),
        ])

    # ── Bulk Upload — Process ─────────────────────────────────────────────
    @http.route('/marketplace/product/bulk/upload', auth='user', website=True, methods=['POST'])
    def bulk_upload(self, **post):
        vendor = self._current_vendor()
        if not vendor:
            return request.redirect('/marketplace/dashboard')

        xlsx_file = request.httprequest.files.get('bulk_file')
        if not xlsx_file:
            return request.redirect('/marketplace/dashboard?bulk_error=no_file')

        try:
            import openpyxl
        except ImportError:
            return request.redirect('/marketplace/dashboard?bulk_error=no_openpyxl')

        try:
            wb = openpyxl.load_workbook(
                io.BytesIO(xlsx_file.read()), read_only=True, data_only=True)
            ws = wb.active
            rows = list(ws.iter_rows(values_only=True))
        except Exception as e:
            _logger.warning('Bulk upload parse error: %s', e)
            return request.redirect('/marketplace/dashboard?bulk_error=parse_error')

        if len(rows) < 2:
            return request.redirect('/marketplace/dashboard?bulk_error=empty')

        headers = [str(h).strip().lower() if h else '' for h in rows[0]]

        def col(name):
            try:
                return headers.index(name)
            except ValueError:
                return None

        idx_name    = col('name*')
        idx_price   = col('price*')
        idx_desc_ec = col('description_ecommerce')
        idx_desc_s  = col('description_sale')
        idx_cat     = col('category')
        idx_listed  = col('listed(yes/no)')
        idx_pub     = col('published(yes/no)')

        if idx_name is None or idx_price is None:
            return request.redirect('/marketplace/dashboard?bulk_error=bad_headers')

        created = updated = errors = 0
        Product  = request.env['product.template'].sudo()
        Category = request.env['product.public.category'].sudo()

        for row in rows[1:]:
            if not any(row):
                continue
            try:
                name  = str(row[idx_name] or '').strip()
                price = float(row[idx_price] or 0)
                if not name or price < 0:
                    errors += 1
                    continue

                # Resolve category
                cat_ids = []
                if idx_cat is not None and row[idx_cat]:
                    cat = Category.search([('name', 'ilike', str(row[idx_cat]).strip())], limit=1)
                    if cat:
                        cat_ids = [(6, 0, [cat.id])]

                def yn(idx):
                    if idx is None:
                        return True
                    v = str(row[idx] or '').strip().lower()
                    return v in ('yes', 'y', '1', 'true')

                vals = {
                    'name':                  name,
                    'list_price':            price,
                    'description_ecommerce': str(row[idx_desc_ec] or '') if idx_desc_ec is not None else '',
                    'description_sale':      str(row[idx_desc_s] or '') if idx_desc_s is not None else '',
                    'marketplace_vendor_id': vendor.id,
                    'marketplace_listed':    yn(idx_listed),
                    'website_published':     yn(idx_pub),
                }
                if cat_ids:
                    vals['public_categ_ids'] = cat_ids

                # Update if same vendor already has this product name
                existing = Product.search([
                    ('name', '=', name),
                    ('marketplace_vendor_id', '=', vendor.id),
                ], limit=1)
                if existing:
                    existing.write(vals)
                    updated += 1
                else:
                    Product.create(vals)
                    created += 1

            except Exception as e:
                _logger.warning('Bulk row error: %s', e)
                errors += 1

        return request.redirect(
            f'/marketplace/dashboard?bulk_created={created}&bulk_updated={updated}&bulk_errors={errors}')

    # ── Review Submit ─────────────────────────────────────────────────────
    @http.route('/marketplace/review/submit', auth='user', type='jsonrpc', methods=['POST'])
    def submit_review(self, vendor_id, rating, title='', body='', **kwargs):
        partner = request.env.user.partner_id
        vendor  = request.env['marketplace.vendor'].sudo().browse(vendor_id)
        if not vendor.exists():
            return {'error': 'Vendor not found'}
        if request.env['marketplace.review'].sudo().search(
                [('vendor_id', '=', vendor_id), ('partner_id', '=', partner.id)], limit=1):
            return {'error': 'Already reviewed'}
        verified = bool(request.env['sale.order'].sudo().search([
            ('partner_id', '=', partner.id),
            ('marketplace_vendor_id', '=', vendor_id),
            ('state', '=', 'sale'),
        ], limit=1))
        request.env['marketplace.review'].sudo().create({
            'vendor_id': vendor_id, 'partner_id': partner.id,
            'rating': int(rating), 'title': title, 'body': body, 'verified': verified,
        })
        vendor._compute_rating()
        return {'success': True}

    # ── Chat ──────────────────────────────────────────────────────────────
    @http.route('/marketplace/chat/send', auth='user', type='jsonrpc', methods=['POST'])
    def chat_send(self, vendor_id, message, **kwargs):
        partner = request.env.user.partner_id
        thread  = request.env['marketplace.chat'].sudo().search([
            ('vendor_id', '=', vendor_id), ('partner_id', '=', partner.id),
        ], limit=1)
        if not thread:
            thread = request.env['marketplace.chat'].sudo().create(
                {'vendor_id': vendor_id, 'partner_id': partner.id})
        msg = request.env['marketplace.chat.message'].sudo().create({
            'chat_id': thread.id, 'sender_id': partner.id,
            'body': message, 'is_vendor': False,
        })
        return {'success': True, 'thread_id': thread.id, 'message_id': msg.id}

    @http.route('/marketplace/chat/messages', auth='user', type='jsonrpc', methods=['POST'])
    def chat_messages(self, vendor_id, **kwargs):
        partner = request.env.user.partner_id
        thread  = request.env['marketplace.chat'].sudo().search([
            ('vendor_id', '=', vendor_id), ('partner_id', '=', partner.id),
        ], limit=1)
        if not thread:
            return {'messages': []}
        return {'messages': [{'id': m.id, 'body': m.body, 'sender': m.sender_id.name,
            'is_vendor': m.is_vendor, 'date': m.create_date.isoformat(),
        } for m in thread.message_ids], 'thread_id': thread.id}

    # ── Traceability API ──────────────────────────────────────────────────
    @http.route('/marketplace/api/traceability/<int:product_id>',
                auth='public', type='jsonrpc', methods=['POST'])
    def get_traceability(self, product_id, **kwargs):
        product = request.env['product.template'].sudo().browse(product_id)
        if not product.exists():
            return {'error': 'Product not found'}
        BlockchainEvent = request.env['blockchain.event'].sudo()
        so_ids   = request.env['sale.order.line'].sudo().search(
            [('product_id.product_tmpl_id', '=', product_id)]).mapped('order_id').ids
        po_ids   = request.env['purchase.order.line'].sudo().search(
            [('product_id.product_tmpl_id', '=', product_id)]).mapped('order_id').ids
        pick_ids = request.env['stock.move'].sudo().search(
            [('product_id.product_tmpl_id', '=', product_id)]).mapped('picking_id').ids
        mrp_ids  = request.env['mrp.production'].sudo().search(
            [('product_id.product_tmpl_id', '=', product_id)]).ids
        wo_ids   = request.env['mrp.workorder'].sudo().search(
            [('production_id', 'in', mrp_ids)]).ids if mrp_ids else []
        events = BlockchainEvent.search([
            '|', '|', '|', '|',
            '&', ('res_model', '=', 'sale.order'),     ('res_id', 'in', so_ids),
            '&', ('res_model', '=', 'purchase.order'), ('res_id', 'in', po_ids),
            '&', ('res_model', '=', 'stock.picking'),  ('res_id', 'in', pick_ids),
            '&', ('res_model', '=', 'mrp.production'), ('res_id', 'in', mrp_ids or [0]),
            '&', ('res_model', '=', 'mrp.workorder'),  ('res_id', 'in', wo_ids or [0]),
        ], order='create_date asc')
        vendor = product.marketplace_vendor_id
        return {
            'product': {'id': product.id, 'name': product.name},
            'vendor':  {'name': vendor.name if vendor else '',
                        'slug': vendor.slug if vendor else '',
                        'show_traceability': vendor.show_traceability if vendor else False},
            'events': [{'id': e.id, 'event_type': e.event_type, 'trigger': e.trigger,
                'trigger_label': dict(e._fields['trigger'].selection).get(e.trigger, e.trigger),
                'res_name': e.res_name or '',
                'state': e.state, 'ipfs_cid': e.ipfs_cid or '', 'tx_hash': e.cardano_tx_hash or '',
                'network': e.cardano_network or 'preprod',
                'confirmed_at': e.confirmed_at.isoformat() if e.confirmed_at else '',
                'created_at': e.create_date.isoformat() if e.create_date else '',
            } for e in events],
            'total': len(events),
        }
