"""B-070 (1.8.4): "Ask for analog on <model>" opens the report as a request, never as an error.

1.8.3 sent it with "Last error: ..." in the note and trigger `error` (default message "error exit: ..."), because the
Analog panel's anaReport() emitted report_open with its words in `error`. Now they go in `request`: the note says
"Request: ...", the kind chip is Idea, and the report is built with trigger `user`. The red status line and the bar's
Report a problem keep `error` (tests/test_gui_u161_s2.py).
"""
from test_gui_ui_rules import SCREENS, SHELL, scripts


def _ana_report():
    return scripts(SHELL).split('function anaReport(key, vars){', 1)[1].split('\n  }', 1)[0]


def _on_open():
    return scripts(SCREENS / 'report.html').split("ggl.on('report_open'", 1)[1].split('\n  });', 1)[0]


def test_ask_for_analog_emits_a_request_not_an_error():
    body = _ana_report()
    assert "ggl.emit('report_open', {screen: anaEn('analog.title'), request: lines.join('\\n')})" in body
    assert 'error:' not in body
    assert "ask_analog: () => anaReport('analog.report.ask'" in scripts(SHELL)


def test_the_report_screen_takes_a_request_as_a_request():
    on = _on_open()
    assert "(ctx.request && !ctx.error ? ' Request: ' + ctx.request : '')" in on
    assert "kind = 'Idea';" in on and 'b.checked = b.value === kind' in on
    # the trigger follows ctx.error only: a request builds a user report
    assert "build($('rp-build'), ctx.error ? 'error' : 'user')" in on
    assert "' Last error: ' + ctx.error" in on
