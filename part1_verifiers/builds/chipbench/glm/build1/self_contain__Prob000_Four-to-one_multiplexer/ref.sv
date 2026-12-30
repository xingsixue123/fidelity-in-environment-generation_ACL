module RefModule(
    input  logic [1:0] d0,
    input  logic [1:0] d1,
    input  logic [1:0] d2,
    input  logic [1:0] d3,
    input  logic [1:0] sel,
    output logic [1:0] mux_out
);
    always_comb
        case (sel)
            2'b00: mux_out = d0;
            2'b01: mux_out = d1;
            2'b10: mux_out = d2;
            2'b11: mux_out = d3;
        endcase
endmodule
