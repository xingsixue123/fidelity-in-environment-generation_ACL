`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: detect 011XXX110 (oldest bit first) with two cycles of latency:
// the 9-bit shift register is loaded at edge t, its two 3-bit checks are registered at edge t+1,
// match = AND of the registered checks.  rst_n: asynchronous, active low.
module RefModule (
    input  clk,
    input  rst_n,
    input  a,
    output match
);
    reg [8:0] sh;
    reg       hi_ok, lo_ok;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sh <= 9'd0; hi_ok <= 1'b0; lo_ok <= 1'b0;
        end else begin
            sh    <= {sh[7:0], a};
            hi_ok <= (sh[8:6] == 3'b011);
            lo_ok <= (sh[2:0] == 3'b110);
        end
    end
    assign match = hi_ok & lo_ok;
endmodule
