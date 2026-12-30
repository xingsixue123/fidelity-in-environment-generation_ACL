`timescale 1 ps/1 ps
// Reference: detect 011XXX110 (oldest bit first) in a 9-bit shift register; the front-half and
// back-half checks are registered once and ANDed -> match is high in the cycle after the
// second rising edge following the last pattern bit. Async active-low reset.
module RefModule (
    input  wire clk,
    input  wire rst_n,
    input  wire a,
    output wire match
);
    reg [8:0] a_tem;
    reg       match_f, match_b;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            a_tem   <= 9'b0;
            match_f <= 1'b0;
            match_b <= 1'b0;
        end else begin
            a_tem   <= {a_tem[7:0], a};
            match_f <= (a_tem[8:6] == 3'b011);
            match_b <= (a_tem[2:0] == 3'b110);
        end
    end
    assign match = match_f & match_b;
endmodule
