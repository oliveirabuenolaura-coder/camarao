import os
from flask import Flask, render_template, request, redirect, url_for, flash
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from database import criar_banco, get_db_connection
import psycopg2.extras

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'loja_roupas_secret')

UPLOAD_FOLDER = 'static/uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
criar_banco()

# ==========================================
# CONFIGURAÇÃO DO FLASK-LOGIN
# ==========================================
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Você precisa estar logado para acessar essa página.'
login_manager.login_message_category = 'error'

class User(UserMixin):
    def __init__(self, id, nome, email):
        self.id = id
        self.nome = nome
        self.email = email

@login_manager.user_loader
def load_user(user_id):
    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
    cursor.execute('SELECT * FROM usuarios WHERE id = %s', (user_id,))
    user = cursor.fetchone()
    cursor.close()
    conn.close()
    if user:
        return User(user['id'], user['nome'], user['email'])
    return None

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# ==========================================
# ROTAS DA LOJA
# ==========================================
@app.route('/')
def index():
    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
    cursor.execute('SELECT * FROM produtos')
    produtos = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('index.html', produtos=produtos)

@app.route('/produto/<int:id>')
def produto(id):
    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
    cursor.execute('SELECT * FROM produtos WHERE id = %s', (id,))
    p = cursor.fetchone()
    cursor.close()
    conn.close()
    if not p:
        return "Produto não encontrado", 404
    return render_template('produto.html', produto=p)

# ==========================================
# ROTAS DO CARRINHO
# ==========================================
@app.route('/add_carrinho/<int:id>')
@login_required
def add_carrinho(id):
    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
    
    cursor.execute('SELECT * FROM carrinho WHERE usuario_id = %s AND produto_id = %s', (current_user.id, id))
    existe = cursor.fetchone()
    
    if existe:
        cursor.execute('UPDATE carrinho SET quantidade = quantidade + 1 WHERE usuario_id = %s AND produto_id = %s', (current_user.id, id))
    else:
        cursor.execute('INSERT INTO carrinho (usuario_id, produto_id, quantidade) VALUES (%s, %s, 1)', (current_user.id, id))
    conn.commit()
    cursor.close()
    conn.close()
    flash('Produto adicionado ao carrinho! 🛒', 'success')
    return redirect(url_for('index'))

@app.route('/carrinho')
@login_required
def carrinho():
    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
    cursor.execute('''
        SELECT c.id, c.quantidade, p.nome, p.preco, p.imagem, p.id as produto_id
        FROM carrinho c JOIN produtos p ON p.id = c.produto_id WHERE c.usuario_id = %s
    ''', (current_user.id,))
    itens = cursor.fetchall()
    total = sum(item['preco'] * item['quantidade'] for item in itens)
    cursor.close()
    conn.close()
    return render_template('carrinho.html', itens=itens, total=total)

