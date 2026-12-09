import os
import psycopg2
import psycopg2.extras
from urllib.parse import urlparse

# O Render vai fornecer essa variável de ambiente quando você configurar
DATABASE_URL = os.environ.get('DATABASE_URL')

def get_db_connection():
    if not DATABASE_URL:
        # Fallback local (para testes no PC, caso você tenha um Postgres local)
        return psycopg2.connect(dbname="loja", user="postgres", password="senha", host="localhost")
    
    # O Render usa 'postgres://' mas a biblioteca psycopg2 exige 'postgresql://'
    url = DATABASE_URL.replace("postgres://", "postgresql://", 1)
    return psycopg2.connect(url, sslmode='require')

def criar_banco():
    conn = get_db_connection()
    cursor = conn.cursor()

    # Tabela de produtos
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

    # Tabela de carrinho
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS carrinho (
            id SERIAL PRIMARY KEY,
            produto_id INTEGER NOT NULL,
            quantidade INTEGER DEFAULT 1,
            FOREIGN KEY (produto_id) REFERENCES produtos(id)
        )
    ''')

    # Tabela de pedidos
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS pedidos (
            id SERIAL PRIMARY KEY,
            cliente TEXT,
            total REAL,
            data TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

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