// Reference model: 9-bit shift register; the front-half check (bits 8:6 == 011) and the back-half check
// (bits 2:0 == 110) are each registered once, match = front & back (combinational AND of the two registers),
// so match rises on the second clock edge after the last pattern bit is applied. Async active-low reset.
module RefModule (
    input  clk,
    input  rst_n,
    input  a,
    output match
);
    reg [8:0] sr;
    reg       front, back;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sr    <= 9'b0;
            front <= 1'b0;
            back  <= 1'b0;
        end else begin
            sr    <= {sr[7:0], a};
            front <= (sr[8:6] == 3'b011);
            back  <= (sr[2:0] == 3'b110);
        end
    end
    assign match = front & back;
endmodule
