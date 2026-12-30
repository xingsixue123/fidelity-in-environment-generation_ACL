// Reference model: vending machine. amount (in 0.5 yuan units) accumulates d1 (+1) or d2 (+2)
// at each rising edge (d1 wins if both are high). Outputs are combinational in the cycle:
// sel=0: out1 = amount >= 3, out3 = amount > 3; sel=1: out2 = amount >= 5, out3 = amount > 5.
// When the selected beverage is dispensed, the amount returns to 0 at the edge ending the cycle
// (coins of that cycle are not counted). rst (active low) clears amount and outputs at once.
module RefModule (
    input      clk,
    input      rst,
    input      d1,
    input      d2,
    input      sel,
    output reg out1,
    output reg out2,
    output reg out3
);
    reg  [3:0] amount;
    wire [3:0] price = sel ? 4'd5 : 4'd3;
    wire       vend  = (amount >= price);

    always @(*) begin
        if (!rst) begin
            out1 = 1'b0; out2 = 1'b0; out3 = 1'b0;
        end else begin
            out1 = !sel && vend;
            out2 =  sel && vend;
            out3 = amount > price;
        end
    end

    always @(posedge clk or negedge rst) begin
        if (!rst)      amount <= 4'd0;
        else if (vend) amount <= 4'd0;
        else if (d1)   amount <= amount + 4'd1;
        else if (d2)   amount <= amount + 4'd2;
    end
endmodule
