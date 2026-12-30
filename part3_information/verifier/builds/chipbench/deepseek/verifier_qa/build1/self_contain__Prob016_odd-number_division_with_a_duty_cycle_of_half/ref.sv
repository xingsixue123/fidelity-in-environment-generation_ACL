module RefModule(
    input clk_in,
    input rst,
    output clk_out7
);
    reg [2:0] cnt;
    reg clkp, clkn;
    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin cnt <= 0; clkp <= 0; end
        else begin
            if (cnt == 3'd6) cnt <= 3'd0; else cnt <= cnt + 1'b1;
            if (cnt == 3'd3) clkp <= 1'b1;
            else if (cnt == 3'd6) clkp <= 1'b0;
        end
    end
    always @(negedge clk_in or negedge rst) begin
        if (!rst) clkn <= 0;
        else begin
            if (cnt == 3'd3) clkn <= 1'b1;
            else if (cnt == 3'd6) clkn <= 1'b0;
        end
    end
    assign clk_out7 = clkp | clkn;
endmodule
