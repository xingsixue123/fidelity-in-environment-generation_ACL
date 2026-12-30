// Reference: B = A * 0xFB (16-bit result, A unsigned 8-bit, constant 251). Max 255*251 = 64005 < 65536.
module RefModule (
    input  [7:0]  A,
    output [15:0] B
);
    assign B = {8'b0, A} * 16'd251;
endmodule
