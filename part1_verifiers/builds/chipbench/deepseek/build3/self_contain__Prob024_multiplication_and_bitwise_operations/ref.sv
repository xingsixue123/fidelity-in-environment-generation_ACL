module RefModule(
    input  wire [7:0]  A,
    output wire [15:0] B
);
    assign B = {8'd0, A} * 16'd251;
endmodule
