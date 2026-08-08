from flask import Flask, Response, abort, render_template, request, redirect, url_for, session, flash, jsonify
import base64
import requests
from functools import wraps
import os
import re

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "coffeecode-local-session-change-this")
app.config['MAX_CONTENT_LENGTH'] = 8 * 1024 * 1024  # 8 MB límite máximo de subida
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

API_URL = os.environ.get("API_URL", "http://localhost:8000/api")
API_TIMEOUT = (4, 30)

@app.get('/health')
def health():
    api_health_url = API_URL.rsplit('/api', 1)[0] + '/health'
    try:
        upstream = requests.get(api_health_url, timeout=(2, 5))
        if upstream.status_code == 200:
            return {"status": "healthy", "api": "connected"}
    except requests.exceptions.RequestException:
        pass
    return {"status": "degraded", "api": "unavailable"}, 503

@app.get('/favicon.ico')
def favicon():
    return app.send_static_file('img/logo.png')

# Manejo de error por payload demasiado grande (imagen o formulario > 8MB)
@app.errorhandler(413)
def request_entity_too_large(error):
    flash("⚠️ La imagen es demasiado grande. Por favor selecciona una imagen más pequeña (máx. 8 MB).")
    return redirect(request.referrer or url_for('personal'))

# Decorador para proteger rutas
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'token' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function


# --- RUTA LOGIN (GET & POST) ---
@app.route('/', methods=['GET', 'POST'])
@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'token' in session:
        return redirect(url_for('dashboard'))
        
    error = None
    if request.method == 'POST':
        email = request.form.get('username')
        password = request.form.get('password')
        
        try:
            # Petición OAuth2 a FastAPI
            response = requests.post(
                f"{API_URL}/auth/login",
                data={"username": email, "password": password},
                timeout=API_TIMEOUT,
            )
            
            if response.status_code == 200:
                token_data = response.json()
                token = token_data['access_token']
                
                # Obtener perfil del usuario logueado para validar rol
                profile_resp = requests.get(
                    f"{API_URL}/colaboradores/me/profile",
                    headers={"Authorization": f"Bearer {token}"},
                    timeout=API_TIMEOUT,
                )
                
                if profile_resp.status_code == 200:
                    profile = profile_resp.json()
                    
                    if profile.get('role') == 'ADMINISTRADOR':
                        # Guardar sesión en cookies de Flask
                        profile['initials'] = ''.join([n[0] for n in profile.get('name', '').split() if n][:2]).upper() if profile.get('name') else 'CC'
                        profile['has_photo'] = bool(profile.get('photo'))
                        profile.pop('photo', None)  # Evita guardar una imagen base64 dentro de la cookie.
                        session['token'] = token
                        session['user'] = profile
                        return redirect(url_for('dashboard'))
                    else:
                        error = "Acceso restringido: Solo Administradores tienen acceso a este panel."
                else:
                    error = "Error al recuperar el perfil del colaborador."
            else:
                try:
                    error = response.json().get("detail", "Correo electrónico o contraseña incorrectos.")
                except ValueError:
                    error = "Correo electrónico o contraseña incorrectos."
        except requests.exceptions.RequestException:
            error = "No se pudo conectar con el servidor de la API."
            
    return render_template('login.html', error=error)

