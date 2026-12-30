module RefModule(input clk, input rst, input d1, input d2, input sel,
                 output reg out1, output reg out2, output reg out3);
reg [2:0] amount;
wire [2:0] price = sel ? 3'd5 : 3'd3;
always @(posedge clk or negedge rst) begin
    if (!rst) amount <= 3'd0;
    else if (amount >= price) amount <= 3'd0;
    else amount <= amount + (d1 ? 3'd1 : d2 ? 3'd2 : 3'd0);
end
always @* begin
    if (!rst) begin
        out1 = 1'b0; out2 = 1'b0; out3 = 1'b0;
    end else begin
        out1 = (!sel && amount >= price);
        out2 = (sel && amount >= price);
        out3 = (amount > price);
    end
end
endmodule
