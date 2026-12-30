// Reference: detect 011XXX110. 9-bit shift register; the front (bits 8:6) and
// back (bits 2:0) checks are registered once and ANDed, so match rises at the
// second rising edge after the last pattern bit is applied. Async active-low reset.
module RefModule (
    input  clk,
    input  rst_n,
    input  a,
    output match
);
    reg [8:0] sr;
    reg       front_ok, back_ok;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sr       <= 9'b0;
            front_ok <= 1'b0;
            back_ok  <= 1'b0;
        end else begin
            sr       <= {sr[7:0], a};
            front_ok <= (sr[8:6] == 3'b011);
            back_ok  <= (sr[2:0] == 3'b110);
        end
    end
    assign match = front_ok & back_ok;
endmodule