# --- RUTA LOGOUT ---
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/api/my-profile', methods=['GET', 'PUT'])
@login_required
def my_profile_api():
    headers = {"Authorization": f"Bearer {session['token']}"}
    try:
        if request.method == 'PUT':
            payload = request.get_json(silent=True) or {}
            if 'photo' in payload:
                photo = payload.get('photo')
                if photo and (not isinstance(photo, str) or len(photo) > 5_500_000):
                    return jsonify({"detail": "La foto procesada es demasiado grande."}), 400
                profile_update = requests.put(
                    f"{API_URL}/colaboradores/me/profile",
                    json={"photo": photo},
                    headers=headers,
                    timeout=API_TIMEOUT,
                )
                if profile_update.status_code != 200:
                    return jsonify({"detail": profile_update.json().get("detail", "No se pudo actualizar la foto")}), profile_update.status_code

            current_password = payload.get('current_password')
            new_password = payload.get('new_password')
            if current_password or new_password:
                if not current_password or not new_password:
                    return jsonify({"detail": "Completa la contraseña actual y la nueva contraseña."}), 400
                password_update = requests.put(
                    f"{API_URL}/colaboradores/me/password",
                    json={"current_password": current_password, "new_password": new_password},
                    headers=headers,
                    timeout=API_TIMEOUT,
                )
                if password_update.status_code != 200:
                    return jsonify({"detail": password_update.json().get("detail", "No se pudo cambiar la contraseña")}), password_update.status_code

        profile_response = requests.get(
            f"{API_URL}/colaboradores/me/profile",
            headers=headers,
            timeout=API_TIMEOUT,
        )
        if profile_response.status_code != 200:
            return jsonify({"detail": "No se pudo recuperar el perfil."}), profile_response.status_code

        profile = profile_response.json()
        session_profile = {key: value for key, value in profile.items() if key != 'photo'}
        session_profile['initials'] = ''.join([part[0] for part in profile.get('name', '').split() if part][:2]).upper() or 'CC'
        session_profile['has_photo'] = bool(profile.get('photo'))
        session['user'] = session_profile
        return jsonify(profile)
    except requests.exceptions.RequestException:
        return jsonify({"detail": "No se pudo conectar con la API."}), 503

@app.get('/perfil/foto')
@login_required
def profile_photo():
    headers = {"Authorization": f"Bearer {session['token']}"}
    try:
        response = requests.get(f"{API_URL}/colaboradores/me/profile", headers=headers, timeout=API_TIMEOUT)
        if response.status_code != 200:
            abort(404)
        photo = response.json().get('photo') or ''
        match = re.fullmatch(r"data:(image/(?:png|jpeg|webp|gif));base64,(.+)", photo, re.DOTALL)
        if match:
            image_bytes = base64.b64decode(match.group(2), validate=True)
            return Response(image_bytes, mimetype=match.group(1), headers={"Cache-Control": "no-store, max-age=0"})
        if photo.startswith(('http://', 'https://')):
            return redirect(photo)
    except (requests.exceptions.RequestException, ValueError):
        pass
    abort(404)

# --- RUTA DASHBOARD ---
@app.route('/dashboard')
@login_required
def dashboard():
    headers = {"Authorization": f"Bearer {session['token']}"}
    kpis = {"sales_today": 0.0, "active_orders_count": 0, "total_products": 0, "total_users": 0}
    pedidos_activos = []
    alertas = []
    
    try:
        kpi_resp = requests.get(f"{API_URL}/estadisticas/dashboard-kpis", headers=headers)
        if kpi_resp.status_code == 200:
            kpis = kpi_resp.json()
            if 'sales_today' in kpis:
                kpis['sales_today'] = float(kpis['sales_today'] or 0.0)
            
        # 2. Obtener comandas activas
        pedidos_resp = requests.get(f"{API_URL}/pedidos", headers=headers)
        if pedidos_resp.status_code == 200:
            all_pedidos = pedidos_resp.json()
            for p in all_pedidos:
                total_price = 0.0
                for d in p.get('detalles', []):
                    prod = d.get('producto')
                    if prod:
                        total_price += d['quantity'] * float(prod['price'])
                p['total_price'] = total_price
            # Filtrar comandas que no están pagadas
            pedidos_activos = [p for p in all_pedidos if p['status'] != 'PAGADO']
            
        # 3. Obtener alertas de cocina
        alertas_resp = requests.get(f"{API_URL}/alertas?unread_only=true", headers=headers)
        if alertas_resp.status_code == 200:
            alertas = alertas_resp.json()
            
    except requests.exceptions.RequestException as e:
        print("Error de conexión a la API:", e)
        
    return render_template('dashboard.html', active_page='dashboard', kpis=kpis, pedidos=pedidos_activos, alertas=alertas)

