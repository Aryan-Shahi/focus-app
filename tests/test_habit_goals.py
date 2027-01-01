def add(client, name):
    return client.post("/api/habits", json={"name": name}).json()["id"]


def goal(client, habit, target, year=2027, month=1):
    return client.put(f"/api/habits/{habit}/goals/{year}/{month}", json={"target": target}).status_code


def view(client, year=2027, month=1, today="2027-01-10"):
    return client.get(f"/api/habits/month/{year}/{month}", params={"today": today}).json()


def tick(client, habit, day):
    assert client.put(f"/api/habits/{habit}/logs/{day}", json={"done": True}).status_code == 200


def test_monthly_goals_and_totals(alice):
    read, run = add(alice, "Read"), add(alice, "Run")
    for d in ("2027-01-01", "2027-01-02", "2027-01-03"):
        tick(alice, read, d)
    tick(alice, run, "2027-01-03")
    assert goal(alice, read, 2) == 200 and goal(alice, read, 20, month=2) == 200
    m = view(alice)
    r = m["habits"][0]
    assert (r["goal"], r["actual"], r["remaining"], r["percent"], r["longest_streak"]) == (2, 3, 0, 100.0, 3)
    assert m["habits"][1]["goal"] is None
    assert (m["totals"]["target"], m["totals"]["actual"], m["totals"]["progress_percent"]) == (2, 4, 100.0)
    assert view(alice, month=2)["habits"][0]["goal"] == 20
    assert goal(alice, read, None) == 200 and view(alice)["habits"][0]["goal"] is None


def test_month_lengths_and_limits(alice):
    h = add(alice, "x")
    assert view(alice, 2028, 2)["days"] == 29 and view(alice, 2027, 2)["days"] == 28
    assert goal(alice, h, 29, month=2) == 422 and goal(alice, h, 0) == 422
    assert view(alice)["totals"]["progress_percent"] is None


def test_streaks_cover_all_history(alice):
    h = add(alice, "old")
    for d in ("2025-01-01", "2025-01-02"):
        tick(alice, h, d)
    s = alice.get("/api/habits/overview", params={"end": "2027-01-10"}).json()["stats"]
    assert (s["longest_streak"], s["total_completions"], s["active_days"]) == (2, 2, 2)


def test_goals_are_private_and_removed_with_habit(alice, bob):
    h = add(alice, "mine")
    goal(alice, h, 5)
    assert goal(bob, h, 9) == 404 and view(bob)["habits"] == []
    assert view(alice)["habits"][0]["goal"] == 5
    assert alice.delete(f"/api/habits/{h}").status_code == 204


def test_twelve_month_history(alice, bob):
    h = add(alice, "x")
    goal(alice, h, 4, 2026, 12)
    for d in ("2026-12-30", "2026-12-31", "2027-01-01"):
        tick(alice, h, d)
    data = alice.get("/api/habits/history/2027/1").json()
    assert len(data) == 12 and data[0]["month"] == "2026-02"
    assert data[-2] == {"month": "2026-12", "completions": 2, "target": 4, "progress_percent": 50.0}
    assert (data[-1]["completions"], data[-1]["progress_percent"]) == (1, None)
    assert sum(m["completions"] for m in bob.get("/api/habits/history/2027/1").json()) == 0


def names(client, **kw):
    return [h["name"] for h in view(client, **kw)["habits"]]


def test_order_category_and_archive(alice, bob):
    a, b = add(alice, "a"), add(alice, "b")
    assert alice.post(f"/api/habits/{b}/reorder", json={"direction": "up"}).status_code == 200
    assert alice.patch(f"/api/habits/{a}/settings", json={"category": "Morning"}).status_code == 200
    assert names(alice) == ["b", "a"] and view(alice)["habits"][1]["category"] == "Morning"
    tick(alice, a, "2026-12-05")
    goal(alice, a, 5)
    alice.patch(f"/api/habits/{a}/settings", json={"archived": True})
    assert names(alice) == ["b"]
    assert names(alice, year=2026, month=12) == ["b", "a"]
    assert alice.get("/api/habits/history/2027/1", params={"today": "2027-01-10"}).json()[-1]["target"] == 0
    o = alice.get("/api/habits/overview", params={"end": "2027-01-10"}).json()
    assert [h["name"] for h in o["archived"]] == ["a"] and len(o["logs"]) == 1
    assert bob.patch(f"/api/habits/{a}/settings", json={"archived": False}).status_code == 404
    alice.patch(f"/api/habits/{a}/settings", json={"archived": False})
    assert names(alice) == ["b", "a"] and view(alice)["habits"][1]["goal"] == 5
    assert alice.delete(f"/api/habits/{a}").status_code == 204
