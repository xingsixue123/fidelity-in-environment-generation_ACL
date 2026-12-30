`default_nettype wire

module RefModule (
    input  clk_in,
    input  rst,
    output clk_out7
);
    reg [2:0] cnt;    // mod-7 counter on posedge clk_in
    reg       clkp;   // posedge-clocked half: high at cnt==3, low at cnt==6
    reg       clkn;   // negedge-clocked half: same decode

    always @(posedge clk_in or negedge rst) begin
        if (!rst)              cnt <= 3'd0;
        else if (cnt == 3'd6)  cnt <= 3'd0;
        else                   cnt <= cnt + 3'd1;
    end

    always @(posedge clk_in or negedge rst) begin
        if (!rst)              clkp <= 1'b0;
        else if (cnt == 3'd3)  clkp <= 1'b1;
        else if (cnt == 3'd6)  clkp <= 1'b0;
    end

    always @(negedge clk_in or negedge rst) begin
        if (!rst)              clkn <= 1'b0;
        else if (cnt == 3'd3)  clkn <= 1'b1;
        else if (cnt == 3'd6)  clkn <= 1'b0;
    end

    // Don't-care tracking (reset type is not specified -> sync and async active-low reset both accepted):
    //  - before the first reset assertion the output is undefined;
    //  - while rst is low, the output is only checked (=0) once both a rising and a falling edge of clk_in
    //    have occurred during the reset (a synchronous reset has then cleared both halves).
    reg seen_rst = 1'b0, rp = 1'b0, rn = 1'b0;
    always @(negedge rst) begin seen_rst = 1'b1; rp = 1'b0; rn = 1'b0; end
    always @(posedge clk_in) if (rst === 1'b0) rp = 1'b1;
    always @(negedge clk_in) if (rst === 1'b0) rn = 1'b1;
    wire dc = !seen_rst || (rst !== 1'b1 && !(rp && rn));

    assign clk_out7 = dc ? 1'bx : (clkp | clkn);
endmodule