# --- RUTA PERSONAL (CRUD) ---
@app.route('/personal')
@login_required
def personal():
    headers = {"Authorization": f"Bearer {session['token']}"}
    users = []
    try:
        response = requests.get(f"{API_URL}/colaboradores", headers=headers)
        if response.status_code == 200:
            users = response.json()
        elif response.status_code == 401:
            session.clear()
            return redirect(url_for('login'))
    except requests.exceptions.RequestException as e:
        print("Error de conexión a la API:", e)
        
    return render_template('personal.html', active_page='personal', users=users)

@app.route('/personal/crear', methods=['POST'])
@login_required
def crear_colaborador():
    headers = {"Authorization": f"Bearer {session['token']}"}
    name = request.form.get('name')
    email = request.form.get('email')
    password = request.form.get('password')
    password_confirmation = request.form.get('password_confirmation')
    role = request.form.get('role')
    shift = request.form.get('shift')
    photo = request.form.get('photo') or None

    if not password or password != password_confirmation:
        flash("La confirmación de la contraseña no coincide.", 'error')
        return redirect(url_for('personal'))

    try:
        payload = {
            "name": name,
            "email": email,
            "password": password,
            "role": role,
            "shift": shift,
            "photo": photo,
            "status": "activo"
        }
        resp = requests.post(f"{API_URL}/colaboradores", json=payload, headers=headers)
        if resp.status_code == 201:
            flash(f" Colaborador '{name}' creado exitosamente.", 'success')
        else:
            flash(f"Error al crear colaborador: {resp.json().get('detail', 'Error desconocido')}", 'error')
    except requests.exceptions.RequestException as e:
        flash("Error de conexión con el servidor.", 'error')
        
    return redirect(url_for('personal'))

@app.route('/personal/editar/<int:id>', methods=['POST'])
@login_required
def editar_colaborador(id):
    headers = {"Authorization": f"Bearer {session['token']}"}
    name = request.form.get('name')
    email = request.form.get('email')
    password = request.form.get('password')
    password_confirmation = request.form.get('password_confirmation')
    role = request.form.get('role')
    shift = request.form.get('shift')
    photo = request.form.get('photo') or None

    payload = {
        key: value
        for key, value in {
            "name": name,
            "email": email,
            "role": role,
            "shift": shift,
            "photo": photo,
        }.items()
        if value is not None
    }
    if password:
        if password != password_confirmation:
            flash("La confirmación de la contraseña no coincide.", 'error')
            return redirect(url_for('personal'))
        payload["password"] = password
        payload["password_confirmation"] = password_confirmation
    elif password_confirmation:
        flash("Escribe la nueva contraseña antes de confirmarla.", 'error')
        return redirect(url_for('personal'))

    try:
        resp = requests.put(f"{API_URL}/colaboradores/{id}", json=payload, headers=headers)
        if resp.status_code == 200:
            flash("Colaborador actualizado exitosamente.", 'success')
        else:
            flash(f"Error al actualizar colaborador: {resp.json().get('detail', 'Error desconocido')}", 'error')
    except requests.exceptions.RequestException as e:
        flash("Error de conexión con el servidor.", 'error')
        
    return redirect(url_for('personal'))

@app.route('/personal/eliminar/<int:id>', methods=['POST', 'GET'])
@login_required
def eliminar_colaborador(id):
    headers = {"Authorization": f"Bearer {session['token']}"}
    try:
        resp = requests.delete(f"{API_URL}/colaboradores/{id}", headers=headers)
        if resp.status_code == 200:
            flash(" Colaborador eliminado exitosamente.", 'success')
        else:
            try:
                detail = resp.json().get('detail', 'No se pudo eliminar el colaborador.')
            except ValueError:
                detail = 'No se pudo eliminar el colaborador.'
            flash(detail, 'error')
    except requests.exceptions.RequestException as e:
        flash("Error de conexión con el servidor.", 'error')
        
    return redirect(url_for('personal'))

