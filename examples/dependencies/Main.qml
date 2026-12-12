import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    width: 390
    height: 640
    visible: true
    title: "Hello PySide6 on iOS"
    property int taps: 0
    ColumnLayout {
        anchors.centerIn: parent
        spacing: 20
        Label { text: resultMessage; font.pixelSize: 20; Layout.maximumWidth: 300; wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter }
        Button {
            text: "Tapped " + taps + " times"
            onClicked: taps += 1
        }
    }
}
