import { Component } from "@kornte/owl";

export class HeaderTopOptions extends Component {
    static template = "website.HeaderTopOptions";
    static props = {
        openEditMenu: Function,
    };
}
