import requests
import json
import time
import re
import csv
from datetime import datetime
import urllib3
import os

urllib3.disable_warnings()

BASE_URL = "http://ecard.njust.edu.cn"

TOKEN_FILE = "electric_token.txt"
DATA_FILE = "electric_rooms.json"
DATA_DIR = "电量监控数据"
CONFIG_FILE = "monitor_config.json"
ROOM_DATA_FILE = "room_data.json"

HEADERS_TEMPLATE = {
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6",
    "Authorization": "Basic Y2hhcmdlOmNoYXJnZV9zZWNyZXQ=",
    "Content-Type": "application/x-www-form-urlencoded",
    "Origin": "http://ecard.njust.edu.cn",
    "Referer": "http://ecard.njust.edu.cn/charge-app/?name=pays&appsourse=ydfwpt&id=181&paymentUrl=http%3A%2F%2Fecard.njust.edu.cn%2Fplat&token=",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36 Edg/146.0.0.0",
    "synjones-auth": "bearer "
}

FEEITEM_ID = "181"

def get_headers(token):
    headers = HEADERS_TEMPLATE.copy()
    headers["Referer"] = headers["Referer"] + token
    headers["synjones-auth"] = "bearer " + token
    return headers

def save_token(token):
    with open(TOKEN_FILE, "w", encoding="utf-8") as f:
        f.write(token)

def load_token():
    if os.path.exists(TOKEN_FILE):
        with open(TOKEN_FILE, "r", encoding="utf-8") as f:
            return f.read().strip()
    return None

def get_data(result):
    if not result:
        return []
    data = result.get("map", {}).get("data", [])
    if data is None:
        data = result.get("data", [])
    return data if data else []

def manual_login():
    print("\n" + "="*60)
    print("🔐 获取登录 Token")
    print("="*60)
    url = input("请粘贴完整 URL: ").strip()
    if not url:
        return None
    match = re.search(r'token=([^&#]+)', url)
    if match:
        token = match.group(1)
        save_token(token)
        return token
    print("❌ URL 中未找到 token")
    return None

def get_token():
    token = load_token()
    if token:
        use_saved = input("✅ 已找到保存的 Token，是否使用? (Y/n): ").strip().lower()
        if use_saved != 'n':
            return token
    return manual_login()

def get_third_data(level, campus=None, building=None, floor=None, room=None, parentId=None, token=None, is_iec=False):
    if not token:
        token = load_token()
    if not token:
        print("❌ 未登录")
        return None

    data = {
        "feeitemid": FEEITEM_ID,
        "type": "IEC" if is_iec else "select",
        "level": str(level)
    }
    if campus:
        data["campus"] = campus
    if building:
        data["building"] = building
    if floor:
        data["floor"] = floor
    if room:
        data["room"] = room
    if parentId:
        data["parentId"] = parentId

    headers = get_headers(token)

    for attempt in range(3):
        try:
            response = requests.post(
                f"{BASE_URL}/charge/feeitem/getThirdData",
                headers=headers,
                data=data,
                verify=False,
                timeout=15
            )
            return response.json()
        except Exception as e:
            if attempt < 2:
                time.sleep(2)
                continue
            print(f"❌ 请求失败: {e}")
            return None

def get_buildings():
    result = get_third_data(1)
    if not result:
        return []
    return get_data(result)

def get_floors(campus, building):
    result = get_third_data(2, campus=campus, building=building)
    if not result:
        return []
    return get_data(result)

def get_rooms(campus, building, floor):
    result = get_third_data(3, campus=campus, building=building, floor=floor)
    if not result:
        return []
    return get_data(result)

def get_balance(campus, building, floor, room):
    result = get_third_data(4, campus=campus, building=building, floor=floor, room=room, is_iec=True)
    return result

