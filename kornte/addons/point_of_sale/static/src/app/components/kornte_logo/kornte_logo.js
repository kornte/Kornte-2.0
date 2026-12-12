import { Component } from "@kornte/owl";

export class KornteLogo extends Component {
    static template = "point_of_sale.KornteLogo";
    static props = {
        class: { type: String, optional: true },
        style: { type: String, optional: true },
        monochrome: { type: Boolean, optional: true },
    };
    static defaultProps = {
        class: "",
        style: "",
        monochrome: false,
    };
}
