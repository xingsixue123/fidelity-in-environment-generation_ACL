module RefModule (
    input  wire [1:0] d0,
    input  wire [1:0] d1,
    input  wire [1:0] d2,
    input  wire [1:0] d3,
    input  wire [1:0] sel,
    output wire [1:0] mux_out
);
    reg [1:0] y;
    always @(*) begin
        case (sel)
            2'b00:   y = d0;
            2'b01:   y = d1;
            2'b10:   y = d2;
            default: y = d3;
        endcase
    end
    assign mux_out = y;
endmodule
