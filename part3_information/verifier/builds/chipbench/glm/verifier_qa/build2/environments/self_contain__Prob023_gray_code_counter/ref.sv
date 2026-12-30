module RefModule(input clk, input rst_n, output reg [3:0] gray_out);
reg [3:0] binary;
reg tick;
always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin binary <= 4'd0; tick <= 1'b0; end
    else begin
        tick <= ~tick;
        if (tick) binary <= binary + 1'b1;
    end
end
always @* gray_out = binary ^ (binary >> 1);
endmodule
