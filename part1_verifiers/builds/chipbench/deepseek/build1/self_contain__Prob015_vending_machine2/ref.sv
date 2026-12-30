module RefModule(
    input  clk,
    input  rst,
    input  d1,
    input  d2,
    input  sel,
    output reg out1,
    output reg out2,
    output reg out3
);
    reg [7:0] amount;
    wire [7:0] price = sel ? 8'd5 : 8'd3;
    wire dispense = (amount >= price);
    wire [7:0] coin = d1 ? 8'd1 : (d2 ? 8'd2 : 8'd0);
    always @(posedge clk or negedge rst) begin
        if (!rst) amount <= 8'd0;
        else if (dispense) amount <= 8'd0;
        else amount <= amount + coin;
    end
    always @(*) begin
        if (!rst) begin
            out1 = 1'b0; out2 = 1'b0; out3 = 1'b0;
        end else begin
            out1 = (!sel) && (amount >= 8'd3);
            out2 = ( sel) && (amount >= 8'd5);
            out3 = dispense && (amount > price);
        end
    end
endmodule
