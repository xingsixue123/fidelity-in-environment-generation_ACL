`timescale 1 ps/1 ps
// Reference: B = A * 8'hFB (= 251), 16-bit result, combinational.
module RefModule (
    input  wire [7:0]  A,
    output wire [15:0] B
);
    assign B = A * 16'd251;
endmodule
