"""Create superuser script"""
import asyncio
import sys
from app.core.database import AsyncSessionLocal
from app.services.user_service import UserService
from app.domain.schemas.user import UserCreate


async def create_superuser():
    """Create a superuser interactively"""
    print("Create Superuser")
    print("-" * 50)
    
    email = input("Email: ").strip()
    if not email:
        print("Email is required")
        sys.exit(1)
    
    password = input("Password: ").strip()
    if not password:
        print("Password is required")
        sys.exit(1)
    
    confirm_password = input("Confirm Password: ").strip()
    if password != confirm_password:
        print("Passwords do not match")
        sys.exit(1)
    
    first_name = input("First Name (optional): ").strip() or None
    last_name = input("Last Name (optional): ").strip() or None
    
    async with AsyncSessionLocal() as db:
        user_service = UserService(db)
        
        try:
            # Create user
            user_data = UserCreate(
                email=email,
                password=password,
                first_name=first_name,
                last_name=last_name,
            )
            user = await user_service.create_user(user_data)
            
            # Update to superuser
            from app.infrastructure.repositories.user_repository import UserRepository
            repo = UserRepository(db)
            await repo.update(user.id, {
                'is_staff': True,
                'is_superuser': True,
                'is_active': True
            })
            await db.commit()
            
            print(f"\nSuperuser created successfully!")
            print(f"Email: {email}")
            print(f"ID: {user.id}")
            
        except Exception as e:
            print(f"\nError creating superuser: {e}")
            sys.exit(1)


if __name__ == "__main__":
    asyncio.run(create_superuser())
