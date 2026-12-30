// Reference: B = A * 8'hFB (251), unsigned, 16-bit result (max 255*251 = 64005 fits).
module RefModule (
    input  [7:0]  A,
    output [15:0] B
);
    assign B = {8'd0, A} * 16'd251;
endmodule
