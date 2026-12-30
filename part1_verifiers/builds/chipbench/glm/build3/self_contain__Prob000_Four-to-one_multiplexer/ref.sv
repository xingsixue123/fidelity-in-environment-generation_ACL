module RefModule (
    input wire clk,
    input logic [1:0] d0,
    input logic [1:0] d1,
    input logic [1:0] d2,
    input logic [1:0] d3,
    input logic [1:0] sel,
    output logic [1:0] mux_out
);
    assign mux_out = (sel == 2'b00) ? d0 :
                     (sel == 2'b01) ? d1 :
                     (sel == 2'b10) ? d2 : d3;
endmodule