# --- RUTA INVENTARIO (CRUD) ---
@app.route('/inventario')
@login_required
def inventario():
    headers = {"Authorization": f"Bearer {session['token']}"}
    products = []
    categories = []
    try:
        prod_resp = requests.get(f"{API_URL}/productos", headers=headers)
        if prod_resp.status_code == 200:
            products = prod_resp.json()
            for p in products:
                if 'price' in p:
                    p['price'] = float(p['price'] or 0.0)
            
        # Cargar categorías para selectores
        cat_resp = requests.get(f"{API_URL}/categorias", headers=headers)
        if cat_resp.status_code == 200:
            categories = cat_resp.json()
    except requests.exceptions.RequestException as e:
        print("Error de conexión a la API:", e)
        
    return render_template('inventario.html', active_page='inventario', products=products, categories=categories)

@app.route('/inventario/crear', methods=['POST'])
@login_required
def crear_producto():
    headers = {"Authorization": f"Bearer {session['token']}"}
    name = request.form.get('name')
    price = float(request.form.get('price', 0))
    category_id = int(request.form.get('category_id', 0))
    status_id = int(request.form.get('status_id', 1))
    stock = int(request.form.get('stock', 50))
    photo = request.form.get('photo') or None
    
    try:
        payload = {
            "name": name,
            "price": price,
            "category_id": category_id,
            "status_id": status_id,
            "stock": stock,
            "photo": photo
        }
        resp = requests.post(f"{API_URL}/productos", json=payload, headers=headers)
        if resp.status_code == 201:
            flash(f" Producto '{name}' agregado al catálogo exitosamente.", 'success')
        else:
            flash(f"Error al crear producto: {resp.json().get('detail', 'Error desconocido')}", 'error')
    except requests.exceptions.RequestException as e:
        flash("Error de conexión con el servidor.", 'error')
        
    return redirect(url_for('inventario'))

@app.route('/inventario/editar/<int:id>', methods=['POST'])
@login_required
def editar_producto(id):
    headers = {"Authorization": f"Bearer {session['token']}"}
    name = request.form.get('name')
    price = request.form.get('price')
    category_id = request.form.get('category_id')
    status_id = request.form.get('status_id')
    stock = request.form.get('stock')
    photo = request.form.get('photo') or None

    payload = {}
    if name: payload["name"] = name
    if price: payload["price"] = float(price)
    if category_id: payload["category_id"] = int(category_id)
    if status_id: payload["status_id"] = int(status_id)
    if stock is not None: payload["stock"] = int(stock)
    if photo: payload["photo"] = photo

    try:
        resp = requests.put(f"{API_URL}/productos/{id}", json=payload, headers=headers)
        if resp.status_code == 200:
            flash(f" Producto '{name}' actualizado exitosamente.", 'success')
        else:
            flash(f"Error al actualizar producto: {resp.json().get('detail', 'Error desconocido')}", 'error')
    except requests.exceptions.RequestException as e:
        flash("Error de conexión con el servidor.", 'error')

    return redirect(url_for('inventario'))

@app.route('/categorias/crear', methods=['POST'])
@login_required
def crear_categoria():
    headers = {"Authorization": f"Bearer {session['token']}"}
    name = request.form.get('name', '').strip()
    if not name:
        flash("El nombre de la categoría no puede estar vacío.", 'error')
        return redirect(url_for('inventario'))
    try:
        resp = requests.post(f"{API_URL}/categorias", json={"name": name}, headers=headers)
        if resp.status_code in (200, 201):
            flash(f" Categoría '{name}' creada exitosamente.", 'success')
        else:
            flash(f"Error al crear categoría: {resp.json().get('detail', 'Error desconocido')}", 'error')
    except requests.exceptions.RequestException as e:
        flash("Error de conexión con el servidor.", 'error')
    return redirect(url_for('inventario'))

@app.route('/categorias/eliminar/<int:id>', methods=['GET', 'POST'])
@login_required
def eliminar_categoria(id):
    headers = {"Authorization": f"Bearer {session['token']}"}
    try:
        resp = requests.delete(f"{API_URL}/categorias/{id}", headers=headers)
        if resp.status_code in (200, 204):
            flash(" Categoría eliminada exitosamente.", 'success')
        else:
            flash("No se pudo eliminar la categoría.", 'error')
    except requests.exceptions.RequestException as e:
        flash("Error de conexión con el servidor.", 'error')
    return redirect(url_for('inventario'))

