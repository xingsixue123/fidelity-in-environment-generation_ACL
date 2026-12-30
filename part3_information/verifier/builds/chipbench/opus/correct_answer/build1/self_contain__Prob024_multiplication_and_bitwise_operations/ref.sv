`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: B = A * 0xFB (unsigned, 16-bit result).
module RefModule (
    input  [7:0]  A,
    output [15:0] B
);
    assign B = A * 16'd251;
endmodule
