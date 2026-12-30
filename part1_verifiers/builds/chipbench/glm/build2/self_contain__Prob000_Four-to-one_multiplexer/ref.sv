module RefModule(
    input [1:0] d0,d1,d2,d3,sel, output logic [1:0] mux_out
);
    always_comb case(sel) 0:mux_out=d0; 1:mux_out=d1; 2:mux_out=d2; default:mux_out=d3; endcase
endmodule
