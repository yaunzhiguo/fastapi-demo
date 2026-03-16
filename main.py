from fastapi import FastAPI, HTTPException, Depends
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from sqlalchemy import DateTime, String, Float, func, select, update, delete
from datetime import datetime
from typing import List, Optional
from contextlib import asynccontextmanager

# ============ 数据库配置 ============
ASYNC_DATABASE_URL = "mysql+aiomysql://root:626815@localhost:3306/fastapi_test?charset=utf8"

async_engine = create_async_engine(
    ASYNC_DATABASE_URL,
    echo=True,
    pool_size=10,
    max_overflow=20
)

# 异步会话工厂
AsyncSessionLocal = sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    expire_on_commit=False
)

# ============ 基础模型类 ============
class Base(DeclarativeBase):
    create_time: Mapped[datetime] = mapped_column(
        DateTime, 
        insert_default=func.now(), 
        default=func.now, 
        comment="创建时间"
    )
    update_time: Mapped[datetime] = mapped_column(
        DateTime, 
        insert_default=func.now(), 
        default=func.now, 
        onupdate=func.now(),  
        comment="更新时间"  
    )

# ============ 书籍模型 ============
class Book(Base):
    __tablename__ = "book"

    id: Mapped[int] = mapped_column(primary_key=True, comment="书籍id")
    bookname: Mapped[str] = mapped_column(String(255), comment="书名")
    author: Mapped[str] = mapped_column(String(255), comment="作者")
    price: Mapped[float] = mapped_column(Float, comment="价格")
    publisher: Mapped[str] = mapped_column(String(255), comment="出版社")

# ============ 表创建函数 ============
async def create_tables():
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

# ============ Lifespan 事件处理器 ============
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    应用生命周期管理
    - 启动时：创建数据库表
    - 关闭时：释放数据库连接
    """
    # === 启动时执行 ===
    print("🚀 应用启动中...")
    await create_tables()
    print("✅ 数据库表创建成功")
    yield  # 这里应用开始接收请求
    # === 关闭时执行 ===
    print("🛑 应用关闭中...")
    await async_engine.dispose()
    print("🔌 数据库连接已关闭")

# ============ 创建 FastAPI 应用 ============
app = FastAPI(
    title="图书管理 API",
    description="FastAPI + SQLAlchemy 异步数据库示例",
    version="1.0.0",
    lifespan=lifespan  # 使用新的 lifespan 参数
)

# ============ 依赖注入：获取数据库会话 ============
async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()

# ============ 路由 ============

@app.get("/")
async def root():
    return {"message": "Hello World"}

# 1. 获取所有书籍
@app.get("/books", response_model=List[dict])
async def get_books(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Book))
    books = result.scalars().all()
    return [
        {
            "id": book.id,
            "bookname": book.bookname,
            "author": book.author,
            "price": book.price,
            "publisher": book.publisher,
            "create_time": book.create_time.isoformat() if book.create_time else None,
            "update_time": book.update_time.isoformat() if book.update_time else None
        }
        for book in books
    ]

# 2. 获取单本书籍
@app.get("/books/{book_id}", response_model=dict)
async def get_book(book_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Book).where(Book.id == book_id))
    book = result.scalar_one_or_none()
    
    if not book:
        raise HTTPException(status_code=404, detail="书籍不存在")
    
    return {
        "id": book.id,
        "bookname": book.bookname,
        "author": book.author,
        "price": book.price,
        "publisher": book.publisher,
        "create_time": book.create_time.isoformat() if book.create_time else None,
        "update_time": book.update_time.isoformat() if book.update_time else None
    }

# 3. 创建书籍
@app.post("/books", response_model=dict)
async def create_book(
    bookname: str,
    author: str,
    price: float,
    publisher: str,
    db: AsyncSession = Depends(get_db)
):
    new_book = Book(
        bookname=bookname,
        author=author,
        price=price,
        publisher=publisher
    )
    db.add(new_book)
    await db.commit()
    await db.refresh(new_book)
    
    return {
        "id": new_book.id,
        "bookname": new_book.bookname,
        "author": new_book.author,
        "price": new_book.price,
        "publisher": new_book.publisher,
        "create_time": new_book.create_time.isoformat() if new_book.create_time else None,
        "update_time": new_book.update_time.isoformat() if new_book.update_time else None
    }

# 4. 更新书籍
@app.put("/books/{book_id}", response_model=dict)
async def update_book(
    book_id: int,
    bookname: Optional[str] = None,
    author: Optional[str] = None,
    price: Optional[float] = None,
    publisher: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(select(Book).where(Book.id == book_id))
    book = result.scalar_one_or_none()
    
    if not book:
        raise HTTPException(status_code=404, detail="书籍不存在")
    
    if bookname is not None:
        book.bookname = bookname
    if author is not None:
        book.author = author
    if price is not None:
        book.price = price
    if publisher is not None:
        book.publisher = publisher
    
    await db.commit()
    await db.refresh(book)
    
    return {
        "id": book.id,
        "bookname": book.bookname,
        "author": book.author,
        "price": book.price,
        "publisher": book.publisher,
        "create_time": book.create_time.isoformat() if book.create_time else None,
        "update_time": book.update_time.isoformat() if book.update_time else None
    }

# 5. 删除书籍
@app.delete("/books/{book_id}")
async def delete_book(book_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Book).where(Book.id == book_id))
    book = result.scalar_one_or_none()
    
    if not book:
        raise HTTPException(status_code=404, detail="书籍不存在")
    
    await db.delete(book)
    await db.commit()
    
    return {"message": "书籍删除成功", "deleted_id": book_id}

# 6. 搜索书籍
@app.get("/books/search", response_model=List[dict])
async def search_books(keyword: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Book).where(
            (Book.bookname.contains(keyword)) | 
            (Book.author.contains(keyword))
        )
    )
    books = result.scalars().all()
    
    return [
        {
            "id": book.id,
            "bookname": book.bookname,
            "author": book.author,
            "price": book.price,
            "publisher": book.publisher
        }
        for book in books
    ]