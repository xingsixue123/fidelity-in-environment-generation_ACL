// Reference model: 9-bit shift register; front (bits 8:6 == 011) and back (bits 2:0 == 110) checks
// are registered and ANDed, so match is high in the cycle after the second rising edge following
// the pattern's last bit. Asynchronous active-low reset.
module RefModule (
    input  clk,
    input  rst_n,
    input  a,
    output match
);
    reg [8:0] a_tem;
    reg       front_ok, back_ok;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            a_tem    <= 9'b0;
            front_ok <= 1'b0;
            back_ok  <= 1'b0;
        end else begin
            a_tem    <= {a_tem[7:0], a};
            front_ok <= (a_tem[8:6] == 3'b011);
            back_ok  <= (a_tem[2:0] == 3'b110);
        end
    end
    assign match = front_ok & back_ok;
endmodule
