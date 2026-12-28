from son_of_anton.eufy import NewClip, parse

PUSH = {
    "deviceSn": "CAM1",
    "eventName": "MOTION_DETECTION",
    "payload": {
        "record_id": 2026122800039,
        "file_path": "/zx/hdd_data0/Camera00/202612/20261228122645/20261228122645.zxvideo",
        # The nested detail can describe an older recording; it must be ignored.
        "pic_content": [{"record_id": 2026122800038}],
    },
}


def test_parse_uses_the_push_record_id_and_file_day() -> None:
    assert parse(PUSH) == NewClip(record_id=2026122800039, device_sn="CAM1", day="20261228")


def test_parse_ignores_pushes_without_a_recording() -> None:
    assert parse({"deviceSn": "CAM1", "payload": {"event_type": 3101}}) is None
    assert parse({"deviceSn": "CAM1"}) is None
