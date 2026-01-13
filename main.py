from typing import Optional
from urllib.parse import quote_plus
import webbrowser

from textual.app import App, ComposeResult
from textual.screen import ModalScreen
from textual.widgets import Header, Footer, Static, LoadingIndicator, Input, Label, Checkbox
from textual.containers import Container, Vertical, Horizontal
from textual.binding import Binding
from textual import work

import scraper


def get_ebay_sold_url(product_name: str) -> str:
    """Generate eBay sold listings search URL for a product."""
    encoded_name = quote_plus(product_name)
    return f"https://www.ebay.com/sch/i.html?_nkw={encoded_name}&_sacat=0&_from=R40&rt=nc&LH_Sold=1"


def get_sorted_deals(products: dict, min_price: float = 0) -> list:
    """Sort all products by discount percentage."""
    discounts = [
        {
            'name': name,
            'discount_pct': round((1 - info['sale_price'] / info['original_price']) * 100, 1),
            'original_price': info['original_price'],
            'sale_price': info['sale_price'],
            'savings': round(info['original_price'] - info['sale_price'], 2),
            'link': info['link'],
            'store': info.get('store', 'Unknown'),
            'ebay_url': get_ebay_sold_url(name),
        }
        for name, info in products.items()
        if info['original_price'] > 0 and info['sale_price'] >= min_price
    ]
    return sorted(discounts, key=lambda x: x['discount_pct'], reverse=True)


class ClickableLink(Static):
    """A clickable underlined text link."""
    
    def __init__(self, text: str, url: str, **kwargs) -> None:
        super().__init__(f"[underline]{text}[/underline]", **kwargs)
        self.url = url
    
    def on_click(self) -> None:
        webbrowser.open(self.url)


class DealCard(Static):
    """A card showing a single deal."""
    
    def __init__(self, deal: dict) -> None:
        self.deal = deal
        super().__init__()
    
    def compose(self) -> ComposeResult:
        d = self.deal
        yield Static(f"[bold]{d['name'][:60]}...[/bold]")
        yield Static(f"[red]${d['original_price']}[/red] → [green]${d['sale_price']}[/green]  [yellow]({d['discount_pct']}% off)[/yellow]  [cyan]{d['store']}[/cyan]")
        yield Horizontal(
            ClickableLink("eBay Sold", d['ebay_url'], classes="link"),
            ClickableLink("Microcenter", d['link'], classes="link"),
            classes="links-row"
        )


class SettingsScreen(ModalScreen):
    """Settings modal screen."""
    
    BINDINGS = [
        Binding("escape", "cancel", "Cancel"),
        Binding("enter", "save", "Save", priority=True),
    ]
    
    CSS = """
    SettingsScreen {
        align: center middle;
    }
    #settings-container {
        width: 60;
        height: auto;
        max-height: 80%;
        border: thick $primary;
        background: $surface;
        padding: 1 2;
    }
    #settings-title {
        text-align: center;
        text-style: bold;
        padding: 1;
        background: $primary;
        color: $text;
        margin-bottom: 1;
    }
    .setting-row {
        height: 3;
        margin: 1 0;
    }
    .setting-row Label {
        width: 20;
        padding: 1 0;
    }
    .setting-row Input {
        width: 30;
    }
    #stores-section {
        height: auto;
        padding: 1 0;
    }
    #stores-section Label {
        padding: 0 0 1 0;
    }
    #category-section {
        height: auto;
        padding: 1 0;
    }
    #category-section Label {
        padding: 0 0 1 0;
    }
    .store-checkbox {
        margin: 0 1;
    }
    #settings-footer {
        margin-top: 1;
        text-align: center;
        color: $text-muted;
    }
    """
    
    def __init__(self, settings: dict):
        super().__init__()
        self.settings = settings
    
    def compose(self) -> ComposeResult:
        with Container(id="settings-container"):
            yield Static("⚙️  Settings", id="settings-title")
            
            with Horizontal(classes="setting-row"):
                yield Label("Min Price ($):")
                yield Input(value=str(self.settings['min_price']), id="min-price-input")
            
            with Horizontal(classes="setting-row"):
                yield Label("Scrape Delay (sec):")
                yield Input(value=str(self.settings['delay']), id="delay-input")
            
            with Vertical(id="stores-section"):
                yield Label("Locations:")
                for store_id, store_name in scraper.STORES.items():
                    checked = store_id in self.settings['locations']
                    yield Checkbox(f"{store_name}", value=checked, id=f"store-{store_id}", classes="store-checkbox")
            
            with Horizontal(classes="setting-row"):
                yield Label("Custom Store ID:")
                yield Input(value=self.settings.get('custom_store_id', ''), placeholder="e.g. 181", id="custom-store-input")
            
            with Vertical(id="category-section"):
                yield Label("Category Filter:")
                yield Checkbox("Computer Parts Only", value=self.settings.get('computer_parts_only', True), id="computer-parts-only", classes="store-checkbox")
            
            yield Static("[bold]Enter[/bold]=Save  [bold]Escape[/bold]=Cancel", id="settings-footer")
    
    def action_save(self) -> None:
        """Save settings when Enter is pressed."""
        self.save_settings()
    
    def save_settings(self) -> None:
        """Gather settings and dismiss."""
        try:
            min_price = float(self.query_one("#min-price-input", Input).value)
        except ValueError:
            min_price = 0
        
        try:
            delay = float(self.query_one("#delay-input", Input).value)
        except ValueError:
            delay = 1.0
        
        # Get selected locations
        locations = []
        for store_id in scraper.STORES.keys():
            checkbox = self.query_one(f"#store-{store_id}", Checkbox)
            if checkbox.value:
                locations.append(store_id)
        
        # Get custom store ID
        custom_store_id = self.query_one("#custom-store-input", Input).value.strip()
        if custom_store_id and custom_store_id not in locations:
            locations.append(custom_store_id)
        
        # Get category filter
        computer_parts_only = self.query_one("#computer-parts-only", Checkbox).value
        
        # Return updated settings
        self.dismiss({
            'min_price': min_price,
            'delay': delay,
            'locations': locations if locations else ["145"],  # Default to Flushing if none selected
            'computer_parts_only': computer_parts_only,
            'custom_store_id': custom_store_id,
        })
    
    def action_cancel(self) -> None:
        self.dismiss(None)


