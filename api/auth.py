"""
用户认证模块
实现 JWT Token 鉴权和密码哈希（使用 SHA256）
"""
import hashlib
import secrets
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from jose import JWTError, jwt
from fastapi import HTTPException, status, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from core.config import settings
from database.mysql_client import get_mysql_client
from database.models import User


# HTTP Bearer 认证
security = HTTPBearer()


def _hash_password(password: str, salt: str) -> str:
    """使用 SHA256 哈希密码"""
    # 组合密码和盐
    salted = f"{password}{salt}"
    # SHA256 哈希
    hash_obj = hashlib.sha256(salted.encode())
    return hash_obj.hexdigest()


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """验证密码"""
    # 哈希格式: salt$hash
    if '$' not in hashed_password:
        return False
    salt, stored_hash = hashed_password.split('$', 1)
    computed_hash = _hash_password(plain_password, salt)
    return secrets.compare_digest(computed_hash, stored_hash)


def get_password_hash(password: str) -> str:
    """获取密码哈希（salt$hash 格式）"""
    # 生成随机盐
    salt = secrets.token_hex(16)
    # 计算哈希
    hash_value = _hash_password(password, salt)
    # 返回 salt$hash 格式
    return f"{salt}${hash_value}"


def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """创建 JWT Token"""
    to_encode = data.copy()

    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(hours=settings.jwt_expire_hours)

    to_encode.update({"exp": expire})

    encoded_jwt = jwt.encode(
        to_encode,
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm
    )

    return encoded_jwt


def decode_token(token: str) -> Optional[Dict[str, Any]]:
    """解码 JWT Token"""
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm]
        )
        return payload
    except JWTError:
        return None


async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> User:
    """
    获取当前用户（依赖注入用）
    """
    token = credentials.credentials
    payload = decode_token(token)

    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的认证凭证",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("sub")
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的认证凭证",
            headers={"WWW-Authenticate": "Bearer"},
        )

    client = get_mysql_client()
    session = client.get_session()
    try:
        user = session.query(User).filter(User.id == int(user_id)).first()
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="用户不存在",
                headers={"WWW-Authenticate": "Bearer"},
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="用户已被禁用",
            )
        return user
    finally:
        session.close()


async def get_current_active_user(current_user: User = Depends(get_current_user)) -> User:
    """获取当前活跃用户"""
    if not current_user.is_active:
        raise HTTPException(status_code=400, detail="用户已被禁用")
    return current_user


class AuthService:
    """认证服务"""

    @staticmethod
    def register(username: str, email: str, password: str, nickname: str = None) -> Dict[str, Any]:
        """用户注册"""
        client = get_mysql_client()
        session = client.get_session()

        try:
            # 检查用户名
            existing = session.query(User).filter(User.username == username).first()
            if existing:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="用户名已存在"
                )

            # 检查邮箱
            existing_email = session.query(User).filter(User.email == email).first()
            if existing_email:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="邮箱已被注册"
                )

            # 创建用户
            from database.models import UserRole
            user = User(
                username=username,
                email=email,
                password_hash=get_password_hash(password),
                nickname=nickname or username,
                role=UserRole.STUDENT,
                is_active=True
            )

            session.add(user)
            session.commit()
            session.refresh(user)

            # 生成 Token
            access_token = create_access_token(data={"sub": str(user.id)})

            return {
                "user": {
                    "id": user.id,
                    "username": user.username,
                    "email": user.email,
                    "nickname": user.nickname,
                    "role": user.role.value
                },
                "access_token": access_token,
                "token_type": "bearer"
            }

        except HTTPException:
            raise
        except Exception as e:
            session.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"注册失败: {str(e)}"
            )
        finally:
            session.close()

    @staticmethod
    def login(username_or_email: str, password: str) -> Dict[str, Any]:
        """用户登录"""
        client = get_mysql_client()
        session = client.get_session()

        try:
            user = session.query(User).filter(
                (User.username == username_or_email) | (User.email == username_or_email)
            ).first()

            if not user:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="用户名或密码错误",
                    headers={"WWW-Authenticate": "Bearer"},
                )

            if not verify_password(password, user.password_hash):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="用户名或密码错误",
                    headers={"WWW-Authenticate": "Bearer"},
                )

            if not user.is_active:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="用户已被禁用"
                )

            # 更新登录时间
            user.last_login_at = datetime.utcnow()
            session.commit()

            # 生成 Token
            access_token = create_access_token(data={"sub": str(user.id)})

            return {
                "user": {
                    "id": user.id,
                    "username": user.username,
                    "email": user.email,
                    "nickname": user.nickname,
                    "role": user.role.value
                },
                "access_token": access_token,
                "token_type": "bearer"
            }

        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"登录失败: {str(e)}"
            )
        finally:
            session.close()

    @staticmethod
    def get_user_profile(user_id: int) -> Dict[str, Any]:
        """获取用户资料"""
        client = get_mysql_client()
        session = client.get_session()

        try:
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="用户不存在"
                )

            return {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "nickname": user.nickname,
                "avatar_url": user.avatar_url,
                "role": user.role.value,
                "is_active": user.is_active,
                "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
                "created_at": user.created_at.isoformat() if user.created_at else None
            }
        finally:
            session.close()
