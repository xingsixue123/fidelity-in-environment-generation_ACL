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
    // amount in units of 0.5 yuan: price 1.5 -> 3 units, price 2.5 -> 5 units
    reg [2:0] amount;
    wire [1:0] coin = d1 ? 2'd1 : (d2 ? 2'd2 : 2'd0);   // level inputs, d1 has priority

    // outputs: combinational in (amount, sel); amount is cleared at once by reset
    always @(*) begin
        out1 = (sel == 1'b0) && (amount >= 3'd3);
        out2 = (sel == 1'b1) && (amount >= 3'd5);
        out3 = ((sel == 1'b0) && (amount > 3'd3)) || ((sel == 1'b1) && (amount > 3'd5));
    end

    always @(posedge clk or negedge rst) begin
        if (!rst)              amount <= 3'd0;
        else if (out1 | out2)  amount <= 3'd0;           // dispense: coins of this cycle not counted
        else                   amount <= amount + {1'b0, coin};
    end
endmodule
