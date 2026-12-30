`timescale 1ns/1ps
`default_nettype wire
// B = A * 0xFB (251), 16-bit result (max 255*251 = 64005 fits).  251 = 256 - 4 - 1.
module RefModule (
    input  wire [7:0]  A,
    output wire [15:0] B
);
    assign B = ({8'b0, A} << 8) - ({8'b0, A} << 2) - {8'b0, A};
endmodule
