// Behavioral oracle. Interpretation choices are recorded in DECISIONS.md.
module RefModule(
    input [1:0] d0,
    input [1:0] d1,
    input [1:0] d2,
    input [1:0] d3,
    input [1:0] sel,
    output reg [1:0] mux_out
);
always @* case(sel) 0:mux_out=d0;1:mux_out=d1;2:mux_out=d2;3:mux_out=d3;endcase
endmodule
