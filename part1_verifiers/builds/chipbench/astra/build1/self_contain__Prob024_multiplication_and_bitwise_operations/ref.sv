// Behavioral oracle derived from the task prompt.
module RefModule (
    input wire [8-1:0] A,
    output logic [16-1:0] B
);
assign B={8'b0,A}*16'd251;
endmodule
