`default_nettype wire

module RefModule (
    input  clk_fast,
    input  clk_slow,
    input  rst_n,
    input  data_in,
    output data_out
);
    reg tgl;            // fast-domain toggle flag
    reg s0, s1, s2;     // slow-domain synchronizer + edge detection

    always @(posedge clk_fast or negedge rst_n) begin
        if (!rst_n)       tgl <= 1'b0;
        else if (data_in) tgl <= ~tgl;
    end

    always @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) begin
            s0 <= 1'b0; s1 <= 1'b0; s2 <= 1'b0;
        end else begin
            s0 <= tgl;
            s1 <= s0;
            s2 <= s1;
        end
    end

    // undefined before the first reset; 0 while rst_n is low
    reg seen_rst = 1'b0;
    always @(negedge rst_n) seen_rst = 1'b1;
    assign data_out = !seen_rst ? 1'bx : (s1 ^ s2);
endmodule
