`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: 8-bit shift register a_tem (new bit into the LSB) and a registered match flag
// that compares the shift register as of the previous edge with 8'b0111_0001.
// rst_n: asynchronous ("negative edge active"), clears a_tem and match.
module RefModule (
    input      clk,
    input      rst_n,
    input      a,
    output reg match
);
    reg [7:0] a_tem;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            a_tem <= 8'b0;
            match <= 1'b0;
        end else begin
            a_tem <= {a_tem[6:0], a};
            match <= (a_tem == 8'b0111_0001);
        end
    end
endmodule
