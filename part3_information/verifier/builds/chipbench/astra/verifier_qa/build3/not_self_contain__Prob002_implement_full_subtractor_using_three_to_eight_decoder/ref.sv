module RefModule (
    input wire A,
    input wire B,
    input wire Ci,
    output logic D,
    output logic Co
);
wire [7:0] y;
decoder_38 decode(.E(1'b1),.A2(A),.A1(B),.A0(Ci),.Y0n(y[0]),.Y1n(y[1]),.Y2n(y[2]),.Y3n(y[3]),.Y4n(y[4]),.Y5n(y[5]),.Y6n(y[6]),.Y7n(y[7]));
assign D=~(y[1]&y[2]&y[4]&y[7]);
assign Co=~(y[1]&y[2]&y[3]&y[7]);
endmodule
