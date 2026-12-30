module RefModule(
    input  wire clk_in,
    input  wire rst,
    output wire clk_out7
);
    reg [2:0] cnt_p, cnt_n;
    reg clkp, clkn;
    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin cnt_p <= 3'd0; clkp <= 1'b0; end
        else begin
            cnt_p <= (cnt_p == 3'd6) ? 3'd0 : cnt_p + 3'd1;
            if (cnt_p == 3'd3) clkp <= 1'b1;
            else if (cnt_p == 3'd6) clkp <= 1'b0;
        end
    end
    always @(negedge clk_in or negedge rst) begin
        if (!rst) begin cnt_n <= 3'd0; clkn <= 1'b0; end
        else begin
            cnt_n <= (cnt_n == 3'd6) ? 3'd0 : cnt_n + 3'd1;
            if (cnt_n == 3'd3) clkn <= 1'b1;
            else if (cnt_n == 3'd6) clkn <= 1'b0;
        end
    end
    assign clk_out7 = clkp | clkn;
endmodule
