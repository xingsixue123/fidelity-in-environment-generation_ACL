// Reference: 4-to-1 multiplexer, 2-bit wide data, combinational.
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
