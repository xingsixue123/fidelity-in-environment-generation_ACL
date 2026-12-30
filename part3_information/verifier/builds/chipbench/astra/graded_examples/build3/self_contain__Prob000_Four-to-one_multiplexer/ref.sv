`timescale 1ns/1ps
// Behavioral oracle; all values are compared after event-queue settling.
module RefModule(
    input wire [1:0] d0,
    input wire [1:0] d1,
    input wire [1:0] d2,
    input wire [1:0] d3,
    input wire [1:0] sel,
    output logic [1:0] mux_out
);
always @* case(sel) 0:mux_out=d0;1:mux_out=d1;2:mux_out=d2;3:mux_out=d3;endcase
endmodule
