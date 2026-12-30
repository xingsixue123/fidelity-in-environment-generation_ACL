// Reference model: B = A * 251 (16-bit result).
module RefModule (
    input  wire [7:0]  A,
    output wire [15:0] B
);
    assign B = A * 16'd251;
endmodule