@app.route('/remover/<int:id>')
@login_required
def remover(id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM carrinho WHERE id = %s AND usuario_id = %s', (id, current_user.id))
    conn.commit()
    cursor.close()
    conn.close()
    return redirect(url_for('carrinho'))

@app.route('/finalizar', methods=['POST'])
@login_required
def finalizar():
    cpf = request.form.get('cpf')
    forma_pagamento = request.form.get('forma_pagamento')
    
    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
    
    cursor.execute('SELECT c.quantidade, p.preco FROM carrinho c JOIN produtos p ON p.id = c.produto_id WHERE c.usuario_id = %s', (current_user.id,))
    itens = cursor.fetchall()
    total = sum(i['preco'] * i['quantidade'] for i in itens)
    
    cursor.execute('''
        INSERT INTO pedidos (usuario_id, cliente, cpf, total, forma_pagamento) 
        VALUES (%s, %s, %s, %s, %s)
    ''', (current_user.id, current_user.nome, cpf, total, forma_pagamento))
    
    cursor.execute('DELETE FROM carrinho WHERE usuario_id = %s', (current_user.id,))
    
    conn.commit()
    cursor.close()
    conn.close()
    flash(f'Pedido finalizado via {forma_pagamento}! Obrigado, {current_user.nome}.', 'success')
    return redirect(url_for('index'))

@app.route('/meus_pedidos')
@login_required
def meus_pedidos():
    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
    cursor.execute('SELECT * FROM pedidos WHERE usuario_id = %s ORDER BY data DESC', (current_user.id,))
    pedidos = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('meus_pedidos.html', pedidos=pedidos)

# ==========================================
# AUTENTICAÇÃO
# ==========================================
@app.route('/cadastro', methods=['GET', 'POST'])
def cadastro():
    if request.method == 'POST':
        nome = request.form['nome']
        email = request.form['email']
        senha = request.form['senha']
        
        conn = get_db_connection()
        cursor = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
        
        cursor.execute('SELECT * FROM usuarios WHERE email = %s', (email,))
        if cursor.fetchone():
            flash('Este e-mail já está cadastrado.', 'error')
            return redirect(url_for('cadastro'))
            
        senha_hash = generate_password_hash(senha)
        cursor.execute('INSERT INTO usuarios (nome, email, senha_hash) VALUES (%s, %s, %s)', (nome, email, senha_hash))
        conn.commit()
        cursor.close()
        conn.close()
        
        flash('Cadastro realizado com sucesso! Faça login.', 'success')
        return redirect(url_for('login'))
    return render_template('cadastro.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        senha = request.form['senha']
        
        conn = get_db_connection()
        cursor = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
        cursor.execute('SELECT * FROM usuarios WHERE email = %s', (email,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()

        if user and check_password_hash(user['senha_hash'], senha):
            user_obj = User(user['id'], user['nome'], user['email'])
            login_user(user_obj)
            flash('Login realizado com sucesso!', 'success')
            return redirect(url_for('index'))
        else:
            flash('E-mail ou senha incorretos.', 'error')
            
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Você saiu da sua conta.', 'success')
    return redirect(url_for('index'))

# ==========================================
# PAINEL ADMINISTRATIVO
# ==========================================
@app.route('/admin-secreto')
@login_required
def admin_secreto():
    if current_user.email != 'admin@loja.com':
        flash('Acesso negado. Área restrita.', 'error')
        return redirect(url_for('index'))

    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
    
    cursor.execute('SELECT * FROM produtos')
    produtos = cursor.fetchall()
    
    cursor.execute('SELECT * FROM pedidos ORDER BY data DESC')
    pedidos = cursor.fetchall()
    
    cursor.execute("SELECT id, nome, email, cpf FROM usuarios WHERE email != 'admin@loja.com' ORDER BY id DESC")
    usuarios = cursor.fetchall()
    
    # Consultas de Relatórios
    cursor.execute('''
        SELECT cliente, SUM(total) as total_gasto, COUNT(*) as qtd_compras
        FROM pedidos GROUP BY cliente ORDER BY total_gasto DESC LIMIT 5
    ''')
    top_clientes = cursor.fetchall()

    cursor.execute('''
        SELECT TO_CHAR(data, 'DD/MM/YYYY') as dia, SUM(total) as total_dia, COUNT(*) as qtd_dia
        FROM pedidos GROUP BY TO_CHAR(data, 'DD/MM/YYYY') ORDER BY dia DESC LIMIT 7
    ''')
    faturamento_diario = cursor.fetchall()
    
    editar_id = request.args.get('editar')
    editando = None
    if editar_id:
        cursor.execute('SELECT * FROM produtos WHERE id = %s', (editar_id,))
        editando = cursor.fetchone()
    
    total_vendas = sum(p['total'] for p in pedidos)
    qtd_pedidos = len(pedidos)
    qtd_produtos = len(produtos)
    qtd_clientes = len(usuarios)
        
    cursor.close()
    conn.close()
    
    return render_template('admin.html', 
                           produtos=produtos, pedidos=pedidos, usuarios=usuarios, 
                           editando=editando, total_vendas=total_vendas,
                           qtd_pedidos=qtd_pedidos, qtd_produtos=qtd_produtos, qtd_clientes=qtd_clientes,
                           top_clientes=top_clientes, faturamento_diario=faturamento_diario)

@app.route('/admin/adicionar', methods=['POST'])
@login_required
def admin_adicionar():
    if current_user.email != 'admin@loja.com': return redirect(url_for('index'))
    
    nome = request.form['nome']
    descricao = request.form['descricao']
    preco = request.form['preco']
    tamanho = request.form['tamanho']
    cor = request.form['cor']
    estoque = request.form['estoque']
    
    link_imagem = request.form.get('link_imagem', '').strip()
    imagem_nome = '👕' 
    
    if link_imagem:
        imagem_nome = link_imagem
    elif 'foto' in request.files:
        file = request.files['foto']
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            imagem_nome = f"uploads/{filename}"

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO produtos (nome, descricao, preco, tamanho, cor, estoque, imagem)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
    ''', (nome, descricao, preco, tamanho, cor, estoque, imagem_nome))
    conn.commit()
    cursor.close()
    conn.close()
    flash('Produto adicionado com sucesso! ✅', 'success')
    return redirect(url_for('admin_secreto'))

@app.route('/admin/editar/<int:id>', methods=['POST'])
@login_required
def admin_editar(id):
    if current_user.email != 'admin@loja.com': return redirect(url_for('index'))
    
    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
    cursor.execute('SELECT * FROM produtos WHERE id = %s', (id,))
    produto = cursor.fetchone()
    
    nome = request.form['nome']
    descricao = request.form['descricao']
    preco = request.form['preco']
    tamanho = request.form['tamanho']
    cor = request.form['cor']
    estoque = request.form['estoque']
    
    link_imagem = request.form.get('link_imagem', '').strip()
    imagem_nome = produto['imagem'] 
    
    if link_imagem:
        imagem_nome = link_imagem
    elif 'foto' in request.files:
        file = request.files['foto']
        if file and file.filename != '' and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            imagem_nome = f"uploads/{filename}"

    cursor.execute('''
        UPDATE produtos 
        SET nome=%s, descricao=%s, preco=%s, tamanho=%s, cor=%s, estoque=%s, imagem=%s
        WHERE id=%s
    ''', (nome, descricao, preco, tamanho, cor, estoque, imagem_nome, id))
    conn.commit()
    cursor.close()
    conn.close()
    flash('Produto atualizado com sucesso! ✏️', 'success')
    return redirect(url_for('admin_secreto'))

@app.route('/admin/deletar/<int:id>')
@login_required
def admin_deletar(id):
    if current_user.email != 'admin@loja.com': return redirect(url_for('index'))
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM produtos WHERE id = %s', (id,))
    conn.commit()
    cursor.close()
    conn.close()
    flash('Produto removido! 🗑️', 'success')
    return redirect(url_for('admin_secreto'))

@app.route('/admin/status_pagamento/<int:id>/<string:status>')
@login_required
def admin_status_pagamento(id, status):
    if current_user.email != 'admin@loja.com': 
        return redirect(url_for('index'))
    
    if status not in ['Pendente', 'Pago', 'Cancelado']:
        flash('Status inválido.', 'error')
        return redirect(url_for('admin_secreto'))
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('UPDATE pedidos SET status_pagamento = %s WHERE id = %s', (status, id))
    conn.commit()
    cursor.close()
    conn.close()
    flash(f'Status do pedido #{id} atualizado para {status}! 💳', 'success')
    return redirect(url_for('admin_secreto'))

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port, debug=False)