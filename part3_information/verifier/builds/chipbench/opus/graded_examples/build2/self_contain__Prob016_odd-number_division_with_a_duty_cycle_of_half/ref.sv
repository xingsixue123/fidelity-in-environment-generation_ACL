module RefModule #(
    parameter N = 7
)(
    input  wire rst,       // active low
    input  wire clk_in,
    output wire clk_out7
);
    // mod-7 counter on posedge; clkp (posedge) high when cnt==3 .. low when cnt==6;
    // clkn identical on negedge; clk_out7 = clkp | clkn (exact 50% duty).
    reg [3:0] cnt;
    always @(posedge clk_in or negedge rst) begin
        if (!rst)             cnt <= 4'd0;
        else if (cnt == N-1)  cnt <= 4'd0;
        else                  cnt <= cnt + 4'd1;
    end

    reg clkp;
    always @(posedge clk_in or negedge rst) begin
        if (!rst)                 clkp <= 1'b0;
        else if (cnt == (N>>1))   clkp <= 1'b1;
        else if (cnt == N-1)      clkp <= 1'b0;
    end

    reg clkn;
    always @(negedge clk_in or negedge rst) begin
        if (!rst)                 clkn <= 1'b0;
        else if (cnt == (N>>1))   clkn <= 1'b1;
        else if (cnt == N-1)      clkn <= 1'b0;
    end

    assign clk_out7 = clkp | clkn;
endmodule
