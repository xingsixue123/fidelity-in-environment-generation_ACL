module RefModule (
    input  wire [1:0] d0,
    input  wire [1:0] d1,
    input  wire [1:0] d2,
    input  wire [1:0] d3,
    input  wire [1:0] sel,
    output wire [1:0] mux_out
);
    // 4:1 multiplexer: sel 00 -> d0, 01 -> d1, 10 -> d2, 11 -> d3
    assign mux_out = (sel == 2'b00) ? d0 :
                     (sel == 2'b01) ? d1 :
                     (sel == 2'b10) ? d2 : d3;
endmodule
