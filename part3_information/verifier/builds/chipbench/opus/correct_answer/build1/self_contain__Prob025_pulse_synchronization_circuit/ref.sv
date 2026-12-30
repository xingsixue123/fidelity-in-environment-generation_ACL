`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: toggle-flag pulse synchroniser.  Every clk_fast edge with data_in=1 toggles
// a flag; two clk_slow flops synchronise it; data_out (registered) is high from the 2nd to the
// 3rd clk_slow edge after the toggling clk_fast edge.  rst_n asynchronous, data_out=0.
module RefModule (
    input      clk_fast,
    input      clk_slow,
    input      rst_n,
    input      data_in,
    output reg data_out
);
    reg tgl, s1, s2;
    always @(posedge clk_fast or negedge rst_n) begin
        if (!rst_n)       tgl <= 1'b0;
        else if (data_in) tgl <= ~tgl;
    end
    always @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) begin
            s1 <= 1'b0; s2 <= 1'b0; data_out <= 1'b0;
        end else begin
            s1 <= tgl;
            s2 <= s1;
            data_out <= s1 ^ s2;
        end
    end
endmodule
