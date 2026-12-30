// Reference: toggle synchroniser. Fast domain toggles a flag at every clk_fast
// edge sampling data_in=1; slow domain passes it through 3 flops and outputs
// the XOR of the last two. Async active-low reset.
module RefModule (
    input  clk_fast,
    input  clk_slow,
    input  rst_n,
    input  data_in,
    output data_out
);
    reg tgl;
    reg s1, s2, s3;

    always @(posedge clk_fast or negedge rst_n) begin
        if (!rst_n)       tgl <= 1'b0;
        else if (data_in) tgl <= ~tgl;
    end

    always @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) {s1, s2, s3} <= 3'b000;
        else        {s1, s2, s3} <= {tgl, s1, s2};
    end

    assign data_out = s2 ^ s3;
endmodule