def get_all_rooms_in_building(campus, building_value, building_name):
    print(f"\n🔍 正在获取 {building_name} 的所有宿舍...")
    all_rooms = []
    floor_map = {}
    
    floors = get_floors(campus, building_value)
    if not floors:
        print("❌ 无法获取楼层列表")
        return [], {}
    
    print(f"   找到 {len(floors)} 层")
    
    for floor in floors:
        floor_name = floor.get("name")
        floor_value = floor.get("value")
        
        floor_num = floor.get("name", "").replace("第", "").replace("层", "")
        
        rooms = get_rooms(campus, building_value, floor_value)
        
        floor_map[floor_num] = {
            "floor_name": floor_name,
            "floor_value": floor_value,
            "rooms": {}
        }
        
        for room in rooms:
            room_name = room.get("name", "")
            room_value = room.get("value", "")
            room_id = room_value.split("&")[0] if "&" in room_value else room_value
            
            room_num = room_name
            floor_map[floor_num]["rooms"][room_num] = {
                "room_id": room_id,
                "room_name": room_name
            }
            
            all_rooms.append({
                "floor": floor_name,
                "floor_num": floor_num,
                "room": room_name,
                "room_id": room_id,
                "floor_value": floor_value
            })
        
        print(f"   {floor_name}: {len(rooms)} 间宿舍")
    
    return all_rooms, floor_map

def get_building_range(campus, building_value):
    floor_map = {}
    floors = get_floors(campus, building_value)
    if not floors:
        return {}
    
    for floor in floors:
        floor_name = floor.get("name")
        floor_value = floor.get("value")
        floor_num = floor.get("name", "").replace("第", "").replace("层", "")
        
        rooms = get_rooms(campus, building_value, floor_value)
        
        floor_map[floor_num] = {
            "floor_name": floor_name,
            "floor_value": floor_value,
            "room_nums": []
        }
        
        for room in rooms:
            room_name = room.get("name", "")
            room_value = room.get("value", "")
            room_id = room_value.split("&")[0] if "&" in room_value else room_value
            
            floor_map[floor_num]["room_nums"].append({
                "room_num": room_name,
                "room_id": room_id
            })
    
    return floor_map

def parse_floor_input(floor_input):
    floor_nums = []
    for part in floor_input.split(","):
        part = part.strip()
        if "-" in part:
            start, end = part.split("-")
            start_num = int(start.strip())
            end_num = int(end.strip())
            floor_nums.extend([str(i) for i in range(start_num, end_num + 1)])
        else:
            floor_nums.append(part)
    return floor_nums

def parse_room_input(room_input):
    room_nums = []
    for part in room_input.split(","):
        part = part.strip()
        if "-" in part:
            start, end = part.split("-")
            start_num = int(start.strip())
            end_num = int(end.strip())
            room_nums.extend([str(i) for i in range(start_num, end_num + 1)])
        else:
            room_nums.append(part)
    return room_nums

def validate_and_build_rooms(floor_nums, room_nums, floor_map):
    valid_rooms = []
    invalid_floors = []
    invalid_rooms = []
    
    for floor_num in floor_nums:
        if floor_num not in floor_map:
            invalid_floors.append(floor_num)
            continue
        
        floor_info = floor_map[floor_num]
        floor_name = floor_info["floor_name"]
        floor_value = floor_info["floor_value"]
        
        if not room_nums:
            for room_info in floor_info["room_nums"]:
                valid_rooms.append({
                    "floor": floor_name,
                    "floor_num": floor_num,
                    "room": room_info["room_num"],
                    "room_id": room_info["room_id"],
                    "floor_value": floor_value
                })
        else:
            for room_num in room_nums:
                found = False
                for room_info in floor_info["room_nums"]:
                    if room_info["room_num"] == room_num:
                        valid_rooms.append({
                            "floor": floor_name,
                            "floor_num": floor_num,
                            "room": room_info["room_num"],
                            "room_id": room_info["room_id"],
                            "floor_value": floor_value
                        })
                        found = True
                        break
                if not found:
                    invalid_rooms.append(f"{floor_num}层{room_num}室")
    
    return valid_rooms, invalid_floors, invalid_rooms

def save_config(config):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)
    print(f"✅ 配置已保存到: {CONFIG_FILE}")

def load_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return None

