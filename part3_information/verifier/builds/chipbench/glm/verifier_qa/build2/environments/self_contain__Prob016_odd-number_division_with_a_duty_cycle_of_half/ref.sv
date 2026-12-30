module RefModule(input clk_in, input rst, output clk_out7);
reg [2:0] counter;
reg clkp, clkn;
always @(posedge clk_in or negedge rst) begin
    if (!rst) begin counter <= 3'd0; clkp <= 1'b0; end
    else begin
        if (counter == 3'd6) counter <= 3'd0;
        else counter <= counter + 1'b1;
        if (counter == 3'd3) clkp <= 1'b1;
        else if (counter == 3'd6) clkp <= 1'b0;
    end
end
always @(negedge clk_in or negedge rst) begin
    if (!rst) clkn <= 1'b0;
    else begin
        if (counter == 3'd3) clkn <= 1'b1;
        else if (counter == 3'd6) clkn <= 1'b0;
    end
end
assign clk_out7 = clkp | clkn;
endmodule
