module RefModule #(parameter N = 7)(
    input rst,
    input clk_in,
    output clk_out7
);
    reg [3:0] cnt;
    always @(posedge clk_in or negedge rst) begin
        if (!rst) cnt <= 4'b0;
        else if (cnt == N-1) cnt <= 4'b0;
        else cnt <= cnt + 4'b1;
    end
    reg clkp, clkn;
    always @(posedge clk_in or negedge rst) begin
        if (!rst) clkp <= 1'b0;
        else if (cnt == (N>>1)) clkp <= 1'b1;
        else if (cnt == N-1) clkp <= 1'b0;
    end
    always @(negedge clk_in or negedge rst) begin
        if (!rst) clkn <= 1'b0;
        else if (cnt == (N>>1)) clkn <= 1'b1;
        else if (cnt == N-1) clkn <= 1'b0;
    end
    assign clk_out7 = clkp | clkn;
endmodule
