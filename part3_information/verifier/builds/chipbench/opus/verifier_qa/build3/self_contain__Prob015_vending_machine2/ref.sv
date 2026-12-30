// Reference: vending machine. amount (in 0.5 yuan units) is a register;
// outputs are combinational from amount and sel. At each rising edge the
// amount is cleared if a beverage is dispensed in the ending cycle, else
// d1 adds 1 (0.5 yuan) or, if only d2, adds 2 (1 yuan). rst is async active-low.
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
    reg [3:0] amount;
    wire dispense = sel ? (amount >= 4'd5) : (amount >= 4'd3);

    always @(posedge clk or negedge rst) begin
        if (!rst)          amount <= 4'd0;
        else if (dispense) amount <= 4'd0;
        else if (d1)       amount <= amount + 4'd1;
        else if (d2)       amount <= amount + 4'd2;
    end

    always @(*) begin
        out1 = 1'b0; out2 = 1'b0; out3 = 1'b0;
        if (rst) begin
            if (!sel) begin
                out1 = (amount >= 4'd3);
                out3 = (amount >  4'd3);
            end else begin
                out2 = (amount >= 4'd5);
                out3 = (amount >  4'd5);
            end
        end
    end
endmodule
