// Vending machine. amount counted in 0.5-yuan units. Prices: beverage 1 = 3, beverage 2 = 5.
// d1/d2 are LEVEL signals (no edge detection): every cycle d1 high adds 1 unit, else every cycle d2 high adds 2 units.
// out1/out2/out3 are combinational functions of (amount, sel): the beverage selected by sel is output when
// amount >= price; out3 (one 0.5 yuan coin) when amount > price. At the edge ending such a cycle amount <= 0
// and the coins presented in that cycle are not counted. rst is active low and asynchronous (outputs/amount 0 at once).
module RefModule (
    input  clk,
    input  rst,
    input  d1,
    input  d2,
    input  sel,
    output reg out1,
    output reg out2,
    output reg out3
);
    reg [3:0] amount;

    wire serve = sel ? (amount >= 4'd5) : (amount >= 4'd3);

    always @(posedge clk or negedge rst) begin
        if (!rst)        amount <= 4'd0;
        else if (serve)  amount <= 4'd0;
        else if (d1)     amount <= amount + 4'd1;
        else if (d2)     amount <= amount + 4'd2;
    end

    always @* begin
        out1 = 1'b0; out2 = 1'b0; out3 = 1'b0;
        if (sel == 1'b0) begin
            out1 = (amount >= 4'd3);
            out3 = (amount >  4'd3);
        end else begin
            out2 = (amount >= 4'd5);
            out3 = (amount >  4'd5);
        end
    end
endmodule