def save_room_data(all_buildings_data):
    with open(ROOM_DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(all_buildings_data, f, ensure_ascii=False, indent=2)
    print(f"✅ 宿舍数据已保存到: {ROOM_DATA_FILE}")

def load_room_data():
    if os.path.exists(ROOM_DATA_FILE):
        with open(ROOM_DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return None

def fetch_all_buildings_data(token):
    headers = get_headers(token)
    campus = "0"
    
    buildings = get_buildings()
    if not buildings:
        print("❌ 无法获取楼栋列表")
        return {}
    
    all_buildings_data = {}
    total_buildings = len(buildings)
    
    print(f"\n🔄 正在预加载所有楼栋数据 ({total_buildings} 个楼栋)...")
    
    for i, building in enumerate(buildings, 1):
        building_name = building.get("name")
        building_value = building.get("value", "")
        
        print(f"   [{i}/{total_buildings}] 正在处理: {building_name}")
        
        all_rooms, floor_map = get_all_rooms_in_building(campus, building_value, building_name)
        
        all_buildings_data[building_name] = {
            "building_value": building_value,
            "campus": campus,
            "floor_map": floor_map,
            "all_rooms": all_rooms,
            "room_count": len(all_rooms)
        }
        
        time.sleep(0.3)
    
    total_rooms = sum(data["room_count"] for data in all_buildings_data.values())
    print(f"\n✅ 完成! 共获取 {total_buildings} 个楼栋, {total_rooms} 间宿舍")
    
    return all_buildings_data

def refresh_room_data():
    token = get_token()
    if not token:
        return
    
    print("\n" + "="*60)
    print("🔄 宿舍数据预加载")
    print("="*60)
    
    existing_data = load_room_data()
    if existing_data:
        total_rooms = sum(data["room_count"] for data in existing_data.values())
        print(f"📁 已存在本地数据: {len(existing_data)} 个楼栋, {total_rooms} 间宿舍")
        refresh = input("是否刷新数据? (Y/n): ").strip().lower()
        if refresh == 'n':
            print("取消刷新")
            return
    
    all_buildings_data = fetch_all_buildings_data(token)
    if all_buildings_data:
        save_room_data(all_buildings_data)

def parse_balance(result):
    if not result or result.get("code") != 200:
        return None
    map_data = result.get("map", {})
    data = map_data.get("data", {})
    show_data = map_data.get("showData", {})
    info = show_data.get("信息", "")
    match = re.search(r'(\d+\.?\d*)', info)
    surplus = match.group(1) if match else "0"
    time_match = re.search(r'(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})', info)
    checktime = time_match.group(1) if time_match else ""
    return {
        "housename": data.get("roomName", ""),
        "building_name": data.get("buildingName", ""),
        "floor_name": data.get("floorName", ""),
        "surplus": surplus,
        "checktime": checktime
    }

def select_from_list(items, prompt):
    if not items:
        return None
    while True:
        try:
            choice = input(prompt)
            if choice.lower() == 'q':
                return None
            idx = int(choice) - 1
            if 0 <= idx < len(items):
                return items[idx]
            print(f"❌ 请输入 1-{len(items)} 之间的数字")
        except ValueError:
            print("❌ 请输入有效的数字")

def interactive_select():
    print("\n" + "="*60)
    print("🔐 电费查询系统")
    print("="*60)

    buildings = get_buildings()
    if not buildings:
        print("❌ 无法获取楼栋列表")
        return None

    print(f"\n🏢 可用楼栋 (共 {len(buildings)} 个):")
    for i, item in enumerate(buildings, 1):
        print(f"  [{i}] {item.get('name')}")

    building = select_from_list(buildings, "\n请选择楼栋: ")
    if not building:
        return None

    building_value = building.get("value", "")
    campus = "0"

    print(f"\n🏠 获取楼层中...")
    floors = get_floors(campus, building_value)
    if not floors:
        print("❌ 无法获取楼层列表，请检查API")
        return None

    print(f"\n楼层:")
    for i, item in enumerate(floors, 1):
        print(f"  [{i}] {item.get('name')}")

    floor = select_from_list(floors, "\n请选择楼层: ")
    if not floor:
        return None

    floor_value = floor.get("value", "")

    print(f"\n🚪 获取宿舍中...")
    rooms = get_rooms(campus, building_value, floor_value)
    if not rooms:
        print("❌ 无法获取宿舍列表")
        return None

    print(f"\n宿舍:")
    for i, item in enumerate(rooms[:30], 1):
        print(f"  [{i}] {item.get('name')}")

    room = select_from_list(rooms, "\n请选择宿舍: ")
    if not room:
        return None

    room_value = room.get("value", "")
    room_id = room_value.split("&")[0] if "&" in room_value else room_value
    campus = "0"
    building_value = building.get("value", "")
    floor_value = floor.get("value", "")
    floor_id = floor_value.split("&")[0] if "&" in floor_value else floor_value

    return {
        "building": building,
        "floor": floor,
        "room": room,
        "campus": campus,
        "building_value": building_value,
        "floor_id": floor_id,
        "room_id": room_id
    }

def monitor_electricity(selection):
    room_id = selection["room_id"]
    room_name = selection["room"].get("name")
    building_name = selection["building"].get("name")

    campus = selection["campus"]
    building_value = selection["building_value"]
    floor_id = selection["floor_id"]

    print(f"\n✅ 已选择: {building_name} - {room_name}")
    print(f"💡 开始监控电费，按 Ctrl+C 停止\n")

    while True:
        try:
            print(f"\n{'='*50}")
            print(f"⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"{'='*50}")

            result = get_balance(campus, building_value, floor_id, room_id)
            balance = parse_balance(result)

            if balance:
                print(f"\n📊 电费信息:")
                print(f"   宿舍: {balance.get('housename', 'N/A')}")
                print(f"   楼栋: {balance.get('building_name', 'N/A')}")
                print(f"   楼层: {balance.get('floor_name', 'N/A')}")
                print(f"   电表余额: {balance.get('surplus', 'N/A')} 度")
                print(f"   抄表时间: {balance.get('checktime', 'N/A')}")

                surplus = balance.get('surplus', '0')
                try:
                    if float(surplus) < 10:
                        print(f"\n⚠️  WARNING: 电费余额仅剩 {surplus} 度，请尽快充值！")
                except:
                    pass
            else:
                print(f"❌ 查询失败，请检查Token是否有效")

            print(f"\n💤 10分钟后自动重新查询...")
            time.sleep(600)

        except KeyboardInterrupt:
            print("\n\n👋 监控已停止")
            break

def get_interval():
    while True:
        try:
            interval = input("\n请输入监控间隔（分钟）: ").strip()
            if not interval:
                continue
            minutes = int(interval)
            if minutes > 0:
                return minutes
            print("❌ 请输入正整数")
        except ValueError:
            print("❌ 请输入有效的数字")

def ensure_data_dir():
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)

def save_to_csv(building_name, room_data_list):
    ensure_data_dir()
    
    now = datetime.now()
    filename = f"{now.strftime('%Y%m%d%H%M')}_{building_name}_电量监控表.csv"
    filepath = os.path.join(DATA_DIR, filename)
    
    with open(filepath, 'w', newline='', encoding='utf-8-sig') as f:
        writer = csv.writer(f)
        writer.writerow(['时间', '宿舍', '楼层', '电表余额(度)', '抄表时间'])
        
        for data in room_data_list:
            writer.writerow([
                data.get('query_time', ''),
                data.get('room', ''),
                data.get('floor', ''),
                data.get('surplus', '0'),
                data.get('checktime', '')
            ])
    
    print(f"✅ 数据已保存到: {filepath}")

def batch_monitor():
    token = get_token()
    if not token:
        return
    
    buildings = get_buildings()
    if not buildings:
        print("❌ 无法获取楼栋列表")
        return
    
    print(f"\n🏢 可用楼栋 (共 {len(buildings)} 个):")
    for i, item in enumerate(buildings, 1):
        print(f"  [{i}] {item.get('name')}")
    
    building = select_from_list(buildings, "\n请选择要批量监控的楼栋: ")
    if not building:
        return
    
    building_name = building.get("name")
    building_value = building.get("value", "")
    campus = "0"
    
    all_rooms = get_all_rooms_in_building(campus, building_value, building_name)
    if not all_rooms:
        print("❌ 无法获取宿舍列表")
        return
    
    print(f"\n✅ 共获取 {len(all_rooms)} 间宿舍")
    
    interval_minutes = get_interval()
    interval_seconds = interval_minutes * 60
    
    print(f"\n💡 开始批量监控: {building_name}")
    print(f"   宿舍数量: {len(all_rooms)}")
    print(f"   监控间隔: {interval_minutes} 分钟")
    print(f"   按 Ctrl+C 停止\n")
    
    while True:
        try:
            query_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            print(f"\n{'='*60}")
            print(f"⏰ {query_time} - {building_name}")
            print(f"{'='*60}")
            
            room_data_list = []
            low_balance_rooms = []
            
            for i, room_info in enumerate(all_rooms, 1):
                room = room_info["room"]
                floor = room_info["floor"]
                room_id = room_info["room_id"]
                floor_value = room_info["floor_value"]
                
                result = get_balance(campus, building_value, floor_value, room_id)
                balance = parse_balance(result)
                
                if balance:
                    surplus = balance.get('surplus', '0')
                    checktime = balance.get('checktime', '')
                    
                    room_data_list.append({
                        'query_time': query_time,
                        'room': room,
                        'floor': floor,
                        'surplus': surplus,
                        'checktime': checktime
                    })
                    
                    print(f"   [{i}/{len(all_rooms)}] {floor} {room}: {surplus} 度")
                    
                    try:
                        if float(surplus) < 10:
                            low_balance_rooms.append(f"{floor} {room}: {surplus}度")
                    except:
                        pass
                else:
                    print(f"   [{i}/{len(all_rooms)}] {floor} {room}: 查询失败")
            
            save_to_csv(building_name, room_data_list)
            
            if low_balance_rooms:
                print(f"\n⚠️  电费不足10度的宿舍 ({len(low_balance_rooms)}间):")
                for r in low_balance_rooms[:10]:
                    print(f"   - {r}")
                if len(low_balance_rooms) > 10:
                    print(f"   ... 还有 {len(low_balance_rooms) - 10} 间")
            
            print(f"\n💤 {interval_minutes}分钟后重新查询...")
            time.sleep(interval_seconds)
            
        except KeyboardInterrupt:
            print("\n\n👋 批量监控已停止")
            break

def custom_monitor():
    token = get_token()
    if not token:
        return
    
    config = load_config()
    if config:
        use_config = input(f"✅ 已找到保存的配置，是否使用? (Y/n): ").strip().lower()
        if use_config != 'n':
            building_name = config.get("building_name", "")
            building_value = config.get("building_value", "")
            campus = config.get("campus", "0")
            selected_rooms = config.get("rooms", [])
            
            if building_name and selected_rooms:
                print(f"\n✅ 已加载配置: {building_name}, {len(selected_rooms)} 间宿舍")
                interval_minutes = get_interval()
                run_custom_monitor(building_name, building_value, campus, selected_rooms, interval_minutes)
                return
    
    room_data = load_room_data()
    use_local = False
    
    if room_data:
        print(f"\n📁 发现本地宿舍数据: {len(room_data)} 个楼栋")
        use_local_input = input("是否使用本地数据? (Y/n): ").strip().lower()
        use_local = use_local_input != 'n'
    
    if use_local and room_data:
        buildings = list(room_data.keys())
        print(f"\n🏢 可用楼栋 (共 {len(buildings)} 个):")
        for i, name in enumerate(buildings, 1):
            room_count = room_data[name].get("room_count", 0)
            print(f"  [{i}] {name} ({room_count}间)")
        
        building_idx = input("\n请选择楼栋: ").strip()
        if building_idx.lower() == 'q':
            return
        try:
            idx = int(building_idx) - 1
            if 0 <= idx < len(buildings):
                building_name = buildings[idx]
                building_info = room_data[building_name]
                building_value = building_info.get("building_value", "")
                campus = building_info.get("campus", "0")
                floor_map = building_info.get("floor_map", {})
            else:
                print("❌ 无效选择")
                return
        except ValueError:
            print("❌ 请输入有效数字")
            return
    else:
        buildings = get_buildings()
        if not buildings:
            print("❌ 无法获取楼栋列表")
            return
        
        print(f"\n🏢 可用楼栋 (共 {len(buildings)} 个):")
        for i, item in enumerate(buildings, 1):
            print(f"  [{i}] {item.get('name')}")
        
        building = select_from_list(buildings, "\n请选择楼栋: ")
        if not building:
            return
        
        building_name = building.get("name")
        building_value = building.get("value", "")
        campus = "0"
        
        print(f"\n📋 获取楼栋有效范围...")
        floor_map = get_building_range(campus, building_value)
        if not floor_map:
            print("❌ 无法获取楼层信息")
            return
    
    print(f"\n📊 有效楼层: {', '.join(sorted(floor_map.keys()))}")
    print(f"示例: 1,2,3 或 1-5")
    
    floor_input = input("\n请输入要监控的楼层号（逗号分割）: ").strip()
    if not floor_input:
        print("❌ 请输入楼层号")
        return
    
    room_input = input("请输入要监控的宿舍号（逗号分割，直接回车选择所有宿舍）: ").strip()
    
    floor_nums = parse_floor_input(floor_input)
    room_nums = parse_room_input(room_input) if room_input else []
    
    valid_rooms, invalid_floors, invalid_rooms = validate_and_build_rooms(floor_nums, room_nums, floor_map)
    
    if invalid_floors:
        print(f"⚠️  无效楼层号: {', '.join(invalid_floors)}")
    
    if invalid_rooms:
        print(f"⚠️  无效宿舍号: {', '.join(invalid_rooms)}")
    
    if not valid_rooms:
        print("❌ 没有有效的宿舍")
        return
    
    print(f"\n✅ 共选择 {len(valid_rooms)} 间宿舍:")
    for r in valid_rooms[:10]:
        print(f"   - {r['floor']} {r['room']}室")
    if len(valid_rooms) > 10:
        print(f"   ... 还有 {len(valid_rooms) - 10} 间")
    
    save_choice = input("\n是否保存配置供下次使用? (Y/n): ").strip().lower()
    if save_choice != 'n':
        config = {
            "building_name": building_name,
            "building_value": building_value,
            "campus": campus,
            "rooms": valid_rooms
        }
        save_config(config)
    
    interval_minutes = get_interval()
    run_custom_monitor(building_name, building_value, campus, valid_rooms, interval_minutes)

def run_custom_monitor(building_name, building_value, campus, selected_rooms, interval_minutes):
    interval_seconds = interval_minutes * 60
    
    print(f"\n💡 开始自定义监控: {building_name}")
    print(f"   宿舍数量: {len(selected_rooms)}")
    print(f"   监控间隔: {interval_minutes} 分钟")
    print(f"   按 Ctrl+C 停止\n")
    
    while True:
        try:
            query_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            print(f"\n{'='*60}")
            print(f"⏰ {query_time} - {building_name}")
            print(f"{'='*60}")
            
            room_data_list = []
            low_balance_rooms = []
            
            for i, room_info in enumerate(selected_rooms, 1):
                room = room_info["room"]
                floor = room_info["floor"]
                room_id = room_info["room_id"]
                floor_value = room_info["floor_value"]
                
                result = get_balance(campus, building_value, floor_value, room_id)
                balance = parse_balance(result)
                
                if balance:
                    surplus = balance.get('surplus', '0')
                    checktime = balance.get('checktime', '')
                    
                    room_data_list.append({
                        'query_time': query_time,
                        'room': room,
                        'floor': floor,
                        'surplus': surplus,
                        'checktime': checktime
                    })
                    
                    print(f"   [{i}/{len(selected_rooms)}] {floor} {room}: {surplus} 度")
                    
                    try:
                        if float(surplus) < 10:
                            low_balance_rooms.append(f"{floor} {room}: {surplus}度")
                    except:
                        pass
                else:
                    print(f"   [{i}/{len(selected_rooms)}] {floor} {room}: 查询失败")
            
            save_to_csv(building_name, room_data_list)
            
            if low_balance_rooms:
                print(f"\n⚠️  电费不足10度的宿舍 ({len(low_balance_rooms)}间):")
                for r in low_balance_rooms[:10]:
                    print(f"   - {r}")
                if len(low_balance_rooms) > 10:
                    print(f"   ... 还有 {len(low_balance_rooms) - 10} 间")
            
            print(f"\n💤 {interval_minutes}分钟后重新查询...")
            time.sleep(interval_seconds)
            
        except KeyboardInterrupt:
            print("\n\n👋 自定义监控已停止")
            break

def show_menu():
    print("\n" + "="*60)
    print("⚡ 南京理工大学 电费监控工具")
    print("="*60)
    print("""
请选择操作:

  [1] 单宿舍查询电费
  [2] 批量监控整个楼栋
  [3] 自定义选择宿舍监控
  [4] 预加载/刷新宿舍数据
  [5] 重新获取 Token
  [q] 退出
""")

def main():
    while True:
        show_menu()
        choice = input("请选择: ").strip().lower()

        if choice == "1":
            token = get_token()
            if token:
                selection = interactive_select()
                if selection:
                    monitor_electricity(selection)

        elif choice == "2":
            batch_monitor()

        elif choice == "3":
            custom_monitor()

        elif choice == "4":
            refresh_room_data()

        elif choice == "5":
            if os.path.exists(TOKEN_FILE):
                os.remove(TOKEN_FILE)
            print("✅ Token 已清除")

        elif choice == "q":
            print("\n👋 再见!")
            break

        else:
            print("❌ 无效选择")

if __name__ == "__main__":
    main()
