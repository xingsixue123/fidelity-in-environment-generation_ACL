`timescale 1 ps/1 ps
// Reference: 2-bit wide 4:1 multiplexer.
module RefModule (
    input  wire [1:0] d0,
    input  wire [1:0] d1,
    input  wire [1:0] d2,
    input  wire [1:0] d3,
    input  wire [1:0] sel,
    output wire [1:0] mux_out
);
    assign mux_out = (sel == 2'b00) ? d0 :
                     (sel == 2'b01) ? d1 :
                     (sel == 2'b10) ? d2 : d3;
endmodule
