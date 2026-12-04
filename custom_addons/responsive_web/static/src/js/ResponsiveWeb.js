/** @odoo-module **/
import { Component, proxy, signal, useListener, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useAutofocus, useService } from "@web/core/utils/hooks";
import { fuzzyLookup } from "@web/core/utils/search";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { computeAppsAndMenuItems } from "@web/webclient/menus/menu_helpers";
import SearchResult from "./SearchResult";

/**
 * WebResponsive Component
 *
 * This component adds responsive search functionality within the Odoo web client.
 * It listens for key events and initiates a search when alphanumeric keys are pressed.
 * The search queries available applications and menu items and displays the matching results in a modal.
 */
export class WebResponsive extends Component {
    static template = "responsive_web.WebResponsiveTmp";
    static components = { SearchResult };
    props = useProps(standardActionServiceProps);
    root = signal.ref();
    searchInput = signal.ref();

    /**
     * Initializes the component, sets up the state, services, and registers event listeners.
     */
    setup() {
        this.action = useService("action");
        this.menuService = useService("menu");
        this.state = proxy({
            results: [],
            showModal: false,
            menus: this.menuService.getApps(),
            should_replace_nav: true,
            query: "",
            selectedIndex: 0,
        });
        const { apps, menuItems } = computeAppsAndMenuItems(
            this.menuService.getMenuAsTree("root")
        );
        this._apps = apps;
        this._searchableMenus = menuItems;
        useAutofocus({ ref: this.searchInput, mobile: true });
        useListener(window, "keydown", this.onKeyDown.bind(this));
    }

    /**
     * Handles keydown events to trigger the search modal.
     *
     * @param {KeyboardEvent} event - The keydown event triggered by the user.
     */
    onKeyDown(event) {
        const isSearchInput = event.target?.classList?.contains("responsive_search_input");
        // Block Enter everywhere else
        if (event.key === "Enter" && !isSearchInput) {
            return;
        }
        const tag = event.target?.tagName;
        const isTyping =
            tag === "INPUT" || tag === "TEXTAREA" || Boolean(event.target?.isContentEditable);
        // OPEN MODAL (only when closed)
        if (
            !this.state.showModal &&
            !isTyping &&
            !event.ctrlKey &&
            !event.metaKey &&
            !event.altKey &&
            /^[a-zA-Z0-9]$/.test(event.key)
        ) {
            this.state.query = `${this.state.query}${event.key}`;
            this._searchMenus();
            this.state.showModal = true;
            return;
        }
        if (!this.state.showModal) {
            return;
        }
        if (event.key === "Escape") {
            event.preventDefault();
            this.closeModal();
            return;
        }
        if (!this.state.results.length) {
            return;
        }
        if (event.key === "ArrowDown") {
            event.preventDefault();
            this.state.selectedIndex =
                (this.state.selectedIndex + 1) % this.state.results.length;
        }
        if (event.key === "ArrowUp") {
            event.preventDefault();
            this.state.selectedIndex =
                (this.state.selectedIndex - 1 + this.state.results.length) %
                this.state.results.length;
        }
        if (event.key === "Enter") {
            event.preventDefault();
            const selected = this.state.results[this.state.selectedIndex];
            if (selected) {
                this.onMenuClick(selected, { type: "click" });
            }
        }
    }

    /**
     * Closes the search modal, clears the search results and query.
     */
    closeModal() {
        this.state.showModal = false;
        this.state.results = [];
        this.state.query = "";
    }

    /**
     * Performs a search through the available apps and menu items using fuzzy matching.
     * Updates the search results in the component state.
     */
    _searchMenus() {
        const query = this.state.query;
        if (query === "") {
            this.state.results = [];
            this.state.selectedIndex = -1;
            return;
        }
        const results = [];
        // Search through apps
        fuzzyLookup(query, this._apps, (menu) => menu.label).forEach((menu) => {
            const webIcon =
                typeof menu.webIcon === "object" && menu.webIcon !== null
                    ? `${menu.webIcon.icon || ""},${menu.webIcon.color || ""},${menu.webIcon.backgroundColor || ""}`
                    : menu.webIcon;
            results.push({
                category: "apps",
                name: menu.label,
                actionID: menu.actionID,
                id: menu.id,
                webIconData: menu.webIconData,
                webIcon,
            });
        });
        // Search through menu items
        fuzzyLookup(query, this._searchableMenus, (menu) =>
            (menu.parents + " / " + menu.label).split("/").reverse().join("/")
        ).forEach((menu) => {
            results.push({
                category: "menu_items",
                name: menu.parents + " / " + menu.label,
                actionID: menu.actionID,
                id: menu.id,
            });
        });
        this.state.results = results.map((item, index) => ({
            ...item,
            _idx: index,
        }));
        this.state.selectedIndex = results.length ? 0 : -1;
    }

    /**
     * Handles the input event to update the search query and trigger a new search.
     *
     * @param {Event} event - The input event from the search field.
     */
    onInput(event) {
        this.state.query = event.target.value;
        this._searchMenus();
    }

    /**
     * Handles click event to open the action for selected menu.
     *
     * @param {Object} menu - The menu selected by the user.
     * @param {Event} ev - The click event triggered by the user.
     */
    async onMenuClick(menu, ev) {
        if (!ev || ev.type !== "click") {
            return;
        }
        if (menu.id) {
            await this.menuService.selectMenu(menu.id);
        } else if (menu.actionID) {
            await this.action.doAction(menu.actionID);
        }
    }
}

registry.category("actions").add("web_responsive", WebResponsive);