class MicroCenterApp(App):
    CSS = """
    DealCard {
        border: solid #444;
        padding: 1;
        margin: 1;
        height: auto;
    }
    DealCard .links-row {
        height: 1;
        width: 100%;
        
    }
    DealCard .link {
        width: auto;
        margin-right: 2;
        color: $primary-lighten-2;
    }
    DealCard .link:hover {
        color: $primary;
    }
    
    #deals-container {
        overflow-y: auto;
    }
    #status {
        dock: bottom;
        height: 3;
        padding: 1;
        background: $surface;
    }
    #loading {
        align: center middle;
    }
    """
    
    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("r", "refresh", "Refresh"),
        Binding("s", "open_settings", "Settings"),
        Binding("d", "toggle_dark", "Dark Mode"),
    ]
    
    def __init__(self):
        super().__init__()
        self.raw_products = {}
        self.settings = {
            'min_price': 0,
            'delay': 1.0,
            'locations': ["145"],  # Default: Flushing
            'computer_parts_only': True,
            'custom_store_id': '',
        }
    
    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(
            LoadingIndicator(id="loading"),
            id="deals-container"
        )
        yield Static("S=Settings R=Refresh Q=Quit", id="status")
        yield Footer()
    
    def on_mount(self) -> None:
        """Called when app starts - load data."""
        self.load_deals()
    
    def action_open_settings(self) -> None:
        """Open settings modal."""
        self.push_screen(SettingsScreen(self.settings), self.on_settings_closed)
    
    def on_settings_closed(self, result: Optional[dict]) -> None:
        """Handle settings modal close."""
        if result is not None:
            old_locations = self.settings['locations']
            old_computer_parts = self.settings.get('computer_parts_only', True)
            self.settings = result
            
            # Refilter with new min price
            if self.raw_products:
                self.filter_and_display()
            
            # If locations or category filter changed, refresh data
            if old_locations != result['locations'] or old_computer_parts != result.get('computer_parts_only', True):
                self.action_refresh()
    
    def filter_and_display(self) -> None:
        """Filter current products and update display."""
        deals = get_sorted_deals(self.raw_products, min_price=self.settings['min_price'])
        self.display_deals(deals)
    
    @work(thread=True)
    def load_deals(self) -> None:
        """Fetch deals in background thread."""
        all_products = {}
        locations = self.settings['locations']
        delay = self.settings['delay']
        computer_parts_only = self.settings.get('computer_parts_only', True)
        
        for i, location in enumerate(locations):
            store_name = scraper.STORES.get(location, location)
            
            def progress(page, total):
                self.call_from_thread(
                    self.set_status, 
                    f"Scraping {store_name}... page {page}/{total} ({i+1}/{len(locations)} stores)"
                )
            
            products = scraper.scrape_micro_products(
                location, 
                delay=delay, 
                computer_parts_only=computer_parts_only,
                progress_callback=progress
            )
            all_products.update(products)
        
        # Store raw products for refiltering
        self.raw_products = all_products
        
        # Sort and filter
        deals = get_sorted_deals(all_products, min_price=self.settings['min_price'])
        
        # Update UI from main thread
        self.call_from_thread(self.display_deals, deals)
    
    def set_status(self, message: str) -> None:
        self.query_one("#status", Static).update(message)
    
    def display_deals(self, deals: list) -> None:
        """Display deals in the UI."""
        container = self.query_one("#deals-container")
        container.remove_children()
        
        for deal in deals:
            container.mount(DealCard(deal))
        
        stores = ", ".join(scraper.STORES.get(loc, loc) for loc in self.settings['locations'])
        self.set_status(f"{len(deals)} deals | Min ${self.settings['min_price']} | {stores} | S=Settings R=Refresh")
    
    def action_refresh(self) -> None:
        """Refresh deals when R is pressed."""
        container = self.query_one("#deals-container")
        container.remove_children()
        container.mount(LoadingIndicator(id="loading"))
        self.load_deals()


if __name__ == "__main__":
    app = MicroCenterApp()
    app.run()