module RefModule (
    input  wire [7:0] A,
    output wire [15:0] B
);
    assign B = ({A, 8'b0}) - ({6'b0, A, 2'b0}) - {8'b0, A};
endmodule
