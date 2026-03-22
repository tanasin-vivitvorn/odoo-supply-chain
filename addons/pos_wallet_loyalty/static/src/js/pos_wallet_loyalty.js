/**
 * MVP: Add a tiny phone lookup flow & show balances in console.
 * TODO: Replace with proper UI components and buttons.
 */
odoo.define('POS_WALLET_LOYALTY.PhoneLookup', function (require) {
    'use strict';
    const { PosGlobalState, Order } = require('point_of_sale.models');
    const Registries = require('point_of_sale.Registries');
    const { Gui } = require('point_of_sale.Gui');

    const MlPosGlobalState = (PosGlobalState) => class MlPosGlobalState extends PosGlobalState {
        async _loadMlMemberByPhone(phone) {
            const result = await this.rpc({
                route: '/pos_wallet_loyalty/member_by_phone',
                params: { phone },
            });
            return result;
        }
    };
    Registries.Model.extend(PosGlobalState, MlPosGlobalState);

    const MlOrder = (Order) => class MlOrder extends Order {
        async mlAskPhoneAndLookup() {
            const { confirmed, payload } = await Gui.showPrompt('Enter member phone');
            if (!confirmed || !payload) return;
            const res = await this.pos._loadMlMemberByPhone(payload);
            if (!res || !res.found) {
                Gui.showPopup('ErrorPopup', { title: 'Member not found', body: 'No member with this phone.' });
                return;
            }
            this.set_partner(this.pos.db.get_partner_by_id(res.partner.id));
            console.log('Member balances:', res);
            Gui.showPopup('ConfirmPopup', { title: 'Balances', body: `Token: ${res.wallet.balance_token}\nPoints: ${res.points}` });
        }
    };
    Registries.Model.extend(Order, MlOrder);
});
