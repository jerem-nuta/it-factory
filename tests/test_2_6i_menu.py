"""2.6i: the menu of categories moved under the mouse (Jerem, 22 December 2026, 18:27: "issue with the menu", with a video).

A family of categories opened when the mouse passed over it. Its list was longer or shorter, the page slid, another family came under the mouse
and opened in turn, without end. checks/2.6i/hover.py counts it in a real browser; here, what keeps it from coming back.
"""

import re

import front


def test_a_family_opens_on_a_click_only():
    menu = front.src("core/tags").split("export class CatMenu", 1)[1].split("export const tagStyle", 1)[0]
    assert "onClick={() => this.show({ main: m })}" in menu and not re.search(r"onMouse(Enter|Over|Move)|onPointer", menu)


def test_the_menu_keeps_its_height_while_it_is_open():
    menu = front.src("core/tags").split("export class CatMenu", 1)[1].split("export const tagStyle", 1)[0]
    assert "tall: Math.max(st.tall, h)" in menu and "minHeight: s.tall || undefined" in menu
