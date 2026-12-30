`timescale 1 ps/1 ps
// Reference: 8-bit shift register a_tem (new bit into the LSB); match is registered from the
// value a_tem had before the edge (one extra cycle of latency). Async active-low reset.
module RefModule (
    input  wire clk,
    input  wire rst_n,
    input  wire a,
    output reg  match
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