# --- RUTA MESAS (CRUD) ---
@app.route('/mesas')
@login_required
def mesas():
    headers = {"Authorization": f"Bearer {session['token']}"}
    mesas = []
    try:
        response = requests.get(f"{API_URL}/mesas", headers=headers)
        if response.status_code == 200:
            mesas = response.json()
    except requests.exceptions.RequestException as e:
        print("Error de conexión a la API:", e)
        
    return render_template('mesas.html', active_page='mesas', mesas=mesas)

@app.route('/mesas/crear', methods=['POST'])
@login_required
def crear_mesa():
    headers = {"Authorization": f"Bearer {session['token']}"}
    number = int(request.form.get('number', 0))
    status = request.form.get('status', 'available')
    
    try:
        payload = {"number": number, "status": status}
        resp = requests.post(f"{API_URL}/mesas", json=payload, headers=headers)
        if resp.status_code == 201:
            flash(f" Mesa {number} agregada exitosamente.", 'success')
        else:
            flash(f"Error al agregar mesa: {resp.json().get('detail', 'Error desconocido')}", 'error')
    except requests.exceptions.RequestException as e:
        flash("Error de conexión con el servidor.", 'error')
        
    return redirect(url_for('mesas'))

@app.route('/mesas/eliminar/<int:id>', methods=['POST', 'GET'])
@login_required
def eliminar_mesa(id):
    headers = {"Authorization": f"Bearer {session['token']}"}
    try:
        resp = requests.delete(f"{API_URL}/mesas/{id}", headers=headers)
        if resp.status_code == 200:
            flash(" Mesa eliminada exitosamente.", 'success')
        else:
            flash("Error al eliminar la mesa.", 'error')
    except requests.exceptions.RequestException as e:
        flash("Error de conexión con el servidor.", 'error')
        
    return redirect(url_for('mesas'))

@app.route('/inventario/eliminar/<int:id>', methods=['POST', 'GET'])
@login_required
def eliminar_producto(id):
    headers = {"Authorization": f"Bearer {session['token']}"}
    try:
        resp = requests.delete(f"{API_URL}/productos/{id}", headers=headers)
        if resp.status_code == 200:
            flash(" Producto eliminado del catálogo exitosamente.", 'success')
        else:
            flash("Error al eliminar el producto.", 'error')
    except requests.exceptions.RequestException as e:
        flash("Error de conexión con el servidor.", 'error')
        
    return redirect(url_for('inventario'))

# --- RUTA ESTADÍSTICAS ---
@app.route('/estadisticas')
@login_required
def estadisticas():
    token = session.get('token')
    headers = {"Authorization": f"Bearer {token}"}
    
    kpis = {}
    historial = []
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    try:
        params = {}
        if start_date: params['start_date'] = start_date
        if end_date: params['end_date'] = end_date
        
        kpis_resp = requests.get(f"{API_URL}/estadisticas/kpis", headers=headers, params=params)
        if kpis_resp.status_code == 200:
            kpis = kpis_resp.json()
            
        hist_resp = requests.get(f"{API_URL}/estadisticas/historial", headers=headers, params=params)
        if hist_resp.status_code == 200:
            historial = hist_resp.json().get("historial", [])
    except Exception as e:
        flash(f"Error al cargar estadísticas: {str(e)}", "error")

    import datetime
    meses_es = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]
    today = datetime.date.today()
    mes_actual = f"{meses_es[today.month - 1]} {today.year}"
    periodo_actual = f"01 de {meses_es[today.month - 1]} al {today.day:02d} de {meses_es[today.month - 1]} {today.year}"

    return render_template(
        'estadisticas.html',
        active_page='estadisticas',
        kpis=kpis,
        historial=historial,
        mes_actual=mes_actual,
        periodo_actual=periodo_actual,
        start_date=start_date,
        end_date=end_date
    )

