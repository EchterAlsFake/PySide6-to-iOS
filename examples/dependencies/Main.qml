import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    width: 390
    height: 640
    visible: true
    title: "Native checks"
    property int taps: 0
    ColumnLayout {
        anchors.centerIn: parent
        spacing: 20
        Label { text: resultMessage; font.pixelSize: 20; Layout.maximumWidth: 300; wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter }
        Button {
            Layout.alignment: Qt.AlignHCenter
            Layout.minimumWidth: 140
            Layout.minimumHeight: 44
            text: taps === 0 ? qsTr("Tap me")
                 : taps === 1 ? qsTr("Tapped once")
                 : qsTr("Tapped %1 times").arg(taps)
            onClicked: taps += 1
        }
    }
}
