import os
import psycopg2
import psycopg2.extras
from werkzeug.security import generate_password_hash

DATABASE_URL = os.environ.get('DATABASE_URL')

def get_db_connection():
    if not DATABASE_URL:
        return psycopg2.connect(dbname="loja", user="postgres", password="senha", host="localhost")
    url = DATABASE_URL.replace("postgres://", "postgresql://", 1)
    return psycopg2.connect(url, sslmode='require')

def criar_banco():
    conn = get_db_connection()
    cursor = conn.cursor()

    # Tabela de Produtos
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS produtos (
            id SERIAL PRIMARY KEY,
            nome TEXT NOT NULL,
            descricao TEXT,
            preco REAL NOT NULL,
            tamanho TEXT,
            cor TEXT,
            estoque INTEGER DEFAULT 0,
            imagem TEXT
        )
    ''')

    # Tabela de Usuários
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS usuarios (
            id SERIAL PRIMARY KEY,
            nome TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            senha_hash TEXT NOT NULL,
            cpf TEXT
        )
    ''')

    # Tabela de Carrinho
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS carrinho (
            id SERIAL PRIMARY KEY,
            usuario_id INTEGER NOT NULL,
            produto_id INTEGER NOT NULL,
            quantidade INTEGER DEFAULT 1,
            FOREIGN KEY (usuario_id) REFERENCES usuarios(id),
            FOREIGN KEY (produto_id) REFERENCES produtos(id)
        )
    ''')

    # Tabela de Pedidos (com status e forma de pagamento)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS pedidos (
            id SERIAL PRIMARY KEY,
            usuario_id INTEGER,
            cliente TEXT,
            cpf TEXT, 
            total REAL,
            status_pagamento TEXT DEFAULT 'Pendente',
            forma_pagamento TEXT,
            data TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # --- MÁGICA PARA MIGRAR TABELAS ANTIGAS ---
    try:
        cursor.execute("ALTER TABLE pedidos ADD COLUMN status_pagamento TEXT DEFAULT 'Pendente'")
        cursor.execute("ALTER TABLE pedidos ADD COLUMN forma_pagamento TEXT")
        cursor.execute("ALTER TABLE pedidos ADD COLUMN cpf TEXT")
        cursor.execute("ALTER TABLE pedidos ADD COLUMN usuario_id INTEGER")
        cursor.execute("ALTER TABLE carrinho ADD COLUMN usuario_id INTEGER")
    except psycopg2.errors.DuplicateColumn:
        conn.rollback() # Se a coluna já existir, ignora o erro

    # Cria um usuário Admin padrão
    cursor.execute("SELECT * FROM usuarios WHERE email = 'admin@loja.com'")
    if not cursor.fetchone():
        senha_criptografada = generate_password_hash('admin123')
        cursor.execute("INSERT INTO usuarios (nome, email, senha_hash) VALUES (%s, %s, %s)",
                       ('Administrador', 'admin@loja.com', senha_criptografada))

    # Popula com produtos iniciais
    cursor.execute('SELECT COUNT(*) FROM produtos')
    if cursor.fetchone()[0] == 0:
        produtos_iniciais = [
            ('Camiseta Básica Branca', 'Camiseta 100% algodão', 49.90, 'M', 'Branco', 20, 'https://images.unsplash.com/photo-1521572163474-6864f9cf17ab?w=500'),
            ('Calça Jeans Skinny', 'Calça jeans azul escuro', 149.90, '38', 'Azul', 15, 'https://images.unsplash.com/photo-1541099649105-f69ad21f3246?w=500'),
            ('Vestido Floral', 'Vestido estampado verão', 129.90, 'P', 'Floral', 10, 'https://images.unsplash.com/photo-1572804013309-59a88b7e92f1?w=500'),
            ('Jaqueta de Couro', 'Jaqueta preta estilosa', 299.90, 'G', 'Preto', 5, 'https://images.unsplash.com/photo-1551028719-00167b16eac5?w=500'),
            ('Tênis Casual', 'Tênis confortável para o dia a dia', 199.90, '40', 'Cinza', 12, 'https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=500'),
            ('Boné Aba Reta', 'Boné estilo urbano', 59.90, 'Único', 'Preto', 30, 'https://images.unsplash.com/photo-1588850561407-ed78c282e89b?w=500'),
        ]
        for p in produtos_iniciais:
            cursor.execute('''
                INSERT INTO produtos (nome, descricao, preco, tamanho, cor, estoque, imagem)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            ''', p)

    conn.commit()
    cursor.close()
    conn.close()

if __name__ == '__main__':
    criar_banco()