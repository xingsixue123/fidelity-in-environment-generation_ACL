module RefModule(input wire [1:0] d0, d1, d2, d3, sel,
                 output wire [1:0] mux_out);
  assign mux_out = (sel == 2'd0) ? d0 :
                   (sel == 2'd1) ? d1 :
                   (sel == 2'd2) ? d2 : d3;
endmodule
