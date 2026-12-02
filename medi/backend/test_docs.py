import asyncio
from app.routers.doctors import search_doctors
from app.models.auth import User

async def main():
    user = User(id="test", email="test@test.com", role="patient")
    try:
        res = await search_doctors(specialty=None, location=None, rating=None, availability=None, limit=20, offset=0, current_user=user)
        print("Success:", res)
    except Exception as e:
        import traceback
        traceback.print_exc()

asyncio.run(main())
