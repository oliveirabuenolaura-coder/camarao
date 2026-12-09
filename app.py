import os
from flask import Flask, render_template, request, redirect, url_for, flash
from werkzeug.utils import secure_filename
from database import criar_banco, get_db_connection
import psycopg2.extras

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'loja_roupas_secret')

UPLOAD_FOLDER = 'static/uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
criar_banco()

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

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

@app.route('/add_carrinho/<int:id>')
def add_carrinho(id):
    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
    cursor.execute('SELECT * FROM carrinho WHERE produto_id = %s', (id,))
    existe = cursor.fetchone()
    if existe:
        cursor.execute('UPDATE carrinho SET quantidade = quantidade + 1 WHERE produto_id = %s', (id,))
    else:
        cursor.execute('INSERT INTO carrinho (produto_id, quantidade) VALUES (%s, 1)', (id,))
    conn.commit()
    cursor.close()
    conn.close()
    flash('Produto adicionado ao carrinho! 🛒')
    return redirect(url_for('index'))

@app.route('/carrinho')
def carrinho():
    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
    cursor.execute('''
        SELECT c.id, c.quantidade, p.nome, p.preco, p.imagem, p.id as produto_id
        FROM carrinho c JOIN produtos p ON p.id = c.produto_id
    ''')
    itens = cursor.fetchall()
    total = sum(item['preco'] * item['quantidade'] for item in itens)
    cursor.close()
    conn.close()
    return render_template('carrinho.html', itens=itens, total=total)

@app.route('/remover/<int:id>')
def remover(id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM carrinho WHERE id = %s', (id,))
    conn.commit()
    cursor.close()
    conn.close()
    return redirect(url_for('carrinho'))

@app.route('/finalizar', methods=['POST'])
def finalizar():
    cliente = request.form.get('cliente', 'Cliente Anônimo')
    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
    cursor.execute('SELECT c.quantidade, p.preco FROM carrinho c JOIN produtos p ON p.id = c.produto_id')
    itens = cursor.fetchall()
    total = sum(i['preco'] * i['quantidade'] for i in itens)
    
    cursor.execute('INSERT INTO pedidos (cliente, total) VALUES (%s, %s)', (cliente, total))
    cursor.execute('DELETE FROM carrinho')
    conn.commit()
    cursor.close()
    conn.close()
    flash(f'Pedido de {cliente} finalizado! Total: R$ {total:.2f}')
    return redirect(url_for('index'))

# ==========================================
# PAINEL ADMINISTRATIVO 
# ==========================================
@app.route('/admin-secreto')
def admin_secreto():
    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
    
    cursor.execute('SELECT * FROM produtos')
    produtos = cursor.fetchall()
    
    cursor.execute('SELECT * FROM pedidos ORDER BY data DESC')
    pedidos = cursor.fetchall()
    
    editar_id = request.args.get('editar')
    editando = None
    if editar_id:
        cursor.execute('SELECT * FROM produtos WHERE id = %s', (editar_id,))
        editando = cursor.fetchone()
        
    cursor.close()
    conn.close()
    return render_template('admin.html', produtos=produtos, pedidos=pedidos, editando=editando)

@app.route('/admin/adicionar', methods=['POST'])
def admin_adicionar():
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
    flash('Produto adicionado com sucesso! ✅')
    return redirect(url_for('admin_secreto'))

@app.route('/admin/editar/<int:id>', methods=['POST'])
def admin_editar(id):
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
    flash('Produto atualizado com sucesso! ✏️')
    return redirect(url_for('admin_secreto'))

@app.route('/admin/deletar/<int:id>')
def admin_deletar(id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM produtos WHERE id = %s', (id,))
    conn.commit()
    cursor.close()
    conn.close()
    flash('Produto removido! 🗑️')
    return redirect(url_for('admin_secreto'))

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port, debug=False)