@app.route('/api/estadisticas-data')
@login_required
def estadisticas_data():
    token = session.get('token')
    headers = {"Authorization": f"Bearer {token}"}
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    params = {}
    if start_date: params['start_date'] = start_date
    if end_date: params['end_date'] = end_date
    
    kpis = {}
    historial = []
    
    try:
        kpis_resp = requests.get(f"{API_URL}/estadisticas/kpis", headers=headers, params=params)
        if kpis_resp.status_code == 200:
            kpis = kpis_resp.json()
            
        hist_resp = requests.get(f"{API_URL}/estadisticas/historial", headers=headers, params=params)
        if hist_resp.status_code == 200:
            historial = hist_resp.json().get("historial", [])
    except Exception as e:
        print(f"Error: {e}")
        
    return jsonify({"kpis": kpis, "historial": historial})

@app.route('/api/graficas-data')
@login_required
def graficas_data():
    token = session.get('token')
    headers = {"Authorization": f"Bearer {token}"}
    
    periodo = request.args.get('periodo', 'ESTEMES')
    params = {'periodo': periodo}
    
    financiero = {}
    productos = []
    effective_period = periodo
    used_fallback = False
    
    try:
        fin_resp = requests.get(f"{API_URL}/estadisticas/reporte-financiero", headers=headers, params=params)
        if fin_resp.status_code == 200:
            financiero = fin_resp.json()
            
        prod_resp = requests.get(f"{API_URL}/estadisticas/reporte-productos", headers=headers, params=params)
        if prod_resp.status_code == 200:
            productos = prod_resp.json()

        # Si el mes acaba de iniciar y aún no hay ventas, mostrar el último
        # periodo útil en lugar de dejar las gráficas vacías.
        if periodo == 'ESTEMES' and not productos and float(financiero.get('ventas_brutas', 0) or 0) == 0:
            fallback_params = {'periodo': 'ULTIMOSTRINTA'}
            fallback_fin = requests.get(f"{API_URL}/estadisticas/reporte-financiero", headers=headers, params=fallback_params, timeout=API_TIMEOUT)
            fallback_prod = requests.get(f"{API_URL}/estadisticas/reporte-productos", headers=headers, params=fallback_params, timeout=API_TIMEOUT)
            if fallback_fin.status_code == 200 and fallback_prod.status_code == 200 and fallback_prod.json():
                financiero = fallback_fin.json()
                productos = fallback_prod.json()
                effective_period = 'ULTIMOSTRINTA'
                used_fallback = True
    except Exception as e:
        print(f"Error fetching graficas data: {e}")
        
    return jsonify({
        "financiero": financiero,
        "productos": productos,
        "meta": {
            "requested_period": periodo,
            "effective_period": effective_period,
            "effective_label": "Últimos 30 días" if effective_period == "ULTIMOSTRINTA" else "Este mes",
            "used_fallback": used_fallback
        }
    })

@app.route('/api/reportes/<path:resource>')
@login_required
def api_report(resource):
    allowed = (
        re.fullmatch(r"(historial|kpis|graficas|productos)/(pdf|excel)", resource)
        or re.fullmatch(r"pedidos/\d+/(detalles|ticket/pdf)", resource)
    )
    if not allowed:
        abort(404)

    headers = {"Authorization": f"Bearer {session['token']}"}
    try:
        upstream = requests.get(
            f"{API_URL}/estadisticas/{resource}",
            headers=headers,
            params=dict(request.args.items()),
            timeout=(4, 60),
        )
    except requests.exceptions.RequestException:
        return jsonify({"detail": "No se pudo conectar con la API"}), 503

    if upstream.status_code == 401:
        session.clear()

    response_headers = {}
    disposition = upstream.headers.get("Content-Disposition")
    if disposition:
        response_headers["Content-Disposition"] = disposition

    return Response(
        upstream.content,
        status=upstream.status_code,
        content_type=upstream.headers.get("Content-Type", "application/octet-stream"),
        headers=response_headers,
    )

if __name__ == '__main__':
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(debug=debug, host='0.0.0.0', port=5000)
