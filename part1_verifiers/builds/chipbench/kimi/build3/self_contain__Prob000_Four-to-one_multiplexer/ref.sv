module RefModule(input wire [1:0] d0,d1,d2,d3, input wire [1:0] sel,
                 output wire [1:0] mux_out);
    assign mux_out = (sel==0)?d0:(sel==1)?d1:(sel==2)?d2:d3;
endmodule
