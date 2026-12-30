module RefModule (
    input  logic [7:0]  A,
    output logic [15:0] B
);
    assign B = ({8'd0, A} << 8) - ({8'd0, A} << 2) - {8'd0, A};
endmodule
