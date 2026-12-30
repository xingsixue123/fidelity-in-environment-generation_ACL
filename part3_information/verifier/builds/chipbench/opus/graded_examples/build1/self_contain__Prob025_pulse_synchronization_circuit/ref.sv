module RefModule (
    input  wire clk_fast,
    input  wire clk_slow,
    input  wire rst_n,
    input  wire data_in,
    output wire data_out
);
    // Fast domain: toggle the flag at every posedge where data_in is 1 (level)
    reg flag_fast;
    always @(posedge clk_fast or negedge rst_n) begin
        if (!rst_n)       flag_fast <= 1'b0;
        else if (data_in) flag_fast <= ~flag_fast;
    end

    // Slow domain: two-flop synchronizer plus one more flop for change detection
    reg sync0, sync1, sync2;
    always @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) begin
            sync0 <= 1'b0;
            sync1 <= 1'b0;
            sync2 <= 1'b0;
        end else begin
            sync0 <= flag_fast;
            sync1 <= sync0;
            sync2 <= sync1;
        end
    end

    // One clk_slow cycle pulse: from the 2nd to the 3rd clk_slow posedge
    // after the clk_fast edge that sampled data_in high
    assign data_out = sync1 ^ sync2;
endmodule
