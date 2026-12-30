// Reference: 9-bit shift register; front-half (bits 8:6 == 011) and back-half (bits 2:0 == 110) checks are
// each registered once, match = front & back (combinational AND of the two registered flags).
// => match is high after the 2nd rising edge counted from the edge that samples the pattern's last bit.
// Asynchronous active-low reset.
module RefModule (
    input  clk,
    input  rst_n,
    input  a,
    output match
);
    reg [8:0] s;
    reg       front_ok, back_ok;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            s        <= 9'b0;
            front_ok <= 1'b0;
            back_ok  <= 1'b0;
        end else begin
            s        <= {s[7:0], a};
            front_ok <= (s[8:6] == 3'b011);
            back_ok  <= (s[2:0] == 3'b110);
        end
    end
    assign match = front_ok & back_ok;
endmodule
