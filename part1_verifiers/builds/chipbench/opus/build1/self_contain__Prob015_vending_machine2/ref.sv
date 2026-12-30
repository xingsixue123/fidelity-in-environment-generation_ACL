// Reference: vending machine. amount in 0.5-yuan units; d1 (+1) has priority over d2 (+2), both
// level-sensitive per clock. Outputs are combinational: with price = sel ? 5 : 3,
// out1 = !sel & (amount >= 3), out2 = sel & (amount >= 5), out3 = dispense & (amount > price).
// The edge ending a dispensing cycle clears the amount (coins of that cycle are not counted).
// Asynchronous active-low reset clears the amount (outputs are then 0).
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
    wire       disp  = (amount >= price);
    always @(*) begin
        out1 = ~sel & disp;
        out2 =  sel & disp;
        out3 =  disp & (amount > price);
    end
    always @(posedge clk or negedge rst) begin
        if (!rst)       amount <= 4'd0;
        else if (disp)  amount <= 4'd0;
        else if (d1)    amount <= amount + 4'd1;
        else if (d2)    amount <= amount + 4'd2;
    end
endmodule
