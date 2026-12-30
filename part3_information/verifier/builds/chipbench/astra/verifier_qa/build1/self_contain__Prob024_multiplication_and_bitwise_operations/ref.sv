// Reference behavior derived from prompt.txt and the owner clarifications.
module RefModule(
    input wire [7:0] A,
    output logic [15:0] B);
assign B=A*16'h00fb;
endmodule
