// Reference model: 4-to-1 multiplexer with 2-bit data (pure combinational).
module RefModule (
    input  [1:0] d0,
    input  [1:0] d1,
    input  [1:0] d2,
    input  [1:0] d3,
    input  [1:0] sel,
    output [1:0] mux_out
);
    assign mux_out = (sel == 2'b00) ? d0 :
                     (sel == 2'b01) ? d1 :
                     (sel == 2'b10) ? d2 : d3;
endmodule
